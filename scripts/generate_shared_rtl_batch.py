"""Generate a fixed, balanced RTL holdout without fitting the shared image."""
import hashlib
import json
from pathlib import Path

import numpy as np
from scripts.compare_spiking_harder import dataset

ROOT = Path(__file__).resolve().parents[1]

def generate(task, seed, n):
    rng = np.random.default_rng(seed)
    labels = rng.permutation(np.arange(n)%2)
    frames = np.zeros((n,72,8),dtype=int)
    frames[:,:62,4:6] = rng.random((n,62,2)) < .04
    frames[:,-1,7] = 1
    guesses = []
    for events,label in zip(frames,labels):
        if task=='coincidence':
            times = np.arange(6,61,9) + rng.integers(-1,2,7)
            events[times,0] = 1
            events[times+(rng.integers(-1,2,7) if label else rng.choice([-4,4])),1] = 1
            guesses.append(int(np.min(np.abs(np.flatnonzero(events[:,0])[:,None]-np.flatnonzero(events[:,1])))<=1))
        elif task=='burst':
            if label:
                times = rng.integers(5,50)+np.sort(rng.choice(8,6,replace=False))
            else:
                times = np.arange(5,56,10)+rng.integers(-2,3,6)
            events[times,0] = 1
            guesses.append(int(np.min(np.diff(np.flatnonzero(events[:,0])))<=2))
        elif task=='rhythm_anomaly':
            times = np.arange(7,56,8)+rng.integers(-1,2,7)
            if label:
                times[rng.integers(1,6)] += 5
            events[times,0] = 1
            guesses.append(int(np.min(np.diff(np.flatnonzero(events[:,0])))<=5))
        else:
            count = 4+2*rng.integers(0,4)+label
            events[rng.choice(np.arange(4,59),count,replace=False),0] = 1
            guesses.append(int(events[:,0].sum()%2))
    assert np.array_equal(labels,guesses)
    return frames,labels

def main():
    episodes = []
    def append(task, frames, labels, metadata):
        for index, (events, label) in enumerate(zip(frames, labels, strict=True)):
            packed = [sum(int(bit) << channel for channel, bit in enumerate(frame)) for frame in events]
            episodes.append(dict(task=task, label=int(label), frames=packed,
                                 source_index=index, **metadata))
    core = ("delayed_recall", "temporal_order", "interval", "delayed_xor")
    for i, task in enumerate(core):
        x, y = dataset(task, 1700071 + i, 8)
        append(task, x, y, dict(seed=1700071 + i, suite="clean"))
    for i, task in enumerate(("coincidence", "burst", "rhythm_anomaly", "pulse_parity")):
        x, y = generate(task, 1710071 + i, 8)
        append(task, x, y, dict(seed=1710071 + i, suite="clean"))
    # Reuse the same 128 episodes with nested drop masks across conditions.
    x, y = dataset("delayed_xor", 1720071, 128)
    masks = np.random.default_rng(1720172).random(x.shape[:2])
    for rate in (0, .1, .25, .5, 1):
        altered = x.copy()
        altered[:, :, 6] *= masks >= rate
        append("delayed_xor_loss_" + str(rate), altered, y,
               dict(seed=1720071, suite="marker_loss", drop_probability=rate))
    image = (ROOT / "test/fixtures/shared64x8.bin").read_bytes()
    path = ROOT / "reports/shared-image-rtl-batch/episodes.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(image_sha256=hashlib.sha256(image).hexdigest(),
                                   mask_seed=1720172, episodes=episodes), indent=2) + "\n")
    print(len(episodes), "episodes", len(episodes) * 73, "steps")


if __name__ == "__main__":
    main()
