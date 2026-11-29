# Fabrication workflow

The repository contains three GitHub Actions workflows:

- `test`: reference, spiking engine, SPI/SQI system, portable C driver and
  submission-pin regressions. Publishes the submission waveform and test XML.
- `gds`: GF180MCU D place and route, submission packaging and layout rendering,
  followed by the official Tiny Tapeout precheck and a routed-netlist simulation.
  Deploys the layout viewer only after precheck and gate simulation pass.
- `docs`: validates `info.yaml` and `docs/info.md`, then builds the datasheet PDF.

The selected design is 64×8, INT16 membranes, cache disabled and quad SRAM in 2×2 tiles. `main` selects 5 V / 25 ns (40 MHz); `talos2-3v3` selects 3.3 V / 37.037 ns (approximately 27 MHz). Each supply configuration declares nine extracted timing corners. All three workflow definitions target `main`, `talos2-3v3` and `talos_2`. Only `main` deploys the public layout viewer, preventing alternative builds from replacing it. Check GitHub Actions for the results of each published revision. Submission-pin simulation reads the selected branch clock period from `src/config.json`.

The preserved [5 V CI results](../reports/fabrication-ci-2026-11-28/README.md) and [clean 3.3 V closure/precheck](../reports/voltage-comparison/3v3/closure-27mhz/review.md) remain separate dated evidence.

The voltage variants do not change the neuron RTL, frozen image or FPGA pin adapter.

## Measured core area

The preserved 5 V / 40 MHz CI result reports approximately 113,235 µm² of standard cells (50.62% core utilization). The clean 3.3 V / 27 MHz result reports approximately 136,004 µm² (60.80%). These are standard-cell areas, not free rectangular space or final-chip density. The allocated outline is 711.2 × 325.36 µm. Use the linked reports for exact metrics, corners and artifact hashes; the older planning estimates are [archived](archive/spiking-planning-2026-10-22/README.md).

## Reproducibility

The shared Tiny Tapeout actions are pinned to `ttgf26c` commit
`df73a1e7b52e940423ff55f9354b2b8140d38cb7`, and `tt-support-tools` to
`21568ef7dc774bfadfd3ff6793f36f8437d088b2`. LibreLane is 3.0.14.
The actual PDK revision is recorded in each submission artifact's `pdk.json`.
The earlier local PNR report remains separate evidence; compare its recorded
PDK revision with the CI artifact rather than assuming they match.

The GDS job follows the upstream action's commands but adds
`scripts/configure_submission.py` after `tt_tool.py --create-user-config`.
Upstream GF180 tools generate a 3.3 V `user_config.json`, which takes precedence
over `src/config.json`. Our explicit `config/gf180-5v.json` changes those generated
supply/corner entries to the selected 5 V contract. The script checks design
name, source count, die size, routing layer and 40 MHz settings before doing so.
The 3.3 V branch uses `config/gf180-3v3.json` and the preserved clean 27 MHz physical settings instead. These are supply characterizations of the same cell family. The script does not alter shared tools or weaken DRC/timing checks.

The default `test/Makefile` runs `test/test_submission.py` on `test/tb.v`.
`GATES=yes` switches only the design implementation to the routed netlist and
foundry cell models. Both modes drive the public pins, program/read back all
1152 model bytes, compare five complete steps with the scalar oracle, read all
64 membranes per step over host SPI, and test reset with retained SRAM mode and
output disable. Gate simulation uses functional cell models with unit delay;
it is not SDF back-annotation or a substitute for extracted static timing.

Local RTL command:

```sh
PATH="$PWD/.venv/bin:$PATH" make -C test
.venv/bin/python -m cocotb_tools.check_results test/results.xml
```

The abandoned dense unit tests and their Makefile selectors have been removed locally.

## Density: what still needs to happen

Our archived standalone-tile check reported five whole-die minimum-metal-density
items: M2.4, M3.4, M4.4, M5.4 and MT.3. Each report asks for greater than 30%
metal coverage. These are metal coverage requirements, not standard-cell
placement utilization. Adding RAM or logic to fill spare area is not the remedy.
The same archived run reported no main-geometry or antenna items.

A separate polygon-union measurement of that archived GDS gives the following
drawn-metal coverage over the whole tile (not a new rule-deck run):

| Layer | Coverage |
|---|---:|
| Metal 1 | 36.68% |
| Metal 2 | 9.69% |
| Metal 3 | 9.34% |
| Metal 4 | 8.32% |

The [measurement record](../reports/submission-validation/metal-coverage.json)
includes the exact GDS hash, tool version and method. No fill was added.

The pinned [official GF180 precheck](https://github.com/TinyTapeout/tt-support-tools/blob/21568ef7dc774bfadfd3ff6793f36f8437d088b2/precheck/precheck.py#L164-L170)
explicitly excludes density because metal fill is added after project precheck.
It separately checks antenna. We use that upstream policy without modifying or
disabling extra rules locally. Passing project precheck therefore does not mean
our isolated tile or the final assembled chip passed density.

For the Hack Club fabrication handoff:

1. Confirm with the integration team that the final assembly uses a post-precheck GF180 metal-fill
   stage, including fill over/around user macros and the selected metal stack.
2. Let that stage add legal dummy metal; keep our project tile unmodified unless
   the integration team requests project-level fill.
3. Obtain the final assembled-chip geometry, antenna and density results after
   fill. If project-level fill is requested instead, add it with the applicable
   GF180 rules and rerun DRC, extraction and timing before accepting the result.

No dummy metal was added in this task. The five archived density findings are
retained as evidence, not relabelled as clean. Final assembly signoff remains
the final chip integration team's responsibility and has not been demonstrated by project CI.

The carrier's physical SRAM test and electrical design are separate pending
items. FPGA-local memory tests do not prove those interfaces on a real carrier.

Source formatting and copyright edits change source hashes even when logic tokens match. Preserve archived source manifests; do not relabel the old artifacts as builds of the cleaned source. A fresh submission build must bind its own source hashes and artifacts.
