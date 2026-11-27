from dataclasses import replace
import pytest
from software.reference.spiking_oracle import Network, Neuron

def test_integrate_fire_reset():
    n=Network([Neuron((),threshold=10,input_gain=6,leak=0)])
    assert n.step(1)==((6,),(0,))
    assert n.step(1)==((0,),(1,))

def test_recurrence_is_previous_step():
    n=Network([Neuron((),threshold=5,input_gain=6,leak=0),
               Neuron(((0,1),),threshold=5,gain=6,input_gain=0,leak=0)])
    assert n.step(1)[1]==(1,0)
    assert n.step(0)[1]==(0,1)

def test_signed_decay_reaches_zero():
    for initial in [-32768,-7,-1,0,1,7,32767]:
        n=Network([Neuron((),input_gain=0,threshold=32767)])
        n.v=[initial]
        for _ in range(150):
            previous=n.v[0]; n.step(0)
            assert abs(n.v[0]) <= abs(previous)
        assert n.v==[0]

def test_inhibition_and_saturation():
    n=Network([Neuron(((0,-1),),bias=-32768,gain=127,input_gain=0,leak=0)])
    n.v=[-32768];n.spikes=[1]
    assert n.step(0)==((-32768,),(0,))
    assert n.saturated==1

def test_invalid_graph():
    with pytest.raises(ValueError): Network([Neuron(((1,1),))])
    with pytest.raises(ValueError): Network([Neuron(((0,3),))])

def test_scheduling_independence():
    ps=[Neuron(((1,1),),channel=0),Neuron(((0,-1),),channel=1)]
    a=Network(ps)
    b=Network([replace(p,edges=tuple((1-src,w) for src,w in p.edges)) for p in reversed(ps)])
    for e in [1,2,3,0,1,3,0]*10:
        va,sa=a.step(e);vb,sb=b.step(e)
        assert va==tuple(reversed(vb)) and sa==tuple(reversed(sb))
