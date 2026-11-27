"""SNN-0x21 byte image: row-major graph, 8-byte parameters, INT16 membranes."""
import struct
from .spiking_oracle import Network

def encode(neurons,fanin,membranes=None):
    Network(neurons)  # validate numerical ranges and source indices
    n=len(neurons)
    if n not in (32,64) or fanin not in (8,16):
        raise ValueError('Supported hardware dimensions: N=32/64, fan-in=8/16')
    graph=bytearray()
    for p in neurons:
        if len(p.edges)>fanin:raise ValueError('Too many edges for hardware')
        for src,w in p.edges:
            graph.append(src|({0:0,1:1,-1:2}[w]<<6))
        graph.extend(bytes(fanin-len(p.edges)))
    params=b''.join(struct.pack('<HhBBBB',p.threshold,p.bias,p.gain,p.leak,
                    p.channel|({0:0,1:1,-1:2}[p.input_sign]<<4),p.input_gain) for p in neurons)
    values=[0]*n if membranes is None else list(membranes)
    if len(values)!=n:raise ValueError('Wrong membrane count')
    return bytes(graph)+params+struct.pack('<'+'h'*n,*values)

def states(image,n,fanin):
    return list(struct.unpack_from('<'+'h'*n,image,n*(fanin+8)))
