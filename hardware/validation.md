# Hardware validation & carrier prerequisites

The frozen **Talos 2** (`GF180MCU`) ASIC core is `64×8` (`INT16` membranes, cache off, 4-wire QSPI external SRAM), offered in two physical variants:
- **`main`:** 5 V nominal supply, **40 MHz** target core clock (10 MHz SQI clock).
- **`talos2-3v3`:** 3.3 V nominal supply, **~27 MHz** target core clock.

In addition, **Talos 2B** (`config/talos2b/`, **IHP SG13G2**, `3.3 V` I/O, `1.2 V` core, `62.5 MHz` target clock) targets Tiny Tapeout's IHP QFN breakout mezzanine (`breakout-ihp-qfn`) and now has a custom 4-layer KiCad 9 carrier & SQI daughterboard under [`hardware/talos2b-carrier/`](talos2b-carrier/README.md).

Synthesized digital logic and host SPI communication passed physical FPGA replay on a remote FabricFox iCE40UP5K board with an RP2350 host. Physical external `23LC1024` SRAM electrical timing, fabricated carrier PCB assembly, and fabricated ASIC/system power measurements remain pending.

---

## Electrical boundary

- **External carrier SRAM** is the frozen baseline; shared shuttle SRAM is optional and unimplemented.
- Confirm which variant (`5 V` or `3.3 V`) and I/O rail the final shuttle uses before selecting level translators or wiring the carrier.
- **Never** apply a 5 V ASIC rail directly to 3.3 V-only MCU or FPGA GPIO pins.

## Remote FPGA validation summary

Using [fpgas.online](https://fpgas.online/) (Tiny Tapeout iCE40UP5K boards), the unchanged `64×8` ASIC RTL was wrapped with a **2 KiB FPGA-local serial/SQI SRAM emulator**:

- Placed and routed cleanly at **20 MHz** (1,520/5,280 logic cells, 4/30 BRAMs; reported Fmax 31.24 MHz).
- Initial **22-episode / 1,606-step** physical replay on board `fpga-4` (20 MHz core clock, RP2350 `SoftSPI` at 250 kHz): **100% agreement** on all spike vectors and query/final membranes. See [FabricFox build & replay guide](../fpga/fabricfox/README.md).
- Expanded **[704-episode / 51,392-step physical replay](../reports/fpga-fabricfox-batch/README.md)** (64 clean episodes across 8 tasks + 640 paired XOR marker-loss episodes): **704/704 FPGA predictions matched the software reference** (hardware/software agreement, not 100% classification accuracy), with all spike vectors and **query/final checkpoint** membranes matching software.

*Scope boundary:* FPGA replay validates synthesized RTL and real host GPIO/SPI traffic, **not** physical external 23LC1024 electrical timing, carrier wiring, or fabricated ASIC power.

---

## Talos 2B IHP custom carrier PCB (`hardware/talos2b-carrier/`)

For Tiny Tapeout IHP SG13G2 silicon (`3.3 V` digital I/O), [`hardware/talos2b-carrier/`](talos2b-carrier/README.md) provides a complete **4-layer KiCad 9 carrier & SQI daughterboard** (`talos2b-carrier.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `.kicad_dru`, `bom.csv`, `cpl.csv`) generated and geometrically verified by [`build_carrier.py`](talos2b-carrier/scripts/build_carrier.py):

- **Mezzanine socket (`J_CARRIER`):** Dual Hirose DF12 connectors (`DF12NB(5.0)-60DP-0.5V(51)` + `DF12NB(5.0)-50DP-0.5V(51)`) matching Tiny Tapeout `breakout-ihp-qfn` (`TT_HRS_CARRIER_REVC`).
- **Host MCU (`U_RP2350A`):** QFN-60 with `W25Q128JVSIQ` flash, `12 MHz` crystal, USB-C (`TYPE-C-31-M-12`), `3.3 V` LDO (`NCP1117ST33T3G`), hardware `SPI0` (`GPIO16..19`), `GPIO21` `PROJECT_CLK` via `33 Ω` damping, mux control (`GPIO2..4`, `R_ENA_PD` pull-down), and `BSS138`-buffered `D_IRQ`/`D_BUSY` LEDs.
- **External SQI SRAM (`U_SRAM`):** `23LC1024-I/SN` on `+3V3_SRAM`, resistor-only `10 kΩ` pull-ups on `RAM_CS_N`, `RAM_IO2`, and `RAM_IO3` (not hard-tied), `10 kΩ` pull-down on `RAM_SCK`, `J_LA_SQI` probe header + `TP_RAM_*` SMD pads, and current-sense shunt headers (`J_I_SRAM`, `J_I_ASIC_3V3`, `J_I_ASIC_5V`).
- **Pending step:** Because `kicad-cli` is not installed in the generator environment, open `talos2b-carrier.kicad_pcb` in **KiCad 9+** to refill zones, run interactive DRC, and plot Gerbers before PCB fabrication and physical silicon bring-up.

---

## Proposed carrier SRAM wiring

Candidate external memory: Microchip **[23LC1024](https://www.microchip.com/en-us/product/23LC1024)** (2.5–5.5 V, SPI/SDI/SQI, 20 MHz max clock — do *not* substitute the lower-voltage 23A1024). Verify exact ordering-code voltage and temperature ratings before ordering.

| ASIC pin | 23LC1024 signal | Notes |
| --- | --- | --- |
| `uio[0]` | `SCK` | Output from ASIC |
| `uio[1]` | `SI / SIO0` | Bidirectional quad data |
| `uio[2]` | `SO / SIO1` | Bidirectional quad data |
| `uio[3]` | `CS#` | Output from ASIC (add pull-up) |
| `uio[4]` | `SIO2` | Bidirectional quad data |
| `uio[5]` | `HOLD# / SIO3` | Bidirectional quad data — **do not tie permanently high** |

### Carrier design notes
- Power the 23LC1024 from the matching ASIC I/O rail (subject to organiser confirmation) to avoid bidirectional translation on the quad bus.
- Include local decoupling, `CS#` and `SIO3` startup pulls per the 23LC1024 datasheet, clock/reset/project-selection access, labeled test points on all 6 SRAM lines, and separate current-measurement shunts for ASIC and SRAM rails.
- Add fixed-direction level translation whenever a 3.3 V host drives a 5 V ASIC (`ui[0..2]` in, `uo[0..2]` out).
- Host SPI (`ui[0..2]`, `uo[0..2]`): start at **1 MHz** in Mode 0. Protocol requires `SCK <= core_clock / 16` (up to 2.5 MHz at a verified 40 MHz core, ≥ 8 core clocks per SCK half-period).
- For GF180MCU wafer/shuttle packages, connector footprints and pinouts remain shuttle/run-specific (see [wafer.space's reference PCB repo](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs)); no manufacturing-ready GF180 carrier PCB or BOM is claimed yet.

---

## Physical bring-up checklist

1. Verify power rails, reset, project selection, and level translators with the ASIC disabled (`ena = 0`).
2. Power the external SRAM **before** releasing `rst_n`; inspect `SCK`, `CS#`, and quad turnaround with a logic analyzer.
3. Read identity registers (`0x06 = 64`, `0x07 = 8`, `0x25 = 0x21`) over host SPI, upload the 1,152-byte image, and verify full byte-for-byte readback.
4. Replay reference episodes comparing every spike and membrane, including addresses across the 64 KiB boundary and reset/re-init cycles.
5. Measure inference-only latency separately from diagnostic membrane readbacks.
6. Measure idle and active power separately and jointly across ASIC, SRAM, host, and translators/regulators.
7. Run the identical task/encoding/readout directly on the target MCU host (ESP32/Arduino/Raspberry Pi) to establish real speed and energy comparisons.

---

## Host replay & bring-up tools

### Linux `spidev` replay tool

```sh
cc -std=c99 -Wall -Wextra -Werror software/host/linux_replay.c software/host/talos.c -o talos-linux-replay
./talos-linux-replay /dev/spidev0.0 test/fixtures/shared64x8.bin build/full-xor-rtl/pilot.bin 1000000
```

Generate expected binary traces with `PYTHONPATH=. .venv/bin/python scripts/prepare_full_xor_rtl.py --pilot 16`. The tool fails immediately on any image, spike, or membrane mismatch. Its elapsed time includes diagnostic membrane reads and polling (not inference-only throughput), and it does not drive board power, reset, or project selection.

### Arduino-family bring-up sketch

```sh
.venv/bin/python scripts/prepare_arduino_bringup.py
```

Open `build/arduino/talos_bringup/talos_bringup.ino` in the Arduino IDE. The sketch bundles `talos.c`, stores the 1,152-byte image in program flash (to fit small-RAM boards like Uno), verifies chip ID + image readback, and prints spikes for eight input frames. Adapt `CS_PIN`/SPI wiring and level shifting to your board; physical MCU compilation and board testing remain pending.
