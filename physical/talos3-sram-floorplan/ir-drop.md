# Four-bank IR-drop estimate

The eight-SRAM carrier model passes continuity and minimum DRC. Its single pair of 12 µm bars above the SRAM stacks does not provide enough modeled voltage margin for four simultaneously active banks at 60 MHz. The gate pass array accounts for about 12 mV of the high-current drop. The supply and return conductors account for about 266 mV.

| Case | Total cycle-average current | Worst grid drop | Gate drop | Total loss |
|---|---:|---:|---:|---:|
| 60 MHz typical active, one bar pair | 25.4–28.9 mA | 93–105 mV | 5–6 mV | 98–111 mV |
| 60 MHz high-current screen, one bar pair | 45.8 mA | 266 mV | 12 mV | 278 mV |
| 40 MHz high-current screen, one bar pair | 30.5 mA | 178 mV | 8 mV | 186 mV |
| 60 MHz high-current screen, local bars with ideal feeders at all four rows | 45.8 mA | 36 mV | 12 mV | 48 mV |

The combined voltage loss includes supply droop and ground rise at a bank. The 60 MHz screen leaves approximately 0.92 V at the worst bank on a 1.2 V input in the single-pair model. The slow SRAM model is characterized at 1.08 V. That voltage provides a comparison point rather than a specified functional minimum. The distributed-feed case omits the resistance of the shared backbone feeding those bars and needs a real carrier layout.

## Current assumptions

- Each busy cycle has a configuration read and a membrane read on the rising edge, and a membrane write on the falling edge in all four banks. The typical conditional clock energies from the three SRAM Liberty operation arcs are 39.051, 14.523, and 18.951 pJ per bank per cycle. They imply 14.51 mA of four-bank memory current at 60 MHz and 1.2 V. The upper charge case uses the largest charge per access of the examined corners, from the fast Liberty. A 20% margin for data/address activity and port interaction raises the SRAM contribution to 19.36 mA. [IHP SRAM Liberty files](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e10b639b2e88e2d497309ec041a1eefc41b30d06/ihp-sg13g2/libs.ref/sg13g2_sram/lib)
- OpenSTA uses the mapped compact Talos 2B netlist at `0f89b6c`, the typical CMOS5L 1.2 V Liberty, and a 60 MHz clock. Sequential, combinational, and clock groups total 3.28–4.31 mW per bank at global activities of 0.25–0.5 transitions per cycle. Macro-group power is replaced by the conditional calculation above. The stress screen uses 6.35 mW per bank at one transition per cycle, plus 25% for as-yet-unrouted clock/interconnect, giving 26.44 mA across four banks. These are activity scenarios. They repeat the 2B wrapper per bank and exclude external protocol I/O load, final cross-bank routes, and measured switching activity.
- The public CMOS5L placer defaults to the high-performance gate for blocks wider than four tiles and selects the gate by block height. An 8×4 block therefore selects `tt_pg_1v5_hp_4` under that policy. I simulated its on-state PMOS array with ngspice 46 using the IHP PSP103 model at 1.2 V. The resulting device-only resistance near 45 mA is 0.20 Ω at TT/25 °C and 0.25 Ω at SS/125 °C, rising to about 0.29 Ω at SS/125 °C and 1.08 V. The estimate uses 0.26 Ω for the hot nominal-supply case. The schematic array excludes layout, gate-control, power-up, bond-wire and board effects. [Gate selection](https://github.com/TinyTapeout/tt-multiplexer/blob/46f6f9530a80e9509f66f59709de7b90f38f6ea2/py/tt/placer.py#L29) · [Gate schematic](https://github.com/TinyTapeout/tt-multiplexer/blob/46f6f9530a80e9509f66f59709de7b90f38f6ea2/pg/ihp-sg13cmos5l/tt_pg_1v5_hp_4/xschem/tt_pg_1v5_hp_4.sch)

## Grid assumptions

The resistor ladder uses the exported stripe locations and widths. It divides each bank's memory current across the corresponding SRAM column and splits its logic current equally between the two columns. Each modeled row injects at the macro midpoint. The baseline feeds both carrier bars from the left. The stress case uses the max corner resistances of 0.103 Ω/square for Metal4, 0.021 Ω/square for TopMetal1 and 4 Ω per via cut, with a further 1.35× temperature sensitivity factor. The supplied model is a DC resistance screen with approximately shared current across stripes. It excludes SRAM internal metal resistance, extracted standard-cell PDN, the actual carrier backbone, regulator droop, and EM signoff. [CMOS5L parasitic data](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/e10b639b2e88e2d497309ec041a1eefc41b30d06/ihp-sg13cmos5l/libs.tech/parasitics/itf)

The rising edge is the larger simultaneous SRAM event. Applying the fast read charge as a rectangular 2–4 ns pulse alongside the stressed average logic current gives approximately 86–145 mA for the modeled edge. Liberty supplies energy per operation, but gives no supply-current waveform. This pulse-width sensitivity is not a measured peak, a transient IR prediction, or a worst-case bound. Extracted resistance, capacitance, correlated current waveforms, and the real carrier are needed for that check.

The one-pair model calls for a distributed feed at each SRAM row. Widening only the top bars and feeding the ground from both ends still leaves about 172 mV of stress-case loss in this model because of the long vertical Metal4 paths. The selected-supply and ground geometry from the actual carrier is needed to check whether it already supplies the required distributed feeds.

## Reproduce

Synthesize the unmodified compact Talos 2B top `tt_um_kazenoko_talos2b` with `TALOS2B_IHP_SRAM` and `TALOS2B_COMPACT_MODEL`, flatten it with Yosys, and map to the typical CMOS5L Liberty. Run OpenSTA with a 16.6667 ns clock and 0.15 ns input transition. For activities 0.1, 0.25, 0.5, and 1.0, print `GLOBAL_ACTIVITY` followed by the activity value, run `set_power_activity -global -activity $activity -duty 0.5`, and capture the table from `report_power -digits 6`.

With the four typical/fast SRAM Liberty files, that power log, and the generated tile LEF, run the resistor ladder as follows.

```sh
python physical/talos3-sram-floorplan/estimate_ir.py "$talos_liberties" \
  "$talos_power_log" "$talos_inputs/results/talos3_sram_floorplan.lef"
```
