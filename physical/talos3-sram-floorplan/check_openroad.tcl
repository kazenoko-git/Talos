# Run with: openroad -exit check_openroad.tcl
# TALOS_TECH_LEF, TALOS_STDCELL_LEF, TALOS_SRAM_LEFS, and TALOS_POWER_DEF
# identify the technology, original macro views, and tile or carrier DEF.
read_lef $::env(TALOS_TECH_LEF)
read_lef $::env(TALOS_STDCELL_LEF)
foreach lef [lsort [glob $::env(TALOS_SRAM_LEFS)]] {
    read_lef $lef
}
read_def $::env(TALOS_POWER_DEF)
set block [ord::get_db_block]
if {[llength [$block getInsts]] != 8} {
    error "Expected eight SRAM instances"
}
set failed 0
foreach net {VPWR VGND} {
    if {[catch {check_power_grid -net $net} reason]} {
        puts "FAIL $net: $reason"
        set failed 1
    } else {
        puts "PASS $net"
    }
}
exit $failed
