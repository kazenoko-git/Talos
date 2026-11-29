# Remaining work

Current checklist as of **29 November 2026**. Completed RTL, FPGA, and physical-design milestones live in `reports/`. The architecture is frozen (`64×8` single pipelined engine, INT16 membranes, cache off, external quad-SPI SRAM) — do not add engines, cache, or a new memory backend for this submission.

## Fabrication & shuttle integration
- [ ] **Coordinate with the ASIC by Hack Club organisers** to select the appropriate physical implementation for fabrication (`main` 5 V / 40 MHz or `talos2-3v3` 3.3 V / ~27 MHz).
- [ ] **Complete final shuttle integration and assembled-chip density verification** after the integration team's post-precheck metal-fill stage (project precheck alone does not establish final post-fill density).
- [ ] Confirm passing `test`, `docs`, and `gds` CI runs on the final submission revision for the selected branch.
- [ ] Verify compliance with the **ASIC by Hack Club authorship and assistance disclosure requirements** before publication (disclosing any AI-assisted documentation or tooling transparently).

## Carrier PCB & physical external SRAM
- [ ] Obtain the final chip-on-board module revision, connector pinout, rail specs, and project-selection circuitry before freezing carrier PCB layout.
- [ ] Finish carrier electrical design (23LC1024-class QSPI SRAM, decoupling, startup pulls, level translation where host and ASIC rails differ, and current-measurement headers).
- [ ] Validate physical external quad-SPI SRAM initialization, quad turnaround, reset recovery, and full host-driven episode replay.

## Silicon characterization & future work
- [ ] Measure fabricated-silicon timing and task-driven system power (ASIC + external SRAM + host + translators/regulators) — current 23.468 mW 5 V estimates are switching-activity core estimates only.
- [ ] Benchmark end-to-end latency, accuracy, and energy against conventional microcontrollers on real hardware (no MCU speed, power, or accuracy advantage is currently established).
- [ ] Future research (post-submission): investigate local membrane buffering, parameter prefetching, and memory-architecture changes to address the [582× step-latency bottleneck](latency-and-limitations.md), and investigate reservoir graph training on real sensor datasets.

*(Public writeup published at [ivan.wingit.tech/writing/talos-2](https://ivan.wingit.tech/writing/talos-2/).)*
