"""Verify the frozen shared 64×8 image through host SPI and quad SRAM pins."""
import hashlib
import json
import os
import struct
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Timer
from cocotb_tools.runner import get_runner
from cocotb.utils import get_sim_time

from test_spiking_system import Host
from software.reference.spiking_oracle import Network, Neuron

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "test/fixtures"


def decode_image(image):
    neurons = []
    for i in range(64):
        threshold, bias, gain, leak, mapping, drive = struct.unpack_from("<HhBBBB", image, 512 + i * 8)
        signs = {0: 0, 1: 1, 2: -1}
        edges = tuple((value & 63, signs[value >> 6]) for value in image[i * 8:(i + 1) * 8])
        neurons.append(Neuron(edges, threshold, gain, leak, bias, mapping & 15,
                              signs[mapping >> 4], drive))
    return neurons


@cocotb.test()
async def shared_image(d):
    image = (FIXTURES / "shared64x8.bin").read_bytes()
    fixture_path = Path(os.environ.get("SHARED_EPISODES", FIXTURES / "shared64x8_episodes.json"))
    if not fixture_path.is_absolute():
        fixture_path = ROOT / fixture_path
    fixture = json.loads(fixture_path.read_text())
    assert hashlib.sha256(image).hexdigest() == fixture["image_sha256"]
    d.clk.value = 0
    d.rst_n.value = 0
    d.host_sck.value = 0
    d.host_cs_n.value = 1
    d.host_mosi.value = 0
    cocotb.start_soon(Clock(d.clk, 25, unit="ns", impl="gpi").start())
    await ClockCycles(d.clk, 5)
    d.rst_n.value = 1
    await ClockCycles(d.clk, 400)
    host = Host(d)
    assert await host.read(6, 2) == [64, 8]
    # Upload every byte through the host interface, exercising the SQI writer.
    for address, value in enumerate(image):
        await host.mem_write(address, value)
    for address, value in enumerate(image):
        assert await host.mem_read(address) == value
    memory = d.u_fpga.u_memory if os.environ.get("SHARED_FPGA", "0") == "1" else d.u_memory
    assert int(memory.quad.value) == 1
    report = []
    step_times_ns = []
    for episode in fixture["episodes"]:
        await host.write(0, 8)
        await host.write(0, 2)
        assert (await host.wait_idle()) & 4
        net = Network(decode_image(image))
        counts = [0] * 64
        history = []
        membrane_at_query = None
        frames = episode["frames"] + [0]  # Final XOR output is sampled at step 73.
        for step, frame in enumerate(frames):
            begin_ns = get_sim_time(unit="ns")
            membrane, spikes = net.step(frame)
            await host.write(1, frame & 255)
            await host.write(2, frame >> 8)
            await host.write(0, 1)
            # Poll infrequently while computation runs at the real quad divider.
            # Let the simulator run the unchanged clock and SRAM logic without
            # waking Python on every core edge during this fixed delay.
            await Timer(23400 * 25, unit="ns")
            status = await host.wait_idle()
            assert status & 8 and not status & 32
            packed = await host.read(8, 8)
            expected = sum(value << i for i, value in enumerate(spikes))
            assert int.from_bytes(bytes(packed), "little") == expected, (episode["task"], step)
            # Inspect the behavioral SRAM after the actual SQI writeback.
            raw = bytes(int(memory.mem[1024 + i].value) for i in range(128))
            assert struct.unpack("<64h", raw) == membrane, (episode["task"], step)
            actual_spikes = [(packed[i // 8] >> (i % 8)) & 1 for i in range(64)]
            history.append(actual_spikes)
            counts = [a + b for a, b in zip(counts, actual_spikes)]
            if step == 71:
                membrane_at_query = list(struct.unpack("<64h", raw))
            await host.write(0, 8)
            step_times_ns.append(float(get_sim_time(unit="ns") - begin_ns))
        report.append(dict(task=episode["task"], label=episode["label"],
                           xor_output=history[-1][63], spike_counts=counts,
                           membrane_at_query=membrane_at_query,
                           spike_history_hex=[format(sum(b << i for i, b in enumerate(frame)), "016x")
                                              for frame in history]))
        d._log.info("Verified %s label %s", episode["task"], episode["label"])
    path = Path(os.environ.get("SHARED_REPORT", ROOT / "reports/shared-image-rtl/results.json"))
    if not path.is_absolute():
        path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(image_sha256=fixture["image_sha256"],
                                    clock_hz=40000000, fixture_sha256=hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
                                    episodes=report,
                                    steps=len(report) * 73, exact_spikes=True,
                                    exact_membranes=True,
                                    protocol_step_ns=dict(minimum=min(step_times_ns),
                                                          maximum=max(step_times_ns),
                                                          mean=sum(step_times_ns) / len(step_times_ns)),
                                    timing_scope="Simulated host SPI at 2.5 MHz, core at 40 MHz; includes input/start, fixed compute wait, status/spike reads and acknowledge. Excludes physical MCU/software delays and diagnostic membrane SPI reads."), indent=2) + "\n")


def test_shared_runner():
    simulator = os.environ.get("SIM", "icarus")
    runner = get_runner(simulator)
    fpga = os.environ.get("SHARED_FPGA", "0") == "1"
    wrapper = fpga or os.environ.get("SHARED_WRAPPER", "0") == "1"
    top = "tb_fpga_system" if fpga else "tb_submission_system" if wrapper else "tb_spiking_system"
    build = ROOT / "build" / (top + "_" + simulator + os.environ.get("SHARED_SHARD", ""))
    sources = [ROOT / "src" / name for name in
               ("lif_update.v", "spiking_engine.v", "spi_ram.v", "host_spi.v", "talos_spiking_core.v")]
    sources += [ROOT / ("fpga/fabricfox/sram_emulator.v" if fpga else "test/spi_sram_model.v"), ROOT / ("test/" + top + ".v")]
    if fpga:
        sources.append(ROOT / "fpga/fabricfox/top.v")
    if wrapper:
        sources.append(ROOT / "src/project.v")
    runner.build(sources=sources, hdl_toplevel=top,
                 parameters={} if wrapper else dict(NEURONS=64, FANIN=8, CACHE_NEURONS=0, RAM_QUAD=1),
                 build_args=["-Wno-fatal"] if simulator == "verilator" else [],
                 build_dir=build, always=True, timescale=("1ns", "1ps"))
    runner.test(hdl_toplevel=top, test_module="test_shared_image_rtl",
                test_dir=ROOT / "test", build_dir=build, results_xml=str(build / "results.xml"))
