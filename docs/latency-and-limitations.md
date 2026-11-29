# Step latency and limitations

Checked on 29 November 2026 without changing production RTL. The architecture is frozen at one shared engine, 64 neurons, eight incoming slots, INT16 membranes, cache off and quad-SPI carrier RAM.

| Design | Work per step | Core cycles | Core clock target | Step time |
| --- | --- | ---: | ---: | ---: |
| Talos 1 | 16 fixed-topology INT8 neurons | 16 | 16 MHz | 1 µs |
| Talos 2 | 64 programmable INT16 neurons | 23,296 | 40 MHz, 5 V | 582.4 µs |
| Talos 2 | Same network | 23,296 | approximately 27 MHz, 3.3 V | approximately 862.8 µs |

Fresh functional simulations measured the cycle counts. Times at routed clock targets are calculated from those counts. They exclude host transfers, model upload, state clear and SRAM initialization. Talos 1 needs at least 17 cycles between accepted starts. The two designs do different work; this is not an equal-accuracy or equal-model comparison. Talos 2 is approximately 146× slower per neuron at the listed clock targets.

## Memory budget

Each neuron reads eight parameter bytes, two membrane bytes and eight connection bytes, then writes two membrane bytes. Across 64 neurons that is 1,280 payload bytes. Four transactions per neuron add command/address overhead and three read-dummy intervals, making 78 SQI clocks per neuron, or 4,992 clocks per network step. At the current 10 MHz memory clock the ideal bus-only floor is 499.2 µs, versus the observed cycle-derived 582.4 µs. The remaining 83.2 µs includes computation, controller waits and handshakes.

Under the same transactions, perfect overlap with four engines sharing this bus cannot exceed approximately 1.17× speedup. An ideal 4× result would require 8.79 MB/s payload and at least 34.29 million aggregate memory clocks/s, before additional overhead. Four independent quad channels exceed the current bidirectional data-pin budget; a faster single channel exceeds the intended SRAM's stated 20 MHz ceiling at that rate. Longer bursts could reduce framing overhead, but even payload alone needs 256 µs at 10 MHz SQI.

## Area screening, not a proposed implementation

Fresh isolated synthesis with the existing limited typical-corner GF180 5 V library mapped the pipelined LIF unit to 18,714 µm², the complete cache-off 64×8 engine to 62,745 µm² and one SQI controller to 10,118 µm². These are not routed four-engine measurements.

Naively adding three complete engines to the existing 113,235 µm² routed baseline gives approximately 301,471 µm², exceeding the 223,686 µm² core. Three extra LIF arithmetic units alone suggest approximately 169,377 µm², or 75.7% utilization, before added lane control, buffers or routing repairs. Combining isolated synthesis and routed area is only a feasibility estimate. A separate 64-byte staging bank costs approximately 32,595 µm² in minimum non-reset flops alone, before access logic. Reusing existing registers could reduce added storage, but it has not been designed or measured.

## Evidence boundary

The dated [40 MHz report](../reports/spiking-sqi-cts40/README.md) records the same 23,296-cycle result. New temporary harnesses, synthesis logs and netlists are in `build/four-engine-analysis/`; that ignored directory is local supporting material, not a published artifact.

The existing HAR report models 649.4 µs per host-visible step, including a fixed 585 µs compute wait and host protocol traffic. It excludes physical MCU delays and is not measured carrier latency. FPGA replay duration includes remote communication and diagnostic reads. Neither number establishes MCU speed or energy superiority. Physical SRAM, carrier validation and measured ASIC/system power remain pending.
