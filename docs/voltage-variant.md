# Talos 2 voltage variant: 5v

Branch: `codex/talos2-5v`. Nominal supply: 5 V. Core clock target: 40 MHz.

Same 64×8 spiking RTL, image format, and quad-SPI carrier-board SRAM architecture as `talos_2`. Supply-specific timing libraries, physical settings and submission clock select this variant. Both variants use the existing `gf180mcu_fd_sc_mcu7t5v0` cell family, characterized at the respective supplies.

The 3.3 V branch uses the exact physical settings saved in `reports/voltage-comparison/3v3/closure-27mhz/config.json`; the 5 V branch retains the 40 MHz submission settings. Existing reports and layout artifacts are preserved. A branch configuration check is not a fresh fabrication run; use the GDS workflow to rebuild each branch. Branch builds do not replace the main layout viewer.

The organisers must select the variant matching the final tile supply before fabrication. These branches do not establish the shared-chip power distribution or SRAM integration.
