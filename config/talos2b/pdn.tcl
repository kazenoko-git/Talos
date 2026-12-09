# Keep Tiny Tapeout's external power pins on TopMetal1 and add a Metal5
# distribution layer that crosses the SRAM macros' vertical Metal4 pins.
source $::env(SCRIPTS_DIR)/openroad/common/set_global_connections.tcl
set_global_connections

set_voltage_domain -name CORE -power $::env(VDD_NET) -ground $::env(GND_NET)
define_pdn_grid -name stdcell_grid -voltage_domain CORE -starts_with POWER -pins {TopMetal1}

add_pdn_stripe -grid stdcell_grid -layer Metal1 -width $::env(PDN_RAIL_WIDTH) -followpins
# Leave room for the 12.96 µm flip-flop between adjacent strap pairs.
# Use Metal4 so vertical PDN straps stay off Metal2 over standard-cell pins.
add_pdn_stripe -grid stdcell_grid -layer Metal4 -starts_with POWER \
    -width 0.6 -pitch 40.0 -offset 3.0 -spacing 2.0
add_pdn_stripe -grid stdcell_grid -layer TopMetal1 -starts_with POWER \
    -width $::env(PDN_VWIDTH) -pitch $::env(PDN_VPITCH) \
    -offset $::env(PDN_VOFFSET) -spacing $::env(PDN_VSPACING)
# 24 µm pitch halves Metal5 congestion while hitting the middle channel (y=103.78/106.98).
add_pdn_stripe -grid stdcell_grid -layer Metal5 -starts_with POWER \
    -width 1.2 -pitch 24.0 -offset 4.0 -spacing 2.0
add_pdn_connect -grid stdcell_grid -layers {Metal1 Metal4}
add_pdn_connect -grid stdcell_grid -layers {Metal4 Metal5}
add_pdn_connect -grid stdcell_grid -layers {Metal5 TopMetal1}

# Keep the standard-cell power grid clear of the SRAM signal-pin edges.
# Offset 8 µm puts the third stripe at +56 µm, hitting VDDARRAY! (y>=53.41 µm) on 2P_64x22.
define_pdn_grid -macro -default -name sram_grid -grid_over_pg_pins -starts_with POWER -halo {4 6}
add_pdn_stripe -grid sram_grid -layer Metal5 -starts_with POWER \
    -width 1.2 -pitch 24.0 -offset 8.0 -spacing 2.0
add_pdn_connect -grid sram_grid -layers {Metal4 Metal5}
add_pdn_connect -grid sram_grid -layers {Metal5 TopMetal1}
