# Fabrication workflow & signoff handoff

Talos 2 is prepared for **ASIC by Hack Club** on a **2×2 GF180MCU D** tile (`711.2 × 325.36 µm`). Two physical implementation variants are maintained so the organisers can select whichever matches the shuttle's tile supply and integration requirements.

---

## Two physical variants

Both branches contain **SHA-256 byte-identical `64×8` spiking RTL** across all six files in `src/*.v` (`INT16` membranes, cache off, 4-wire QSPI SRAM), with the same image format and host/SRAM protocol. Only the supply-characterized timing libraries, physical settings, and submission clock target differ:

| Variant | Branch | Supply | Target clock (period) | Standard-cell area (util.) | Extracted timing | Project precheck | Viewer deploy |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| **5 V** | `main` | 5.0 V | **40 MHz** (`25 ns`) | 113,235 µm² (50.62%) | **9/9 corners** (+2.83236 ns setup, +0.04416 ns hold) | **12/12 passed** | Publishes [layout viewer](https://kazenoko-git.github.io/Talos/) |
| **3.3 V** | `talos2-3v3` | 3.3 V | **~27 MHz** (`37.037 ns`) | 136,004 µm² (60.80%) | **9/9 corners** (+2.04236 ns setup, +0.17129 ns hold) | **12/12 passed** | Skipped (preserves main viewer) |

*Dated evidence:* [5 V CI results (28 Nov 2026)](../reports/fabrication-ci-2026-11-28/README.md) · [3.3 V closure & precheck review](../reports/voltage-comparison/3v3/closure-27mhz/review.md) · [Archived October planning estimates](archive/spiking-planning-2026-10-22/README.md).

---

## GitHub Actions workflows

All three workflow definitions cover `main`, `talos2-3v3`, and `talos_2`:

- **`test`**: Runs reference oracle, spiking engine, SPI/SQI system, portable C driver, and submission-pin cocotb regressions; publishes the submission waveform and test XML.
- **`gds`**: Runs GF180MCU D place-and-route, submission packaging, layout rendering, the official Tiny Tapeout project precheck, and routed gate-level simulation. Deploys the layout viewer on `main` only after precheck and gate simulation pass.
- **`docs`**: Validates `info.yaml` and `docs/info.md`, then builds the submission datasheet PDF.

## Pinned toolchain & reproducibility

- **Tiny Tapeout actions (`ttgf26c`):** `df73a1e7b52e940423ff55f9354b2b8140d38cb7`
- **`tt-support-tools`:** `21568ef7dc774bfadfd3ff6793f36f8437d088b2`
- **LibreLane:** `3.0.14` *(exact PDK revision is recorded inside each submission artifact's `pdk.json`)*

**How supply selection works in CI:** Upstream GF180 tools generate a 3.3 V `user_config.json` that takes precedence over `src/config.json`. After `tt_tool.py --create-user-config`, the `gds` job runs `scripts/configure_submission.py`:
- On `main`, `config/gf180-5v.json` selects the 5 V library corners and 40 MHz clock after verifying design name, source count, die size, and routing layers.
- On `talos2-3v3`, `config/gf180-3v3.json` applies the preserved 27 MHz physical settings.
- Neither configuration weakens DRC, LVS, antenna, or timing checks.

**Pin-level & gate-level simulation:** `test/Makefile` runs `test/test_submission.py` on `test/tb.v`, reading the branch clock period from `src/config.json`. Passing `GATES=yes` swaps in the routed gate netlist with unit-delay foundry cell models (functional verification, not SDF back-annotation or a replacement for extracted static timing). Both modes upload and read back all 1,152 bytes over SPI, compare five steps against the scalar oracle, read all 64 membranes per step, and test reset/output-disable behavior.

Local RTL verification:

```sh
PATH="$PWD/.venv/bin:$PATH" make -C test
.venv/bin/python -m cocotb_tools.check_results test/results.xml
```

---

<a id="density-what-still-needs-to-happen"></a>

## Project precheck vs. final assembled-chip density signoff

Both physical implementation variants passed all **12/12 applicable Tiny Tapeout project prechecks** (including 739 geometry rule categories and 24 antenna rule categories on the compatible 3.3 V rerun). However, passing project precheck is **not** equivalent to final post-fill assembled-chip signoff.

The pinned [official GF180 precheck](https://github.com/TinyTapeout/tt-support-tools/blob/21568ef7dc774bfadfd3ff6793f36f8437d088b2/precheck/precheck.py#L164-L170) intentionally defers metal-density verification until shuttle-level metal fill is added. An archived standalone-tile density check on the 5 V layout reported five whole-die minimum-metal-density findings (`M2.4`, `M3.4`, `M4.4`, `M5.4`, `MT.3` — each requiring >30% metal coverage, which is a metal-fill requirement rather than standard-cell placement utilization). Drawn-metal coverage on that archived GDS (recorded in [metal-coverage.json](../reports/submission-validation/metal-coverage.json)):

| Layer | Drawn metal coverage (pre-fill) |
| --- | ---: |
| Metal 1 | 36.68% |
| Metal 2 | 9.69% |
| Metal 3 | 9.34% |
| Metal 4 | 8.32% |

### Integration handoff steps

1. Coordinate with the ASIC by Hack Club organisers to select the variant (`main` 5 V / 40 MHz or `talos2-3v3` 3.3 V / ~27 MHz) matching the shuttle tile supply.
2. Confirm that shuttle assembly runs post-precheck GF180 dummy metal fill over/around user macros (keep the project tile unmodified unless project-level fill is specifically requested).
3. Obtain final post-fill assembled-chip DRC, antenna, and density signoff.

*(Note: Source formatting or header edits change file hashes even when Verilog logic is unchanged; always bind fresh CI builds to their own artifact hashes rather than relabelling older artifacts.)*
