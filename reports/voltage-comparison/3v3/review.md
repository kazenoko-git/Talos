# Independent artifact review — 28 November 2026

Reviewed the saved configurations, metrics, STA reports, gate-test XML and local
build artifacts. No new place-and-route or gate simulation was run for this review.

## Verified

- All ten recorded live-source/configuration hashes match.
- All 18 recorded build-artifact hashes match the local files.
- Staged RTL matches live RTL in the initial, tuned 40 MHz and 27 MHz builds.
- The resolved builds use the intended 3.3/3.0/3.6 V libraries and nine corners.
- Saved metrics support the reported setup/hold, area and violation counts.
- The gate-test XML records a functional pass for the tuned 40 MHz netlist.
  It is unit-delay simulation, not evidence that failing extracted timing passes.

## Findings

1. **No fully clean 3.3 V operating point has been established.** The best
   reported 40 MHz attempt still fails setup and hold. The 27 MHz build passes
   setup/hold across all nine corners, but has 33 slew violations against its
   configured 2.8 ns limit. Call it a setup/hold pass, not complete signoff.

2. **Flow completion does not enforce the report's full acceptance conditions.**
   The resolved configuration has `TIMING_VIOLATION_CORNERS=["*tt*"]`,
   `MAX_SLEW_VIOLATION_CORNERS=[""]` and
   `MAX_CAP_VIOLATION_CORNERS=[""]`. The log reports slow-corner slew findings
   and subsequently prints "No max slew violations found" before completing.
   The report correctly inspects the raw metrics separately. Future acceptance
   checks should explicitly enforce all intended corners, including SS, so a
   successful process exit cannot be mistaken for a fully passing design.

3. **The DRC column is narrower than final project precheck.** These builds
   disable `RUN_KLAYOUT_DRC`; the recorded zero covers routing/Magic checks,
   not a new official GF180 KLayout project precheck on the 3.3 V GDS.
   Run that precheck for a selected 3.3 V candidate. Final assembly density
   remains separate as before.

4. **Maximum transition is not a cell-speed measurement.** The README infers
   approximately half-speed cells from the ratio of library `max_transition`
   limits. That ratio does not establish propagation-delay scaling or prove
   the cause of the initial OOM. Use actual cell delay tables/path reports and
   memory logs for those claims. The OOM is an incomplete experiment, not a
   completed 40 MHz timing failure.

The 5 V baseline used LibreLane 3.0.14 while the new runs use 3.0.17. This does
not invalidate their individual results, but a controlled voltage-only
comparison should also run a 5 V control with the same toolchain/settings.

## Recommended next experiment

Close the 27 MHz slew findings while preserving its positive setup/hold slack.
The inherited 2.8 ns budget may be conservative, but validate the applicable
cell-pin, clock and interface requirements before changing it. A larger library
limit alone is not justification to waive the configured transition budget.

For another 40 MHz attempt, the saved tuned-baseline report identifies host
write-data to spike-state paths and engine-state to accumulator paths. Physical
tuning has not established 40 MHz feasibility, and these trials do not prove a
global maximum frequency or a fundamental architectural limit.
