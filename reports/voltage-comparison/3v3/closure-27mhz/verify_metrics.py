#!/usr/bin/env python3
"""Independent acceptance validator for 3.3 V 27 MHz LibreLane config and metrics."""

from __future__ import annotations

import argparse
import fnmatch
import json
import math
import sys
from pathlib import Path

EXPECTED_CORNERS = [
    "nom_tt_025C_3v30",
    "nom_ss_125C_3v00",
    "nom_ff_n40C_3v60",
    "min_tt_025C_3v30",
    "min_ss_125C_3v00",
    "min_ff_n40C_3v60",
    "max_tt_025C_3v30",
    "max_ss_125C_3v00",
    "max_ff_n40C_3v60",
]

EXPECTED_LIBS = {
    "*_tt_025C_3v30": "gf180mcu_fd_sc_mcu7t5v0__tt_025C_3v30.lib",
    "*_ss_125C_3v00": "gf180mcu_fd_sc_mcu7t5v0__ss_125C_3v00.lib",
    "*_ff_n40C_3v60": "gf180mcu_fd_sc_mcu7t5v0__ff_n40C_3v60.lib",
}

VIOLATION_CORNER_KEYS = [
    "TIMING_VIOLATION_CORNERS",
    "SETUP_VIOLATION_CORNERS",
    "HOLD_VIOLATION_CORNERS",
    "MAX_SLEW_VIOLATION_CORNERS",
    "MAX_CAP_VIOLATION_CORNERS",
]


def _is_valid_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _matches_all_corners(patterns: object, corners: list[str]) -> list[str]:
    if not isinstance(patterns, list) or not patterns:
        return corners
    return [
        corner
        for corner in corners
        if not any(isinstance(pat, str) and pat and fnmatch.fnmatch(corner, pat) for pat in patterns)
    ]


def validate_resolved_config(resolved: dict[str, object]) -> list[str]:
    """Validate voltage libraries, target period, and 9-corner checker enforcement."""
    errors: list[str] = []

    clock_period = resolved.get("CLOCK_PERIOD")
    if clock_period != 37.037:
        errors.append(f"CLOCK_PERIOD expected 37.037, got {clock_period!r}")

    max_trans = resolved.get("MAX_TRANSITION_CONSTRAINT")
    if max_trans != 2.8:
        errors.append(f"MAX_TRANSITION_CONSTRAINT expected 2.8, got {max_trans!r}")

    rsz_corners = resolved.get("RSZ_CORNERS")
    if rsz_corners != ["max_ss_125C_3v00"]:
        errors.append(f"RSZ_CORNERS expected ['max_ss_125C_3v00'], got {rsz_corners!r}")

    sta_corners = resolved.get("STA_CORNERS")
    if not isinstance(sta_corners, list) or set(sta_corners) != set(EXPECTED_CORNERS) or len(sta_corners) != 9:
        errors.append(f"STA_CORNERS does not match the 9 expected 3.3V corners: {sta_corners!r}")

    libs = resolved.get("LIB")
    if not isinstance(libs, dict):
        errors.append(f"LIB missing or not a mapping: {libs!r}")
    else:
        for pattern, expected_suffix in EXPECTED_LIBS.items():
            entries = libs.get(pattern)
            if not isinstance(entries, list) or not any(str(p).endswith(expected_suffix) for p in entries):
                errors.append(f"LIB[{pattern!r}] missing {expected_suffix}: {entries!r}")

    for key in VIOLATION_CORNER_KEYS:
        uncovered = _matches_all_corners(resolved.get(key), EXPECTED_CORNERS)
        if uncovered:
            errors.append(f"{key}={resolved.get(key)!r} leaves corners unchecked: {uncovered}")

    return errors


def validate_metrics(metrics: dict[str, object]) -> list[str]:
    """Validate global signoff checks and all 9 timing/DRC corner metrics."""
    errors: list[str] = []

    zero_checks = [
        "design__max_slew_violation__count",
        "design__max_cap_violation__count",
        "design__max_fanout_violation__count",
        "route__drc_errors",
        "magic__drc_error__count",
        "route__antenna_violation__count",
        "antenna__violating__nets",
        "antenna__violating__pins",
        "design__lvs_error__count",
    ]
    for key in zero_checks:
        val = metrics.get(key)
        if not _is_valid_number(val):
            errors.append(f"Missing or non-numeric metric: {key}")
        elif val != 0:
            errors.append(f"Expected {key} == 0, got {val}")

    for key in ("timing__setup__ws", "timing__hold__ws"):
        val = metrics.get(key)
        if not _is_valid_number(val):
            errors.append(f"Missing or non-numeric metric: {key}")
        elif val < 0.0:
            errors.append(f"Negative worst slack {key} = {val}")

    for corner in EXPECTED_CORNERS:
        for slack_prefix in ("timing__setup__ws__corner", "timing__hold__ws__corner"):
            key = f"{slack_prefix}:{corner}"
            val = metrics.get(key)
            if not _is_valid_number(val):
                errors.append(f"Missing or non-numeric corner metric: {key}")
            elif val < 0.0:
                errors.append(f"Negative corner slack {key} = {val}")

        for viol_prefix in (
            "design__max_slew_violation__count__corner",
            "design__max_cap_violation__count__corner",
            "design__max_fanout_violation__count__corner",
        ):
            key = f"{viol_prefix}:{corner}"
            val = metrics.get(key)
            if not _is_valid_number(val):
                errors.append(f"Missing or non-numeric corner metric: {key}")
            elif val != 0:
                errors.append(f"Nonzero corner violation {key} = {val}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolved", type=Path, required=True, help="Path to resolved.json")
    parser.add_argument("--metrics", type=Path, required=True, help="Path to final metrics.json")
    args = parser.parse_args()

    resolved = json.loads(args.resolved.read_text(encoding="utf-8"))
    metrics = json.loads(args.metrics.read_text(encoding="utf-8"))

    errors = []
    errors.extend(validate_resolved_config(resolved))
    errors.extend(validate_metrics(metrics))

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("VALIDATION PASSED: all 9 corners enforced in resolved config; all setup/hold >= 0 and all slew/cap/fanout/DRC/antenna/LVS == 0.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
