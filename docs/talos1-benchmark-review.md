# Talos 1 benchmark recap and implications for Talos 2

Reviewed and rerun on 22 October 2026 using Talos 1 checkout revision `9985bf6`. The current suite contains **ten benchmark demos**, plus five functional tests and the separate direction classifier: **16 tests passed**. The first eight are likely the set remembered in conversation.

These are RTL simulations plus host-side Python ridge readouts, not measurements from silicon or eight/ten proven practical ML capabilities. Readouts often consume all 16 membrane potentials. The current SPI driver samples MISO late within the high phase; this test pass does not certify a real SPI master's maximum speed.

## First eight demos

| Demo | Current rerun result | What it establishes and what it does not | Design/benchmark response |
|---|---|---|---|
| 1. Regression/estimation | R² = 0.945 after tuning | High threshold, gain 1, and 50% leak retain useful subthreshold information on a repeated waveform. The original poor result was not proof that spiking must be replaced by INT8 dense arithmetic. Encoding is a quantized binary channel pattern, despite the comment calling it rate coding. | Keep inspectable membrane state; tune encoding/leak/gain/threshold; test unseen waveforms and compare direct-input regression. |
| 2. Forecasting | One-step R² = 0.563; MSE = 0.0361 | Tracks one repeated period-10 sawtooth from thresholded inputs. Only the one-step horizon is evaluated. It establishes neither a 1–2-step memory ceiling nor useful superiority over simple history models. | Test memory and multiple horizons, periods and noise; compare persistence and equal-input history baselines. |
| 3. Denoising | Noisy input 60%; reconstruction 40% | This configuration makes the chosen noisy example worse. The assertion only checks output length. It does not prove that trainable recurrent weights are necessary or sufficient. | Programmable topology/parameters permit tuning; test several noise seeds, compare a simple temporal filter, and require an actual quality target. |
| 4. Anomaly detection | 100% | Separates repeated 1010 versus 1100 patterns. Test trials reuse the same two patterns; the log's “unseen patterns” wording is misleading. | Hold out anomaly families, timing jitter, and background variations; report recall and false-positive rate. |
| 5. Sensor fusion | 100% | Learns four repeated Boolean input combinations at one fixed channel delay. It does not map a coincidence window. | Sweep delay, missing events, jitter, and distractors. Programmable input mapping and leak should expose the window. |
| 6. Direction/localization | 100% | Two repeated opposite sweeps. The final input channel alone identifies direction, so a temporal-memory claim is not established. | Use opposing sequences with identical final input and matched channel/event counts; compare last-input and history baselines. |
| 7. Temporal segmentation | 95% | Labels quiet versus burst phases, but current input directly encodes the label. | Include ambiguous current inputs, hysteresis/transitions, held-out runs, and latency; compare a direct-input rule. |
| 8. Embeddings/clustering | Intra-class cosine 1.000; selected inter-class cosine 0.000 | Identical reset/input sequences reproduce identical states, and two chosen motifs differ. No robust embedding or compression claim follows. | Test within-class jitter/noise, more classes, held-out instances, and bytes transmitted versus raw input. |

## Two additional demos

9. **Control:** error 2.00 → about 0.00 in a small proportional-control simulation. The readout is trained on seven encoded error states; the reservoir is reset before each action. It is not evidence of learned temporal control. Compare a simple proportional controller, retain state in a separate temporal experiment, and use a held-out plant/disturbance.
10. **Impulse decay:** `[21, 19, 17, 15, 14, 13, 12, 11, 10, 9, 8, 7, 7, 7, 7, 7]`. This correctly records the INT8/shift-leak quantization floor. The seeded state stays subthreshold; this is not autonomous spiking generation. Use a separate explicitly excitatory recurrent network to test oscillation and actual nonzero spikes over a declared duration.

## What really needs improving

1. **Programmability:** fixed neighbors and global settings restrict task tuning. Add programmable ternary connections, input mapping, and heterogeneous neuron parameters.
2. **Numerical dynamics:** avoid accidental leakage asymmetry/sticky residue; measure firing fraction, saturation fraction, state diversity, memory, and sensitivity to input encoding. Wider state alone does not solve encoding loss or poor topology.
3. **Compute throughput:** distinguish clock MHz, synapse operations/s, neuron updates/s, and complete steps/s. More programmable edges add work; compare pipelining and lanes with a memory-aware model.
4. **Communication:** burst event input and atomic spike outputs; avoid full membrane reads every step as the sole practical interface. Report host time and backpressure.
5. **Area/timing:** Talos 1's final utilization was about 81%, with about 86% in a placement metric. Its historical typical timing gate passed while analyzed slow-corner slack was negative. A dense render or green workflow is not full signoff.
6. **Evaluation quality:** keep synthetic demos as smoke tests, then use honest temporal splits, multiple seeds, stronger simple baselines, and at least one genuine held-out temporal task. More neurons and 100% synthetic scores are not the objective.

## Reproduction

From the Talos 1 checkout's `test/` directory, with its Python environment on PATH:

```sh
PATH="../.venv/bin:$PATH" make SIM_BUILD=/tmp/talos1-spiking-review-20261022 COCOTB_RESULTS_FILE=/tmp/talos1-spiking-review-20261022.xml COCOTB_TEST_MODULES=test,test_nn,test_benchmarks
```

The review run's log is `/tmp/talos1-spiking-review-20261022.log`; temporary files are not durable project artifacts. No baseline RTL or assertions were changed for this rerun. The old threshold/gain configuration's R² around −0.961 comes from the earlier review, not this current configuration's rerun.
