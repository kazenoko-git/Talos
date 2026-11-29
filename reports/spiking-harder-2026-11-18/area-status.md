# Area status — measured helper blocks, incomplete full design

**Later update on 18 November:** a complete core has now been implemented and mapped. See [the new build report](../spiking-build-2026-11-18/README.md). The missing-RTL status below is preserved as the earlier experiment snapshot.

Area was prioritized, but **full area for 32×8 / 32×16 / 64×8 is not measurable from this repository yet**: `src/compute_core.v` is empty, and no complete SNN top, LIF update RTL, serial RAM controller, step sequencer or SPI integration exists. Python simulation does not provide a netlist. The existing ternary PE is a dense arithmetic helper, not the LIF engine.

## Actual synthesis measurements

Installed YoWASP Yosys 0.71 and mapped the existing RTL into a 42-cell subset of the official GF180 7-track 5 V library at typical 25°C/5 V. Flip-flops and logic are mapped; no generic unmapped cells remain. Cell areas are summed from Liberty. This is an area-oriented helper-block experiment, without placement/routing, clock tree, IO loads, speed constraints, or full-shuttle signoff. A restricted cell set may map differently from the full production library.

| Existing RTL/configuration | Mapped standard-cell area (mm²) | Cells |
|---|---:|---:|
| buffer_32B | 0.033694 | 1135 |
| buffer_64B | 0.066392 | 2130 |
| buffer_128B | 0.132713 | 4250 |
| ternary_pe | 0.008291 | 371 |
| partial_sum_bank | 0.016398 | 594 |

The 64-byte buffer has 512 resettable state bits; 128 bytes has 1,024. The measured totals include their write-hold and combinational indexed-read logic, not just DFFs. The parameterized RTL was synthesized directly, without generating replacement ASIC RTL.

## Meaning for the three candidates

With signed INT16 membrane states, caching all membranes in the current byte-wide buffer requires 64 bytes for 32 neurons, versus 128 bytes for 64 neurons. This would cost approximately **0.0664 versus 0.1327 mm²** using this particular implementation. A 16-bit access bank, different reset policy, synchronous memory, or different ports would need separate synthesis; these are not universal costs for neuron state.

The historical 2×2 gross rectangle is about 0.2314 mm² and extrapolated core about 0.2237 mm². At the earlier 65–70% planning utilization, the target total standard-cell area was 0.1454–0.1566 mm². A 128-byte buffer alone would consume about 85–91% of that cell budget, before the actual SNN logic, SPI, memory control, local spikes, clock tree and repair. This strongly argues against casually caching the full 64-neuron INT16 bank with this RTL. It does not prove a 64-neuron external-state design cannot fit.

| Candidate | Graph + parameters + state/header bytes in external RAM | Slots scanned/step | Full engine area |
|---|---:|---:|---|
| 32×8 | 600 | 256 | Not implemented/measured |
| 32×16 | 856 | 512 | Not implemented/measured |
| 64×8 | 1184 | 512 | Not implemented/measured |

Carrier RAM bytes do not occupy ASIC tiles. If membranes and topology stay in external RAM, 32 versus 64 neurons need not double core area; local bitmap widths, addressing, buffers and throughput change. All candidates may use the same physical carrier RAM component. Actual full size depends on the chosen local cache and controller implementation, which remains undefined.

## Next area gate

Choose the actual carrier RAM/interface and local state/cache organization, then implement one complete parameterized spiking step engine. Synthesize each of the three parameter sets with the same chosen memory boundary, source lists and constraints; route promising candidates in the actual 2×2 shuttle flow. Report clock-tree/physical overhead and required-corner timing. Do not fill apparent spare space before this gate.

## Reproduction

Install `scripts/requirements-analysis.txt`, prepare the pinned Liberty subset with `scripts/prepare_gf180_analysis_library.py`, then run `.venv/bin/python scripts/measure_existing_rtl_area.py`. Mapped counts, commands, source hashes and library hash are in `synthesis/area.json`; provenance and selected file paths are in `synthesis/library-manifest.json`. Netlists are under ignored `build/area/`; synthesis logs are retained here.

Library source: https://github.com/google/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/tree/43beb45e4d323a76239de436db2df6732e9a689b . No old 3.3 V power/timing estimate is reused as a 5 V result.
