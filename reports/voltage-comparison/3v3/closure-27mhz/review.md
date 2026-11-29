# Independent verification — 29 November 2026

**Initial review verdict: nine-corner 27 MHz timing/electrical closure verified; full official
precheck coverage was not established by the archived `54435919` run.**

**Corrected precheck update (resolved 29 November 2026): official Tiny Tapeout precheck
with the action-pinned `e8daeda7` PDK deck passed all 12 checks across 739 geometry
categories and 24 antenna categories on the unchanged closure GDS.** See the
addendum below and [precheck-compatible/README.md](precheck-compatible/README.md).

## Checks performed

- Reran `verify_metrics.py` on the archived resolved configuration and metrics:
  passed. Independently checked the nine expected corners and unchanged 2.8 ns
  maximum-transition constraint.
- Negative controls: removed a corner metric, injected NaN slack, and added a
  slow-corner slew violation. The validator rejected all three.
- Verified all 15 source/configuration hashes and all 10 built-artifact hashes
  against the existing local files.
- The recorded gate-test XML has one passing test, no errors or failures.
  This is archived functional unit-delay evidence, not a newly rerun simulation.
- The source and 5 V configuration hashes match; changes since the preserved
  baseline are confined to voltage-experiment reports/review documentation.

## Verified closure result

| Metric | Result |
|---|---:|
| Clock period | 37.037 ns, approximately 27 MHz |
| Worst setup slack | +2.04236 ns |
| Worst hold slack | +0.17129 ns |
| Slew / fanout / capacitance violations | 0 / 0 / 0 across nine corners |
| Maximum transition constraint | 2.8 ns, retained |
| Standard-cell area | 136,004 square micrometres |
| Core utilization | 60.801% |

Compared with the previous 27 MHz run, area increases by 18,056 square
micrometres, approximately 15.3%, and utilization rises by 8.07 percentage points.

## P1: precheck driver/deck interface mismatch

The pinned upstream `tt-support-tools/precheck/precheck.py` at
`21568ef7dc774bfadfd3ff6793f36f8437d088b2` invokes `gf180mcu.drc` using
`variant`, `decks` and `threads`. It requests `all,-density,-antenna` for geometry
and `antenna` for the separate antenna check.

Inspected the actual installed deck in the already-running `talos-pnr` VM:

`~/.ciel/gf180mcuD/libs.tech/klayout/tech/drc/gf180mcu.drc`

That older interface instead reads `feol`, `beol`, `conn_drc`, `offgrid`, `thr`,
`metal_top`, `metal_level` and related separate switches. Its boolean helper
returns false for unset values. The newer `decks`/`variant` selection therefore
does not enable the intended main rule groups or select the antenna deck.

The archived geometry and antenna XML reports are byte-for-byte identical.
Both contain only 15 categories (MIMTM capacitor rules and DE dummy-exclusion
rules), with no antenna categories. The 12/12 wrapper result and zero reported
items consequently do not prove full geometry/antenna coverage. This is more
than a difference in tool versions.

### Required follow-up

Rerun official precheck on the exact hashed closure GDS using a PDK/deck release
compatible with the pinned official precheck driver, preferably the revision
selected by the official CI action. Archive the actual invocation, deck/PDK
versions, GDS hash, logs and report databases. Confirm that geometry rule groups
and the dedicated antenna rules actually execute and report distinct categories.

Alternatively, run the older PDK's native `run_drc.py` with its documented main
and antenna options as additional independent DRC evidence. Label that correctly;
it is not a replacement for validating official precheck compatibility.

The timing, slew and functional results above remain useful. Do not label this
candidate fully prechecked until the corrected run completes. Final chip-wide
metal density and the actual shared-chip supply remain separate confirmations.

## Resolution addendum — 29 November 2026

Follow-up executed cleanly under [precheck-compatible/](precheck-compatible/README.md):
- Verified input artifact SHA256 hashes (`sources.sha256` and `artifacts.sha256`) unchanged; retained PnR PDK (`54435919abffb937387ec956209f9cf5fd2dfbee`) intact.
- Inspected pinned `TinyTapeout/tt-gds-action@df73a1e7b52e940423ff55f9354b2b8140d38cb7` (`precheck/action.yml`) and separately staged its selected `gf180mcuD` revision `e8daeda73ca8f5814dbc0b11d1d05802251a3750` (`common.tar.zst` SHA256 `d7e4295eee4060d562527f84988b054f8123a2992b8d6d3884b09439b61e8e33`), whose `gf180mcu.drc` (`992ed4...`) accepts `variant`, `decks`, and `threads`.
- Reran pinned `tt-support-tools` `21568ef7dc774bfadfd3ff6793f36f8437d088b2` precheck (`KLayout 0.30.7`, `klayout_py 0.30.14`, `gdstk 0.9.52`, `yowasp-yosys 0.63`) on the exact unchanged closure GDS, LEF, powered netlist, and `info.yaml`.
- All **12/12** checks passed with zero errors or warnings in [precheck.log](precheck-compatible/precheck.log): `KLayout GF180MCU DRC` (`51.83 s`, connectivity enabled, `metal_top=11K`, `metal_level=5LM`, **739** categories, **0** violations) and `Antenna check` (`8.37 s`, `13` antenna decks, **24** `ANT.*` categories, **0** violations), plus pin-label overlap (`33` checks), zero-area (`0`), pin, boundary, power-pin, layer, cell-name, analog-pin, and Verilog syntax checks.

Separate conclusions remain:
1. Nine-corner 27 MHz timing/electrical closure (`+2.04236 ns` setup, `+0.17129 ns` hold, 0/0/0 slew/fanout/cap violations).
2. Corrected official Tiny Tapeout GF180 project precheck (`12/12` passed across 739 geometry + 24 antenna categories).
3. Final assembled-chip metal density (excluded by project precheck `decks=all,-density,-antenna`; deferred to chip-finishing dummy fill).
4. Shared-chip actual supply voltage (unresolved organizer clarification).
