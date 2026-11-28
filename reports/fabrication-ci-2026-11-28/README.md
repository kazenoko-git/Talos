# Fabrication CI — 28 November 2026

All project workflows passed for source commit
`d59356e9a46ed63310483f0b66a944d2636ed94e` on `talos_2`:

| Workflow/check | Result | Run |
|---|---|---|
| GF180 GDS build and rendering | Passed | [gds](https://github.com/kazenoko-git/Talos/actions/runs/46164994851) |
| Official Tiny Tapeout precheck | All 12 checks passed | Same GDS run |
| Routed gate-netlist SPI/SQI simulation | Passed | Same GDS run |
| Layout viewer deployment | Passed | Same GDS run |
| Reference, engine, SPI/SQI, host and submission RTL tests | Passed | [test](https://github.com/kazenoko-git/Talos/actions/runs/46164994875) |
| Datasheet validation and PDF generation | Passed | [docs](https://github.com/kazenoko-git/Talos/actions/runs/46164995005) |

The [published layout viewer](https://kazenoko-git.github.io/Talos/) returns
successfully, and its downloaded OAS matches the successful CI artifact byte
for byte. GitHub Pages permits deployments from `talos_2` as well as the
previously allowed `main` branch.

## Physical implementation

- 64 neurons, eight programmable ternary connections per neuron, cache off,
  quad SRAM interface. No neuron RTL changed in this workflow task.
- 2x2 GF180MCU D tile, 711.2 x 325.36 micrometres; 5 V library contract.
- 40 MHz target; all nine extracted timing corners passed.
- Standard-cell area: 113,235 square micrometres. Core utilization: 50.6222%.
- Worst setup slack: +2.83236 ns; worst hold slack: +0.04416 ns.
- Zero final routing DRC, Magic DRC, LVS, antenna, slew, fanout or capacitance
  violations in the corresponding build metrics/checks.
- LibreLane 3.0.14, PDK revision `54435919abffb937387ec956209f9cf5fd2dfbee`.

The gate test uploads and reads back the complete 1152-byte programmed model,
compares all 64 spikes and membranes for five input frames with the scalar
oracle, and checks reset with retained SRAM mode and output disable. It uses
functional unit-delay foundry cell models, not SDF back-annotation. The waveform
is available in the `gatelevel_test_results` artifact. Gate simulation took
421.932 seconds of runner time; this is not physical chip performance.

## Evidence and remaining scope

- [Machine-readable run records, source and artifact hashes](results.json).
- [Official precheck summary](precheck.md) and [test XML](precheck.xml).
- [Gate simulation XML](gate-level.xml).
- [Routed implementation metrics](metrics.csv).

The GDS workflow retains `tt_submission`, `GDS_logs`, `gds_render`,
`precheck_reports` and `gatelevel_test_results` artifacts. Download a copy with:

```sh
gh run download 46164994851 --repo kazenoko-git/Talos
```

Final assembled-chip metal fill/density remains a separate integration check.
The official project precheck intentionally defers density until after fill;
the five archived standalone density findings were not erased or declared
clean. See [the fill handoff](../../docs/fabrication.md#density-what-still-needs-to-happen).

Physical external SRAM, carrier electrical validation and measured ASIC/system
power remain separate from these CI checks and the earlier physical FPGA run.
