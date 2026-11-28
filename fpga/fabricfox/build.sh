#!/bin/sh
# Build with the pinned YoWASP tools in the project virtual environment.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p build/fpgas-online
.venv/bin/yowasp-yosys -p 'read_verilog src/project.v src/talos_spiking_core.v src/spiking_engine.v src/lif_update.v src/host_spi.v src/spi_ram.v fpga/fabricfox/sram_emulator.v fpga/fabricfox/top.v; synth_ice40 -top tt_fpga_top -json build/fpgas-online/talos.json; stat' > build/fpgas-online/synthesis.log 2>&1
.venv/bin/yowasp-nextpnr-ice40 --up5k --package sg48 --pcf fpga/fabricfox/fabricfox.pcf --pcf-allow-unconstrained --freq 20 --json build/fpgas-online/talos.json --asc build/fpgas-online/talos.asc --report build/fpgas-online/pnr.json > build/fpgas-online/pnr.log 2>&1
.venv/bin/yowasp-icepack build/fpgas-online/talos.asc build/fpgas-online/talos.bin
