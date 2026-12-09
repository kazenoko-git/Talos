"""Build and self-verify the Talos 2B Carrier KiCad 9 project, BOM, and CPL."""

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kicad_sexpr import check_balanced_sexpr
from carrier_design import build_components, collect_nets, ComponentSpec
from carrier_schematic import render_schematic
from carrier_pcb import (
    PLANE_NETS,
    ZONES_SPEC,
    Router,
    pad_board_xy,
    render_pcb,
    write_bom_and_cpl,
)


PROJECT_JSON = {
    "board": {
        "design_settings": {
            "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2},
            "rules": {
                "min_clearance": 0.1,
                "min_copper_edge_clearance": 0.3,
                "min_track_width": 0.1,
                "min_via_annular_width": 0.1,
                "min_via_diameter": 0.45,
                "min_via_drill": 0.25,
            },
        }
    },
    "meta": {"filename": "talos2b-carrier.kicad_pro", "version": 1},
    "net_settings": {
        "classes": [
            {"name": "Default", "clearance": 0.15, "track_width": 0.2, "via_diameter": 0.55, "via_drill": 0.3},
            {"name": "Power", "clearance": 0.2, "track_width": 0.4, "via_diameter": 0.65, "via_drill": 0.3},
            {"name": "USB_Diff", "clearance": 0.2, "track_width": 0.22, "via_diameter": 0.55, "via_drill": 0.3},
            {"name": "SQI", "clearance": 0.16, "track_width": 0.2, "via_diameter": 0.55, "via_drill": 0.3},
        ]
    },
    "sheets": [["talos2b-carrier", "Root"]],
}


DRU_TEXT = """(version 1)

(rule "RP2350A QFN-60 0.4mm corner pad clearance"
  (constraint clearance (min 0.09mm) (opt 0.10mm))
  (condition "A.memberOfFootprint('Talos:RP2350A_QFN60_Vias')")
)

(rule "Carrier DF12 neckdown"
  (constraint track_width (min 0.15mm) (opt 0.18mm))
  (constraint clearance (min 0.14mm) (opt 0.16mm))
  (condition "A.memberOfFootprint('Talos:TT_HRS_CARRIER_REVC')")
)

(rule "USB differential clearance"
  (constraint clearance (min 0.18mm) (opt 0.20mm))
  (condition "A.NetName == 'USB_DP' || A.NetName == 'USB_DM' || A.NetName == 'USB_DP_CONN' || A.NetName == 'USB_DM_CONN'")
)
"""


def _ccw(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_intersect(a1: tuple[float, float], a2: tuple[float, float], b1: tuple[float, float], b2: tuple[float, float]) -> bool:
    """Return True if closed segments a1-a2 and b1-b2 cross or touch."""
    if max(a1[0], a2[0]) + 1e-4 < min(b1[0], b2[0]) or max(b1[0], b2[0]) + 1e-4 < min(a1[0], a2[0]):
        return False
    if max(a1[1], a2[1]) + 1e-4 < min(b1[1], b2[1]) or max(b1[1], b2[1]) + 1e-4 < min(a1[1], a2[1]):
        return False
    d1, d2 = _ccw(a1, a2, b1), _ccw(a1, a2, b2)
    d3, d4 = _ccw(b1, b2, a1), _ccw(b1, b2, a2)
    return (d1 * d2 <= 0.0) and (d3 * d4 <= 0.0)


def _point_seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = p[0] - a[0], p[1] - a[1]
    len2 = vx * vx + vy * vy
    if len2 < 1e-9:
        return math.hypot(wx, wy)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / len2))
    return math.hypot(p[0] - (a[0] + t * vx), p[1] - (a[1] + t * vy))


def _seg_seg_dist(a1: tuple[float, float], a2: tuple[float, float], b1: tuple[float, float], b2: tuple[float, float]) -> float:
    if _segments_intersect(a1, a2, b1, b2):
        return 0.0
    return min(
        _point_seg_dist(a1, b1, b2),
        _point_seg_dist(a2, b1, b2),
        _point_seg_dist(b1, a1, a2),
        _point_seg_dist(b2, a1, a2),
    )


def _point_in_poly(pt: tuple[float, float], poly: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon check."""
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-18) + x1):
            inside = not inside
    return inside


def _zone_owner_at(pt: tuple[float, float], layer: str) -> str | None:
    best_prio = -1
    owner = None
    for net, lyr, prio, poly in ZONES_SPEC:
        if lyr == layer and _point_in_poly(pt, poly) and prio >= best_prio:
            best_prio = prio
            owner = net
    return owner


def verify_routing(comps: list[ComponentSpec], router: Router) -> None:
    """Verify signal/power BFS connectivity, plane zone containment, and clearances."""
    by_net_pads: dict[str, list[tuple[float, float]]] = {}
    plane_pads: list[tuple[str, str, tuple[float, float]]] = []
    for comp in comps:
        for pnum, net in (comp.pins or {}).items():
            if not net:
                continue
            bx, by = pad_board_xy(comp, pnum)
            pt = (round(bx, 3), round(by, 3))
            if net in PLANE_NETS:
                plane_pads.append((comp.ref, net, pt))
            else:
                by_net_pads.setdefault(net, []).append(pt)

    by_net_edges: dict[str, list[tuple[tuple[float, float], tuple[float, float]]]] = {}
    for net, p1, p2, _ in router.edges:
        by_net_edges.setdefault(net, []).append((p1, p2))

    # 1. Connectivity check per signal / routed-power net via BFS over segment endpoints.
    disconnected: list[str] = []
    for net, pads in sorted(by_net_pads.items()):
        if len(pads) <= 1:
            continue
        adj: dict[tuple[float, float], list[tuple[float, float]]] = {}
        for a, b in by_net_edges.get(net, []):
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        seen = {pads[0]}
        queue = [pads[0]]
        while queue:
            cur = queue.pop()
            for nxt in adj.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        missing = [p for p in pads if p not in seen]
        if missing:
            disconnected.append(f"{net}: {len(missing)}/{len(pads)} unlinked")

    # 2. Internal plane containment check for every plane pad & via.
    plane_vias: dict[str, list[tuple[float, float]]] = {}
    for net, pt in router.via_pts:
        if net in PLANE_NETS:
            plane_vias.setdefault(net, []).append(pt)

    zone_misses: list[str] = []
    for ref, net, pt in plane_pads:
        target_lyr = "In1.Cu" if net == "GND" else "In2.Cu"
        # An SMD pad connects to its plane via a nearby via or copper stub into a TH pad.
        candidates = [pt] + [
            v for v in plane_vias.get(net, []) if math.hypot(v[0] - pt[0], v[1] - pt[1]) <= 2.5
        ]
        # J_USB A4/B9/A9/B4, U_RP2350A EP thermal vias, and TH headers sit inside their zone directly.
        if not any(_zone_owner_at(c, target_lyr) == net for c in candidates):
            zone_misses.append(f"{ref}:{net} at {pt} -> {target_lyr} owns {_zone_owner_at(pt, target_lyr)}")

    # 3. Same-layer segment intersections & minimum clearance checks.
    crossings: list[str] = []
    clearances: list[str] = []
    edges = router.edges
    for i in range(len(edges)):
        n1, a1, a2, l1 = edges[i]
        for j in range(i + 1, len(edges)):
            n2, b1, b2, l2 = edges[j]
            if l1 != l2 or n1 == n2:
                continue
            d = _seg_seg_dist(a1, a2, b1, b2)
            if d == 0.0:
                crossings.append(f"{l1}: {n1} x {n2} ({a1}->{a2} vs {b1}->{b2})")
            elif d - 0.15 < 0.09:
                clearances.append(f"{l1}: {n1} vs {n2} edge gap {d - 0.15:.3f}mm ({a1}->{a2} / {b1}->{b2})")

    # 4. Via-to-foreign-via spacing check (0.45mm via diameter -> >= 0.55mm center-to-center).
    vias = router.via_pts
    via_conflicts: list[str] = []
    for i in range(len(vias)):
        n1, p1 = vias[i]
        for j in range(i + 1, len(vias)):
            n2, p2 = vias[j]
            if n1 == n2:
                continue
            d = math.hypot(p1[0] - p2[0], p1[1] - p2[1])
            if d - 0.45 < 0.09:
                via_conflicts.append(f"via {n1}@{p1} vs {n2}@{p2} (gap {d - 0.45:.3f}mm)")

    if disconnected or zone_misses or crossings or clearances or via_conflicts:
        msg = []
        if disconnected:
            msg.append("Disconnected nets:\n  " + "\n  ".join(disconnected))
        if zone_misses:
            msg.append("Zone containment misses:\n  " + "\n  ".join(zone_misses[:15]))
        if crossings:
            msg.append(f"Same-layer crossings ({len(crossings)}):\n  " + "\n  ".join(crossings[:15]))
        if clearances:
            msg.append(f"Segment clearance violations ({len(clearances)}):\n  " + "\n  ".join(clearances[:15]))
        if via_conflicts:
            msg.append(f"Via clearance violations ({len(via_conflicts)}):\n  " + "\n  ".join(via_conflicts[:15]))
        raise RuntimeError("\n".join(msg))


def main() -> None:
    out_dir = Path(__file__).resolve().parent.parent
    comps = build_components()
    nets = collect_nets(comps)

    (out_dir / "talos2b-carrier.kicad_pro").write_text(json.dumps(PROJECT_JSON, indent=2) + "\n")
    (out_dir / "talos2b-carrier.kicad_dru").write_text(DRU_TEXT)

    sch_text = render_schematic(comps)
    check_balanced_sexpr(sch_text, "talos2b-carrier.kicad_sch")
    (out_dir / "talos2b-carrier.kicad_sch").write_text(sch_text)

    pcb_text, router = render_pcb(comps, nets)
    check_balanced_sexpr(pcb_text, "talos2b-carrier.kicad_pcb")
    verify_routing(comps, router)
    (out_dir / "talos2b-carrier.kicad_pcb").write_text(pcb_text)

    write_bom_and_cpl(out_dir, comps)
    print(f"Generated carrier project: {len(comps)} components, {len(nets)} nets, "
          f"{len(router.segments)} segments, {len(router.vias)} vias.")


if __name__ == "__main__":
    main()
