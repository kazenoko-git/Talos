# Shared 64×8 image through quad-SPI RTL

The test passed on 27 November 2026 in 436.69 seconds. All 1,606 steps matched the scalar oracle for the complete 64-bit spike bitmap and all 64 membrane values. This verifies 102,784 individual neuron updates. Every byte in the uploaded 1,152-byte image matched the SPI readback.

All eight clean tasks scored 2/2 on the replay. XOR also scored 2/2 for each of the first-marker-only, second-marker-only, and no-marker cases. All 22 predictions were identical between RTL and software. Detailed outputs and readout scores are in `results.json`.

The frozen image is copied from the latest first-marker bank experiment. Its SHA-256 is `9b1ea257a58fb12e97ea252f2a724d3efe6ef98f9e0586d0250837f8c25d4d2c`. All test inputs and host readouts are committed under `test/fixtures/`.

The simulation instantiates 64 neurons, eight incoming slots, disabled cache, and the quad-SPI SRAM controller with its behavioral external SRAM. The core clock is 40 MHz. The host SPI interface uploads every image byte and reads every byte back before starting the workload. Each step compares the full spike bitmap read over host SPI and all 64 membrane values written through the quad-SPI interface with the independent scalar reference.

The replay covers two independently generated episodes for each of the eight tasks, with both labels represented. It adds six XOR episodes with just the first marker, just the second marker, or neither marker. Each episode has 72 input steps and one final idle step for the on-chip XOR result. This gives 22 episodes and 1,606 checked network steps.

The benchmark scorer uses the prior task readouts. XOR reads neuron 63's final spike. Order compares the two cue-latch counts. Coincidence compares detector spike timestamps. Other tasks use ridge readouts fitted on training and validation data before this RTL test. Those readouts run on the host.

To reproduce from the repository root:

```sh
.venv/bin/python -m pytest -q test/test_shared_image_rtl.py
PYTHONPATH=. .venv/bin/python scripts/score_shared_image_rtl.py
```

The functional RTL replay checks a representative sample of the synthetic benchmarks. The earlier 30,000-episode accuracy estimates were software-model measurements. The SRAM model verifies bus framing and transfers. Board electrical timing and physical-device behavior require hardware validation.
