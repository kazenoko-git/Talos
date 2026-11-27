"""Verify the frozen shared 64×8 image through host SPI and quad SRAM pins."""
import hashlib
import json
import struct
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from cocotb_tools.runner import get_runner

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
    fixture = json.loads((FIXTURES / "shared64x8_episodes.json").read_text())
    assert hashlib.sha256(image).hexdigest() == fixture["image_sha256"]
    d.clk.value = 0
    d.rst_n.value = 0
    d.host_sck.value = 0
    d.host_cs_n.value = 1
    d.host_mosi.value = 0
    cocotb.start_soon(Clock(d.clk, 25, unit="ns").start())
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
    assert int(d.u_memory.quad.value) == 1
    report = []
    for episode in fixture["episodes"]:
        await host.write(0, 8)
        await host.write(0, 2)
        assert (await host.wait_idle()) & 4
        net = Network(decode_image(image))
        counts = [0] * 64
        frames = episode["frames"] + [0]  # Final XOR output is sampled at step 73.
        for step, frame in enumerate(frames):
            membrane, spikes = net.step(frame)
            await host.write(1, frame & 255)
            await host.write(2, frame >> 8)
            await host.write(0, 1)
            # Poll infrequently while computation runs at the real quad divider.
            await ClockCycles(d.clk, 23400)
            status = await host.wait_idle()
            assert status & 8 and not status & 32
            packed = await host.read(8, 8)
            expected = sum(value << i for i, value in enumerate(spikes))
            assert int.from_bytes(bytes(packed), "little") == expected, (episode["task"], step)
            # Inspect the behavioral SRAM after the actual SQI writeback.
            raw = bytes(int(d.u_memory.mem[1024 + i].value) for i in range(128))
            assert struct.unpack("<64h", raw) == membrane, (episode["task"], step)
            counts = [a + b for a, b in zip(counts, spikes)]
            await host.write(0, 8)
        report.append(dict(task=episode["task"], label=episode["label"],
                           xor_output=net.spikes[63], spike_counts=counts))
        d._log.info("Verified %s label %s", episode["task"], episode["label"])
    path = ROOT / "reports/shared-image-rtl/results.json"
    path.write_text(json.dumps(dict(image_sha256=fixture["image_sha256"],
                                    clock_hz=40000000, episodes=report,
                                    steps=len(report) * 73, exact_spikes=True,
                                    exact_membranes=True), indent=2) + "\n")


def test_shared_runner():
    runner = get_runner("icarus")
    build = ROOT / "build/shared_image_rtl"
    sources = [ROOT / "src" / name for name in
               ("lif_update.v", "spiking_engine.v", "spi_ram.v", "host_spi.v", "talos_spiking_core.v")]
    sources += [ROOT / "test/spi_sram_model.v", ROOT / "test/tb_spiking_system.v"]
    runner.build(sources=sources, hdl_toplevel="tb_spiking_system",
                 parameters=dict(NEURONS=64, FANIN=8, CACHE_NEURONS=0, RAM_QUAD=1),
                 build_dir=build, always=True, timescale=("1ns", "1ps"))
    runner.test(hdl_toplevel="tb_spiking_system", test_module="test_shared_image_rtl",
                test_dir=ROOT / "test", build_dir=build, results_xml=str(build / "results.xml"))
