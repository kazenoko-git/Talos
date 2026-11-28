# Fabrication workflow

The `talos_2` branch runs three GitHub Actions workflows:

- `test`: reference, spiking engine, SPI/SQI system, portable C driver and
  submission-pin regressions. Publishes the submission waveform and test XML.
- `gds`: GF180MCU D place and route, submission packaging and layout rendering,
  followed by the official Tiny Tapeout precheck and a routed-netlist simulation.
  Deploys the layout viewer only after precheck and gate simulation pass.
- `docs`: validates `info.yaml` and `docs/info.md`, then builds the datasheet PDF.

The flow preserves the selected 64x8 configuration: cache disabled, quad SRAM,
2x2 tiles, 25 ns core clock, 5 V supply, nine extracted timing corners. It does
not change the neuron RTL, frozen image or FPGA pin adapter.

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
It does not alter the shared tools' source or weaken DRC/timing checks.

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

The older dense unit tests remain available with `make -C test DUT=ternary_pe`
and `DUT=output_scaler`; they are not the submission test.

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

1. Confirm their assembler uses the expected post-precheck GF180 metal-fill
   stage, including fill over/around user macros and the selected metal stack.
2. Let that stage add legal dummy metal; keep our project tile unmodified unless
   the assembler requests project-level fill.
3. Obtain the final assembled-chip geometry, antenna and density results after
   fill. If project-level fill is requested instead, add it with the applicable
   GF180 rules and rerun DRC, extraction and timing before accepting the result.

No dummy metal was added in this task. The five archived density findings are
retained as evidence, not relabelled as clean. Final assembly signoff remains
the assembler's responsibility and has not been demonstrated by project CI.

The carrier's physical SRAM test and electrical design are separate pending
items. FPGA-local memory tests do not prove those interfaces on a real carrier.
