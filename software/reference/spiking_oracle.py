"""Software LIF model for the draft SNN contract; no hardware timing model."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Neuron:
    edges: tuple
    threshold: int = 32
    gain: int = 2
    leak: int = 3
    bias: int = 0
    channel: int = 0
    input_sign: int = 1
    input_gain: int = 24

class Network:
    def __init__(self, neurons):
        self.neurons = tuple(neurons)
        if not 1 <= len(neurons) <= 64:
            raise ValueError("Neuron count must be 1..64")
        for p in neurons:
            if not (1 <= p.threshold <= 32767 and 0 <= p.gain <= 127 and
                    0 <= p.leak <= 7 and -32768 <= p.bias <= 32767 and
                    0 <= p.channel < 16 and p.input_sign in (-1,0,1) and
                    0 <= p.input_gain <= 255):
                raise ValueError("Invalid neuron parameter")
            if len(p.edges) > 16 or any(not 0 <= src < len(neurons) or w not in (-1,0,1)
                                       for src,w in p.edges):
                raise ValueError("Invalid recurrent edges")
        self.reset()

    def reset(self):
        self.v = [0]*len(self.neurons)
        self.spikes = [0]*len(self.neurons)
        self.steps = self.fired = self.saturated = 0

    def step(self, events):
        if not isinstance(events,int) or not 0 <= events < 65536:
            raise ValueError("Expected a 16-bit event frame")
        old_s = self.spikes
        vs, ss = [], []
        for v,p in zip(self.v,self.neurons):
            decay = ((abs(v)+(1<<p.leak)-1)>>p.leak) if p.leak else 0
            leak = decay if v >= 0 else -decay
            current = p.gain*sum(w*old_s[src] for src,w in p.edges)
            drive = p.input_gain*p.input_sign*((events>>p.channel)&1)
            a = v-leak+current+drive+p.bias
            spike = int(a >= p.threshold)
            self.saturated += int(not spike and not -32768 <= a <= 32767)
            vs.append(0 if spike else max(-32768,min(32767,a)))
            ss.append(spike)
        self.v,self.spikes = vs,ss
        self.steps += 1
        self.fired += sum(ss)
        return tuple(vs),tuple(ss)
