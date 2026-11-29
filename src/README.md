# Spiking RTL workspace

Production Verilog sources for the frozen Talos 2 `64×8` spiking core (INT16 membranes, one shared pipelined LIF engine, cache off, 4-wire quad-SPI external SRAM):

| File | Responsibility |
| --- | --- |
| `project.v` | Tiny Tapeout submission pin wrapper (`tt_um_kazenoko_talos2`); `ena=0` releases `uio_oe` and holds core in reset. |
| `talos_spiking_core.v` | Top core: register file (`SNN-0x21`), 16-bit event staging, host/engine SRAM arbitration, IRQ, sequence counter, abort/recovery. |
| `spiking_engine.v` | Sequential 64-neuron state machine: fetches graph/params/membranes, evaluates `S_prev` recurrence, writes membranes back, publishes `S_next`. |
| `lif_update.v` | Pipelined signed 18-bit LIF datapath: ceil-magnitude shift leak, integration, positive threshold spike, and hard reset to zero. |
| `host_spi.v` | Dedicated Mode-0 host SPI peripheral with input synchronizers and burst reads. |
| `spi_ram.v` | ASIC-owned Mode-0 SPI/SQI SRAM controller (`0xFF` reset, `WRMR 0x01 0x40`, `0x38` quad entry, sequential bursts). |

See the [implementation & protocol guide](../docs/spiking-build.md) and [numerical contract](../docs/numerical-contract.md). *(Abandoned dense-accelerator modules were removed; Git history preserves them.)*
