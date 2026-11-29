# Talos 2 architecture

**Architecture frozen on 29 November 2026.** Keep the current single-engine 64×8 RTL; no extra engines, cache or memory backend are planned for this submission. Selection is recorded in `config/architecture-freeze.json`.

Talos 2 is a programmable spiking coprocessor for temporal signals. The selected design has **64 leaky-integrate-and-fire neurons, eight incoming recurrent slots per neuron, signed INT16 membranes and 16 Boolean input-event channels**. “64×8” describes neuron count and fan-in, not membrane width. Each connection selects a source neuron and a ternary weight: −1, 0 or +1.

## A network step

The host supplies an event frame and starts one timestep. One shared engine processes all neurons in sequence: read parameters and membrane, scan incoming connections, apply leak and signed current, test the threshold, and write the new membrane. The leak/base/total arithmetic is pipelined. All recurrence reads use the previous completed spike bitmap. Next spikes publish together when the step completes, with IRQ and an incremented sequence number.

Neurons retain subthreshold state. Firing resets the membrane to zero. Threshold, bias, leak, recurrent gain, external gain and input mapping are programmable. See the [exact numerical contract](numerical-contract.md).

## Storage and interfaces

Graph, parameters and membranes reside in carrier-board serial SRAM. The selected wrapper enables quad transfers and disables the optional neuron cache. Previous/next spike bitmaps and working registers remain local. A 64×8 image occupies **1,152 bytes**: 512 graph, 512 parameter and 128 membrane bytes. The controller addresses 128 KiB.

The host uses a separate mode-0 SPI register interface. It uploads the image, clears state, starts steps and retrieves spike bitmaps. There is no autonomous model loading after RAM loses power. See the [memory layout, registers and pins](spiking-build.md).

## Physical variants and evidence

The 2×2 tile outline is 711.2 × 325.36 µm. `main` selects the 5 V / 40 MHz physical configuration; `talos2-3v3` selects the 3.3 V / approximately 27 MHz configuration. Both use the same spiking RTL and the existing cell family characterized at the respective supplies. A core clock is not a network-step rate: memory transfers and host traffic also take time.

The full 30k XOR RTL comparison and the 704-episode physical FPGA replay matched software; the FPGA used local memory emulation at a reported 20 MHz. This does not validate physical carrier SRAM or ASIC power. See [fabrication](fabrication.md), [FPGA evidence](../reports/fpga-fabricfox-batch/README.md) and [remaining work](remaining-work.md).

## Scope

The host encodes sensor events and trains/runs task readouts. The chip supplies recurrent neuron dynamics and spikes; it has no on-chip training, dense-layer accelerator or language-model engine. Synthetic benchmark accuracy is not a demonstrated speed or energy advantage over an MCU. The held-out activity evaluation and host baselines are recorded in [the sensor report](../reports/real-activity/README.md).

External carrier RAM remains the baseline. Shared shuttle SRAM is optional and has no implemented integration here. The [macro investigation](sram-macro-review-2026-11-29.md) does not establish the final chip supply or shared-memory interface.

## Measured step latency and limitations

Talos 1 completes its 16-neuron calculation in 16 cycles: **1 µs at a 16 MHz clock**, excluding host transfers. At least 17 cycles separate accepted starts. Its local INT8 state and fixed connections perform less work per neuron than Talos 2.

The current Talos 2 regression measured **23,296 cycles per 64-neuron step**. That gives **582.4 µs at 5 V / 40 MHz**, or **approximately 862.8 µs at 3.3 V / 27 MHz**, excluding host communication and initialization. These are cycle-derived times at routed clock targets, not physical carrier measurements. Talos 2 has approximately 146× lower neuron-update throughput than Talos 1 at these targets. Its advantage here is programmability and wider state, not demonstrated speed.

Each step transfers 1,280 payload bytes. With the existing transaction framing, the 10 MHz quad bus alone needs at least 499.2 µs. Four arithmetic engines sharing that bus could improve latency by at most approximately 1.17× under the same transfer schedule, even with ideal overlap. Extra engines need a different memory arrangement and a new area/timing evaluation; they are outside this frozen submission.

Host readouts, diagnostic state reads and MCU scheduling add latency. No measured system speed or energy advantage over a conventional MCU has been established. See the [latency analysis](latency-and-limitations.md).
