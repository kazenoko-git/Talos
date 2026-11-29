"""Export frozen fixture episodes and exact oracle traces for the RP2350."""
import json
import struct
from pathlib import Path
from software.reference.spiking_oracle import Network, Neuron

ROOT = Path(__file__).resolve().parents[1]
image = (ROOT / 'test/fixtures/shared64x8.bin').read_bytes()
signs = {0: 0, 1: 1, 2: -1}
neurons = []
for i in range(64):
    threshold, bias, gain, leak, mapping, drive = struct.unpack_from('<HhBBBB', image, 512 + i*8)
    edges = tuple((v & 63, signs[v >> 6]) for v in image[i*8:(i+1)*8])
    neurons.append(Neuron(edges, threshold, gain, leak, bias, mapping & 15, signs[mapping >> 4], drive))
fixture = json.loads((ROOT / 'test/fixtures/shared64x8_episodes.json').read_text())
out = ROOT / 'build/fpgas-online/cases'
out.mkdir(parents=True, exist_ok=True)
manifest = []
for index, episode in enumerate(fixture['episodes']):
    net = Network(neurons)
    frames = episode['frames'] + [0]
    expected, membranes = bytearray(), bytearray()
    for frame in frames:
        v, spikes = net.step(frame)
        expected.extend(sum(b << n for n,b in enumerate(spikes)).to_bytes(8, 'little'))
        membranes.extend(struct.pack('<64h', *v))
    # The first episode checks every membrane through real host transactions.
    memory_argument = ', bytes.fromhex(' + repr(membranes.hex()) + ')' if index == 0 else ''
    source = 'replay(' + repr(index) + ',' + repr(frames) + ',bytes.fromhex(' + repr(expected.hex()) + ')' + memory_argument + ')\n'
    # Also check the complete final membrane vector for every episode.
    final = membranes[-128:]
    source += '_expected_final=bytes.fromhex(' + repr(final.hex()) + ')\n'
    source += 'assert bytes(mem_read(1024+n) for n in range(128)) == _expected_final\nwr(0,8)\nprint("TALOS_FINAL_STATE_OK",' + str(index) + ')\n'
    path = out / f'{index:02}.py'
    path.write_text(source)
    manifest.append(dict(index=index, task=episode['task'], label=episode['label'], steps=len(frames),
                         expected_spikes_hex=expected.hex(), final_membrane_hex=final.hex(),
                         query_membrane_hex=membranes[71*128:72*128].hex(),
                         checks_every_membrane=index == 0, source=str(path.relative_to(ROOT))))
(out / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
print('Prepared',len(manifest),'episodes')
