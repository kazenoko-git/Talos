# Harder temporal comparison — 18 November 2026

Software INT16 LIF reference only. Five seeds; 300 training, 150 validation and 300 test episodes per task/seed; 72 timesteps. Six threshold/leak profiles and three ridge strengths, selected on validation separately for each of four ablations. Test labels never select a profile. No trained recurrent weights.

| Task | Candidate | Recurrence + counts | Recurrence, no counts | No recurrence + counts | Neither |
|---|---|---:|---:|---:|---:|
| delayed_recall | 32×8 | 63.9 ± 2.7 | 48.9 ± 3.0 | 62.9 ± 6.8 | 48.5 ± 3.3 |
| delayed_recall | 32×16 | 64.2 ± 4.1 | 47.7 ± 2.3 | 62.9 ± 6.8 | 48.5 ± 3.3 |
| delayed_recall | 64×8 | 64.2 ± 2.5 | 49.9 ± 3.4 | 63.1 ± 6.5 | 48.9 ± 3.5 |
| temporal_order | 32×8 | 50.4 ± 1.7 | 50.7 ± 1.5 | 51.3 ± 3.6 | 48.6 ± 4.5 |
| temporal_order | 32×16 | 50.7 ± 2.3 | 50.1 ± 2.8 | 51.3 ± 3.6 | 48.6 ± 4.5 |
| temporal_order | 64×8 | 52.2 ± 0.4 | 51.0 ± 4.2 | 51.2 ± 3.1 | 49.0 ± 3.8 |
| interval | 32×8 | 99.7 ± 0.6 | 50.1 ± 3.6 | 100.0 ± 0.0 | 51.3 ± 2.6 |
| interval | 32×16 | 99.3 ± 1.0 | 49.4 ± 2.6 | 100.0 ± 0.0 | 51.3 ± 2.6 |
| interval | 64×8 | 100.0 ± 0.0 | 50.1 ± 2.5 | 100.0 ± 0.0 | 50.9 ± 2.9 |
| delayed_xor | 32×8 | 50.2 ± 3.9 | 48.1 ± 4.8 | 49.5 ± 3.1 | 48.7 ± 1.0 |
| delayed_xor | 32×16 | 49.0 ± 3.0 | 48.7 ± 5.1 | 49.5 ± 3.1 | 48.7 ± 1.0 |
| delayed_xor | 64×8 | 47.5 ± 2.6 | 48.5 ± 2.0 | 49.7 ± 2.8 | 49.5 ± 2.0 |

Values are percent accuracy, mean ± sample SD across five seeds. The four main columns tune each ablation independently. Raw JSON also includes the counterfactual of removing recurrence while keeping the selected recurrent model/readout fixed (distribution shift included).

| Task | Last input | Input counts | Full history ridge | Task-aware cue state machine |
|---|---:|---:|---:|---:|
| delayed_recall | 50.0 | 65.1 | 69.7 | 100.0 |
| temporal_order | 50.0 | 50.1 | 79.1 | 100.0 |
| interval | 50.0 | 48.5 | 85.3 | 100.0 |
| delayed_xor | 50.0 | 51.1 | 51.2 | 100.0 |

## Scope and controls

- Jittered cue placement, 72-step streams, intervening distractors on data channels, and identical final query events remove the previous easy final-input shortcut. Order and interval tasks have the same cue counts across classes. XOR requires combining two cues nonlinearly.
- Cues carry a marker on input channel 6; all inputs including marker/query are available to the SNN and baselines. A small task-aware state machine reaches 100%; therefore this experiment does not establish a practical advantage over simple MCU algorithms.
- All networks still have persistent LIF membranes when recurrence is disabled; this ablation isolates recurrent connections, not all neuronal memory. No-counter mode uses final membranes only. Counter mode additionally uses host accumulated spike counts. Full history retains all input frames.
- Identical data splits and equal tuning budgets for all candidates. For a given size/seed, fan-in 8 is nested in fan-in 16. Gain remains 2 per edge, so larger fan-in also increases aggregate drive; this is not a gain-normalized connectivity experiment.
- Every simulation starts with zero state. No on-chip learning, trained topology or automatic threshold adaptation. Results apply to this draft equation/encoder/random network family, not all possible spiking architectures.
- Vectorized dynamics were cross-checked exactly against the independent scalar oracle for all three candidates with recurrence enabled/disabled.
- Hardware area, speed and RAM traffic require a complete RTL implementation. See area-status.md for the available measurements and gaps.

Run: `.venv/bin/python scripts/compare_spiking_harder.py`. Dependencies: NumPy and the standard library; exact NumPy version recorded in results.json.

## Conclusions from this run

All no-counter configurations are near chance on these longer-delay tasks. With counters, interval discrimination reaches 99–100% even after recurrence is disabled; raw input counts remain near 50%. Thus temporal integration/firing in individual LIF neurons plus readout history can encode interval information here, while recurrent connections are not necessary for that result. The experiment does not support claiming recurrence or doubling neuron count solves the hard delayed-memory/order/XOR tasks.

The six selected threshold/leak profiles are a limited family. The proposed ceil-magnitude leak removes at least one membrane unit per enabled step, so small subthreshold traces can disappear long before a delayed query. This deserves an explicit leak/encoding/topology study; it is not proof that recurrent spiking networks in general cannot retain memory.

13 reference/harness tests passed, including exact scalar/vectorized agreement for all three candidates and both recurrence modes, input validation, integrate/fire/reset, inhibition, signed decay, scheduling order, dataset balance, fixed final queries, and split reproducibility.

Mapped helper-block area and full-design limitations are in [area-status.md](area-status.md). Keep all three candidates provisional; neither these synthetic scores nor external RAM byte counts establish final silicon capacity.
