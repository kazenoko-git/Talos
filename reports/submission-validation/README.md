# Submission validation — 27 November 2026

The default submission wrapper now instantiates 64×8, cache off, quad SPI. `info.yaml` declares a 2×2, 40 MHz target and the four quad data pins. All six live RTL files match the source SHA-256 values of the selected routed 40 MHz layout, including its wrapper. No reroute is needed for the parameter-order-only source alignment.

The default wrapper, rather than a directly instantiated core, passed the 22-episode shared-image replay: every spike bitmap and all 64 membrane values matched the scalar software model. The pin-mapping test includes full image upload/readback through host SPI. Command:

```sh
SHARED_WRAPPER=1 SHARED_REPORT=build/submission-wrapper/results.json .venv/bin/python -m pytest -q test/test_shared_image_rtl.py
```

## Additional KLayout checks

Ran the installed GF180MCU D KLayout deck against the selected routed GDS, with FEOL, BEOL, connectivity, off-grid, antenna, and density enabled. PDK revision: `54435919abffb937387ec956209f9cf5fd2dfbee`; KLayout Python package 0.30.14 was installed for the runner, while the layout engine is KLayout 0.30.7 from the existing LibreLane bundle. Invocation inside the existing `talos-pnr` VM:

```sh
~/librelane-bundle/squashfs-root/entrypoint ~/talos-tools/bin/python ~/.ciel/gf180mcuD/libs.tech/klayout/tech/drc/run_drc.py --path=$HOME/pnr/edge40/64x8/runs/wokwi/final/gds/tt_um_kazenoko_talos2.gds --variant=D --run_dir=$HOME/pnr/signoff-klayout --topcell=tt_um_kazenoko_talos2 --thr=4 --run_mode=deep --density --antenna
```

| Check | Result |
|---|---|
| Main geometry/connectivity/off-grid deck | 0 reported items |
| Antenna | 0 reported items |
| Density | 5 items: M2.4, M3.4, M4.4, M5.4, MT.3 |

Each density item requires greater than 30% metal coverage across the die. This run treats the standalone tile GDS as the complete design. Resolve how the shuttle supplies fill and recheck the assembled chip; the isolated tile is **not a clean full-density signoff**. No density exceptions were silently disabled and no unverified fill was added. Raw databases/logs and source/GDS hashes are retained here. Regenerate the source/artifact audit with `.venv/bin/python scripts/audit_submission.py`.

Update, 28 November: the pinned official Tiny Tapeout GF180 project precheck
explicitly excludes density because fill is added after project precheck.
See [the fabrication handoff](../../docs/fabrication.md#density-what-still-needs-to-happen)
for the upstream source, measured drawn-metal coverage and final assembly
checks. The five archived density findings remain unchanged; a passing project
precheck does not certify assembled-chip density.

## Power evidence

The prior routed flow's nominal extracted `report_power` estimates **23.468 mW** at 40 MHz, 5 V, 25 °C: sequential 13.588 mW, clock 9.289 mW, combinational 0.592 mW. This is a tool estimate using assumed activity, not a task-driven waveform or physical measurement. SRAM, pads, host, regulators and level conversion are excluded. It is not evidence for a microwatt system. The raw report is `power/nominal.rpt`.

## Hardware handoff

The Linux SPI replay program compiled in the Linux VM with C99 and `-Wall -Wextra -Werror`; its usage path was checked. The existing portable driver register-model tests passed. No SPI device was opened and no physical replay is claimed. See [hardware validation](../../hardware/validation.md) for wiring prerequisites and commands.

`.venv/bin/python scripts/package_hardware_validation.py` creates a deterministic source/image/host-tool archive with a hash manifest. It is **not** a board-specific bitstream, a completed carrier PCB, or a fabrication submission. Those remain dependent on the selected remote board, final module specification and shuttle flow.
