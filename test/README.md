# Verification workspace

`make test-spiking` (repository root) runs sparse-image golden-byte tests, LIF oracle tests, randomized handshake-memory RTL comparisons, and pin-level host SPI + external SRAM system tests for 32×8, 32×16 and 64×8. `make test-host` builds/runs the portable C driver's register-model test. See [the build report](../reports/spiking-build-2026-11-18/README.md).

The abandoned dense-helper tests have been removed. Spiking tests use cocotb's pytest runner and build into ignored `build/`; the simulation Makefile tests the submission wrapper. They do not imply gate-level simulation, physical timing closure, or FPGA validation.
