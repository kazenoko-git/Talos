# Verification workspace

Cocotb and C testbenches verifying the frozen Talos 2 `64×8` spiking processor against the scalar software reference:

| Command (from repo root) | What it tests |
| --- | --- |
| `make test-spiking` | Sparse-image golden bytes, LIF oracle, randomized handshake-memory RTL comparisons, and pin-level host SPI + SRAM system tests (`32×8`, `32×16`, `64×8`). |
| `make test-sqi` | Quad-SPI (`SNN_QUAD=1`, `SNN_CACHE=0`) system regression. |
| `make test-host` | Portable C99 host driver (`software/host/talos.c`) register-model regression. |
| `make -C test` | Submission pin-level testbench (`test_submission.py` on `tb.v`); supports `GATES=yes` for routed gate-level simulation. |

Simulation outputs build into ignored `build/`. RTL regressions verify functional digital equivalence; they do not by themselves establish physical timing closure, post-fill metal density, or physical external-SRAM behavior. See [fabrication](../docs/fabrication.md) and [dated reports](../reports/fabrication-ci-2026-11-28/README.md).
