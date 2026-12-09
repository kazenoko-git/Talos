"""KiCad 9 footprint generators verified against Tiny Tapeout and RP2350A specs."""

from kicad_sexpr import stable_uuid
from carrier_design import ComponentSpec


def _pad_net_str(net_map: dict[str, int], net_name: str | None) -> str:
    if not net_name:
        return ""
    nid = net_map[net_name]
    return f'(net {nid} "{net_name}") '


def _props_block(comp: ComponentSpec, ref_y: float = -2.2, val_y: float = 2.2) -> str:
    r_uid = stable_uuid(f"{comp.ref}:ref")
    v_uid = stable_uuid(f"{comp.ref}:val")
    dnp_str = "\n\t\t(attr dnp)" if comp.dnp else ""
    return (
        f'\t\t(property "Reference" "{comp.ref}"\n'
        f'\t\t\t(at 0 {ref_y:.3f} {comp.rot:.1f})\n'
        f'\t\t\t(layer "F.SilkS")\n'
        f'\t\t\t(uuid "{r_uid}")\n'
        f'\t\t\t(effects (font (size 0.8 0.8) (thickness 0.12)))\n'
        f'\t\t)\n'
        f'\t\t(property "Value" "{comp.value}"\n'
        f'\t\t\t(at 0 {val_y:.3f} {comp.rot:.1f})\n'
        f'\t\t\t(layer "F.Fab")\n'
        f'\t\t\t(hide yes)\n'
        f'\t\t\t(uuid "{v_uid}")\n'
        f'\t\t\t(effects (font (size 0.8 0.8) (thickness 0.12)))\n'
        f'\t\t){dnp_str}'
    )


def _fp_wrap(comp: ComponentSpec, body: str, ref_y: float = -2.2, val_y: float = 2.2) -> str:
    uid = stable_uuid(f"fp:{comp.ref}")
    rot_str = f" {comp.rot:.1f}" if comp.rot else ""
    return (
        f'\t(footprint "{comp.footprint}"\n'
        f'\t\t(layer "{comp.layer}")\n'
        f'\t\t(uuid "{uid}")\n'
        f'\t\t(at {comp.x:.4f} {comp.y:.4f}{rot_str})\n'
        f'{_props_block(comp, ref_y, val_y)}\n'
        f'{body}\n'
        f'\t)'
    )


def _rect(layer: str, x1: float, y1: float, x2: float, y2: float, width: float = 0.12, seed: str = "") -> str:
    return (
        f'\t\t(fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
        f'(stroke (width {width}) (type default)) (fill none) (layer "{layer}") '
        f'(uuid "{stable_uuid(seed)}"))'
    )


def _line(layer: str, x1: float, y1: float, x2: float, y2: float, width: float = 0.12, seed: str = "") -> str:
    return (
        f'\t\t(fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
        f'(stroke (width {width}) (type default)) (layer "{layer}") '
        f'(uuid "{stable_uuid(seed)}"))'
    )


def _two_pad_smd(comp: ComponentSpec, net_map: dict[str, int], pitch: float, sx: float, sy: float, cx: float, cy: float) -> str:
    pins = comp.pins or {}
    lines = []
    for idx, px in enumerate((-pitch / 2.0, pitch / 2.0), start=1):
        net = _pad_net_str(net_map, pins.get(str(idx)))
        uid = stable_uuid(f"{comp.ref}:p{idx}")
        lines.append(
            f'\t\t(pad "{idx}" smd roundrect (at {px:.3f} 0 {comp.rot:.1f}) '
            f'(size {sx:.3f} {sy:.3f}) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(roundrect_rratio 0.25) {net}(uuid "{uid}"))'
        )
    lines.append(_rect("F.SilkS", -cx + 0.1, -cy + 0.1, cx - 0.1, cy - 0.1, 0.1, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -cx, -cy, cx, cy, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-cy - 0.6, val_y=cy + 0.6)


def _fp_carrier(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    """Build TinyTapeout TT_HRS_CARRIER_REVC dual Hirose DF12 footprint."""
    pins = comp.pins or {}
    lines: list[str] = []

    # 60-pin DF12NB(5.0)-60DP-0.5V(51) centered at (0, 0).
    for n in range(1, 61):
        px = -1.8 if (n % 2 == 1) else 1.8
        py = -7.3 + 0.5 * ((n - 1) // 2)
        pname = f"L{n}"
        net = _pad_net_str(net_map, pins.get(pname))
        lines.append(
            f'\t\t(pad "{pname}" smd rect (at {px:.3f} {py:.3f} 270) '
            f'(size 0.300 1.600) (layers "F.Cu" "F.Mask" "F.Paste") {net}'
            f'(uuid "{stable_uuid(f"{comp.ref}:{pname}")}"))'
        )

    # 50-pin DF12NB(5.0)-50DP-0.5V(51) offset by (+38.0, +15.0) from 60-pin center.
    for n in range(1, 51):
        px = 36.2 if (n % 2 == 1) else 39.8
        py = 8.95 + 0.5 * ((n - 1) // 2)
        pname = f"R{n}"
        net = _pad_net_str(net_map, pins.get(pname))
        lines.append(
            f'\t\t(pad "{pname}" smd rect (at {px:.3f} {py:.3f} 270) '
            f'(size 0.300 1.600) (layers "F.Cu" "F.Mask" "F.Paste") {net}'
            f'(uuid "{stable_uuid(f"{comp.ref}:{pname}")}"))'
        )

    # Mechanical solder tabs matching DF12NB(5.0)-DP housings.
    tabs = [("S1", 0.0, -9.05), ("S2", 0.0, 8.95), ("S1", 38.0, 7.20), ("S2", 38.0, 22.70)]
    for idx, (tname, tx, ty) in enumerate(tabs):
        lines.append(
            f'\t\t(pad "{tname}" smd rect (at {tx:.3f} {ty:.3f} 270) '
            f'(size 0.800 1.800) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(uuid "{stable_uuid(f"{comp.ref}:tab{idx}")}"))'
        )

    # 50x50 mm breakout-ihp-qfn landing outline and keepout courtyard.
    lines.append(_rect("F.SilkS", -6.0, -22.0, 44.0, 28.0, 0.15, f"{comp.ref}:board_silk"))
    lines.append(_rect("F.CrtYd", -6.5, -22.5, 44.5, 28.5, 0.05, f"{comp.ref}:crtyd"))
    lines.append(_rect("F.Fab", -2.8, -9.8, 2.8, 9.7, 0.12, f"{comp.ref}:j2_fab"))
    lines.append(_rect("F.Fab", 35.2, 6.4, 40.8, 23.5, 0.12, f"{comp.ref}:j3_fab"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-23.5, val_y=29.5)


def _fp_rp2350a(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    """Build RP2350A QFN-60 (7x7 mm, 0.4 mm pitch, 3.4x3.4 mm EP + 9 thermal vias)."""
    pins = comp.pins or {}
    lines: list[str] = []
    for p in range(1, 61):
        if p <= 15:
            px, py, prot = -3.45, -2.8 + 0.4 * (p - 1), 0.0
        elif p <= 30:
            px, py, prot = -2.8 + 0.4 * (p - 16), 3.45, 90.0
        elif p <= 45:
            px, py, prot = 3.45, 2.8 - 0.4 * (p - 31), 180.0
        else:
            px, py, prot = 2.8 - 0.4 * (p - 46), -3.45, 270.0
        net = _pad_net_str(net_map, pins.get(str(p)))
        lines.append(
            f'\t\t(pad "{p}" smd rect (at {px:.3f} {py:.3f} {prot:.1f}) '
            f'(size 0.700 0.230) (layers "F.Cu" "F.Mask" "F.Paste") {net}'
            f'(uuid "{stable_uuid(f"{comp.ref}:p{p}")}"))'
        )

    ep_net = _pad_net_str(net_map, pins.get("61"))
    lines.append(
        f'\t\t(pad "61" smd rect (at 0 0) (size 3.400 3.400) '
        f'(layers "F.Cu" "F.Mask") {ep_net}(uuid "{stable_uuid(f"{comp.ref}:ep")}"))'
    )
    for vx in (-1.2, 0.0, 1.2):
        for vy in (-1.2, 0.0, 1.2):
            lines.append(
                f'\t\t(pad "61" thru_hole circle (at {vx:.2f} {vy:.2f}) '
                f'(size 0.600 0.600) (drill 0.250) (layers "*.Cu") '
                f'(remove_unused_layers no) {ep_net}(zone_connect 2) '
                f'(uuid "{stable_uuid(f"{comp.ref}:via_{vx}_{vy}")}"))'
            )
    # Four segmented solder paste windows on EP to prevent float during reflow.
    for sx in (-0.85, 0.85):
        for sy in (-0.85, 0.85):
            lines.append(
                f'\t\t(fp_rect (start {sx - 0.6:.3f} {sy - 0.6:.3f}) '
                f'(end {sx + 0.6:.3f} {sy + 0.6:.3f}) '
                f'(stroke (width 0) (type default)) (fill solid) (layer "F.Paste") '
                f'(uuid "{stable_uuid(f"{comp.ref}:paste_{sx}_{sy}")}"))'
            )
    lines.append(_rect("F.SilkS", -3.5, -3.5, 3.5, 3.5, 0.12, f"{comp.ref}:silk"))
    lines.append(_line("F.SilkS", -4.1, -3.6, -3.6, -4.1, 0.20, f"{comp.ref}:pin1"))
    lines.append(_rect("F.CrtYd", -4.1, -4.1, 4.1, 4.1, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-4.8, val_y=4.8)


def _fp_soic8(comp: ComponentSpec, net_map: dict[str, int], span_x: float, body_w: float) -> str:
    """Build SOIC-8 footprint (150mil 3.9mm or 208mil 5.3mm body)."""
    pins = comp.pins or {}
    lines: list[str] = []
    pad_w = 1.55 if span_x < 6.0 else 1.70
    for idx in range(1, 9):
        if idx <= 4:
            px = -span_x / 2.0
            py = -1.905 + 1.27 * (idx - 1)
        else:
            px = span_x / 2.0
            py = 1.905 - 1.27 * (idx - 5)
        net = _pad_net_str(net_map, pins.get(str(idx)))
        lines.append(
            f'\t\t(pad "{idx}" smd roundrect (at {px:.3f} {py:.3f} {comp.rot:.1f}) '
            f'(size {pad_w:.3f} 0.620) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(roundrect_rratio 0.25) {net}(uuid "{stable_uuid(f"{comp.ref}:p{idx}")}"))'
        )
    bw = body_w / 2.0
    lines.append(_rect("F.SilkS", -bw, -2.55, bw, 2.55, 0.12, f"{comp.ref}:silk"))
    lines.append(_line("F.SilkS", -bw - 0.5, -2.5, -bw - 0.5, -1.5, 0.2, f"{comp.ref}:p1mark"))
    lines.append(_rect("F.CrtYd", -span_x / 2.0 - 1.0, -2.85, span_x / 2.0 + 1.0, 2.85, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-3.6, val_y=3.6)


def _fp_usbc(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    """Build HRO TYPE-C-31-M-12 USB 2.0 receptacle."""
    pins = comp.pins or {}
    lines: list[str] = []
    for nx in (-2.89, 2.89):
        lines.append(
            f'\t\t(pad "" np_thru_hole circle (at {nx:.2f} -2.60) '
            f'(size 0.65 0.65) (drill 0.65) (layers "*.Cu" "*.Mask") '
            f'(uuid "{stable_uuid(f"{comp.ref}:npth_{nx}")}"))'
        )
    usbc_pads = [
        ("A1", -3.25, 0.60), ("A4", -2.45, 0.60), ("A5", -1.25, 0.30),
        ("A6", -0.25, 0.30), ("A7", 0.25, 0.30), ("A8", 1.25, 0.30),
        ("A9", 2.45, 0.60), ("A12", 3.25, 0.60),
        ("B1", 3.25, 0.60), ("B4", 2.45, 0.60), ("B5", 1.75, 0.30),
        ("B6", 0.75, 0.30), ("B7", -0.75, 0.30), ("B8", -1.75, 0.30),
        ("B9", -2.45, 0.60), ("B12", -3.25, 0.60),
    ]
    for pname, px, sx in usbc_pads:
        net = _pad_net_str(net_map, pins.get(pname))
        lines.append(
            f'\t\t(pad "{pname}" smd roundrect (at {px:.3f} -4.045) '
            f'(size {sx:.3f} 1.450) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(roundrect_rratio 0.25) {net}(uuid "{stable_uuid(f"{comp.ref}:{pname}")}"))'
        )
    shield_net = _pad_net_str(net_map, pins.get("S1"))
    shields = [(-4.32, -3.13, 2.1, 1.7), (-4.32, 1.05, 1.6, 1.2), (4.32, -3.13, 2.1, 1.7), (4.32, 1.05, 1.6, 1.2)]
    for idx, (sx, sy, ph, dh) in enumerate(shields):
        lines.append(
            f'\t\t(pad "S1" thru_hole oval (at {sx:.2f} {sy:.2f}) '
            f'(size 1.0 {ph:.2f}) (drill oval 0.6 {dh:.2f}) '
            f'(layers "*.Cu" "*.Mask" "F.Paste") (remove_unused_layers no) '
            f'{shield_net}(uuid "{stable_uuid(f"{comp.ref}:sh{idx}")}"))'
        )
    lines.append(_rect("F.SilkS", -4.7, -5.0, 4.7, 3.8, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -5.3, -5.3, 5.3, 4.2, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-6.0, val_y=5.0)


def _fp_sot223(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    pins = comp.pins or {}
    pads = [("1", -2.3, 3.15, 1.5, 2.0), ("2", 0.0, 3.15, 1.5, 2.0), ("3", 2.3, 3.15, 1.5, 2.0), ("4", 0.0, -3.15, 3.8, 2.0)]
    lines = []
    for p, px, py, sx, sy in pads:
        net = _pad_net_str(net_map, pins.get(p))
        lines.append(
            f'\t\t(pad "{p}" smd rect (at {px:.2f} {py:.2f}) '
            f'(size {sx:.2f} {sy:.2f}) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'{net}(uuid "{stable_uuid(f"{comp.ref}:p{p}")}"))'
        )
    lines.append(_rect("F.SilkS", -3.4, -1.8, 3.4, 1.8, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -3.7, -4.4, 3.7, 4.4, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-5.1, val_y=5.1)


def _fp_sot23(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    pins = comp.pins or {}
    pads = [("1", -0.95, 1.0, 0.6, 0.9), ("2", 0.95, 1.0, 0.6, 0.9), ("3", 0.0, -1.0, 0.6, 0.9)]
    lines = []
    for p, px, py, sx, sy in pads:
        net = _pad_net_str(net_map, pins.get(p))
        lines.append(
            f'\t\t(pad "{p}" smd roundrect (at {px:.2f} {py:.2f}) '
            f'(size {sx:.2f} {sy:.2f}) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'(roundrect_rratio 0.25) {net}(uuid "{stable_uuid(f"{comp.ref}:p{p}")}"))'
        )
    lines.append(_rect("F.SilkS", -1.5, -0.7, 1.5, 0.7, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -1.8, -1.7, 1.8, 1.7, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-2.4, val_y=2.4)


def _fp_xtal_3225(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    pins = comp.pins or {}
    pads = [("1", -1.1, 0.85), ("2", 1.1, 0.85), ("3", 1.1, -0.85), ("4", -1.1, -0.85)]
    lines = []
    for p, px, py in pads:
        net = _pad_net_str(net_map, pins.get(p))
        lines.append(
            f'\t\t(pad "{p}" smd rect (at {px:.2f} {py:.2f} {comp.rot:.1f}) '
            f'(size 1.40 1.20) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'{net}(uuid "{stable_uuid(f"{comp.ref}:p{p}")}"))'
        )
    lines.append(_rect("F.SilkS", -1.7, -1.35, 1.7, 1.35, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -2.1, -1.8, 2.1, 1.8, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-2.5, val_y=2.5)


def _fp_switch_4pin(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    pins = comp.pins or {}
    pads = [("1", -2.075, -1.075), ("2", 2.075, -1.075), ("3", -2.075, 1.075), ("4", 2.075, 1.075)]
    lines = []
    for p, px, py in pads:
        net = _pad_net_str(net_map, pins.get(p))
        lines.append(
            f'\t\t(pad "{p}" smd rect (at {px:.3f} {py:.3f} {comp.rot:.1f}) '
            f'(size 1.050 0.650) (layers "F.Cu" "F.Mask" "F.Paste") '
            f'{net}(uuid "{stable_uuid(f"{comp.ref}:p{p}")}"))'
        )
    lines.append(_rect("F.SilkS", -1.9, -1.4, 1.9, 1.4, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -2.9, -1.8, 2.9, 1.8, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-2.5, val_y=2.5)


def _fp_pinheader(comp: ComponentSpec, net_map: dict[str, int], cols: int, rows: int) -> str:
    pins = comp.pins or {}
    lines = []
    pin_idx = 1
    for r in range(rows):
        for c in range(cols):
            px = c * 2.54
            py = r * 2.54
            shape = "rect" if pin_idx == 1 else "circle"
            net = _pad_net_str(net_map, pins.get(str(pin_idx)))
            lines.append(
                f'\t\t(pad "{pin_idx}" thru_hole {shape} (at {px:.2f} {py:.2f} {comp.rot:.1f}) '
                f'(size 1.70 1.70) (drill 1.00) (layers "*.Cu" "*.Mask") '
                f'{net}(uuid "{stable_uuid(f"{comp.ref}:p{pin_idx}")}"))'
            )
            pin_idx += 1
    lines.append(_rect("F.SilkS", -1.35, -1.35, (cols - 1) * 2.54 + 1.35, (rows - 1) * 2.54 + 1.35, 0.12, f"{comp.ref}:silk"))
    lines.append(_rect("F.CrtYd", -1.8, -1.8, (cols - 1) * 2.54 + 1.8, (rows - 1) * 2.54 + 1.8, 0.05, f"{comp.ref}:crtyd"))
    return _fp_wrap(comp, "\n".join(lines), ref_y=-2.4, val_y=(rows - 1) * 2.54 + 2.4)


def _fp_testpoint(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    net = _pad_net_str(net_map, (comp.pins or {}).get("1"))
    lines = [
        f'\t\t(pad "1" smd circle (at 0 0) (size 1.20 1.20) '
        f'(layers "F.Cu" "F.Mask") {net}(uuid "{stable_uuid(f"{comp.ref}:p1")}"))',
        _rect("F.CrtYd", -0.8, -0.8, 0.8, 0.8, 0.05, f"{comp.ref}:crtyd"),
    ]
    return _fp_wrap(comp, "\n".join(lines), ref_y=-1.2, val_y=1.2)


def _fp_mounting_hole(comp: ComponentSpec) -> str:
    lines = [
        f'\t\t(pad "" np_thru_hole circle (at 0 0) (size 3.20 3.20) '
        f'(drill 3.20) (layers "*.Cu" "*.Mask") (uuid "{stable_uuid(f"{comp.ref}:npth")}"))',
        _rect("F.CrtYd", -3.0, -3.0, 3.0, 3.0, 0.05, f"{comp.ref}:crtyd"),
    ]
    return _fp_wrap(comp, "\n".join(lines), ref_y=-3.5, val_y=3.5)


def render_footprint(comp: ComponentSpec, net_map: dict[str, int]) -> str:
    """Dispatch footprint S-expression builder by footprint identifier."""
    fp = comp.footprint
    if fp == "Talos:TT_HRS_CARRIER_REVC":
        return _fp_carrier(comp, net_map)
    if fp == "Talos:RP2350A_QFN60_Vias":
        return _fp_rp2350a(comp, net_map)
    if fp == "Talos:SOIC-8_3.9x4.9mm_P1.27mm":
        return _fp_soic8(comp, net_map, span_x=5.40, body_w=3.90)
    if fp == "Talos:SOIC-8_5.3x5.3mm_P1.27mm":
        return _fp_soic8(comp, net_map, span_x=7.20, body_w=5.30)
    if fp == "Talos:USB_C_Receptacle_HRO_TYPE-C-31-M-12":
        return _fp_usbc(comp, net_map)
    if fp == "Talos:SOT-223-3_TabPin2":
        return _fp_sot223(comp, net_map)
    if fp == "Talos:SOT-23":
        return _fp_sot23(comp, net_map)
    if fp == "Talos:Crystal_SMD_3225-4Pin_3.2x2.5mm":
        return _fp_xtal_3225(comp, net_map)
    if fp == "Talos:L_0806_2016Metric":
        return _two_pad_smd(comp, net_map, pitch=1.40, sx=0.70, sy=1.70, cx=1.35, cy=1.10)
    if fp == "Talos:R_0402_1005Metric" or fp == "Talos:C_0402_1005Metric":
        return _two_pad_smd(comp, net_map, pitch=0.95, sx=0.55, sy=0.60, cx=1.00, cy=0.55)
    if fp == "Talos:C_0603_1608Metric" or fp == "Talos:LED_0603_1608Metric":
        return _two_pad_smd(comp, net_map, pitch=1.60, sx=0.85, sy=0.95, cx=1.50, cy=0.80)
    if fp == "Talos:C_0805_2012Metric":
        return _two_pad_smd(comp, net_map, pitch=2.00, sx=1.00, sy=1.35, cx=1.85, cy=1.05)
    if fp == "Talos:SW_SPST_434133025816":
        return _fp_switch_4pin(comp, net_map)
    if fp == "Talos:PinHeader_1x02_P2.54mm_Vertical":
        return _fp_pinheader(comp, net_map, cols=1, rows=2)
    if fp == "Talos:PinHeader_1x03_P2.54mm_Vertical":
        return _fp_pinheader(comp, net_map, cols=1, rows=3)
    if fp == "Talos:PinHeader_2x04_P2.54mm_Vertical":
        return _fp_pinheader(comp, net_map, cols=2, rows=4)
    if fp == "Talos:PinHeader_2x08_P2.54mm_Vertical":
        return _fp_pinheader(comp, net_map, cols=2, rows=8)
    if fp == "Talos:TestPoint_Pad_D1.2mm":
        return _fp_testpoint(comp, net_map)
    if fp == "Talos:MountingHole_3.2mm_M3":
        return _fp_mounting_hole(comp)
    raise ValueError(f"Unsupported footprint: {fp}")
