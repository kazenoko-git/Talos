# Talos 3 Deployment Guide

Talos 3 (`tt_um_kazenoko_talos3`) is a 256-neuron, 4-bank SRAM-resident neuromorphic protocol coprocessor targeting Tiny Tapeout on IHP 130 nm CMOS5L (`8x4` tiles, `1724.16 x 710.64 um`, `40 MHz` / `25 ns` nominal target).

## 1. Prerequisites

- **Simulation & Lint**: `python3` (3.10+), `iverilog` (`-g2012`), `verilator` (5.x), `yosys` (0.71+ for synthesis checks).
- **Physical Floorplan & Carrier IR-Drop Checks**: Python packages `klayout` and `gdstk`, plus `openroad` (optional for LEF/DEF carrier verification) and `ngspice` (for transient IR-drop simulation).
- **ASIC GDS Build (Tiny Tapeout IHP CMOS5L)**: LibreLane 3.1.0+ / Tiny Tapeout `tt-gds-action@ttihp27a` with `pdk: ihp-sg13cmos5l` (`sg13cmos5l_sram` views via `pdk_dir::libs.ref/sg13cmos5l_sram/...`).

## 2. Running Verification Tests

All verification suites run from the repository root:

```sh
# 1. Python reference oracle + protocol regression (UART RX/TX, SPI Master, I2C)
python3 test/talos3/test_oracle.py

# 2. Core RTL checks (ena tri-state, SQI bounds/upload/load, cross-bank routing, LIF math)
python3 test/talos3/run_core_tests.py

# 3. Continuous multi-protocol RTL regression (reprogrammed live without reset)
python3 test/talos3/run_protocol_tests.py
```

`run_protocol_tests.py` verifies all four protocols sequentially on the same unreset RTL image:
1. Host SPI direct-programmed **UART RX** (`ui[3]`, glitch rejection, LSB-first RX, framing error).
2. Host SPI reprogrammed **UART TX** (`uo[3]`, zero-jitter Timer-0 aligned bit frames).
3. Host SPI reprogrammed **SPI Mode-0 Master** (`uo[3]=CS_n`, `uo[4]=SCK`, `uo[5]=MOSI`, `ui[3]=MISO`).
4. External SQI SRAM loaded (`ctrl=0x01`) **Open-Drain I2C Controller** (`uio[6]=SCL`, `uio[7]=SDA`, multi-byte ACK/STOP and NACK abort).

## 3. Floorplan, Carrier Power, and CMOS5L Synthesis Checks

### Macro Floorplan & Carrier IR-Drop

Reproduce the 8-SRAM CMOS5L `8x4` floorplan check (`physical/talos3-sram-floorplan/README.md`) and Tiny Tapeout carrier strap verification (`physical/talos3-sram-floorplan/check_tt_carrier.py`):

```sh
# Fetch TT 8x4 DEF + IHP SRAM LEF/GDS into $talos_inputs (see physical/talos3-sram-floorplan/README.md)
python3 physical/talos3-sram-floorplan/check.py "$talos_inputs" "$talos_inputs/results"
python3 physical/talos3-sram-floorplan/check_tt_carrier.py "$talos_inputs" "$talos_inputs/results"
```

### Yosys Synthesis Area Verification (CMOS5L)

To verify standard-cell logic area against `sg13cmos5l_stdcell` Liberty (`cmos.lib`) using the `(* blackbox *)` SRAM declarations in `src/talos3_sram_bb.v`:

```sh
yosys -q -p "
  read_verilog -sv -DTALOS3_IHP_SRAM \
    src/tt_um_kazenoko_talos3.v src/talos3_core.v src/talos3_loader.v \
    src/talos3_io_engine.v src/talos3_array_core.v src/talos3_bank_lane.v \
    src/talos3_lif_update.v src/talos3_ihp_sram.v src/talos3_sram_bb.v \
    src/host_spi.v src/spi_ram.v;
  synth -top tt_um_kazenoko_talos3 -flatten -noabc;
  dfflibmap -liberty cmos.lib;
  abc -D 25000 -liberty cmos.lib;
  clean;
  stat -liberty cmos.lib"
```

Measured CMOS5L fit on the official `8x4` floorplan (`1,208,172.67 um^2` total row area):
- 8 SRAM macros + `10 um` halos: `478,671.20 um^2` (`729,501.48 um^2` remaining stdcell row area).
- Synthesized logic + `2,993` DFFs (`25 ns` target): `306,924.51 um^2` (`42.07%` occupancy of remaining rows; `130,776.38 um^2` headroom below `60%` target occupancy).

## 4. Building Tiny Tapeout GDS (IHP CMOS5L)

The CI workflow [`.github/workflows/talos3-gds.yaml`](.github/workflows/talos3-gds.yaml) runs the Talos 3 test suite, builds the `ihp-sg13cmos5l` GDS via `TinyTapeout/tt-gds-action@ttihp27a`, and runs Tiny Tapeout Precheck.

To build locally with LibreLane / `tt-support-tools`:

1. Stage the Talos 3 config and single-layer `Metal4` PDN script:
   ```sh
   cp config/talos3/config.json src/config.json
   cp config/talos3/pdn.tcl src/pdn.tcl
   ```
2. Run `./tt/tt_tool.py --create-user-config --pdk ihp-sg13cmos5l` followed by `./tt/tt_tool.py --harden --pdk ihp-sg13cmos5l` from the repository root.
   - `config/talos3/config.json` enables `TALOS3_IHP_SRAM`, loads `RM_IHPSG13_*` views from `pdk_dir::libs.ref/sg13cmos5l_sram/`, places all 8 SRAM macros with `10 um` halos (`config` at `x=896.64`, `membrane` at `x=343.68`, `y=26.46, 124.74, 223.02, 321.30`), and injects `Project.ExtendPowerStripes` (`librelane_plugin_sram_pdn.py` + `odb_stripes.py`) after `OpenROAD.GeneratePDN` to extend full-height `Metal4` `VPWR`/`VGND` stripes over the SRAM power columns.

## 5. Post-Silicon Programming & Operation

### Pin Assignment (`info.yaml`)

| Pin | Function |
|---|---|
| `ui[2:0]` | Host SPI (`ui[0]=host_sck`, `ui[1]=host_mosi`, `ui[2]=host_cs_n`) |
| `ui[7:3]` | Programmable I/O inputs `io_in[4:0]` (`ui[3]=uart_rx / spi_miso`) |
| `uo[2:0]` | Control outputs (`uo[0]=host_miso`, `uo[1]=irq`, `uo[2]=busy`) |
| `uo[7:3]` | Programmable I/O outputs `io_out[4:0]` (`uo[3]=uart_tx / spi_cs_n`, `uo[4]=spi_sck`, `uo[5]=spi_mosi`) |
| `uio[5:0]` | External SQI SRAM (`uio[0]=ram_sck`, `uio[1]=ram_io0`, `uio[2]=ram_io1`, `uio[3]=ram_cs_n`, `uio[4]=ram_io2`, `uio[5]=ram_io3`) |
| `uio[7:6]` | Open-drain / bidirectional I/O (`uio[6]=i2c_scl`, `uio[7]=i2c_sda`) |

### Host SPI Protocol & Key Registers

Host SPI transactions are 16-bit big-endian transfers: byte 0 `[7]=rw (1=write, 0=read), [6:0]=addr`, byte 1 `data`.

- `0x00` (`CTRL` write / `STATUS` read):
  - Write `0x01`: load 2,640-byte image from SQI SRAM at `ram_addr` (`0x10..0x12`, valid base `0..128432`).
  - Write `0x02`: trigger single manual neuromorphic step (`model_ready` must be 1).
  - Write `0x04`: acknowledge IRQs and clear latched protocol error (`proto_err`).
  - Write `0x08`: start autonomous I/O protocol (`proto_start`).
  - Write `0x10`: commit `direct_cfg` (`0x14..0x1B`), `direct_mem` (`0x1C..0x1D`), and `direct_neuron` (`0x1E`) directly into SRAM (`model_ready <= 1`, auto-increments `direct_neuron`).
  - Write `0x20`: reset I/O engine (`io_reset`).
  - Write `0x40`: clear `model_ready` and reset I/O engine before loading a new program.
- `0x04` (`last_row`): last active row index per 64-neuron bank (`0..63`; step latency = `last_row + 10` cycles).
- `0x05` (`io_status`), `0x06` (`rx_data`), `0x07` (`tx_data`), `0x0F` (`tx_hold` 1-byte preload for continuous TX/I2C).
- `0x0D` / `0x0E` (`xbar_addr` / `xbar_data`): read/write the 64 programmable cross-bank import taps (`0..63`, auto-increments on write).
- `0x10..0x13` (`ram_addr[16:0]`, `ram_upload`): write bytes directly into external 128 KiB SQI SRAM (`23LC1024`-compatible).
- `0x20..0x2F` (`io_cfg[0..15]`): timer periods (`t0_period`, `t0_phase`, `t1_period`), output slot routing, open-drain mask, input samplers, and edge detectors.
- `0x40..0x5F`: 256-bit `spikes` bitmap (`32 x 8-bit` little-endian readback).

### Generating Protocol Images

Use `software/talos3/demos.py` to generate any of the built-in 2,640-byte binary images (`2048B` neuron configs + `512B` membranes + `64B` cross-bank table + `16B` I/O config):

```python
from software.talos3.demos import (
    build_uart_rx_demo,
    build_uart_tx_demo,
    build_spi_master_demo,
    build_i2c_controller_demo,
)

prog = build_uart_rx_demo(bit_cycles=100)
image = prog.encode_image()  # 2,640 bytes ready for SQI upload (0x10..0x13) + CTRL=0x01
```
