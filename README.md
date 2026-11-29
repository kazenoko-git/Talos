# Talos 2

> **64 programmable spiking neurons, 512 ternary synapse slots, 700.8 million bit-exact membrane checks, 582× slower than Talos 1 — and still loses to basic statistics.**

Talos 2 is a programmable **spiking neuromorphic processor** built for a confirmed **2×2 GF180MCU D** tile (`711.2 × 325.36 µm`). Unlike [Talos 1](docs/talos1-benchmark-review.md)'s fixed 16-neuron wiring, Talos 2 lets you reprogram who talks to whom — excitatory (`+1`), inhibitory (`-1`), or ignored (`0`) — alongside per-neuron thresholds, leaks, recurrent gains, biases, and signed 16-bit membranes.

The catch? Sixty-four programmable neurons don't fit in on-chip flip-flops, so the network lives in external quad-SPI SRAM and shares **one** pipelined arithmetic engine. It works, it's been verified across millions of timesteps and a real FPGA, and it's a living demonstration of the von Neumann bottleneck.

**[Explore the interactive ASIC layout viewer ↗](https://kazenoko-git.github.io/Talos/)** · **[Read the submission datasheet](docs/info.md)**

---

## Chip diagram & architecture

![Talos 2 GF180MCU D 2x2 chip diagram from GDS](docs/images/talos2-chip-diagram.png)

*Annotated physical layout rendered directly from the routed 5 V CI GDS (`711.20 × 325.36 µm`, `Metal1–Metal4`, 3,765 active standard cells + 7,785 fill/tap/decap cells). All Host SPI (`ui[0..2]`, `uo[0..2]`), QSPI SRAM (`uio[0..5]`), and clock/reset pins exit along the top edge (`y = 324.86 µm`).*

```text
  ┌───────────────────┐  SPI Mode 0   ┌─────────────────────────────────┐  4-wire QSPI   ┌───────────────────┐
  │  Host MCU / RP2350├──────────────►│     Talos 2 (2×2 GF180MCU)      │◄──────────────►│   External SRAM   │
  │  16-bit input     │  (≤ clk/16)   │  • 64 LIF neurons (INT16 state) │  IO0–IO3       │  1,152 B image:   │
  │  8-byte readout   │◄──────────────┤  • 64-bit frozen spike snapshot │  (no cache)    │   512 B graph     │
  └───────────────────┘  IRQ + MISO   │  • 1 shared pipelined LIF unit  │                │   512 B params    │
                                      └─────────────────────────────────┘                │   128 B membranes │
                                                                                         └───────────────────┘
```

**Architecture frozen:** `64×8` LIF core, INT16 membranes, cache off, quad-SPI SRAM, one shared pipelined engine. (An earlier dense NPU detour was [superseded and archived](docs/archive/dense-proposal-2026-10-14/README.md).)

## At a glance: Talos 1 vs. Talos 2

| Metric | Talos 1 (`talos_1`) | Talos 2 — 5 V (`main`) | Talos 2 — 3.3 V (`talos2-3v3`) |
| --- | ---: | ---: | ---: |
| Neurons / fan-in | 16 (fixed) | 64 × 8 (programmable) | 64 × 8 (programmable) |
| Membrane precision | Signed 8-bit | Signed 16-bit | Signed 16-bit |
| Network storage | On-chip registers | External QSPI SRAM (1,152 B) | External QSPI SRAM (1,152 B) |
| Target core clock | 16 MHz | 40 MHz | 27.0 MHz (`37.037 ns`) |
| Core cycles / step | 16 | 23,296 | 23,296 |
| Step latency *(excl. host SPI)* | **1.0 µs** | **582.4 µs** | **~862.8 µs** |
| Standard-cell area / util. | 1×1 tile | 113,235 µm² (50.62%) | 136,004 µm² (60.80%) |
| Timing corners & precheck | — | 9/9 corners · 12/12 precheck | 9/9 corners · 12/12 compatible precheck |

## Verification: waveforms & physical FPGA

### Talos 2 gate-level waveform (`5 V @ 40 MHz` simulation)

![Talos 2 5 V gate-level waveform showing Host SPI transactions, busy step pulses, IRQ, and QSPI memory traffic](docs/images/talos2-5v-waveform.jpg)

*Pin-level `gl/tb.fst` trace in Surfer: `host_cs_n`/`host_sck`/`host_mosi`/`host_miso` drive SPI Mode 0 commands and spike readouts, while `busy`, `irq`, and `uo`/`uio`/`qin`/`qout`/`qoe` show external QSPI SRAM handshakes across timesteps.*

### Talos 1 simulation waveform (`16 MHz` comparison)

![Talos 1 simulation waveform showing SPI transactions, step_tick, 16-cycle busy pulses, and spikes_out](docs/images/talos1-waveform.png)

*Talos 1 `test/tb.fst` trace in Surfer: each `step_tick` completes in a single `16`-cycle (`1.0 µs`) `busy` pulse and updates `spikes_out[15:0]` directly on `uo_out` / `uio_out` without external memory traffic.*

### Physical FPGA replay (`TT FPGA emulation board 4`)

![Talos 2 running on TT FPGA emulation board 4 with live serial SPI batch telemetry](docs/images/fpga-board4.jpg)

*Remote [FabricFox iCE40UP5K](reports/fpga-fabricfox-batch/README.md) (`fpga-4`, bitstream `tt_um_talos2_spi456`, RP2350 host SPI at 250 kHz, 20 MHz project clock, 2 KiB FPGA-local SRAM emulator) verifying 704/704 episodes (51,392 steps) bit-for-bit against the Python software oracle.*

## The good, the honest, and the bottleneck

- **700,800,000 membrane checks, 0 mismatches:** The full [30k temporal XOR RTL sweep](reports/shared-image-rtl-30k/README.md) (150,000 episodes / 10.95M timesteps across 5 marker-loss levels) matched the software oracle bit-for-bit.
- **704/704 on a physical FPGA:** Replayed on a remote [FabricFox iCE40UP5K](reports/fpga-fabricfox-batch/README.md) (51,392 steps, 20 MHz reported core clock, RP2350 SPI host, 2 KiB local SRAM emulator) with 100% software agreement.
- **Defeated by basic statistics:** On held-out [UCI smartphone activity data](reports/real-activity/README.md), the frozen reservoir hit **70.89%**, trailing simple host-side sensor moments (**84.80%**). No speed, energy, or accuracy advantage over an ESP32/Arduino/Raspberry Pi is claimed.
- **582× slower per step than Talos 1:** Dragging 1,280 bytes of graph, parameter, and membrane payload across a 4-wire serial bus every timestep dominates runtime. Read the full breakdown in [latency and limitations](docs/latency-and-limitations.md).
- **Still pending before victory lap:** Final shuttle metal-fill/density signoff (project precheck intentionally excludes `density`), real external 23LC1024-class SRAM + carrier PCB validation, shared-chip supply confirmation, and fabricated silicon timing/power measurements. See [remaining work](docs/remaining-work.md).

## Explore the repo

### Hardware & verification evidence
- [Physical FPGA replay (704 episodes)](reports/fpga-fabricfox-batch/README.md) · [FPGA build & initial replay](fpga/fabricfox/README.md)
- [5 V Fabrication CI & interactive layout viewer](reports/fabrication-ci-2026-11-28/README.md) · [3.3 V @ 27 MHz closure & compatible precheck](reports/voltage-comparison/3v3/closure-27mhz/README.md) · [Current validation & open signoff checks](reports/submission-validation/README.md)
- [30k XOR RTL comparison](reports/shared-image-rtl-30k/README.md) · [Real sensor data vs. host baselines](reports/real-activity/README.md)
- [Burst SRAM measurements](reports/spiking-burst-2026-11-24/README.md) · [Original build measurements](reports/spiking-build-2026-11-18/README.md) · [Harder temporal experiments](reports/spiking-harder-2026-11-18/README.md)

### Architecture, protocol & fabrication docs
- [Submission datasheet](docs/info.md) · [Latency & limitations](docs/latency-and-limitations.md) · [Remaining work](docs/remaining-work.md)
- [Working build & host protocol](docs/spiking-build.md) — modules, 1,152-byte SRAM image, pin mapping, and SPI commands
- [Spiking architecture](docs/talos2-spiking-architecture.md) · [Numerical contract](docs/numerical-contract.md) · [Fabrication & density-fill handoff](docs/fabrication.md)
- [Remote FPGA & carrier prerequisites](hardware/validation.md) · [Talos 1 benchmark recap](docs/talos1-benchmark-review.md)

## Repository layout

| Path | What's inside |
| --- | --- |
| `src/` | Pipelined LIF engine, host SPI Mode 0 peripheral, QSPI SRAM controller, submission wrapper |
| `test/` | Unit/integration testbenches, frozen network images, pin-level replay fixtures |
| `software/reference/` | Temporal spiking software oracle and 1,152-byte image exporter |
| `software/host/` | Portable C driver (`talos.c`), Linux replay tool, Arduino bring-up example |
| `hardware/` | Carrier-board requirements and validation docs |
| `docs/` & `reports/` | Architecture specs, decisions, fabrication handoffs, images, and archived experiment runs |
| `scripts/` | Environment checks, benchmark/replay runners, hardware handoff packaging |

## Local development

Install **Python 3.11+** and **Icarus Verilog**, then spin up the local environment:

```sh
make setup
make check-env
```

`make setup` creates `.venv` with pinned simulation dependencies; `make check-env` verifies Python packages and Icarus Verilog availability (not RTL tests or timing/area). The inherited `.devcontainer/` and `.vscode/` configs have not been rebuilt for this scaffold.

Run the verification suites:

```sh
make test-spiking test-host test-sqi   # reference, engine, host, and QSPI memory tests
make -C test                           # full submission pin-level testbench
```

Fabrication workflows cover both submission branches (`main` for 5 V / 40 MHz, `talos2-3v3` for 3.3 V / 27.0 MHz) — see [fabrication](docs/fabrication.md) for pinned tools, gate-level tests, and post-fill density signoff notes.

## Branches & local worktrees

All branches live in [kazenoko-git/Talos](https://github.com/kazenoko-git/Talos):

- **`main`** — Talos 2 submission variant: **5 V / 40 MHz** physical configuration.
- **`talos2-3v3`** — Talos 2 submission variant: **3.3 V / 27.0 MHz** physical configuration.
- **`talos_2`** — Active development branch (linked worktree in `../talos`).
- **`talos_1`** — Preserved Talos 1 implementation and snapshot (linked worktree in `../ttgf-verilog-template`).

*(These folders are linked Git worktrees sharing history and remotes. Use `git -C ../talos status` or `git -C ../ttgf-verilog-template status` to inspect them, move them only with `git worktree` commands, and don't delete the original checkout's `.git` directory.)*

Licensed under **Apache-2.0**. Follow the organizer's authorship and physical FPGA testing requirements in the [remaining-work checklist](docs/remaining-work.md).
