"""Score actual sensor-window RTL spikes with the frozen host linear readout."""
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

def main():
    directory = ROOT / 'reports/real-activity'
    fixture_path = directory / 'rtl-episodes.json'
    fixture = json.loads(fixture_path.read_text())
    rtl = json.loads((directory / 'rtl-results.json').read_text())
    model = json.loads((directory / 'readout.json').read_text())
    assert rtl['fixture_sha256'] == hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    assert rtl['image_sha256'] == fixture['image_sha256']
    assert rtl['exact_spikes'] and rtl['exact_membranes']
    rows = []
    for expected, actual in zip(fixture['episodes'], rtl['episodes'], strict=True):
        history = [int(frame, 16) for frame in actual['spike_history_hex'][:128]]
        counts = np.array([sum((frame >> i) & 1 for frame in history) for i in range(64)])
        assert counts.tolist() == expected['expected_spike_counts']
        scores = ((counts / 128 - np.array(model['mean'])) / np.array(model['scale'])) @ np.array(model['weights'])[:-1] + np.array(model['weights'])[-1]
        prediction = int(scores.argmax())
        assert prediction == expected['software_prediction']
        rows.append(dict(test_window=expected['test_window'], label=expected['label'],
                         rtl_prediction=prediction, software_prediction=expected['software_prediction']))
    output = dict(episodes=rows, exact_sensor_spike_counts=True, matching_predictions=len(rows),
                  exact_spikes=True, exact_membranes=True,
                  scope='Six representative sensor windows; not the full held-out dataset.')
    (directory / 'rtl-summary.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output, indent=2))

if __name__ == '__main__':
    main()
