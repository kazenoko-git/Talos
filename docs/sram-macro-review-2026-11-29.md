# Shared SRAM macro review — 29 November 2026

Inspected `/Users/ivansamuel/Downloads/final-gds-files/`: three GDS/LEF/Verilog macro families and alternative test-chip wrappers. No Liberty timing libraries or electrical datasheet are included.

## Voltage families

The upstream generator at commit `2ce18dbe27df529a08bd67099f419e75fd43b69c` explicitly maps:

| Files | Generator description |
| --- | --- |
| TestChip_Blocks | 3.3 V, regular design rules |
| TestChipR_Blocks | 3.3 V, SRAM-specific design rules (`sram_rules=True`) |
| TestChip5V_Blocks | 5 V SRAM factories |

Source: https://gitlab.com/Chips4Makers/arrakeen-sram-testchip/-/blob/2ce18dbe27df529a08bd67099f419e75fd43b69c/scripts/gen_views.py

The R family denotes the SRAM-rule variant here, not evidence of a voltage regulator. The upstream README also calls the third test-chip design 5.5 V; an electrical operating range still needs a datasheet, rather than treating filenames as voltage ratings.

Each family supplies single-port and dual-port macros at 128×8 (128 bytes), 256×16 (512 bytes), and 512×32 (2 KiB), with byte write enables. LEF exposes vdd/vss; functional models do not establish voltage safety or timing closure.

## Area examples

Single-port 2 KiB LEF outlines:

| Family | Width × height (µm) |
| --- | --- |
| Base | 569.320 × 245.215 |
| R | 523.240 × 245.175 |
| 5V | 724.280 × 356.840 |

These are physical parallel SRAM macros, not drop-in quad-SPI memory devices. The files do not specify the Hack Club shared-chip controller, accessible capacity, pin allocation, or selected supply.

## Talos decision

This archive establishes available macro variants, not the final shared-chip supply. Ask the integrator which macro is selected, the actual Talos tile VPWR voltage, and whether SRAM has a separate supply and level shifting. Keep the existing carrier-board RAM architecture and both voltage-result sets unchanged pending that answer. No RTL, layout, or voltage configuration was changed during this review.
