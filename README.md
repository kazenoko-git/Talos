# Talos 2

A programmable **spiking neuromorphic processor** targeting 64 persistent leaky-integrate-and-fire neurons in a confirmed 2×2 GF180 tile allocation. Neurons retain membrane state, communicate through programmable ternary synapses, leak over time, fire at threshold, and reset.

**Architecture frozen: one shared engine, 64×8 LIF core, INT16 membranes, cache off and quad-SPI SRAM.** The default submission wrapper selects this configuration. The full 30k XOR batch across five marker-loss levels matched software exactly in RTL simulation. A 704-episode physical FPGA replay also matched software at a reported 20 MHz using FPGA-local memory and an RP2350 SPI host. External SRAM, carrier and ASIC/system power measurements remain pending. Final density fill and shuttle integration still need signoff.

The frozen image reached 70.89% on a held-out smartphone activity dataset, below simple host feature baselines. No general speed, energy or classification advantage over ESP32/Arduino/Raspberry Pi has been established.

The complete-step calculation takes **582.4 µs at 5 V / 40 MHz**, or **approximately 862.8 µs at 3.3 V / 27 MHz**, before host traffic. Talos 1 takes 1 µs for its smaller fixed 16-neuron network. Talos 2 trades throughput for programmable connectivity and wider state; no MCU speed or energy advantage has been demonstrated. See [latency and limitations](docs/latency-and-limitations.md).

## Start here

- [Larger physical FPGA replay](reports/fpga-fabricfox-batch/README.md): 704 episodes / 51,392 steps, including paired marker loss, matched software exactly.
- [FPGA build and initial replay](fpga/fabricfox/README.md).
- [Current validation and open signoff checks](reports/submission-validation/README.md).
- [Passing fabrication CI and layout viewer](reports/fabrication-ci-2026-11-28/README.md): GDS, precheck, gate simulation, RTL tests and datasheet passed.
- [Fabrication workflows and density-fill handoff](docs/fabrication.md).
- [Submission datasheet source](docs/info.md).
- [Full 30k XOR RTL comparison](reports/shared-image-rtl-30k/README.md).
- [Real sensor data and host feature baselines](reports/real-activity/README.md).
- [Remote FPGA, carrier and hardware replay prerequisites](hardware/validation.md).

- [Working build and host protocol](docs/spiking-build.md): actual implemented modules, RAM image, pin mapping and commands.
- [Burst SRAM measurements](reports/spiking-burst-2026-11-24/README.md): current step times and cell area.
- [Original build measurements](reports/spiking-build-2026-11-18/README.md): complete-core mapped area, tests and step cycles.
- [Spiking architecture](docs/talos2-spiking-architecture.md) and [numerical contract](docs/numerical-contract.md): intended behavior and design context.
- [Harder temporal experiments](reports/spiking-harder-2026-11-18/README.md): counter/recurrence ablations and current model limitations.
- [Talos 1 benchmark recap](docs/talos1-benchmark-review.md).

The previous dense proposal is [superseded](docs/archive/dense-proposal-2026-10-14/README.md). The abandoned dense helpers have been removed; the implementation uses persistent LIF neurons.

## Repository layout

- `docs/`: current architecture, numerical contract, implementation guide, remaining work and historical decisions.
- `src/`: LIF engine, host SPI, serial SRAM controller and submission wrapper.
- `test/`: unit/integration testbenches, frozen images and pin-level replay fixtures.
- `software/reference/`: temporal spiking oracle and image exporter.
- `software/host/`: portable C driver, Linux replay tool and Arduino bring-up example.
- `hardware/`: carrier-board requirements and later design files.
- `scripts/`: environment checks, benchmark/replay runners and hardware handoff packaging.
- `.devcontainer/`, `.vscode/`: development configuration inherited from the existing template.

See [remaining work](docs/remaining-work.md) for carrier validation and final signoff.

## Local development

Install Python 3.11 or newer and Icarus Verilog, then run:

```sh
make setup
make check-env
```

`make setup` creates a local `.venv` and installs the pinned simulation dependencies. `make check-env` checks Python dependencies and Icarus availability; it is not an RTL test or an area/timing check. The inherited devcontainer is an alternative setup and has not been rebuilt for this scaffold.

Use `make test-spiking`, `make test-host` and `make test-sqi` for the working implementation. With the environment active, `make -C test` tests the actual submission pins. GDS workflows select `main` (5 V / 40 MHz) and `talos2-3v3` (3.3 V / approximately 27 MHz). All three workflows cover the submission branches; see [fabrication](docs/fabrication.md) for the pinned tools, 5 V library selection, gate tests and final assembly checks. These workflows do not certify the final chip's post-fill density.

## Branches and local folders

All branches belong to [kazenoko-git/Talos](https://github.com/kazenoko-git/Talos):

- `talos_1`: the preserved implementation and planning snapshot; checked out in `../ttgf-verilog-template`.
- `main`: Talos 2 spiking design, 5 V / 40 MHz physical configuration.
- `talos2-3v3`: same spiking design, 3.3 V / approximately 27 MHz physical configuration.
- `talos_2`: development checkout in `../talos`; `main` and `talos2-3v3` are the submission variants.

The folders are linked Git worktrees: they share history/remotes, while checked-out files and branches are separate. Use `git -C ../ttgf-verilog-template status` or `git -C ../talos status` to inspect each. Do not delete the original checkout's `.git` directory; this checkout depends on it. Use Git worktree commands when moving/removing either checkout.

The inherited Apache-2.0 license is retained. Follow the organizer's authorship and physical FPGA testing requirements recorded in the [remaining-work checklist](docs/remaining-work.md).
