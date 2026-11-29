"""Frozen shared-image transfer check on UCI HAR, without changing RTL or weights.

Dataset: Reyes-Ortiz et al. (2013), doi:10.24432/C54S4K, CC BY 4.0.
Use the official subject-disjoint train/test split; choose ridge regularization
on held-out training subjects only. Runtime measurements are host software only.
"""
import hashlib
import io
import json
import platform
import time
import zipfile
from pathlib import Path

import numpy as np
from scripts.prepare_full_xor_rtl import parameters, states

ROOT = Path(__file__).resolve().parents[1]


def load(archive, split):
    def read(name):
        suffix = f'UCI HAR Dataset/{split}/{name}'
        matches = [n for n in archive.namelist() if n.endswith(suffix)]
        assert len(matches) == 1, suffix
        return np.loadtxt(io.BytesIO(archive.read(matches[0])))
    signals = ['total_acc_x', 'total_acc_y', 'total_acc_z', 'body_gyro_z']
    x = np.stack([read(f'Inertial Signals/{s}_{split}.txt') for s in signals], axis=-1)
    return x, read(f'y_{split}.txt').astype(int) - 1, read(f'subject_{split}.txt').astype(int)


def moments(x):
    return np.concatenate([x.mean(1), x.std(1), np.abs(np.diff(x, axis=1)).mean(1)], axis=1)


def reservoir(events, p):
    counts = np.zeros((len(events), 64))
    for _, spikes in states(events, p):
        counts += spikes
    return counts / events.shape[1]


def fit(x, y, alpha):
    mean, scale = x.mean(0), x.std(0)
    scale[scale < 1e-9] = 1
    z = np.column_stack([(x - mean) / scale, np.ones(len(x))])
    penalty = np.eye(z.shape[1]) * alpha
    penalty[-1, -1] = 0
    weights = np.linalg.solve(z.T @ z + penalty, z.T @ np.eye(6)[y])
    return mean, scale, weights


def predict(model, x):
    mean, scale, weights = model
    return (np.column_stack([(x - mean) / scale, np.ones(len(x))]) @ weights).argmax(1)


def main():
    path = ROOT / 'build/datasets/uci-har.zip'
    with zipfile.ZipFile(path) as outer:
        nested = [n for n in outer.namelist() if n.endswith('UCI HAR Dataset.zip')]
        if nested:
            archive = zipfile.ZipFile(io.BytesIO(outer.read(nested[0])))
        else:
            archive = outer
        train, y, subjects = load(archive, 'train')
        test, yt, test_subjects = load(archive, 'test')
    assert not set(subjects) & set(test_subjects)
    validation_subjects = sorted(set(subjects))[::4]
    validation = np.isin(subjects, validation_subjects)
    # Four sensor axes, each encoded into positive and negative threshold events.
    # All thresholds are unsupervised and fitted on training subjects only.
    def encode(x, center, scale):
        normalized = (x - center) / scale
        return np.stack([normalized > 0.5, normalized < -0.5], axis=-1).reshape(len(x), 128, 8)
    image = (ROOT / 'test/fixtures/shared64x8.bin').read_bytes()
    p = parameters(image)
    center = train[~validation].mean(axis=(0, 1))
    scale = train[~validation].std(axis=(0, 1))
    train_events, test_events = encode(train, center, scale), encode(test, center, scale)
    features = {}
    start = time.perf_counter()
    features['analog_moments'] = (moments(train), moments(test))
    analog_seconds = time.perf_counter() - start
    start = time.perf_counter()
    features['event_moments'] = (moments(train_events.astype(float)), moments(test_events.astype(float)))
    event_seconds = time.perf_counter() - start
    start = time.perf_counter()
    features['frozen_reservoir_spike_counts'] = (reservoir(train_events, p), reservoir(test_events, p))
    reservoir_seconds = time.perf_counter() - start
    results = {}
    for name, (a, b) in features.items():
        candidates = []
        for alpha in [0.1, 1, 10, 100, 1000]:
            model = fit(a[~validation], y[~validation], alpha)
            candidates.append((float(np.mean(predict(model, a[validation]) == y[validation])), alpha))
        score, alpha = max(candidates)
        # The event thresholds remain frozen. Retrain only the linear readout.
        model = fit(a, y, alpha)
        output = predict(model, b)
        matrix = np.zeros((6, 6), dtype=int)
        np.add.at(matrix, (yt, output), 1)
        results[name] = dict(features=a.shape[1], alpha=alpha, validation_accuracy=score,
                             test_accuracy=float(np.mean(output == yt)), confusion=matrix.tolist())
    payload = dict(dataset='UCI HAR doi:10.24432/C54S4K', dataset_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   image_sha256=hashlib.sha256(image).hexdigest(), train_windows=len(y), test_windows=len(yt),
                   validation_subjects=[int(s) for s in validation_subjects], train_test_subjects_disjoint=True,
                   encoder_center=center.tolist(), encoder_scale=scale.tolist(), results=results,
                   software_seconds=dict(analog_features=analog_seconds,event_features=event_seconds,
                                         reservoir=reservoir_seconds), host=platform.platform(),
                   scope='Software accuracy transfer check; no physical FPGA, MCU timing, or power claim.')
    # Export one held-out window per class for a pin-level RTL transfer check.
    selection = [int(np.flatnonzero(yt == label)[0]) for label in range(6)]
    packed = np.sum(test_events.astype(np.uint16) * (1 << np.arange(8)), axis=2)
    fixture = dict(image_sha256=hashlib.sha256(image).hexdigest(), episodes=[
        dict(task='real_activity', label=int(yt[i]), test_window=i,
             frames=packed[i].tolist(),
             expected_spike_counts=np.rint(features['frozen_reservoir_spike_counts'][1][i] * 128).astype(int).tolist(),
             software_prediction=int(output[i])) for i in selection])
    out = ROOT / 'reports/real-activity' 
    out.mkdir(parents=True, exist_ok=True)
    (out / 'results.json').write_text(json.dumps(payload, indent=2) + '\n')
    (out / 'readout.json').write_text(json.dumps(dict(mean=model[0].tolist(), scale=model[1].tolist(), weights=model[2].tolist()), indent=2) + '\n')
    (out / 'rtl-episodes.json').write_text(json.dumps(fixture, indent=2) + '\n')
    print(json.dumps(payload, indent=2))

if __name__ == '__main__':
    main()
