# Shared SRAM macro review — 29 November 2026

Inspected the downloaded shared-chip SRAM macro archive (`final-gds-files/`): three GDS/LEF/Verilog macro families and alternative test-chip wrappers. No Liberty timing libraries or electrical datasheet are included in that archive.

## Voltage families

The upstream generator at commit `2ce18dbe27df529a08bd67099f419e75fd43b69c` ([gen_views.py](https://gitlab.com/Chips4Makers/arrakeen-sram-testchip/-/blob/2ce18dbe27df529a08bd67099f419e75fd43b69c/scripts/gen_views.py)) maps:

| Macro family | Upstream generator description |
| --- | --- |
| `TestChip_Blocks` | 3.3 V, regular design rules |
| `TestChipR_Blocks` | 3.3 V, SRAM-specific design rules (`sram_rules=True`) |
| `TestChip5V_Blocks` | 5 V SRAM factories |

The `R` suffix denotes SRAM-specific design rules, not an on-chip voltage regulator. The upstream README also refers to the third test-chip design as 5.5 V; an electrical operating range still requires a datasheet rather than relying on filenames.

Each family supplies single-port and dual-port macros at `128×8` (128 B), `256×16` (512 B), and `512×32` (2 KiB) with byte write enables. LEF files expose `vdd`/`vss`; functional Verilog models do not establish voltage safety or timing closure.

## Single-port 2 KiB LEF outlines

| Family | Width × height (µm) |
| --- | ---: |
| Base | 569.320 × 245.215 |
| R | 523.240 × 245.175 |
| 5V | 724.280 × 356.840 |

These are parallel on-die SRAM macros, not drop-in quad-SPI memory devices, and the archive does not specify any shared-chip controller, accessible capacity, pin allocation, or final shuttle supply.

## Impact on Talos 2

This macro archive confirms available macro variants, **not** the final shared-chip supply. Talos 2 keeps external carrier-board QSPI SRAM as its frozen baseline and retains both the 5 V (`main`) and 3.3 V (`talos2-3v3`) physical variants for organiser selection. No RTL, layout, or voltage configuration was changed during this review.
