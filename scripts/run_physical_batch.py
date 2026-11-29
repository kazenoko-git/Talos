"""Run bounded serial chunks on one real FPGA; checkpoint actual transcripts."""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/fpga-fabricfox-batch'
parser=argparse.ArgumentParser();parser.add_argument('--board',default='fpga-4');args=parser.parse_args()
chunks=json.loads((OUT/'chunks.json').read_text());start=time.monotonic()
identity=dict(board=args.board,design='tt_um_talos2_spi456',core_clock_hz=20000000,host_spi_hz=250000,
 image_sha256=hashlib.sha256((ROOT/'test/fixtures/shared64x8.bin').read_bytes()).hexdigest(),
 manifest_sha256=hashlib.sha256((OUT/'episodes.json').read_bytes()).hexdigest(),
 bitstream_sha256=hashlib.sha256((ROOT/'build/fpgas-online/talos.bin').read_bytes()).hexdigest())
(OUT/'run.json').write_text(json.dumps(identity,indent=2)+'\n')
for chunk in chunks:
 source=ROOT/chunk['source'];assert hashlib.sha256(source.read_bytes()).hexdigest()==chunk['source_sha256']
 transcript=OUT/'transcripts'/f"{chunk['index']:03}.log"
 # Skip only a complete same-source chunk previously captured for this dataset.
 tag=OUT/'transcripts'/f"{chunk['index']:03}.json"
 if tag.exists() and transcript.exists():
  cached=json.loads(tag.read_text())
  if cached.get('source_sha256')==chunk['source_sha256'] and cached.get('manifest_sha256')==identity['manifest_sha256']:
   assert cached['transcript_sha256']==hashlib.sha256(transcript.read_bytes()).hexdigest()
   print('Reused',chunk['index'],flush=True);continue
 subprocess.run([sys.executable,str(ROOT/'scripts/remote_fpga_repl.py'),args.board,str(source),
                 '--timeout','180','--output',str(transcript)],check=True,stdout=subprocess.DEVNULL)
 raw=transcript.read_bytes()
 marker=f"TALOS_BATCH_CHUNK_OK {chunk['index']} {len(chunk['episode_indices'])}".encode()
 assert marker in raw and raw.count(b'TALOS_BATCH_CASE ')==len(chunk['episode_indices'])
 tag.write_text(json.dumps(dict(source_sha256=chunk['source_sha256'],manifest_sha256=identity['manifest_sha256'],
                                transcript_sha256=hashlib.sha256(raw).hexdigest()),indent=2)+'\n')
 done=sum(len(c['episode_indices']) for c in chunks[:chunk['index']+1])
 print(f"Verified {done}/704 episodes, chunk {chunk['index']+1}/{len(chunks)}, {time.monotonic()-start:.1f}s",flush=True)
identity.update(wall_seconds=time.monotonic()-start,complete=True,episodes=704,steps=51392)
(OUT/'run.json').write_text(json.dumps(identity,indent=2)+'\n')
