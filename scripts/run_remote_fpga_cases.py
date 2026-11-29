"""Replay the selected physical FPGA sequentially, retaining each transcript."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--board',default='fpga-4')
args=parser.parse_args()
manifest=json.loads((ROOT/'build/fpgas-online/cases/manifest.json').read_text())
for row in manifest:
    source=ROOT/row['source']
    transcript=ROOT/'build/fpgas-online/physical-cases'/f"{row['index']:02}.log"
    subprocess.run([sys.executable,str(ROOT/'scripts/remote_fpga_repl.py'),args.board,str(source),
                    '--timeout','900','--output',str(transcript)],check=True,stdout=subprocess.DEVNULL)
    raw=transcript.read_bytes()
    assert b'TALOS_CASE_OK' in raw and b'TALOS_FINAL_STATE_OK' in raw
    print('Verified',row['index'],row['task'],flush=True)
