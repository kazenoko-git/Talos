"""Prepare a fresh 704-episode physical holdout, without fitting the image."""
import hashlib
import json
import struct
from pathlib import Path
import numpy as np
from scripts.compare_spiking_harder import dataset
from scripts.generate_shared_rtl_batch import generate
from scripts.prepare_full_xor_rtl import parameters, states
from software.reference.spiking_oracle import Network, Neuron
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/fpga-fabricfox-batch'
BUILD=ROOT/'build/fpgas-online/batch'
OUT.mkdir(parents=True,exist_ok=True);BUILD.mkdir(parents=True,exist_ok=True)
image=(ROOT/'test/fixtures/shared64x8.bin').read_bytes()
assert hashlib.sha256(image).hexdigest()=='9b1ea257a58fb12e97ea252f2a724d3efe6ef98f9e0586d0250837f8c25d4d2c'
params=parameters(image); rows=[]; frames=[]
def append(task,x,y,**meta):
 for source,(events,label) in enumerate(zip(x,y,strict=True)):
  rows.append(dict(index=len(rows),task=task,label=int(label),source_index=source,**meta))
  frames.append(events)
for i,task in enumerate(('delayed_recall','temporal_order','interval','delayed_xor')):
 x,y=dataset(task,2811001+i,8);append(task,x,y,suite='clean',seed=2811001+i)
for i,task in enumerate(('coincidence','burst','rhythm_anomaly','pulse_parity')):
 x,y=generate(task,2811011+i,8);append(task,x,y,suite='clean',seed=2811011+i)
x,y=dataset('delayed_xor',2811021,128)
masks=np.random.default_rng(2811022).random(x.shape[:2])
# Interleave paired loss conditions to catch condition-specific failures early.
for i in range(128):
 for loss in (0,.1,.25,.5,1):
  altered=x[i:i+1].copy();altered[:,:,6]*=masks[i:i+1]>=loss
  append('delayed_xor_loss_'+str(loss),altered,y[i:i+1],suite='marker_loss',
         seed=2811021,base_index=i,drop_probability=loss)
events=np.pad(np.array(frames),((0,0),(0,1),(0,0)))
packed=np.sum(events*(1<<np.arange(8)),axis=2).astype('uint16')
spikes_bytes=np.empty((len(rows),73,8),dtype='uint8')
query=final=None
for step,(v,s) in enumerate(states(events,params)):
 spikes_bytes[:,step]=np.packbits(s,axis=1,bitorder='little')
 if step==71:query=v.astype('<i2').copy()
 if step==72:final=v.astype('<i2').copy()
# Independently verify full traces of two cases per task/condition against scalar oracle.
neurons=[Neuron(tuple(zip(params['src'][i].tolist(),params['weight'][i].tolist())),
 threshold=int(params['threshold'][i]),bias=int(params['bias'][i]),gain=int(params['gain'][i]),
 leak=int(params['leak'][i]),channel=int(params['channel'][i]),input_sign=int(params['input_sign'][i]),
 input_gain=int(params['input_gain'][i])) for i in range(64)]
seen={};crosschecked=0
for i,row in enumerate(rows):
 if seen.get(row['task'],0)>=2:continue
 seen[row['task']]=seen.get(row['task'],0)+1;net=Network(neurons)
 for t,frame in enumerate(packed[i]):
  v,s=net.step(int(frame));assert sum(int(b)<<n for n,b in enumerate(s)).to_bytes(8,'little')==spikes_bytes[i,t].tobytes()
  if t==71:assert tuple(v)==tuple(query[i])
  if t==72:assert tuple(v)==tuple(final[i])
 crosschecked+=1
for i,row in enumerate(rows):
 row.update(frames=packed[i].tolist(),expected_spikes_hex=spikes_bytes[i].tobytes().hex(),
            query_membrane_hex=query[i].tobytes().hex(),final_membrane_hex=final[i].tobytes().hex(),
            software_xor_output=int(spikes_bytes[i,-1,7]>>7))
manifest=dict(image_sha256=hashlib.sha256(image).hexdigest(),episodes=rows,
              scalar_crosschecked_episodes=crosschecked,steps_per_episode=73,mask_seed=2811022,
              scope='Fresh synthetic holdout, same frozen image; no fitting/tuning.')
(OUT/'episodes.json').write_text(json.dumps(manifest,indent=2)+'\n')
chunks=[]
for start in range(0,len(rows),8):
 subset=rows[start:start+8];args=[]
 for row in subset:
  args.append((row['index'],bytes(row['frames']).hex(),row['expected_spikes_hex'],
               row['query_membrane_hex'],row['final_membrane_hex'],row['label']))
 path=BUILD/f'{start//8:03}.py'
 path.write_text('run_batch('+repr(start//8)+','+repr(args)+')\n')
 chunks.append(dict(index=start//8,episode_indices=[r['index'] for r in subset],source=str(path.relative_to(ROOT)),
                    source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
(OUT/'chunks.json').write_text(json.dumps(chunks,indent=2)+'\n')
print(len(rows),'episodes;',len(chunks),'chunks;',len(rows)*73,'steps;',crosschecked,'scalar trace crosschecks')
