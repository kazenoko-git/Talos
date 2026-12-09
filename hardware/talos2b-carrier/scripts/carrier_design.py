"""Authoritative netlist, pinout, and component manifest for Talos 2B carrier."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ComponentSpec:
    ref: str
    value: str
    footprint: str
    mpn: str
    description: str
    x: float
    y: float
    rot: float
    layer: str = "F.Cu"
    dnp: bool = False
    pins: dict[str, str] | None = None


# RP2350A QFN-60 pin-to-net assignment verified against RP2350 Datasheet Table 3
# and Talos 2B wrapper (src/talos2b_project.v, config/talos2b/info.yaml).
RP2350A_PINS: dict[str, str] = {
    "1": "+3V3",
    "2": "UART0_TX",        # GPIO0
    "3": "UART0_RX",        # GPIO1
    "4": "CTRL_ENA",        # GPIO2
    "5": "CTRL_SEL_INC",    # GPIO3
    "6": "+1V1",            # DVDD
    "7": "CTRL_SEL_RST_N",  # GPIO4
    "8": "ASIC_IRQ",        # GPIO5 <- uo_out[1]
    "9": "ASIC_BUSY",       # GPIO6 <- uo_out[2]
    "10": "UI_IN3",         # GPIO7
    "11": "+3V3",           # IOVDD
    "12": "UI_IN4",         # GPIO8
    "13": "UI_IN5",         # GPIO9
    "14": "UI_IN6",         # GPIO10
    "15": "UI_IN7",         # GPIO11
    "16": "UO_OUT3",        # GPIO12
    "17": "UO_OUT4",        # GPIO13
    "18": "PROJECT_RST_N",  # GPIO14 -> ~{project_rst}
    "19": "UO_OUT5",        # GPIO15
    "20": "+3V3",           # IOVDD
    "21": "XIN",
    "22": "XOUT",
    "23": "+1V1",           # DVDD
    "24": "SWCLK",
    "25": "SWDIO",
    "26": "RP_RUN",
    "27": "HOST_MISO",      # GPIO16 (SPI0 RX)  <- uo_out[0]
    "28": "HOST_CS_N",      # GPIO17 (SPI0 CSn) -> ui_in[2]
    "29": "HOST_SCK",       # GPIO18 (SPI0 SCK) -> ui_in[0]
    "30": "+3V3",           # IOVDD
    "31": "HOST_MOSI",      # GPIO19 (SPI0 TX)  -> ui_in[1]
    "32": "UO_OUT6",        # GPIO20
    "33": "RP_CLK_RAW",     # GPIO21 (CLOCK_GPOUT0) -> 33R -> PROJECT_CLK
    "34": "UO_OUT7",        # GPIO22
    "35": "UIO6",           # GPIO23
    "36": "UIO7",           # GPIO24
    "37": "USR_LED_DRV",    # GPIO25
    "38": "+3V3",           # IOVDD
    "39": "+1V1",           # DVDD
    "40": "EXP_ADC0",       # GPIO26
    "41": "EXP_ADC1",       # GPIO27
    "42": "EXP_ADC2",       # GPIO28
    "43": "EXP_ADC3",       # GPIO29
    "44": "+3V3",           # ADC_AVDD
    "45": "+3V3",           # IOVDD
    "46": "VREG_AVDD",
    "47": "GND",            # VREG_PGND
    "48": "VREG_LX",
    "49": "+3V3",           # VREG_VIN
    "50": "+1V1",           # VREG_FB
    "51": "USB_DM",
    "52": "USB_DP",
    "53": "+3V3",           # USB_OTP_VDD
    "54": "+3V3",           # QSPI_IOVDD
    "55": "QSPI_SD3",
    "56": "QSPI_SCLK",
    "57": "QSPI_SD0",
    "58": "QSPI_SD2",
    "59": "QSPI_SD1",
    "60": "QSPI_SS",
    "61": "GND",            # Exposed ground pad + thermal vias
}


# Tiny Tapeout TT_HRS_CARRIER_REVC socket mapping verified against
# TinyTapeout/breakout-pcb/breakout-ihp-qfn.xml (J2/J3) and tt-demo-pcb (J5).
CARRIER_PINS: dict[str, str] = {
    "L1": "+3V3_ASIC",
    "L3": "GND",
    "L5": "RAM_SCK",        # uio[0]
    "L7": "RAM_IO0",        # uio[1]
    "L8": "GND",
    "L9": "RAM_IO1",        # uio[2]
    "L11": "GND",
    "L13": "RAM_CS_N",      # uio[3]
    "L15": "RAM_IO2",       # uio[4]
    "L16": "GND",
    "L17": "RAM_IO3",       # uio[5]
    "L19": "GND",
    "L21": "UIO6",          # uio[6]
    "L23": "UIO7",          # uio[7]
    "L24": "GND",
    "L27": "GND",
    "L31": "HOST_SCK",      # ui_in[0]
    "L32": "GND",
    "L33": "HOST_MOSI",     # ui_in[1]
    "L35": "GND",
    "L37": "HOST_CS_N",     # ui_in[2]
    "L39": "UI_IN3",        # ui_in[3]
    "L40": "GND",
    "L41": "UI_IN4",        # ui_in[4]
    "L43": "GND",
    "L45": "UI_IN5",        # ui_in[5]
    "L47": "UI_IN6",        # ui_in[6]
    "L48": "GND",
    "L49": "UI_IN7",        # ui_in[7]
    "L51": "GND",
    "L53": "PROJECT_RST_N", # ~{project_rst}
    "L55": "GND",
    "L56": "GND",
    "L57": "PROJECT_CLK",   # project_clk
    "L59": "GND",
    "R1": "GND",
    "R2": "+5V_ASIC",
    "R3": "UO_OUT7",        # uo_out[7]
    "R4": "+5V_ASIC",
    "R5": "UO_OUT6",        # uo_out[6]
    "R6": "GND",
    "R7": "UO_OUT5",        # uo_out[5]
    "R8": "+3V3_ASIC",
    "R9": "UO_OUT4",        # uo_out[4]
    "R10": "+3V3_ASIC",
    "R11": "GND",
    "R12": "GND",
    "R13": "UO_OUT3",       # uo_out[3]
    "R15": "ASIC_BUSY",     # uo_out[2]
    "R17": "ASIC_IRQ",      # uo_out[1]
    "R19": "HOST_MISO",     # uo_out[0]
    "R20": "GND",
    "R21": "GND",
    "R28": "GND",
    "R33": "GND",
    "R38": "GND",
    "R41": "GND",
    "R43": "CTRL_SEL_RST_N",
    "R44": "GND",
    "R45": "GND",
    "R46": "CTRL_ENA",
    "R47": "CTRL_SEL_INC",
    "R48": "GND",
}


def build_components() -> list[ComponentSpec]:
    """Return full board component list with coordinates (125x80 mm board, origin 40,40)."""
    comps: list[ComponentSpec] = [
        # --- Primary ICs and Carrier Socket ---
        ComponentSpec(
            "J_CARRIER", "TT_HRS_CARRIER_REVC", "Talos:TT_HRS_CARRIER_REVC",
            "DF12NB(5.0)-60DP-0.5V(51) + DF12NB(5.0)-50DP-0.5V(51)",
            "Tiny Tapeout IHP QFN breakout mezzanine socket",
            88.0, 72.0, 0.0, pins=CARRIER_PINS,
        ),
        ComponentSpec(
            "U_RP2350A", "RP2350A", "Talos:RP2350A_QFN60_Vias",
            "RP2350A", "Dual Cortex-M33/Hazard3 host MCU (QFN-60)",
            148.0, 76.0, 0.0, pins=RP2350A_PINS,
        ),
        ComponentSpec(
            "U_SRAM", "23LC1024-I/SN", "Talos:SOIC-8_3.9x4.9mm_P1.27mm",
            "23LC1024-I/SN", "1-Mbit 20 MHz SQI SRAM (2.5-5.5V)",
            71.0, 68.0, 0.0, pins={
                "1": "RAM_CS_N", "2": "RAM_IO1", "3": "RAM_IO2", "4": "GND",
                "5": "RAM_IO0", "6": "RAM_SCK", "7": "RAM_IO3", "8": "+3V3_SRAM",
            },
        ),
        ComponentSpec(
            "U_FLASH", "W25Q128JVSIQ", "Talos:SOIC-8_5.3x5.3mm_P1.27mm",
            "W25Q128JVSIQ", "128-Mbit QSPI NOR Flash for RP2350A",
            141.0, 58.0, 90.0, pins={
                "1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND",
                "5": "QSPI_SD0", "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "+3V3",
            },
        ),
        ComponentSpec(
            "U_LDO", "NCP1117ST33T3G", "Talos:SOT-223-3_TabPin2",
            "NCP1117ST33T3G", "3.3V 1A low-dropout regulator",
            148.0, 103.5, 0.0, pins={
                "1": "GND", "2": "+3V3", "3": "+5V_VBUS", "4": "+3V3",
            },
        ),
        ComponentSpec(
            "J_USB", "USB_C_Receptacle_USB2.0", "Talos:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
            "TYPE-C-31-M-12", "USB Type-C 2.0 receptacle (bottom edge)",
            148.0, 116.2, 0.0, pins={
                "A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND",
                "A4": "+5V_VBUS", "A9": "+5V_VBUS", "B4": "+5V_VBUS", "B9": "+5V_VBUS",
                "A5": "USB_CC1", "B5": "USB_CC2",
                "A6": "USB_DP_CONN", "B6": "USB_DP_CONN",
                "A7": "USB_DM_CONN", "B7": "USB_DM_CONN",
                "S1": "GND",
            },
        ),
        # --- RP2350A SMPS & Clocking ---
        ComponentSpec(
            "L_SMPS", "3.3uH", "Talos:L_0806_2016Metric",
            "AOTA-B201610S3R3-101-T", "RP2350A core buck inductor (keep orientation)",
            149.3, 66.8, 0.0, pins={"1": "+1V1", "2": "VREG_LX"},
        ),
        ComponentSpec(
            "Y_XTAL", "12MHz", "Talos:Crystal_SMD_3225-4Pin_3.2x2.5mm",
            "ABM8-272-T3", "12 MHz 10 pF crystal for RP2350A",
            137.5, 90.0, 90.0, pins={
                "1": "XIN", "2": "GND", "3": "XOUT_XTAL", "4": "GND",
            },
        ),
        ComponentSpec(
            "R_XOUT", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "Crystal drive damping resistor",
            141.5, 89.0, 0.0, pins={"1": "XOUT", "2": "XOUT_XTAL"},
        ),
        ComponentSpec(
            "C_X1", "15pF", "Talos:C_0402_1005Metric",
            "04025A150JAT2A", "Crystal load cap XIN",
            137.5, 86.0, 90.0, pins={"1": "XIN", "2": "GND"},
        ),
        ComponentSpec(
            "C_X2", "15pF", "Talos:C_0402_1005Metric",
            "04025A150JAT2A", "Crystal load cap XOUT",
            137.5, 94.0, 90.0, pins={"1": "XOUT_XTAL", "2": "GND"},
        ),
        ComponentSpec(
            "R_AVDD", "33R", "Talos:R_0402_1005Metric",
            "RC0402FR-0733RL", "VREG_AVDD RC filter resistor",
            154.8, 68.0, 90.0, pins={"1": "+3V3", "2": "VREG_AVDD"},
        ),
        # --- RP2350A USB, Flash, & Buttons ---
        ComponentSpec(
            "R_CC1", "5.1k", "Talos:R_0402_1005Metric",
            "RC0402FR-075K1L", "USB-C CC1 sink pull-down",
            143.5, 111.0, 90.0, pins={"1": "USB_CC1", "2": "GND"},
        ),
        ComponentSpec(
            "R_CC2", "5.1k", "Talos:R_0402_1005Metric",
            "RC0402FR-075K1L", "USB-C CC2 sink pull-down",
            152.5, 111.0, 90.0, pins={"1": "USB_CC2", "2": "GND"},
        ),
        ComponentSpec(
            "R_USB_DM", "27R", "Talos:R_0402_1005Metric",
            "RC0402FR-0727RL", "USB D- series termination",
            146.8, 96.0, 90.0, pins={"1": "USB_DM", "2": "USB_DM_CONN"},
        ),
        ComponentSpec(
            "R_USB_DP", "27R", "Talos:R_0402_1005Metric",
            "RC0402FR-0727RL", "USB D+ series termination",
            149.2, 96.0, 90.0, pins={"1": "USB_DP", "2": "USB_DP_CONN"},
        ),
        ComponentSpec(
            "R_BOOT", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "BOOTSEL series isolation resistor",
            147.0, 56.5, 0.0, pins={"1": "QSPI_SS", "2": "USB_BOOT_BTN"},
        ),
        ComponentSpec(
            "R_FLASH_CS_PU", "10k", "Talos:R_0402_1005Metric",
            "DNF", "Optional QSPI_SS pull-up (DNF for W25Q128JVSIQ)",
            147.0, 54.0, 0.0, dnp=True, pins={"1": "+3V3", "2": "QSPI_SS"},
        ),
        ComponentSpec(
            "SW_BOOT", "BOOTSEL", "Talos:SW_SPST_434133025816",
            "434133025816", "RP2350A BOOTSEL button",
            161.2, 58.0, 90.0, pins={"1": "GND", "2": "GND", "3": "USB_BOOT_BTN", "4": "USB_BOOT_BTN"},
        ),
        ComponentSpec(
            "SW_RST", "RUN_RST", "Talos:SW_SPST_434133025816",
            "434133025816", "RP2350A RUN reset button",
            161.2, 66.5, 90.0, pins={"1": "GND", "2": "GND", "3": "RP_RUN", "4": "RP_RUN"},
        ),
        # --- Clock & Reset Conditioning for TT ASIC ---
        ComponentSpec(
            "R_CLK", "33R", "Talos:R_0402_1005Metric",
            "RC0402FR-0733RL", "Series damping on ASIC project_clk",
            133.5, 71.5, 0.0, pins={"1": "RP_CLK_RAW", "2": "PROJECT_CLK"},
        ),
        ComponentSpec(
            "R_ENA_PD", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "Keep ctrl_ena low during RP2350A boot",
            133.5, 67.5, 0.0, pins={"1": "CTRL_ENA", "2": "GND"},
        ),
        ComponentSpec(
            "R_PRST_PD", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "Hold ASIC in reset until firmware enables it",
            133.5, 75.5, 0.0, pins={"1": "PROJECT_RST_N", "2": "GND"},
        ),
        # --- 23LC1024 SQI SRAM Pull-Ups / Pull-Downs ---
        ComponentSpec(
            "R_RAM_CS_PU", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "Deselect 23LC1024 when ASIC ena=0",
            76.0, 63.0, 0.0, pins={"1": "+3V3_SRAM", "2": "RAM_CS_N"},
        ),
        ComponentSpec(
            "R_RAM_IO2_PU", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "Prevent floating SIO2 in SPI startup",
            76.0, 65.0, 0.0, pins={"1": "+3V3_SRAM", "2": "RAM_IO2"},
        ),
        ComponentSpec(
            "R_RAM_IO3_PU", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "HOLD#/SIO3 startup pull-up (not hard tied)",
            76.0, 67.0, 0.0, pins={"1": "+3V3_SRAM", "2": "RAM_IO3"},
        ),
        ComponentSpec(
            "R_RAM_SCK_PD", "10k", "Talos:R_0402_1005Metric",
            "RC0402FR-0710KL", "Keep SRAM SCK idle-low when ena=0",
            76.0, 69.0, 0.0, pins={"1": "RAM_SCK", "2": "GND"},
        ),
        # --- Status LEDs (Buffered MOSFET Drivers on irq & busy) ---
        ComponentSpec(
            "Q_IRQ", "BSS138", "Talos:SOT-23",
            "BSS138", "Zero-load buffer for ASIC irq LED",
            104.0, 46.8, 0.0, pins={"1": "ASIC_IRQ", "2": "GND", "3": "LED_IRQ_K"},
        ),
        ComponentSpec(
            "Q_BUSY", "BSS138", "Talos:SOT-23",
            "BSS138", "Zero-load buffer for ASIC busy LED",
            116.0, 46.8, 0.0, pins={"1": "ASIC_BUSY", "2": "GND", "3": "LED_BUSY_K"},
        ),
        ComponentSpec(
            "D_PWR", "LED_GREEN_3V3", "Talos:LED_0603_1608Metric",
            "APT1608CGCK", "3.3V power indicator LED",
            86.0, 44.0, 0.0, pins={"1": "LED_PWR_K", "2": "+3V3"},
        ),
        ComponentSpec(
            "R_LED_PWR", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "3.3V LED ballast",
            86.0, 46.5, 90.0, pins={"1": "LED_PWR_K", "2": "GND"},
        ),
        ComponentSpec(
            "D_USR", "LED_AMBER_GP25", "Talos:LED_0603_1608Metric",
            "APT1608YC", "RP2350A GPIO25 status LED",
            94.0, 44.0, 0.0, pins={"1": "LED_USR_K", "2": "USR_LED_DRV"},
        ),
        ComponentSpec(
            "R_LED_USR", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "GPIO25 LED ballast",
            94.0, 46.5, 90.0, pins={"1": "LED_USR_K", "2": "GND"},
        ),
        ComponentSpec(
            "D_IRQ", "LED_BLUE_IRQ", "Talos:LED_0603_1608Metric",
            "APT1608QBC/D", "ASIC irq (uo[1]) LED",
            104.0, 44.0, 0.0, pins={"1": "LED_IRQ_K", "2": "LED_IRQ_A"},
        ),
        ComponentSpec(
            "R_LED_IRQ", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "IRQ LED ballast",
            108.0, 44.0, 0.0, pins={"1": "+3V3", "2": "LED_IRQ_A"},
        ),
        ComponentSpec(
            "D_BUSY", "LED_RED_BUSY", "Talos:LED_0603_1608Metric",
            "APT1608EC", "ASIC busy (uo[2]) LED",
            116.0, 44.0, 0.0, pins={"1": "LED_BUSY_K", "2": "LED_BUSY_A"},
        ),
        ComponentSpec(
            "R_LED_BUSY", "1k", "Talos:R_0402_1005Metric",
            "RC0402FR-071KL", "BUSY LED ballast",
            120.0, 44.0, 0.0, pins={"1": "+3V3", "2": "LED_BUSY_A"},
        ),
        # --- Power, Current-Sense, Logic Analyzer, & Debug Headers ---
        ComponentSpec(
            "J_I_SRAM", "CONN_01x02_ISRAM", "Talos:PinHeader_1x02_P2.54mm_Vertical",
            "61300211121", "Current-sense shunt for +3V3_SRAM",
            58.0, 48.0, 0.0, pins={"1": "+3V3", "2": "+3V3_SRAM"},
        ),
        ComponentSpec(
            "J_I_ASIC_3V3", "CONN_01x02_IASIC3V3", "Talos:PinHeader_1x02_P2.54mm_Vertical",
            "61300211121", "Current-sense shunt for +3V3_ASIC",
            66.0, 48.0, 0.0, pins={"1": "+3V3", "2": "+3V3_ASIC"},
        ),
        ComponentSpec(
            "J_I_ASIC_5V", "CONN_01x02_IASIC5V", "Talos:PinHeader_1x02_P2.54mm_Vertical",
            "61300211121", "Current-sense shunt for +5V_ASIC",
            74.0, 48.0, 0.0, pins={"1": "+5V_VBUS", "2": "+5V_ASIC"},
        ),
        ComponentSpec(
            "J_LA_SQI", "CONN_02x04_LA_SQI", "Talos:PinHeader_2x04_P2.54mm_Vertical",
            "61300821121", "SQI SRAM logic analyzer probe header",
            48.5, 68.0, 0.0, pins={
                "1": "RAM_SCK", "2": "RAM_CS_N",
                "3": "RAM_IO0", "4": "RAM_IO1",
                "5": "RAM_IO2", "6": "RAM_IO3",
                "7": "+3V3_SRAM", "8": "GND",
            },
        ),
        ComponentSpec(
            "J_EXP", "CONN_02x08_EXP", "Talos:PinHeader_2x08_P2.54mm_Vertical",
            "61301621121", "Host SPI, ADC0..3, and ASIC expansion header",
            58.0, 108.0, 90.0, pins={
                "1": "+3V3", "2": "+5V_VBUS",
                "3": "HOST_SCK", "4": "HOST_MOSI",
                "5": "HOST_CS_N", "6": "HOST_MISO",
                "7": "ASIC_IRQ", "8": "ASIC_BUSY",
                "9": "PROJECT_CLK", "10": "PROJECT_RST_N",
                "11": "EXP_ADC0", "12": "EXP_ADC1",
                "13": "EXP_ADC2", "14": "EXP_ADC3",
                "15": "GND", "16": "GND",
            },
        ),
        ComponentSpec(
            "J_SWD", "CONN_01x03_SWD", "Talos:PinHeader_1x03_P2.54mm_Vertical",
            "61300311121", "RP2350A SWD debug header (SWCLK/GND/SWDIO)",
            134.0, 102.0, 90.0, pins={"1": "SWCLK", "2": "GND", "3": "SWDIO"},
        ),
        ComponentSpec(
            "J_UART", "CONN_01x03_UART", "Talos:PinHeader_1x03_P2.54mm_Vertical",
            "61300311121", "RP2350A UART0 header (TX/RX/GND)",
            151.0, 46.0, 90.0, pins={"1": "UART0_TX", "2": "UART0_RX", "3": "GND"},
        ),
    ]

    # --- LDO, SMPS, and SRAM Bulk Capacitors ---
    bulk_caps = [
        ("C_VBUS", "10uF", "Talos:C_0805_2012Metric", "GRM21BR61C106KE15L", 143.0, 103.5, 90.0, "+5V_VBUS"),
        ("C_3V3_LDO", "10uF", "Talos:C_0805_2012Metric", "GRM21BR61C106KE15L", 153.0, 103.5, 90.0, "+3V3"),
        ("C_VREG_VIN", "4.7uF", "Talos:C_0402_1005Metric", "GRM155R60J475ME47D", 146.5, 64.5, 0.0, "+3V3"),
        ("C_DVDD_BULK", "4.7uF", "Talos:C_0402_1005Metric", "GRM155R60J475ME47D", 149.1, 63.8, 0.0, "+1V1"),
        ("C_VREG_AVDD", "4.7uF", "Talos:C_0402_1005Metric", "GRM155R60J475ME47D", 154.8, 64.5, 0.0, "VREG_AVDD"),
        ("C_SRAM_4U7", "4.7uF", "Talos:C_0603_1608Metric", "GRM188R61A475KE15D", 66.0, 62.5, 0.0, "+3V3_SRAM"),
        ("C_SRAM_100N", "100nF", "Talos:C_0402_1005Metric", "GRM155R71C104KA88D", 66.0, 64.5, 0.0, "+3V3_SRAM"),
        ("C_FLASH_100N", "100nF", "Talos:C_0402_1005Metric", "GRM155R71C104KA88D", 141.0, 52.5, 0.0, "+3V3"),
        ("C_ASIC_3V3", "10uF", "Talos:C_0805_2012Metric", "GRM21BR61C106KE15L", 82.0, 61.5, 0.0, "+3V3_ASIC"),
    ]
    for ref, val, fp, mpn, x, y, rot, net in bulk_caps:
        comps.append(ComponentSpec(ref, val, fp, mpn, f"Decoupling on {net}", x, y, rot, pins={"1": net, "2": "GND"}))

    # --- Per-Pin 100 nF RP2350A Decoupling (9 caps per RP2350A hardware guide) ---
    rp_decoupling = [
        ("C_RP_IO1", 138.8, 70.0, 180.0, "+3V3"),
        ("C_RP_IO2", 138.8, 72.5, 180.0, "+3V3"),
        ("C_RP_IO3", 144.6, 86.5, 90.0, "+3V3"),
        ("C_RP_IO4", 157.4, 82.2, 0.0, "+3V3"),
        ("C_RP_IO5", 157.4, 77.2, 0.0, "+3V3"),
        ("C_RP_IO6", 157.4, 71.8, 0.0, "+3V3"),
        ("C_RP_QSPI_USB", 142.5, 66.8, 90.0, "+3V3"),
        ("C_RP_DVDD1", 138.8, 75.0, 180.0, "+1V1"),
        ("C_RP_DVDD2", 157.4, 79.6, 0.0, "+1V1"),
    ]
    for ref, x, y, rot, net in rp_decoupling:
        comps.append(ComponentSpec(
            ref, "100nF", "Talos:C_0402_1005Metric", "GRM155R71C104KA88D",
            f"Local RP2350A {net} bypass", x, y, rot, pins={"1": net, "2": "GND"},
        ))

    # --- Labeled Test Points on all 6 SQI SRAM lines ---
    sqi_tps = [
        ("TP_RAM_SCK", "RAM_SCK", 79.0, 64.0),
        ("TP_RAM_IO0", "RAM_IO0", 79.0, 66.0),
        ("TP_RAM_IO1", "RAM_IO1", 79.0, 68.0),
        ("TP_RAM_CS", "RAM_CS_N", 79.0, 70.0),
        ("TP_RAM_IO2", "RAM_IO2", 79.0, 72.0),
        ("TP_RAM_IO3", "RAM_IO3", 79.0, 74.0),
    ]
    for ref, net, x, y in sqi_tps:
        comps.append(ComponentSpec(
            ref, net, "Talos:TestPoint_Pad_D1.2mm", "TP_SMD_1.2MM",
            f"SQI probe pad {net}", x, y, 0.0, dnp=True, pins={"1": net},
        ))

    # --- M3 Mounting Holes ---
    for idx, (x, y) in enumerate([(44.0, 44.0), (161.0, 44.0), (44.0, 116.0), (161.0, 116.0)], start=1):
        comps.append(ComponentSpec(
            f"MH{idx}", "M3_NPTH", "Talos:MountingHole_3.2mm_M3", "NPTH_M3",
            "M3 mounting hole", x, y, 0.0, dnp=True, pins={},
        ))

    return comps


def collect_nets(comps: list[ComponentSpec]) -> list[str]:
    """Return sorted deterministic list of all non-empty net names."""
    seen: set[str] = set()
    for comp in comps:
        for net in (comp.pins or {}).values():
            if net:
                seen.add(net)
    return sorted(seen)
