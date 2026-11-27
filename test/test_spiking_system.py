"""Pin-level host SPI + real serial adapter + SNN + behavioral external SRAM."""
import os,sys,random,json
from pathlib import Path
import pytest,cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles,Timer,FallingEdge,RisingEdge,ReadOnly
from cocotb_tools.runner import get_runner
from cocotb.utils import get_sim_time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from software.reference.spiking_oracle import Network,Neuron
from software.reference.spiking_image import encode,states

class Host:
    def __init__(self,d):self.d=d
    async def byte(self,value):
        rx=0;d=self.d
        for bit in range(7,-1,-1):
            d.host_mosi.value=(value>>bit)&1
            await ClockCycles(d.clk,8)
            d.host_sck.value=1
            await Timer(1,unit='ns') # sample at actual external rising edge, not late in high phase
            rx=(rx<<1)|int(d.host_miso.value)
            await ClockCycles(d.clk,8)
            d.host_sck.value=0
        return rx
    async def begin(self):
        await FallingEdge(self.d.clk);self.d.host_cs_n.value=0;await ClockCycles(self.d.clk,8)
    async def end(self):
        await ClockCycles(self.d.clk,8)
        self.d.host_cs_n.value=1;await ClockCycles(self.d.clk,8)
    async def write(self,reg,value):
        await self.begin();await self.byte(reg);await self.byte(value);await self.end()
    async def read(self,reg,count=1):
        await self.begin();await self.byte(0x80|reg)
        result=[await self.byte(0) for _ in range(count)];await self.end()
        return result[0] if count==1 else result
    async def wait_idle(self):
        for _ in range(500):
            status=await self.read(0)
            if not status&3:return status
            await ClockCycles(self.d.clk,1000)
        raise AssertionError('System stuck busy')
    async def addr(self,a):
        for reg,v in [(0x20,a&255),(0x21,(a>>8)&255),(0x22,a>>16)]:await self.write(reg,v)
    async def mem_write(self,a,b):
        await self.addr(a);await self.write(0x23,b);await self.write(0x24,2)
        status=await self.wait_idle();assert status&16
    async def mem_read(self,a):
        await self.addr(a);await self.write(0x24,1)
        status=await self.wait_idle();assert status&16
        return await self.read(0x23)

@cocotb.test()
async def serial_system(d):
    n=int(os.environ['SNN_N']);f=int(os.environ['SNN_F'])
    d.clk.value=0;d.rst_n.value=0;d.host_sck.value=0;d.host_cs_n.value=1;d.host_mosi.value=0
    cocotb.start_soon(Clock(d.clk,62.5,unit='ns').start())
    await ClockCycles(d.clk,5);d.rst_n.value=1;await ClockCycles(d.clk,10)
    cached=int(os.environ.get("SNN_CACHE",0))
    quad=int(os.environ.get("SNN_QUAD",0))
    step_cycles=[]
    async def monitor():
        while True:
            await RisingEdge(d.u_core.engine_busy)
            begin=get_sim_time(unit='ns')
            await FallingEdge(d.u_core.engine_busy)
            await ReadOnly()
            if int(d.u_core.result_valid.value) and int(d.u_core.engine_error.value)==0:
                step_cycles.append(round((get_sim_time(unit='ns')-begin)/62.5))
    monitor_task=cocotb.start_soon(monitor())
    h=Host(d)
    assert await h.read(6,2)==[n,f]
    assert await h.read(0x25)==0x21
    # CS truncation must discard a partial write payload.
    await h.begin();await h.byte(1)
    d.host_mosi.value=1
    for _ in range(3):
        await ClockCycles(d.clk,8);d.host_sck.value=1;await ClockCycles(d.clk,8)
        d.host_sck.value=0;await ClockCycles(d.clk,8)
    await h.end();assert await h.read(1)==0
    # Actual host-mediated writes and reads cover both sides of 64 KiB boundary.
    for a,b in [(0xfffe,0xa5),(0xffff,0x80),(0x10000,0x5a),(0x1ffff,0x37)]:
        await h.mem_write(a,b);assert await h.mem_read(a)==b
    rng=random.Random(19)
    ps=[Neuron(tuple((rng.randrange(n),rng.choice([-1,0,1])) for _ in range(f)),
              threshold=32,gain=3,leak=3,channel=i%4,input_gain=24) for i in range(n)]
    image=encode(ps,f)
    for i,b in enumerate(image):d.u_memory.mem[i].value=b
    # Also program one model parameter via the host, not direct model access.
    await h.mem_write(n*f+7,30)
    from dataclasses import replace
    ps[0]=replace(ps[0],input_gain=30)
    await h.write(0,8);await h.write(0,2);status=await h.wait_idle()
    assert status&4 and not status&8
    oracle=Network(ps)
    for index,frame in enumerate([1,1,2,3,0]):
        if index==3:
            await h.mem_write(n*f+7,91)
            await h.write(0,8)
            updated=list(oracle.neurons)
            updated[0]=replace(updated[0],input_gain=91)
            oracle.neurons=tuple(updated)
        vs,ss=oracle.step(frame)
        await h.write(1,frame);await h.write(2,0);await h.write(0,1)
        # Busy-time configuration change must be rejected.
        await h.write(1,frame^255)
        status=await h.wait_idle();assert status&8 and status&32
        packed=await h.read(8,n//8)
        assert int.from_bytes(bytes(packed),'little')==sum(s<<i for i,s in enumerate(ss))
        actual=bytes(int(d.u_memory.mem[i].value) for i in range(len(image)))
        assert states(actual,n,f)==list(vs)
        assert await h.read(3)==0
        assert (await h.read(4))==oracle.steps
        # Backpressure prevents overwriting an unread result.
        await h.write(0,1);assert (await h.read(4))==oracle.steps
        await h.write(0,8);assert not int(d.irq.value)
    # Abort returns memory pins idle, invalidates state; state-clear recovers.
    await h.write(0,1);await h.write(0,4);await ClockCycles(d.clk,5)
    assert int(d.ram_cs_n.value)==1 and int(d.ram_sck.value)==0
    assert await h.read(3)==3 and not ((await h.read(0))&4)
    await h.write(0,2);assert (await h.wait_idle())&4
    # Reset has defined safe external pins even after a command.
    await h.write(0,1);d.rst_n.value=0;await ClockCycles(d.clk,3)
    assert int(d.ram_cs_n.value)==1 and int(d.ram_sck.value)==0
    d.rst_n.value=1
    # Leave SRAM powered and in its prior bus mode while resetting Talos.
    await ClockCycles(d.clk,400)
    assert await h.mem_read(n*f+7)==91
    assert int(d.u_memory.quad.value)==quad
    monitor_task.cancel()
    assert len(step_cycles)==5
    assert int(d.u_memory.sequential.value)==1
    # Four headers per neuron: parameters, old membrane, edges, and new membrane.
    cold=n*(152+(f+12)*10+4) if quad else n*(4*128+(f+12)*34+4)
    cold+=n*f  # Registered edge decode adds one cycle per synapse.
    warm=cold-cached*(80+(f+8)*9 if quad else 2*128+(f+8)*33)
    assert step_cycles==[cold,warm,warm,cold,warm]
    path=ROOT/('reports/spiking-sqi-pipeline' if quad else 'reports/spiking-cache' if cached else 'build/pipeline-spi')/f'simulation_{n}_{f}.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(dict(neurons=n,fanin=f,core_clock_hz=16000000,
        memory_sck_hz=4000000,step_cycles=step_cycles,
        step_ms=[c/16000 for c in step_cycles],host_half_period_min_cycles=8,
        mode=('SQI' if quad else 'SPI')+' sequential bursts; cycle measurement, not physical timing closure'),indent=2)+'\n')

@pytest.mark.parametrize('n,f',[(32,8),(32,16),(64,8)])
def test_system_runner(n,f):
    cached=int(os.environ.get('SNN_CACHE',0))
    runner=get_runner('icarus');quad=int(os.environ.get('SNN_QUAD',0))
    build=ROOT/'build'/f'system_{n}_{f}_{cached}_{quad}'
    sources=[ROOT/'src'/f for f in ['lif_update.v','spiking_engine.v','spi_ram.v','host_spi.v','talos_spiking_core.v']]
    sources += [ROOT/'test/spi_sram_model.v',ROOT/'test/tb_spiking_system.v']
    runner.build(sources=sources,hdl_toplevel='tb_spiking_system',parameters={'NEURONS':n,'FANIN':f,'CACHE_NEURONS':cached,'RAM_QUAD':quad},
                 build_dir=build,always=True,timescale=('1ns','1ps'))
    runner.test(hdl_toplevel='tb_spiking_system',test_module='test_spiking_system',test_dir=ROOT/'test',
                build_dir=build,extra_env={'SNN_N':str(n),'SNN_F':str(f),'SNN_CACHE':str(cached),'SNN_QUAD':str(quad)},results_xml=str(build/'results.xml'))
