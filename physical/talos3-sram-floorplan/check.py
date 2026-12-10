"""Build and check the Talos 3 macro-only floorplan. Coordinates are in nm."""

import argparse
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
import re
import sys

import klayout.db as db

TOP = "talos3_sram_floorplan"
TECH = "ihp-sg13cmos5l"
CORE = db.Box(2880, 3780, 1721280, 706860)
IO = db.Box(9600, 419580, 411840, 703080)
HALO = 10000
ROWS = (26460, 124740, 223020, 321300)
VPWR = ("VDD!", "VDDARRAY!")
VGND = ("VSS!",)
MACROS = (
    ("config", "RM_IHPSG13_1P_64x64_c2_bm_bist", 896640, 4),
    ("membrane", "RM_IHPSG13_2P_64x22_c2_bm_bist", 343680, 3),
)


@dataclass
class Sram:
    name: str
    master: str
    x: int
    y: int
    bounds: db.Box
    pads: dict


def nm(value):
    return round(float(value) * 1000)


def read_macro(lef):
    size = re.search(r"SIZE (\S+) BY (\S+)", lef)
    width, height = map(nm, size.groups())
    pads = {}
    for pin in (*VPWR, *VGND):
        text = re.search(rf"^  PIN {re.escape(pin)}\s*$(.*?)^  END {re.escape(pin)}$",
                         lef, re.M | re.S)[1]
        assert set(re.findall(r"LAYER (\w+)", text)) == {"Metal4"}
        pads[pin] = [db.Box(*map(nm, rect.split())) for rect in
                     re.findall(r"RECT\s+([^;]+);", text)]
    return width, height, pads


def place_srams(layout, top, inputs):
    placements = []
    for kind, master, x, _ in MACROS:
        layout.read(str(inputs / f"{master}.gds"))
        cell = layout.cell(master)
        width, height, pads = read_macro((inputs / f"{master}.lef").read_text())
        for bank, y in enumerate(ROWS):
            offset = db.Vector(x, y)
            bounds = db.Box(0, 0, width, height).moved(offset)
            top.insert(db.CellInstArray(cell.cell_index(), db.Trans(offset)))
            assert cell.bbox().moved(offset).inside(bounds.enlarged(HALO))
            placements.append(Sram(f"{kind}_{bank}", master, x, y, bounds,
                                   {k: [r.moved(offset) for r in v] for k, v in pads.items()}))
    for inst in placements:
        assert inst.bounds.enlarged(HALO).inside(CORE)
        assert not inst.bounds.enlarged(HALO).touches(IO)
    for a, b in combinations(placements, 2):
        assert not a.bounds.enlarged(HALO).touches(b.bounds.enlarged(HALO))
    return placements


def stripes_for_stack(instance, stride):
    # Only choose x intervals common to the peripheral and array supply pads.
    supply = {(r.left, r.right) for r in instance.pads["VDD!"]}
    array = {(r.left, r.right) for r in instance.pads["VDDARRAY!"]}
    power = sorted(supply & array)[::stride]
    ground = sorted({(r.left, r.right) for r in instance.pads["VSS!"]})
    result = {"VPWR": [], "VGND": []}
    for left, right in power:
        neighbor = min(ground, key=lambda r: abs(r[0] - left))
        for net, (low, high) in zip(result, ((left, right), neighbor)):
            center = (low + high) // 2
            assert low <= center - 1050 and center + 1050 <= high
            result[net].append(db.Box(center - 1050, CORE.bottom, center + 1050, CORE.top))
    return result


def extract_metal_nets(layout, top, carrier=False):
    extractor = db.LayoutToNetlist(top.name, layout.dbu)
    metal_ids = (8, 10, 30, 50, 126) if carrier else (8, 10, 30, 50)
    metals = {}
    for layer in metal_ids:
        metal = db.Region(top.begin_shapes_rec(layout.layer(layer, 0)))
        extractor.register(metal, f"M{layer}")
        extractor.connect(metal)
        metals[layer] = metal
    for via_id, lower, upper in zip((19, 29, 49, 125), metal_ids, metal_ids[1:]):
        via = db.Region(top.begin_shapes_rec(layout.layer(via_id, 0)))
        extractor.register(via, f"V{via_id}")
        extractor.connect(via, metals[lower])
        extractor.connect(via, metals[upper])
    extractor.extract_netlist()

    def net_at(point, layer=50):
        net = extractor.probe_net(metals[layer], point)
        assert net is not None, f"No extracted metal at {point} on GDS layer {layer}"
        return net.cluster_id

    return net_at


def verify_streamed_gds(gds, stripes, placements, pins):
    layout = db.Layout()
    layout.read(str(gds))
    top = layout.cell(TOP)
    assert sum(1 for _ in top.each_inst()) == 8
    net_at = extract_metal_nets(layout, top)

    expected = {
        key: {net_at(db.Point(r.center().x, CORE.top - 500)) for r in rects}
        for key, rects in stripes.items()
    }
    assert expected["VPWR"].isdisjoint(expected["VGND"]), "VPWR and VGND short"
    signal_nets = {net_at(rect.center()) for rect in pins.values()}
    assert len(signal_nets) == len(pins), "Signal terminals shorted"
    assert signal_nets.isdisjoint(set.union(*expected.values())), "Signal-to-power short"
    pad_count = 0
    for inst in placements:
        counts = {}
        for net, pin_names in (("VPWR", VPWR), ("VGND", VGND)):
            for name in pin_names:
                landings = [
                    db.Point(stripe.center().x, pad.center().y)
                    for stripe in stripes[net] for pad in inst.pads[name]
                    if pad.left <= stripe.left and stripe.right <= pad.right
                ]
                assert landings, f"{inst.name} {name} has no power landing"
                assert all(net_at(p) in expected[net] for p in landings)
                pads = inst.pads[name]
                assert all(net_at(pad.center()) in expected[net] for pad in pads), (
                    f"{inst.name} {name} has a power pad disconnected from the exported stripes"
                )
                counts[name] = (len(landings), len(pads))
                pad_count += len(pads)
        print(f"{inst.name} (direct stripe contacts, connected pad rectangles) {counts}")
    print(f"PASS all {pad_count:,} SRAM power-pad rectangles reach exported stripes")


def write_floorplan(template, template_text, output, top, placements, stripes, pins):
    def um(number):
        return f"{number / 1000:.3f}"

    lef = ["VERSION 5.8 ;", f"MACRO {TOP}", "CLASS BLOCK ;", "ORIGIN 0 0 ;",
           f"SIZE {um(template.die_width)} BY {um(template.die_height)} ;"]
    for name, rects in {**{k: [v] for k, v in pins.items()}, **stripes}.items():
        lef += [f"PIN {name}", "PORT", "LAYER Metal4 ;"]
        lef += ["RECT " + " ".join(map(um, (r.left, r.bottom, r.right, r.top))) + " ;"
                for r in rects]
        lef += ["END", f"END {name}"]
    (output / f"{TOP}.lef").write_text("\n".join([*lef, f"END {TOP}", "END LIBRARY", ""]))

    data = re.sub(r"^DESIGN \S+ ;", f"DESIGN {TOP} ;", template_text, flags=re.M)
    components = [f"COMPONENTS {len(placements)} ;"]
    for inst in placements:
        components.append(f"    - {inst.name} {inst.master} + FIXED ( {inst.x} {inst.y} ) N ;")
    regions = ["END COMPONENTS", "REGIONS 1 ;",
               f"    - programmable_io ( {IO.left} {IO.bottom} ) ( {IO.right} {IO.top} ) ;",
               "END REGIONS"]
    power_ports = []
    power_nets = []
    for net, rects in stripes.items():
        use = "POWER" if net == "VPWR" else "GROUND"
        power_ports.append(f"    - {net} + NET {net} + DIRECTION INOUT + USE {use}")
        for r in rects:
            power_ports.extend(["      + PORT",
                f"        + LAYER Metal4 ( {r.left} {r.bottom} ) ( {r.right} {r.top} )",
                "        + FIXED ( 0 0 ) N"])
        power_ports[-1] += " ;"
        pins_for_net = VPWR if net == "VPWR" else VGND
        terms = " ".join(f"( {inst.name} {pin} )" for inst in placements for pin in pins_for_net)
        power_nets.append(f"    - {net} ( PIN {net} ) {terms} + USE {use}")
        for index, r in enumerate(rects):
            route = "+ ROUTED" if index == 0 else "NEW"
            x = r.center().x
            power_nets.append(f"      {route} Metal4 2100 + SHAPE STRIPE ( {x} {r.bottom} 0 )"
                              f" ( {x} {r.top} 0 )")
        power_nets[-1] += " ;"
    data = data.replace("PINS 43 ;", "\n".join([*components, *regions, "PINS 45 ;"]))
    data = data.replace("END PINS", "\n".join([*power_ports, "END PINS"]))
    data = re.sub(r"SPECIALNETS 2 ;.*?END SPECIALNETS",
                  "\n".join(["SPECIALNETS 2 ;", *power_nets, "END SPECIALNETS"]), data, flags=re.S)
    (output / f"{TOP}.def").write_text(data)

    layout = top.layout()
    for rect in [*pins.values(), *stripes["VPWR"], *stripes["VGND"]]:
        for datatype in (0, 2):
            top.shapes(layout.layer(50, datatype)).insert(rect)
    top.shapes(layout.layer(189, 4)).insert(db.Box(0, 0, template.die_width, template.die_height))
    layout.write(str(output / f"{TOP}.gds"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="pinned template DEF, macro views and precheck modules")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.inputs.resolve()))
    from pin_check import parse_def, pin_check

    args.output.mkdir(parents=True, exist_ok=True)
    path = args.inputs / "cmos5l-8x4.def"
    template = parse_def(path)
    assert (template.die_width, template.die_height) == (1724160, 710640)
    pins = {name: db.Box(*r) for name, (_, *r) in template.pins.items()}
    assert all(IO.left < r.left < r.right < IO.right and r.bottom >= IO.top for r in pins.values())

    layout = db.Layout()
    layout.dbu = 0.001
    top = layout.create_cell(TOP)
    placements = place_srams(layout, top, args.inputs)
    stripes = {"VPWR": [], "VGND": []}
    for (kind, _, _, stride) in MACROS:
        group = stripes_for_stack(next(p for p in placements if p.name == f"{kind}_0"), stride)
        for net, rects in group.items():
            stripes[net].extend(rects)
    for a, b in combinations([*stripes["VPWR"], *stripes["VGND"]], 2):
        assert not a.touches(b)
    write_floorplan(template, path.read_text(), args.output, top, placements, stripes, pins)

    output = args.output / TOP
    gds, lef = output.with_suffix(".gds"), output.with_suffix(".lef")
    pin_check(str(gds), str(lef), str(path), TOP, False, TECH)
    print(f"PASS upstream Tiny Tapeout pin check: {len(pins)} signal terminals, "
          f"{len(stripes['VPWR'])} VPWR and {len(stripes['VGND'])} VGND stripes")
    verify_streamed_gds(gds, stripes, placements, pins)
    print(f"PASS streamed metal connectivity and SRAM clearance, I/O reserve {IO.area()/1e6:,.0f} um^2")


if __name__ == "__main__":
    main()
