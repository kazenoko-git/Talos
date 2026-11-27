# Real sensor transfer check — UCI HAR

Dataset: Reyes-Ortiz, Anguita, Ghio, Oneto and Parra (2013), [Human Activity Recognition Using Smartphones](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones), DOI 10.24432/C54S4K, CC BY 4.0.

The official subject-disjoint split gives 7,352 training and 2,947 test windows across six activities. Each window has 128 time samples. This experiment uses total accelerometer x/y/z and gyroscope z, eight threshold event channels, the unchanged 1152-byte shared reservoir image, and a host-side linear ridge readout of 64 spike counts. It does not retrain graph weights or tune against test labels.

Threshold centers/scales use training subjects only. A fixed subset of training subjects selects ridge regularization, then the readout is refitted to the complete training set. All methods use the same split and readout family. Baseline features are per-channel mean, standard deviation and mean absolute successive difference. Reservoir features are spike counts; no extra analog features are added.

| Features | Test accuracy |
|---|---:|
| Analog sensor moments, 12 features | 84.80% |
| Encoded event moments, 24 features | 76.18% |
| Frozen shared reservoir counts, 64 features | 70.89% |

The synthetic-task image transfers imperfectly to these sensor recordings. This does not establish the best achievable reservoir accuracy, since no task-specific graph, encoder search or reservoir tuning was attempted. It does show that the existing shared image cannot justify a general classification advantage from its synthetic scores alone. This is a software accuracy comparison; no MCU/FPGA speed, energy or ASIC power advantage is claimed.

`results.json` records archive/image hashes, encoder values, subject split, selected regularization and confusion matrices. Software timings include batched feature extraction for both splits; they are not timings on an ESP32, Uno or Raspberry Pi.

Download the official UCI archive to `build/datasets/uci-har.zip`, then run:

```sh
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/benchmark_real_activity.py
SHARED_WRAPPER=1 SHARED_EPISODES=reports/real-activity/rtl-episodes.json SHARED_REPORT=reports/real-activity/rtl-results.json .venv/bin/python -m pytest -q test/test_shared_image_rtl.py
```

The generated RTL fixture contains one held-out window per activity, with expected spike counts and the software readout's prediction. The RTL replay checks every spike and membrane through the default submission wrapper and quad SRAM interface. It appends one idle step, as the existing shared-image test does; compare the first 128 spike frames to the exported sensor-window counts. This six-window replay is a representative correctness check, not an RTL evaluation of all 2,947 test windows.

The six-window submission-wrapper RTL replay passed: all 774 steps (128 sensor frames plus one idle frame per window) matched every spike and membrane value. Counts from the 128 sensor frames and all six readout predictions matched software; two of these six predictions were wrong in both implementations. This verifies agreement, not 100% classification. Run `.venv/bin/python scripts/score_real_activity_rtl.py` to regenerate the comparison.

The modeled host protocol takes 649.4 microseconds per step (see the exact `protocol_step_ns` in `rtl-results.json`), including host input/start, status/spike reads and acknowledgement at 2.5 MHz, and the fixed 585 microsecond compute wait. Host scheduling/software delay, image upload, episode clear, physical board delays and diagnostic membrane reads are excluded. This is a simulated protocol budget, not measured hardware latency.
