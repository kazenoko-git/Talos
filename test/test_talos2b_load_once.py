"""Exercise Talos 2B upload, load and resident steps over the real SQI RTL."""
from pathlib import Path
import random
import sys

import cocotb
from cocotb.triggers import Timer
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from software.reference.spiking_image import encode
from software.reference.spiking_oracle import Network, Neuron


@cocotb.test()
async def loads_and_steps(dut):
    base = 128 * 1024 - 1152
    cycles = 0

    async def tick():
        nonlocal cycles
        dut.clk.value = 0
        await Timer(12, unit="ns")
        dut.clk.value = 1
        await Timer(13, unit="ns")
        cycles += 1

    async def wait_for(signal, budget=24000):
        for _ in range(budget):
            if int(signal.value):
                return
            await tick()
        raise AssertionError(f"Timeout waiting for {signal._name}")

    async def upload(address, value):
        await wait_for(dut.upload_ready, 200)
        dut.upload_addr.value = address
        dut.upload_data.value = value
        dut.upload_valid.value = 1
        await tick()
        dut.upload_valid.value = 0
        assert int(dut.busy.value)
        await wait_for(dut.upload_done, 100)
        assert not int(dut.busy.value)

    async def load(address, expected_error=0):
        dut.load_model.value = 1
        dut.model_base.value = address
        # An asserted START cannot bypass a simultaneously requested load.
        dut.start.value = 1
        await tick()
        dut.load_model.value = 0
        dut.start.value = 0
        begin = cycles
        if address == base:
            assert not int(dut.model_ready.value)
            assert int(dut.busy.value)
            dut.start.value = 1
            dut.upload_valid.value = 1
            dut.model_base.value = 0
            await tick()
            assert not int(dut.upload_ready.value)
            dut.start.value = 0
            dut.upload_valid.value = 0
        await wait_for(dut.load_done)
        assert not int(dut.busy.value)
        assert int(dut.load_error.value) == expected_error
        assert int(dut.ram_cs_n.value) and not int(dut.ram_sck.value)
        return cycles - begin

    def assert_bus_idle():
        assert int(dut.ram_cs_n.value) == 1
        assert int(dut.ram_sck.value) == 0
        assert int(dut.ram_qoe.value) == 0

    async def step(oracle, frame):
        expected_membranes, expected_spikes = oracle.step(frame)
        dut.events.value = frame
        dut.start.value = 1
        await tick()
        dut.start.value = 0
        assert int(dut.busy.value)
        for elapsed in range(1, 39):
            await tick()
            assert_bus_idle()
            assert int(dut.step_done.value) == (elapsed == 38)
        assert not int(dut.busy.value)
        assert int(dut.spikes.value) == sum(bit << i for i, bit in enumerate(expected_spikes))
        for row in range(32):
            dut.inspect_row.value = row
            await tick()
            assert_bus_idle()
            low, high = expected_membranes[2*row:2*row + 2]
            assert int(dut.inspect_membranes.value) == (low & 0xffff) | ((high & 0xffff) << 16)

    for signal in ("clk", "rst_n", "upload_valid", "upload_addr", "upload_data",
                   "load_model", "model_base", "start", "events", "inspect_row"):
        getattr(dut, signal).value = 0
    await tick()
    dut.rst_n.value = 1
    dut.start.value = 1
    await tick()
    dut.start.value = 0
    assert not int(dut.busy.value) and not int(dut.model_ready.value)
    await wait_for(dut.upload_ready, 200)
    await load(base + 1, expected_error=1)

    rng = random.Random(23)
    neurons = [
        Neuron(
            edges=tuple((rng.randrange(64), rng.choice((-1, 0, 1))) for _ in range(8)),
            threshold=rng.randrange(1, 200),
            bias=rng.randrange(-60, 61),
            gain=rng.randrange(128),
            leak=rng.randrange(8),
            channel=rng.randrange(16),
            input_sign=rng.choice((-1, 0, 1)),
            input_gain=rng.randrange(256),
        )
        for _ in range(64)
    ]
    initial = [rng.randrange(-32768, 32768) for _ in neurons]
    image = encode(neurons, 8, initial)
    for offset, data in enumerate(image):
        await upload(base + offset, data)

    load_cycles = await load(base)
    assert int(dut.model_ready.value) and int(dut.spikes.value) == 0
    oracle = Network(neurons)
    oracle.v = initial.copy()
    for frame in (0, 0xffff, 1, 0x8000):
        await step(oracle, frame)
    assert int(dut.spikes.value) != 0

    # A rejected address preserves the running model; modifying SRAM while
    # idle also leaves the resident configuration and recurrence intact.
    await load(base + 1, expected_error=1)
    assert int(dut.model_ready.value)
    last_edge = 63 * 8
    await upload(base + last_edge, 0xc0)
    await step(oracle, 0xffff)

    # Failed in-range reload hides the partially loaded model, even if all
    # earlier rows were valid in both the original and the replacement.
    await load(base, expected_error=2)
    assert not int(dut.model_ready.value) and int(dut.spikes.value) == 0
    dut.start.value = 1
    await tick()
    dut.start.value = 0
    assert not int(dut.busy.value)
    assert_bus_idle()

    await upload(base + last_edge, image[last_edge])
    assert await load(base) == load_cycles
    assert int(dut.model_ready.value) and int(dut.spikes.value) == 0
    oracle = Network(neurons)
    oracle.v = initial.copy()
    await step(oracle, 0xffff)

    # Reset during another load aborts and reinitializes the existing SQI
    # device, which retains its data and starts out in its previous bus mode.
    dut.load_model.value = 1
    await tick()
    dut.load_model.value = 0
    for _ in range(17):
        await tick()
    dut.rst_n.value = 0
    await tick()
    dut.rst_n.value = 1
    await tick()
    assert not int(dut.model_ready.value)
    await load(base)
    assert int(dut.model_ready.value)
    oracle = Network(neurons)
    oracle.v = initial.copy()
    await step(oracle, 0)
    dut._log.info("SQI model load: %d core cycles, then 38 cycles per bus-idle step", load_cycles)


def test_load_once_runner():
    runner = get_runner("icarus")
    build = ROOT / "build" / "talos2b_load_once"
    runner.build(
        sources=[
            *(ROOT / "src" / name for name in (
                "lif_update.v", "talos2b_step_core.v", "talos2b_load_once.v", "spi_ram.v")),
            ROOT / "test/spi_sram_model.v",
            ROOT / "test/tb_talos2b_load_once.v",
        ],
        hdl_toplevel="tb_talos2b_load_once",
        build_dir=build,
        always=True,
    )
    runner.test(
        hdl_toplevel="tb_talos2b_load_once",
        test_module="test_talos2b_load_once",
        test_dir=ROOT / "test",
        build_dir=build,
        results_xml=str(build / "results.xml"),
    )
