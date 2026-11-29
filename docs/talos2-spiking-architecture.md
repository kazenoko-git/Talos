# Talos 2 architecture

**Architecture frozen on 29 November 2026** (recorded in `config/architecture-freeze.json`). Talos 2 ships as a single-engine `64×8` spiking processor — no extra arithmetic lanes, on-chip neuron cache, or alternate memory backend are planned for this ASIC by Hack Club submission.

Talos 2 is a programmable **spiking neuromorphic coprocessor** for temporal event streams. Where [Talos 1](talos1-benchmark-review.md) hardwired 16 INT8 neurons on a 1×1 tile, Talos 2 scales to **64 persistent leaky-integrate-and-fire (LIF) neurons**, **8 programmable incoming connection slots per neuron** (512 programmable ternary slots total — not necessarily 512 active synapses, since any slot can be disabled), **signed INT16 membranes**, and **16 Boolean input-event channels**.

*"64×8" describes neuron count and fan-in, not membrane precision.* Each incoming slot stores a source neuron index and a ternary weight: `+1` (excitatory), `−1` (inhibitory), or `0` (disabled).

---

## How one network step works

```text
1. Host writes 16-bit input frame & START over SPI Mode 0
                    │
                    ▼
2. Freeze S_prev (64-bit spike bitmap from previous step)
                    │
                    ▼
3. For neuron i = 0 .. 63 (one shared pipelined LIF engine):
     ├─ Read 8 B params + 2 B old INT16 membrane + 8 B graph slots from ext. QSPI SRAM
     ├─ Accumulate recurrent current from S_prev + external event + bias
     ├─ Apply ceil-magnitude leak, compare against threshold, reset to 0 if firing
     └─ Write 2 B updated INT16 membrane back to ext. QSPI SRAM
                    │
                    ▼
4. Publish complete 64-bit S_next atomically, increment sequence #, raise IRQ
```

The leak, base-value, and total-value stages inside `lif_update.v` are pipelined, but **one physical engine** still walks through neurons 0 through 63 sequentially — passing a single calculator down a row of 64 desks. Because recurrence always reads the frozen `S_prev` bitmap from the last completed step, the sequential update order never changes the simulated network's behavior.

Every neuron retains subthreshold state between steps and resets its membrane to zero when it fires. Threshold, bias, leak shift, recurrent gain, external gain, and input-channel mapping are all programmable per neuron. See the [numerical contract](numerical-contract.md) for the exact equations and bit packing.

## Storage & interfaces

To accommodate 64 programmable neurons, 512 connection slots, and signed INT16 membranes within the available 2×2 tile area budget, the selected architecture stores graph records, neuron parameters, and persistent membranes in **external quad-SPI SRAM**:

- **Basic 64×8 image:** **1,152 bytes** (`512 B` connection graph + `512 B` neuron parameters + `128 B` signed INT16 membranes).
- **Addressable space:** **128 KiB** (targeting a 23LC1024-class Mode-0 SPI/SQI SRAM).
- **On-chip storage:** Only the previous/next 64-bit spike bitmaps and active neuron working registers live inside the core.
- **Neuron cache:** Evaluated and **disabled** in the frozen configuration — its measured speedup didn't justify its silicon area cost compared to upgrading the external bus to 4-wire QSPI.

The host talks to Talos 2 over a separate **SPI Mode 0** register port (`SNN-0x21`) to upload the image, clear neuron state, launch steps, and read back the 8-byte spike vector. Because external SRAM is volatile, there is no autonomous model boot after power loss. See the [implementation guide](spiking-build.md) for the full register map, memory layout, and pinout.

## Physical variants

The 2×2 GF180MCU D tile measures **711.2 × 325.36 µm**. Two physical implementation variants are provided so the ASIC by Hack Club organisers can choose whichever matches the shuttle's tile supply:

| Variant | Branch | Nominal supply | Target core clock | Standard-cell area (util.) | Timing & precheck |
| --- | --- | --- | ---: | ---: | --- |
| **5 V** | `main` | 5.0 V | 40 MHz | 113,235 µm² (50.62%) | 9/9 corners · 12/12 precheck |
| **3.3 V** | `talos2-3v3` | 3.3 V | ~27 MHz | 136,004 µm² (60.80%) | 9/9 corners · 12/12 precheck |

Both variants share **SHA-256 byte-identical spiking RTL** (`src/*.v`) and use the same cell family characterized at their respective supplies. Project prechecks pass on both; final metal fill and assembled-chip density verification remain part of shuttle integration. See [fabrication](fabrication.md).

## Scope & what the chip does (and doesn't) do

- **On chip:** Recurrent spiking neuron dynamics, programmable ternary connectivity, persistent INT16 membranes, and host/SRAM SPI controllers.
- **On host:** Sensor encoding, task-specific readout training/inference, and image upload. There is no on-chip learning, dense matrix accelerator, or autonomous inference loop.
- **External RAM baseline:** Carrier-board QSPI SRAM is the implemented baseline. Shared shuttle SRAM is optional and unimplemented; see the [SRAM macro review](sram-macro-review-2026-11-29.md).

## Step latency & the von Neumann bottleneck

Moving the network to external serial SRAM bought programmability at a steep speed cost:

- **RTL-derived cycle count:** **23,296 core cycles** per complete 64-neuron step (vs. Talos 1's **16-cycle** processing latency for its 16 fixed INT8 neurons, with **≥ 17 cycles** between accepted starts).
- **Calculated latency at target core clocks *(RTL-derived, excluding host SPI, not physical ASIC measurements)*:** **582.4 µs** at 5 V / 40 MHz (**582× slower per step** / ~146× lower neuron-update throughput than Talos 1's 1.0 µs at 16 MHz), or **~862.8 µs** at 3.3 V / ~27 MHz.
- **Why:** Each step moves **1,280 payload bytes** (plus QSPI command/address/dummy overhead = 4,992 SQI clocks). At a 10 MHz SQI clock, the serial bus alone imposes a **499.2 µs** floor — meaning even four arithmetic engines with ideal overlap could improve latency by at most **~1.17×** on this bus. Preliminary synthesis-based area-screening estimates (not routed multi-engine builds) also show three additional complete engines exceed the 223,686 µm² core budget (~301,471 µm²), while three additional arithmetic units alone reach ~75.7% utilization before added control and routing costs.

All timing numbers above are RTL-derived at target clock frequencies, **not** fabricated-silicon measurements. Physical carrier SRAM, ASIC power, and end-to-end MCU comparisons remain pending. See [latency and limitations](latency-and-limitations.md) and [remaining work](remaining-work.md).
