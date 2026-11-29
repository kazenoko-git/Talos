"""Verify physical transcripts and score the captured FPGA features."""
import hashlib
import json
import re
import struct
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'reports/fpga-fabricfox/case-manifest.json').read_text())
fixture=json.loads((ROOT/'test/fixtures/shared64x8_episodes.json').read_text())
readouts=json.loads((ROOT/'test/fixtures/shared64x8_readouts.json').read_text())
image=(ROOT/'test/fixtures/shared64x8.bin').read_bytes()
thresholds=np.array([struct.unpack_from('<H',image,512+8*i)[0] for i in range(64)])
rows=[]
for item, episode in zip(manifest,fixture['episodes'],strict=True):
    path=ROOT/'reports/fpga-fabricfox/transcripts'/f"{item['index']:02}.log"
    raw=path.read_bytes();text=raw.decode(errors='replace')
    match=re.search(r'TALOS_CASE_OK\s+(\d+)\s+(\d+)\s+([0-9a-f]+)',text)
    assert match and int(match[1])==item['index'] and int(match[2])==item['steps']
    assert match[3]==item['expected_spikes_hex']
    assert f"TALOS_FINAL_STATE_OK {item['index']}" in text
    query=re.search(r'TALOS_QUERY_OK\s+(\d+)\s+([0-9a-f]+)',text)
    assert query and int(query[1])==item['index']
    assert query[2]==item['query_membrane_hex']
    membrane=np.array(struct.unpack('<64h',bytes.fromhex(query[2])))
    bitmaps=[int.from_bytes(bytes.fromhex(match[3])[i:i+8],'little') for i in range(0,item['steps']*8,8)]
    history=np.array([[(bits>>i)&1 for i in range(64)] for bits in bitmaps])
    counts=history[:72].sum(axis=0)
    task=episode['task'];readout=readouts['delayed_xor' if task.startswith('delayed_xor') else task]
    if readout['kind']=='spike':
        prediction=bool(history[-1,readout['neuron']])
    elif readout['kind']=='order':
        a,b=readout['neurons'];prediction=counts[b]>counts[a]
    elif readout['kind']=='coincidence':
        a,b=readout['neurons'];first,second=history[:72,a].astype(bool),history[:72,b].astype(bool)
        prediction=bool(np.any(first&second) or np.any(first[1:]&second[:-1]) or np.any(first[:-1]&second[1:]))
    else:
        features=np.r_[membrane/thresholds,counts/72]
        prediction=((features-readout['mean'])/readout['scale']@np.array(readout['weights'])+readout['bias'])>=.5
    rows.append(dict(index=item['index'],task=task,label=episode['label'],prediction=int(prediction),
                     correct=int(prediction)==episode['label'],steps=item['steps'],
                     all_spikes_match=True,final_membranes_match=True,
                     every_step_membranes_checked=item['checks_every_membrane'],
                     transcript_sha256=hashlib.sha256(raw).hexdigest(),
                     actual_spike_history_hex=match[3],actual_query_membrane_hex=query[2]))
payload=dict(board='fpga-4',design='tt_um_talos2_spi456',requested_core_clock_hz=20000000,
             memory_scope='2 KiB FPGA-local serial/SQI emulator; no physical external SRAM',
             image_sha256=hashlib.sha256(image).hexdigest(),episodes=rows,
             total_steps=sum(r['steps'] for r in rows),all_spikes_match=True,
             final_membranes_match=True,correct=sum(r['correct'] for r in rows))
out=ROOT/'reports/fpga-fabricfox/physical-results.json'
out.write_text(json.dumps(payload,indent=2)+'\n')
print('Physical FPGA:',len(rows),'episodes;',payload['total_steps'],'steps;',payload['correct'],'correct')
