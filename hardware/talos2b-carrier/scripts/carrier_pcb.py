"""KiCad 9 4-layer PCB generator, grid A* router, and BOM/CPL exporter."""

import csv
import heapq
import math
from pathlib import Path
from kicad_sexpr import stable_uuid, net_declarations
from carrier_design import ComponentSpec
from carrier_footprints import render_footprint

GRID = 0.20
X_MIN, X_MAX = 40.0, 165.0
Y_MIN, Y_MAX = 40.0, 120.0
NX = int(round((X_MAX - X_MIN) / GRID)) + 1
NY = int(round((Y_MAX - Y_MIN) / GRID)) + 1

# Internal power planes: In1.Cu = GND, In2.Cu = +3V3 base + split SRAM/ASIC islands.
# +1V1 and +5V_VBUS are explicitly routed so every pad is verifiably connected.
PLANE_NETS = {"GND", "+3V3", "+3V3_SRAM", "+3V3_ASIC", "+5V_ASIC"}

ZONES_SPEC = [
    ("GND", "In1.Cu", 0, [(40.4, 40.4), (164.6, 40.4), (164.6, 119.6), (40.4, 119.6)]),
    ("+3V3", "In2.Cu", 0, [(40.4, 40.4), (164.6, 40.4), (164.6, 119.6), (40.4, 119.6)]),
    ("+3V3_SRAM", "In2.Cu", 2, [
        (55.5, 49.6), (60.5, 49.6), (60.5, 60.0), (77.5, 60.0),
        (77.5, 69.5), (52.0, 69.5), (52.0, 78.0), (44.0, 78.0),
        (44.0, 60.0), (55.5, 60.0),
    ]),
    ("+3V3_ASIC", "In2.Cu", 2, [
        (63.5, 49.6), (68.5, 49.6), (68.5, 58.0), (131.5, 58.0),
        (131.5, 85.0), (79.5, 85.0), (79.5, 58.0), (63.5, 58.0),
    ]),
    ("+5V_ASIC", "In2.Cu", 3, [
        (71.5, 49.6), (132.5, 49.6), (132.5, 81.9), (126.5, 81.9),
        (126.5, 54.0), (71.5, 54.0),
    ]),
]


def _to_grid(x: float, y: float) -> tuple[int, int]:
    gx = max(1, min(NX - 2, int(round((x - X_MIN) / GRID))))
    gy = max(1, min(NY - 2, int(round((y - Y_MIN) / GRID))))
    return gx, gy


def _to_mm(gx: int, gy: int) -> tuple[float, float]:
    return round(X_MIN + gx * GRID, 4), round(Y_MIN + gy * GRID, 4)


def _pad_specs_local(comp: ComponentSpec) -> list[tuple[str, float, float, float, float, bool]]:
    """Return (pad_name, lx, ly, sx, sy, is_thru) in component-local coords."""
    fp = comp.footprint
    out: list[tuple[str, float, float, float, float, bool]] = []
    if fp == "Talos:TT_HRS_CARRIER_REVC":
        for n in range(1, 61):
            px = -1.8 if (n % 2 == 1) else 1.8
            py = -7.3 + 0.5 * ((n - 1) // 2)
            out.append((f"L{n}", px, py, 1.60, 0.30, False))
        for n in range(1, 51):
            px = 36.2 if (n % 2 == 1) else 39.8
            py = 8.95 + 0.5 * ((n - 1) // 2)
            out.append((f"R{n}", px, py, 1.60, 0.30, False))
        return out
    if fp == "Talos:RP2350A_QFN60_Vias":
        for p in range(1, 61):
            if p <= 15:
                out.append((str(p), -3.45, -2.8 + 0.4 * (p - 1), 0.70, 0.23, False))
            elif p <= 30:
                out.append((str(p), -2.8 + 0.4 * (p - 16), 3.45, 0.23, 0.70, False))
            elif p <= 45:
                out.append((str(p), 3.45, 2.8 - 0.4 * (p - 31), 0.70, 0.23, False))
            else:
                out.append((str(p), 2.8 - 0.4 * (p - 46), -3.45, 0.23, 0.70, False))
        out.append(("61", 0.0, 0.0, 3.40, 3.40, False))
        for vx in (-1.2, 0.0, 1.2):
            for vy in (-1.2, 0.0, 1.2):
                out.append(("61", vx, vy, 0.60, 0.60, True))
        return out
    if fp in ("Talos:SOIC-8_3.9x4.9mm_P1.27mm", "Talos:SOIC-8_5.3x5.3mm_P1.27mm"):
        span = 5.40 if "3.9x4.9" in fp else 7.20
        pw = 1.55 if span < 6.0 else 1.70
        for idx in range(1, 9):
            px = -span / 2.0 if idx <= 4 else span / 2.0
            py = (-1.905 + 1.27 * (idx - 1)) if idx <= 4 else (1.905 - 1.27 * (idx - 5))
            out.append((str(idx), px, py, pw, 0.62, False))
        return out
    if fp == "Talos:USB_C_Receptacle_HRO_TYPE-C-31-M-12":
        coords = [
            ("A1", -3.25, 0.60), ("A4", -2.45, 0.60), ("A5", -1.25, 0.30),
            ("A6", -0.25, 0.30), ("A7", 0.25, 0.30), ("A8", 1.25, 0.30),
            ("A9", 2.45, 0.60), ("A12", 3.25, 0.60),
            ("B1", 3.25, 0.60), ("B4", 2.45, 0.60), ("B5", 1.75, 0.30),
            ("B6", 0.75, 0.30), ("B7", -0.75, 0.30), ("B8", -1.75, 0.30),
            ("B9", -2.45, 0.60), ("B12", -3.25, 0.60),
        ]
        for pname, px, sx in coords:
            out.append((pname, px, -4.045, sx, 1.45, False))
        for sx, sy, ph in [(-4.32, -3.13, 2.1), (-4.32, 1.05, 1.6), (4.32, -3.13, 2.1), (4.32, 1.05, 1.6)]:
            out.append(("S1", sx, sy, 1.0, ph, True))
        return out
    if fp == "Talos:SOT-223-3_TabPin2":
        return [("1", -2.3, 3.15, 1.5, 2.0, False), ("2", 0.0, 3.15, 1.5, 2.0, False),
                ("3", 2.3, 3.15, 1.5, 2.0, False), ("4", 0.0, -3.15, 3.8, 2.0, False)]
    if fp == "Talos:SOT-23":
        return [("1", -0.95, 1.0, 0.6, 0.9, False), ("2", 0.95, 1.0, 0.6, 0.9, False), ("3", 0.0, -1.0, 0.6, 0.9, False)]
    if fp == "Talos:Crystal_SMD_3225-4Pin_3.2x2.5mm":
        return [("1", -1.1, 0.85, 1.4, 1.2, False), ("2", 1.1, 0.85, 1.4, 1.2, False),
                ("3", 1.1, -0.85, 1.4, 1.2, False), ("4", -1.1, -0.85, 1.4, 1.2, False)]
    if fp == "Talos:SW_SPST_434133025816":
        return [("1", -2.075, -1.075, 1.05, 0.65, False), ("2", 2.075, -1.075, 1.05, 0.65, False),
                ("3", -2.075, 1.075, 1.05, 0.65, False), ("4", 2.075, 1.075, 1.05, 0.65, False)]
    if fp == "Talos:L_0806_2016Metric":
        return [("1", -0.7, 0.0, 0.7, 1.7, False), ("2", 0.7, 0.0, 0.7, 1.7, False)]
    if fp in ("Talos:R_0402_1005Metric", "Talos:C_0402_1005Metric"):
        return [("1", -0.475, 0.0, 0.55, 0.60, False), ("2", 0.475, 0.0, 0.55, 0.60, False)]
    if fp in ("Talos:C_0603_1608Metric", "Talos:LED_0603_1608Metric"):
        return [("1", -0.8, 0.0, 0.85, 0.95, False), ("2", 0.8, 0.0, 0.85, 0.95, False)]
    if fp == "Talos:C_0805_2012Metric":
        return [("1", -1.0, 0.0, 1.0, 1.35, False), ("2", 1.0, 0.0, 1.0, 1.35, False)]
    if fp.startswith("Talos:PinHeader_"):
        dims = {"1x02": (1, 2), "1x03": (1, 3), "2x04": (2, 4), "2x08": (2, 8)}
        cols, rows = dims[fp.split("_")[1]]
        idx = 1
        for row in range(rows):
            for col in range(cols):
                out.append((str(idx), col * 2.54, row * 2.54, 1.7, 1.7, True))
                idx += 1
        return out
    if fp == "Talos:TestPoint_Pad_D1.2mm":
        return [("1", 0.0, 0.0, 1.2, 1.2, False)]
    if fp == "Talos:MountingHole_3.2mm_M3":
        return [("MH", 0.0, 0.0, 4.0, 4.0, True)]
    return []


def pad_board_xy(comp: ComponentSpec, pad_name: str) -> tuple[float, float]:
    """Transform component-local pad coordinates to KiCad board coordinates."""
    for pname, lx, ly, _, _, _ in _pad_specs_local(comp):
        if pname == pad_name:
            rad = math.radians(comp.rot)
            bx = comp.x + lx * math.cos(rad) + ly * math.sin(rad)
            by = comp.y - lx * math.sin(rad) + ly * math.cos(rad)
            return round(bx, 4), round(by, 4)
    raise KeyError(f"{comp.ref}:{pad_name}")


def _rot_dims(sx: float, sy: float, rot: float) -> tuple[float, float]:
    if abs(rot % 180.0 - 90.0) < 1e-3:
        return sy, sx
    return sx, sy


class Router:
    """Grid A* PCB router on F.Cu (layer 0) and B.Cu (layer 1)."""

    def __init__(self, net_map: dict[str, int]):
        self.net_map = net_map
        self.segments: list[str] = []
        self.vias: list[str] = []
        self.edges: list[tuple[str, tuple[float, float], tuple[float, float], str]] = []
        self.via_pts: list[tuple[str, tuple[float, float]]] = []
        self._seq = 0
        # Cell ownership: "" = free, net_name = owned by net, "__BLK__" = permanent keepout.
        self.occ: list[list[list[str]]] = [[["", ""] for _ in range(NY)] for _ in range(NX)]

    def mark_box(self, x: float, y: float, w: float, h: float, net: str, layers: tuple[int, ...], margin: float = 0.22) -> None:
        x0, y0 = _to_grid(x - w / 2.0 - margin, y - h / 2.0 - margin)
        x1, y1 = _to_grid(x + w / 2.0 + margin, y + h / 2.0 + margin)
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                for lyr in layers:
                    self.occ[gx][gy][lyr] = net

    def mark_segment_cells(self, net: str, p1: tuple[float, float], p2: tuple[float, float], lyr_idx: int) -> None:
        g1 = _to_grid(*p1)
        g2 = _to_grid(*p2)
        steps = max(abs(g2[0] - g1[0]), abs(g2[1] - g1[1]), 1)
        for s in range(steps + 1):
            gx = int(round(g1[0] + (g2[0] - g1[0]) * s / steps))
            gy = int(round(g1[1] + (g2[1] - g1[1]) * s / steps))
            if 0 <= gx < NX and 0 <= gy < NY:
                self.occ[gx][gy][lyr_idx] = net

    def mark_via_cells(self, net: str, pt: tuple[float, float]) -> None:
        gx, gy = _to_grid(*pt)
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                nx_, ny_ = gx + dx, gy + dy
                if 0 <= nx_ < NX and 0 <= ny_ < NY:
                    for lyr in (0, 1):
                        self.occ[nx_][ny_][lyr] = net

    def seg(self, net: str, p1: tuple[float, float], p2: tuple[float, float], layer: str = "F.Cu", width: float = 0.20, mark: bool = True) -> None:
        if math.hypot(p1[0] - p2[0], p1[1] - p2[1]) < 1e-4:
            return
        self._seq += 1
        nid = self.net_map[net]
        uid = stable_uuid(f"seg:{self._seq}:{net}:{p1}:{p2}:{layer}")
        self.segments.append(
            f'\t(segment (start {p1[0]:.4f} {p1[1]:.4f}) (end {p2[0]:.4f} {p2[1]:.4f}) '
            f'(width {width:.3f}) (layer "{layer}") (net {nid}) (uuid "{uid}"))'
        )
        self.edges.append((net, (round(p1[0], 3), round(p1[1], 3)), (round(p2[0], 3), round(p2[1], 3)), layer))
        if mark:
            self.mark_segment_cells(net, p1, p2, 0 if layer == "F.Cu" else 1)

    def via(self, net: str, pt: tuple[float, float], size: float = 0.45, drill: float = 0.25, mark: bool = True) -> None:
        self._seq += 1
        nid = self.net_map[net]
        uid = stable_uuid(f"via:{self._seq}:{net}:{pt}")
        self.vias.append(
            f'\t(via (at {pt[0]:.4f} {pt[1]:.4f}) (size {size:.3f}) (drill {drill:.3f}) '
            f'(layers "F.Cu" "B.Cu") (net {nid}) (uuid "{uid}"))'
        )
        self.via_pts.append((net, (round(pt[0], 3), round(pt[1], 3))))
        if mark:
            self.mark_via_cells(net, pt)

    def astar(self, net: str, start_mm: tuple[float, float], goal_mm: tuple[float, float], start_lyr: int, goal_lyr: int) -> list[tuple[int, int, int]]:
        sx, sy = _to_grid(*start_mm)
        gx, gy = _to_grid(*goal_mm)
        start = (sx, sy, start_lyr)
        goal = (gx, gy, goal_lyr)

        def cell_ok(x: int, y: int, lyr: int, allow_end: bool = False) -> bool:
            if not (2 <= x <= NX - 3 and 2 <= y <= NY - 3):
                return False
            if allow_end and ((x, y, lyr) == start or (x, y, lyr) == goal):
                return True
            owner = self.occ[x][y][lyr]
            return owner == "" or owner == net

        def via_ok(x: int, y: int) -> bool:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for lyr in (0, 1):
                        o = self.occ[x + dx][y + dy][lyr]
                        if o != "" and o != net:
                            return False
            return True

        pq: list[tuple[float, int, int, int]] = [(0.0, sx, sy, start_lyr)]
        dist: dict[tuple[int, int, int], float] = {start: 0.0}
        parent: dict[tuple[int, int, int], tuple[int, int, int]] = {}

        while pq:
            _, x, y, lyr = heapq.heappop(pq)
            cur = (x, y, lyr)
            if cur == goal:
                path = [cur]
                while cur in parent:
                    cur = parent[cur]
                    path.append(cur)
                path.reverse()
                return path
            g_cost = dist[cur]
            # Layer-biased Manhattan moves: F.Cu prefers H, B.Cu prefers V.
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = x + dx, y + dy
                nxt = (nx_, ny_, lyr)
                is_end = (nxt == goal)
                if not cell_ok(nx_, ny_, lyr, allow_end=is_end):
                    continue
                # Enforce 3x3 clearance to foreign neighbors beyond immediate pad tap (2 grid cells).
                if not is_end and (abs(nx_ - sx) + abs(ny_ - sy) > 1) and (abs(nx_ - gx) + abs(ny_ - gy) > 1):
                    blocked = False
                    for cx, cy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                        o = self.occ[nx_ + cx][ny_ + cy][lyr]
                        if o != "" and o != net:
                            blocked = True
                            break
                    if blocked:
                        continue
                step = 1.0 if ((lyr == 0 and dy == 0) or (lyr == 1 and dx == 0)) else 2.2
                nd = g_cost + step
                if nd < dist.get(nxt, 1e18):
                    dist[nxt] = nd
                    parent[nxt] = cur
                    h = abs(nx_ - gx) + abs(ny_ - gy) + (4.0 if lyr != goal_lyr else 0.0)
                    heapq.heappush(pq, (nd + h * 1.05, nx_, ny_, lyr))

            other = 1 - lyr
            nxt_v = (x, y, other)
            if via_ok(x, y):
                nd = g_cost + 8.0
                if nd < dist.get(nxt_v, 1e18):
                    dist[nxt_v] = nd
                    parent[nxt_v] = cur
                    h = abs(x - gx) + abs(y - gy)
                    heapq.heappush(pq, (nd + h * 1.05, x, y, other))
        raise RuntimeError(f"A* failed for net {net}: {start_mm} (L{start_lyr}) -> {goal_mm} (L{goal_lyr})")


def _escape_point(comp: ComponentSpec, pname: str, px: float, py: float) -> tuple[float, float] | None:
    """Return staggered grid-aligned escape stub outside fine-pitch SMD pads."""
    if comp.ref == "U_RP2350A":
        if pname == "61":
            return None
        pnum = int(pname)
        net = (comp.pins or {}).get(pname, "")
        dist = 0.60 if net in PLANE_NETS else (1.00, 2.20, 3.40)[(pnum - 1) % 3]
        if pnum <= 15:
            ex, ey = px - dist, py
        elif pnum <= 30:
            ex, ey = px, py + dist
        elif pnum <= 45:
            ex, ey = px + dist, py
        else:
            ex, ey = px, py - dist
        return _to_mm(*_to_grid(ex, ey))
    if comp.ref == "J_CARRIER":
        idx = int(pname[1:])
        odd = idx % 2 == 1
        dist = (1.20, 2.40, 3.60)[((idx - 1) // 2) % 3]
        ex = px - dist if odd else px + dist
        return _to_mm(*_to_grid(ex, py))
    if comp.ref == "J_USB":
        if pname == "S1":
            return None
        if pname in ("A7", "B7", "A5", "B5"):
            dy = 1.40
        elif pname in ("A4", "A9", "B4", "B9"):
            dy = 2.40
        else:
            dy = 2.00
        return _to_mm(*_to_grid(px, py - dy))
    return None


def _route_board(comps: list[ComponentSpec], net_map: dict[str, int]) -> Router:
    """Route power vias, fine-pitch pad escapes, and A* multi-pin signal nets."""
    r = Router(net_map)
    by_ref = {c.ref: c for c in comps}

    # Reserve board perimeter and all component pad keepouts.
    for comp in comps:
        rad = math.radians(comp.rot)
        for pname, lx, ly, sx, sy, is_thru in _pad_specs_local(comp):
            bx = round(comp.x + lx * math.cos(rad) + ly * math.sin(rad), 4)
            by = round(comp.y - lx * math.sin(rad) + ly * math.cos(rad), 4)
            w, h = _rot_dims(sx, sy, comp.rot)
            net = (comp.pins or {}).get(pname, "__BLK__") or "__BLK__"
            layers = (0, 1) if is_thru else (0,)
            margin = 0.02 if comp.ref in ("U_RP2350A", "J_CARRIER", "J_USB") else 0.14
            r.mark_box(bx, by, w, h, net, layers, margin=margin)

    # Reserve RP2350A body core and USB-C body interior on F.Cu.
    r.mark_box(148.0, 76.0, 6.2, 6.2, "__BLK__", (0,), margin=0.0)
    r.mark_box(148.0, 116.2, 8.6, 5.2, "__BLK__", (0,), margin=0.0)

    # Pre-connect RP2350A +1V1 (DVDD) pins 6, 23, 39, 50 via an internal B.Cu ring around the EP thermal vias.
    rp = by_ref["U_RP2350A"]
    dvdd_inward = {
        "6": (145.6, 75.2),
        "23": (148.0, 78.4),
        "39": (150.4, 75.6),
        "50": (149.2, 73.6),
    }
    for pnum, vpt in dvdd_inward.items():
        px, py = pad_board_xy(rp, pnum)
        r.seg("+1V1", (px, py), vpt, layer="F.Cu", width=0.20, mark=False)
        r.via("+1V1", vpt, mark=True)
    ring_pts = [
        (145.6, 73.6), (149.2, 73.6), (150.4, 73.6), (150.4, 75.6),
        (150.4, 78.4), (148.0, 78.4), (145.6, 78.4), (145.6, 75.2),
    ]
    for i in range(len(ring_pts)):
        r.seg("+1V1", ring_pts[i], ring_pts[(i + 1) % len(ring_pts)], layer="B.Cu", width=0.25, mark=True)

    # 1. Plane stitching vias and fine-pitch escapes.
    net_terminals: dict[str, list[tuple[tuple[float, float], int]]] = {}
    seen_terms: dict[str, set[tuple[float, float]]] = {}
    for comp in comps:
        for pname, lx, ly, _, _, is_thru in _pad_specs_local(comp):
            net = (comp.pins or {}).get(pname, "")
            if not net:
                continue
            bx, by = pad_board_xy(comp, pname)
            if net in PLANE_NETS:
                if is_thru:
                    continue
                if comp.ref == "J_CARRIER" and net == "GND":
                    # Drop GND vias inward under the DF12 body so signal escapes stay unobstructed.
                    odd = int(pname[1:]) % 2 == 1
                    vp = _to_mm(*_to_grid(bx + (1.40 if odd else -1.40), by))
                    r.seg(net, (bx, by), vp, layer="F.Cu", width=0.20, mark=True)
                    r.via(net, vp, mark=True)
                    continue
                esc = _escape_point(comp, pname, bx, by)
                if esc:
                    r.seg(net, (bx, by), esc, layer="F.Cu", width=0.20, mark=True)
                    r.via(net, esc, mark=True)
                else:
                    vx, vy = bx - comp.x, by - comp.y
                    if abs(vx) >= abs(vy):
                        cands = [(-0.8 if vx <= 0 else 0.8, 0.0), (0.0, -0.8), (0.0, 0.8), (0.8 if vx <= 0 else -0.8, 0.0)]
                    else:
                        cands = [(0.0, -0.8 if vy <= 0 else 0.8), (-0.8, 0.0), (0.8, 0.0), (0.0, 0.8 if vy <= 0 else -0.8)]
                    vp = _to_mm(*_to_grid(bx + cands[0][0], by + cands[0][1]))
                    for cdx, cdy in cands:
                        gx, gy = _to_grid(bx + cdx, by + cdy)
                        if all(
                            r.occ[gx + ox][gy + oy][1] in ("", net)
                            for ox in (-1, 0, 1) for oy in (-1, 0, 1)
                        ):
                            vp = _to_mm(gx, gy)
                            break
                    r.seg(net, (bx, by), vp, layer="F.Cu", width=0.22, mark=True)
                    r.via(net, vp, mark=True)
                continue

            esc = _escape_point(comp, pname, bx, by)
            if esc:
                r.seg(net, (bx, by), esc, layer="F.Cu", width=0.15, mark=True)
                pt_term = esc
            else:
                pt_g = _to_mm(*_to_grid(bx, by))
                if math.hypot(pt_g[0] - bx, pt_g[1] - by) > 1e-4:
                    r.seg(net, (bx, by), pt_g, layer="F.Cu", width=0.15, mark=False)
                pt_term = pt_g
            if pt_term not in seen_terms.setdefault(net, set()):
                seen_terms[net].add(pt_term)
                net_terminals.setdefault(net, []).append((pt_term, 0))

    # Bridge interleaved USB D+/D- dual pins without same-layer crossings (D+ on F.Cu, D- on B.Cu).
    for usb_net, p1, p2, lyr in [("USB_DP_CONN", "A6", "B6", "F.Cu"), ("USB_DM_CONN", "A7", "B7", "B.Cu")]:
        a = pad_board_xy(by_ref["J_USB"], p1)
        b = pad_board_xy(by_ref["J_USB"], p2)
        ea = _escape_point(by_ref["J_USB"], p1, *a)
        eb = _escape_point(by_ref["J_USB"], p2, *b)
        if ea and eb:
            if lyr == "B.Cu":
                r.via(usb_net, ea, mark=True)
                r.via(usb_net, eb, mark=True)
            r.seg(usb_net, ea, eb, layer=lyr, width=0.16, mark=True)
            if (eb, 0) in net_terminals.get(usb_net, []):
                net_terminals[usb_net].remove((eb, 0))
            if lyr == "B.Cu" and (ea, 0) in net_terminals.get(usb_net, []):
                idx = net_terminals[usb_net].index((ea, 0))
                net_terminals[usb_net][idx] = (ea, 1)

    # Protect fine-pitch escape & local power via landing cells on B.Cu so earlier buses do not trap them.
    for comp in comps:
        for pname, _, _, _, _, is_thru in _pad_specs_local(comp):
            net = (comp.pins or {}).get(pname, "")
            if not net or net in PLANE_NETS or is_thru:
                continue
            if comp.ref not in ("U_RP2350A", "J_CARRIER") and net not in ("+1V1", "+5V_VBUS"):
                continue
            bx, by = pad_board_xy(comp, pname)
            pt = _escape_point(comp, pname, bx, by) or _to_mm(*_to_grid(bx, by))
            ex, ey = _to_grid(*pt)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if 0 <= ex + dx < NX and 0 <= ey + dy < NY and r.occ[ex + dx][ey + dy][1] == "":
                        r.occ[ex + dx][ey + dy][1] = net

    # 2. Route short local nets first, then longer RP2350A <-> J_CARRIER buses & power rails.
    ordered_nets = sorted(
        net_terminals.items(),
        key=lambda kv: (
            1 if kv[0] in ("+1V1", "+5V_VBUS") else 0,
            sum(math.hypot(p[0][0] - kv[1][0][0][0], p[0][1] - kv[1][0][0][1]) for p in kv[1][1:]),
        ),
    )

    for net, terms in ordered_nets:
        if len(terms) <= 1:
            continue
        width = 0.20 if net in ("+1V1", "+5V_VBUS") else 0.15
        if net == "+1V1":
            # Pins 6, 23, 39, 50 are already linked by the internal B.Cu ring; only attach off-chip +1V1 pads.
            pre_pts = {
                _escape_point(rp, p, *pad_board_xy(rp, p))
                for p in ("6", "23", "39", "50")
            }
            connected = [t for t in terms if t[0] in pre_pts] or [terms[0]]
            remaining = [t for t in terms if t not in connected]
        else:
            connected = [terms[0]]
            remaining = list(terms[1:])
        while remaining:
            best_pair = None
            best_d = 1e18
            for c_pt in connected:
                for rem_pt in remaining:
                    d = math.hypot(c_pt[0][0] - rem_pt[0][0], c_pt[0][1] - rem_pt[0][1])
                    if d < best_d:
                        best_d = d
                        best_pair = (c_pt, rem_pt)
            src, dst = best_pair
            path_nodes = r.astar(net, src[0], dst[0], src[1], dst[1])
            # Collapse collinear runs into clean KiCad segments and emit vias on layer changes.
            run_start = path_nodes[0]
            prev = path_nodes[0]
            prev_dir = None
            for cur in path_nodes[1:]:
                if cur[2] != prev[2]:
                    p_a = _to_mm(run_start[0], run_start[1])
                    p_b = _to_mm(prev[0], prev[1])
                    r.seg(net, p_a, p_b, layer=("F.Cu" if prev[2] == 0 else "B.Cu"), width=width, mark=True)
                    r.via(net, p_b, mark=True)
                    run_start = cur
                    prev_dir = None
                else:
                    cur_dir = (cur[0] - prev[0], cur[1] - prev[1])
                    if prev_dir is not None and cur_dir != prev_dir:
                        p_a = _to_mm(run_start[0], run_start[1])
                        p_b = _to_mm(prev[0], prev[1])
                        r.seg(net, p_a, p_b, layer=("F.Cu" if prev[2] == 0 else "B.Cu"), width=width, mark=True)
                        run_start = prev
                    prev_dir = cur_dir
                prev = cur
            p_a = _to_mm(run_start[0], run_start[1])
            p_b = _to_mm(prev[0], prev[1])
            r.seg(net, p_a, p_b, layer=("F.Cu" if prev[2] == 0 else "B.Cu"), width=width, mark=True)
            connected.append(dst)
            remaining.remove(dst)

    return r


def _copper_zones(net_map: dict[str, int]) -> str:
    """Emit In1.Cu solid GND plane and In2.Cu split power planes."""
    out: list[str] = []
    for net, layer, prio, pts in ZONES_SPEC:
        nid = net_map[net]
        pts_str = " ".join(f"(xy {x:.2f} {y:.2f})" for x, y in pts)
        uid = stable_uuid(f"zone:{net}:{layer}")
        out.append(
            f'\t(zone (net {nid}) (net_name "{net}") (layer "{layer}") (uuid "{uid}")\n'
            f'\t\t(hatch edge 0.5) (priority {prio})\n'
            f'\t\t(connect_pads (clearance 0.2))\n'
            f'\t\t(min_thickness 0.2) (filled_areas_thickness no)\n'
            f'\t\t(fill yes (thermal_gap 0.25) (thermal_bridge_width 0.4))\n'
            f'\t\t(polygon (pts {pts_str}))\n'
            f'\t)'
        )
    return "\n".join(out)


def _board_graphics() -> str:
    """Emit Edge.Cuts outline (125x80 mm) and top silkscreen labels."""
    edges = [
        (42.0, 40.0, 163.0, 40.0), (163.0, 40.0, 165.0, 42.0),
        (165.0, 42.0, 165.0, 118.0), (165.0, 118.0, 163.0, 120.0),
        (163.0, 120.0, 42.0, 120.0), (42.0, 120.0, 40.0, 118.0),
        (40.0, 118.0, 40.0, 42.0), (40.0, 42.0, 42.0, 40.0),
    ]
    lines = []
    for idx, (x1, y1, x2, y2) in enumerate(edges):
        lines.append(
            f'\t(gr_line (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) '
            f'(stroke (width 0.1) (type default)) (layer "Edge.Cuts") (uuid "{stable_uuid(f"edge:{idx}")}"))'
        )
    labels = [
        (88.0, 41.8, "TALOS 2B CARRIER v1.0 (TT IHP + RP2350A + 23LC1024)"),
        (107.0, 52.5, "SEAT TT BREAKOUT-IHP-QFN HERE (50x50mm)"),
        (58.0, 44.5, "I_SRAM"), (66.0, 44.5, "I_ASIC_3V3"), (74.0, 44.5, "I_ASIC_5V"),
        (48.5, 62.5, "SQI LA"), (136.5, 106.0, "SWD"), (153.5, 42.2, "UART0"),
        (161.2, 53.8, "BOOTSEL"), (161.2, 70.5, "RUN"), (148.0, 110.0, "USB-C 5V"),
    ]
    for lx, ly, txt in labels:
        lines.append(
            f'\t(gr_text "{txt}" (at {lx:.2f} {ly:.2f} 0) (layer "F.SilkS") '
            f'(uuid "{stable_uuid(f"txt:{txt}")}") (effects (font (size 1.0 1.0) (thickness 0.15))))'
        )
    return "\n".join(lines)


def render_pcb(comps: list[ComponentSpec], nets: list[str]) -> tuple[str, Router]:
    """Return complete KiCad 9 PCB (.kicad_pcb) string and router record."""
    net_map = {name: idx for idx, name in enumerate(nets, start=1)}
    router = _route_board(comps, net_map)
    fps = "\n".join(render_footprint(c, net_map) for c in comps)

    header = """(kicad_pcb
\t(version 20241229)
\t(generator "pcbnew")
\t(generator_version "9.0")
\t(general (thickness 1.561) (legacy_teardrops no))
\t(paper "A3")
\t(title_block
\t\t(title "Talos 2B Carrier & SQI Daughterboard")
\t\t(date "2026-12-10")
\t\t(rev "1.0")
\t\t(comment 1 "RP2350A + Tiny Tapeout IHP QFN Carrier + 23LC1024 SQI SRAM")
\t)
\t(layers
\t\t(0 "F.Cu" signal)
\t\t(4 "In1.Cu" power)
\t\t(6 "In2.Cu" mixed)
\t\t(2 "B.Cu" signal)
\t\t(9 "F.Adhes" user "F.Adhesive")
\t\t(11 "B.Adhes" user "B.Adhesive")
\t\t(13 "F.Paste" user)
\t\t(15 "B.Paste" user)
\t\t(5 "F.SilkS" user "F.Silkscreen")
\t\t(7 "B.SilkS" user "F.Silkscreen")
\t\t(1 "F.Mask" user)
\t\t(3 "B.Mask" user)
\t\t(25 "Edge.Cuts" user)
\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")
\t\t(35 "F.Fab" user)
\t\t(33 "B.Fab" user)
\t)
\t(setup
\t\t(pad_to_mask_clearance 0.05)
\t\t(pcbplotparams
\t\t\t(layerselection 0x00010fc_ffffffff)
\t\t\t(plot_on_all_layers_selection 0x0000000_00000000)
\t\t\t(disableapertmacros no)
\t\t\t(usegerberextensions no)
\t\t\t(usegerberattributes yes)
\t\t\t(usegerberadvancedattributes yes)
\t\t\t(creategerberjobfile yes)
\t\t)
\t)"""

    pcb = "\n".join([
        header,
        net_declarations(nets),
        fps,
        _board_graphics(),
        "\n".join(router.segments),
        "\n".join(router.vias),
        _copper_zones(net_map),
        ")",
    ])
    return pcb, router


def write_bom_and_cpl(out_dir: Path, comps: list[ComponentSpec]) -> None:
    """Export JLCPCB-compatible BOM and pick-and-place CPL CSV files."""
    grouped: dict[tuple[str, str, str], list[str]] = {}
    descs_by_key: dict[tuple[str, str, str], list[str]] = {}
    for comp in comps:
        if comp.dnp or comp.ref.startswith(("TP_", "MH")):
            continue
        key = (comp.value, comp.footprint.split(":")[-1], comp.mpn)
        grouped.setdefault(key, []).append(comp.ref)
        bucket = descs_by_key.setdefault(key, [])
        if comp.description not in bucket:
            bucket.append(comp.description)

    with (out_dir / "bom.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "MPN", "Qty", "Description"])
        for (val, fp, mpn), refs in sorted(grouped.items()):
            descs = descs_by_key[(val, fp, mpn)]
            desc = "; ".join(descs) if len(descs) <= 2 else f"{'; '.join(descs[:2])} (+{len(descs) - 2} more)"
            w.writerow([val, ",".join(refs), fp, mpn, len(refs), desc])

    with (out_dir / "cpl.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Rotation", "Layer"])
        for comp in comps:
            if comp.dnp or comp.ref.startswith(("TP_", "MH")):
                continue
            layer = "top" if comp.layer == "F.Cu" else "bottom"
            w.writerow([
                comp.ref, comp.value, comp.footprint.split(":")[-1],
                f"{comp.x:.4f}mm", f"{comp.y:.4f}mm", f"{comp.rot:.1f}", layer,
            ])
