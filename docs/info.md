## How it works

Talos 2 is a programmable **spiking neuromorphic processor** built for ASIC by Hack Club, packing **64 persistent leaky-integrate-and-fire (LIF) neurons** and **512 programmable synapse slots** (8 incoming connections per neuron) onto a 2×2 GF180MCU D tile (`711.2 × 325.36 µm`).

Instead of hardcoding who talks to whom, every incoming connection slot can be programmed at runtime to a ternary weight:

- **`+1` (excitatory):** pushes the neuron closer to firing.
- **`-1` (inhibitory):** pulls it back down.
- **`0` (disabled):** ignores the sender (so not all 512 slots need to be active).

Each neuron carries a signed **16-bit membrane potential** plus its own programmable threshold, leak, recurrent gain, bias, and input-event mapping.

```text
Host (SPI Mode 0) ──► 16-bit input frame
                             │
                             ▼
  Frozen 64-bit spikes ──► [ 1 shared pipelined LIF engine ] ◄──► 4-wire QSPI ◄──► External SRAM
       (from t - 1)        visits neurons 0..63 in order           (no cache)      (1,152 B image)
                             │
                             ▼
                     8-byte spike vector + IRQ ──► Host readout
```

**Shared sequential engine:** To fit inside the tile area budget, Talos 2 shares **one pipelined LIF engine** across all 64 neurons in sequence. At step start, recurrence reads a frozen snapshot of the previous complete 64-bit spike vector so update order never alters simulated network behavior. Each neuron leaks, integrates incoming and recurrent current, fires at threshold, resets its membrane to zero on firing, and writes its updated state back to memory. Once all 64 neurons finish, the complete new 64-bit spike vector is published together with an interrupt.

**External memory & step latency:** The connection graph, neuron parameters, and persistent membranes live in external serial SRAM (128 KiB addressable). Talos 2 initializes sequential access and quad mode, then transfers data over four QSPI lines with **no on-chip neuron cache**. A basic 64×8 image takes **1,152 bytes**: 512 graph bytes, 512 parameter bytes, and 128 membrane bytes.

Because every logical timestep streams the network across external serial memory, one complete 64-neuron step takes **23,296 core cycles**: **582.4 µs at 40 MHz** (5 V `main` variant) or **~862.8 µs at ~27 MHz** (3.3 V `talos2-3v3` variant), before host SPI traffic. The core clock is *not* the network timestep rate.

## How to test

1. **Power & clock:** Supply the board at its specified voltage and drive `clk` (`main` = **5 V / 40 MHz**; `talos2-3v3` = **3.3 V / ~27 MHz**). Match the selected variant to the actual board supply — **do not** connect a 3.3 V-only host directly to 5 V outputs without voltage translation.
2. **Reset:** Hold `rst_n` low for at least **10 clock cycles**, then allow SRAM initialization to finish after reset releases.
3. **Host SPI Mode 0 (MSB first):** Keep host `SCK <= core_clock / 16` (**1 MHz** is a conservative starting point). Each transaction starts with a register address (bit 7 set for reads), followed by the data byte(s):

| Pin | Function |
| --- | --- |
| `ui[0]` | Host SPI `SCK` |
| `ui[1]` | Host SPI `MOSI` |
| `ui[2]` | Host SPI `CS#` (active-low) |
| `uo[0]` | Host SPI `MISO` |
| `uo[1]` | Result interrupt (`IRQ`) |
| `uo[2]` | Core `busy` indicator |

4. **Identify the chip:** Read register **`6`** (returns `64` neurons), register **`7`** (returns fan-in `8`), and register **`0x25`** (returns protocol version `0x21`).
5. **Run a network:** Use the portable C driver in `software/host/talos.c` to upload a graph/parameter image, clear neuron state, write a 16-bit input event frame, and trigger a step. Poll status or wait for `uo[1]` (result IRQ), read the 8 spike bytes, and acknowledge the result before starting another step. The driver also supports membrane reads and abort/recovery.

**Simulation & FPGA checks:**
- `make test-spiking test-host test-sqi` runs reference, engine, host, and memory regressions.
- `make -C test` runs the submission pin test (programs a full 64×8 model over SPI and compares all spikes and membranes against the software oracle). Fabrication CI repeats this pin test on the routed gate netlist and publishes waveforms and results.
- The frozen shared image was also replayed bit-for-bit on a remote FabricFox iCE40UP5K FPGA (reported 20 MHz core clock, 2 KiB FPGA-local serial/SQI memory emulator). FPGA emulation validates synthesized logic and host SPI behavior, not carrier-mounted external SRAM or fabricated ASIC timing/power, and hardware/software agreement is separate from task accuracy. See the repository reports for full datasets and caveats.

## External hardware

Normal ASIC operation requires an external Mode-0 SPI/SQI SRAM compatible with the **23LC1024** command set, supporting sequential transfers, **`0x38`** (enter quad mode), and **`0xFF`** (exit quad mode / reset). Verify your chosen part's supply and I/O voltage ratings — do not assume every serial SRAM supports both 5 V operation and 4-bit QSPI transfers.

| Pin | SRAM signal | Direction |
| --- | --- | --- |
| `uio[0]` | `SCK` | Output |
| `uio[1]` | `IO0` | Bidirectional |
| `uio[2]` | `IO1` | Bidirectional |
| `uio[3]` | `CS#` | Output |
| `uio[4]` | `IO2` | Bidirectional |
| `uio[5]` | `IO3` | Bidirectional |

Include local supply decoupling, defined idle levels, and voltage translation where host and chip rails differ. Carrier PCB design and physical external-SRAM validation remain separate from the remote FPGA tests.
