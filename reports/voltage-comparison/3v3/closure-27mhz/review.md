# Independent verification — 29 November 2026

**Verdict: nine-corner 27 MHz timing/electrical closure verified; full official
precheck coverage is not established by the archived run.**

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
