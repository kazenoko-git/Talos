# Larger physical FPGA comparison

This run uses the same frozen 1152-byte shared 64×8 image:
`9b1ea257a58fb12e97ea252f2a724d3efe6ef98f9e0586d0250837f8c25d4d2c`.
No ASIC RTL, connection map, weights, neuron parameters or task readouts were tuned.

Hardware is the real FabricFox iCE40UP5K on fpgas.online board `fpga-4`, with
`tt_um_talos2_spi456` loaded. The RP2350 reports a 20 MHz project clock and uses
native SoftSPI at 250 kHz. The FPGA-local serial/SQI memory emulator is 2 KiB;
this run does not validate a physical external SRAM, the custom carrier or ASIC power.

## Dataset and checks

704 fresh episodes, 73 steps each (51,392 network steps):

- 64 clean cases: eight per task across delayed recall, order, interval, XOR,
  coincidence, burst, rhythm anomaly and pulse parity.
- 640 marker-loss cases: the same 128 balanced XOR streams replayed at 0%, 10%,
  25%, 50% and 100% marker-loss probability, with nested masks. They are paired
  conditions, not 640 independent source streams.

Data seeds are 2811001–2811004 and 2811011–2811014 for clean tasks, 2811021 for
XOR and 2811022 for masks. Oracle traces were fixed before hardware replay. The
vectorized oracle's complete spike traces plus query/final states were checked
against the scalar oracle for 26 episodes spanning every task/condition.

Before replay, all image bytes were written and read back through actual board
SPI. Each hardware episode checks all 73 spike vectors, all 64 membrane values
at the query, and all 64 final membrane values. The RP2350 compares these with
the expected trace and emits the actual bytes. The host scorer independently
compares the captured bytes and applies the frozen task readouts.

`episodes.json` contains the frozen inputs and expected outputs; `chunks.json`
records bounded groups of eight and their source hashes. `transcripts/` retains
raw physical serial outputs and completion records. `source-sha256.json` and
`run.json` bind the image, bitstream, model fixture, source files and settings.
The reported wall time includes USB/WebSocket transfers and diagnostic state
reads; it is not inference-only chip throughput.

## Reproduction

On an idle board with the correct bitstream loaded:

```sh
PYTHONPATH=. .venv/bin/python scripts/prepare_physical_batch.py
.venv/bin/python scripts/prepare_remote_fpga.py
.venv/bin/python scripts/remote_fpga_repl.py fpga-4 build/fpgas-online/upload_image.py --timeout 180 --output reports/fpga-fabricfox-batch/image-readback.log
.venv/bin/python scripts/remote_fpga_repl.py fpga-4 fpga/fabricfox/batch_micropython.py --output reports/fpga-fabricfox-batch/helpers.log
.venv/bin/python scripts/run_physical_batch.py --board fpga-4
```

Re-score the archived captures without accessing any remote hardware:

```sh
PYTHONPATH=. .venv/bin/python scripts/score_physical_batch.py
.venv/bin/python scripts/render_physical_batch_report.py
```

Regenerating data overwrites the manifest; preserve archived evidence before a
new experiment. The runner reuses only complete chunks with matching source
and manifest hashes. Review the selected board and loaded design before resuming.

Screenshots are native Arc captures. The comparison page is a local report
rendered from verified results, not a modification of the service's website.

## Results — 28 November 2026

All 704 predictions matched software, with zero spike, query-membrane or final-membrane mismatches across 51,392 steps. All 64 clean cases were correct (eight per task).

| XOR marker-loss probability | Correct per 128 | FPGA accuracy | Software accuracy |
|---|---:|---:|---:|
| 0% | 128 | 100.00% | 100.00% |
| 10% | 126 | 98.44% | 98.44% |
| 25% | 121 | 94.53% | 94.53% |
| 50% | 114 | 89.06% | 89.06% |
| 100% | 110 | 85.94% | 85.94% |

The run took 658.5 seconds including host diagnostics and network transfers. All 1024 graph/parameter bytes were read back again afterward and matched the original configuration (SHA-256 `132076ebacea150fbe25a3df78c15d09d3195fe793f866da79fead3c348f2902`). The board clock was stopped afterward.

- [Standalone comparison report](report.html)
- [Results and trace hashes](results.json)
- [Live board screenshot](screenshots/live-fpga.jpg)
- [Comparison screenshot](screenshots/comparison.jpg)

This fresh 128-stream XOR sample is smaller than the software/RTL 30k study. Its percentages should not be treated as a precise estimate of population accuracy or as a physical full-30k replay.
