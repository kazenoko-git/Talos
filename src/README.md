# Spiking RTL workspace

The working source list is `project.v`, `talos_spiking_core.v`, `spiking_engine.v`, `lif_update.v`, `host_spi.v`, and `spi_ram.v`. See [the implementation guide](../docs/spiking-build.md) for the memory format, protocol and limitations. The submission wrapper selects 64 neurons, eight incoming slots, quad SRAM and no cache. One pipelined engine updates persistent external INT16 neuron states and publishes a complete spike bitmap.

The abandoned dense-accelerator modules and empty compute-core placeholder have been removed. Their history remains in Git.
