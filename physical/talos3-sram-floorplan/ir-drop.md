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

## Row-local feed model with a shared backbone

The analysis wrapper adds two 48 µm TopMetal1 backbones outside the tile. VPWR runs up the left side and VGND runs up the right. Each row has one 12 µm horizontal bar from each backbone, with 3 µm between the bars and three TopVia1 cuts per bar-to-stripe crossing. Separate sides keep the supplies from crossing on TopMetal1. The positions model a candidate carrier layout. The gate is represented by the previously simulated fully-on resistance. The maximum-resistance plus temperature-margin case keeps the original 45.8 mA simultaneous 60 MHz bank load.

| Case | Busy-cycle current | Worst loss | Voltage at worst SRAM load from 1.2 V |
|---|---:|---:|---:|
| Typical, 48 µm backbones fed at center | 25.44–28.87 mA | 21.35–24.25 mV | 1.176–1.179 V |
| High current, 48 µm backbones fed at center | 45.80 mA | 59.03 mV | 1.141 V |
| High current, 48 µm backbones fed at one end | 45.80 mA | 64.67 mV | 1.135 V |
| High current, 24 µm backbones fed at one end | 45.80 mA | 72.97 mV | 1.127 V |

The 59.03 mV case includes 11.91 mV through the gate, 2.66 mV through both shared backbones, 40.47 mV through the horizontal bars, and 3.98 mV through the vias and local Metal4. An independent ngspice DC solve of the emitted 96-load resistor network found 59.025 mV at the same worst point, membrane SRAM row 0. The original one-pair model gave 278.4 mV under the same load. The comparison leaves approximately 61 mV to the SRAM library's 1.08 V slow characterization point at a nominal 1.2 V source. This is the remaining budget for effects outside the DC model.

The streamed carrier wrapper has 576 backplane-to-tile via cuts. GDS extraction found separate source rails, no supply-to-signal shorts, and continuity to all 1,128 SRAM power-pad rectangles. The IHP CMOS5L minimum DRC reported zero markers. The wrapper is intended for analysis and keeps TopMetal1 outside the tile submission.

As a sensitivity check, the same rectangular 4 ns and 2 ns SRAM pulse assumptions as above give 109 mV and 185 mV in the purely resistive center-fed model, respectively. The 2 ns case would exceed the nominal voltage budget before including other losses. Actual dynamic droop needs SRAM current time profiles, decoupling, gate and package parasitics, and the assigned carrier's geometry. Neither the carrier fit in the assigned shuttle slot nor the final rail voltage and EM limits are verified.

To reproduce the wrapper and the hot center-fed SPICE deck, first generate the tile using [the floorplan instructions](README.md), then use the same SRAM Liberty directory and OpenSTA log as above.

```sh
python physical/talos3-sram-floorplan/check_row_feeds.py "$talos_inputs" \
  "$talos_inputs/results" "$talos_liberties" "$talos_power_log" "$talos_inputs/row-feeds"
ngspice -b "$talos_inputs/row-feeds/row-feed-hot.cir"
```

## Actual Tiny Tapeout CMOS5L carrier and transient RC margin

The public `tt-multiplexer` CMOS5L layout rules (`46f6f953`) already provide distributed TopMetal1 straps across every 8×4 block:

- **Unswitched rails (`vdpwr` and `vgnd`):** 9 horizontal 12 µm TopMetal1 pairs on a 79.38 µm pitch extending to both 30 µm core rings (`offset = 64.38 µm` from core origin, `row0_y = 427.14 µm`). Each `vgnd` bar crosses all 24 exported 2.10 µm Metal4 `VGND` stripes (`26` `TopVia1` cuts per crossing).
- **Switched `VPWR` (`ModulePowerStrapper`):** `tt_pg_1v5_hp_4` connects from `vdpwr` (`52` cuts per 12 µm crossing on its `3.75 µm` `VPWR` Metal4 rail) through the PMOS switch array (`GPWR`, `3.75 µm`) into **8 horizontal 27 µm TopMetal1 straps** centered between the global pairs (`y = 77.49 + 79.38·k` µm, `124` cuts at `GPWR` and `62` cuts per 2.10 µm Metal4 `VPWR` stripe).

Exact nodal MNA solves (`physical/talos3-sram-floorplan/check_tt_carrier.py`) over all four orientation/PG-placement combinations (`PG=left`/`right` × `N`/`FS`) and Backward-Euler RC transient runs (0.1 ns step, stdcell `sg13cmos5l_decap_8` capacitance density `47.98 fF / 12.70 µm² = 3.78 fF/µm²` from PSP103 gate-oxide parameters):

| Case | Frequency | Decap (`C_decap`) | Worst loss | Min local rail (`1.2 V`) | Location |
|---|---:|---:|---:|---:|---|
| Typical DC (`act=0.25–0.5`, 25.44–28.87 mA) | 60 MHz | — | 13.75–15.59 mV | 1.184–1.186 V | bank 0 config |
| Stress DC (`PG=left`, `N`/`FS`, 45.82 mA) | 60 MHz | — | 36.13–36.54 mV | 1.1635–1.1639 V | bank 0 config |
| Stress DC (`PG=right`, `N`/`FS`, 45.82 mA) | 60 MHz | — | 35.08–35.47 mV | 1.1645–1.1649 V | bank 0 membrane |
| Stress DC (`PG=left`, `N`, 30.54 mA) | 40 MHz | — | 24.36 mV | 1.1756 V | bank 0 config |
| Transient 4 ns pulse, 4-bank sync (`PG=left`, `N`) | 60 MHz | 0.00–1.50 nF | 71.56–71.97 mV | 1.1280–1.1284 V | bank 0 config |
| Transient 4 ns pulse, 2+2 stagger (`PG=left`, `N`) | 60 MHz | 0.00–1.50 nF | 59.66–60.19 mV | 1.1398–1.1403 V | bank 0 config |
| Transient 2 ns pulse, 4-bank sync (`PG=left`, `N`) | 60 MHz | 0.00 nF | 122.97 mV | 1.0770 V | bank 0 config |
| Transient 2 ns pulse, 4-bank sync (`PG=left`, `N`) | 60 MHz | 1.50 nF | 115.03 mV | 1.0850 V | bank 0 config |
| Transient 2 ns pulse, 2+2 stagger (`PG=left`, `N`) | 60 MHz | 0.00–1.50 nF | 94.14–99.41 mV | 1.1006–1.1059 V | bank 0 config |
| Transient 2 ns pulse, 2+2 stagger (`PG=left`, `N`) | 40 MHz | 0.00–1.50 nF | 87.73–92.42 mV | 1.1076–1.1123 V | bank 0 config |
| Transient 2 ns pulse, 4-bank sync (`PG=right`, `N`) | 60 MHz | 0.00–1.50 nF | 99.12–103.11 mV | 1.0969–1.1009 V | bank 0 membrane |

Key takeaways for Talos 3 RTL and floorplanning:

1. **The actual TT carrier solves the DC problem.** The 8× 27 µm switched `VPWR` straps and 9× 12 µm double-ended `VGND` bars cut worst-case 60 MHz hot-corner DC loss from 278 mV (one-pair model) and 59.0–64.7 mV (synthetic 4-bar backbone) to **35.1–36.5 mV** (**83.5 mV** static headroom above 1.08 V).
2. **`PG=left` transient margin motivates 2+2 bank staggering or 40–50 MHz operation plus decap.** Because the `config` SRAM column (`35.8 pC`/access) sits on the right side (`x ≥ 896.64 µm`), a `PG=left` slot feeds heavy config current farther across the straps (`72 mV` at 4 ns, `123 mV` at 2 ns synchronous). Because the carrier grid resistance is low (`~0.4–0.6 Ω`), on-chip decap (`0.75–1.50 nF`, occupying `200k–400k µm²` of free row space) recharges within ~1 ns; pairing ~0.75–1.5 nF decap with **2+2 bank staggering** or running at 40 MHz keeps even the aggressive 2 ns corner pulse at **87.7–99.4 mV** (`Vmin = 1.101–1.112 V`), well clear of 1.08 V.

Reproduce without external tools:

```sh
python3 physical/talos3-sram-floorplan/check_tt_carrier.py
```
