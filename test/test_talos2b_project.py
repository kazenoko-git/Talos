"""Tiny Tapeout pin integration for both Talos 2B memory backends."""
import os
from pathlib import Path
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer
from cocotb.utils import get_sim_time
from cocotb_tools.runner import get_runner
import pytest

from test_spiking_system import Host
from software.reference.spiking_image import encode
from software.reference.spiking_oracle import Network, Neuron
from software.reference.talos2b_image import encode_stream_model

ROOT = Path(__file__).resolve().parents[1]


@cocotb.test()
async def load_and_step_through_pins(dut):
    streaming = os.environ["STREAM_MODEL"] == "1"
    resident_lanes = int(os.environ["RESIDENT_LANES"])
    compact = os.environ.get("COMPACT_MODEL") == "1"
    clock_period_ns = 14 if resident_lanes == 1 else 25
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.host_sck.value = 0
    dut.host_mosi.value = 0
    dut.host_cs_n.value = 1
    cocotb.start_soon(Clock(dut.clk, clock_period_ns, unit="ns").start())
    await ClockCycles(dut.clk, 8)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 150)
    host = Host(dut)
    assert await host.read(0) == 4
    await host.write(0, 2)
    assert await host.read(0) == 0x44
    await host.write(0, 4)

    rng = random.Random(17)
    edges_per_neuron = 4 if compact else 8
    neurons = [
        Neuron(
            edges=tuple((rng.randrange(64), rng.choice((-1, 0, 1))) for _ in range(edges_per_neuron)),
            threshold=rng.randrange(1, 256 if compact else 180),
            gain=rng.randrange(16 if compact else 128), leak=rng.randrange(8),
            bias=rng.randrange(-128, 128) if compact else rng.randrange(-250, 200),
            channel=rng.randrange(16), input_sign=rng.choice((-1, 0, 1)),
            input_gain=rng.randrange(8 if compact else 256),
        )
        for _ in range(64)
    ]
    # Force observable excitatory and inhibitory recurrence across the last row.
    gain = 15 if compact else 127
    neurons[0] = Neuron(((63, 1),) * edges_per_neuron,
                        threshold=25 if compact else 100, gain=gain, leak=0,
                        input_gain=7 if compact else 150)
    neurons[1] = Neuron(((63, -1),) * edges_per_neuron,
                        threshold=200, gain=gain, leak=0, input_gain=0)
    neurons[63] = Neuron((), threshold=1, leak=0, input_gain=2)
    image = encode_stream_model(neurons) if streaming else encode(neurons, 8)
    base = 131072 - len(image)
    for offset, value in enumerate(image):
        dut.u_memory.mem[base + offset].value = value

    async def set_address(address):
        for byte in range(3):
            await host.write(0x10 + byte, (address >> (8 * byte)) & 0xff)

    async def select_model(address):
        await host.write(0, 4)
        await set_address(address)
        await host.write(0, 1)
        for _ in range(30):
            status = await host.read(0)
            if status & 8:
                break
            await ClockCycles(dut.clk, 1000)
        else:
            raise AssertionError("No model-selection completion")
        return status

    async def write_first_byte(value):
        await set_address(base)
        await host.write(0x13, value)
        assert await host.read(0x10, 3) == [((base + 1) >> shift) & 0xff for shift in (0, 8, 16)]

    # Repair one byte through the host port before selecting the model.
    dut.u_memory.mem[base].value = 0
    await write_first_byte(image[0])
    assert await host.read(0) == 0x24
    assert await select_model(base + 1) == 0x0c
    assert await host.read(3) == 1
    if compact:
        # Each value is legal in a full model but exceeds a compact field.
        unsupported = {4: 0x40, 513: 1, 515: 1, 516: 16, 519: 8}
        for offset, value in unsupported.items():
            dut.u_memory.mem[base + offset].value = value
            assert await select_model(base) == 0x0c
            assert await host.read(3) == 2
            dut.u_memory.mem[base + offset].value = image[offset]
    assert await select_model(base) == 0x0e
    assert await host.read(3) == 0
    await host.write(0, 4)

    async def measure_step():
        await RisingEdge(dut.dut.busy)
        accepted = get_sim_time(unit="ns")
        await FallingEdge(dut.dut.busy)
        return (get_sim_time(unit="ns") - accepted) // clock_period_ns

    def count_bus_edges():
        counts = {"clocks": 0, "bursts": 0, "clock_gaps": 0}

        async def watch_clock():
            previous_edge = None
            while True:
                await RisingEdge(dut.u_memory.sck)
                edge = get_sim_time(unit="ns")
                if previous_edge is not None and edge - previous_edge != 50:
                    counts["clock_gaps"] += 1
                previous_edge = edge
                counts["clocks"] += 1

        async def watch_select():
            while True:
                await FallingEdge(dut.u_memory.cs_n)
                counts["bursts"] += 1

        return counts, [cocotb.start_soon(watch_clock()), cocotb.start_soon(watch_select())]

    if streaming:
        membrane_bank = dut.dut.streaming.core.membranes
    elif resident_lanes == 1 and os.environ.get("TALOS2B_IHP_SRAM_MODELS"):
        lane = dut.dut.resident.core.resident_model.bank[0].datapath
        macro = lane.membranes.ihp.bank.sram
        membrane_bank = macro.i_SRAM_2P_behavioral_bm_bist.mem_arr
    else:
        membrane_bank = None

    async def run_step(frame):
        await host.write(0, 4)
        await host.write(1, frame & 0xff)
        await host.write(2, frame >> 8)
        timing = cocotb.start_soon(measure_step())
        counts, monitors = count_bus_edges()
        await host.write(0, 2)
        cycles = await timing
        await Timer(1, unit="ns")
        for monitor in monitors:
            monitor.cancel()
        assert int(dut.uio_out.value) & 0x09 == 0x08
        committed_membranes = None
        if membrane_bank is not None:
            committed_membranes = [int(membrane_bank[i].value) & 0xffff for i in range(64)]
        result = int.from_bytes(bytes(await host.read(8, 8)), "little")
        return cycles, counts, result, committed_membranes

    oracle = Network(neurons)
    measured = set()
    for frame in (1, 0x8000, 0, 0xffff, *(rng.randrange(65536) for _ in range(16))):
        cycles, counts, result, committed_membranes = await run_step(frame)
        measured.add(cycles)
        membranes, spikes = oracle.step(frame)
        assert result == sum(spike << index for index, spike in enumerate(spikes))
        assert await host.read(0) == 0x16
        if committed_membranes is not None:
            assert committed_membranes == [membrane & 0xffff for membrane in membranes]
        if streaming:
            assert 3860 <= cycles < 3880
            assert counts == {"clocks": 1930, "bursts": 1, "clock_gaps": 0}
        else:
            assert cycles == {1: 70, 2: 38}[resident_lanes]
            assert counts == {"clocks": 0, "bursts": 0, "clock_gaps": 0}

    if streaming:
        # A corrupt edge near the end aborts the burst and hides partial state.
        last_edge = base + len(image) - 2
        dut.u_memory.mem[last_edge].value = 0xc0
        old_spikes = result
        _, _, result, _ = await run_step(1)
        assert result == old_spikes
        assert await host.read(0) == 0x14
        assert await host.read(3) == 2
        dut.u_memory.mem[last_edge].value = image[-2]
        assert await select_model(base) == 0x0e
        _, _, result, _ = await run_step(1)
        _, spikes = Network(neurons).step(1)
        assert result == sum(spike << index for index, spike in enumerate(spikes))

        # An upload within the selected image requires reselection to start.
        await host.write(0, 4)
        await write_first_byte(image[0])
        assert await host.read(0) == 0x24
        await host.write(0, 2)
        assert await host.read(0) == 0x64

    dut._log.info("Streaming=%s, step cycles=%s", streaming, sorted(measured))
    dut.ena.value = 0
    await ClockCycles(dut.clk, 5)
    assert int(dut.uio_oe.value) == 0


@pytest.mark.parametrize(("streaming", "resident_lanes", "compact"),
                         [(1, 2, False), (0, 2, False), (0, 1, False), (0, 1, True)])
def test_tt_rtl(streaming, resident_lanes, compact):
    runner = get_runner("icarus")
    build = ROOT / "build" / f"talos2b_project_{streaming}_{resident_lanes}_{int(compact)}"
    sources = [
        ROOT / "src" / name for name in (
            "talos2b_project.v", "talos2b_load_once.v", "talos2b_step_core.v",
            "talos2b_stream.v", "lif_update.v", "host_spi.v", "spi_ram.v",
        )
    ]
    defines = {}
    macro_dir = os.environ.get("TALOS2B_IHP_SRAM_MODELS")
    if compact and not macro_dir:
        pytest.skip("The compact variant requires the IHP functional SRAM models")
    if not streaming and resident_lanes == 1 and macro_dir:
        defines = {"TALOS2B_IHP_SRAM": 1, "FUNCTIONAL": 1}
        if compact:
            defines["TALOS2B_COMPACT_MODEL"] = 1
        sources += [ROOT / "src/talos2b_ihp_sram.v"]
        sources += [Path(macro_dir) / name for name in (
            "RM_IHPSG13_1P_64x64_c2_bm_bist.v",
            "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
            "RM_IHPSG13_2P_64x22_c2_bm_bist.v",
            "RM_IHPSG13_2P_core_behavioral_bm_bist_ideal.v",
        )]
    runner.build(
        sources=[*sources, ROOT / "test/spi_sram_model.v", ROOT / "test/tb_talos2b_project.v"],
        defines=defines,
        hdl_toplevel="tb_talos2b_project", build_dir=build, always=True,
        parameters={"STREAM_MODEL": streaming, "RESIDENT_LANES": resident_lanes},
    )
    runner.test(
        hdl_toplevel="tb_talos2b_project", test_module="test_talos2b_project",
        test_dir=ROOT / "test", build_dir=build, results_xml=str(build / "results.xml"),
        extra_env={
            "STREAM_MODEL": str(streaming), "RESIDENT_LANES": str(resident_lanes),
            "COMPACT_MODEL": str(int(compact)),
        },
    )
