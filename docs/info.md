## How it works

Talos 2 is a programmable **spiking neuromorphic processor** packing **64 persistent leaky-integrate-and-fire (LIF) neurons** and **512 programmable synapse slots** (8 incoming connections per neuron) onto a 2×2 GF180MCU D tile (`711.20 × 325.36 µm`).

Instead of hardcoding who talks to whom, every incoming synapse can be programmed at runtime to a ternary weight:

- **`+1` (excitatory):** nudges the neuron closer to firing.
- **`-1` (inhibitory):** pushes it back down.
- **`0` (disabled):** ignores the sender.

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

**Physical implementation from GDS:**

![Talos 2 GF180MCU D 2x2 chip diagram rendered from GDS](images/talos2-chip-diagram.png)

**Why one shared engine?** Area. Rather than building 64 separate arithmetic units, Talos 2 passes **one pipelined LIF engine** across neurons 0–63 in sequence. At the start of each logical step, recurrence reads a frozen snapshot of the previous complete 64-bit spike vector so update order never alters network behavior. Each neuron leaks, integrates incoming and recurrent current, fires at threshold, resets its membrane on firing, and writes its updated state back to memory. Once all 64 neurons finish, the complete new 64-bit spike vector is published and `irq` asserts.

**External memory & step latency:** The network graph, parameters, and persistent membranes live in external serial SRAM (up to 128 KiB addressable). Talos 2 initializes sequential access and quad mode (`0x38`), then streams data over four QSPI lines with **no on-chip neuron cache**. A standard 64×8 image takes **1,152 bytes**:

- **512 bytes** — connection graph
- **512 bytes** — neuron parameters
- **128 bytes** — persistent 16-bit membrane states

Because every step streams the network across external serial memory, one complete 64-neuron timestep takes **23,296 core cycles** — **582.4 µs at 40 MHz** (5 V `main` variant) or **~862.8 µs at 27.0 MHz** (3.3 V `talos2-3v3` variant), before host SPI traffic. The core clock is *not* the network timestep rate.

## How to test

1. **Power & clock:** Power the board at its matching supply voltage and drive `clk` (`main` = **5 V / 40 MHz**; `talos2-3v3` = **3.3 V / 27.0 MHz**). Use the layout that matches the actual board supply — **do not** connect a 3.3 V-only host directly to 5 V outputs without level shifting.
2. **Reset:** Hold `rst_n` low for at least **10 clock cycles**, then allow SRAM initialization to finish after reset releases.
3. **Talk over SPI Mode 0 (MSB first):** Keep host `SCK <= core_clock / 16` (**1 MHz** is a safe starting point). Each transaction begins with a register address (set bit 7 for reads), followed by the data byte(s):

| Pin | Function |
| --- | --- |
| `ui[0]` | Host SPI `SCK` |
| `ui[1]` | Host SPI `MOSI` |
| `ui[2]` | Host SPI `CS#` (active-low) |
| `uo[0]` | Host SPI `MISO` |
| `uo[1]` | Result interrupt (`IRQ`) |
| `uo[2]` | Core `busy` indicator |

4. **Sanity-check the chip:** Read register **`6`** (returns `64` neurons), register **`7`** (returns fan-in `8`), and register **`0x25`** (returns protocol version `0x21`).
5. **Run a network:** Use the portable C driver in `software/host/talos.c` to upload a graph/parameter image, clear neuron state, write a 16-bit input event frame, and trigger a step (`0x00` write `0x01`). Poll status or wait for `uo[1]` (`irq`), read the 8 spike bytes (`0x08–0x0F`), and acknowledge the result (`0x00` write `0x08`) before starting the next step. The driver also supports membrane inspection and abort/recovery.

**Simulation & FPGA verification:**
- Run `make test-spiking test-host test-sqi` for reference, engine, host, and memory regressions.
- Run `make -C test` for the full submission pin test (programs a 64×8 model over SPI and compares all spikes and membranes against the software oracle). Fabrication CI repeats this test on the routed gate netlist:

![Talos 2 5 V gate-level waveform showing Host SPI, QSPI SRAM, busy, and irq](images/talos2-5v-waveform.jpg)

- The frozen shared image was also replayed bit-for-bit across **704 episodes / 51,392 steps** on a remote FabricFox FPGA (`fpga-4`, 20 MHz core clock, RP2350 SPI host at 250 kHz, 2 KiB FPGA-local serial/SQI memory emulator):

![Talos 2 running on TT FPGA emulation board 4](images/fpga-board4.jpg)

*(FPGA emulation validates digital behavior, not carrier-mounted external SRAM, final shuttle metal-fill density, or fabricated ASIC timing/power; hardware/software agreement is separate from task classification accuracy.)*

## External hardware

Normal ASIC operation requires an external Mode-0 SPI/SQI SRAM compatible with the **23LC1024** command set, supporting sequential transfers, **`0x38`** (enter quad mode), and **`0xFF`** (exit quad mode / reset). Verify your part's supply and I/O voltage ratings — not every serial SRAM supports both 5 V operation and 4-bit QSPI transfers.

| Pin | SRAM signal | Direction |
| --- | --- | --- |
| `uio[0]` | `SCK` | Output |
| `uio[1]` | `IO0` | Bidirectional |
| `uio[2]` | `IO1` | Bidirectional |
| `uio[3]` | `CS#` | Output |
| `uio[4]` | `IO2` | Bidirectional |
| `uio[5]` | `IO3` | Bidirectional |

Include proper supply decoupling, defined idle levels (`IO3` must not be tied permanently high in quad mode), and voltage translation wherever host and chip voltages differ. Carrier PCB design and physical external-SRAM validation remain separate from the remote FPGA tests.
