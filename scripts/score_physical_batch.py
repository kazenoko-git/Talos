"""Check each captured physical spike/state and compare task accuracy to software."""
import hashlib,json,re,struct
from collections import defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fpga-fabricfox-batch'
manifest=json.loads((OUT/'episodes.json').read_text());chunks=json.loads((OUT/'chunks.json').read_text())
readouts=json.loads((ROOT/'test/fixtures/shared64x8_readouts.json').read_text())
image=(ROOT/'test/fixtures/shared64x8.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()==manifest['image_sha256']
thresholds=np.array([struct.unpack_from('<H',image,512+8*i)[0] for i in range(64)])
records={};transcript_hashes={}
for chunk in chunks:
 path=OUT/'transcripts'/f"{chunk['index']:03}.log"
 raw=path.read_bytes();text=raw.decode(errors='replace')
 assert f"TALOS_BATCH_CHUNK_OK {chunk['index']} {len(chunk['episode_indices'])}" in text
 for match in re.finditer(r'TALOS_BATCH_CASE\s+(\d+)\s+(\d+)\s+([01])\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)',text):
  c,index,prediction=map(int,match.group(1,2,3));assert c==chunk['index'] and index in chunk['episode_indices']
  assert index not in records;records[index]=(prediction,*match.group(4,5,6))
 assert all(i in records for i in chunk['episode_indices'])
 transcript_hashes[str(path.relative_to(ROOT))]=hashlib.sha256(raw).hexdigest()
assert len(records)==len(manifest['episodes'])
def classify(row,spikes_hex,query_hex):
 raw=bytes.fromhex(spikes_hex);assert len(raw)==73*8
 hist=np.array([[(int.from_bytes(raw[t*8:t*8+8],'little')>>i)&1 for i in range(64)] for t in range(73)])
 counts=hist[:72].sum(0);state=np.array(struct.unpack('<64h',bytes.fromhex(query_hex)))
 task='delayed_xor' if row['task'].startswith('delayed_xor') else row['task'];r=readouts[task]
 if r['kind']=='spike':return int(hist[-1,r['neuron']])
 if r['kind']=='order':a,b=r['neurons'];return int(counts[b]>counts[a])
 if r['kind']=='coincidence':
  a,b=r['neurons'];x,y=hist[:72,a].astype(bool),hist[:72,b].astype(bool)
  return int(np.any(x&y) or np.any(x[1:]&y[:-1]) or np.any(x[:-1]&y[1:]))
 x=np.r_[state/thresholds,counts/72]
 return int(((x-r['mean'])/r['scale']@np.array(r['weights'])+r['bias'])>=.5)
rows=[];accuracy=defaultdict(lambda:dict(episodes=0,fpga_correct=0,software_correct=0,matching_predictions=0))
for expected in manifest['episodes']:
 pred,spikes,query,final=records[expected['index']]
 assert spikes==expected['expected_spikes_hex'],expected['index']
 assert query==expected['query_membrane_hex'],expected['index']
 assert final==expected['final_membrane_hex'],expected['index']
 actual=classify(expected,spikes,query);software=classify(expected,expected['expected_spikes_hex'],expected['query_membrane_hex'])
 assert actual==software
 if expected['task'].startswith('delayed_xor'):assert pred==actual==expected['software_xor_output']
 key=expected['task'];a=accuracy[key];a['episodes']+=1;a['fpga_correct']+=actual==expected['label'];a['software_correct']+=software==expected['label'];a['matching_predictions']+=actual==software
 rows.append(dict(index=expected['index'],task=key,label=expected['label'],fpga_prediction=actual,software_prediction=software,
                  spike_history_hex=spikes,query_membrane_hex=query,final_membrane_hex=final))
run=json.loads((OUT/'run.json').read_text());assert run.get('complete')
finish=(OUT/'finish.log').read_bytes()
config_sha=hashlib.sha256(image[:1024]).hexdigest()
assert ('TALOS_CONFIGURATION_OK 1024 '+config_sha).encode() in finish
assert b'TALOS_BATCH_FINISHED_CLOCK_STOPPED' in finish
payload=dict(run=run,image_sha256=manifest['image_sha256'],episodes=len(rows),steps=len(rows)*73,
 exact_spikes=True,exact_query_membranes=True,exact_final_membranes=True,
 matching_predictions=sum(r['fpga_prediction']==r['software_prediction'] for r in rows),accuracy=dict(accuracy),
 configuration_unchanged=True,configuration_sha256=config_sha,board_clock_stopped=True,
 transcript_sha256=transcript_hashes,results=rows,
 scope='Real FPGA at SDK-reported 20 MHz with FPGA-local serial/SQI memory; no external SRAM or ASIC power claim.')
(OUT/'results.json').write_text(json.dumps(payload,indent=2)+'\n')
for task,a in accuracy.items():print(task,a)
print('Exact agreement:',len(rows),'episodes;',payload['steps'],'steps')
