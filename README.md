# Talos 2

> **64 programmable spiking neurons, 512 ternary synapse slots, 700.8 million bit-exact membrane checks, 582× slower per step than Talos 1 (at 5 V / 40 MHz) — and still loses to basic statistics.**

Talos 2 is a programmable **spiking neuromorphic processor** built for **ASIC by Hack Club** on a confirmed **2×2 GF180MCU D** tile (`711.2 × 325.36 µm`). Unlike [Talos 1](docs/talos1-benchmark-review.md)'s fixed 16-neuron wiring, Talos 2 lets you reprogram who talks to whom — excitatory (`+1`), inhibitory (`-1`), or ignored (`0`) — alongside per-neuron thresholds, leaks, recurrent gains, biases, and signed 16-bit membranes. (This happened after I spent nearly a week accidentally designing a conventional dense NPU before realising it resembled nothing of Talos 1.)

To accommodate the programmable 64-neuron network and 512 connection slots within the available 2×2 tile area budget, the selected architecture stores the network in external quad-SPI SRAM and passes **one** shared pipelined calculator down a row of 64 neurons. It works, it's been verified across millions of timesteps and a physical FPGA, and it proudly rediscovers the von Neumann bottleneck.

**[Read the full Talos 2 story & interactive walkthrough ↗](https://ivan.wingit.tech/writing/talos-2/)** · **[Explore the interactive ASIC layout viewer ↗](https://kazenoko-git.github.io/Talos/)** · **[Submission datasheet](docs/info.md)**

---

## Fabrication options (ASIC by Hack Club)

Two physical implementation variants are ready so the ASIC organisers can select whichever matches the shuttle's tile supply and integration requirements. Both branches contain **SHA-256 byte-identical `64×8` spiking RTL** (`src/*.v`), image format, and host/SRAM protocol:

| Variant | Branch | Nominal supply | Target core clock | Standard-cell area (util.) | Extracted timing | Project precheck | Calculated step latency *(RTL cycles, excl. host SPI)* |
| --- | --- | --- | ---: | ---: | --- | --- | ---: |
| **5 V** | [`main`](https://github.com/kazenoko-git/Talos/tree/main) | **5.0 V** | **40 MHz** | 113,235 µm² (50.62%) | **9/9 corners passed** (+2.83 ns setup, +0.044 ns hold) | **12/12 passed** | **582.4 µs** *(23,296 cycles)* |
| **3.3 V** | [`talos2-3v3`](https://github.com/kazenoko-git/Talos/tree/talos2-3v3) | **3.3 V** | **~27 MHz** | 136,004 µm² (60.80%) | **9/9 corners passed** (+2.04 ns setup, +0.171 ns hold) | **12/12 passed** | **~862.8 µs** *(23,296 cycles)* |

*Signoff distinction:* Both variants passed all twelve applicable Tiny Tapeout project prechecks and nine extracted timing corners. Final metal fill, assembled-chip density verification, and shuttle-level signoff remain part of the fabrication integration process. See [fabrication workflow](docs/fabrication.md).

![Talos 2 5 V submission waveform](docs/images/talos2-5v-waveform.jpg)
*5 V submission waveform (see also the [physical FPGA board capture](docs/images/fpga-board4.jpg) and [interactive 5 V ASIC layout viewer](https://kazenoko-git.github.io/Talos/)).*

---

## Start here (by audience)

| If you are… | Jump straight to |
| --- | --- |
| **An ASIC organiser reviewing the submission** | [Submission datasheet](docs/info.md) · [Fabrication workflow & signoff](docs/fabrication.md) · [5 V CI results](reports/fabrication-ci-2026-11-28/README.md) · [3.3 V closure & precheck](reports/voltage-comparison/3v3/closure-27mhz/review.md) · [Remaining work](docs/remaining-work.md) |
| **A hardware engineer inspecting the design** | [Architecture](docs/talos2-spiking-architecture.md) · [Implementation & host protocol (SNN-0x21)](docs/spiking-build.md) · [Numerical contract](docs/numerical-contract.md) · [Latency & limitations](docs/latency-and-limitations.md) · [Carrier & electrical validation](hardware/validation.md) |
| **A developer reproducing the experiments** | [Local development](#local-development) · [30k XOR RTL audit](reports/shared-image-rtl-30k/README.md) · [704-episode FPGA replay](reports/fpga-fabricfox-batch/README.md) · [FPGA build guide](fpga/fabricfox/README.md) · [UCI HAR benchmark](reports/real-activity/README.md) |

---

## How it fits together

```text
  ┌───────────────────┐  SPI Mode 0   ┌─────────────────────────────────┐  4-wire QSPI   ┌───────────────────┐
  │  Host MCU / RP2350├──────────────►│     Talos 2 (2×2 GF180MCU)      │◄──────────────►│   External SRAM   │
  │  16-bit input     │  (≤ clk/16)   │  • 64 LIF neurons (INT16 state) │  IO0–IO3       │  1,152 B image:   │
  │  8-byte readout   │◄──────────────┤  • 64-bit frozen spike snapshot │  (no cache)    │   512 B graph     │
  └───────────────────┘  IRQ + MISO   │  • 1 shared pipelined LIF unit  │                │   512 B params    │
                                      └─────────────────────────────────┘                │   128 B membranes │
                                                                                         └───────────────────┘
```

**Architecture frozen (29 November 2026):** `64×8` persistent LIF core, signed INT16 membranes, 512 programmable ternary connection slots (not all need to be active), neuron cache disabled after area/speed evaluation, external quad-SPI SRAM (128 KiB addressable, 1,152 B basic image), and one shared pipelined LIF arithmetic engine. *(An earlier detour into a conventional dense NPU was superseded and [archived](docs/archive/dense-proposal-2026-10-14/README.md).)*

## Key results & honest limitations

- **700,800,000 membrane checks, 0 mismatches (RTL simulation):** The [30k temporal XOR sweep](reports/shared-image-rtl-30k/README.md) (150,000 episodes / 10,950,000 timesteps across five marker-loss levels) matched the software reference bit-for-bit — hardware/software agreement is 100% even when the classifier gets the answer wrong.
- **704/704 FPGA predictions matched the software reference:** Replayed on a remote [FabricFox iCE40UP5K](reports/fpga-fabricfox-batch/README.md) (51,392 steps, reported 20 MHz core clock, RP2350 SPI host at 250 kHz, 2 KiB FPGA-local serial memory emulator). That 704/704 figure is hardware/software agreement (not 100% classification accuracy under marker loss), with every spike vector and query/final checkpoint membrane matching software. See [FPGA build & capture](fpga/fabricfox/README.md).
- **Defeated by basic statistics on real sensor data:** On held-out [UCI smartphone activity windows](reports/real-activity/README.md) (2,947 test windows), the frozen reservoir scored **70.89%**, losing to averages, standard deviations, and mean absolute differences (**76.18%** on encoded events, **84.80%** on analog sensor moments).
- **582× slower per step than Talos 1 (5 V / 40 MHz, calculated from RTL cycle counts):** Moving 1,280 payload bytes (plus QSPI framing) across a 4-wire serial bus every timestep takes **23,296 core cycles** — calculated as **582.4 µs at 5 V / 40 MHz** or **~862.8 µs at 3.3 V / 27 MHz** (vs. Talos 1's 16-cycle / 1.0 µs processing latency at 16 MHz, with ≥ 17 cycles between accepted starts), excluding host SPI overhead and not measured on fabricated silicon. Preliminary synthesis-based area-screening estimates (not routed multi-engine builds) show three additional complete engines would exceed the 223,686 µm² core budget (~301,471 µm²), while three additional arithmetic units alone reach ~75.7% utilization before added control, buffering, and routing costs — and neither solves the serial QSPI memory bottleneck. See [latency and limitations](docs/latency-and-limitations.md).
- **What is not yet measured on fabricated silicon:** Physical 23LC1024 carrier SRAM timing, carrier PCB electrical validation, and real fabricated-silicon timing/power remain outstanding. No speed, energy, or accuracy advantage over an ESP32/Arduino/Raspberry Pi is claimed. See [remaining work](docs/remaining-work.md).

## Documentation & evidence index

### Core specifications
- [Submission datasheet](docs/info.md) — Tiny Tapeout overview, testing flow, and pinout
- [Spiking architecture](docs/talos2-spiking-architecture.md) — system model, frozen configuration, and scope
- [Implementation & host protocol (SNN-0x21)](docs/spiking-build.md) — modules, 1,152 B image layout, register map, and pins
- [Numerical contract](docs/numerical-contract.md) — exact LIF equations, bit packing, and worked traces
- [Latency & limitations](docs/latency-and-limitations.md) — 582× regression, QSPI bus budget, and area screening
- [Fabrication workflow](docs/fabrication.md) — pinned tools, 5 V / 3.3 V configs, prechecks, and metal-fill handoff
- [Hardware & carrier validation](hardware/validation.md) — 23LC1024 wiring, bring-up sequence, Linux & Arduino tools
- [Remaining work](docs/remaining-work.md) · [Decision log](docs/decisions.md) · [Shared SRAM macro review](docs/sram-macro-review-2026-11-29.md) · [Talos 1 benchmark recap](docs/talos1-benchmark-review.md)

### Dated verification & benchmark reports
- [Fabrication CI — 28 Nov 2026 (5 V)](reports/fabrication-ci-2026-11-28/README.md) · [3.3 V closure & precheck (27 MHz)](reports/voltage-comparison/3v3/closure-27mhz/review.md) · [Submission validation & open checks](reports/submission-validation/README.md)
- [30k XOR RTL comparison (700.8M checks)](reports/shared-image-rtl-30k/README.md) · [704-episode physical FPGA replay](reports/fpga-fabricfox-batch/README.md) · [UCI HAR real sensor benchmark](reports/real-activity/README.md)
- [Burst SRAM measurements](reports/spiking-burst-2026-11-24/README.md) · [Original build measurements](reports/spiking-build-2026-11-18/README.md) · [Harder temporal ablations](reports/spiking-harder-2026-11-18/README.md) · [40 MHz CTS & PNR reports](reports/spiking-sqi-cts40/README.md)

## Repository layout

| Path | Contents |
| --- | --- |
| [`src/`](src/README.md) | Pipelined LIF engine, host SPI Mode 0 peripheral, QSPI SRAM controller, submission wrapper |
| [`test/`](test/README.md) | Unit/integration cocotb testbenches, frozen network images, submission pin-level replay |
| [`software/reference/`](software/reference/README.md) | Scalar temporal spiking oracle (`spiking_oracle.py`) and 1,152 B image exporter |
| [`software/host/`](software/host/README.md) | Portable C driver (`talos.c` / `talos.h`), Linux `spidev` replay tool, Arduino bring-up generator |
| [`fpga/fabricfox/`](fpga/fabricfox/README.md) | iCE40UP5K bitstream build, 2 KiB local SRAM emulator wrapper, remote RP2350 replay scripts |
| [`hardware/`](hardware/validation.md) | Carrier-board electrical requirements, 23LC1024 wiring, and bring-up checklist |
| `docs/` & `reports/` | Active specs, design history, archived proposals, and dated experimental evidence |

## Local development

Install **Python 3.11+** and **Icarus Verilog**, then set up the local virtual environment:

```sh
make setup
make check-env
```

`make setup` installs pinned simulation dependencies into `.venv`; `make check-env` verifies Python and Icarus Verilog availability (it does not run RTL tests or synthesis).

Run the test suites:

```sh
make test-spiking test-host test-sqi   # oracle, image, LIF engine, host C driver, and QSPI system tests
make -C test                           # submission pin-level cocotb testbench
```

## Branches & worktrees

All branches live in [kazenoko-git/Talos](https://github.com/kazenoko-git/Talos):

- **`main`** — Talos 2 submission variant: **5 V / 40 MHz** (publishes the [layout viewer](https://kazenoko-git.github.io/Talos/)).
- **`talos2-3v3`** — Talos 2 submission variant: **3.3 V / ~27 MHz** (preserved clean closure & precheck).
- **`talos_2`** — Active development checkout.
- **`talos_1`** — Preserved Talos 1 implementation and snapshot.

Licensed under **Apache-2.0**. Built for **ASIC by Hack Club**.
