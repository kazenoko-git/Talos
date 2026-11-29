# Talos 2 numerical contract — SNN-0x21

Implemented semantics checked against `lif_update.v`, `spiking_engine.v`, `talos_spiking_core.v` and the scalar oracle on 29 November 2026. This specifies digital behavior, not electrical timing.

## State and events

- Selected N = 64 persistent LIF neurons; one logical network step updates every neuron once.
- Recurrent spikes `S_prev[j]` and external events `E[c]` are Boolean, not signed INT8 activations.
- Membrane state: signed INT16, −32768 through 32767.
- Reset/rest potential is zero. No refractory counter, adaptation, synaptic trace state, or on-chip learning is included in the minimum version.
- A 16-channel external event frame can drive any neuron through its input mapping.

## Ternary synapses and parameters

Each recurrent record is one byte: source index in bits 5:0, weight code in bits 7:6. Codes: 00=0, 01=+1, 10=−1, 11=invalid. Convert signed weights to codes before packing: masking signed −1 with 3 would give the forbidden code 11.

Each neuron has eight recurrent slots. All active recurrent slots use its nonnegative UINT7 gain G (stored in one byte; bit 7 must be zero). Its external input has a separate UINT8 gain H, selected input channel 0–15, and ternary input weight. Bias B is signed INT16. Threshold T is positive signed INT16 (1–32767). Leak selector is 0 (disabled) or a shift s from 1 through 7.

Eight-byte parameter record, little-endian:

| Byte | Meaning |
|---|---|
| 0–1 | Threshold, signed INT16, positive |
| 2–3 | Bias, signed INT16 |
| 4 | Recurrent gain G, 0–127 |
| 5 | Leak selector, 0–7 |
| 6 | External channel in bits 3:0; weight code in bits 5:4; bits 7:6 reserved zero |
| 7 | External gain H, 0–255 |

Disabled connections use code 00. Code 11 and out-of-range sources are invalid regardless of activity. The exporter validates its input; RTL validates graph and parameter records on use during each step. There is no separate pre-run graph-validation pass. Host memory transfers are blocked during execution and while a result is pending. Invalid records may be encountered after earlier membranes were written: an error invalidates state and requires a clear before resuming.

## Step equation and exact order

For each neuron i, calculate in sufficiently wide signed temporaries:

`I_rec = G[i] * sum(w[i,e] * S_prev[src[i,e]])` over its eight slots.

`I_ext = H[i] * w_ext[i] * E[channel[i]]`.

These multiplications denote repeated conditional addition/subtraction, not required multiplier hardware. Apply bias once per neuron per step, not once per edge.

Leak is deliberately specified to reach rest instead of leaving Talos 1's positive truncation residue:

- Selector 0: `L = 0`.
- Otherwise `D = ceil(abs(V_old) / 2^s)`, computed using integer arithmetic.
- `L = +D` for positive V, `−D` for negative V, and 0 for V=0.

Then:

`A = V_old − L + I_rec + I_ext + B`.

If `A >= T`, set `S_next[i] = 1` and `V_next[i] = 0`. Otherwise set `S_next[i] = 0` and `V_next[i] = clamp(A, −32768, 32767)`.

The LIF pipeline uses signed **18-bit** arithmetic for A: the conservative magnitude bound is `32768 + 32768 + 8*127 + 255 = 66807`, which exceeds signed 17-bit range but fits signed 18-bit. abs(−32768) requires a widened temporary. Never narrow or saturate the synaptic sum before this update in the new profile. If pipelined, hold each neuron's operands/state consistently.

Saturation of retained membrane state is defined behavior. Internal arithmetic overflow despite legal validated parameters is a design error; invalid input/parameter records cause an explicit error rather than silent wraparound. Spike comparison is signed and inclusive (`>=`). One neuron emits at most one spike in a logical step; excess potential is discarded by hard reset.

## Temporal and publication rules

At step acceptance, freeze the external frame and S_prev from the last completed step. All recurrent reads use that bitmap, even if a source neuron has already been updated internally. Publish S_next only after all N neurons finish; increment a sequence number at the same commit point.

Membranes can be updated in place because each neuron reads only its own old membrane, while synapses read S_prev. Keep next spikes separate. This does not permit debugging or external writers to modify active state. An abort/error after in-place writes marks state invalid; state-clear is required to resume.

Writes to the staged input frame while busy are rejected with command error. Repeated events from a channel within one frame collapse to one bit; preserving event counts requires a different input format or faster logical stepping. The host chooses the timestep and records it in the model manifest.

## Comparison with Talos 1

Talos 1 uses signed INT8 membranes, arithmetic-right-shift leak, a global gain/threshold, fixed recurrent neighbors, input drive 2×gain to the first eight neurons, and a saturated INT8 current before integration. Small positive values can stick below the leak quantum; negative shifts round differently. Those are baseline semantics, not a pattern to silently copy.

Maintain a separate legacy oracle that reproduces Talos 1 exactly. The new leak rule, current accumulation order, per-neuron settings, and potential width intentionally change trajectories. Compare task results and dynamical behavior; do not demand bit equality between two different neuron equations. Do not silently mix the two numerical profiles.

## Worked examples

Two hand-calculated starting traces (all unspecified bias/recurrence zero):

| Example | Settings and input | Expected completed states/spikes |
|---|---|---|
| Integrate, fire, reset | One neuron, T=10, external gain 6, positive input mapping, leak disabled, events 1 then 1 | Step 1: V=6, spike=0. Step 2: V=0, spike=1. |
| Previous-step recurrence | Two neurons, both T=5, leak disabled; neuron 0 receives external gain 6; neuron 1 has a +1 connection from neuron 0 with G=6; external event 1 then 0 | Step 1: V=[0,0], spikes=[1,0]. Step 2: V=[0,0], spikes=[0,1]. Neuron 1 must not fire during step 1. |

With leak shift 3 and no input/bias/recurrence, V=7 follows `7,6,5,4,3,2,1,0`; V=−7 follows the sign-reversed trajectory. This is an intentional difference from Talos 1's shift-leak residue, not a claim about which leak gives the best task accuracy.

- A single mapped event below threshold leaves persistent membrane state, then a later event triggers one spike and resets it.
- Excitatory and inhibitory recurrent edges contribute only from the previous completed step.
- No-input/no-bias/no-recurrence state decays monotonically to zero from both positive and negative values for enabled leak.
- Disabled leak preserves subthreshold state; positive bias may intentionally cause tonic firing.
- Exact threshold equality, negative extreme state, maximum fan-in, saturation, invalid codes, duplicate slots, and zero gain are defined and tested.
- The implemented engine is sequential; previous-step recurrence defines order-independent neuron dynamics, without claiming verification of hypothetical multi-lane implementations.
- Reset/state-clear, rejected input frames, aborted steps, and snapshot timing have explicit outcomes.
