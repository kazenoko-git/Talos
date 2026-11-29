# 3.3 V @ 27 MHz Closure Report (`closure-27mhz`, 64×8)

> [!NOTE]
> **Status Update (29 November 2026 — Compatible Precheck Rerun Complete)**:
> - Independent review identified that the original precheck run (`54435919...` PDK deck) had a driver/deck flag mismatch (`15` categories only; historical reports retained in [precheck.md](precheck.md)).
> - **Corrected official precheck** ([precheck-compatible/README.md](precheck-compatible/README.md)) against the exact unchanged `closure-27mhz` GDS using the action-pinned `e8daeda73ca8f5814dbc0b11d1d05802251a3750` `gf180mcuD` deck **passed 12/12 checks**, executing `739` FEOL/BEOL/connectivity/off-grid geometry categories (`0` violations) and `24` dedicated antenna categories (`0` violations).
> - See [review.md](review.md) for both the initial finding and corrected verification status.

This isolated experiment closes the **3.3 V, 27.0 MHz (`37.037 ns`)**, **64×8** GF180MCU D candidate (`CACHE_NEURONS=0`, quad-SPI SRAM, 2×2 tile `711.2 × 325.36 µm`) by eliminating all 33 slew violations from [verify-27mhz](../verify-27mhz-metrics.json), enforcing setup, hold, slew, and capacitance checks across **all nine extracted corners** in LibreLane `resolved.json`, passing the **official Tiny Tapeout GF180 precheck** (`12/12`), and passing the submission gate-level test.

> [!NOTE]
> - **All RTL (`src/*.v`), `info.yaml`, pin mapping, tile dimensions, and the 5 V submission configuration (`src/config.json`, `config/gf180-5v.json`, `scripts/configure_submission.py`) remain unchanged** (verified in [sources.sha256](sources.sha256)).
> - Original 40 MHz and `verify-27mhz` artifacts under `reports/voltage-comparison/3v3/` remain intact as historical evidence.
> - This experiment establishes a clean 3.3 V **27.0 MHz** PnR closure only; it does **not** establish 40 MHz support at 3.3 V or confirm the shared chip's actual supply voltage.

---

## Before vs After Summary (`verify-27mhz` → `closure-27mhz`)

| Metric | `verify-27mhz` (Before) | `closure-27mhz` (After) |
|---|---|---|
| Target clock / period | 27.0 MHz (`37.037 ns`) | 27.0 MHz (`37.037 ns`) |
| `MAX_TRANSITION_CONSTRAINT` | `2.8 ns` (unchecked at SS/FF) | `2.8 ns` (enforced across all 9 corners) |
| Enforced violation corners (`resolved.json`) | Timing `["*tt*"]`; Hold `["*"]`; Slew `[""]`; Cap `[""]` | Setup, Hold, Timing, Max Slew, Max Cap: `["*"]` (all 9 corners) |
| Worst setup slack | **+0.6671 ns** (`max_ss_125C_3v00`) | **+2.0424 ns** (`max_ss_125C_3v00`) |
| Worst hold slack | **+0.1576 ns** (`min_ff_n40C_3v60`) | **+0.1713 ns** (`min_ff_n40C_3v60`) |
| Max slew violations | **33** (`max_ss`: 33, `nom_ss`: 7) | **0** (all 9 corners; worst pin `2.64 ns`) |
| Max fanout violations | 0 | **0** (all 9 corners) |
| Max capacitance violations | 0 | **0** (all 9 corners) |
| Stdcell area / core utilization | 117,948 µm² / 52.73% (5,535 cells) | 136,004 µm² / 60.80% (5,569 cells) |
| PnR routing DRC / Magic DRC / Antenna / LVS | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Official TT GF180 precheck (`gf180mcuD`) | Not run on `verify-27mhz` | **Passed (12/12)** ([precheck-compatible/](precheck-compatible/README.md), 739 DRC + 24 ANT categories; density deferred; historical mismatched run in [precheck.md](precheck.md)) |
| Submission gate-level test (`GATES=yes`) | Not run on `verify-27mhz` | **Passed (1/1)**, functional `#1` delay ([gate-level.xml](gate-level.xml)) |
| Independent acceptance validation | Fails 7 checks | **Passed** ([acceptance-check.txt](acceptance-check.txt)) |

---

## 1. Slew Diagnosis and Physical-Flow Resolution

### Root Cause of the 33 Baseline Slew Violations
In `verify-27mhz`, all 33 violating pins in `max_ss_125C_3v00` (`2.86–3.14 ns` vs `2.80 ns` limit; 7 pins in `nom_ss_125C_3v00`, 0 in all `tt`/`ff`/`min_ss` corners) came from **9 non-clock signal nets** (zero clock-net, antenna, or capacitance violations):
- `ena` input buffer `input1/Z` (`buf_1`, `3.14 ns`)
- Reset/enable fanout buffers `fanout629/Z` (`buf_1`, `2.97 ns`) and `wire771/Z` (`buf_1`, `2.86 ns`)
- `cs` driver `_4981_/Q` (`dffsnq_1`, `2.88 ns`)
- 5 single-fanout combinational nets over 56–118 µm routes (`0.02–0.07 pF` total cap): `_3386_` (`aoi211_2`, `3.04 ns`), `_2742_` (`aoi21_1`, `3.00 ns`), `_4362_` (`xor2_1`, `2.97 ns`), `_4368_` (`xor2_1`, `2.96 ns`), `_2670_` (`oai22_1`, `2.90 ns`).

Three tool behaviors caused those violations to persist past PnR:
1. **`GRT` vs extracted `max.spef` gap**: `OpenROAD.RepairDesignPostGRT` evaluates global-routing Steiner estimates (`nom.tlef`), whereas post-DRT `max.spef` extraction produces ~`2.86–3.23 ns` slews on borderline `_1` drivers and unbuffered 100–170 µm spans. `MAX_CAPACITANCE_CONSTRAINT` (`0.2 pF`) never tripped on `0.03–0.08 pF` nets.
2. **1× minimum-strength buffers (`buf_1`, `clkbuf_1`)**: Resizer buffer insertion defaulted to `buf_1` (3.36 × 3.92 µm) and occasionally `clkbuf_1`. Replacing `SYNTH_BUFFER_CELL` with `gf180mcu_fd_sc_mcu7t5v0__buf_2/I/Z` (+33% width, 4.48 × 3.92 µm, 2× drive strength) and adding `buf_1` and `clkbuf_1` to `EXTRA_EXCLUDED_CELLS` eliminated cascading buffer chains and buffer slew failures while cutting buffer count.
3. **Post-repair `DPL` stretching**: When dense regions (`GPL_CELL_PADDING=1`, `DPL_CELL_PADDING=0`) received ~200 buffers in `RepairDesignPostGRT`, `detailed_placement` displaced drivers/sinks up to 40–150 µm *after* `repair_design` finished, stretching short 4 µm nets (`_2548_` in tuning attempt `t19`) to ~90 µm (`2.975 ns`). Increasing `GPL_CELL_PADDING` to `2` at `PL_TARGET_DENSITY_PCT=68` kept local whitespace around cells (halving post-GRT max displacement to `30.8 µm`), eliminating post-repair net stretching cleanly.

### Physical Configuration Changes (`verify-27mhz` → `closure-27mhz`)
Saved verbatim in [config.json](config.json) and [config-merged.json](config-merged.json):
- Retained unchanged: `CLOCK_PERIOD = 37.037`, `MAX_TRANSITION_CONSTRAINT = 2.8`, `RSZ_CORNERS = ["max_ss_125C_3v00"]`, `PL_RESIZER_HOLD_SLACK_MARGIN = 0.5`.
- Buffer & excluded-cell policy: `SYNTH_BUFFER_CELL = "gf180mcu_fd_sc_mcu7t5v0__buf_2/I/Z"`, `EXTRA_EXCLUDED_CELLS = ["gf180mcu_fd_sc_mcu7t5v0__dly*", "gf180mcu_fd_sc_mcu7t5v0__clkbuf_1", "gf180mcu_fd_sc_mcu7t5v0__buf_1"]`.
- Placement & whitespace: `PL_TARGET_DENSITY_PCT = 68`, `GPL_CELL_PADDING = 2`, `DPL_CELL_PADDING = 0`.
- Slew / wire / cap margins: `DESIGN_REPAIR_MAX_SLEW_PCT = 28`, `DESIGN_REPAIR_MAX_CAP_PCT = 25`, `DESIGN_REPAIR_MAX_WIRE_LENGTH = 0`; `GRT_DESIGN_REPAIR_MAX_SLEW_PCT = 48`, `GRT_DESIGN_REPAIR_MAX_CAP_PCT = 42`, `GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH = 140`.
- Setup & post-GRT timing repair: `PL_RESIZER_SETUP_SLACK_MARGIN = 2.5`, `GRT_RESIZER_SETUP_SLACK_MARGIN = 2.5`, `GRT_RESIZER_HOLD_SLACK_MARGIN = 0.1`, `RUN_POST_GRT_RESIZER_TIMING = true`.

With these settings, OpenSTA post-PnR shows **0 slew violations across all 9 corners** (`violators-ss.rpt` is empty), and the worst transition pin across the entire chip in `max_ss_125C_3v00` is `2.64 ns` (`_3385_/ZN -> _3386_/A2`), leaving `0.16 ns` margin below `2.80 ns`.

---

## 2. Nine-Corner Enforcement & Acceptance Validation

In LibreLane `3.0.17`, default checker filters allow `MaxSlew` (`[""]`), `MaxCap` (`[""]`), and non-`tt` timing (`["*tt*"]`) to silently pass even when slow or fast corners fail. In `closure-27mhz`, all five filters were set to `["*"]` and verified directly in [resolved.json](resolved.json):
- `TIMING_VIOLATION_CORNERS: ["*"]`
- `SETUP_VIOLATION_CORNERS: ["*"]`
- `HOLD_VIOLATION_CORNERS: ["*"]`
- `MAX_SLEW_VIOLATION_CORNERS: ["*"]`
- `MAX_CAP_VIOLATION_CORNERS: ["*"]`

| Corner | Voltage / Temp | Setup WS (ns) | Hold WS (ns) | Slew / Fanout / Cap Vio |
|---|---|---:|---:|---|
| `nom_tt_025C_3v30` | 3.3 V / 25 °C | +19.1274 | +0.5116 | 0 / 0 / 0 |
| `nom_ss_125C_3v00` | 3.0 V / 125 °C | +2.2853 | +1.3188 | 0 / 0 / 0 |
| `nom_ff_n40C_3v60` | 3.6 V / −40 °C | +20.2858 | +0.1767 | 0 / 0 / 0 |
| `min_tt_025C_3v30` | 3.3 V / 25 °C | +19.1694 | +0.5025 | 0 / 0 / 0 |
| `min_ss_125C_3v00` | 3.0 V / 125 °C | +2.4907 | +1.3023 | 0 / 0 / 0 |
| `min_ff_n40C_3v60` | 3.6 V / −40 °C | +20.3107 | +0.1713 | 0 / 0 / 0 |
| `max_tt_025C_3v30` | 3.3 V / 25 °C | +19.0773 | +0.5228 | 0 / 0 / 0 |
| `max_ss_125C_3v00` | 3.0 V / 125 °C | **+2.0424** | +1.3389 | 0 / 0 / 0 |
| `max_ff_n40C_3v60` | 3.6 V / −40 °C | +20.2561 | +0.1833 | 0 / 0 / 0 |

The independent acceptance validator ([verify_metrics.py](verify_metrics.py)) verifies `resolved.json` (3.3 V libraries, `37.037 ns`, `2.8 ns`, `RSZ_CORNERS`, and all 5 `["*"]` enforcement keys) alongside `metrics.json` (requiring all 9 expected corners to be present and finite, nonnegative setup/hold slack, and zero slew/cap/fanout/DRC/Magic/antenna/LVS errors):
- Negative control against `verify-27mhz`: fails with 7 errors.
- Validation against `closure-27mhz`: **PASSED** ([acceptance-check.txt](acceptance-check.txt)).

---

## 3. Official Tiny Tapeout GF180 Precheck

Executed the pinned Tiny Tapeout precheck (`TinyTapeout/tt-support-tools` commit `21568ef7dc774bfadfd3ff6793f36f8437d088b2`, referenced by `TinyTapeout/tt-gds-action` `df73a1e7b52e940423ff55f9354b2b8140d38cb7` in [.github/workflows/gds.yaml](../../../../.github/workflows/gds.yaml)) against the staged `tt_submission` deliverables (`tt_um_kazenoko_talos2.{gds,lef,v}` using the powered netlist `.pnl.v` and root `info.yaml`).

- **Corrected Compatible-PDK Run ([precheck-compatible/](precheck-compatible/README.md)) — 12 / 12 Passed**:
  Using a separately staged copy of the action-selected `gf180mcuD` revision `e8daeda73ca8f5814dbc0b11d1d05802251a3750` (whose `RuleFramework` `gf180mcu.drc` accepts `variant`, `decks`, and `threads`), all 12 checks in [precheck-compatible/results.md](precheck-compatible/results.md) and [precheck-compatible/results.xml](precheck-compatible/results.xml) passed with zero errors/warnings in [precheck-compatible/precheck.log](precheck-compatible/precheck.log):
  - `KLayout GF180MCU DRC` ✅ (`51.83 s`, connectivity enabled, `metal_top=11K`, `metal_level=5LM`, **739** rule categories across FEOL/BEOL/connectivity/off-grid, **0** violations; [drc_gf180mcuD.xml](precheck-compatible/drc_gf180mcuD.xml))
  - `Antenna check` ✅ (`8.37 s`, 13 antenna decks, **24** `ANT.*` categories, **0** violations; [drc_antenna.xml](precheck-compatible/drc_antenna.xml))
  - `KLayout pin label overlapping drawing` ✅ (`33` checks), `KLayout zero area` ✅ (`0` shapes), `KLayout Checks` ✅, `Pin check` ✅, `Boundary check` ✅, `Power pin check` ✅, `Layer check` ✅, `Cell name check` ✅, `Analog pin check` ✅, and `Verilog syntax check` (`yowasp-yosys 0.63`) ✅.
- **Historical Initial Run ([precheck.md](precheck.md), [precheck.xml](precheck.xml))**:
  Retained for traceability; ran against the PnR PDK (`54435919abffb937387ec956209f9cf5fd2dfbee`) whose older `gf180mcu.drc` ignored `decks`/`variant`, resulting in identical 15-category (`MIMTM.*`/`DE.*`) geometry and antenna XMLs.

> [!IMPORTANT]
> **Metal Density & Separate Conclusions**:
> 1. Per upstream `precheck.py` (`klayout_gf180mcuD_drc` with `decks="all,-density,-antenna"`), **the official Tiny Tapeout project precheck defers metal density checks**, because user tiles rely on chip-level dummy metal fill inserted after project submission; precheck passing does **not** verify final assembled-chip density.
> 2. Corrected precheck ran using `open_pdks` `gf180mcuD` revision `e8daeda73ca8f5814dbc0b11d1d05802251a3750` (`KLayout 0.30.7`, Python `klayout 0.30.14`, `gdstk 0.9.52`, `yowasp-yosys 0.63`), while CI `default.nix` specifies `KLayout 0.30.4` / `Magic 8.3.568`. Keep nine-corner 27 MHz timing closure, corrected project precheck, final assembled-chip density, and the shared-chip supply voltage distinct.

---

## 4. Gate-Level Submission Test

Executed [test/test_submission.py](../../../../test/test_submission.py) (`GATES=yes`) against `closure-27mhz`'s routed powered netlist (`build/pnr/voltage-comparison/3v3/closure-27mhz/runs/wokwi/final/pnl/tt_um_kazenoko_talos2.pnl.v`) with PDK Verilog cell models:
- **Result**: `test_submission.programmed_spiking_submission` **PASSED** (`TESTS=1 PASS=1 FAIL=0 SKIP=0`, `127,223,000.00 ns` sim time, `194.32 s` wall time; [gate-level.xml](gate-level.xml)) under `iverilog 13.0 (stable)` and `cocotb 2.1.0`.
- **Scope Distinction**: This simulation runs with `-DGL_TEST -DFUNCTIONAL -DUSE_POWER_PINS -DSIM -DUNIT_DELAY=#1` (unit-delay functional equivalence only, without SDF back-annotation). The testbench's fixed `"all spikes and membranes match at 40 MHz"` log string reflects the RTL/testbench clock stimulus under unit-delay cells and does **not** verify 40 MHz extracted timing.

---

## 5. Power & Area Notes

- **Tool-estimated core power (`nom_tt_025C_3v30`, default switching activity)**: `8.237 mW` total (`6.197 mW` internal, `2.040 mW` switching, `0.580 µW` leakage).
- **Measured hardware power**: Not measured.

---

## 6. Tools, Hashes, and Reproduction Commands

- **PnR tools**: LibreLane `v3.0.17`, OpenROAD `dcf36133a369abc8f3c5e5738cd4d82e4903c0e0`, Yosys `0.62`, Magic `8.3.623`, KLayout `0.30.7`, Verilator `5.044`.
- **PDKs**: PnR/signoff `gf180mcuD` `open_pdks` `54435919abffb937387ec956209f9cf5fd2dfbee`; corrected official precheck `gf180mcuD` `e8daeda73ca8f5814dbc0b11d1d05802251a3750` (staged separately, see [precheck-compatible/deck.sha256](precheck-compatible/deck.sha256)).
- **Pinned precheck sources**: `TinyTapeout/tt-support-tools` `21568ef7dc774bfadfd3ff6793f36f8437d088b2`, `TinyTapeout/tt-gds-action` `df73a1e7b52e940423ff55f9354b2b8140d38cb7`.
- **Hashes**: [sources.sha256](sources.sha256) (matches unmodified RTL/config), [artifacts.sha256](artifacts.sha256) (built GDS, LEF, netlists, DEF, SPEFs, `resolved.json`, `metrics.json` archived under ignored `build/pnr/voltage-comparison/3v3/closure-27mhz/`).

### Reproduction Commands

1. **Run PnR (`talos-pnr` VM)** from staged `info.yaml`, `src/*.v`, [config-merged.json](config-merged.json), and `tt` (`7d2d2ef5`):
   ```sh
   CI=1 ~/librelane-bundle/squashfs-root/entrypoint librelane \
     --pdk gf180mcuD --run-tag wokwi --force-run-dir runs/wokwi \
     --hide-progress-bar src/config_merged.json
   ```
2. **Validate resolved config & all 9 corners independently**:
   ```sh
   python3 reports/voltage-comparison/3v3/closure-27mhz/verify_metrics.py \
     --resolved build/pnr/voltage-comparison/3v3/closure-27mhz/runs/wokwi/resolved.json \
     --metrics build/pnr/voltage-comparison/3v3/closure-27mhz/runs/wokwi/final/metrics.json
   ```
3. **Run official Tiny Tapeout GF180 precheck** (from `tt/precheck` with `runs/wokwi/final/{gds,lef}` + powered `pnl/*.pnl.v` copied as `<top>.v` alongside project `info.yaml`, using the compatible `e8daeda7` PDK staged separately):
   ```sh
   PDK_ROOT=/home/ivansamuel.guest/pnr/precheck-pinned/pdk-e8daeda7 PDK=gf180mcuD \
   python3 precheck.py --gds <tt_submission>/tt_um_kazenoko_talos2.gds --tech gf180mcuD
   ```
4. **Run gate-level submission test on macOS host**:
   ```sh
   cp build/pnr/voltage-comparison/3v3/closure-27mhz/runs/wokwi/final/pnl/tt_um_kazenoko_talos2.pnl.v test/gate_level_netlist.v
   PATH="$PWD/.venv/bin:$PATH" PDK_ROOT="$PWD/build/pnr/voltage-comparison/3v3/pdk" GATES=yes make -C test
   .venv/bin/python -m cocotb_tools.check_results test/results.xml
   rm -f test/gate_level_netlist.v
   ```
