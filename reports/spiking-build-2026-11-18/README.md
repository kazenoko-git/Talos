# Talos 2 complete spiking core — first build, 18 November 2026

Implemented and tested: one shared LIF engine, external persistent membrane/graph/parameter storage, local previous/next spikes, host SPI control, actual serial-RAM transactions, error/recovery behavior, and a portable C driver. The current arithmetic is the draft ceil-leak INT16 SNN profile, not a dense neural-network substitute.

| Candidate | Mapped cell area (mm²) | Sequential cells | Cycles/step | Step time at simulated 16 MHz | External image bytes |
|---|---:|---:|---:|---:|---:|
| 32×8 | 0.074128 | 421 | 103,712 | 6.482 ms | 576 |
| 32×16 | 0.073605 | 421 | 145,184 | 9.074 ms | 832 |
| 64×8 | 0.084296 | 485 | 207,424 | 12.964 ms | 1152 |

## What the area includes

The flattened `talos_spiking_core` includes host synchronizers/serial logic, command/status/data staging, arbitration, local spike bitmaps, LIF arithmetic, neuron/edge sequencing, and the single-byte SPI RAM master. All logic and flip-flops were mapped to the same pinned 42-cell GF180 7-track 5 V Liberty subset used by the earlier helper-block experiment. Non-hardware `$scopeinfo` metadata is excluded from cell counts; no generic logic cells remain. The Tiny Tapeout pad ring and memory chip are outside this core.

Mapping is unconstrained for physical timing and is not placement/routing or signoff. Clock-tree buffers, placement/routing repair and production library restrictions can change the total. Small area differences between 32×8 and 32×16 are mapper variation/constant-dependent logic, not evidence that extra connectivity inherently saves area. No maximum operating frequency or power is established.

Against the historical/extrapolated 0.2237 mm² core, these mapped cells occupy about one-third to two-fifths of that area before physical overhead. This is evidence that the complete architecture may fit 2×2, not proof that the final layout will pass. The final shuttle floorplan/library/constraints must still be confirmed and used for place/route.

Membranes and model storage are on the carrier RAM; none of the 64/128-byte local state buffers from the earlier area experiment is included. That is why 64 neurons increase this core moderately rather than doubling it.

## Functional validation

`make test-spiking`: 14 pytest tests passed. This covers six scalar LIF reference cases, two sparse-image encoding cases, and RTL engine/system integration for all three parameter sets. Each engine run includes explicit temporal traces and randomized networks with both enabled/disabled recurrence across 36 complete oracle-compared steps, random request/response latency, signed extremes, inhibitory contributions, invalid records, memory faults/timeouts, result backpressure, abort and state-clear recovery.

Each pin-level system test runs the real host decoder, arbitration, memory master and LIF engine against a test-only external SPI SRAM model. It checks mode-0 data at the master rising edge, normal 1 MHz host SPI at a simulated 16 MHz core clock, capability/version reads, partial-CS write cancellation, memory locations across 64 KiB and at the final array address, actual host-mediated model-parameter upload, five complete network steps against the scalar oracle, busy-time write rejection, burst result reads, sequence numbers, unread-result backpressure, reset and abort.

The test preloads most graph/parameters directly into the SRAM model, then writes a parameter through the host. The model executes wire transactions but does not emulate analog timing, startup ambiguity, voltage levels or every vendor memory mode. A full hardware model upload and actual RAM board validation remain required.

`make test-host`: the portable C driver builds with C99 `-Wall -Wextra -Werror` and passes a test-only register/byte-memory model (initialization, signed-independent byte handling, upload/readback, range guards, input/result/sequence framing, backpressure, timeout, and IO/error propagation). The same test also passed with address/undefined-behavior sanitizers. The C driver is not yet tested on a physical MCU.

The existing dense-reference/harder-experiment tests remain separate and passed during this work. They are not counted as proof of RTL timing or real-world model quality.

## Measured bottleneck and next work

RAM SCK is 4 MHz at a simulated 16 MHz system clock. Every byte gets its own opcode+24-bit address+8 data bits: 40 serial clocks, of which 32 are framing. Each step accesses `N × (F+12)` bytes (eight parameter reads, two membrane reads, F edge reads and two membrane writes). Measured step cycles are `N × ((F+12)×162 + 1)` in this implementation.

This first functional baseline is not a throughput improvement over Talos 1. More lanes will not eliminate serial transfer overhead. The next performance experiment should add sequential parameter/graph/state bursts and re-run exactly these tests and area measurements. Flash boot, spike counters and dense-output layers are not necessary for that optimization.

## Reproduction

```sh
make setup
make test-spiking
make test-host
make setup-analysis
make area-spiking
```

`area.json` records all source hashes, mapped cells and exact synthesis commands. Liberty provenance/hash is in the earlier report at `../spiking-harder-2026-11-18/synthesis/library-manifest.json`. Core logs are retained here; mapped JSON netlists are in ignored `build/area/`. Per-candidate system-cycle measurements are `simulation_*.json`.

RTL and protocol details: [implementation guide](../../docs/spiking-build.md). The default Tiny Tapeout wrapper selects 32×8; candidate synthesis overrides N/F directly on the core. No source has been committed or pushed by this build step.
