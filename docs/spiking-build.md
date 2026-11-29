# Talos 2 implementation guide — SNN-0x21

Architecture frozen on 29 November 2026. Current wrapper: 64 neurons, eight incoming slots, INT16 membranes, cache off and quad-SPI carrier RAM. Simulation, routed physical-design results and real-FPGA replay are available; physical carrier SRAM and final assembled-chip signoff remain pending. See [architecture](talos2-spiking-architecture.md), [fabrication](fabrication.md) and [remaining work](remaining-work.md).

## What now exists

- `lif_update.v`: signed INT16 persistent membrane update, wide signed current, ceil-magnitude shift leak, positive threshold firing and hard reset.
- `spiking_engine.v`: parameter/graph/state reads from external byte memory, previous-step recurrence, state writes, and atomic publication of the next spike bitmap. One physical update engine processes every neuron.
- `spi_ram.v`: ASIC-owned mode-0 serial SRAM master, sequential bursts with one byte handed to the engine at a time.
- `host_spi.v`: mode-0 host serial register interface with input synchronizers and a burst read path.
- `talos_spiking_core.v`: command/status, input frame staging, exclusive engine/host memory arbitration, IRQ, sequence numbers, abort and recovery.
- `project.v`: Tiny Tapeout submission pin wrapper; disabled `ena` releases bidirectional output enables and holds the core in reset. A state-clear is required after reselect/reset; configuration RAM is not automatically erased.
- `software/reference/spiking_image.py`: image exporter for this actual row-major sparse memory format.
- `software/host/talos.h` and `.c`: portable C driver with a user-provided SPI transport callback, image upload/readback, step launch, result read/ack, clear, abort and bounded polling.

The abandoned dense implementation and empty compute-core placeholder have been removed. Git history preserves them.

## Carrier memory and electrical boundary

The adapter sends WRMR `0x01 0x40` at reset to select sequential mode on the 23LC1024. READ `0x03` and WRITE `0x02` use a 24-bit address field with 17 active address bits. Each neuron uses four bursts: eight parameter bytes, two old membrane bytes, 8 or 16 edge bytes, and two new membrane bytes. State clear uses a single 64- or 128-byte burst. Host debug reads and writes still use single-byte transactions. The selected quad controller first sends the quad-exit/reset sequence, selects sequential mode, then sends quad-entry `0x38`. SRAM must be ready before initialization. If SRAM powers up separately or loses power, reset Talos after the SRAM is ready.

The protocol target is Microchip's [23LC1024](https://www.microchip.com/en-us/product/23LC1024), a 128K×8 serial SRAM supporting 2.5–5.5 V operation. See the [official datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/20005142C.pdf) for SPI framing and electrical limits. Provide suitable startup pulls; SIO3 is a bidirectional data pin in quad mode and must not be tied permanently high. This is a protocol/electrical candidate, not an ordered or PCB-validated part. Match the actual FPGA/ASIC IO voltage and verify power/decoupling, CS pull-up, reset/selection behavior, clock timing and board connections before use.

There is no flash or persistent model boot in this version. The host uploads the graph/parameters after RAM power loss. Physical SPI SRAM provides no transaction acknowledgment/error pin: controller completion is not proof of correct wiring or data integrity. Run memory write/readback checks on the actual board.

## Actual memory image (protocol SNN-0x21)

The image is little-endian, with compile-time N and F reported in capability registers:

| Region | Start | Size |
|---|---|---|
| Graph | 0 | N×F bytes |
| Parameters | N×F | N×8 bytes |
| Membranes | N×(F+8) | N×2 bytes |

Graph order is destination neuron, then incoming slot. A byte contains the source in bits 5:0 and ternary code in bits 7:6 (`00=0`, `01=+1`, `10=−1`, `11=invalid`). Padding slots are zero bytes. Source indices must be within the instantiated network even for a zero code. The parameter record is the eight-byte format in the numerical contract: threshold, bias, recurrent gain, leak, input-channel/sign, input gain.

The hardware scans F slots, adds/subtracts the destination gain only for previous-step source spikes, performs the LIF update, and writes two membrane bytes. Neither the host nor a software matrix evaluator supplies individual synapse operations. Spikes are one-bit events; no dense INT8 layer replaces these neurons.

| Candidate | Actual external image bytes | Local spike bitmap bits (previous + next) |
|---|---:|---:|
| 32×8 | 576 | 64 |
| 32×16 | 832 | 64 |
| 64×8 | 1,152 | 128 |

These image sizes exclude any host model manifest. Earlier 600/856/1,184-byte planning totals included spike checkpoints/header allowances; those are not part of this implemented RAM image. LIF parameters and complete membrane arrays are not cached locally. Only the current neuron's working values and the two spike bitmaps remain in the core.

The selected 64×8 step takes **23,296 core cycles**, or **582.4 µs at 40 MHz** and **approximately 862.8 µs at 27 MHz**, excluding host traffic. See [latency and limitations](latency-and-limitations.md).

## Host protocol

Dedicated host mode-0 SPI, MSB first. One transaction starts with a header: bit 7 selects READ (1) or WRITE (0); bits 6:0 are register address. Writes contain exactly one following data byte and end with CS high. Reads can clock multiple bytes; the register address increments after each byte. An incomplete write payload is discarded when CS rises.

For this oversampled implementation, hold each SCK high/low phase for at least eight core clocks, MOSI stable before the rising sample edge, and CS setup/hold for at least eight core clocks. Tests sample MISO at the actual master rising edge; the submission-pin regression uses a 25 ns core period. These are tested functional interface conditions, not physical IO timing signoff. Host MISO is a dedicated output; an external arrangement is needed before sharing it with other devices that drive the same wire.

| Register | Meaning |
|---|---|
| `0x00` R | Status: bit 0 engine busy, 1 host RAM transfer busy, 2 state valid, 3 result pending, 4 RAM transfer complete, 5 command error, 6 engine error |
| `0x00` W | Exactly one command: `1` start, `2` clear neuron state, `4` abort, `8` acknowledge result/transfer/error. Combined/unknown command values are rejected. |
| `0x01–02` R/W | External event frame, low byte first |
| `0x03` R | Engine error: 0 none, 1 state-clear required, 2 invalid graph/parameters, 3 aborted step, 4 memory handshake timeout/error |
| `0x04–05` R | Completed step sequence, low byte first; wraps modulo 65536 |
| `0x06–07` R | N and F capabilities |
| `0x08–0F` R | Completed spike bitmap, low byte first, zero-padded to 64 bits |
| `0x20–22` R/W | Host RAM address, low byte first; only bit 0 valid in byte 2 |
| `0x23` W | RAM write-data staging byte |
| `0x23` R | RAM result byte, meaningful after a read |
| `0x24` W | Request RAM read (`1`) or RAM write (`2`) |
| `0x25` R | Protocol version `0x21` |

Required boot flow: read version/capabilities; upload image; clear state; write event frame; start; poll result/error; read bitmap and sequence; acknowledge; repeat. Clear overwrites only membranes, clears spikes/sequence/errors, and preserves the graph and parameters. The C driver automatically acknowledges old errors before clear and transfer completion after successful memory helper calls.

A start while busy or while an unread result exists is rejected. Graph/parameter RAM writes and host RAM transfers are allowed only when the engine is idle and no result is pending. State/input acceptance is atomic at start. Debug addresses cannot redirect active neuron reads. Read result registers only after result-pending is observed; a read started before completion is not a supported snapshot operation. Membrane inspection uses ordinary idle host RAM reads after acknowledging the completed result.

No full graph-validation pass is implemented before RUN. Records are checked as consumed during the step, including inactive invalid codes and reserved parameter bits. A fault or abort may follow earlier neuron writes; it invalidates state and requires a complete state-clear. No partial result is published. This is an explicit refinement of the earlier proposed separate VALIDATE command. It saves a separate preflight pass, but applications wanting preflight must validate the image in software before upload. Serial hardware cannot detect arbitrary corruption after a valid image is uploaded.

This version has no spike counters, refractory state, adaptation, on-chip learning, timer/autonomous mode, or pending-frame queue. Parameter/graph mutations while a step runs are rejected through the host port. Configuration/state are not protected against an independently wired external bus master; the carrier memory bus must be owned by this ASIC.

## Submission pins

- `ui[0]`: host SCK; `ui[1]`: host MOSI; `ui[2]`: host CS_n.
- `uo[0]`: host MISO; `uo[1]`: IRQ; `uo[2]`: busy.
- `uio[0]`: RAM SCK; `uio[3]`: RAM CS#.
- `uio[1]`, `uio[2]`, `uio[4]`, `uio[5]`: quad data IO0–IO3. Direction changes by transaction phase; there is no fixed quad output-enable mask. `ena=0` releases all bidirectional outputs and resets the core.
- Remaining user pins unused. ASIC pin mapping differs from the FPGA-only host adapter.

The selected wrapper uses quad SRAM; this is not merely an optional future experiment. No separate burst buffer or neuron cache is enabled. The memory controller pauses SCK between bytes while CS remains asserted. See [carrier wiring](../hardware/validation.md) and [historical SQI measurements](../reports/spiking-sqi/README.md).

## Reproduction

```sh
make setup
make test-spiking
make test-host
make setup-analysis
make area-spiking
```

The last target rebuilds a pinned limited 5 V Liberty subset and maps all three complete cores. This subset experiment is not the production cell selection or timing closure. See the [build report](../reports/spiking-burst-2026-11-24/README.md) for source hashes, area, tests and cycle counts.

The controller pauses SCK between bytes while CS stays low. The engine consumes each byte as it arrives using the existing serial shift registers and neuron working registers. There is no separate burst buffer. A future ping-pong buffer would need to demonstrate that overlapping reads and compute offsets its area cost. Physical carrier SRAM validation and final assembled-chip signoff remain open; routed core evidence is linked from the fabrication guide.
