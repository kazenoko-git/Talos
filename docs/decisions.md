# Talos 2 decision log

Dated entries preserve the decisions and uncertainty at that time. For the implemented design, use [the architecture](talos2-spiking-architecture.md).

## Historical direction — 22 October 2026

- Talos 2 remains a **stateful spiking/neuromorphic processor**, continuing Talos 1's LIF architecture.
- Persistent membranes, leakage, threshold firing/reset, and programmable ternary recurrence are mandatory. A conventional matrix accelerator is not a substitute.
- Target 64 neurons and a requested 2×2 allocation; organizer reconfirmation is pending.
- Candidate: eight recurrent slots per neuron, per-neuron parameters, 16 event channels, and INT16 membranes evaluated against INT8.
- Compare one, two, and four processing lanes with realistic memory supply and full-step measurements.
- External carrier-board RAM is the selected baseline; shared SRAM is optional.
- Host burst input/step/result, atomic completed spike frames, backpressure, and idle-safe inspection are required.
- Host-side training/readout first; on-chip learning and a dense readout engine are not minimum requirements.

See [architecture](talos2-spiking-architecture.md), [draft contract](numerical-contract.md), [plan](remaining-work.md), and [benchmark review](talos1-benchmark-review.md).

## Superseded decision: dense numerical contract, 14 October 2026

The prior contract labeled “frozen v1” specified signed INT8 dense activations, INT32 matrix accumulation, and fixed-point output scaling. On 22 October the user explicitly clarified that this had lost the intended spiking architecture. That freeze is revoked. The [old documents](archive/dense-proposal-2026-10-14/README.md) are archived rather than erased; existing user-written code is preserved for review/reuse.

The two-bit ternary encoding remains useful. Dense activation buffers, four partial sums, and output requantization are not automatically required by the spiking design. Numeric widths, leak semantics, topology layout, and resource counts in the new contract remain draft until temporal tests and area evidence support freezing them.

## Integration updates reported through 21 October 2026

The referenced “Summarize Hack Club ASIC Slack” conversation reports shared SRAM proposed at 512×32 bits, standard Tiny Tapeout user I/O, tighter tile allowances, and 5 V internal/external logic for the main chip. Capacity/ownership/interface and final electrical specifications are not yet confirmed for Talos. A single selected project might have full SRAM access, but this is not established by the word “shared.”

The user has sent Kai a reconfirmation message about four tiles, old/new design eligibility, and SRAM access. Do not infer an answer or deadline extension. Shared-chip technical questions currently go to Saad. The 5 V update affects physical implementation/constraints and board interfacing; it does not intrinsically rewrite the abstract LIF equation or FPGA voltage requirements.

## 9 November 2026: external RAM selected

Proceed with ASIC-controlled serial RAM on the custom carrier without waiting for shared SRAM. Select the device and electrical interface before freezing the controller. Compare 32 neurons with fan-in 8/16 against 64 with fan-in 8; measure full-step memory traffic, local cache cost, and end-to-end latency. Do not assume spare area or extra lanes automatically improve throughput. Kai’s four-tile reconfirmation is documented in the user-provided October 23 screenshot.

## 18 November 2026: first working spiking core

Implemented one shared LIF engine with external serial SRAM and local previous/next spike bitmaps, parameterized and verified at 32×8, 32×16 and 64×8. The default wrapper is 32×8 for development, not a frozen final capacity decision. Row-major graph records and on-use validation replace the earlier candidate interleaved layout/separate validation pass. Read the versioned SNN-0x21 build guide before preparing a model image.

Measured core cell area is approximately 0.074 / 0.074 / 0.084 mm² with the limited GF180 5 V analysis library; this is not routed area or timing closure. Single-byte serial transactions currently limit throughput to roughly 6.5 / 9.1 / 13 ms per logical step at the simulated 16 MHz clock. Sequential bursts are the next performance priority, before extra lanes. FPGA testing and final electrical/physical integration remain pending.

## Current selection — 29 November 2026

64×8, signed INT16 membranes, one pipelined shared engine, cache disabled and quad-SPI carrier SRAM. The FPGA and RTL comparisons are recorded in dated reports. Kai reconfirmed four tiles; the earlier pending allocation language is historical.

`main` carries the 5 V / 40 MHz variant; `talos2-3v3` carries the 3.3 V / approximately 27 MHz variant. The final integration supply is not established by the SRAM macro archive. Shared SRAM is optional; carrier RAM remains the baseline. The abandoned dense experiments have been removed; their history remains in Git.

## Architecture freeze — 29 November 2026

Freeze the current one-engine 64×8 implementation, INT16 state, cache off and quad-SPI carrier SRAM. Preserve the 5 V / 40 MHz and 3.3 V / approximately 27 MHz physical variants. The 23,296-cycle step means 582.4 µs or approximately 862.8 µs respectively, before host traffic. Four-engine redesign is deferred: the current memory bus is the primary bottleneck. Do not claim a throughput or energy advantage over Talos 1 or MCU hosts.
