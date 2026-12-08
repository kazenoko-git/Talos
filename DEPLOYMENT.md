# Deployment Guide

This repository contains the RTL, verification suites, FPGA emulation wrapper, and Tiny Tapeout ASIC hardening configurations for **Talos 2** (GF180MCU) and **Talos 2B** (IHP SG13G2 resident-SRAM prototype).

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
