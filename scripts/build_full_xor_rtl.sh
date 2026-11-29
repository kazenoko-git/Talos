#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
verilator --cc --exe --build --top-module tb_spiking_system --prefix Vtop \
  --Mdir "$PWD/build/shared-native-fast" \
  -GNEURONS=64 -GFANIN=8 -GCACHE_NEURONS=0 -GRAM_QUAD=1 \
  -O3 -CFLAGS '-O3' -MAKEFLAGS 'OPT_FAST=-O3' -Wno-fatal -j 4 \
  test/native/shared_image.vlt \
  src/lif_update.v src/spiking_engine.v src/spi_ram.v src/host_spi.v src/talos_spiking_core.v \
  test/spi_sram_model.v test/tb_spiking_system.v "$PWD/test/native/shared_image_replay.cpp"
