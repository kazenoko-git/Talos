# SQI clock-tree repair and 40 MHz place and route

## 64×8 engine timing follow-up

The 64×8 layout with registered write decode now passes at 40 MHz across all nine extracted timing corners. The engine shifts each firing bit into the pending result in neuron order and publishes the vector after the full sweep. This removes the indexed write and the full-vector clear from the pending spike register. The recurrent edge path registers the signed contribution before adding it to the accumulator. The selected run also tightened the post-global-routing capacitance repair target.

| 64×8 at 40 MHz | Worst setup slack | Worst hold slack | Slew violations | Routed cell area |
|---|---:|---:|---:|---:|
| Registered write decode baseline | −1.174 ns | +0.033 ns | 2 | 119,142 µm² |
| Sequential spike collection only | −1.317 ns | +0.043 ns | 0 | 112,418 µm² |
| Sequential spike collection and edge pipeline | +2.832 ns | +0.044 ns | 0 | 113,235 µm² |

The final run saves 5,907 µm² (4.96%) versus the registered-decode baseline and occupies 50.6% of the core. The spike-only intermediate moved the critical path to the recurrent accumulator and had one capacitance violation. The final run passed fanout, capacitance, slew, routing DRC, Magic DRC, antenna and LVS checks. KLayout DRC was disabled.

The pipeline adds one clock per edge. The 64×8 cache-off regression measured 23,296 clocks per step, up from 22,784, or 582.4 µs instead of 569.6 µs at 40 MHz before host traffic. The spiking, host and SQI regressions passed. Only 64×8 was rerouted with these engine changes. The final reports are under `40MHz-engine/64x8/`, and the routed files are under `build/pnr/cts40/40MHz-engine/64x8/final/`.

## 32×8 and 64×8 with registered write decode

Both variants were rerouted at 40 MHz with the same flow configurations as their previous passing 40 MHz layouts. The registered write-address decode was the only RTL change.

| Variant | 40 MHz result | Worst setup slack | Worst hold slack | Previous cell area | Updated cell area | Area increase | Core utilization |
|---|---|---:|---:|---:|---:|---:|---:|
| 32×8 | Pass | +3.030 ns | +0.072 ns | 108,621 µm² | 109,099 µm² | +478 µm² (+0.44%) | 48.8% |
| 64×8 | Setup and slew violations | −1.174 ns | +0.033 ns | 118,420 µm² | 119,142 µm² | +722 µm² (+0.61%) | 53.3% |

The 64×8 slow-corner setup report flags 13 endpoints. Its worst path runs from the engine state register to the next-spike register. Two pins on the same net reach 2.946 ns against a 2.8 ns slew limit. Both layouts passed fanout, capacitance, routing DRC, Magic DRC, antenna and LVS checks. KLayout DRC remains disabled.

The updated metrics and STA reports are under `40MHz-decode/`. Routed DEF and GDS files are under `build/pnr/cts40/40MHz-decode/<candidate>/final/`.

## 32×16 write-address decode follow-up

The 32×16 layout passes 40 MHz after registering the write-address decode. The SPI header provides the address a full byte ahead of the first write, so the register fits inside the existing transaction timing. The command strobe and compute cycle counts are unchanged.

| 32×16 layout | Core clock | Worst setup slack | Worst hold slack | Routed cell area | Core utilization |
|---|---:|---:|---:|---:|---:|
| Before decode change | 39 MHz | +0.101 ns | +0.043 ns | 107,986 µm² | 48.3% |
| Registered write decode | 40 MHz | +3.538 ns | +0.038 ns | 109,775 µm² | 49.1% |

The increase is 1,789 µm² (1.66%). The new critical path runs from the SRAM read-data register to the engine's current accumulator. Extracted timing passed all nine corners. The flow reports zero fanout, capacitance, slew, routing DRC, Magic DRC, antenna and LVS violations. KLayout DRC remains disabled. The merged configuration and extracted reports are under `40MHz/32x16/`, and the routed DEF and GDS are under `build/pnr/cts40/40MHz/32x16/final/`. The spiking, host and SQI regression commands passed on the updated RTL. The original clock-tree comparison below predates the shared RTL change.

## Original clock-tree comparison

The 32×8 and 64×8 layouts passed at 40 MHz across all nine GF180MCU D timing corners. The 32×16 layout missed 40 MHz setup by 0.540 ns and passed a separate 39 MHz run. The matched 36 MHz layouts use the same pipelined RTL, quad SRAM interface, disabled cache and 2×2 core.

| Candidate | Passing clock | Worst setup slack | Worst hold slack | 36 MHz cell area | Final cell area | Area increase | Core utilization |
|---|---:|---:|---:|---:|---:|---:|---:|
| 32×8 | 40 MHz | +1.226 ns | +0.011 ns | 107,339 µm² | 108,621 µm² | +1,282 µm² (+1.19%) | 48.6% |
| 32×16 | 39 MHz | +0.101 ns | +0.043 ns | 106,963 µm² | 107,986 µm² | +1,023 µm² (+0.96%) | 48.3% |
| 64×8 | 40 MHz | +2.046 ns | +0.057 ns | 117,279 µm² | 118,420 µm² | +1,141 µm² (+0.97%) | 52.9% |

The 32×16 40 MHz attempt had the same 107,986 µm² cell area. Its slow-corner critical path runs from the address register through decode and control logic. The 2×2 core area is 223,686 µm² in every run.

CTS uses eight-sink clustering, a 60 µm cluster diameter, a 60% sink-buffer capacitance derate, and 60 µm buffer spacing. Smaller leaf clusters cleared the fanout violations, and intermediate clock buffers cleared the root load violations. The first 64×8 reroute missed fast-corner hold by 0.047 ns. A 0.5 ns post-CTS hold repair margin with slow-corner sizing cleared that path group and added 9 µm² of cell area over the first 64×8 attempt.

All three selected layouts report zero fanout, capacitance, slew, detailed-routing DRC, Magic DRC, antenna and LVS violations. The 64×8 baseline had 33 fanout and two clock capacitance violations. KLayout DRC was disabled by the flow configuration. These are extracted timing results for the ASIC layout. Carrier-board SRAM timing remains unverified.

The report folders contain the merged runner config, source hashes, metrics and STA summaries. Routed GDS and DEF files are under `build/pnr/cts40/<target>/<candidate>/final/`. The initial 40 MHz timing misses are retained under `40MHz-initial/`. The local regression command `make test-spiking test-host test-sqi` passed.
