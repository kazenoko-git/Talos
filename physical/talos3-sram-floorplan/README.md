# Talos 3 SRAM floorplan

Four 64-neuron banks use the compact Talos 2B memory pair. The 64×22 dual-port membrane SRAMs occupy the left stack at x = 343.680 µm. The 64×64 single-port configuration SRAMs occupy the right stack at x = 896.640 µm. Both stacks start at y = 26.460, 124.740, 223.020, and 321.300 µm. The reserve under the signal terminals measures 402.24 × 283.50 µm (114,035 µm²). The DEF records that region for future I/O placement.

The SRAM stacks have separate Metal4 stripe patterns because their power pin pitches differ. Each stack has continuous stripes from 3.780 to 706.860 µm. Each exported stripe reaches the CMOS5L tile interface where the carrier supplies power. Configuration SRAMs have 16 direct stripe contacts per power port, and membrane SRAMs have eight.

## Results

| Check | Result |
|---|---|
| Official 8×4 outline, macro placement and 10 µm clearances | Pass |
| OpenROAD DEF import | Pass, with eight fixed macros, 45 terminals and one I/O region |
| Tiny Tapeout pin checker | Pass for all 43 template signal terminals and 48 Metal4 power stripes |
| KLayout extraction from streamed GDS | All 1,128 SRAM power-pad rectangles reach their intended exported supply, with no shorts between rails or to signal terminals |
| IHP CMOS5L KLayout minimum DRC, main rules | Zero markers with KLayout 0.30.7 |
| OpenROAD LEF-only `check_power_grid` | Reports disconnected shapes on both nets. The abstraction omits the macro's internal metal connections and the carrier grid that feeds the exported stripes. |

The streamed connectivity result establishes continuity to the block boundary. The carrier grid, standard-cell PDN, IR drop, LVS, routed signal timing, and full Tiny Tapeout precheck remain outside this macro-only check.

## Reproduce the macro-only check

Install `klayout` and `gdstk` into a Python environment. From the repository root, run the following in a shell. The output directory receives a DEF, LEF, and streamed GDS.

```sh
talos_inputs=$(mktemp -d)
talos_tt=https://raw.githubusercontent.com/TinyTapeout/tt-support-tools/213aaa9129cba4434c079619dd96121ba8984f9a
talos_sram=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/e10b639b2e88e2d497309ec041a1eefc41b30d06/ihp-sg13g2/libs.ref/sg13g2_sram

curl -fsSL "$talos_tt/tech/ihp-sg13cmos5l/def/tt_block_8x4_pgvdd.def" \
  -o "$talos_inputs/cmos5l-8x4.def"
for file in pin_check.py precheck_failure.py tech_data.py; do
  curl -fsSL "$talos_tt/precheck/$file" -o "$talos_inputs/$file"
done
for macro in RM_IHPSG13_1P_64x64_c2_bm_bist RM_IHPSG13_2P_64x22_c2_bm_bist; do
  for view in gds lef; do
    curl -fsSL "$talos_sram/$view/$macro.$view" -o "$talos_inputs/$macro.$view"
  done
done
python physical/talos3-sram-floorplan/check.py "$talos_inputs" "$talos_inputs/results"
```

For DRC, use `ihp-sg13cmos5l/libs.tech/klayout/tech/drc/ihp-sg13cmos5l.drc` from the same IHP checkout with its symlinks resolved. Pass the output GDS as `input`, a report path as `report`, `run_mode=deep`, `precheck_drc=true`, and `no_recommended=true`.

## Carrier model and OpenROAD diagnosis

The public CMOS5L carrier flow uses horizontal TopMetal1 power bars and connects them to the project pins with vias. Its settings use 12 µm bars and 3 µm spacing. The model uses one such pair across the tile and three 0.42 µm TopVia1 cuts per Metal4 stripe, for 144 cuts. The bars are positioned at tile-local y = 460 µm and 475 µm for this test. The model starts at the switched digital supply after the power gate and at carrier ground. The project's assigned slot, actual carrier strap locations, power-gate resistance, and source voltages are outside this model. [CMOS5L carrier configuration](https://github.com/TinyTapeout/tt-multiplexer/blob/46f6f9530a80e9509f66f59709de7b90f38f6ea2/ol2/tt_top/build.py) · [Carrier power routing](https://github.com/TinyTapeout/tt-multiplexer/blob/46f6f9530a80e9509f66f59709de7b90f38f6ea2/ol2/tt_top/pdn.tcl) · [Power-gate connections](https://github.com/TinyTapeout/tt-multiplexer/blob/46f6f9530a80e9509f66f59709de7b90f38f6ea2/ol2/tt_top/odb_power.py)

| Check | Result |
|---|---|
| Extracted carrier GDS | Both source rails reach all 48 tile stripes and all 1,128 SRAM supply-pad rectangles. No rail-to-rail or rail-to-signal shorts. |
| Injected faults | Detected an open to the membrane stack and a wrong-polarity via that shorts the rails. |
| IHP CMOS5L minimum DRC on the carrier model | Zero markers. |
| OpenROAD with the original macro LEFs and tile DEF | Both rails fail with `PSM-0069`. |
| OpenROAD after adding the carrier bars, with all TopVia1 cuts omitted | Both rails still fail with `PSM-0069`. |
| OpenROAD with carrier bars and TopVia1 cuts | Both rails pass with the original macro LEFs. |

In the standalone tile, the exported Metal4 fingers are intended to be joined by the carrier grid. OpenROAD sees the disconnected tile-side conductors as a failed power network. A LEF also omits the SRAM's internal metal, so a LEF-based pass cannot establish continuity to every macro pad shape. The carrier experiment isolates the missing strap-to-stripe connection, and extraction of the complete GDS independently checks the connections through the SRAMs.

Run the carrier check after the tile-only check above.

```sh
python physical/talos3-sram-floorplan/check_carrier.py \
  "$talos_inputs" "$talos_inputs/results" "$talos_inputs/carrier/talos3_carrier_power_model.gds"
```

For the OpenROAD check, use the original SRAM LEFs and the technology and standard-cell LEFs from `ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef` in the same PDK revision.

```sh
TALOS_TECH_LEF="$talos_cmos_lef/sg13cmos5l_tech.lef" \
TALOS_STDCELL_LEF="$talos_cmos_lef/sg13cmos5l_stdcell.lef" \
TALOS_SRAM_LEFS="$talos_inputs/RM_*.lef" \
TALOS_POWER_DEF="$talos_inputs/carrier/openroad_carrier.def" \
  openroad -exit physical/talos3-sram-floorplan/check_openroad.tcl
```

Set `talos_cmos_lef` to that CMOS5L LEF directory. To reproduce the baseline failure, select `results/talos3_sram_floorplan.def` instead.

The carrier GDS is an analysis wrapper. TopMetal1 belongs to the carrier and must stay outside the tile submission GDS. Actual carrier assembly, current capacity, IR drop, LVS, and final precheck still require the completed design and shuttle integration.
