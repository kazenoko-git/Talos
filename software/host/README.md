# Portable spiking host driver (`SNN-0x21`)

`talos.c` and `talos.h` implement the Talos 2 host protocol in portable C99 using a caller-supplied SPI Mode-0 transfer callback and bounded polling.

- **Core flow:** Check version (`0x21`) & capabilities (`64×8`) → upload 1,152-byte image → clear neuron state → write 16-bit input frame → start step → poll/wait for IRQ → read 8-byte spike bitmap → acknowledge.
- **Platform helpers:** `linux_replay.c` (`spidev` replay harness) and Arduino bring-up generator (`scripts/prepare_arduino_bringup.py`).
- **Regression test:** Run `make test-host` from the repository root to compile and run the host register-model testbench.

See the [host protocol specification](../../docs/spiking-build.md) and [carrier wiring & platform bring-up](../../hardware/validation.md). Physical MCU/carrier testing remains separate from the remote RP2350 FPGA replay.
