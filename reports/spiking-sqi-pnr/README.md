# Talos 2 quad SRAM place and route

All six local LibreLane 3.0.17 runs completed. The three configurations use a single LIF engine, quad SRAM, and zero cached neurons. The Tiny Tapeout GF180MCU D 2×2 DEF provides a 0.23140 mm² die and a 0.223686 mm² core. Timing uses 5.0 V typical, 4.5 V slow, and 5.5 V fast libraries with nominal, min, and max extracted RC corners.

| Configuration | Routed cell area | Core utilization | Core minus non-filler cells | Additional area at 65–70% utilization |
|---|---:|---:|---:|---:|
| 32×8 | 0.09112 mm² | 40.74% | 0.13257 mm² | 0.05428–0.06546 mm² |
| 32×16 | 0.09114 mm² | 40.74% | 0.13255 mm² | 0.05426–0.06544 mm² |
| 64×8 | 0.10378 mm² | 46.40% | 0.11991 mm² | 0.04162–0.05280 mm² |

Cell area is the flow's standard-cell area metric. It includes clock, repair, tap and endcap cells and excludes filler. The two targets per configuration returned the same areas. The 65–70% figures are planning allowances. They do not establish how much extra logic can be routed.

| Configuration | Worst setup at 16 MHz | Passing follow-up target | Follow-up worst setup | Follow-up worst hold | Setup limit estimate |
|---|---:|---:|---:|---:|---:|
| 32×8 | +8.689 ns | 18 MHz | +1.745 ns | +0.170 ns | 18.58 MHz |
| 32×16 | +6.118 ns | 17 MHz | +2.441 ns | +0.150 ns | 17.74 MHz |
| 64×8 | −1.424 ns | 15 MHz | +2.742 ns | +0.166 ns | 15.64 MHz |

The estimate is 1,000 divided by clock period minus worst setup slack in ns. The limiting path is register-to-register in the slow 4.5 V corner with max wire RC and passes through the neuron's leak/update arithmetic. The estimates describe the extracted layouts. The follow-up targets are the highest tested passing setup and hold points. SRAM SCK is one quarter of the core frequency with the current divider. The flow uses template I/O timing assumptions. The carrier, level shifting, and SRAM interface need their own constraints and measurements.

OpenROAD detailed routing, antenna checks, Magic DRC and reported LVS checks returned zero errors in all six runs. KLayout DRC was disabled by the template. Slow-corner transition limits still fail with 406, 337, and 413 slew violations respectively. 32×16 also has one slow-corner capacitance violation. These are open signoff issues even at passing setup and hold targets.

Each run directory contains final metrics, the timing summary, slow-corner setup paths, merged config, and source hashes. The local runner is `build/pnr/run.sh`. Routed GDS and DEF files are under `build/pnr/<configuration>/final/` for 16 MHz and `build/pnr/retarget/<configuration>/final/` for the follow-up targets. The PDK is Ciel GF180MCU D revision `54435919abffb937387ec956209f9cf5fd2dfbee`. The floorplan is from Tiny Tapeout support tools revision `7d2d2ef5261eb1df16d0bc342834d48a8a276881`.
