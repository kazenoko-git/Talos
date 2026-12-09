# Deployment Guide

This repository contains the RTL, verification suites, FPGA emulation wrapper, Tiny Tapeout ASIC hardening configurations, and custom carrier PCB hardware for **Talos 2** (GF180MCU) and **Talos 2B** (IHP SG13G2 resident-SRAM prototype).

## 1. Local Verification

Install **Python 3.11+** and **Icarus Verilog**, then initialize the virtual environment:

```sh
make setup
make check-env
make test-spiking test-host test-sqi
```

To run the Talos 2B compact resident RTL regression suite locally with the IHP behavioral SRAM models:

1. Download the `RM_IHPSG13_1P_64x64_c2_bm_bist` and `RM_IHPSG13_2P_64x22_c2_bm_bist` Verilog models from `IHP-GmbH/IHP-Open-PDK` (revision `22f43352dd8219f9007eb659e422e0d5fe28c5fb`) into a local directory and export `TALOS2B_IHP_SRAM_MODELS` to that directory.
2. Run:

```sh
.venv/bin/python -m pytest -q test/test_talos2b_step.py test/test_talos2b_load_once.py test/test_talos2b_project.py
```

## 2. Talos 2B IHP SG13G2 GDS & Precheck (GitHub Actions)

The Talos 2B `4x2` tile configuration lives under `config/talos2b/` (`info.yaml`, `config.json`, `pdn.tcl`, `info.md`) and is hardened by `.github/workflows/talos2b-gds.yaml`:

1. Ensure changes are committed and pushed to your branch (for example `talos2b-resident-compact` or `main`).
2. Trigger the workflow manually on any branch via GitHub CLI:

```sh
gh workflow run talos2b-gds.yaml --ref talos2b-resident-compact
```

3. Monitor progress:

```sh
gh run watch --exit-status
```

The workflow runs:
- `rtl`: stages the IHP SRAM Verilog views and runs the Talos 2B pytest regressions.
- `gds`: copies `config/talos2b/*` into the Tiny Tapeout root paths, stages SRAM GDS/LEF/CDL/Liberty/Verilog views, and runs `TinyTapeout/tt-gds-action` (`pdk: ihp-sg13g2`).
- `precheck`: runs `TinyTapeout/tt-gds-action/precheck` on the generated GDS artifacts.

## 3. Talos 2 GF180MCU & FPGA Bring-Up

- **GF180MCU fabrication workflow**: see `docs/fabrication.md` for the `5 V` (`main`) and `3.3 V` (`talos2-3v3`) configurations and signoff checklists.
- **FPGA emulation (`iCE40UP5K`)**: see `fpga/fabricfox/README.md` for bitstream build and RP2350 replay steps.
- **Carrier hardware bring-up**: see `hardware/validation.md` and `software/host/README.md` for wiring and host C driver usage.

## 4. Talos 2B Custom Carrier & SQI Daughterboard (`hardware/talos2b-carrier/`)

The custom 4-layer KiCad 9 carrier board (`RP2350A` + `23LC1024-I/SN` SQI SRAM + Tiny Tapeout `TT_HRS_CARRIER_REVC` mezzanine socket for `breakout-ihp-qfn`) lives in `hardware/talos2b-carrier/`:

1. **Regenerate and self-verify** `.kicad_pro`, `.kicad_dru`, `.kicad_sch`, `.kicad_pcb`, `bom.csv`, and `cpl.csv`:

```sh
python3 hardware/talos2b-carrier/scripts/build_carrier.py
```

This checks balanced S-expressions, full BFS signal/power connectivity (`71` nets), `In1.Cu`/`In2.Cu` zone-polygon containment, same-layer segment crossings/clearances, and via-to-via spacing.
2. **KiCad 9+ review & Gerber export** (`kicad-cli` is not required for generation, but KiCad 9+ is required for final Gerber fabrication outputs):
   - Open `hardware/talos2b-carrier/talos2b-carrier.kicad_pcb` in **KiCad 9+**.
   - Press `B` to refill internal copper planes (`In1.Cu` `GND`, `In2.Cu` `+3V3` & split `+3V3_SRAM`/`+3V3_ASIC`/`+5V_ASIC` islands) and run interactive DRC.
   - Plot 4-layer Gerbers + Excellon drill files (`F.Cu`, `In1.Cu`, `In2.Cu`, `B.Cu`, masks, paste, silkscreen, `Edge.Cuts`) and upload with `hardware/talos2b-carrier/bom.csv` and `hardware/talos2b-carrier/cpl.csv` (JLCPCB `1.6 mm` 4-layer `JLC04161H-7628`).
3. **Bring-up order**: See `hardware/talos2b-carrier/README.md` — ensure `J_I_SRAM`, `J_I_ASIC_3V3`, and `J_I_ASIC_5V` shunts are installed so `U_SRAM` is powered **before** RP2350A releases `PROJECT_RST_N` and enables `CTRL_ENA` (`GPIO2`).
