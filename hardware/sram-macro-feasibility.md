# Aceputer SRAM reference and Talos feasibility

Read-only RTL/physical-file review, 30 November 2026. Carrier work is paused. No Talos RTL, submitted artifact or physical configuration changed.

## What Aceputer implements

Aceputer instantiates `gf180mcu_ocd_ip_sram__sram256x8m8wm1`: a 256×8-bit (256-byte), single-port parallel SRAM hard macro. Its controller directly drives CLK, A, D, CEN, GWEN and per-bit WEN, then captures Q. Its external QSPI module loads CPU programs; it is not an external SQI SRAM controller like Talos's current backend.

The macro is an explicit LibreLane MACROS instance with GDS, LEF, Liberty timing, blackbox and SPICE views. The configuration includes a custom power-grid script and a power connection from VPWR/VGND to SRAM VDD/VSS. The declared characterization corners are nominal 3.30 V, slow 3.00 V and fast 3.60 V. Declared capacity is 2×2 tiles; core period is 20 ns. The latest observed GDS workflow passed build, precheck and gate simulation. This demonstrates that one such macro can be integrated in a real 2×2 project; it does not demonstrate fit in Talos.

## Physical sizes

Pinned macro submodule revision: `145d144b0158999e33826a7b3777fc3531f43977` in RTimothyEdwards/gf180mcu_ocd_ip_sram. LEF outlines:

| Capacity | Dimensions (µm) | Macro area (µm²) |
| --- | --- | ---: |
| 256 bytes | 301.30 × 224.93 | 67,771.409 |
| 512 bytes | 301.30 × 321.89 | 96,985.457 |
| 1,024 bytes | 301.30 × 515.81 | 155,413.553 |

These are different macros from Saad's custom TestChip_Blocks archive. Macro cells are much denser storage than the flop-based cache previously tested.

The accepted Aceputer project's published metrics report 62,468.8 µm² of standard cells, one 67,771.4 µm² SRAM macro and 223,686 µm² core area. Combined cell+macro occupancy is approximately 58.2%. Its 40.1% standard-cell utilization uses a different available-area denominator: do not compare that directly to Talos's no-macro utilization.

## What this means for Talos

Talos's newer 3.3 V cleanup build reports 137,310 µm² standard cells. Simply adding the 256-byte macro gives approximately 205,081 µm², or 91.7% of the 223,686 µm² core, before macro halo, channel space, new interface/control, physical repair or removing replaced circuitry. That sum mixes a measured current layout with a hypothetical integration; it is a screening number, not a layout result.

Aceputer therefore has roughly 75,000 µm² less standard-cell logic than Talos beside the same SRAM size. Its success does not imply that Talos can add the macro without refactoring. Replacing the external-only controller could reclaim area, but the amount must be measured with the proposed architecture. A hybrid design retains that controller and adds local-memory control.

Talos's 64 INT16 membranes occupy 128 bytes and fit in one 256-byte macro. Graph and parameters occupy 512 bytes each, and would still need external memory in that organization. Moving membranes on-chip removes repeated state traffic but does not remove the graph/parameter bandwidth bottleneck. It may be a useful first candidate; no latency gain has been measured.

The full model image is 1,152 bytes. A 1 KiB macro alone is insufficient. One 1 KiB plus one 256-byte macro consumes approximately 223,185 µm² in raw macro outlines, nearly the whole core before logic. Larger macros also require a new geometry/orientation, power-grid and routing feasibility check. Do not assume byte capacity alone proves placement.

Next experiment, only if requested: floorplan one 256-byte macro beside a measured Talos variant and evaluate the byte-memory handshake adaptation, synchronous read latency, memory initialization/readback, collisions, power connections and complete-step latency. Keep the submitted external-memory architecture as fallback. No four-engine or all-on-chip-memory promise follows from this review.

## Evidence

- [Aceputer reviewed source](https://github.com/Ace6Rings/Aceputer/tree/cb3abfe96a6120177d402d196974e56b76205da8)
- [Macro configuration](https://github.com/Ace6Rings/Aceputer/blob/cb3abfe96a6120177d402d196974e56b76205da8/src/config.json)
- [SRAM controller](https://github.com/Ace6Rings/Aceputer/blob/cb3abfe96a6120177d402d196974e56b76205da8/src/sram_controller.v)
- [Passing GDS workflow](https://github.com/Ace6Rings/Aceputer/actions/runs/46295139461)
- [Published project metrics](https://github.com/SUD0NET/hackclub-asic/blob/8dc8efe3bb06acb08e6a4c0920df8256b5ed36be/projects/tt_um_Ace6Rings/stats/metrics.csv)
- [Pinned macro LEFs and timing models](https://github.com/RTimothyEdwards/gf180mcu_ocd_ip_sram/tree/145d144b0158999e33826a7b3777fc3531f43977/cells)
- [Talos cleanup build](https://github.com/kazenoko-git/Talos/actions/runs/46283671283)
