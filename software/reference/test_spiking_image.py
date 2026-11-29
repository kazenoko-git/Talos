from software.reference.spiking_oracle import Neuron
from software.reference.spiking_image import encode,states
import pytest

def test_sparse_image_golden_bytes():
    ps=[Neuron(()) for _ in range(32)]
    ps[0]=Neuron(((31,-1),(0,1)),threshold=0x1234,bias=-2,gain=7,leak=3,channel=15,input_sign=-1,input_gain=255)
    image=encode(ps,8,[-32768]+[0]*31)
    assert len(image)==576
    assert image[:8]==bytes([0x9f,0x40,0,0,0,0,0,0])
    assert image[256:264]==bytes.fromhex('34 12 fe ff 07 03 2f ff')
    assert image[512:514]==bytes([0,128])
    assert states(image,32,8)==[-32768]+[0]*31

def test_sparse_image_rejects_dimension_and_capacity():
    with pytest.raises(ValueError):encode([Neuron(())],8)
    with pytest.raises(ValueError):encode([Neuron(())]*32,8,[0])
    with pytest.raises(ValueError):encode([Neuron(((0,1),)*9)]*32,8)
