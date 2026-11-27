# Hardware validation and carrier prerequisites

The selected ASIC core is 64×8, cache off, 40 MHz target, quad SRAM at 10 MHz.
No physical FPGA, SRAM, carrier, host MCU, or power measurement has been completed.

## Remote FPGA

[LabsLand](https://labsland.com/en/labs/fpga-llstd1/) provides physical DE1-SoC/DE2-115 boards and custom HDL access with a license. Its free demo runs a preloaded design. The [individual license conditions](https://datasheets.labsland.com/licenses/LCAL0001) say automated software cannot use that license. Do not automate an individual account; obtain an eligible lab arrangement or perform permitted manual operation.

Before selecting a service, confirm custom designs, available board resources, accessible clock/reset, test-data loading/results retrieval, and the actual connections to an external serial SRAM. A physical FPGA using internal memory to emulate the SRAM can validate synthesized logic, but cannot validate the external SRAM's electrical timing or the carrier. No suitable service account or external SRAM wiring is currently confirmed.

## Proposed carrier electrical connections

Use Microchip [23LC1024](https://www.microchip.com/en-us/product/23LC1024), not the 23A1024 voltage variant. The manufacturer specifies 2.5–5.5 V, SPI/SDI/SQI and a maximum 20 MHz serial clock; check the exact ordering-code datasheet and temperature limits before ordering.

| ASIC signal | Memory signal |
|---|---|
| uio[0] | SCK |
| uio[1] | SI/SIO0 |
| uio[2] | SO/SIO1 |
| uio[3] | CS# |
| uio[4] | SIO2 |
| uio[5] | HOLD#/SIO3 |

Power the SRAM from the compatible ASIC I/O rail, subject to organizer confirmation. This avoids translating the bidirectional quad data bus. FPGA testing requires the FPGA's own permitted I/O rail; never apply the ASIC's 5 V rail directly to a 3.3 V FPGA GPIO.

Provide local decoupling, CS# and SIO3 startup pulls per the SRAM datasheet, clock/reset and project-selection access, labeled test points for SCK/CS#/all four data lines, and independent current-measurement access to ASIC and SRAM rails. SIO3 becomes a data pin in SQI mode; it must not be tied permanently high. Plan a defined-direction translator for 3.3 V host SCK/MOSI/CS# into a 5 V ASIC and separate return translation for MISO/IRQ/busy. Exact translator parts and timing remain open.

The host connection is separate from the memory bus: ui[0..2] = host SCK/MOSI/CS#, uo[0..2] = MISO/IRQ/busy. Start host SPI at 1 MHz in mode 0. At a verified 40 MHz core, the protocol permits up to 2.5 MHz, with at least eight core clocks per SCK half-period. Actual host pulse widths must be checked.

[wafer.space's PCB repository](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs) explicitly makes connector choices, pinouts and footprints run-specific. Its example 70-pin mezzanine is a reference, not confirmation of the Hack Club module. Final carrier schematic/layout needs the organizer-confirmed module revision, mating part/footprint, electrical pinout, project-selection circuitry and rail requirements. No manufacturing-ready PCB or BOM is claimed.

## Bring-up sequence

1. Inspect rails, reset and project selection with the module disabled. Verify translation without exposing low-voltage pins to 5 V.
2. Power SRAM before releasing the ASIC reset. Check SRAM SCK/CS#/quad turnaround with a logic analyzer.
3. Identify 64×8 and protocol 0x21 via host SPI. Upload the 1152-byte image and read every byte back.
4. Replay known episodes, comparing every spike and membrane through the host interface. Include SRAM addresses on both sides of 64 KiB and power/reset/reinitialization tests.
5. Measure application latency separately from diagnostics. Per-step membrane reads deliberately add substantial host traffic.
6. Measure ASIC, SRAM, host, translator/regulator idle and active power separately and together. FPGA power does not measure fabricated ASIC power.
7. Run the same task/encoding/readout on the target host without Talos, comparing accuracy, latency, and total energy. Current Mac software timings cannot establish an ESP32/Uno/RPi advantage.

## Linux replay tool

On a Linux machine with SPI access:

```sh
cc -std=c99 -Wall -Wextra -Werror software/host/linux_replay.c software/host/talos.c -o talos-linux-replay
./talos-linux-replay /dev/spidev0.0 test/fixtures/shared64x8.bin build/full-xor-rtl/pilot.bin 1000000
```

Generate expected files using `PYTHONPATH=. .venv/bin/python scripts/prepare_full_xor_rtl.py --pilot 16`; use the actual generated `.bin` filename. Files have one label byte followed by 73 little-endian records: uint16 events, uint64 spikes, 64 int16 membranes. The tool fails on any image, spike or membrane mismatch. Its reported duration includes diagnostic memory reads and polling, and is not inference-only throughput. It does not control board power, reset or project selection.

## Arduino-family adapter

Run `.venv/bin/python scripts/prepare_arduino_bringup.py` and open `build/arduino/talos_bringup/talos_bringup.ino` in the Arduino IDE. The generated sketch includes the portable C driver and stores the 1152-byte image in program flash, avoiding an image-sized allocation in the Uno's small RAM. It identifies the chip, uploads and reads back every image byte, and prints spikes from eight input frames. It is a bring-up example, not the accuracy benchmark replay. Select the actual board and adapt `CS_PIN`/SPI pins to its wiring.

This adapter is prepared source only: no Arduino board package/compiler is installed here, and Uno/Mega/ESP32/ESP8266 compilation and physical testing remain pending. Confirm each board's available pins and voltage translation before running. It supplies neither chip reset nor shared-chip project selection.
