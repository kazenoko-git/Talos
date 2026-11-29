# Spiking candidate comparison — 18 November 2026

Software simulation of draft INT16 LIF dynamics; synthetic tasks, host membrane/count readout. No hardware area, timing, power, or serial-RAM speed is measured.

Five topology/data seeds; 120 train / 60 validation / 120 test sequences per seed/task. Three threshold/leak profiles per candidate, selected on validation only; fixed ridge regularization 1. Independent RNG seeds for dataset splits. Connections are random fixed ternary signs, not trained.

| Task | 32×8 | 32×16 | 64×8 | Last input | Full input history |
|---|---:|---:|---:|---:|---:|
| delayed_recall | 99.8% ± 0.4 | 99.5% ± 0.7 | 100.0% ± 0.0 | 51.0% | 100.0% |
| temporal_order | 98.8% ± 2.2 | 99.2% ± 1.2 | 99.7% ± 0.7 | 51.0% | 100.0% |
| noisy_state | 97.5% ± 0.8 | 96.8% ± 1.9 | 97.8% ± 1.3 | 48.7% | 92.2% |

Noisy-state majority-vote baseline: 98.0% (same first 16 observed event frames; ties predict class 1).

± is sample standard deviation across five seeds, not a confidence interval.

## Interpretation limits

- Recurrent gain is held at 2 per edge; fan-in changes recurrent drive as well as connectivity. A gain-normalized ablation is needed before attributing differences to connectivity alone.
- Readout uses final membrane potentials and whole-sequence spike counts. These are host features here; on-chip spike counters are not assumed implemented. Count their host traffic/state cost before making deployment claims.
- Each episode resets state, then integrates 20 steps. Inputs use six of the available sixteen channels. Temporal-order classes share event counts and final input; delayed recall also has no informative final input. Noisy-state recovery is a simple denoising task, not continuous forecasting.
- Dataset splits contain independently drawn distractors/noise but the same synthetic generation rules. These results do not establish real-world generalization.
- Full-history baselines receive the same event stream and can retain every frame. Model/state/feature costs differ; this is a quality baseline, not equal hardware resources.
- Random topology streams are reproducible but not structurally identical between sizes. More seeds and controlled graph ablations would be needed for a strong ranking.
- Logical image size counts graph, parameters, membranes, two spike bitmaps and a 16-byte header allowance; it excludes alignment changes, readout features, protocol buffers and external RAM burst overhead.

Run: `.venv/bin/python scripts/compare_spiking_candidates.py`. Raw per-seed results and activity statistics: `results.json`.

## Candidate resources and first-pass decision

| Candidate | Recurrent slot visits/step | Logical image bytes |
|---|---:|---:|
| 32×8 | 256 | 600 |
| 32×16 | 512 | 856 |
| 64×8 | 512 | 1184 |

These are payload/operation counts, not silicon area or measured RAM transactions. All three are near the ceiling on these small tasks; this run does not justify extra neurons or extra fan-in. Keep 32×8 as the least expensive baseline and retain both larger candidates for harder experiments. The 98.0% majority filter on noisy-state recovery also prevents claiming an advantage over simple temporal filtering.

Because whole-sequence spike counts are supplied to the host readout, delayed recall can partly reflect memory in those counters. Final-membrane-only and recurrence-disabled ablations are required to isolate memory contributed by recurrent neurons. No hardware resource decision is frozen by this software experiment.
