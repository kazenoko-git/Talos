# Talos 2 logic validation on fpgas.online (FabricFox iCE40UP5K)

Talos 2 was validated on real FPGA hardware using the Tiny Tapeout iCE40UP5K/SG48 boards hosted at [fpgas.online](https://fpgas.online/) ([Tiny Tapeout boards](https://tinytapeout.fpgas.online/)). These boards are shared community hardware — always check for active users before uploading or running scripts, and never power-cycle someone else's session.

![TT FPGA emulation board 4 running Talos 2 bitstream](../../docs/images/fpga-board4.jpg)
*Board `fpga-4` running Talos 2 over the RP2350 MicroPython REPL (with the unprogrammed seven-segment display doing its own thing).*

---

## What this build tests (and what it doesn't)

The FPGA wrapper instantiates the **unchanged `64×8` ASIC RTL** alongside a **2 KiB FPGA-local serial/SQI SRAM emulator** connected to the real internal quad-SPI signals:

- **Validated:** Synthesized Talos 2 Verilog logic, quad-SPI controller initialization and bursts, 1,152-byte image upload/readback, and real RP2350-to-FPGA SPI communication.
- **Not validated:** Physical external 23LC1024 electrical timing, 128 KiB address boundaries (emulator addresses >2047 alias), carrier PCB wiring, 40 MHz FPGA operation, or fabricated ASIC timing/power. The emulator is never included in ASIC fabrication builds.

*Pin remapping note:* The board's SDK 3.1.1 withheld output control on `ui[1..3]` after detecting high input levels, so this FPGA-only wrapper remaps host `SCK/MOSI/CS#` to **`ui[4..6]`** (`RP2350 GPIO21/22/23`) and reads `MISO` on **`uo[0]`** (`GPIO33`). The ASIC submission wrapper (`src/project.v`) remains unchanged at `ui[0..2]`.

---

## Local simulation & bitstream build

```sh
.venv/bin/python -m pip install -r fpga/fabricfox/requirements.txt
SHARED_FPGA=1 SHARED_REPORT=build/fpgas-online/emulator-replay.json .venv/bin/python -m pytest -q test/test_shared_image_rtl.py
fpga/fabricfox/build.sh
```

- **Simulation check:** All 22 representative episodes passed through the FPGA top level (including remapped pins) with 100% spike and membrane agreement.
- **FPGA place & route:** Passes **20 MHz** using **1,520 / 5,280** logic cells and **4 / 30** block RAMs (reported routed Fmax: `31.24 MHz`; use `20 MHz` on the board).
- **Output bitstream:** `build/fpgas-online/talos.bin` (104,090 bytes, well under the 256 KiB upload limit). Upload it via the board page's **Upload your own bitstream** form (e.g., as `tt_um_talos2_spi456`; see [upload docs](https://docs.fpgas.online/en/latest/user/boards/tt-fpga/own-bitstream.html)).

---

## Physical FPGA replay results (28 November 2026)

On board `fpga-4` (`tt_um_talos2_spi456`, reported **20 MHz** core clock, RP2350 MicroPython native `SoftSPI` at **250 kHz** with 1 µs CS setup/hold delays):

1. **Image integrity:** All **1,152 / 1,152** image bytes passed physical SPI write and readback (`TALOS_IMAGE_OK 1152`).
2. **Initial 22-episode fixture (1,606 steps):** **22/22 episodes** passed with zero spike or membrane mismatches against the scalar software oracle (the first 73-step sequence verified every membrane after every single step).
3. **Expanded 704-episode batch (51,392 steps):** **704/704 FPGA predictions matched the software reference** across 64 clean episodes (8 per task across 8 temporal tasks) and 640 paired XOR marker-loss episodes (this is hardware/software agreement, not 100% classification accuracy under marker loss), with every spike vector and **query/final checkpoint** membrane matching software (**0 mismatches**). Full transcripts, hashes, and accuracy tables are archived in [`reports/fpga-fabricfox-batch/`](../../reports/fpga-fabricfox-batch/README.md).

## Reproducing a remote board run

Only run against an idle board after confirming the Talos 2 bitstream is loaded:

```sh
.venv/bin/python scripts/prepare_remote_fpga.py
PYTHONPATH=. .venv/bin/python scripts/prepare_remote_cases.py
.venv/bin/python scripts/remote_fpga_repl.py fpga-4 build/fpgas-online/upload_image.py --timeout 180 --output build/fpgas-online/physical-upload-native-spi.log
.venv/bin/python scripts/run_remote_fpga_cases.py --board fpga-4
```

*(To verify archived batch evidence offline without connecting to a board, inspect `reports/fpga-fabricfox-batch/` and its recorded scripts/hashes.)*

## Attribution

`fabricfox.pcf` is copied from [fpgas-online/tinytapeout-fpga-demos](https://github.com/fpgas-online/tinytapeout-fpga-demos) at revision `da7d10db1ff62b0a346381530c7c59505ea6b2ad` (Apache-2.0 license retained in `UPSTREAM-LICENSE`).
