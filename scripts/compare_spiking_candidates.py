"""Reproducible synthetic SNN comparison. Run from the repository root."""
import json, random, sys, statistics, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from software.reference.spiking_oracle import Network,Neuron
from software.reference.readout import train_ridge,predict_linear

CANDIDATES=[(32,8),(32,16),(64,8)]
SEEDS=[11,29,47,71,101]
PROFILES=[(16,2),(32,3),(64,4)] # threshold and leak; equal search budget

def data(task,seed,count):
    rng=random.Random(seed); out=[]
    for i in range(count):
        y=i%2
        frames=[sum((rng.random()<.08)<<c for c in range(2,6)) for _ in range(20)]
        if task=='delayed_recall':
            frames[1]|=1<<y
        elif task=='temporal_order':
            # Same counts and final inputs across classes; only order differs.
            frames[2]|=1<<y; frames[7]|=1<<(1-y)
        else:
            # Infer latent binary state from independent noisy sensor observations.
            for t in range(16):
                frames[t]|=1<<(y ^ int(rng.random()<.25))
        out.append((frames,y))
    rng.shuffle(out)
    return out

def graph(n,f,seed,profile):
    rng=random.Random(seed);threshold,leak=profile
    neurons=[]
    for i in range(n):
        sources=rng.sample(range(n),f)
        edges=tuple((src,1 if rng.random()<.7 else -1) for src in sources)
        neurons.append(Neuron(edges,threshold=threshold,leak=max(1,leak+(i%3)-1),
                              gain=2,channel=i%6,input_gain=24))
    return neurons

def features(rows,ps):
    net=Network(ps); xs=[]; fired=steps=saturated=0
    for frames,_ in rows:
        net.reset(); counts=[0]*len(ps)
        for e in frames:
            net.step(e)
            counts=[a+b for a,b in zip(counts,net.spikes)]
        xs.append([v/p.threshold for v,p in zip(net.v,ps)]+[c/len(frames) for c in counts])
        fired+=net.fired;steps+=net.steps*len(ps);saturated+=net.saturated
    return xs,fired/steps,saturated/steps

def score(w,xs,ys):
    return sum((predict_linear(w,x)>=.5)==bool(y) for x,y in zip(xs,ys))/len(ys)

def baseline(rows,history):
    if history:
        return [[(e>>c)&1 for e in frames for c in range(6)] for frames,_ in rows]
    return [[(frames[-1]>>c)&1 for c in range(6)] for frames,_ in rows]

def main():
    start=time.time();results=[];bases=[]
    for task in ['delayed_recall','temporal_order','noisy_state']:
        for seed in SEEDS:
            train=data(task,10000+seed,120);val=data(task,20000+seed,60);test=data(task,30000+seed,120)
            ys=[[y for _,y in rows] for rows in [train,val,test]]
            for history in [False,True]:
                xs=[baseline(rows,history) for rows in [train,val,test]]
                w=train_ridge(xs[0],ys[0],l2_reg=1)
                bases.append(dict(task=task,seed=seed,kind='history' if history else 'last_input',accuracy=score(w,xs[2],ys[2])))
            if task=='noisy_state':
                majority=sum((sum((e>>1)&1 for e in frames[:16])>=8)==bool(y) for frames,y in test)/len(test)
                bases.append(dict(task=task,seed=seed,kind='majority_filter',accuracy=majority))
            for n,f in CANDIDATES:
                best=None
                for profile in PROFILES:
                    ps=graph(n,f,seed,profile)
                    xtr,_,_=features(train,ps);xv,_,_=features(val,ps)
                    w=train_ridge(xtr,ys[0],l2_reg=1)
                    acc=score(w,xv,ys[1])
                    if best is None or acc>best[0]:best=(acc,profile,w,ps)
                va,profile,w,ps=best
                xt,rate,sat=features(test,ps)
                row=dict(task=task,seed=seed,neurons=n,fanin=f,profile=profile,
                         validation_accuracy=va,test_accuracy=score(w,xt,ys[2]),
                         firing_fraction=rate,saturation_fraction=sat,
                         recurrent_slots=n*f,logical_bytes=n*f+8*n+2*n+2*((n+7)//8)+16)
                results.append(row)
                print(task,seed,n,f,round(row['test_accuracy'],3),flush=True)
    out=Path('reports/spiking-comparison-2026-11-18');out.mkdir(parents=True,exist_ok=True)
    payload=dict(seeds=SEEDS,profiles=PROFILES,train=120,validation=60,test=120,
                 results=results,baselines=bases,elapsed_seconds=time.time()-start)
    (out/'results.json').write_text(json.dumps(payload,indent=2)+'\n')
    lines=['# Spiking candidate comparison — 18 November 2026','',
           'Software simulation of draft INT16 LIF dynamics; synthetic tasks, host membrane/count readout. No hardware area, timing, power, or serial-RAM speed is measured.',
           '', 'Five topology/data seeds; 120 train / 60 validation / 120 test sequences per seed/task. Three threshold/leak profiles per candidate, selected on validation only; fixed ridge regularization 1. Independent RNG seeds for dataset splits. Connections are random fixed ternary signs, not trained.',
           '', '| Task | 32×8 | 32×16 | 64×8 | Last input | Full input history |','|---|---:|---:|---:|---:|---:|']
    for task in ['delayed_recall','temporal_order','noisy_state']:
        vals=[]
        for n,f in CANDIDATES:
            a=[r['test_accuracy'] for r in results if r['task']==task and r['neurons']==n and r['fanin']==f]
            vals.append(f'{statistics.mean(a)*100:.1f}% ± {statistics.stdev(a)*100:.1f}')
        for kind in ['last_input','history']:
            a=[r['accuracy'] for r in bases if r['task']==task and r['kind']==kind]
            vals.append(f'{statistics.mean(a)*100:.1f}%')
        lines.append('| '+task+' | '+' | '.join(vals)+' |')
    majority=[b['accuracy'] for b in bases if b['kind']=='majority_filter']
    lines += ['', f'Noisy-state majority-vote baseline: {statistics.mean(majority)*100:.1f}% (same first 16 observed event frames; ties predict class 1).']
    lines+=['','± is sample standard deviation across five seeds, not a confidence interval.',
            '', '## Interpretation limits', '',
            '- Recurrent gain is held at 2 per edge; fan-in changes recurrent drive as well as connectivity. A gain-normalized ablation is needed before attributing differences to connectivity alone.',
            '- Readout uses final membrane potentials and whole-sequence spike counts. These are host features here; on-chip spike counters are not assumed implemented. Count their host traffic/state cost before making deployment claims.',
            '- Each episode resets state, then integrates 20 steps. Inputs use six of the available sixteen channels. Temporal-order classes share event counts and final input; delayed recall also has no informative final input. Noisy-state recovery is a simple denoising task, not continuous forecasting.',
            '- Dataset splits contain independently drawn distractors/noise but the same synthetic generation rules. These results do not establish real-world generalization.',
            '- Full-history baselines receive the same event stream and can retain every frame. Model/state/feature costs differ; this is a quality baseline, not equal hardware resources.',
            '- Random topology streams are reproducible but not structurally identical between sizes. More seeds and controlled graph ablations would be needed for a strong ranking.',
            '- Logical image size counts graph, parameters, membranes, two spike bitmaps and a 16-byte header allowance; it excludes alignment changes, readout features, protocol buffers and external RAM burst overhead.',
            '', 'Run: `.venv/bin/python scripts/compare_spiking_candidates.py`. Raw per-seed results and activity statistics: `results.json`.']
    lines += ['', '## Candidate resources and first-pass decision', '',
              '| Candidate | Recurrent slot visits/step | Logical image bytes |',
              '|---|---:|---:|', '| 32×8 | 256 | 600 |', '| 32×16 | 512 | 856 |', '| 64×8 | 512 | 1184 |', '',
              'These are payload/operation counts, not silicon area or measured RAM transactions. All three are near the ceiling on these small tasks; this run does not justify extra neurons or extra fan-in. Keep 32×8 as the least expensive baseline and retain both larger candidates for harder experiments. The 98.0% majority filter on noisy-state recovery also prevents claiming an advantage over simple temporal filtering.', '',
              'Because whole-sequence spike counts are supplied to the host readout, delayed recall can partly reflect memory in those counters. Final-membrane-only and recurrence-disabled ablations are required to isolate memory contributed by recurrent neurons. No hardware resource decision is frozen by this software experiment.']
    (out/'README.md').write_text('\n'.join(lines)+'\n')
    print('Saved',out, 'elapsed',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
