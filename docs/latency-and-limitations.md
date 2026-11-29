# Step latency and limitations

> **TL;DR:** At its **5 V / 40 MHz** target clock, Talos 2 is **582× slower per network step** (~146× lower neuron-update throughput) than Talos 1 — and ~863× slower at **3.3 V / ~27 MHz** — based on RTL-derived cycle counts (not fabricated-silicon measurements). The culprit isn't the math; it's the external serial bus feeding it.

Checked on **29 November 2026** without changing production RTL. Architecture is frozen at one shared pipelined engine, `64×8` LIF core, INT16 membranes, cache off, and external quad-SPI SRAM.

## The 582× cliff (5 V / 40 MHz vs. Talos 1)

| Design | Work per step | RTL-derived core cycles | Target core clock | Calculated step latency *(excl. host SPI, not measured ASIC)* |
| --- | --- | ---: | ---: | ---: |
| **Talos 1** | 16 fixed-topology INT8 neurons | 16 *(≥ 17 between accepted starts)* | 16 MHz | **1.0 µs** |
| **Talos 2 (5 V)** | 64 programmable INT16 neurons | 23,296 | 40 MHz | **582.4 µs** |
| **Talos 2 (3.3 V)** | 64 programmable INT16 neurons | 23,296 | ~27 MHz | **~862.8 µs** |

*Notes:* Cycle counts come from functional RTL simulations; step latencies are calculated from those counts at routed clock targets (not physical ASIC measurements) and exclude host transfers, model upload, state clear, and SRAM init. Note the distinction between Talos 1's 16-cycle processing latency and its ≥ 17-cycle minimum accepted-start interval. The two chips perform different work (fixed vs. programmable topology), so this is a throughput comparison, not an equal-model benchmark.

## Why is it so slow? (The von Neumann bottleneck)

Every single neuron update requires **4 external QSPI transactions** (20 payload bytes total):

- Read **8 B** neuron parameters
- Read **2 B** current membrane state
- Read **8 B** incoming connection slots
- Write **2 B** updated membrane state

Across 64 neurons, that is **1,280 payload bytes** per step. Add command/address headers and three read-dummy intervals per neuron, and the bus burns **78 SQI clocks per neuron** — **4,992 SQI clocks per network step**.

```text
582.4 µs total step (at 40 MHz core / 10 MHz SQI)
├── 499.2 µs (85.7%) ── External QSPI bus transfer floor (4,992 SQI clocks)
└──  83.2 µs (14.3%) ── LIF arithmetic, controller waits, and handshakes
```

### Why "just add 4 calculators" doesn't save us

- **Bus-bound overlap cap:** Under the current transaction layout, even *perfect* overlap across 4 engines sharing this QSPI bus tops out at **~1.17× speedup**.
- **Clock ceiling:** An idealized 4× speedup (`145.6 µs`) would need **8.79 MB/s** of payload and at least **34.29 MHz** aggregate memory clock — blowing past the intended SRAM's **20 MHz** ceiling.
- **Pin ceiling:** Four independent QSPI channels would need 16 bidirectional data pins alone, which the tile I/O budget can't support.
- **Even with longer bursts:** Pure payload alone (zero command/dummy overhead) still needs **256 µs** at 10 MHz SQI.

## Preliminary area-screening estimates (not routed multi-engine builds)

Isolated synthesis with the limited typical-corner GF180 5 V library gives these **preliminary area-screening estimates** (not routed four-engine place-and-route implementations) against a **223,686 µm²** core budget:

| Block / Scenario | Preliminary estimated mapped area | Fits in 223,686 µm² core? |
| --- | ---: | --- |
| 1 pipelined LIF arithmetic unit | 18,714 µm² | — |
| 1 quad-SPI controller | 10,118 µm² | — |
| 1 complete cache-off `64×8` engine | 62,745 µm² | — |
| Current routed 5 V baseline (1 engine) | 113,235 µm² (50.6%) | Yes |
| Baseline + 3 extra LIF units *(no control/buffers)* | ~169,377 µm² (75.7%) | Tight before routing/buffering |
| Baseline + 3 complete engines | ~301,471 µm² (134.8%) | **No — overflows tile** |
| 64 B of separate non-reset staging flip-flops | ~32,595 µm² | Flops alone, before access logic |

*(Combining isolated synthesis with routed baseline area is a feasibility screen, not a completed place-and-route experiment. Reusing existing registers could reduce staging cost, but hasn't been designed or measured.)*

## Evidence boundary

- The dated [40 MHz report](../reports/spiking-sqi-cts40/README.md) records the same **23,296-cycle** result. Local supporting harnesses, synthesis logs, and netlists live in ignored `build/four-engine-analysis/` (not a published artifact).
- The HAR report models **649.4 µs** per host-visible step (585 µs compute wait + host SPI traffic), excluding physical MCU delays — not measured carrier latency.
- Physical FPGA replay time includes remote communication and diagnostic reads.
- Neither figure establishes MCU speed or energy superiority. Real external SRAM, carrier board validation, and fabricated ASIC/system power remain pending.
