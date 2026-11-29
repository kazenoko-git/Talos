# Talos 2 implementation & host protocol guide — SNN-0x21

Authoritative reference for the frozen Talos 2 RTL (`64×8` LIF core, INT16 membranes, cache off, 4-wire QSPI external SRAM). For high-level design context see [architecture](talos2-spiking-architecture.md); for exact math see the [numerical contract](numerical-contract.md); for fabrication & physical signoff see [fabrication](fabrication.md).

---

## RTL & software modules

| File | Role |
| --- | --- |
| `src/lif_update.v` | Pipelined signed INT16 LIF update: ceil-magnitude shift leak, wide signed current, positive threshold firing, and hard reset to zero. |
| `src/spiking_engine.v` | Sequential 64-neuron engine: streams graph/params/membranes over the memory interface, uses `S_prev` for recurrence, writes back membranes, and publishes `S_next` atomically. |
| `src/spi_ram.v` | ASIC-owned Mode-0 SPI/SQI SRAM master using sequential bursts (pauses SCK between bytes while CS# stays low; no separate burst buffer). |
| `src/host_spi.v` | Mode-0 host SPI register peripheral with input synchronizers and auto-incrementing burst reads. |
| `src/talos_spiking_core.v` | Top core: command/status registers, 16-bit input frame staging, exclusive engine/host SRAM arbitration, IRQ, sequence counter, abort, and recovery. |
| `src/project.v` | Tiny Tapeout submission wrapper (`tt_um_kazenoko_talos2`): `RAM_QUAD=1`, `NEURONS=64`, `FANIN=8`, `CACHE_NEURONS=0`. When `ena=0`, releases all `uio_oe` outputs and holds the core in reset. |
| `software/reference/spiking_image.py` | Little-endian sparse row-major image exporter matching protocol `SNN-0x21`. |
| `software/host/talos.h` / `.c` | Portable C99 host driver using a caller-supplied SPI transfer callback (image upload/readback, state clear, step launch, bounded polling, spike/membrane reads, abort). |

*(The abandoned dense-accelerator modules and empty compute-core placeholder were removed; Git history preserves them.)*

---

## External SRAM memory map (`SNN-0x21`)

The network image is **little-endian** with compile-time `N` (64) and `F` (8) reported in capability registers `0x06`–`0x07`:

```text
0x0000 ───────────────────────────┬───────────────────────────┬────────── 0x0480 (1,152 B)
       │   Connection Graph       │    Neuron Parameters      │ Membranes│
       │   N × F = 512 bytes      │    N × 8 = 512 bytes      │ N×2=128 B│
       └──────────────────────────┴───────────────────────────┴──────────┘
```

| Region | Start offset | Size (general) | Size (`64×8`) | Layout |
| --- | --- | --- | ---: | --- |
| **Graph** | `0` | `N × F` bytes | **512 B** | Row-major by destination neuron, then incoming slot `0..F-1`. Bits `[5:0]` = source index; bits `[7:6]` = ternary code (`00=0`, `01=+1`, `10=−1`, `11=invalid`). Source index must be `< N` even when code is `00`. |
| **Parameters** | `N × F` | `N × 8` bytes | **512 B** | 8 bytes/neuron: threshold (INT16), bias (INT16), recurrent gain (UINT7), leak shift (0–7), ext. channel/sign, ext. gain (UINT8). See [numerical contract](numerical-contract.md). |
| **Membranes** | `N × (F + 8)` | `N × 2` bytes | **128 B** | Signed INT16 membrane state per neuron. |

| Parameterized candidate | External image size | Local spike bitmap bits (`S_prev` + `S_next`) |
| --- | ---: | ---: |
| `32×8` | 576 B | 64 bits |
| `32×16` | 832 B | 64 bits |
| **`64×8` (frozen submission)** | **1,152 B** | **128 bits** |

*Note:* Earlier planning docs mentioned 600/856/1,184-byte totals that included host headers/checkpoints; the implemented SRAM image contains only the raw 1,152 bytes above. At 23,296 core cycles per `64×8` step, calculated step latency is **582.4 µs at 5 V / 40 MHz** or **~862.8 µs at 3.3 V / 27 MHz** before host SPI overhead (see [latency and limitations](latency-and-limitations.md)).

---

## Carrier SRAM protocol & electrical boundary

- **Target protocol:** Microchip [23LC1024](https://www.microchip.com/en-us/product/23LC1024) (128K×8 serial SRAM, 2.5–5.5 V, up to 20 MHz, [datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/20005142C.pdf)). This is the electrical/protocol candidate, not yet a PCB-validated part.
- **Reset & initialization sequence:** On reset release, the quad controller sends quad-exit/reset (`0xFF`), writes mode register `WRMR 0x01 0x40` (sequential mode), and sends quad-entry (`0x38`). SRAM must be powered and ready before reset releases; if SRAM loses power, reset Talos after SRAM is back up.
- **Addressing & bursts:** `READ 0x03` and `WRITE 0x02` use a 24-bit address field (17 active address bits = 128 KiB). Each neuron step issues four sequential bursts: 8 parameter bytes, 2 old membrane bytes, `F` graph bytes, and 2 updated membrane bytes. State clear issues a single `2×N`-byte burst. Host debug reads/writes use single-byte transfers.
- **Electrical caveats:** `SIO3` (`uio[5]`) is a bidirectional data pin in quad mode — **do not tie it permanently high**. Match SRAM supply/I/O voltage to the selected ASIC variant, add decoupling and startup pulls, and run full image write/readback checks on physical boards (SPI SRAM has no transaction ACK/error pin, so controller completion alone does not prove valid wiring).

---

## Host SPI register map (`SNN-0x21`)

Dedicated **SPI Mode 0**, MSB first. Each transaction begins with a header byte: **bit 7 = `1` for READ, `0` for WRITE**; **bits `[6:0]` = register address**.

- **Writes:** Header byte + exactly 1 data byte, then raise `CS#`. Incomplete writes are discarded when `CS#` rises.
- **Reads:** Clock 1 or more bytes; the register address auto-increments after each byte.
- **Timing requirement (oversampled interface):** Hold each `SCK` high and low phase for **≥ 8 core clocks** (`SCK <= core_clock / 16`; 1 MHz is a safe starting point), keep `MOSI` stable before the rising sample edge, and hold `CS#` setup/hold for ≥ 8 core clocks. Host `MISO` is a dedicated output (do not share on a bus without external tri-stating).

| Address | Access | Description |
| --- | --- | --- |
| `0x00` | **R** | **Status:** bit 0 engine busy · bit 1 host RAM busy · bit 2 state valid · bit 3 result pending · bit 4 RAM transfer complete · bit 5 command error · bit 6 engine error |
| `0x00` | **W** | **Command (one-hot only):** `1` = start step · `2` = clear neuron state · `4` = abort · `8` = acknowledge result/transfer/error. Combined or unknown values set command error. |
| `0x01–0x02` | **R/W** | **External event frame** (16-bit, low byte first) |
| `0x03` | **R** | **Engine error code:** `0` none · `1` state-clear required · `2` invalid graph/parameters · `3` aborted step · `4` memory handshake timeout/error |
| `0x04–0x05` | **R** | **Completed step sequence** (uint16, low byte first, wraps mod 65536) |
| `0x06–0x07` | **R** | **Capabilities:** `0x06` = `N` (`64`), `0x07` = `F` (`8`) |
| `0x08–0x0F` | **R** | **Completed spike bitmap** (8 bytes, low byte first, zero-padded to 64 bits) |
| `0x20–0x22` | **R/W** | **Host RAM address** (low byte first; only bit 0 valid in `0x22`) |
| `0x23` | **W / R** | **Host RAM data:** write stages byte; read returns last read byte |
| `0x24` | **W** | **Host RAM trigger:** `1` = read byte · `2` = write byte |
| `0x25` | **R** | **Protocol version:** returns `0x21` |

### Required host sequence & safety rules

1. Read `0x25` (`0x21`), `0x06` (`64`), and `0x07` (`8`).
2. Upload the 1,152-byte image via `0x20–0x24` and read it back to verify SRAM integrity.
3. Issue **clear state** (`0x00 ← 2`) — zeroes membranes, spikes, sequence, and errors while preserving graph and parameters. *(Required after reset or re-enabling `ena`.)*
4. Write the 16-bit event frame (`0x01–0x02`) and issue **start** (`0x00 ← 1`).
5. Poll status (`0x00`) or wait for `IRQ` (`uo[1]`), read `0x08–0x0F` (and `0x04–0x05`), then **acknowledge** (`0x00 ← 8`) before launching the next step or reading membranes.

*State & validation boundaries:* Starts while busy or with an unread result are rejected. Host RAM transfers are permitted only when idle with no result pending. Records are validated on use during a step (there is no separate pre-run `VALIDATE` command); a mid-step fault or abort invalidates state and requires a full state-clear before resuming. The ASIC must be the sole master of the carrier SRAM bus.

---

## Submission pinout (`tt_um_kazenoko_talos2`)

| Pin(s) | Signal | Notes |
| --- | --- | --- |
| `ui[0]` / `ui[1]` / `ui[2]` | Host `SCK` / `MOSI` / `CS#` | SPI Mode 0 inputs *(FPGA wrapper remaps these to `ui[4..6]`; ASIC uses `ui[0..2]`)* |
| `uo[0]` / `uo[1]` / `uo[2]` | Host `MISO` / `IRQ` / `busy` | Dedicated outputs |
| `uio[0]` / `uio[3]` | SRAM `SCK` / `CS#` | Outputs when `ena=1` |
| `uio[1]`, `uio[2]`, `uio[4]`, `uio[5]` | SRAM `IO0`–`IO3` | Bidirectional quad data (direction switches by phase; `ena=0` releases all `uio_oe`) |

All remaining `ui`, `uo`, and `uio` pins are unused. See [carrier wiring](../hardware/validation.md) for board-level integration.

## Reproduction

```sh
make setup
make test-spiking test-host test-sqi
make -C test
```

For the isolated limited-library 5 V synthesis screening experiment (not production timing closure): `make setup-analysis && make area-spiking` (see [burst build report](../reports/spiking-burst-2026-11-24/README.md)).
