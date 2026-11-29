"""Apply Talos's explicit 3.3 V contract after Tiny Tapeout generates pin/size config.

The generated user_config overrides src/config.json; explicitly select the
verified 3.3 V timing libraries after generating the pin configuration.
Run tt_tool.py --create-user-config --pdk gf180mcuD first; harden afterward.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    user_path = ROOT / "src/user_config.json"
    user = json.loads(user_path.read_text())
    supply = json.loads((ROOT / "config/gf180-3v3.json").read_text())
    base = json.loads((ROOT / "src/config.json").read_text())
    assert user["DESIGN_NAME"] == "tt_um_kazenoko_talos2"
    assert len(user["VERILOG_FILES"]) == 6
    area = user["DIE_AREA"]
    if isinstance(area, str):
        area = [float(value) for value in area.split()]
    assert area == [0, 0, 711.2, 325.36], area
    assert user["RT_MAX_LAYER"] == "Metal4"
    assert base["CLOCK_PERIOD"] == 37.037
    assert base["RSZ_CORNERS"] == ["max_ss_125C_3v00"]
    assert supply["VDD_PIN_VOLTAGE"] == 3.3
    assert len(supply["STA_CORNERS"]) == 9
    assert all(c.endswith(("3v30", "3v00", "3v60")) for c in supply["STA_CORNERS"])
    assert all("5v00" not in str(v) for v in supply.values())
    user.update(supply)
    user_path.write_text(json.dumps(user, indent=2) + "\n")
    print("Talos 2: 2x2 GF180, 27 MHz, 3.3 V libraries, nine timing corners")


if __name__ == "__main__":
    main()
