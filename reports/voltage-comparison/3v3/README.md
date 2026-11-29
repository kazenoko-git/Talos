# 3.3 V vs 5 V Place-and-Route Comparison (`64×8` Spiking Architecture)

This experiment runs a separate **3.3 V** GF180MCU D place-and-route evaluation of Talos 2's existing **64×8** spiking architecture (`CACHE_NEURONS=0`, quad-SPI SRAM, 2×2 tile `711.2 × 325.36 µm`) targeting **40 MHz (`25 ns`)**, and compares it against the passing **5 V** CI implementation ([run 46164994851](https://github.com/kazenoko-git/Talos/actions/runs/46164994851), archived in [fabrication-ci-2026-11-28](../../fabrication-ci-2026-11-28/README.md)).

> [!NOTE]
> All neuron RTL, pin mappings, tile geometry, and the repository's 5 V submission configuration (`src/config.json`, `config/gf180-5v.json`, `scripts/configure_submission.py`) remain unmodified. This experiment does not establish the shared chip's actual supply voltage; that remains an organizer clarification.

## Library and Resolved Configuration Verification

1. **PDK 3.3 V libraries verified (`gf180mcu_fd_sc_mcu7t5v0`)**: Inspected directly from `open_pdks` revision `54435919abffb937387ec956209f9cf5fd2dfbee`:
   - `gf180mcu_fd_sc_mcu7t5v0__tt_025C_3v30.lib`: `nom_voltage = 3.3 V`, `nom_temperature = 25 °C`, cell `max_transition = 8.6 ns`
   - `gf180mcu_fd_sc_mcu7t5v0__ss_125C_3v00.lib`: `nom_voltage = 3.0 V`, `nom_temperature = 125 °C`, cell `max_transition = 15.6 ns`
   - `gf180mcu_fd_sc_mcu7t5v0__ff_n40C_3v60.lib`: `nom_voltage = 3.6 V`, `nom_temperature = −40 °C`, cell `max_transition = 5.2 ns`
   - Compare 5 V slow corner `ss_125C_4v50.lib`: `nom_voltage = 4.5 V`, `nom_temperature = 125 °C`, cell `max_transition = 7.0 ns`.
2. **Nine RC/timing corners**: `nom`, `min`, and `max` RC extraction corners paired with `tt_025C_3v30`, `ss_125C_3v00`, and `ff_n40C_3v60` ([gf180-3v3-supply.json](gf180-3v3-supply.json)).
3. **Override and resizing check**: Upstream `tt-support-tools` `GF180MCUDTech` generates a 3.3 V `user_config.json` that overrides `src/config.json`. Verified `resolved.json` in every run used `DEFAULT_CORNER = nom_tt_025C_3v30`, all nine `3v30`/`3v00`/`3v60` `STA_CORNERS`, `RSZ_CORNERS = ["max_ss_125C_3v00"]`, and dotlib voltage `3.3 V` (IR-drop worst `VPWR` = `3.29993 V`–`3.29996 V` vs `4.99989 V` at 5 V).

## 3.3 V vs 5 V Comparison Table

| Run | Supply / Target | 9-Corner Pass? | Worst Setup Slack | Worst Hold Slack | Stdcell Area (µm²) | Core Util | Slew / Fanout / Cap Vio | DRC / Antenna / LVS |
|---|---|---|---:|---:|---:|---:|---|---|
| **5 V CI baseline** (`46164994851`) | 5.0 V @ 40 MHz (`25 ns`) | **Yes** | **+2.832 ns** | **+0.044 ns** | 113,235 | 50.62% | 0 / 0 / 0 | 0 / 0 / 0 |
| **3.3 V Initial** (exact 5 V physical settings, `RSZ_CORNERS` → `max_ss_125C_3v00`) | 3.3 V @ 40 MHz (`25 ns`) | **Failed (OOM in step 32)** | — (mid-PnR TT `−51.02 ns` async / `−9.01 ns` r2r) | — | — | — | — | — |
| **3.3 V Tuned baseline** (`AREA 0`, default repair margins 20% / 10% / 10%) | 3.3 V @ 40 MHz (`25 ns`) | **No** (passes 6 TT/FF; fails 3 SS) | **−5.652 ns** (`max_ss_125C_3v00`) | **+0.053 ns** (`max_ss_125C_3v00`) | 115,891 | 51.81% | **97** / 0 / 0 | 0 / 0 / 0 |
| **3.3 V Tuned delay** (`DELAY 1`, post-GRT resizer, 20% / 20% / 20%) | 3.3 V @ 40 MHz (`25 ns`) | **No** (fails 3 SS setup + 1 SS hold) | **−3.243 ns** (`max_ss_125C_3v00`) | **−0.037 ns** (`max_ss_125C_3v00`) | 127,313 | 56.92% | **179** / 0 / 0 | 0 / 0 / 0 |
| **3.3 V Verified lower clock (27 MHz)** (`AREA 0`, 20% / 25% / 20%) | 3.3 V @ **27.0 MHz** (`37.037 ns`) | **Setup & Hold Pass** (33 slew vio vs 2.8 ns limit) | **+0.667 ns** (`max_ss_125C_3v00`) | **+0.158 ns** (`min_ff_n40C_3v60`) | 117,948 | 52.73% | **33** / 0 / 0 | 0 / 0 / 0 |
| **3.3 V Closed 27 MHz** ([closure-27mhz](closure-27mhz/README.md), `buf_2` min, padding 2, 9-corner enforced) | 3.3 V @ **27.0 MHz** (`37.037 ns`) | **Yes (all 9 corners + compatible precheck + GL)** | **+2.042 ns** (`max_ss_125C_3v00`) | **+0.171 ns** (`min_ff_n40C_3v60`) | 136,004 | 60.80% | **0** / 0 / 0 | 0 / 0 / 0 ([compatible `e8daeda7` precheck 12/12](closure-27mhz/precheck-compatible/README.md)) |
| **3.3 V Verified lower clock (25 MHz)** (`AREA 0`, 20% / 10% / 10%) | 3.3 V @ **25.0 MHz** (`40.0 ns`) | **Setup & Hold Pass** (130 slew vio vs 2.8 ns limit) | **+3.385 ns** (`max_ss_125C_3v00`) | **+0.144 ns** (`max_ff_n40C_3v60`) | 115,312 | 51.55% | **130** / 0 / 0 | 0 / 0 / 0 |

Additional intermediate lower-frequency attempts that still failed slow-corner setup (`max_ss_125C_3v00`) are recorded in [results.json](results.json):
- `verify-33mhz` (`30.3 ns`, `DELAY 1`, 25%/30% slew margins): area `132,362 µm²` (59.17%), worst setup `−5.050 ns`, hold `+0.135 ns`, 69 slew violations.
- `verify-32mhz` (`31.25 ns`, `AREA 0`, 25%/25% slew margins): area `118,892 µm²` (53.15%), worst setup `−6.095 ns`, hold `+0.152 ns`, 36 slew violations.
- `verify-30mhz` (`33.333 ns`, `DELAY 1`, 20%/10% margins): area `124,876 µm²` (55.83%), worst setup `−4.636 ns`, hold `+0.145 ns`, 246 slew violations.

## Why Initial 40 MHz Failed & Limiting Paths

1. **Initial run OOM in `OpenROAD.RepairDesignPostGPL`**: Keeping the 5 V-tuned `MAX_TRANSITION_CONSTRAINT = 2.8 ns` and `DESIGN_REPAIR_MAX_SLEW_PCT = 40` sets a `1.68 ns` repair target at `max_ss_125C_3v00` (`3.0 V, 125 °C`). Because 3.0 V standard cells are roughly half as fast as at 4.5 V (`ss_125C_3v00` library `max_transition` is `15.6 ns` vs `7.0 ns` at `4.5 V`), `repair_design` hit the 7.7 GiB VM RAM limit (OOM kill at iteration 690, `+3.2%` area, 2,313 nets remaining). Switching to LibreLane's default margins (`20%` post-GPL, `10%` post-GRT) resolved the crash in 3 seconds.
2. **Slow-corner (`max_ss_125C_3v00`) setup bottleneck at 40 MHz (`tuned-40mhz`)**:
   - **Worst path group (`−5.652 ns` to `−5.411 ns`)**: `u_core.u_host.wr_data[5]` (`_5260_`) → host write decode / spike-injection logic → `u_core.padded_spikes[52..55]` (`_4902_` worst).
   - **Second path group (`−4.516 ns` to `−3.830 ns`)**: `u_core.u_host.wr_data[2]` (`_5257_`) → `u_core.padded_spikes[36..39]` (`_4884_` worst).
   - **Third path group (`−4.040 ns` to `−3.149 ns`)**: `u_core.u_engine.state[2]` (`_5045_`) → `u_core.u_engine.current[14]` (`_4750_` worst).
   - Across all 9 corners, all six `tt_025C_3v30` (`+8.53` to `+9.01 ns`) and `ff_n40C_3v60` (`+12.63` to `+12.75 ns`) corners passed setup easily; only the three `ss_125C_3v00` (`3.0 V, 125 °C`) corners violated (`−3.684 ns` min-RC, `−4.586 ns` nom-RC, `−5.652 ns` max-RC).
3. **Slew violations against 5 V limit (`2.8 ns`)**: `tuned-40mhz` has 97 pin slew violations in `max_ss_125C_3v00` (worst `4.418 ns` on `fanout580/I` / `fanout774/Z`), zero in all `tt`/`ff` corners, and zero fanout or capacitance violations. All pins remain well within the `ss_125C_3v00` library limit (`15.6 ns`), though 33–130 pins exceed the 5 V-tuned `2.8 ns` constraint.
4. **Physical-flow tuning observations**: Delay-oriented synthesis (`SYNTH_STRATEGY="DELAY 1"`) plus `RUN_POST_GRT_RESIZER_TIMING=true` recovered 2.41 ns of slow-corner setup slack (`−5.652 ns` → `−3.243 ns`) at +11,422 µm² stdcell area, still missing 40 MHz. Increasing slew-repair margins (`25%`/`30%`) added timing-repair buffer bloat (`132,362 µm²`) that degraded critical path delay.
5. **Highest verified lower frequency**: **27.0 MHz (`37.037 ns`)** (`verify-27mhz`) passed setup (`+0.667 ns`) and hold (`+0.158 ns`) across all nine extracted corners, with zero fanout, capacitance, detailed-route DRC, Magic DRC, antenna, and LVS errors (33 slew violations against `2.8 ns` in `max_ss_125C_3v00`, 0 in `tt`/`ff` and `min_ss`). Note: this is a directly verified PnR run at 27.0 MHz, not an extrapolated clock.

## Power Comparison (Tool-Estimated vs Measured)

- **Tool-estimated core power (OpenROAD `nom_tt` corner, default switching activity)**:
  - **5 V @ 40 MHz** (`nom_tt_025C_5v00`): `29.88 mW` (`23.04 mW` internal, `6.84 mW` switching, `1.29 µW` leakage).
  - **3.3 V @ 40 MHz** (`tuned-40mhz`, `nom_tt_025C_3v30`): `11.98 mW` (`9.02 mW` internal, `2.96 mW` switching, `0.56 µW` leakage).
  - **3.3 V @ 27 MHz** (`verify-27mhz`, `nom_tt_025C_3v30`): `8.09 mW` (`6.07 mW` internal, `2.02 mW` switching, `0.56 µW` leakage).
- **Measured silicon / hardware power**: **Not measured** (no physical ASIC or 3.3 V carrier power measurement was performed in this experiment).

## Gate-Level Simulation (`tuned-40mhz` Netlist)

Executed the submission testbench (`test/test_submission.py`) with `GATES=yes` against the `tuned-40mhz` routed powered netlist (`build/pnr/voltage-comparison/3v3/tuned-40mhz/runs/wokwi/final/pnl/tt_um_kazenoko_talos2.pnl.v`) and PDK cell models:
- Result: **PASSED** (`TESTS=1 PASS=1 FAIL=0 SKIP=0`, `127,223,000 ns` sim time, `201.93 s` wall time; recorded in [gate-level.xml](gate-level.xml)).
- Scope note: Functional unit-delay (`#1`) simulation verifies logical/pin equivalence of the routed netlist; it is not SDF back-annotated timing and does not override the static timing violations at `ss_125C_3v00`.

## Tools, PDK, and Reproduction

- **LibreLane**: `v3.0.17` (inside Lima `talos-pnr` VM; CI used `v3.0.14`)
- **PDK**: `gf180mcuD`, `open_pdks` revision `54435919abffb937387ec956209f9cf5fd2dfbee` (identical to CI)
- **Simulation**: `iverilog 13.0 (stable)`, `cocotb 2.1.0`
- **Source hashes**: [sources.sha256](sources.sha256) (identical RTL and config hashes to CI commit `d59356e9a46ed63310483f0b66a944d2636ed94e`)
- **Ignored build artifacts**: `build/pnr/voltage-comparison/3v3/{initial-40mhz,tuned-40mhz,tuned-delay-40mhz,verify-33mhz,verify-32mhz,verify-30mhz,verify-27mhz,verify-25mhz}/`

### Reproduction Commands

1. Stage an isolated directory containing `info.yaml`, `src/*.v`, `src/config.json` (with `RSZ_CORNERS` set to `["max_ss_125C_3v00"]` and desired `DESIGN_REPAIR_MAX_SLEW_PCT` / `CLOCK_PERIOD`), merge [gf180-3v3-supply.json](gf180-3v3-supply.json) into `src/user_config.json` and `src/config_merged.json`, and run:
   ```sh
   CI=1 librelane --pdk gf180mcuD --run-tag wokwi --force-run-dir runs/wokwi --hide-progress-bar src/config_merged.json
   ```
2. Run the submission gate-level test against the resulting powered netlist:
   ```sh
   cp build/pnr/voltage-comparison/3v3/tuned-40mhz/runs/wokwi/final/pnl/tt_um_kazenoko_talos2.pnl.v test/gate_level_netlist.v
   PATH="$PWD/.venv/bin:$PATH" PDK_ROOT="$PWD/build/pnr/voltage-comparison/3v3/pdk" GATES=yes make -C test
   .venv/bin/python -m cocotb_tools.check_results test/results.xml
   rm -f test/gate_level_netlist.v
   ```
