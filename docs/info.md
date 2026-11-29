## How it works

Talos 2 is a programmable spiking processor with 64 leaky-integrate-and-fire
neurons and eight programmable incoming connections per neuron. Each connection
is excitatory (+1), inhibitory (-1), or disabled (0). Each neuron has a signed
16-bit membrane, threshold, leak, recurrent gain, bias and input-event mapping.

One arithmetic engine updates the neurons in sequence. Recurrence uses the
previous complete spike vector, so neuron order does not change the simulated
network. A neuron leaks, integrates its input and recurrent current, fires at
threshold, and resets its membrane on firing. The complete 64-bit spike vector
is published after all neurons finish. The host starts each logical timestep;
A complete 64-neuron step takes 23,296 core cycles: 582.4 µs at 40 MHz or
approximately 862.8 µs at 27 MHz, before host communication.
The main-branch core target is 40 MHz; the 3.3 V variant targets approximately
27 MHz. Neither is the network timestep rate.

Graph, parameters and persistent membranes reside in external serial SRAM.
Talos initializes sequential access and quad mode, then uses four data lines
for SRAM transfers. The selected configuration has no neuron cache. The basic
64x8 model image occupies 1152 bytes: 512 graph bytes, 512 parameter bytes and
128 membrane bytes. The external memory interface addresses 128 KiB.

## How to test

Supply the final board at its specified voltage and provide a core clock on
`clk`. The main branch selects a 5 V core supply and
40 MHz clock; `talos2-3v3` selects 3.3 V and approximately 27 MHz. Use the
variant matching the actual board supply and its corresponding layout. Hold `rst_n` low for at least ten clock cycles and allow SRAM
initialization to complete after reset. Do not connect a 3.3 V-only host
directly to 5 V outputs; use suitable voltage translation on the carrier.

The host interface is SPI mode 0, MSB first. `ui[0]` is SCK, `ui[1]` is MOSI,
`ui[2]` is active-low CS and `uo[0]` is MISO. A transaction starts with the
register address (bit 7 set for reads), followed by the data byte(s).
Keep host SCK at or below core-clock/16; 1 MHz is a conservative starting point.

Read registers 6 and 7 to obtain 64 neurons and fan-in 8. Register 0x25 reports
protocol version 0x21. Use the portable host driver in `software/host/talos.c`
to upload a graph/parameter image, clear neuron state, set the 16-bit input
event frame and start a step. Poll status or wait for `uo[1]` (result IRQ), read
the eight spike bytes and acknowledge the result before starting another step.
`uo[2]` indicates busy. The driver also supports state reads and abort/recovery.

`make test-spiking test-host test-sqi` runs reference, engine, host and memory
regressions. `make -C test` runs the submission pin test. The fabrication
workflow repeats that pin test on the routed gate netlist and publishes a
waveform and test results. The pin test programs a full 64x8 model through SPI
and checks spikes and all membranes against the software oracle.

The frozen shared image has also been compared against the RTL and a real
remote FabricFox FPGA. The physical FPGA uses a separate FPGA-local serial/SQI
memory emulator and a 20 MHz core clock; it does not validate a carrier-mounted
SRAM or physical ASIC operation. Task accuracy and hardware/software agreement
are separate measurements. See the repository reports for the datasets and
limitations.

## External hardware

An external mode-0 SPI/SQI SRAM compatible with the 23LC1024 command set is
required for normal ASIC operation. The SRAM must support sequential transfers,
the 0x38 quad-entry command and 0xFF quad-exit/reset sequence. A compatible
part must have verified supply and I/O ratings; do not assume every serial SRAM
variant supports both 5 V operation and the required four-bit transfers.

SRAM wiring: `uio[0]` SCK, `uio[1]` IO0, `uio[2]` IO1, `uio[3]` CS#, `uio[4]`
IO2 and `uio[5]` IO3. Clock and CS are outputs; the four data directions change
between reads and writes. Add proper decoupling, defined idle levels and voltage
translation where needed. The carrier PCB and physical external-SRAM validation
are separate work from the remote FPGA tests.
