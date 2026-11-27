"""Harder synthetic temporal tasks and paired SNN ablations (software only)."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import sys,json,random,time,statistics,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from software.reference.spiking_oracle import Network,Neuron

OUT=Path('reports/spiking-harder-2026-11-18')
CANDIDATES=[(32,8),(32,16),(64,8)]
SEEDS=[11,29,47,71,101]
PROFILES=[(16,2),(32,3),(64,4),(32,5),(48,6),(64,7)]
TASKS=['delayed_recall','temporal_order','interval','delayed_xor']
SIZES=(300,150,300)
T=72

def dataset(task,seed,size):
    rng=random.Random(seed); rows=[]
    for i in range(size):
        y=i%2
        # Background occurs on all six data channels; last frame identical.
        frames=[sum(int(rng.random()<.035)<<c for c in range(6)) for _ in range(T)]
        a=rng.randint(3,10)
        if task=='delayed_recall':
            cues=[(a,y)]
        elif task=='temporal_order':
            cues=[(a,y),(a+rng.randint(5,14),1-y)]
        elif task=='interval':
            cues=[(a,0),(a+rng.randint(2,5) if y==0 else a+rng.randint(10,16),1)]
        else:
            b=rng.randrange(2)
            cues=[(a,b),(a+rng.randint(5,14),2+(b^y))]
        for t,c in cues:
            frames[t]=(1<<c)|(1<<6) # marker makes exact task-aware baseline possible
        frames[-1]=1<<7 # common readout/query event
        rows.append((frames,y))
    rng.shuffle(rows)
    frames=np.array([x for x,_ in rows],dtype=np.int64)
    return ((frames[:,:,None]>>np.arange(8))&1),np.array([y for _,y in rows],dtype=float)

def params(n,f,seed,profile):
    # Same per-neuron random stream for sizes; first 8 edges nested in fan-in 16.
    edges=[];signs=[]
    for i in range(n):
        r=random.Random(seed*1000+i)
        order=r.sample(range(n),16)
        weights=[1 if r.random()<.7 else -1 for _ in order]
        edges.append(order[:f]);signs.append(weights[:f])
    threshold,leak=profile
    return dict(src=np.array(edges),w=np.array(signs),th=threshold,
                leak=np.array([max(1,min(7,leak+i%3-1)) for i in range(n)]),
                channel=np.arange(n)%8,gain=2)

def simulate(events,p,recurrent):
    batch=events.shape[0];n=len(p['channel'])
    v=np.zeros((batch,n),dtype=np.int64);s=v.copy();counts=v.copy()
    fire=sat=0
    for t in range(events.shape[1]):
        d=(np.abs(v)+(1<<p['leak'])-1)>>p['leak']
        leak=np.where(v>=0,d,-d)
        cur=p['gain']*(s[:,p['src']]*p['w']).sum(axis=2) if recurrent else 0
        a=v-leak+cur+24*events[:,t,p['channel']]
        s=(a>=p['th']).astype(np.int64)
        sat+=int(((a < -32768)&(s==0)).sum())
        v=np.where(s,0,np.clip(a,-32768,32767)); counts+=s
        fire+=int(s.sum())
    return v/p['th'],counts/events.shape[1],dict(firing=fire/(batch*n*events.shape[1]),saturation=sat/(batch*n*events.shape[1]))

def fit(x,y,alpha):
    mean=x.mean(axis=0);scale=x.std(axis=0);scale=np.where(scale<1e-9,1,scale)
    z=(x-mean)/scale;target=y-y.mean()
    # Dual solve for wide full-history baseline, primal otherwise.
    if z.shape[1]>z.shape[0]:
        w=z.T@np.linalg.solve(z@z.T+alpha*np.eye(len(z)),target)
    else:w=np.linalg.solve(z.T@z+alpha*np.eye(z.shape[1]),z.T@target)
    return mean,scale,w,float(y.mean())

def predict(model,x):
    mean,scale,w,b=model
    return ((x-mean)/scale@w+b)>=.5

def acc(model,x,y):return float(np.mean(predict(model,x)==y))

def validate_vectorized():
    for n,f in CANDIDATES:
        p=params(n,f,7,(32,3)); rng=np.random.default_rng(4)
        events=rng.integers(0,2,size=(3,15,8))
        for recurrence in [False,True]:
            v,c,_=simulate(events,p,recurrence)
            for k in range(3):
                ns=[Neuron(tuple(zip(p['src'][i].tolist(),p['w'][i].tolist())),
                           threshold=32,gain=2 if recurrence else 0,
                           leak=int(p['leak'][i]),channel=int(p['channel'][i])) for i in range(n)]
                net=Network(ns);counts=np.zeros(n,dtype=int)
                for frame in events[k]:
                    net.step(sum(int(b)<<i for i,b in enumerate(frame)));counts+=net.spikes
                assert np.array_equal(np.array(net.v)/32,v[k])
                assert np.array_equal(counts/15,c[k])

def main():
    validate_vectorized();OUT.mkdir(parents=True,exist_ok=True)
    results=[];baselines=[];start=time.time()
    for task in TASKS:
        for seed in SEEDS:
            splits=[dataset(task,seed+offset,size) for offset,size in zip([10000,20000,30000],SIZES)]
            ev=np.concatenate([x for x,y in splits]);ys=[y for x,y in splits]
            cut=[0,SIZES[0],SIZES[0]+SIZES[1],sum(SIZES)]
            for kind in ['last_input','input_counts','full_history']:
                x=ev[:,-1,:] if kind=='last_input' else ev.sum(axis=1) if kind=='input_counts' else ev.reshape(len(ev),-1)
                xs=[x[cut[i]:cut[i+1]] for i in range(3)]
                options=[]
                for alpha in [1,10,100]:
                    model=fit(xs[0],ys[0],alpha);options.append((acc(model,xs[1],ys[1]),alpha,model))
                _,alpha,model=max(options,key=lambda q:q[0])
                baselines.append(dict(task=task,seed=seed,kind=kind,test=acc(model,xs[2],ys[2]),alpha=alpha))
            # Marked cues provide a tiny exact state-machine baseline.
            for es,y in splits[2:]:
                guesses=[]
                for episode in es:
                    times=np.flatnonzero(episode[:,6]);channels=[int(np.flatnonzero(episode[t,:6])[0]) for t in times]
                    if task=='delayed_recall':g=channels[0]
                    elif task=='temporal_order':g=channels[0]
                    elif task=='interval':g=int(times[1]-times[0]>=10)
                    else:g=channels[0]^(channels[1]-2)
                    guesses.append(g)
                assert np.array_equal(guesses,y)
            for n,f in CANDIDATES:
                caches={};best={}
                for recurrent in [True,False]:
                    for profile in PROFILES:
                        vm,counts,stats=simulate(ev,params(n,f,seed,profile),recurrent)
                        caches[(recurrent,profile)]=(vm,counts,stats)
                        for counters in [False,True]:
                            x=np.concatenate([vm,counts],axis=1) if counters else vm
                            xs=[x[cut[i]:cut[i+1]] for i in range(3)]
                            for alpha in [1,10,100]:
                                model=fit(xs[0],ys[0],alpha);score=acc(model,xs[1],ys[1]);key=(recurrent,counters)
                                if key not in best or score>best[key][0]:
                                    best[key]=(score,profile,alpha,model)
                for (recurrent,counters),(va,profile,alpha,model) in best.items():
                    vm,counts,stats=caches[(recurrent,profile)]
                    x=np.concatenate([vm,counts],axis=1) if counters else vm
                    row=dict(task=task,seed=seed,n=n,fanin=f,recurrence=recurrent,counters=counters,
                             validation=va,test=acc(model,x[cut[2]:],ys[2]),profile=profile,alpha=alpha,**stats)
                    if recurrent:
                        ov,oc,_=caches[(False,profile)]
                        ox=np.concatenate([ov,oc],axis=1) if counters else ov
                        row['fixed_readout_recurrence_removed']=acc(model,ox[cut[2]:],ys[2])
                    results.append(row)
                print(task,seed,n,f,'done',flush=True)
            (OUT/'results.json').write_text(json.dumps(dict(results=results,baselines=baselines,seeds=SEEDS,profiles=PROFILES,sizes=SIZES,steps=T,elapsed=time.time()-start,numpy=np.__version__),indent=2)+'\n')
    lines=['# Harder temporal comparison — 18 November 2026','',
           'Software INT16 LIF reference only. Five seeds; 300 training, 150 validation and 300 test episodes per task/seed; 72 timesteps. Six threshold/leak profiles and three ridge strengths, selected on validation separately for each of four ablations. Test labels never select a profile. No trained recurrent weights.',
           '', '| Task | Candidate | Recurrence + counts | Recurrence, no counts | No recurrence + counts | Neither |',
           '|---|---|---:|---:|---:|---:|']
    for task in TASKS:
        for n,f in CANDIDATES:
            vals=[]
            for rec,cnt in [(True,True),(True,False),(False,True),(False,False)]:
                a=[q['test'] for q in results if (q['task'],q['n'],q['fanin'],q['recurrence'],q['counters'])==(task,n,f,rec,cnt)]
                vals.append(f'{statistics.mean(a)*100:.1f} ± {statistics.stdev(a)*100:.1f}')
            lines.append('| '+task+f' | {n}×{f} | '+' | '.join(vals)+' |')
    lines+=['','Values are percent accuracy, mean ± sample SD across five seeds. The four main columns tune each ablation independently. Raw JSON also includes the counterfactual of removing recurrence while keeping the selected recurrent model/readout fixed (distribution shift included).',
            '', '| Task | Last input | Input counts | Full history ridge | Task-aware cue state machine |','|---|---:|---:|---:|---:|']
    for task in TASKS:
        a=[statistics.mean(q['test'] for q in baselines if q['task']==task and q['kind']==k)*100 for k in ['last_input','input_counts','full_history']]
        lines.append('| '+task+' | '+' | '.join(f'{v:.1f}' for v in a)+' | 100.0 |')
    lines+=['','## Scope and controls','',
            '- Jittered cue placement, 72-step streams, intervening distractors on data channels, and identical final query events remove the previous easy final-input shortcut. Order and interval tasks have the same cue counts across classes. XOR requires combining two cues nonlinearly.',
            '- Cues carry a marker on input channel 6; all inputs including marker/query are available to the SNN and baselines. A small task-aware state machine reaches 100%; therefore this experiment does not establish a practical advantage over simple MCU algorithms.',
            '- All networks still have persistent LIF membranes when recurrence is disabled; this ablation isolates recurrent connections, not all neuronal memory. No-counter mode uses final membranes only. Counter mode additionally uses host accumulated spike counts. Full history retains all input frames.',
            '- Identical data splits and equal tuning budgets for all candidates. For a given size/seed, fan-in 8 is nested in fan-in 16. Gain remains 2 per edge, so larger fan-in also increases aggregate drive; this is not a gain-normalized connectivity experiment.',
            '- Every simulation starts with zero state. No on-chip learning, trained topology or automatic threshold adaptation. Results apply to this draft equation/encoder/random network family, not all possible spiking architectures.',
            '- Vectorized dynamics were cross-checked exactly against the independent scalar oracle for all three candidates with recurrence enabled/disabled.',
            '- Hardware area, speed and RAM traffic require a complete RTL implementation. See area-status.md for the available measurements and gaps.',
            '', 'Run: `.venv/bin/python scripts/compare_spiking_harder.py`. Dependencies: NumPy and the standard library; exact NumPy version recorded in results.json.']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n')
    print('COMPLETE',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
