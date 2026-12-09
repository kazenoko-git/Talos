# Talos 2B Carrier & SQI Daughterboard (`hardware/talos2b-carrier/`)

Custom **4-layer KiCad 9 carrier PCB** (`125 × 80 mm`) pairing a **Tiny Tapeout IHP SG13G2 breakout mezzanine card** (`breakout-ihp-qfn`, `50 × 50 mm`, dual Hirose DF12 headers) with an on-board **RP2350A** host MCU and **23LC1024-I/SN** 128 KiB SQI SRAM.

> **Verification status:** KiCad / `kicad-cli` is not installed in the build environment. All KiCad 9 S-expressions (`.kicad_sch`, `.kicad_pcb`), net connectivity (BFS across all segments/vias/rings), `In1.Cu`/`In2.Cu` zone-polygon containment, same-layer clearances, and via-to-via spacings are verified programmatically by [`build_carrier.py`](scripts/build_carrier.py). Open `talos2b-carrier.kicad_pcb` in **KiCad 9+** to inspect planes/teardrops, run interactive DRC, and plot manufacturing Gerbers before ordering.

---

## 1. Board Architecture & 4-Layer Stackup

- **Board outline:** `125.0 × 80.0 mm` (`x = 40..165 mm`, `y = 40..120 mm`), `2 mm` chamfered corners, four `3.2 mm` M3 NPTH mounting holes (`MH1..MH4`).
- **Thickness / finish:** `1.56 mm` FR-4, 4-layer JLCPCB stackup (`JLC04161H-7628` compatible), `0.15 mm` signal / `0.20 mm` routed power traces, `0.45 mm` pad / `0.25 mm` drill vias.
- **Layer map:**
  - `F.Cu` (L1, signal): Components, fine-pitch pad escapes (`U_RP2350A`, `J_CARRIER`, `J_USB`), horizontal-biased routes, USB D+ bridge.
  - `In1.Cu` (L2, power): Solid `GND` plane (`(40.4, 40.4)` to `(164.6, 119.6)`).
  - `In2.Cu` (L3, mixed): `+3V3` base plane (`priority 0`) with non-overlapping split power islands:
    - `+3V3_SRAM` (`priority 2`): feeds `U_SRAM`, `C_SRAM_4U7`, `C_SRAM_100N`, SQI pull-ups, `J_LA_SQI:7`, and `J_I_SRAM:2`.
    - `+3V3_ASIC` (`priority 2`): feeds `J_CARRIER` (`L1`, `R8`, `R10`), `C_ASIC_3V3`, and `J_I_ASIC_3V3:2`.
    - `+5V_ASIC` (`priority 3`): feeds `J_CARRIER` (`R2`, `R4`) and `J_I_ASIC_5V:2`.
  - `B.Cu` (L4, signal): Vertical-biased routes, USB D- bridge, and internal `+1V1` (`DVDD`) perimeter ring around `U_RP2350A` thermal vias.
- **`+1V1` & `+5V_VBUS`:** Explicitly routed as copper tracks (`0.20 mm`) so every terminal across the board is BFS-verified connected without extra plane splits.

---

## 2. RP2350A (`U_RP2350A`) GPIO & Peripheral Map

`U_RP2350A` (QFN-60, `3.3 V` I/O, `1.1 V` core buck via `L_SMPS` `3.3 µH`, `12 MHz` crystal `Y_XTAL`, `W25Q128JVSIQ` QSPI flash) maps directly to Talos 2B (`src/talos2b_project.v`, `config/talos2b/info.yaml`):

| RP2350A Pin | GPIO / Function | Carrier Net | Talos 2B / Board Connection |
| --- | --- | --- | --- |
| `2, 3` | `GPIO0, GPIO1` (`UART0`) | `UART0_TX`, `UART0_RX` | `J_UART` debug header |
| `4, 5, 7` | `GPIO2, GPIO3, GPIO4` | `CTRL_ENA`, `CTRL_SEL_INC`, `CTRL_SEL_RST_N` | TT multiplexer control (`R_ENA_PD` 10 kΩ keeps `ena=0` at boot) |
| `8, 9` | `GPIO5, GPIO6` | `ASIC_IRQ`, `ASIC_BUSY` | `uo[1]`, `uo[2]` + `J_EXP:7..8` + `BSS138` LEDs (`D_IRQ`, `D_BUSY`) |
| `10, 12..15` | `GPIO7..GPIO11` | `UI_IN3..UI_IN7` | `ui[3..7]` spare ASIC inputs |
| `16, 17, 19, 32, 34` | `GPIO12, 13, 15, 20, 22` | `UO_OUT3..UO_OUT7` | `uo[3..7]` spare ASIC outputs |
| `18` | `GPIO14` | `PROJECT_RST_N` | `~{project_rst}` + `R_PRST_PD` 10 kΩ + `J_EXP:10` |
| `27` | `GPIO16` (`SPI0 RX`) | `HOST_MISO` | `uo[0]` + `J_EXP:6` |
| `28` | `GPIO17` (`SPI0 CSn`) | `HOST_CS_N` | `ui[2]` + `J_EXP:5` |
| `29` | `GPIO18` (`SPI0 SCK`) | `HOST_SCK` | `ui[0]` + `J_EXP:3` |
| `31` | `GPIO19` (`SPI0 TX`) | `HOST_MOSI` | `ui[1]` + `J_EXP:4` |
| `33` | `GPIO21` (`CLOCK_GPOUT0`) | `RP_CLK_RAW` → `33 Ω` `R_CLK` → `PROJECT_CLK` | `project_clk` (target up to `62.5 MHz`) + `J_EXP:9` |
| `35, 36` | `GPIO23, GPIO24` | `UIO6, UIO7` | Spare ASIC `uio[6..7]` |
| `37` | `GPIO25` | `USR_LED_DRV` | Amber status LED `D_USR` |
| `40..43` | `GPIO26..GPIO29` | `EXP_ADC0..EXP_ADC3` | `J_EXP:11..14` |
| `24, 25, 26` | `SWCLK, SWDIO, RUN` | `SWCLK`, `SWDIO`, `RP_RUN` | `J_SWD` (`SWCLK/GND/SWDIO`), `SW_RST` button |
| `51, 52` | `USB_DM, USB_DP` | `USB_DM/DP` → `27 Ω` → `USB_DM/DP_CONN` | `J_USB` (`TYPE-C-31-M-12`) |

---

## 3. Carrier Socket (`J_CARRIER`) & 23LC1024 SQI SRAM (`U_SRAM`)

`J_CARRIER` (`TT_HRS_CARRIER_REVC`) combines:
- **60-pin:** Hirose `DF12NB(5.0)-60DP-0.5V(51)` (`L1..L60`)
- **50-pin:** Hirose `DF12NB(5.0)-50DP-0.5V(51)` (`R1..R50`)

Wiring to `U_SRAM` (`23LC1024-I/SN`, `SOIC-8` 150 mil, `2.5–5.5 V`, powered from `+3V3_SRAM` matching the `3.3 V` I/O domain of IHP SG13G2):

| `J_CARRIER` Pin | ASIC Signal | `U_SRAM` Pin (`23LC1024`) | Startup Conditioning / Probe |
| --- | --- | --- | --- |
| `L5` | `uio[0]` (`RAM_SCK`) | Pin 6 (`SCK`) | `10 kΩ` `R_RAM_SCK_PD` to `GND` + `TP_RAM_SCK` + `J_LA_SQI:1` |
| `L7` | `uio[1]` (`RAM_IO0`) | Pin 5 (`SI / SIO0`) | `TP_RAM_IO0` + `J_LA_SQI:3` |
| `L9` | `uio[2]` (`RAM_IO1`) | Pin 2 (`SO / SIO1`) | `TP_RAM_IO1` + `J_LA_SQI:4` |
| `L13` | `uio[3]` (`RAM_CS_N`) | Pin 1 (`CS#`) | `10 kΩ` `R_RAM_CS_PU` to `+3V3_SRAM` + `TP_RAM_CS` + `J_LA_SQI:2` |
| `L15` | `uio[4]` (`RAM_IO2`) | Pin 3 (`SIO2`) | `10 kΩ` `R_RAM_IO2_PU` to `+3V3_SRAM` + `TP_RAM_IO2` + `J_LA_SQI:5` |
| `L17` | `uio[5]` (`RAM_IO3`) | Pin 7 (`HOLD# / SIO3`) | `10 kΩ` `R_RAM_IO3_PU` to `+3V3_SRAM` (**resistor-only, not hard-tied**) + `TP_RAM_IO3` + `J_LA_SQI:6` |

---

## 4. Headers, Jumpers, Buttons, & Status LEDs

- **Current-sense shunts (`2.54 mm` 1×2 headers — install jumper for normal operation, insert ammeter/shunt for power measurement):**
  - `J_I_SRAM`: `+3V3` ↔ `+3V3_SRAM`
  - `J_I_ASIC_3V3`: `+3V3` ↔ `+3V3_ASIC` (`J_CARRIER: L1, R8, R10`)
  - `J_I_ASIC_5V`: `+5V_VBUS` ↔ `+5V_ASIC` (`J_CARRIER: R2, R4`)
- **Logic analyzer & expansion:**
  - `J_LA_SQI` (2×4): `RAM_SCK`, `RAM_CS_N`, `RAM_IO0..3`, `+3V3_SRAM`, `GND` + 6 × `1.2 mm` SMD pads (`TP_RAM_*`).
  - `J_EXP` (2×8): `+3V3`, `+5V_VBUS`, `HOST_SCK/MOSI/CS_N/MISO`, `ASIC_IRQ/BUSY`, `PROJECT_CLK/RST_N`, `EXP_ADC0..3`, `GND`.
  - `J_SWD` (1×3): `SWCLK / GND / SWDIO`.
  - `J_UART` (1×3): `UART0_TX / UART0_RX / GND`.
- **Buttons & LEDs:**
  - `SW_BOOT` (`BOOTSEL`, `1 kΩ` to `QSPI_SS`) and `SW_RST` (`RUN`).
  - `D_PWR` (green `+3V3`), `D_USR` (amber `GPIO25`), `D_IRQ` (blue `uo[1]` via `Q_IRQ` `BSS138` gate — zero ASIC pin load), `D_BUSY` (red `uo[2]` via `Q_BUSY` `BSS138`).

---

## 5. Regenerating, Inspecting, and Fabricating

### Regenerate project files & run automated verification

```sh
python3 hardware/talos2b-carrier/scripts/build_carrier.py
```

Scripts under [`scripts/`](scripts/):
- [`carrier_design.py`](scripts/carrier_design.py) — authoritative netlist, pinout, and component coordinates
- [`carrier_footprints.py`](scripts/carrier_footprints.py) — KiCad 9 footprint builders (`TT_HRS_CARRIER_REVC`, `RP2350A_QFN60_Vias`, USB-C, SOIC-8, passives)
- [`carrier_schematic.py`](scripts/carrier_schematic.py) — multi-block hierarchical-style flat KiCad 9 schematic generator
- [`carrier_pcb.py`](scripts/carrier_pcb.py) — 4-layer zone definitions, grid A* router, BOM (`bom.csv`), CPL (`cpl.csv`)
- [`build_carrier.py`](scripts/build_carrier.py) — builds `.kicad_pro`, `.kicad_dru`, `.kicad_sch`, `.kicad_pcb`, `bom.csv`, `cpl.csv` and runs `verify_routing`

### Gerber export & JLCPCB order settings

1. Open `hardware/talos2b-carrier/talos2b-carrier.kicad_pcb` in **KiCad 9+**.
2. Press **`B`** to refill copper zones (`In1.Cu` and `In2.Cu`) and run **Inspect → Design Rules Checker**.
3. Export Gerbers (`File → Fabrication Outputs → Gerbers`, plot `F.Cu`, `In1.Cu`, `In2.Cu`, `B.Cu`, `F.Paste`, `B.Paste`, `F.Silkscreen`, `B.Silkscreen`, `F.Mask`, `B.Mask`, `Edge.Cuts`) and Excellon drill files, then zip for JLCPCB.
4. Order **4-layer PCB** (`1.6 mm` thickness, `1 oz` outer / `0.5 oz` inner, `JLC04161H-7628` stackup, min trace/space `0.09 mm / 3.5 mil`, min via `0.45 mm / 0.25 mm` drill). Upload [`bom.csv`](bom.csv) and [`cpl.csv`](cpl.csv) for SMT assembly (keep `J_CARRIER` / pin headers hand-soldered or verify DF12 orientation before assembly).

---

## 6. Bring-Up Checklist

1. **Power & LDO check (no mezzanine seated):** Install jumpers on `J_I_SRAM`, `J_I_ASIC_3V3`, and `J_I_ASIC_5V`. Plug USB-C (`J_USB`) and verify `+5V_VBUS`, `+3V3` (`D_PWR` lit), `+1V1`, `+3V3_SRAM`, `+3V3_ASIC`, and `+5V_ASIC`.
2. **RP2350A enumeration:** Hold `SW_BOOT` while pressing `SW_RST` (or plugging USB-C); confirm RP2350A `RP2350` UF2 mass-storage boot over USB or connect via `J_SWD`. Confirm `R_ENA_PD` holds `CTRL_ENA` low (`0 V`) and `R_PRST_PD` holds `PROJECT_RST_N` low (`0 V`) at reset.
3. **Seat `breakout-ihp-qfn` card:** Power off USB-C, seat the Tiny Tapeout IHP QFN breakout board into `J_CARRIER`, then power back on.
4. **Power ordering & mux selection:** Ensure `J_I_SRAM` is closed so `U_SRAM` (`23LC1024`) is powered **before** firmware releases `PROJECT_RST_N` high. Pulse `CTRL_SEL_RST_N` / `CTRL_SEL_INC` to select the Talos 2B shuttle slot, drive `CTRL_ENA = 1`, start `PROJECT_CLK` (`GPIO21`, begin at `10–20 MHz` and step up toward `62.5 MHz`), and release `PROJECT_RST_N = 1`.
5. **Host SPI verification:** Run Mode 0 on `SPI0` (`GPIO16..19`) with `SCK <= core_clock / 16` (`>= 8` core clocks per SCK half-period). Upload an SNN-0x21 model image (`0x10..0x13`), load (`0x00 <- 0x01`), step (`0x00 <- 0x02`), and monitor `D_IRQ`, `D_BUSY`, and `J_LA_SQI`.
