# Talos logic validation on fpgas.online

The [Hack Club recommended service](https://fpgas.online/) has [Tiny Tapeout FPGA boards](https://tinytapeout.fpgas.online/) accepting custom iCE40UP5K/SG48 bitstreams. No login is required on the currently available web board pages. They are shared; check activity before using one and do not power-cycle someone else's job.

This build wraps the unchanged 64×8 submission RTL with a **2 KiB FPGA-local serial/SQI SRAM emulator**. It tests synthesized Talos logic and the actual host SPI path. It cannot establish external 23LC1024 electrical timing, carrier wiring, ASIC timing or ASIC power. Emulator addresses above 2047 alias; the 1152-byte shared image fits, but 128 KiB address-boundary tests do not apply.

The actual quad controller, initialization, graph/parameter reads and state writes remain in the design. The emulator responds on internal serial signal connections; it does not bypass the engine with a direct-memory oracle. Fabricated-ASIC sources do not include this emulator.

## Local checks and build

```sh
.venv/bin/python -m pip install -r fpga/fabricfox/requirements.txt
SHARED_FPGA=1 SHARED_REPORT=build/fpgas-online/emulator-replay.json .venv/bin/python -m pytest -q test/test_shared_image_rtl.py
fpga/fabricfox/build.sh
```

The 22-episode replay through the actual FPGA top level, including the remapped host pins, passed at a simulated 40 MHz: every spike and all membrane values matched software, including host image upload/readback. The iCE40 placement/routing passes **20 MHz**, using 1,520/5,280 logic cells and 4/30 block RAMs. Its reported routed clock maximum is 31.24 MHz; this does not validate a 40 MHz FPGA clock. Use 20 MHz for the initial board run.

The resulting file is `build/fpgas-online/talos.bin` (104,090 bytes). It is under the service's 256 KiB upload limit. Use a name such as `tt_um_talos2_spi456` in the board's **Upload your own bitstream** form. Ardia's automation does not support file selection. Arc native controls successfully selected and uploaded this bitstream. [Service upload instructions](https://docs.fpgas.online/en/latest/user/boards/tt-fpga/own-bitstream.html).

## Physical replay

`replay_micropython.py` runs on the board's RP2350 and uses MicroPython native `SoftSPI` at 250 kHz, with 1 µs CS setup/hold delays. The `tt` SDK configures the board and its project clock. It can upload/read back the image and compare each step's spike bytes, optionally every membrane byte. This uses the real FPGA over the board GPIOs, with FPGA-local emulated SRAM.

The helper `scripts/remote_fpga_repl.py BOARD SOURCE --output TRANSCRIPT` uses the public serial WebSocket protocol from the official Commander. It interrupts that selected board's interpreter before executing a source file in raw REPL. Use it only after choosing an idle board for this run. It does not upload an FPGA bitstream, power-cycle a board, or contact other users. Preserve transcripts and source hashes; code printing a success message alone is insufficient evidence without checking the expected comparisons.

Generate the preparation source with `.venv/bin/python scripts/prepare_remote_fpga.py`. The current generated preparation file `build/fpgas-online/upload_image.py` defines the replay helpers, enables GPIO control, sets a 20 MHz project clock, resets the design and uploads/readbacks the image. Run it only after the Talos bitstream is confirmed loaded. The board runs SDK 3.1.1. The initial pin mapping failed its identity check because the SDK withheld output control on ui1/ui2/ui3 after detecting high input levels. The FPGA-only adapter now maps host SCK/MOSI/CS# to ui4/ui5/ui6 (RP2350 GPIO21/22/23), and reads MISO on uo0 (GPIO33). It does not override the blocked-pin protections. The unchanged ASIC wrapper still uses ui0/ui1/ui2.

Arc uploaded the remapped bitstream, and all 1152 image bytes passed physical SPI write/readback. The full 22-sequence physical replay passed; see the results below. The initial SDK-Python GPIO implementation timed out; native `SoftSPI` replaced it for diagnostics.

## Attribution

`fabricfox.pcf` is copied from the [official demo repository](https://github.com/fpgas-online/tinytapeout-fpga-demos), revision `da7d10db1ff62b0a346381530c7c59505ea6b2ad`, whose Apache-2.0 license is retained in `UPSTREAM-LICENSE`. The top-level wiring here is Talos-specific and does not drive external quad-memory pins.

## Physical results — 28 November 2026

On board `fpga-4`, Arc uploaded `tt_um_talos2_spi456`. The RP2350 configured a reported 20 MHz project clock and used native `SoftSPI` at 250 kHz. All 1152 image bytes passed write/readback before replay.

All **22 representative sequences / 1606 steps passed**. Every 64-bit spike vector matched the scalar software oracle. Every query-time and final 64-neuron membrane vector matched; the first 73-step sequence additionally checked every membrane after every step. The eight clean tasks and XOR first-marker-only, second-marker-only and marker-free examples all produced the same readout predictions as software, with 22/22 correct on this small fixture. This is not a physical replay of the full 30k batch.

The raw image-readback transcript begins with the interruption of the previous slow SDK run, followed by the successful native-SPI run and `TALOS_IMAGE_OK 1152`. Serial transcripts preserve their original control bytes and line endings.

Raw case transcripts, the expected trace manifest, bitstream/source hashes, initial failed pin check, image readback and parsed results are under `reports/fpga-fabricfox/`. Recheck the archived physical evidence without connecting to a board:

```sh
PYTHONPATH=. .venv/bin/python scripts/score_remote_fpga.py
```

Prepare and execute a new run only on an idle, selected board after the correct bitstream is loaded:

```sh
.venv/bin/python scripts/prepare_remote_fpga.py
PYTHONPATH=. .venv/bin/python scripts/prepare_remote_cases.py
.venv/bin/python scripts/remote_fpga_repl.py fpga-4 build/fpgas-online/upload_image.py --timeout 180 --output build/fpgas-online/physical-upload-native-spi.log
.venv/bin/python scripts/run_remote_fpga_cases.py --board fpga-4
```

The board clock was stopped after the completed run. The custom bitstream remains loaded. External SRAM electrical behavior, 40 MHz FPGA operation, carrier integration, ASIC power and a physical full-30k replay are not validated by this run.

![TT FPGA emulation board 4 running Talos 2 bitstream](../../docs/images/fpga-board4.jpg)
