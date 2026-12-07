## How it works

Talos 2B updates 64 programmable leaky integrate-and-fire neurons. Each neuron has eight ternary recurrent connections and a signed 16-bit membrane. On each step the chip reads a 960-byte packed model from external quad-SPI SRAM in one burst. It stores membrane state and spike history on-chip.

The digital design targets IHP SG13G2 at 40 MHz. The pin-level RTL simulation completes a network step in 5,785 core cycles, or 144.625 µs at the target clock, excluding host SPI.

## How to test

Connect a sequential-mode 128 KiB SQI SRAM on the memory pins. Upload a packed model using the SPI host interface in Mode 0 with at least eight core clocks per SPI half-period. Set header bit 7 for reads.

1. Set the external address pointer with registers `0x10` through `0x12`, least significant byte first. Write the model bytes to `0x13`, waiting for status bit 2 before each byte. The pointer advances after each accepted byte.
2. Set the pointer back to the model base. Write `0x01` to control register `0x00` to select the model and clear neuron state. Wait for status bit 3 and check that status bit 1 is set.
3. Set the 16-bit event frame in registers `0x01` and `0x02`, least significant byte first. Write `0x02` to control register `0x00` to start a step.
4. Wait for status bit 4. Check status bit 1 and error register `0x03`, then read the spike bitmap from `0x08` through `0x0f`. Write `0x04` to control to acknowledge pending flags.

See the source repository for the packed image encoder and RTL testbench.

## External hardware

A sequential-mode SQI SRAM compatible with the 23LC1024 command set and the Tiny Tapeout board's digital I/O levels, plus a Mode 0 SPI host.
