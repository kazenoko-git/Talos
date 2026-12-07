"""Pin-level Tiny Tapeout host and external SRAM integration for Talos 2B."""
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from cocotb_tools.runner import get_runner

from test_spiking_system import Host
from software.reference.spiking_image import encode
from software.reference.spiking_oracle import Network, Neuron

ROOT = Path(__file__).resolve().parents[1]


@cocotb.test()
async def load_and_step_through_pins(dut):
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.host_sck.value = 0
    dut.host_mosi.value = 0
    dut.host_cs_n.value = 1
    cocotb.start_soon(Clock(dut.clk, 25, unit="ns").start())
    await ClockCycles(dut.clk, 8)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 150)
    host = Host(dut)
    assert await host.read(0) == 4
    await host.write(0, 2)  # No resident model yet.
    assert await host.read(0) == 0x44
    await host.write(0, 4)

    neurons = [
        Neuron(edges=(((index + 1) % 64, 1),), threshold=6, gain=6,
               channel=index % 16, input_gain=8)
        for index in range(64)
    ]
    image = encode(neurons, 8)
    base = 0x11000
    for offset, value in enumerate(image):
        dut.u_memory.mem[base + offset].value = value

    async def set_address(address):
        for byte in range(3):
            await host.write(0x10 + byte, (address >> (8 * byte)) & 0xff)

    # Repair one edge via the host write and test auto-increment.
    dut.u_memory.mem[base].value = 0xc0
    await set_address(base)
    await host.write(0x13, image[0])
    assert await host.read(0) == 0x24
    assert await host.read(0x10, 3) == [1, 0x10, 1]
    await host.write(0, 4)
    await set_address(base)
    await host.write(0, 1)
    for _ in range(30):
        status = await host.read(0)
        if status & 8:
            break
        await ClockCycles(dut.clk, 1000)
    else:
        raise AssertionError("No model-load completion")
    assert status == 0x0e
    assert await host.read(3) == 0
    await host.write(0, 4)

    oracle = Network(neurons)
    for frame in (1, 0x8000, 0, 0xffff):
        await host.write(1, frame & 0xff)
        await host.write(2, frame >> 8)
        await host.write(0, 2)
        assert await host.read(0) == 0x16
        result = int.from_bytes(bytes(await host.read(8, 8)), "little")
        _, spikes = oracle.step(frame)
        assert result == sum(spike << index for index, spike in enumerate(spikes))
        assert int(dut.uio_out.value) & 0x09 == 0x08
        await host.write(0, 4)

    dut.ena.value = 0
    await ClockCycles(dut.clk, 5)
    assert int(dut.uio_oe.value) == 0


def test_tt_rtl():
    runner = get_runner("icarus")
    build = ROOT / "build/talos2b_project"
    sources = [
        ROOT / "src" / name for name in (
            "talos2b_project.v", "talos2b_load_once.v", "talos2b_step_core.v",
            "lif_update.v", "host_spi.v", "spi_ram.v"
        )
    ]
    runner.build(
        sources=[*sources, ROOT / "test/spi_sram_model.v", ROOT / "test/tb_talos2b_project.v"],
        hdl_toplevel="tb_talos2b_project", build_dir=build, always=True,
    )
    runner.test(
        hdl_toplevel="tb_talos2b_project", test_module="test_talos2b_project",
        test_dir=ROOT / "test", build_dir=build, results_xml=str(build / "results.xml"),
    )
