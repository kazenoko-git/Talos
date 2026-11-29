# Talos 2 decision log

Dated engineering decisions preserving how Talos 2 evolved (including one week spent accidentally building a conventional dense NPU). For the current frozen design, see [architecture](talos2-spiking-architecture.md).

---

## 14 October 2026 — Superseded: dense NPU numerical contract
An initial proposal labeled "frozen v1" specified signed INT8 dense activations, INT32 matrix accumulation, and fixed-point output scaling. On 22 October 2026, that direction was revoked because it had drifted away from Talos 1's neuromorphic spiking goal. The superseded specs are preserved in [docs/archive/dense-proposal-2026-10-14/](archive/dense-proposal-2026-10-14/README.md), and the experimental dense RTL/helpers were later removed from the active tree (preserved in Git history).

## 22 October 2026 — Return to a programmable spiking processor
- Talos 2 remains a **stateful spiking/neuromorphic processor**, directly continuing Talos 1's LIF architecture with programmable ternary recurrence (`+1`, `−1`, `0`).
- Target **64 persistent LIF neurons** in a **2×2 tile allocation** (4× Talos 1's area), with 8 incoming recurrent slots per neuron, per-neuron parameters, 16 Boolean input channels, and INT16 membranes.
- Carrier-board external serial RAM selected as baseline storage; host handles sensor encoding and task readouts.

## Late October 2026 — Shuttle allocation & 5 V updates
- ASIC by Hack Club organisers confirmed the **2×2 (four-tile)** allocation.
- Shuttle discussions introduced 5 V logic considerations and a possible shared SRAM macro; because shared-SRAM capacity, ownership, and electrical specs were not confirmed for Talos, carrier-board serial SRAM remained the primary design target.

## 9 November 2026 — External carrier SRAM confirmed as baseline
- Proceeded with ASIC-owned external serial SRAM (targeting 23LC1024-class Mode-0 SPI/SQI parts) rather than blocking on unconfirmed shared shuttle SRAM.
- Planned side-by-side comparison of `32×8`, `32×16`, and `64×8` cores with full-step memory traffic and cache area/speed evaluation.

## 18 November 2026 — First working spiking core (`SNN-0x21`)
- Implemented one shared LIF engine with external serial SRAM and local `S_prev`/`S_next` spike bitmaps, verified at `32×8`, `32×16`, and `64×8`.
- Replaced earlier interleaved-layout and pre-run `VALIDATE` proposals with row-major graph records and on-use validation during each step.
- Single-byte serial reads limited throughput to ~6.5–13 ms/step at 16 MHz, making sequential bursts and quad-SPI the immediate priority.

## 24–28 November 2026 — Quad-SPI selected, cache disabled, RTL & FPGA verified
- Evaluated an on-chip neuron cache; its speedup relative to silicon area was not compelling enough, so the **neuron cache was disabled** in favor of **4-wire quad-SPI** bursts and a pipelined LIF datapath.
- Completed 30k-stream temporal XOR RTL comparison (150,000 episodes / 700.8M membrane checks, 0 mismatches), 704-episode physical FabricFox iCE40UP5K FPGA replay (0 mismatches), and UCI HAR smartphone activity evaluation (70.89%, behind simpler host baselines).
- Passed GF180MCU D fabrication CI on 5 V / 40 MHz (`main`) and clean closure/precheck on 3.3 V / ~27 MHz (`talos2-3v3`).

## 29 November 2026 — Architecture frozen
- **Frozen configuration:** `64×8` persistent LIF core, signed INT16 membranes, one shared pipelined arithmetic engine, cache disabled, external quad-SPI SRAM.
- Preserved both physical variants (`main`: 5 V / 40 MHz; `talos2-3v3`: 3.3 V / ~27 MHz) for organiser selection.
- Documented the **23,296-cycle** step latency (**582.4 µs** at 40 MHz / **~862.8 µs** at 27 MHz, before host traffic) and deferred multi-engine redesign: the serial QSPI bus (499.2 µs transfer floor) and tile area budget (223,686 µm² core) mean duplicating compute units alone cannot solve the bottleneck. See [latency and limitations](latency-and-limitations.md).
