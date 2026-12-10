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
