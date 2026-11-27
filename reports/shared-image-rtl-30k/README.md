# Full 30k XOR comparison through quad-SPI RTL

The full run passed on 27 November 2026 in 34.30 minutes. All 150,000 final RTL predictions matched software. All 10,950,000 spike bitmaps and all 700,800,000 neuron membrane values matched their expected states.

| Independent marker loss | Episodes | RTL correct | Software correct | RTL accuracy | Software accuracy |
|---|---:|---:|---:|---:|---:|
| 0% | 30,000 | 30,000 | 30,000 | 100.00% | 100.00% |
| 10% | 30,000 | 29,498 | 29,498 | 98.33% | 98.33% |
| 25% | 30,000 | 28,763 | 28,763 | 95.88% | 95.88% |
| 50% | 30,000 | 27,662 | 27,662 | 92.21% | 92.21% |
| 100% | 30,000 | 25,465 | 25,465 | 84.88% | 84.88% |

The full run reproduces the prior software scores for this image. The 128-stream replay was a smaller sample with higher observed accuracy. The image and all five core RTL source hashes match that earlier RTL replay.

The workload contains 30,000 unique, balanced synthetic XOR streams, each replayed at 0%, 10%, 25%, 50%, and 100% independent marker loss. This gives 150,000 complete RTL episodes and 10,950,000 network steps. Inputs reproduce the first-marker software experiment's ten seeds, 3,000 streams per seed, with the same marker-drop masks.

The SRAM image is frozen at SHA-256 `9b1ea257a58fb12e97ea252f2a724d3efe6ef98f9e0586d0250837f8c25d4d2c`. Native Verilator runs the unchanged 64×8 RTL, a 40 MHz clock, disabled cache, and the behavioral quad-SPI SRAM. Each 250-episode checkpoint starts with a complete host-SPI upload and byte-for-byte readback. Every step starts through host SPI. The test reads all 64 spikes over host SPI and checks every membrane byte after the actual quad-SPI writeback.

Expected states come from the vectorized software model with sampled episodes checked against the scalar oracle at every step. The native driver first passed a 16-episode pilot against both state traces and final predictions.

## Reproduce

```sh
scripts/build_full_xor_rtl.sh
PYTHONPATH=. .venv/bin/python scripts/prepare_full_xor_rtl.py
.venv/bin/python scripts/run_full_xor_rtl.py --workers 12
```

The expected state streams and resumable checkpoints are under `build/full-xor-rtl/`. Each checkpoint verifies its expected-state hash, executable hash and image hash before reuse. Final accuracy and checkpoint summaries are written to `results.json`. The generated state streams occupy about 1.5 GB.

This is functional RTL validation with a behavioral SRAM. Physical board timing and measured hardware behavior remain separate validation steps.
