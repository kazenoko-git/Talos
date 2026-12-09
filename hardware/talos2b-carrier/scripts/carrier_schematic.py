"""KiCad 9 schematic generator (.kicad_sch) with embedded symbols."""

from kicad_sexpr import stable_uuid
from carrier_design import ComponentSpec


def _pin_def(num: str, name: str, x: float, y: float, angle: float, length: float = 2.54, ptype: str = "passive") -> str:
    return (
        f'\t\t\t\t(pin {ptype} line (at {x:.2f} {y:.2f} {angle:.0f}) (length {length:.2f})\n'
        f'\t\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t\t\t(number "{num}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t\t)'
    )


def _sym_header(lib_id: str, ref_prefix: str, body: str, power: bool = False) -> str:
    pwr_tag = "\n\t\t\t(power)" if power else ""
    in_bom = "no" if power else "yes"
    on_board = "no" if power else "yes"
    return (
        f'\t\t(symbol "{lib_id}"{pwr_tag} (pin_names (offset 1.016)) (exclude_from_sim no)\n'
        f'\t\t\t(in_bom {in_bom}) (on_board {on_board})\n'
        f'\t\t\t(property "Reference" "{ref_prefix}" (at 0 2.54 0) (effects (font (size 1.27 1.27))))\n'
        f'\t\t\t(property "Value" "{lib_id.split(":")[-1]}" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))\n'
        f'\t\t\t(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'\t\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'{body}\n'
        f'\t\t)'
    )


def _rect_sym(lib_id: str, ref_prefix: str, left_pins: list[tuple[str, str]], right_pins: list[tuple[str, str]], half_w: float = 10.16) -> str:
    rows = max(len(left_pins), len(right_pins), 1)
    half_h = (rows * 2.54) / 2.0 + 1.27
    top_y = ((rows - 1) * 2.54) / 2.0
    lines = [
        f'\t\t\t(symbol "{lib_id}_0_1"',
        f'\t\t\t\t(rectangle (start {-half_w:.2f} {half_h:.2f}) (end {half_w:.2f} {-half_h:.2f}) '
        f'(stroke (width 0.254) (type default)) (fill (type background)))',
        '\t\t\t)',
        f'\t\t\t(symbol "{lib_id}_1_1"',
    ]
    for idx, (pnum, pname) in enumerate(left_pins):
        py = top_y - idx * 2.54
        lines.append(_pin_def(pnum, pname, -half_w - 2.54, py, 0))
    for idx, (pnum, pname) in enumerate(right_pins):
        py = top_y - idx * 2.54
        lines.append(_pin_def(pnum, pname, half_w + 2.54, py, 180))
    lines.append("\t\t\t)")
    return _sym_header(lib_id, ref_prefix, "\n".join(lines))


def _passive_2pin(lib_id: str, ref_prefix: str, w: float = 1.016, h: float = 2.54) -> str:
    body = (
        f'\t\t\t(symbol "{lib_id}_0_1"\n'
        f'\t\t\t\t(rectangle (start {-w:.3f} {h:.3f}) (end {w:.3f} {-h:.3f}) '
        f'(stroke (width 0.254) (type default)) (fill (type none)))\n'
        f'\t\t\t)\n'
        f'\t\t\t(symbol "{lib_id}_1_1"\n'
        f'{_pin_def("1", "~", 0, 3.81, 270, 1.27)}\n'
        f'{_pin_def("2", "~", 0, -3.81, 90, 1.27)}\n'
        f'\t\t\t)'
    )
    return _sym_header(lib_id, ref_prefix, body)


def _build_lib_symbols() -> str:
    rp_left = [(str(i), f"P{i}") for i in range(1, 31)]
    rp_right = [(str(i), f"P{i}") for i in range(31, 62)]
    carrier_left = [(f"L{i}", f"L{i}") for i in range(1, 61) if i in {1,3,5,7,8,9,11,13,15,16,17,19,21,23,24,27,31,32,33,35,37,39,40,41,43,45,47,48,49,51,53,55,56,57,59}]
    carrier_right = [(f"R{i}", f"R{i}") for i in range(1, 51) if i in {1,2,3,4,5,6,7,8,9,10,11,12,13,15,17,19,20,21,28,33,38,41,43,44,45,46,47,48}]
    usb_left = [("A1","GND"),("A12","GND"),("B1","GND"),("B12","GND"),("A4","VBUS"),("A9","VBUS"),("B4","VBUS"),("B9","VBUS"),("S1","SHIELD")]
    usb_right = [("A5","CC1"),("B5","CC2"),("A6","D+"),("B6","D+"),("A7","D-"),("B7","D-")]

    syms = [
        _rect_sym("Talos:RP2350A", "U", rp_left, rp_right, half_w=12.70),
        _rect_sym("Talos:TT_CARRIER", "J", carrier_left, carrier_right, half_w=12.70),
        _rect_sym("Talos:23LC1024", "U", [("1","CS#"),("2","SIO1"),("3","SIO2"),("4","VSS")], [("8","VCC"),("7","SIO3"),("6","SCK"),("5","SIO0")], half_w=8.89),
        _rect_sym("Talos:W25Q128", "U", [("1","CS#"),("2","DO"),("3","WP#"),("4","GND")], [("8","VCC"),("7","HOLD#"),("6","CLK"),("5","DI")], half_w=8.89),
        _rect_sym("Talos:NCP1117", "U", [("3","VIN"),("1","GND")], [("2","VOUT"),("4","TAB")], half_w=7.62),
        _rect_sym("Talos:USB_C", "J", usb_left, usb_right, half_w=10.16),
        _rect_sym("Talos:BSS138", "Q", [("1","G"),("2","S")], [("3","D")], half_w=5.08),
        _rect_sym("Talos:XTAL4", "Y", [("1","X1"),("2","GND")], [("3","X2"),("4","GND")], half_w=6.35),
        _rect_sym("Talos:SW4", "SW", [("1","A1"),("2","A2")], [("3","B1"),("4","B2")], half_w=5.08),
        _passive_2pin("Talos:R", "R"),
        _passive_2pin("Talos:C", "C"),
        _passive_2pin("Talos:L", "L"),
        _passive_2pin("Talos:LED", "D"),
        _rect_sym("Talos:CONN_1x2", "J", [], [("1","1"),("2","2")], half_w=3.81),
        _rect_sym("Talos:CONN_1x3", "J", [], [("1","1"),("2","2"),("3","3")], half_w=3.81),
        _rect_sym("Talos:CONN_2x4", "J", [("1","1"),("3","3"),("5","5"),("7","7")], [("2","2"),("4","4"),("6","6"),("8","8")], half_w=5.08),
        _rect_sym("Talos:CONN_2x8", "J", [(str(i),str(i)) for i in range(1,16,2)], [(str(i),str(i)) for i in range(2,17,2)], half_w=5.08),
        _rect_sym("Talos:TP", "TP", [], [("1","1")], half_w=2.54),
        _rect_sym("Talos:MH", "MH", [], [], half_w=2.54),
    ]
    return "\n".join(syms)


# Pin anchor offsets in symbol coordinates (y inverted in eeschema symbol space).
def _pin_offsets(lib_id: str) -> dict[str, tuple[float, float, float]]:
    if lib_id == "Talos:RP2350A":
        lp = [(str(i), f"P{i}") for i in range(1, 31)]
        rp = [(str(i), f"P{i}") for i in range(31, 62)]
        return _rect_pin_offsets(lp, rp, 12.70)
    if lib_id == "Talos:TT_CARRIER":
        lp = [(f"L{i}", f"L{i}") for i in range(1, 61) if i in {1,3,5,7,8,9,11,13,15,16,17,19,21,23,24,27,31,32,33,35,37,39,40,41,43,45,47,48,49,51,53,55,56,57,59}]
        rp = [(f"R{i}", f"R{i}") for i in range(1, 51) if i in {1,2,3,4,5,6,7,8,9,10,11,12,13,15,17,19,20,21,28,33,38,41,43,44,45,46,47,48}]
        return _rect_pin_offsets(lp, rp, 12.70)
    if lib_id == "Talos:23LC1024":
        return _rect_pin_offsets([("1",""),("2",""),("3",""),("4","")], [("8",""),("7",""),("6",""),("5","")], 8.89)
    if lib_id == "Talos:W25Q128":
        return _rect_pin_offsets([("1",""),("2",""),("3",""),("4","")], [("8",""),("7",""),("6",""),("5","")], 8.89)
    if lib_id == "Talos:NCP1117":
        return _rect_pin_offsets([("3",""),("1","")], [("2",""),("4","")], 7.62)
    if lib_id == "Talos:USB_C":
        return _rect_pin_offsets([("A1",""),("A12",""),("B1",""),("B12",""),("A4",""),("A9",""),("B4",""),("B9",""),("S1","")], [("A5",""),("B5",""),("A6",""),("B6",""),("A7",""),("B7","")], 10.16)
    if lib_id == "Talos:BSS138":
        return _rect_pin_offsets([("1",""),("2","")], [("3","")], 5.08)
    if lib_id == "Talos:XTAL4":
        return _rect_pin_offsets([("1",""),("2","")], [("3",""),("4","")], 6.35)
    if lib_id == "Talos:SW4":
        return _rect_pin_offsets([("1",""),("2","")], [("3",""),("4","")], 5.08)
    if lib_id in ("Talos:R", "Talos:C", "Talos:L", "Talos:LED"):
        return {"1": (0.0, -3.81, 90.0), "2": (0.0, 3.81, 270.0)}
    if lib_id == "Talos:CONN_1x2":
        return _rect_pin_offsets([], [("1",""),("2","")], 3.81)
    if lib_id == "Talos:CONN_1x3":
        return _rect_pin_offsets([], [("1",""),("2",""),("3","")], 3.81)
    if lib_id == "Talos:CONN_2x4":
        return _rect_pin_offsets([("1",""),("3",""),("5",""),("7","")], [("2",""),("4",""),("6",""),("8","")], 5.08)
    if lib_id == "Talos:CONN_2x8":
        return _rect_pin_offsets([(str(i),"") for i in range(1,16,2)], [(str(i),"") for i in range(2,17,2)], 5.08)
    if lib_id == "Talos:TP":
        return _rect_pin_offsets([], [("1","")], 2.54)
    return {}


def _rect_pin_offsets(left_pins: list[tuple[str, str]], right_pins: list[tuple[str, str]], half_w: float) -> dict[str, tuple[float, float, float]]:
    rows = max(len(left_pins), len(right_pins), 1)
    top_y = ((rows - 1) * 2.54) / 2.0
    out: dict[str, tuple[float, float, float]] = {}
    for idx, (pnum, _) in enumerate(left_pins):
        # Eeschema sheet Y increases downward while symbol Y increases upward.
        out[pnum] = (-half_w - 2.54, -(top_y - idx * 2.54), 180.0)
    for idx, (pnum, _) in enumerate(right_pins):
        out[pnum] = (half_w + 2.54, -(top_y - idx * 2.54), 0.0)
    return out


def _lib_for_comp(comp: ComponentSpec) -> str:
    fp = comp.footprint
    mapping = {
        "Talos:RP2350A_QFN60_Vias": "Talos:RP2350A",
        "Talos:TT_HRS_CARRIER_REVC": "Talos:TT_CARRIER",
        "Talos:SOIC-8_3.9x4.9mm_P1.27mm": "Talos:23LC1024",
        "Talos:SOIC-8_5.3x5.3mm_P1.27mm": "Talos:W25Q128",
        "Talos:SOT-223-3_TabPin2": "Talos:NCP1117",
        "Talos:USB_C_Receptacle_HRO_TYPE-C-31-M-12": "Talos:USB_C",
        "Talos:SOT-23": "Talos:BSS138",
        "Talos:Crystal_SMD_3225-4Pin_3.2x2.5mm": "Talos:XTAL4",
        "Talos:SW_SPST_434133025816": "Talos:SW4",
        "Talos:L_0806_2016Metric": "Talos:L",
        "Talos:R_0402_1005Metric": "Talos:R",
        "Talos:C_0402_1005Metric": "Talos:C",
        "Talos:C_0603_1608Metric": "Talos:C",
        "Talos:C_0805_2012Metric": "Talos:C",
        "Talos:LED_0603_1608Metric": "Talos:LED",
        "Talos:PinHeader_1x02_P2.54mm_Vertical": "Talos:CONN_1x2",
        "Talos:PinHeader_1x03_P2.54mm_Vertical": "Talos:CONN_1x3",
        "Talos:PinHeader_2x04_P2.54mm_Vertical": "Talos:CONN_2x4",
        "Talos:PinHeader_2x08_P2.54mm_Vertical": "Talos:CONN_2x8",
        "Talos:TestPoint_Pad_D1.2mm": "Talos:TP",
        "Talos:MountingHole_3.2mm_M3": "Talos:MH",
    }
    return mapping[fp]


def _sch_placements(comps: list[ComponentSpec]) -> dict[str, tuple[float, float]]:
    """Assign clean, non-overlapping A2 sheet positions grouped into 4 blocks."""
    pos: dict[str, tuple[float, float]] = {
        "J_USB": (55.88, 66.04),
        "R_CC1": (83.82, 55.88),
        "R_CC2": (96.52, 55.88),
        "R_USB_DM": (83.82, 76.20),
        "R_USB_DP": (96.52, 76.20),
        "U_LDO": (60.96, 109.22),
        "C_VBUS": (45.72, 129.54),
        "C_3V3_LDO": (81.28, 129.54),
        "J_I_SRAM": (50.80, 154.94),
        "J_I_ASIC_3V3": (76.20, 154.94),
        "J_I_ASIC_5V": (101.60, 154.94),
        "U_RP2350A": (203.20, 137.16),
        "U_FLASH": (160.02, 236.22),
        "R_BOOT": (185.42, 236.22),
        "R_FLASH_CS_PU": (198.12, 236.22),
        "SW_BOOT": (215.90, 236.22),
        "SW_RST": (246.38, 236.22),
        "Y_XTAL": (160.02, 274.32),
        "R_XOUT": (185.42, 274.32),
        "C_X1": (198.12, 274.32),
        "C_X2": (210.82, 274.32),
        "L_SMPS": (236.22, 274.32),
        "R_AVDD": (248.92, 274.32),
        "C_VREG_VIN": (160.02, 307.34),
        "C_DVDD_BULK": (172.72, 307.34),
        "C_VREG_AVDD": (185.42, 307.34),
        "C_FLASH_100N": (198.12, 307.34),
        "J_SWD": (228.60, 307.34),
        "J_UART": (254.00, 307.34),
        "J_CARRIER": (355.60, 137.16),
        "R_CLK": (317.50, 236.22),
        "R_ENA_PD": (330.20, 236.22),
        "R_PRST_PD": (342.90, 236.22),
        "C_ASIC_3V3": (355.60, 236.22),
        "Q_IRQ": (317.50, 266.70),
        "D_IRQ": (342.90, 266.70),
        "R_LED_IRQ": (355.60, 266.70),
        "Q_BUSY": (317.50, 294.64),
        "D_BUSY": (342.90, 294.64),
        "R_LED_BUSY": (355.60, 294.64),
        "D_PWR": (375.92, 266.70),
        "R_LED_PWR": (388.62, 266.70),
        "D_USR": (375.92, 294.64),
        "R_LED_USR": (388.62, 294.64),
        "J_EXP": (368.30, 340.36),
        "U_SRAM": (482.60, 81.28),
        "R_RAM_CS_PU": (452.12, 114.30),
        "R_RAM_IO2_PU": (467.36, 114.30),
        "R_RAM_IO3_PU": (482.60, 114.30),
        "R_RAM_SCK_PD": (497.84, 114.30),
        "C_SRAM_4U7": (513.08, 114.30),
        "C_SRAM_100N": (525.78, 114.30),
        "J_LA_SQI": (482.60, 157.48),
    }
    rp_idx = 0
    tp_idx = 0
    mh_idx = 0
    for comp in comps:
        if comp.ref in pos:
            continue
        if comp.ref.startswith("C_RP_"):
            pos[comp.ref] = (157.48 + rp_idx * 12.70, 342.90)
            rp_idx += 1
        elif comp.ref.startswith("TP_"):
            pos[comp.ref] = (457.20 + (tp_idx % 3) * 25.40, 195.58 + (tp_idx // 3) * 15.24)
            tp_idx += 1
        elif comp.ref.startswith("MH"):
            pos[comp.ref] = (50.80 + mh_idx * 20.32, 342.90)
            mh_idx += 1
    return pos


def render_schematic(comps: list[ComponentSpec]) -> str:
    """Return a complete KiCad 9 schematic (.kicad_sch) string."""
    sch_uid = stable_uuid("schematic_root")
    pos = _sch_placements(comps)
    blocks: list[str] = [
        f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")\n\t(uuid "{sch_uid}")\n\t(paper "A2")',
        '\t(title_block\n\t\t(title "Talos 2B Carrier & SQI Daughterboard")\n\t\t(date "2026-12-10")\n\t\t(rev "1.0")\n\t\t(comment 1 "RP2350A + Tiny Tapeout IHP QFN Carrier + 23LC1024 SQI SRAM")\n\t)',
        f'\t(lib_symbols\n{_build_lib_symbols()}\n\t)',
    ]

    # Section title banners in schematic space.
    headers = [
        (35.56, 30.48, "1. POWER, USB-C & CURRENT SHUNTS"),
        (142.24, 30.48, "2. RP2350A HOST MCU, QSPI FLASH & SMPS"),
        (304.80, 30.48, "3. TINY TAPEOUT IHP CARRIER & STATUS"),
        (444.50, 30.48, "4. 23LC1024 SQI SRAM & PROBE HEADERS"),
    ]
    for hx, hy, txt in headers:
        blocks.append(
            f'\t(text "{txt}" (exclude_from_sim no) (at {hx:.2f} {hy:.2f} 0)\n'
            f'\t\t(effects (font (size 2.54 2.54) bold) (justify left))\n'
            f'\t\t(uuid "{stable_uuid(f"hdr:{txt}")}")\n\t)'
        )

    wires_and_labels: list[str] = []
    for comp in comps:
        lib_id = _lib_for_comp(comp)
        sx, sy = pos[comp.ref]
        dnp = "yes" if comp.dnp else "no"
        sym_uid = stable_uuid(f"sch_sym:{comp.ref}")
        pins_str = "\n".join(
            f'\t\t(pin "{pnum}" (uuid "{stable_uuid(f"sch_pin:{comp.ref}:{pnum}")}"))'
            for pnum in _pin_offsets(lib_id)
        )
        blocks.append(
            f'\t(symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1)\n'
            f'\t\t(exclude_from_sim no) (in_bom {"no" if comp.dnp else "yes"}) (on_board yes) (dnp {dnp})\n'
            f'\t\t(uuid "{sym_uid}")\n'
            f'\t\t(property "Reference" "{comp.ref}" (at {sx:.2f} {sy - 5.08:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'\t\t(property "Value" "{comp.value}" (at {sx:.2f} {sy + 5.08:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'\t\t(property "Footprint" "{comp.footprint}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'\t\t(property "MPN" "{comp.mpn}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'{pins_str}\n'
            f'\t\t(instances (project "talos2b-carrier" (path "/{sch_uid}" (reference "{comp.ref}") (unit 1))))\n'
            f'\t)'
        )

        # Attach clean wire stubs and net labels to every connected pin.
        poff = _pin_offsets(lib_id)
        for pnum, net in (comp.pins or {}).items():
            if not net or pnum not in poff:
                continue
            dx, dy, p_angle = poff[pnum]
            px, py = sx + dx, sy + dy
            stub = 3.81
            if p_angle == 180.0:
                ex, ey, lrot, just = px - stub, py, 0.0, "right"
            elif p_angle == 0.0:
                ex, ey, lrot, just = px + stub, py, 0.0, "left"
            elif p_angle == 90.0:
                ex, ey, lrot, just = px, py - stub, 90.0, "left"
            else:
                ex, ey, lrot, just = px, py + stub, 90.0, "right"
            wires_and_labels.append(
                f'\t(wire (pts (xy {px:.2f} {py:.2f}) (xy {ex:.2f} {ey:.2f}))\n'
                f'\t\t(stroke (width 0) (type default)) (uuid "{stable_uuid(f"w:{comp.ref}:{pnum}")}"))'
            )
            wires_and_labels.append(
                f'\t(global_label "{net}" (shape bidirectional) (at {ex:.2f} {ey:.2f} {lrot:.0f})\n'
                f'\t\t(effects (font (size 1.016 1.016)) (justify {just}))\n'
                f'\t\t(uuid "{stable_uuid(f"lbl:{comp.ref}:{pnum}")}")\n\t)'
            )

    blocks.extend(wires_and_labels)
    blocks.append(f'\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)')
    return "\n".join(blocks)
