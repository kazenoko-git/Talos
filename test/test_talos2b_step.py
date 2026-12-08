"""Bit-exact checks for the banked Talos 2B step engine."""
import os
from pathlib import Path
import random
import sys

import cocotb
from cocotb.triggers import Timer
from cocotb_tools.runner import get_runner
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from software.reference.spiking_image import encode
from software.reference.spiking_oracle import Network, Neuron


@cocotb.test()
async def matches_oracle(dut):
    lanes = len(dut.inspect_membranes) // 16

    async def tick():
        dut.clk.value = 0
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")

    async def load_row(neuron, config, membrane, rejected=False):
        dut.load.value = 1
        dut.load_neuron.value = neuron
        dut.load_config.value = config
        dut.load_membrane.value = membrane
        await Timer(1, unit="ns")
        assert bool(dut.load_rejected.value) == rejected
        await tick()
        dut.load.value = 0

    async def launch(frame):
        dut.start.value = 1
        dut.events.value = frame
        await tick()
        dut.start.value = 0

    for signal in ("rst_n", "clk", "invalidate_model", "load", "load_neuron", "load_config",
                   "load_membrane", "start", "events", "inspect_row"):
        getattr(dut, signal).value = 0

    rng = random.Random(582)
    neurons = [
        Neuron(
            edges=tuple((rng.randrange(64), rng.choice((-1, 0, 1))) for _ in range(8)),
            threshold=rng.choice((1, 10, 30, 200, 32767)),
            gain=rng.randrange(128),
            leak=rng.randrange(8),
            bias=rng.choice((-32768, -7, 0, 9, 32767)),
            channel=rng.randrange(16),
            input_sign=rng.choice((-1, 0, 1)),
            input_gain=rng.randrange(256),
        )
        for _ in range(64)
    ]
    # Exercise both signs at the full eight-edge current, with recurrence
    # crossing the first and last rows and observing only the previous step.
    neurons[0] = Neuron((), threshold=1, leak=0, input_gain=255)
    neurons[1] = Neuron(((0, -1),) * 8, threshold=32767, gain=127, leak=0)
    neurons[63] = Neuron(((0, 1),) * 8, threshold=1000, gain=127, leak=0, input_gain=0)

    oracle = Network(neurons)
    oracle.v = [rng.choice((-32768, -7, 0, 7, 32767)) for _ in neurons]
    oracle.v[0] = oracle.v[1] = oracle.v[63] = 0
    image = encode(neurons, 8, oracle.v)
    configs = [
        int.from_bytes(image[512 + 8*i:520 + 8*i] + image[8*i:8*i + 8], "little")
        for i in range(64)
    ]

    await tick()
    dut.rst_n.value = 1
    await launch(0)
    assert not int(dut.busy.value)

    for neuron, config in enumerate(configs):
        await load_row(neuron, config, oracle.v[neuron])
    for invalid_bit in (15, 39, 43, 54):
        await load_row(63, configs[63] | (1 << invalid_bit), 0, rejected=True)
    await load_row(63, configs[63] | (3 << 70), 0, rejected=True)
    await load_row(63, configs[63] & ~0xffff, 0, rejected=True)
    await launch(0)
    assert not int(dut.busy.value)
    await load_row(63, configs[63], oracle.v[63])

    expected_cycles = {1: 70, 2: 38, 4: 22}[lanes]
    frames = [1, 0, 1, 1, 0, 0] + [rng.randrange(1 << 16) for _ in range(250)]
    for frame in frames:
        membranes, spikes = oracle.step(frame)
        old_spikes = int(dut.spikes.value)
        await launch(frame)
        assert int(dut.busy.value) and not int(dut.done.value)
        dut.events.value = frame ^ 0xffff
        dut.start.value = 1
        dut.load.value = 1
        for cycle in range(1, expected_cycles + 1):
            await tick()
            dut.start.value = 0
            dut.load.value = 0
            if cycle < expected_cycles:
                assert int(dut.busy.value) and not int(dut.done.value)
                assert int(dut.spikes.value) == old_spikes
        assert not int(dut.busy.value) and int(dut.done.value)
        assert int(dut.spikes.value) == sum(spike << i for i, spike in enumerate(spikes))
        for row in range(64 // lanes):
            dut.inspect_row.value = row
            await tick()
            assert not int(dut.done.value)
            word = int(dut.inspect_membranes.value)
            expected = sum((membranes[row*lanes + lane] & 0xffff) << (16*lane)
                           for lane in range(lanes))
            assert word == expected, (row, word, expected)

    # Accept the next step on the first clock after completion.
    await launch(0)
    for _ in range(expected_cycles):
        await tick()
    assert int(dut.done.value)
    await launch(0)
    assert int(dut.busy.value) and not int(dut.done.value)
    dut.rst_n.value = 0
    await tick()
    dut.rst_n.value = 1
    await launch(0)
    assert not int(dut.busy.value)
    assert int(dut.spikes.value) == 0
    dut._log.info("%d lanes: %d cycles per step, %d membrane/spike pairs checked",
                  lanes, expected_cycles, len(frames) * 64)


@pytest.mark.parametrize("lanes", (1, 2, 4))
def test_step_runner(lanes):
    runner = get_runner(os.environ.get("SIM", "icarus"))
    build = ROOT / "build" / f"talos2b_step_{lanes}"
    runner.build(
        sources=[ROOT / "src/lif_update.v", ROOT / "src/talos2b_step_core.v"],
        hdl_toplevel="talos2b_step_core",
        parameters={"LANES": lanes},
        build_dir=build,
        always=True,
        timescale=("1ns", "1ps"),
    )
    runner.test(
        hdl_toplevel="talos2b_step_core",
        test_module="test_talos2b_step",
        test_dir=ROOT / "test",
        build_dir=build,
        results_xml=str(build / "results.xml"),
    )
