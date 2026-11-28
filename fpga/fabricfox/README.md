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

The 22-episode replay passed at a simulated 40 MHz: every spike and all membrane values matched software, including host image upload/readback. The iCE40 placement/routing passes **20 MHz**, using 1,520/5,280 logic cells and 4/30 block RAMs. Its reported routed clock maximum is 31.08 MHz; this does not validate a 40 MHz FPGA clock. Use 20 MHz for the initial board run.

The resulting file is `build/fpgas-online/talos.bin` (104,090 bytes). It is under the service's 256 KiB upload limit. Use a name such as `tt_um_talos2_logic20` in the board's **Upload your own bitstream** form. Ardia's automation does not support file selection, so the user must choose the file manually. [Service upload instructions](https://docs.fpgas.online/en/latest/user/boards/tt-fpga/own-bitstream.html).

## Physical replay

`replay_micropython.py` runs on the board's RP2350 and uses the existing `tt` SDK object to bit-bang mode-0 host SPI, with 1 µs delays around edges. It can upload/read back the image and compare each step's spike bytes, optionally every membrane byte. This uses the real FPGA over the board GPIOs, with FPGA-local emulated SRAM.

The helper `scripts/remote_fpga_repl.py BOARD SOURCE --output TRANSCRIPT` uses the public serial WebSocket protocol from the official Commander. It interrupts that selected board's interpreter before executing a source file in raw REPL. Use it only after choosing an idle board for this run. It does not upload an FPGA bitstream, power-cycle a board, or contact other users. Preserve transcripts and source hashes; code printing a success message alone is insufficient evidence without checking the expected comparisons.

Generate the preparation source with `.venv/bin/python scripts/prepare_remote_fpga.py`. The current generated preparation file `build/fpgas-online/upload_image.py` defines the replay helpers, enables GPIO control, sets a 20 MHz project clock, resets the design and uploads/readbacks the image. Run it only after the Talos bitstream is confirmed loaded. A board-controller probe succeeded on board 4, SDK 3.1.1; **Talos physical replay is pending file selection and loading**.

## Attribution

`fabricfox.pcf` is copied from the [official demo repository](https://github.com/fpgas-online/tinytapeout-fpga-demos), revision `da7d10db1ff62b0a346381530c7c59505ea6b2ad`, whose Apache-2.0 license is retained in `UPSTREAM-LICENSE`. The top-level wiring here is Talos-specific and does not drive external quad-memory pins.
