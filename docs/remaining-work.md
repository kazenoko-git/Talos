# Remaining work

Current checklist, 29 November 2026. Completed experiments remain in dated reports.

- Require passing simulation, datasheet and fabrication workflows on each submission branch before handoff.
- Reconcile all submission metadata and datasheet voltage/clock statements per branch. Let the organisers select the variant matching the actual tile supply.
- Obtain the chip-on-board revision, connector/pinout, rail and project-selection requirements before manufacturing the carrier.
- Finish carrier electrical design and validate physical SRAM initialization, quad turnaround, voltage translation, reset and full host replay.
- Obtain final assembled-chip geometry, antenna and density results after the integration team's fill stage. Project precheck alone does not establish final density.
- Measure task-driven ASIC and system power on hardware; current estimates exclude SRAM, pads and host.
- Finish the public writeup and submission with links to simulation, fabrication and real-FPGA evidence. Do not claim physical external-SRAM validation or an MCU advantage without measurements.

The architecture is frozen: do not add engines, cache or a new memory backend for this submission. See [latency and limitations](latency-and-limitations.md).
