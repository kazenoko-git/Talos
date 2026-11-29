"""Exercise the actual submission's pins against both RTL and routed gates."""
import struct
import os
import json
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

from test_spiking_system import Host
from software.reference.spiking_image import encode
from software.reference.spiking_oracle import Network, Neuron


@cocotb.test()
async def programmed_spiking_submission(d):
    d.clk.value = 0
    d.rst_n.value = 0
    d.ena.value = 1
    d.host_sck.value = 0
    d.host_mosi.value = 0
    d.host_cs_n.value = 1
    config_path = Path(__file__).resolve().parents[1] / "src/config.json"
    default_period = json.loads(config_path.read_text())["CLOCK_PERIOD"]
    period_ns = float(os.environ.get("TALOS_CORE_PERIOD_NS", default_period))
    high_ns = (round(period_ns * 1000) // 2) / 1000
    cocotb.start_soon(Clock(d.clk, period_ns, unit="ns", period_high=high_ns).start())
    await ClockCycles(d.clk, 10)
    d.rst_n.value = 1
    await ClockCycles(d.clk, 400)
    host = Host(d)
    assert await host.read(6, 2) == [64, 8]
    assert await host.read(0x25) == 0x21

    # Full-size programmed model with excitation, inhibition and varied leaks.
    neurons = [Neuron(edges=(((i + 63) % 64, 1), ((i + 1) % 64, -1)),
                      threshold=32 + i % 7, gain=3, leak=1 + i % 5,
                      bias=i % 3 - 1, channel=i % 16, input_gain=40)
               for i in range(64)]
    image = encode(neurons, 8)
    for address, value in enumerate(image):
        await host.mem_write(address, value)
    for address, value in enumerate(image):
        assert await host.mem_read(address) == value, ("image", address)
    await host.write(0, 8)
    await host.write(0, 2)
    assert await host.wait_idle() & 4
    oracle = Network(neurons)
    for frame in (0x0001, 0x8000, 0x0101, 0, 0xFFFF):
        membrane, spikes = oracle.step(frame)
        await host.write(1, frame & 255)
        await host.write(2, frame >> 8)
        await host.write(0, 1)
        assert await host.wait_idle() & 8
        actual = bytes(await host.read(8, 8))
        assert int.from_bytes(actual, "little") == sum(s << i for i, s in enumerate(spikes))
        # Diagnostic SRAM access is allowed only after acknowledging the result.
        await host.write(0, 8)
        raw = bytes([await host.mem_read(1024 + i) for i in range(128)])
        assert struct.unpack("<64h", raw) == membrane
        assert await host.read(4) == oracle.steps
        await host.write(0, 8)
    # Reset the chip while SRAM retains its contents and quad bus mode.
    d.rst_n.value = 0
    await ClockCycles(d.clk, 10)
    d.rst_n.value = 1
    await ClockCycles(d.clk, 400)
    assert await host.read(6, 2) == [64, 8]
    assert await host.mem_read(519) == image[519]
    d.ena.value = 0
    await ClockCycles(d.clk, 5)
    assert int(d.uio_oe.value) == 0
    d._log.info("64x8 submission: all spikes and membranes match at 40 MHz")
