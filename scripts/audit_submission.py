"""Bind the selected routed artifact to live source and enumerate open checks."""
import hashlib
import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'reports/submission-validation'


def main():
    provenance = ROOT / 'reports/spiking-sqi-cts40/40MHz-engine/64x8/sources.sha256'
    hashes = {}
    for line in provenance.read_text().splitlines():
        expected, name = line.split()
        current = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        hashes[name] = dict(expected=expected, current=current, matches=current == expected)
    assert all(row['matches'] for row in hashes.values()), 'Live source differs from routed source'
    drc = {}
    for path in sorted((REPORT / 'klayout').glob('*.lyrdb')):
        root = ET.parse(path).getroot()
        counts = Counter(i.findtext('category').strip("'") for i in root.findall('./items/item'))
        drc[path.stem] = dict(items=sum(counts.values()), categories=dict(counts),
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    assert len(drc) == 3, 'Expected main, density, and antenna databases'
    gds = ROOT / 'build/pnr/cts40/40MHz-engine/64x8/final/gds/tt_um_kazenoko_talos2.gds'
    payload = dict(source_hashes=hashes, gds_sha256=hashlib.sha256(gds.read_bytes()).hexdigest(),
                   klayout=drc, core_clock_hz=40000000, approved_for_fabrication=False,
                   density_scope=dict(
                       standalone_tile_clean=False,
                       upstream_project_precheck_excludes_density=True,
                       reason='Tiny Tapeout adds metal fill after project precheck; final assembly must be checked.',
                       upstream_tools_commit='21568ef7dc774bfadfd3ff6793f36f8437d088b2',
                       final_assembly_density_verified=False),
                   physical_fpga_report='reports/fpga-fabricfox-batch/results.json',
                   open_checks=['Confirm Hack Club uses the post-precheck metal-fill flow and obtain final assembled-chip density DRC.',
                                'Confirm organizer submission flow, module pinout, and carrier electrical requirements.',
                                'Validate physical external SRAM and carrier wiring; FPGA-local memory replay is complete.'],
                   post_fabrication_checks=['Measure real ASIC/board power and host performance after hardware is available.'])
    (REPORT / 'results.json').write_text(json.dumps(payload, indent=2) + '\n')
    print(json.dumps(payload, indent=2))

if __name__ == '__main__':
    main()
