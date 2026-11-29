# Talos 2 spiking storage and area budget

**Implementation update, 18 November:** the first complete external-memory spiking core now exists. See [the working build](spiking-build.md) and [measured core area/cycles](../reports/spiking-build-2026-11-18/README.md). The planning text below describes design intent; the build guide records the implemented row-major image, on-use validation, host commands, and remaining physical/FPGA gates.

**22 October 2026. Supersedes the dense-A8 budget, preserved in the archive.** This is a structural inventory, not synthesis evidence. Kai has reconfirmed 2×2. External carrier-board RAM is now the baseline; shared SRAM is optional.

## Logical payload for the initial candidate

Candidate: 64 neurons, eight recurrent slots per neuron, 16-bit membranes, eight-byte parameter records.

| Payload | Bytes |
|---|---:|
| Recurrent graph: 64 × 8 one-byte source/code records | 512 |
| Per-neuron parameters: 64 × 8 bytes | 512 |
| Persistent membrane state: 64 × 2 bytes | 128 |
| Previous and next spike bitmaps | 16 |
| One external input frame | 2 |
| Reserved header/alignment allowance | 14 |
| Total candidate logical image | **1,184** |

This fits arithmetically in 2 KiB **if the full region is actually available**. It does not establish access bandwidth, ports, routing, power, reset semantics, macro integration, or tile fit. Fixed byte offsets are not frozen before the real interface is known. Header/queue/trace additions need a new inventory. Cached spikes, controller registers and lane state are separate local hardware even if a checkpoint copy exists in SRAM.

A dense 64×64 two-bit sign matrix alone is 1,024 bytes, versus 512 bytes for this bounded-fan-in graph. Dense weights are not required by the revised design. Fan-in 16 would double graph size and bring this same payload to 1,696 bytes. Do not confuse logical storage in an available macro with flop area inside the allocated tiles.

## Local-flop fallback is not automatically feasible

The previously inspected resettable GF180 cell was about 74.6368 µm² per bit. Using that historical cell only as an illustration:

- 64×16-bit membrane bits alone: approximately 0.07643 mm² of DFF cell area.
- Two 64-bit spike bitmaps: approximately 0.00955 mm².
- The 512-byte graph alone: approximately 0.30571 mm².
- The 512-byte parameter bank has the same bit count and illustrative DFF cost.

Read/write muxes, decoder/control, arithmetic, SPI, clocking, buffering, routing, and repair are extra. The historical 2×2 rectangle was about 0.2314 mm² gross; confirm the final floorplan and cell library for the revised shuttle setup. A full graph plus parameters in ordinary flops cannot simply be assumed to fit.

INT8 instead of INT16 membranes saves 512 state bits and halves logical membrane storage, but needs numerical evaluation. Lower fan-in and compact/global parameter formats can reduce graph/parameter storage. None of these changes justifies removing spiking neurons.

## Measure complete alternatives

1. One-lane engine using the confirmed memory backend and local active spike bitmap.
2. Same functionality with two lanes and then four, with explicit memory supply and state-port costs.
3. INT8/INT16 and fan-in 4/8/16 software ablations before reducing useful model capacity.
4. If shared SRAM is unusable, compare a compact locally stored sparse model and an external serial-memory backend. Include level shifting, controller area, transaction overhead, and measured step rate.

For each complete implementation record mapped sequential/combinational area, local stored-bit inventory, memory footprint, cycles and stalls per step, and routed timing/congestion. Avoid deriving final area from an adder-only synthesis. Use 65–70% early cell utilization only as a planning heuristic. Do not fill spare area with RAM or lanes unless measured workload throughput or traffic benefits.

The initial four INT32 sums, 64-byte INT8 activation buffer, and 48-bit output scaler are no longer mandatory architecture blocks. Evaluate actual reusable modules against the spiking design rather than preserving the previous budget's shape.

## Current memory decision

As of 9 November, the logical payload above is an external-RAM capacity inventory, not a claim about local storage. Add serial-controller registers, buffers, active spike snapshots, IO control, and any measured-beneficial cache to the tile budget. Compare 32×8, 32×16, and 64×8 configurations; serial transfer overhead and achievable memory clock must enter the cycle model.
