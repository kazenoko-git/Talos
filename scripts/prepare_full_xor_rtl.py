"""Generate independent expected state streams for full quad-SPI RTL replays."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from scripts.compare_spiking_harder import dataset
from software.reference.spiking_oracle import Network, Neuron

ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "test/fixtures/shared64x8.bin"


def parameters(image):
    signs = np.array([0, 1, -1])
    graph = np.frombuffer(image[:512], dtype=np.uint8).reshape(64, 8)
    rows = [struct.unpack_from("<HhBBBB", image, 512 + i * 8) for i in range(64)]
    return dict(src=graph & 63, weight=signs[graph >> 6],
                threshold=np.array([r[0] for r in rows]), bias=np.array([r[1] for r in rows]),
                gain=np.array([r[2] for r in rows]), leak=np.array([r[3] for r in rows]),
                channel=np.array([r[4] & 15 for r in rows]),
                input_sign=signs[np.array([r[4] >> 4 for r in rows])],
                input_gain=np.array([r[5] for r in rows]))


def states(events, p):
    membrane = np.zeros((len(events), 64), dtype=np.int64)
    spikes = np.zeros_like(membrane)
    for frames in events.transpose(1, 0, 2):
        decay = ((np.abs(membrane) + (1 << p["leak"]) - 1) >> p["leak"])
        decay *= np.sign(membrane) * (p["leak"] != 0)
        current = (spikes[:, p["src"]] * p["weight"]).sum(axis=2) * p["gain"]
        total = (membrane - decay + current + p["bias"]
                 + frames[:, p["channel"]] * p["input_sign"] * p["input_gain"])
        spikes = (total >= p["threshold"]).astype(np.int64)
        membrane = np.where(spikes, 0, np.clip(total, -32768, 32767))
        yield membrane, spikes


def write_expected(path, events, labels, p):
    events = np.pad(events, ((0, 0), (0, 1), (0, 0)))
    record = np.dtype([("frame", "<u2"), ("spikes", "u1", 8), ("membrane", "<i2", 64)])
    output = np.zeros((len(events), 73), dtype=record)
    packed = np.sum(events * (1 << np.arange(8)), axis=2).astype("<u2")
    output["frame"] = packed
    # Cross-check every step of sampled episodes against the scalar oracle.
    neurons = [Neuron(tuple(zip(p["src"][i].tolist(), p["weight"][i].tolist())),
                      threshold=int(p["threshold"][i]), bias=int(p["bias"][i]),
                      gain=int(p["gain"][i]), leak=int(p["leak"][i]),
                      channel=int(p["channel"][i]), input_sign=int(p["input_sign"][i]),
                      input_gain=int(p["input_gain"][i])) for i in range(64)]
    oracle = [Network(neurons) for _ in range(min(2, len(events)))]
    for step, (membrane, spikes) in enumerate(states(events, p)):
        output["spikes"][:, step] = np.packbits(spikes, axis=1, bitorder="little")
        output["membrane"][:, step] = membrane
        for index, net in enumerate(oracle):
            v, s = net.step(int(packed[index, step]))
            assert np.array_equal(v, membrane[index])
            assert np.array_equal(s, spikes[index])
    with path.open("wb") as stream:
        for label, episode in zip(labels, output, strict=True):
            stream.write(bytes([int(label)]))
            stream.write(episode.tobytes())
    prediction = (output["spikes"][:, -1, 7] >> 7).astype(int)
    return prediction.tolist()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", type=int)
    args = parser.parse_args()
    directory = ROOT / "build/full-xor-rtl"
    directory.mkdir(parents=True, exist_ok=True)
    image = IMAGE.read_bytes()
    params = parameters(image)
    if args.pilot:
        events, labels = dataset("delayed_xor", 1530071, args.pilot)
        prediction = write_expected(directory / "pilot.bin", events, labels, params)
        (directory / "pilot.json").write_text(json.dumps(dict(labels=labels.astype(int).tolist(),
                                                             software=prediction), indent=2))
        return
    entries = []
    # Reproduce the last 30k software dataset for this exact first-marker image.
    for seed in range(10):
        events, labels = dataset("delayed_xor", 1530071 + seed, 3000)
        mask = np.random.default_rng(1530172 + seed).random(events.shape[:2])
        for rate in (0, .1, .25, .5, 1):
            damaged = events.copy()
            damaged[:, :, 6] *= mask >= rate
            for start in range(0, 3000, 250):
                path = directory / f"seed{seed}-loss{rate}-part{start // 250}.bin"
                target = labels[start:start + 250]
                prediction = write_expected(path, damaged[start:start + 250], target, params)
                entries.append(dict(file=path.name, episodes=len(target), seed=1530071 + seed,
                                    drop=rate, labels=target.astype(int).tolist(), software=prediction,
                                    sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        (directory / "manifest.json").write_text(json.dumps(
            dict(image_sha256=hashlib.sha256(image).hexdigest(), entries=entries), indent=2))
        print("Prepared seed", seed + 1, "of 10", flush=True)


if __name__ == "__main__":
    main()
