# Corrected Official Tiny Tapeout GF180 Precheck (`precheck-compatible`)

Independent verification on 29 November confirmed the rule coverage, staged
input hashes, unmodified pinned driver, preserved 27 MHz artifacts and all ten
cached 5 V CI artifacts. The nine-corner acceptance checker also passed again.
See [verification.json](verification.json) for the checks and evidence scope.

This directory archives the rerun of the pinned official Tiny Tapeout GF180 project precheck against the **unchanged 3.3 V, 27.0 MHz (`37.037 ns`), 64×8** closure GDS using the **compatible `e8daeda7` GF180MCU D PDK/DRC rule deck** required by `tt-support-tools` commit `21568ef7dc774bfadfd3ff6793f36f8437d088b2`.

## 1. Driver / Action / PDK Versions

- **Precheck driver**: `TinyTapeout/tt-support-tools` @ `21568ef7dc774bfadfd3ff6793f36f8437d088b2` (`precheck/precheck.py`)
- **Pinned GitHub Action**: `TinyTapeout/tt-gds-action` @ `df73a1e7b52e940423ff55f9354b2b8140d38cb7` (`precheck/action.yml`), which explicitly pins `PDK_VERSION="e8daeda73ca8f5814dbc0b11d1d05802251a3750"` for `gf180mcuD`
- **Staged PDK**: `gf180mcuD` `e8daeda73ca8f5814dbc0b11d1d05802251a3750` (`fossi-foundation/ciel-releases` `common.tar.zst`, SHA256 `d7e4295eee4060d562527f84988b054f8123a2992b8d6d3884b09439b61e8e33`), staged separately from the unmodified PnR PDK (`54435919abffb937387ec956209f9cf5fd2dfbee`)
- **Precheck tools**: `KLayout 0.30.7`, Python `klayout 0.30.14`, `gdstk 0.9.52`, `yowasp-yosys 0.63 (git sha1 70a11c6bf)`

## 2. Exact Input Artifact Hashes (Verified Unchanged)

| Artifact | SHA256 |
|---|---|
| [info.yaml](../../../../../info.yaml) | `03569f60730d07b7b29a422654af4cd75ce48929983864ab17140cc0bd90e231` |
| `tt_um_kazenoko_talos2.gds` (`closure-27mhz` [artifacts.sha256](../artifacts.sha256)) | `ea5f5be7108661b67d1c00f14956f7b817751593037ac4b683851ba738a8a319` |
| `tt_um_kazenoko_talos2.lef` | `0d4d4b95c9d8711eb80691f83db9a9a72a41ae555fdeb150d0f6973e54be0bb2` |
| `tt_um_kazenoko_talos2.pnl.v` (staged as `tt_um_kazenoko_talos2.v`) | `47c6323a2305c9ff2d024e819bb90ae58a126358765603e0171397db66befda8` |

## 3. Deck Compatibility & Supported-Option Evidence

The earlier installed deck (`~/.ciel/gf180mcuD/.../gf180mcu.drc`, SHA256 `9b986260e1909e9ce2ee97b2d1103dc513836bc6a440e876d66d23c85985c41a`) ignored `variant`/`decks`/`threads` and ran only 15 `MIMTM`/`DE` rules.

The separately staged `e8daeda7` deck ([deck.sha256](deck.sha256)) uses the modular `RuleFramework` (`gf180mcu.drc` SHA256 `992ed4d439ac8f3db91753b955b126d4f75d6675da9d911be17b773dde09c0d6`), whose `-rd help=true` output ([gf180mcu-drc-help.txt](gf180mcu-drc-help.txt)) explicitly supports `variant`, `metal_level`, `metal_top`, `mim_option`, `decks`, `threads`, and `run_mode`.

## 4. Verified Rule Execution & Results (`12/12` Passed)

All 12 checks in [results.md](results.md) and [results.xml](results.xml) passed with **zero warnings, zero unknown-option messages, and zero violations**:

- **Geometry (`KLayout GF180MCU DRC`, `decks=all,-density,-antenna`, `51.83 s`)**: Selected `metal_top=11K`, `metal_level=5LM`, constructed connectivity/netlist (`Rule requiring connectivity detected, constructing connectivity for the design`), and executed all FEOL, BEOL, off-grid (`geom.rb` `*_OFFGRID` rules), contact, via, well, and connectivity rule groups (`163` deck executions). [drc_gf180mcuD.xml](drc_gf180mcuD.xml) (`134,980` bytes) contains **739 distinct rule categories** and **0 violation items**.
- **Antenna (`Antenna check`, `decks=antenna`, `8.37 s`)**: Executed `13` dedicated antenna decks (`antenna_contact`, `antenna_metal1..5`, `antenna_metaltop`, `antenna_poly2`, `antenna_via1..5`). [drc_antenna.xml](drc_antenna.xml) (`5,493` bytes) contains **24 distinct `ANT.*` rule categories** and **0 violation items**.
- **Pin label / zero-area / structural checks**: Executed `33` checks in [drc_pin_label_purposes_overlapping_drawing.xml](drc_pin_label_purposes_overlapping_drawing.xml) (`0` errors), [drc_zero_area.xml](drc_zero_area.xml) (`0` zero-area shapes), `KLayout Checks`, `Pin check`, `Boundary check`, `Power pin check`, `Layer check`, `Cell name check`, `Analog pin check`, and `Verilog syntax check` (`yowasp-yosys 0.63`).
- **Complete execution log**: [precheck.log](precheck.log).

> [!IMPORTANT]
> Official project precheck passes with `decks=all,-density,-antenna`. **Final assembled-chip metal density is intentionally excluded by `precheck.py`** and remains a separate chip-assembly check, independent of this run, the 9-corner 27 MHz closure, and the unresolved shared-chip supply voltage.

## 5. Reproduction Commands

1. Stage `e8daeda73ca8f5814dbc0b11d1d05802251a3750` `gf180mcuD` `libs.tech` separately from the PnR PDK:
   ```sh
   curl -fsSL -o common.tar.zst \
     https://github.com/fossi-foundation/ciel-releases/releases/download/gf180mcu-e8daeda73ca8f5814dbc0b11d1d05802251a3750/common.tar.zst
   # Extract gf180mcuD/ into /home/ivansamuel.guest/pnr/precheck-pinned/pdk-e8daeda7
   ```
2. Verify deck CLI support:
   ```sh
   ~/librelane-bundle/squashfs-root/entrypoint klayout -b \
     -r ~/pnr/precheck-pinned/pdk-e8daeda7/gf180mcuD/libs.tech/klayout/tech/drc/gf180mcu.drc \
     -rd help=true
   ```
3. Run the pinned official precheck (`21568ef7dc774bfadfd3ff6793f36f8437d088b2`) against the exact hashed `closure-27mhz` deliverables:
   ```sh
   cd ~/pnr/precheck-pinned/tt/precheck
   PDK_ROOT=/home/ivansamuel.guest/pnr/precheck-pinned/pdk-e8daeda7 \
   PDK=gf180mcuD \
   python3 precheck.py \
     --gds /home/ivansamuel.guest/pnr/precheck-pinned/closure-input/tt_submission/tt_um_kazenoko_talos2.gds \
     --tech gf180mcuD
   ```
