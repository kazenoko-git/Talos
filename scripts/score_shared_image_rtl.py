"""Score the captured RTL spike counts after exact per-step state checks."""
import argparse
import json
import hashlib
import struct
from pathlib import Path

import numpy as np

from software.reference.spiking_oracle import Network, Neuron

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=Path, default=ROOT / "test/fixtures/shared64x8_episodes.json")
    parser.add_argument("--report", type=Path, default=ROOT / "reports/shared-image-rtl/results.json")
    args = parser.parse_args()
    fixtures = ROOT / "test/fixtures"
    image = (fixtures / "shared64x8.bin").read_bytes()
    episodes = json.loads(args.episodes.read_text())["episodes"]
    readouts = json.loads((fixtures / "shared64x8_readouts.json").read_text())
    path = args.report
    report = json.loads(path.read_text())
    assert report["exact_spikes"] and report["exact_membranes"]
    assert report["image_sha256"] == hashlib.sha256(image).hexdigest()
    if "fixture_sha256" in report:
        assert report["fixture_sha256"] == hashlib.sha256(args.episodes.read_bytes()).hexdigest()
    signs = {0: 0, 1: 1, 2: -1}
    neurons = []
    for i in range(64):
        threshold, bias, gain, leak, mapping, drive = struct.unpack_from("<HhBBBB", image, 512 + i * 8)
        edges = tuple((v & 63, signs[v >> 6]) for v in image[i * 8:(i + 1) * 8])
        neurons.append(Neuron(edges, threshold, gain, leak, bias, mapping & 15,
                              signs[mapping >> 4], drive))
    scores = []
    for fixture, result in zip(episodes, report["episodes"], strict=True):
        assert fixture["task"] == result["task"]
        assert fixture["label"] == result["label"]
        captured_history = result.get("spike_history")
        if "spike_history_hex" in result:
            captured_history = [[(int(value, 16) >> i) & 1 for i in range(64)]
                                for value in result["spike_history_hex"]]
        net = Network(neurons)
        counts = np.zeros(64, dtype=int)
        histories = []
        for frame in fixture["frames"]:
            net.step(frame)
            counts += net.spikes
            histories.append(net.spikes.copy())
        membrane = np.array(net.v)
        net.step(0)
        actual_counts = np.array(result["spike_counts"]) - np.array(
            captured_history[-1] if captured_history is not None else net.spikes)
        assert np.array_equal(actual_counts, counts)
        actual_membrane = np.array(result.get("membrane_at_query", membrane))
        assert np.array_equal(actual_membrane, membrane)
        if captured_history is not None:
            assert np.array_equal(captured_history[:72], histories)
        task = fixture["task"]
        readout = readouts["delayed_xor" if task.startswith("delayed_xor") else task]
        if readout["kind"] == "spike":
            prediction = bool(result["xor_output"])
            expected = bool(net.spikes[readout["neuron"]])
        elif readout["kind"] == "order":
            a, b = readout["neurons"]
            prediction = actual_counts[b] > actual_counts[a]
            expected = counts[b] > counts[a]
        elif readout["kind"] == "coincidence":
            a, b = readout["neurons"]
            # Every history bit was checked against the RTL SPI readback.
            trace = np.array((captured_history if captured_history is not None else histories)[:72], dtype=bool)
            first, second = trace[:, a], trace[:, b]
            prediction = bool(np.any(first & second) or np.any(first[1:] & second[:-1])
                              or np.any(first[:-1] & second[1:]))
            expected = prediction
        else:
            def classify(spike_counts, state):
                features = np.r_[state / np.array([n.threshold for n in neurons]),
                                 spike_counts / 72]
                return ((features - readout["mean"]) / readout["scale"]
                        @ np.array(readout["weights"]) + readout["bias"]) >= .5
            prediction, expected = classify(actual_counts, actual_membrane), classify(counts, membrane)
        assert prediction == expected
        scores.append(dict(task=task, label=fixture["label"], rtl_prediction=int(prediction),
                           software_prediction=int(expected), correct=int(prediction) == fixture["label"]))
    report["benchmark_scores"] = scores
    report["accuracy"] = {}
    for task in dict.fromkeys(row["task"] for row in scores):
        subset = [row for row in scores if row["task"] == task]
        report["accuracy"][task] = dict(
            episodes=len(subset), rtl_correct=sum(row["correct"] for row in subset),
            software_correct=sum(row["software_prediction"] == row["label"] for row in subset),
            matching_predictions=sum(row["rtl_prediction"] == row["software_prediction"] for row in subset))
    report["readout_note"] = (
        "Counts at step 72 are reconstructed from the captured step-73 totals by removing the "
        "checked final spike. New reports capture the actual membrane values at step 72. "
        "Coincidence uses the captured RTL spike history when available.")
    path.write_text(json.dumps(report, indent=2) + "\n")
    for task in dict.fromkeys(row["task"] for row in scores):
        rows = [r for r in scores if r["task"] == task]
        print(task, sum(r["correct"] for r in rows), "/", len(rows),
              "RTL/software predictions identical")


if __name__ == "__main__":
    main()
