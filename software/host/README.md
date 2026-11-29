# Portable spiking host driver

`talos.c` / `talos.h` implement SNN-0x21 with a user-provided mode-0 SPI transfer callback and bounded polling. Upload the image, clear state, launch steps, wait for results and read/acknowledge spikes. See the [protocol](../../docs/spiking-build.md) and [carrier wiring and platform examples](../../hardware/validation.md).

Run `make test-host` for the host register-model regression. Linux replay and Arduino bring-up sources are available; physical MCU/carrier tests remain pending. The real-FPGA RP2350 replay is separate evidence.
