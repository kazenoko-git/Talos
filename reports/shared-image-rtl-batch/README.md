# Expanded shared-image RTL benchmark replay

All 704 episodes passed in the 64×8 quad-SPI RTL simulation. All 51,392 steps matched the independent scalar software reference for the entire 64-bit spike vector and all 64 membrane values, covering 3,289,088 neuron updates. All 704 final benchmark predictions matched between RTL and software.

The SRAM image is identical to the earlier shared-image replay, SHA-256 `9b1ea257a58fb12e97ea252f2a724d3efe6ef98f9e0586d0250837f8c25d4d2c`. The RTL source is unchanged. Each of 12 simulator shards uploaded and read back the full 1,152-byte image through host SPI before running its episodes. The functional model uses a 40 MHz core clock, the regular quad-SPI divider, and disabled cache. Verilator 5.054 ran the full clocked design and behavioral SRAM, with no bypass of the serial memory path.

## Paired accuracy

| XOR marker loss | Episodes | RTL correct | Software correct | Both accuracies |
|---|---:|---:|---:|---:|
| 0% | 128 | 128 | 128 | 100.00% |
| 10% | 128 | 127 | 127 | 99.22% |
| 25% | 128 | 126 | 126 | 98.44% |
| 50% | 128 | 123 | 123 | 96.09% |
| 100% | 128 | 116 | 116 | 90.63% |

The same 128 independently generated, balanced XOR episodes are reused with nested marker-drop masks. There are 128 unique XOR streams across these 640 replays. Each of the eight clean tasks also scored 8/8 in both RTL and software, for another 64 independent episodes. The existing image and readout coefficients were frozen before the test data was generated.

These small per-condition samples verify agreement between RTL and software. Their accuracy percentages fluctuate with the sampled episodes. The earlier 30,000-episode software results remain the larger accuracy estimate.

XOR uses the captured final RTL spike at step 73. Order uses cue-latch spike counts, coincidence uses captured detector spike history, and the other tasks use the frozen ridge readouts and captured step-72 membranes. The score script compares those predictions with the scalar reference. Detailed results, source hashes, readout hash, and per-shard test durations are in `results.json`.

## Reproduce

From the repository root, with the simulation dependencies, NumPy and Verilator installed:

```sh
PYTHONPATH=. .venv/bin/python scripts/generate_shared_rtl_batch.py
.venv/bin/python scripts/run_shared_rtl_batch.py --shards 12
PYTHONPATH=. .venv/bin/python scripts/score_shared_image_rtl.py \
  --episodes reports/shared-image-rtl-batch/episodes.json \
  --report reports/shared-image-rtl-batch/results.json
```

The runner also supports fewer shards. Full per-step spike histories are stored as hexadecimal bitmaps. This is functional RTL simulation. Board electrical timing, physical hardware, and measured power remain pending.
