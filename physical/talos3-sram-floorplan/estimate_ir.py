"""Screen distributed Metal4/TopMetal1 drop under simultaneous Talos 3 bank activity."""

import argparse
from collections import defaultdict
from pathlib import Path
import re

from check import MACROS, ROWS
from check_carrier import LEFT, RAILS, RIGHT, read_stripes

MACRO_HEIGHT = {"config": 64360, "membrane": 74870}
CORNERS = {
    "typ": ("typ_1p20V_25C", 1.20),
    "fast": ("fast_1p32V_m55C", 1.32),
}


def clock_energy(liberty, port, write):
    """Return conditional rising-clock internal energy in pJ."""
    text = liberty.read_text()
    assert "J/toggle = 1 * uW/MHz" in text
    clock = re.search(rf"pin\({port}_CLK\).*?(?=\bbus\({port}_DIN\))", text, re.S)[0]
    when = f"{port}_MEN&{port}_WEN&!{port}_REN" if write else f"{port}_MEN&!{port}_WEN&{port}_REN"
    for condition, energy in re.findall(
        r'when\s*:\s*"([^"]+)"\s*;\s*rise_power\("scalar"\)\s*\{\s*values\s*\(([^)]+)\)',
        clock,
    ):
        if "".join(condition.split()) == when:
            return float(energy)
    raise ValueError(f"Clock energy for {when} missing from {liberty}")


def bank_charge(libs, corner):
    suffix, voltage = CORNERS[corner]
    config = libs / f"{MACROS[0][1]}_{suffix}.lib"
    membrane = libs / f"{MACROS[1][1]}_{suffix}.lib"
    return {
        "config": clock_energy(config, "A", write=False) / voltage,
        "membrane_read": clock_energy(membrane, "B", write=False) / voltage,
        "membrane_write": clock_energy(membrane, "A", write=True) / voltage,
    }


def logic_power(log):
    """Read one-bank Sequential, Combinational and Clock power in mW."""
    samples = {}
    for activity, table in re.findall(r"GLOBAL_ACTIVITY (\S+)\n(.*?)(?=GLOBAL_ACTIVITY |\Z)", log.read_text(), re.S):
        groups = re.findall(r"^(?:Sequential|Combinational|Clock)\s+\S+\s+\S+\s+\S+\s+(\S+)", table, re.M)
        assert len(groups) == 3
        samples[float(activity)] = 1000 * sum(map(float, groups))
    return samples


def ladder_drops(loads, feed, resistance_per_um, second_feed=None):
    """Return mV relative to ideal feed under mA point loads, with x/y in nm."""
    assert all(position >= feed for position in loads)
    remaining = sum(loads.values())
    previous = feed
    drop = 0.0
    result = {}
    for position, current in sorted(loads.items()):
        drop += remaining * resistance_per_um * (position - previous) / 1000
        result[position] = drop
        remaining -= current
        previous = position
    if second_feed is not None:
        assert second_feed >= previous
        span = second_feed - feed
        result = {position: value - drop * (position - feed) / span
                  for position, value in result.items()}
    return result


def network(stripes, per_bank, metal, width=12, pairs=1, return_both=False, per_row=False):
    """Return worst combined supply/return loss, load group and row."""
    metal4, topmetal, via = metal
    drops = defaultdict(float)
    max_via, max_stripe = 0.0, 0.0
    banks_per_bar = 1 if per_row else len(ROWS)
    for net, rects in stripes.items():
        by_group = {"config": [], "membrane": []}
        for rect in rects:
            group = "config" if rect.center().x >= MACROS[0][2] else "membrane"
            by_group[group].append(rect.center().x)
        loads = {}
        for group, positions in by_group.items():
            current = per_bank[group] / len(positions)
            loads.update({x: current * banks_per_bar for x in positions})
        return_feed = RIGHT - 5000 if net == "VGND" and return_both else None
        horizontal = ladder_drops(loads, LEFT + 5000, topmetal / (width * pairs), return_feed)
        for group, positions in by_group.items():
            current = per_bank[group] / len(positions)
            max_stripe = max(max_stripe, current * banks_per_bar)
            max_via = max(max_via, current * banks_per_bar / (3 * pairs))
            vertical_loads = {RAILS[net] - (y + MACRO_HEIGHT[group] / 2): current for y in ROWS}
            vertical = ladder_drops(vertical_loads, 0, metal4 / 2.1)
            for row, y in enumerate(ROWS):
                if per_row:
                    # Illustrative bars with separate low-R feeds beside each SRAM row.
                    offset = 46000 if net == "VPWR" else 61000
                    vertical_drop = current * metal4 / 2.1 * abs(offset - MACRO_HEIGHT[group] / 2) / 1000
                else:
                    vertical_drop = vertical[RAILS[net] - (y + MACRO_HEIGHT[group] / 2)]
                drop = (max(horizontal[x] for x in positions) +
                        current * banks_per_bar * via / (3 * pairs) + vertical_drop)
                drops[group, row] += drop
    (group, row), worst = max(drops.items(), key=lambda item: item[1])
    return worst, group, row, max_stripe, max_via


def balanced_bank(config, membrane, logic):
    return {"config": config + logic / 2, "membrane": membrane + logic / 2}


def print_case(label, stripes, per_bank, metal, gate, **grid):
    current = len(ROWS) * sum(per_bank.values())
    drop, group, row, stripe, via = network(stripes, per_bank, metal, **grid)
    print(f"{label:35} {current:6.1f} mA  grid {drop:6.1f} mV  gate {current * gate:5.1f} mV"
          f"  total {drop + current * gate:6.1f} mV  ({group} {row}, {stripe:.2f} mA/stripe,"
          f" {via:.2f} mA/cut)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("liberties", type=Path)
    parser.add_argument("power_log", type=Path)
    parser.add_argument("floorplan_lef", type=Path)
    args = parser.parse_args()
    stripes = read_stripes(args.floorplan_lef.read_text())
    typ = bank_charge(args.liberties, "typ")
    fast = bank_charge(args.liberties, "fast")
    logic = logic_power(args.power_log)
    print("Memory pC/access:", typ, fast)
    print("One-bank logic mW at 60 MHz:", logic)
    nominal = (0.088, 0.018, 2.2)
    hot_max = tuple(1.35 * r for r in (0.103, 0.021, 4.0))
    for activity in (0.25, 0.5):
        bank = balanced_bank(0.06 * typ["config"],
                             0.06 * (typ["membrane_read"] + typ["membrane_write"]),
                             logic[activity] / 1.2)
        print_case(f"60 MHz typical, activity {activity:g}", stripes, bank, nominal, 0.20)
    stress = balanced_bank(0.06 * 1.20 * fast["config"],
                           0.06 * 1.20 * (fast["membrane_read"] + fast["membrane_write"]),
                           logic[1.0] * 1.25 / 1.2)
    print_case("60 MHz high current, one bar pair", stripes, stress, hot_max, 0.26)
    print_case("40 MHz high current, one bar pair", stripes,
               {k: v * 2 / 3 for k, v in stress.items()}, hot_max, 0.26)
    print_case("60 MHz wide feed, two-ended return", stripes, stress, hot_max, 0.26,
               width=24, return_both=True)
    print_case("60 MHz two pairs, two-ended return", stripes, stress, hot_max, 0.26,
               pairs=2, return_both=True)
    print_case("60 MHz local feeds at each row", stripes, stress, hot_max, 0.26,
               per_row=True, return_both=True)
    for duration_ns in (4, 2):
        logic_per_bank = logic[1.0] * 1.25 / 1.2
        rising = balanced_bank(1.20 * fast["config"] / duration_ns,
                               1.20 * fast["membrane_read"] / duration_ns, logic_per_bank)
        print_case(f"Rising-edge {duration_ns} ns pulse, no decap", stripes, rising, hot_max, 0.26)


if __name__ == "__main__":
    main()
