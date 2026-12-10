"""Check a post-power-gate CMOS5L carrier model against the streamed SRAM tile."""

import argparse
from pathlib import Path
import re
import sys

import klayout.db as db

from check import CORE, MACROS, TOP, VGND, VPWR, extract_metal_nets, nm, read_macro

WRAPPER = "talos3_carrier_power_model"
# The public CMOS5L carrier build uses 12 um bars with 3 um spacing.
# The assigned slot is unknown, so the pair's y position is a model parameter.
RAILS = {"VPWR": 460000, "VGND": 475000}
LEFT, RIGHT = -20000, 1740000
RAIL_HALF = 6000
CUT_HALF = 210
CUT_OFFSETS = (-840, 0, 840)
PORTS = {"VPWR": VPWR, "VGND": VGND}


def read_stripes(lef):
    stripes = {}
    for net in RAILS:
        text = re.search(rf"^PIN {net}$\s*(.*?)^END {net}$", lef, re.M | re.S)[1]
        assert set(re.findall(r"LAYER (\w+)", text)) == {"Metal4"}
        stripes[net] = [db.Box(*map(nm, match.split())) for match in
                        re.findall(r"^RECT ([^;]+);$", text, re.M)]
    return stripes


def populate_carrier(layout, top, tile, stripes, fault=None):
    top.insert(db.CellInstArray(tile.cell_index(), db.Trans()))
    for net, y in RAILS.items():
        bar = db.Box(LEFT, y - RAIL_HALF, RIGHT, y + RAIL_HALF)
        top.shapes(layout.layer(126, 0)).insert(bar)
        top.shapes(layout.layer(126, 2)).insert(db.Box(LEFT, y - RAIL_HALF, 0, y + RAIL_HALF))
        top.shapes(layout.layer(126, 25)).insert(db.Text(f"CARRIER_{net}", db.Trans(LEFT + 5000, y)))
        for stripe in stripes[net]:
            if fault == "open" and net == "VPWR" and stripe.center().x < MACROS[0][2]:
                continue
            for offset in CUT_OFFSETS:
                point = db.Point(stripe.center().x, y + offset)
                cut = db.Box(point, point).enlarged(CUT_HALF)
                assert cut.enlarged(100).inside(stripe)
                assert cut.enlarged(420).inside(bar)
                assert all(coordinate % 5 == 0 for coordinate in
                           (cut.left, cut.bottom, cut.right, cut.top))
                top.shapes(layout.layer(125, 0)).insert(cut)
    if fault == "short":
        point = db.Point(stripes["VPWR"][0].center().x, RAILS["VGND"])
        top.shapes(layout.layer(125, 0)).insert(db.Box(point, point).enlarged(CUT_HALF))


def verify_carrier(layout, top, inputs, stripes, pins, verbose=False, sources=None):
    tile = layout.cell(TOP)
    net_at = extract_metal_nets(layout, top, carrier=True)
    if sources is None:
        sources = {net: db.Point(LEFT + 5000, y) for net, y in RAILS.items()}
    source = {net: net_at(point, 126) for net, point in sources.items()}
    assert source["VPWR"] != source["VGND"], "Carrier VPWR and VGND short"
    signals = {net_at(point) for point in pins}
    assert len(signals) == len(pins), "Signal terminals shorted"
    assert signals.isdisjoint(source.values()), "Carrier rail shorts to signal"

    for net, rects in stripes.items():
        for stripe in rects:
            for y in (CORE.bottom + 500, CORE.top - 500):
                assert net_at(db.Point(stripe.center().x, y)) == source[net], (
                    f"Disconnected carrier stripe {net} at x={stripe.center().x}"
                )

    total = 0
    for inst in tile.each_inst():
        _, _, pads = read_macro((inputs / f"{inst.cell.name}.lef").read_text())
        counts = {}
        for net, names in PORTS.items():
            for name in names:
                assert all(net_at(inst.trans * rect.center()) == source[net] for rect in pads[name]), (
                    f"{inst.cell.name} {inst.trans} {name} disconnected from carrier {net}"
                )
                counts[name] = len(pads[name])
        if verbose:
            print(f"{inst.cell.name} {inst.trans}: {counts}")
        total += sum(counts.values())
    assert total == 1128
    return total


def write_openroad_model(source, output, stripes):
    """Add the modeled carrier conductors to an analysis copy of the tile DEF."""
    data = source.read_text()
    for net, y in RAILS.items():
        use = "POWER" if net == "VPWR" else "GROUND"
        port = (f"    - {net} + NET {net} + DIRECTION INOUT + USE {use}\n"
                f"      + PORT\n        + LAYER TopMetal1 "
                f"( {LEFT} {y - RAIL_HALF} ) ( 0 {y + RAIL_HALF} )\n"
                "        + FIXED ( 0 0 ) N ;")
        data = re.sub(rf"^    - {net} \+ NET .*? ;$", lambda _: port, data, count=1, flags=re.M | re.S)
        match = re.search(rf"^    - {net} \( PIN {net} \).*? ;$", data, re.M | re.S)
        carrier = [f"      NEW TopMetal1 {2 * RAIL_HALF} + SHAPE STRIPE "
                   f"( {LEFT} {y} 0 ) ( {RIGHT} {y} 0 )"]
        for stripe in stripes[net]:
            for offset in CUT_OFFSETS:
                carrier.append(f"      NEW Metal4 0 + SHAPE STRIPE "
                               f"( {stripe.center().x} {y + offset} ) TopVia1EWNS")
        data = data[:match.end()-2] + "\n" + "\n".join(carrier) + " ;" + data[match.end():]
    outline = f"DIEAREA ( {LEFT} 0 ) ( {RIGHT} 710640 ) ;"
    data = re.sub(r"^DIEAREA .* ;$", outline, data, flags=re.M)
    (output / "openroad_carrier.def").write_text(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("floorplan", type=Path)
    parser.add_argument("output", type=Path, help="carrier model GDS path")
    args = parser.parse_args()
    sys.path.insert(0, str(args.inputs.resolve()))
    from pin_check import parse_def

    template = parse_def(args.inputs / "cmos5l-8x4.def")
    pins = [db.Box(*r).center() for _, *r in template.pins.values()]
    stripes = read_stripes((args.floorplan / f"{TOP}.lef").read_text())
    original = args.floorplan / f"{TOP}.gds"
    for fault, expected in (("open", "Disconnected carrier stripe"),
                            ("short", "Carrier VPWR and VGND short"), (None, None)):
        layout = db.Layout()
        layout.read(str(original))
        tile = layout.cell(TOP)
        assert layout.dbu == 0.001 and sum(1 for _ in tile.each_inst()) == 8
        for layer in (125, 126):
            assert db.Region(tile.begin_shapes_rec(layout.layer(layer, 0))).is_empty()
        top = layout.create_cell(WRAPPER)
        populate_carrier(layout, top, tile, stripes, fault)
        if fault:
            try:
                verify_carrier(layout, top, args.inputs, stripes, pins)
            except AssertionError as error:
                assert str(error).startswith(expected), str(error)
                print(f"PASS detected injected carrier {fault}: {error}")
            else:
                raise AssertionError(f"Undetected injected carrier {fault}")
        else:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            layout.write(str(args.output))
            streamed = db.Layout()
            streamed.read(str(args.output))
            count = verify_carrier(streamed, streamed.cell(WRAPPER), args.inputs, stripes, pins, verbose=True)
            write_openroad_model(args.floorplan / f"{TOP}.def", args.output.parent, stripes)
            print(f"PASS two distinct carrier rails, {sum(map(len, stripes.values()))} tile stripes, "
                  f"{count:,} connected power-pad rectangles across eight SRAMs, "
                  f"and {len(pins)} isolated signal terminals")


if __name__ == "__main__":
    main()
