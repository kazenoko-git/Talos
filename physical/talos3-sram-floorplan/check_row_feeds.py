"""Model local SRAM-row feeds with a resistive shared CMOS5L carrier backbone."""

import argparse
from collections import defaultdict
from pathlib import Path
import sys

import klayout.db as db

from check import MACROS, ROWS, TOP
from check_carrier import CUT_HALF, CUT_OFFSETS, RAIL_HALF, read_stripes, verify_carrier
from estimate_ir import MACRO_HEIGHT, balanced_bank, bank_charge, ladder_drops, logic_power

TOP_MODEL = "talos3_row_feed_carrier_model"
# Separate sides keep the two interleaved sets of bars clear of the opposite backbone.
BACKBONE_X = {"VPWR": -50000, "VGND": 1774160}
ROW_OFFSET = {"VPWR": 46000, "VGND": 61000}
BAR_FAR_END = {"VPWR": 1695000, "VGND": 330000}
BACKBONE_WIDTH = 48000
GATE_OHM_HOT = 0.26
GATE_OHM_TYP = 0.20


def row_bar(net, y):
    return db.Box(min(BACKBONE_X[net], BAR_FAR_END[net]), y - RAIL_HALF,
                  max(BACKBONE_X[net], BAR_FAR_END[net]), y + RAIL_HALF)


def build_wrapper(layout, tile, stripes):
    top = layout.create_cell(TOP_MODEL)
    top.insert(db.CellInstArray(tile.cell_index(), db.Trans()))
    metal = layout.layer(126, 0)
    via = layout.layer(125, 0)
    sources = {}
    for net, stripes_on_net in stripes.items():
        ys = [y + ROW_OFFSET[net] for y in ROWS]
        x = BACKBONE_X[net]
        backbone = db.Box(x - BACKBONE_WIDTH // 2, ys[0] - RAIL_HALF,
                          x + BACKBONE_WIDTH // 2, ys[-1] + RAIL_HALF)
        top.shapes(metal).insert(backbone)
        for y in ys:
            bar = row_bar(net, y)
            top.shapes(metal).insert(bar)
            for stripe in stripes_on_net:
                for offset in CUT_OFFSETS:
                    center = db.Point(stripe.center().x, y + offset)
                    cut = db.Box(center, center).enlarged(CUT_HALF)
                    assert cut.enlarged(100).inside(stripe)
                    assert cut.enlarged(420).inside(bar)
                    top.shapes(via).insert(cut)
        point = db.Point(x, (ys[0] + ys[-1]) // 2)
        sources[net] = point
        top.shapes(layout.layer(126, 25)).insert(db.Text(f"CARRIER_{net}", db.Trans(point)))
    return top, sources


def grouped_stripes(stripes):
    return {
        net: {
            group: sorted(rect.center().x for rect in rects
                          if (rect.center().x >= MACROS[0][2]) == (group == "config"))
            for group in ("config", "membrane")
        }
        for net, rects in stripes.items()
    }


def estimate(stripes, per_bank, metal, gate, width_um=48, feed="center"):
    metal4, topmetal, cut = metal
    drops = defaultdict(lambda: [0.0, 0.0, 0.0])
    bank_current = sum(per_bank.values())
    for net, columns in grouped_stripes(stripes).items():
        ys = [row + ROW_OFFSET[net] for row in ROWS]
        feed_y = ys[0] - RAIL_HALF if feed == "bottom" else (ys[0] + ys[-1]) // 2
        sides = [{abs(y - feed_y): bank_current for y in ys if y >= feed_y},
                 {abs(y - feed_y): bank_current for y in ys if y < feed_y}]
        vertical = [ladder_drops(loads, 0, topmetal / width_um) for loads in sides]
        signed_distance = {x: abs(x - BACKBONE_X[net]) for positions in columns.values() for x in positions}
        branch_loads = {signed_distance[x]: per_bank[group] / len(positions)
                        for group, positions in columns.items() for x in positions}
        horizontal = ladder_drops(branch_loads, 0, topmetal / (2 * RAIL_HALF / 1000))
        for group, positions in columns.items():
            landing = (cut / len(CUT_OFFSETS) +
                       metal4 / 2.1 * abs(ROW_OFFSET[net] - MACRO_HEIGHT[group] / 2) / 1000)
            for row, y in enumerate(ys):
                trunk = vertical[y < feed_y][abs(y - feed_y)]
                for index, x in enumerate(positions):
                    # Opposite sides use the two x coordinates of each stripe pair.
                    entry = drops[group, row, index]
                    entry[0] += trunk
                    entry[1] += horizontal[signed_distance[x]]
                    entry[2] += landing * per_bank[group] / len(positions)
    location, parts = max(drops.items(), key=lambda item: sum(item[1]))
    total_current = bank_current * len(ROWS)
    gate_drop = gate * total_current
    return total_current, location, parts, gate_drop


def write_spice(output, stripes, per_bank, metal, gate):
    """Emit the same hot, center-fed resistor network for an independent DC solve."""
    metal4, topmetal, cut = metal
    lines = ["Talos 3 center-fed row bars and carrier backbones",
             "Vsupply supply 0 1.2", f"Rgate supply source_VPWR {gate}",
             "Vreturn source_VGND 0 0"]
    probes = []
    for net, columns in grouped_stripes(stripes).items():
        ys = [row + ROW_OFFSET[net] for row in ROWS]
        midpoint = (ys[0] + ys[-1]) // 2
        for side in ([i for i, y in enumerate(ys) if y >= midpoint],
                     [i for i, y in reversed(list(enumerate(ys))) if y < midpoint]):
            node, y0 = f"source_{net}", midpoint
            for row in side:
                target = f"trunk_{net}_{row}"
                r = topmetal * abs(ys[row] - y0) / BACKBONE_WIDTH
                lines.append(f"Rtrunk_{net}_{row} {node} {target} {r:.12g}")
                node, y0 = target, ys[row]
        ranked = sorted((abs(x - BACKBONE_X[net]), group, index)
                        for group, xs in columns.items() for index, x in enumerate(xs))
        for row in range(len(ROWS)):
            previous, old_distance = f"trunk_{net}_{row}", 0
            for distance, group, index in ranked:
                suffix = f"{net}_{row}_{group}_{index}"
                tap = f"tap_{suffix}"
                r = topmetal * (distance - old_distance) / (2 * RAIL_HALF)
                lines.append(f"Rbar_{suffix} {previous} {tap} {r:.12g}")
                r = (cut / len(CUT_OFFSETS) +
                     metal4 * abs(ROW_OFFSET[net] - MACRO_HEIGHT[group] / 2) / 2100)
                lines.append(f"Rlocal_{suffix} {tap} load_{suffix} {r:.12g}")
                previous, old_distance = tap, distance
                if net == "VGND":
                    amount = per_bank[group] / len(columns[group]) / 1000
                    lines.append(f"Iload_{row}_{group}_{index} load_VPWR_{row}_{group}_{index} "
                                 f"load_{suffix} {amount:.12g}")
                    probes.append(f"drop_{row}_{group}_{index}")
    lines += [".control", "op"]
    for probe in probes:
        suffix = probe.removeprefix("drop_")
        lines.append(f"let {probe} = 1.2-v(load_VPWR_{suffix})+v(load_VGND_{suffix})")
        lines.append(f"print {probe}")
    output.write_text("\n".join([*lines, "quit", ".endc", ".end", ""]))


def print_result(label, result):
    current, (group, row, stripe), parts, gate_drop = result
    backbone, bars, local = parts
    total = sum(parts) + gate_drop
    print(f"{label}: {current:.2f} mA, {total:.2f} mV at {group} row {row} stripe {stripe}"
          f" (gate {gate_drop:.2f}, backbone {backbone:.2f}, bars {bars:.2f}, local {local:.2f} mV)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("floorplan", type=Path)
    parser.add_argument("liberties", type=Path)
    parser.add_argument("power_log", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.inputs.resolve()))
    from pin_check import parse_def

    args.output.mkdir(parents=True, exist_ok=True)
    template = parse_def(args.inputs / "cmos5l-8x4.def")
    pins = [db.Box(*r).center() for _, *r in template.pins.values()]
    stripes = read_stripes((args.floorplan / f"{TOP}.lef").read_text())
    layout = db.Layout()
    layout.read(str(args.floorplan / f"{TOP}.gds"))
    tile = layout.cell(TOP)
    assert layout.dbu == 0.001 and sum(1 for _ in tile.each_inst()) == 8
    top, sources = build_wrapper(layout, tile, stripes)
    path = args.output / f"{TOP_MODEL}.gds"
    layout.write(str(path))
    streamed = db.Layout()
    streamed.read(str(path))
    total = verify_carrier(streamed, streamed.cell(top.name), args.inputs, stripes, pins,
                           sources=sources)
    print(f"PASS {total:,} SRAM power-pad rectangles reach the two backbone sources, no shorts")

    logic = logic_power(args.power_log)
    typ = bank_charge(args.liberties, "typ")
    fast = bank_charge(args.liberties, "fast")
    nominal = (0.088, 0.018, 2.2)
    hot = tuple(1.35 * r for r in (0.103, 0.021, 4.0))
    for activity in (0.25, 0.5):
        bank = balanced_bank(0.06 * typ["config"],
                             0.06 * (typ["membrane_read"] + typ["membrane_write"]),
                             logic[activity] / 1.2)
        print_result(f"Typical activity {activity}", estimate(stripes, bank, nominal, GATE_OHM_TYP))
    stress = balanced_bank(0.06 * 1.20 * fast["config"],
                           0.06 * 1.20 * (fast["membrane_read"] + fast["membrane_write"]),
                           logic[1.0] * 1.25 / 1.2)
    for name, options in (("48 um, center feed", {}), ("48 um, end feed", {"feed": "bottom"}),
                          ("24 um, end feed", {"feed": "bottom", "width_um": 24})):
        print_result(name, estimate(stripes, stress, hot, GATE_OHM_HOT, **options))
    write_spice(args.output / "row-feed-hot.cir", stripes, stress, hot, GATE_OHM_HOT)
    for pulse_ns in (4, 2):
        pulse = balanced_bank(1.20 * fast["config"] / pulse_ns,
                              1.20 * fast["membrane_read"] / pulse_ns, logic[1.0] * 1.25 / 1.2)
        print_result(f"{pulse_ns} ns resistive sensitivity", estimate(stripes, pulse, hot, GATE_OHM_HOT))


if __name__ == "__main__":
    main()
