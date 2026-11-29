# Talos 2 numerical contract — SNN-0x21

Exact digital semantics verified against `src/lif_update.v`, `src/spiking_engine.v`, `src/talos_spiking_core.v`, and `software/reference/spiking_oracle.py` on **29 November 2026**. This document defines bit-exact digital behavior, not electrical timing.

---

## State & events

- **Network size:** `N = 64` persistent LIF neurons, `F = 8` incoming recurrent slots per neuron. One logical step updates every neuron once.
- **Spikes & inputs:** Recurrent spikes `S_prev[j]` and external input events `E[c]` (`c ∈ 0..15`) are **1-bit Booleans**, not INT8 activations.
- **Membrane state:** Signed **INT16** (`−32768` to `+32767`), resting/reset value `0`.
- **Not included in this version:** Refractory counters, spike-rate adaptation, synaptic traces, and on-chip learning.

---

## Bit packing: ternary synapses & parameters

### Connection slot record (1 byte per slot, 8 slots per neuron)

```text
  Bit:   7    6   │  5    4    3    2    1    0
       ┌──────────┼─────────────────────────────┐
       │  weight  │       source index          │
       │   code   │          (0..63)            │
       └──────────┴─────────────────────────────┘
```

| `bits[7:6]` | Weight | Meaning |
| --- | :---: | --- |
| `00` | `0` | Disabled / padding slot |
| `01` | `+1` | Excitatory |
| `10` | `−1` | Inhibitory |
| `11` | **Invalid** | Triggers engine error `2` on use |

*Packing pitfall:* Always map signed `−1` explicitly to code `10` (`2`), **not** `(-1) & 3` (which produces forbidden code `11`). Source indices must be `< N` even for disabled (`00`) slots.

### Neuron parameter record (8 bytes per neuron, little-endian)

| Byte(s) | Field | Type / valid range |
| --- | --- | --- |
| `0–1` | **Threshold `T`** | Signed INT16, strictly positive (`1..32767`) |
| `2–3` | **Bias `B`** | Signed INT16 (`−32768..+32767`) |
| `4` | **Recurrent gain `G`** | UINT7 (`0..127`; bit 7 must be `0`) |
| `5` | **Leak selector `s`** | `0` (leak disabled) or `1..7` (shift amount) |
| `6` | **External input map** | Bits `[3:0]` = channel `0..15` · bits `[5:4]` = ternary weight code (`00`/`01`/`10`; `11` invalid) · bits `[7:6]` = reserved `0` |
| `7` | **External gain `H`** | UINT8 (`0..255`) |

*Validation behavior:* `software/reference/spiking_image.py` validates images at export time; RTL checks every graph and parameter record on use during a step (including reserved bits and disabled-slot indices). Encountering an invalid record mid-step halts with engine error `2`, invalidates state, publishes no partial result, and requires a state-clear before resuming.

---

## Step equation & exact evaluation order

For each neuron `i ∈ 0..63`, evaluated in wide signed temporaries:

```text
I_rec = G[i] × Σ_{e=0..7} ( w[i, e] × S_prev[src[i, e]] )
I_ext = H[i] × w_ext[i] × E[channel[i]]
```

*(Because weights are ternary, these multiplications are implemented as conditional additions/subtractions — no hardware multiplier is required. Bias `B[i]` is applied once per neuron per step.)*

### Ceil-magnitude leak (eliminating Talos 1's integer residue)

In Talos 1, arithmetic right-shifting `V >>> 3` stopped decaying at `V = 7` (because `7 >>> 3 = 0`). Talos 2 fixes that intentionally so subthreshold membranes always reach rest (`0`) from either sign:

- If `s == 0`: `L = 0` (leak disabled).
- If `s ∈ 1..7`: `D = ceil(|V_old| / 2^s)` using integer arithmetic, and:
  - `L = +D` when `V_old > 0`
  - `L = −D` when `V_old < 0`
  - `L = 0` when `V_old == 0`

### Integration, threshold & hard reset

```text
A = V_old − L + I_rec + I_ext + B

if (A >= T):
    S_next[i] = 1
    V_next[i] = 0
else:
    S_next[i] = 0
    V_next[i] = clamp(A, −32768, +32767)
```

- **Accumulator width:** `lif_update.v` uses **signed 18-bit** arithmetic for `A`. The worst-case magnitude bound (`32768 + 32768 + 8×127 + 255 = 66,807`) exceeds signed 17-bit range (`65,536`) but fits cleanly in signed 18-bit (`131,072`). `|−32768|` is computed in a widened temporary.
- **No silent wraparound:** Retained membrane saturation to `[−32768, +32767]` is defined behavior; internal overflow under valid parameters is a bug.
- **Inclusive spike test:** `A >= T` emits at most one spike per neuron per step and discards excess potential via hard reset to `0`.

---

## Temporal & publication rules

1. **Snapshot at step start:** `E[0..15]` and `S_prev[0..63]` are frozen when `START` is accepted. Every neuron reads the same `S_prev` even though neurons update sequentially.
2. **In-place membrane writes:** Safe because each neuron reads only its own `V_old` while recurrence reads `S_prev`. Next spikes `S_next` remain isolated until all 64 neurons complete, then publish atomically alongside sequence increment and IRQ.
3. **Host frame semantics:** Writes to `E` while busy raise command error. Multiple physical events on the same channel within one host frame collapse into one Boolean bit.

## Intentional differences from Talos 1

Talos 1 used signed INT8 membranes, arithmetic-right-shift leak (leaving a non-zero floor), global threshold/gain, fixed neighbor wiring, and pre-saturated INT8 currents. Keep Talos 1's legacy oracle separate — do not expect bit-for-bit trajectory equality between two different neuron equations.

## Worked examples

| Trace | Setup & inputs (unspecified params = 0) | Expected completed states & spikes |
| --- | --- | --- |
| **Integrate, fire, reset** | 1 neuron, `T=10`, `H=6`, `w_ext=+1`, `s=0`; inputs `1` then `1` | Step 1: `V=6, spike=0` · Step 2: `V=0, spike=1` |
| **Previous-step recurrence** | 2 neurons, `T=5`, `s=0`; n0 gets `H=6` (`w_ext=+1`); n1 has `+1` from n0 with `G=6`; inputs `1` then `0` | Step 1: `V=[0,0], spikes=[1,0]` · Step 2: `V=[0,0], spikes=[0,1]` *(n1 must not fire on step 1)* |
| **Ceil-magnitude decay** | 1 neuron, `s=3`, no input/bias/recurrence, `V_old=+7` | `7 → 6 → 5 → 4 → 3 → 2 → 1 → 0` *(sign-reversed for `V_old=−7`)* |
