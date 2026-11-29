"""Handshake-memory RTL integration tests against the independent LIF oracle."""
import os,random,sys
from pathlib import Path
from dataclasses import replace
import pytest,cocotb
from cocotb.triggers import Timer
from cocotb_tools.runner import get_runner
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from software.reference.spiking_oracle import Network,Neuron
from software.reference.spiking_image import encode,states

class Memory:
    def __init__(self,dut,n,f):
        self.d=dut;self.n=n;self.f=f;self.data=bytearray(131072);self.r=random.Random(7)
        self.pending=None;self.stall=False;self.bad_addr=None;self.cycles=0
    async def tick(self):
        d=self.d;d.clk.value=0
        await Timer(5,unit='ns')
        ready=self.pending is None and not self.stall and self.r.random()<.8
        done=False;error=False;value=0
        if self.pending is not None:
            delay,addr,write,data=self.pending
            if delay==0:
                done=True;error=addr==self.bad_addr
                if write and not error:self.data[addr]=data
                value=self.data[addr];self.pending=None
            else:self.pending=(delay-1,addr,write,data)
        if ready and int(d.mem_valid.value):
            self.pending=(self.r.randrange(1,5),int(d.mem_addr.value),int(d.mem_write.value),int(d.mem_wdata.value))
        d.mem_ready.value=ready;d.mem_done.value=done;d.mem_error.value=error;d.mem_rdata.value=value
        await Timer(1,unit='ns')  # Settle response data before the sampling edge.
        d.clk.value=1;await Timer(4,unit='ns');self.cycles+=1
    async def pulse(self,name):
        getattr(self.d,name).value=1;await self.tick();getattr(self.d,name).value=0
    async def wait(self):
        for _ in range(60000):
            if not int(self.d.busy.value):return
            await self.tick()
        raise AssertionError('Engine hung')
    async def clear(self):
        await self.pulse('clear_state');await self.wait()
        assert int(self.d.state_valid.value)==1

@cocotb.test()
async def temporal_and_recovery(d):
    n=int(os.environ['SNN_N']);f=int(os.environ['SNN_F']);m=Memory(d,n,f)
    d.clk.value=0;d.rst_n.value=0
    for s in ['start','clear_state','abort','ack','events','mem_ready','mem_done','mem_error','mem_rdata','invalidate_config']:getattr(d,s).value=0
    for _ in range(3):await m.tick()
    d.rst_n.value=1;await m.tick()
    await m.pulse('start');assert int(d.error.value)==1
    # Two neurons demonstrate integration then delayed excitation of neuron 1.
    ps=[Neuron((),threshold=10,input_gain=6,leak=0) for _ in range(n)]
    ps=[replace(p,input_gain=0) for p in ps]
    ps[0]=Neuron((),threshold=10,input_gain=6,leak=0)
    ps[1]=Neuron(((0,1),),threshold=5,input_gain=0,gain=6,leak=0)
    rng=random.Random(37)
    profiles=[ps]
    for recurrence in [True,False]:
        profiles.append([Neuron(tuple((rng.randrange(n),rng.choice([-1,0,1])) for _ in range(f)),
             threshold=rng.choice([1,17,127,32767]),gain=rng.randrange(128) if recurrence else 0,
             leak=rng.randrange(8),bias=rng.choice([-32768,-9,0,3,32767]),channel=rng.randrange(16),
             input_gain=rng.randrange(256),input_sign=rng.choice([-1,0,1])) for _ in range(n)])
    for pi,neurons in enumerate(profiles):
        image=encode(neurons,f);m.data[:len(image)]=image
        graph_end=n*(f+8);before=bytes(m.data[:graph_end]);await m.clear()
        assert bytes(m.data[:graph_end])==before
        oracle=Network(neurons)
        if pi:
            oracle.v=[rng.choice([-32768,-127,-7,0,7,127,32767]) for _ in range(n)]
            image=encode(neurons,f,oracle.v);m.data[:len(image)]=image
        for step in range(12):
            frame=[1,1,0,0][step%4] if pi==0 else rng.randrange(65536)
            expected_v,expected_s=oracle.step(frame)
            old_spikes=int(d.spikes.value);seq=int(d.sequence_id.value)
            d.events.value=frame;await m.pulse('start')
            assert int(d.busy.value)
            # Inputs and extra start pulses cannot change the accepted frame.
            d.events.value=frame^65535;d.start.value=1
            for _ in range(3):await m.tick();assert int(d.spikes.value)==old_spikes
            d.start.value=0
            await m.wait()
            assert int(d.error.value)==0
            assert states(m.data,n,f)==list(expected_v)
            assert int(d.spikes.value)==sum(s<<i for i,s in enumerate(expected_s))
            assert int(d.sequence_id.value)==seq+1 and int(d.result_valid.value)
            # Unacknowledged output must prevent another step.
            await m.pulse('start');assert not int(d.busy.value)
            await m.pulse('ack');assert not int(d.result_valid.value)
    # Invalid inactive edge code must fail and not publish a partial frame.
    good=encode(ps,f);m.data[:len(good)]=good;await m.clear()
    m.data[(n-1)*f]=0xc0
    await m.pulse('start');await m.wait()
    assert int(d.error.value)==2 and not int(d.state_valid.value)
    assert int(d.sequence_id.value)==0 and not int(d.result_valid.value)
    m.data[:len(good)]=good;await m.clear()
    # Illegal parameters and source indices (for N=32) are detected.
    m.data[n*f+5]=8
    await m.pulse('start');await m.wait();assert int(d.error.value)==2
    m.data[:len(good)]=good;await m.clear()
    if n==32:
        m.data[0]=63
        await m.pulse('start');await m.wait();assert int(d.error.value)==2
        m.data[:len(good)]=good;await m.clear()
    # Memory failure.
    m.bad_addr=n*f
    await m.pulse('start');await m.wait();assert int(d.error.value)==4
    m.bad_addr=None;await m.clear()
    # Timeout with no accepted request.
    m.stall=True;await m.pulse('start');await m.wait()
    assert int(d.error.value)==4 and not int(d.state_valid.value)
    m.stall=False;await m.clear()
    # Abort drops pending transfer; after cancel/state-clear the graph remains usable.
    await m.pulse('start')
    for _ in range(10):await m.tick()
    await m.pulse('abort');m.pending=None
    assert not int(d.busy.value) and int(d.error.value)==3 and not int(d.state_valid.value)
    await m.clear()
    d._log.info('N=%d F=%d passed; %d randomized memory cycles',n,f,m.cycles)

@pytest.mark.parametrize('n,f',[(32,8),(32,16),(64,8)])
def test_engine_runner(n,f):
    runner=get_runner('icarus');build=ROOT/'build'/f'engine_{n}_{f}'
    runner.build(sources=[ROOT/'src/lif_update.v',ROOT/'src/spiking_engine.v'],hdl_toplevel='spiking_engine',
        parameters={'NEURONS':n,'FANIN':f,'WAIT_LIMIT':64},build_dir=build,always=True,timescale=('1ns','1ps'))
    runner.test(hdl_toplevel='spiking_engine',test_module='test_spiking_engine',test_dir=ROOT/'test',build_dir=build,
        extra_env={'SNN_N':str(n),'SNN_F':str(f)},results_xml=str(build/'results.xml'))
