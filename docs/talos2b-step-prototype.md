# Talos 2B step prototype

Talos 2B targets a full 64-neuron, eight-slot step in 1 µs on eight tiles. The comparison is Talos 2A's 23,296 simulated core cycles, or 582.4 µs at its routed 40 MHz target. Both core-step figures exclude host traffic. Additional SRAM capacity and neurons depend on fitting and timing the 64×8 baseline first.

The [standalone RTL](../src/talos2b_step_core.v) keeps the Talos 2A neuron equations and packed records. Each lane reads one neuron per clock, selects and reduces all eight recurrent contributions, and feeds the existing pipelined LIF arithmetic. All lanes read the same previous-step spike bitmap. The new bitmap becomes visible only when the last bank row commits.

## Simulation

| Lanes | Cycles from accepted start to completion | Minimum interval between accepted starts | Calculated latency at 40 MHz | Clock needed for 1 µs |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 38 | 39 cycles | 0.95 µs | 38 MHz |
| 4 | 22 | 23 cycles | 0.55 µs | 22 MHz |

The clock conversion assumes the implementation can run at that frequency. The prototype has a parallel configuration interface for simulation and future integration, with no host SPI timing in the above counts. Each valid load initializes one neuron record and its membrane. A rejected load prevents stepping until that neuron receives a valid record. Reset invalidates every loaded row and clears the published spikes. The inspection port reports a registered read of the selected idle membrane row.

```sh
.venv/bin/python -m pytest -q test/test_talos2b_step.py test/test_spiking_engine.py test/test_spiking_system.py
```

All eight tests passed. Each lane configuration checked 16,384 membrane/spike pairs against the existing independent Python oracle and asserted exact completion latency. The test covers maximum positive and negative recurrent current, previous-step recurrence across banks, randomized input frames and parameters, saturated membranes, invalid load recovery, and reset.

## Eight-tile area screen

The local GF180MCU D template lists a 4×2 outline of 1,440.32 × 325.36 µm, or 468,623 µm² gross. The actual usable area is smaller. These are Yosys 0.62 mapped cell areas before host integration, placement, routing, and clock-tree synthesis.

| Design | Two lanes | Four lanes |
| --- | ---: | ---: |
| Configuration and membranes synthesized into standard cells, 5 V Liberty subset | 1,208,886 µm² | 1,363,884 µm² |
| Configuration SRAM black-boxed, full typical 5 V library | 286,570 µm² | 417,604 µm² |
| Configuration SRAM black-boxed, full typical 5 V library, clock gating enabled | 237,189 µm² | — |

The two-lane clock-gated screen leaves a gross ceiling of 231,433 µm² for the configuration SRAM, host interface, and all physical overhead. Each lane needs a synchronous single-port 32×120 bank. The 120 bits come from 56 parameter bits and 64 graph bits after reserved-bit validation. The separate membrane arrays contribute another 128 bytes overall and are included in the mapped logic area.

The [Arrakeen test-chip generator](https://gitlab.com/Chips4Makers/arrakeen-sram-testchip/-/tree/2ce18dbe27df529a08bd67099f419e75fd43b69c) supports depths of 128, 256 and 512. Its decoder implementation also rejects the shallower groupings tried locally. The generated 128×64 macros measure 1,418.20 × 124.52 µm at 5 V and 1,022.50 × 83.415 µm for the 3.3 V SRAM-rule variant. At a one-row-per-clock interface, two lanes need four such macros. The corresponding totals are 706,377 µm² and 341,167 µm² before any logic. The staggered timing and floorplan of any alternative memory still need verification.

### Reproduce the logic-area screen

Use the project GF180MCU D 7-track typical 5 V Liberty file as `lib`. The existing library preparation script recreates the subset at `build/area/gf180.lib` for the first row of the table.

```sh
yosys -p "read_verilog -sv src/lif_update.v src/talos2b_step_core.v;
  hierarchy -top talos2b_step_core -chparam LANES 2;
  blackbox *talos2b_config_bank*;
  synth -flatten -noabc -top talos2b_step_core;
  clockgate -liberty $lib -min_net_size 8;
  dffunmap; dfflibmap -liberty $lib; abc -liberty $lib;
  clean; stat -liberty $lib"
```

Omit `clockgate` for the ungated estimate and omit `blackbox` to map the configuration bits into cells. The physical design depends on obtaining shallower, wider banks or changing the architecture to use less memory bandwidth. The cycle target is demonstrated in RTL simulation. Eight-tile fit, host integration, and clock closure are still open.

## SKY130 feasibility screen

The [Tiny Tapeout SKY130 template](https://github.com/TinyTapeout/tt-support-tools/blob/main/tech/sky130A/tile_sizes.yaml) gives a 4×2 outline of 682.64 × 225.76 µm, or 154,113 µm² gross. This is about one third of the GF180 4×2 outline. The same RTL was synthesized with Yosys 0.62 and the typical [SKY130 HD standard-cell library](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/5d5989f675a395269150ddaa589afc99b3d52696/flow/platforms/sky130hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib) at 1.8 V and 25 °C. The Liberty SHA-256 was `ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9`.

| Mapping | Two lanes | Four lanes |
| --- | ---: | ---: |
| Configuration and membranes mapped to cells | 381,387 µm² | — |
| Configuration banks omitted from cell area | 91,677 µm² | 134,331 µm² |
| Configuration banks omitted, clock gating enabled | 74,978 µm² | — |

The clock-gated two-lane design leaves at most 79,135 µm² for both configuration banks, host logic, and physical overhead. As an example of available macro geometry, [rSPARK's OpenRAM macro](https://github.com/ramzxc/rSPARK/blob/fe9b330140fc74efa1af3abc4e4096fdc79e948e/memory/openram/generated/tt_sram_1rw_64x128_sky130/tt_sram_1rw_64x128_sky130.lef) has 128 words of 64 bits and occupies 522.08 × 279.735 µm. Its shorter side exceeds the 4×2 height. Its capacity is enough to store the configuration in total, but its port supplies 64 bits per read and the two-lane pipeline needs 240 bits per cycle.

This screen uses the synthesis commands above with the SKY130 Liberty. The existing 38-cycle result still sets a minimum clock of 38 MHz for a 1 µs step. A physical candidate needs macro dimensions, a floorplan, and SRAM and logic timing evidence at that clock.

## Load an external model once

The [SQI integration](../src/talos2b_load_once.v) reuses the Talos 2A quad-SPI SRAM controller. With the default divider, a 40 MHz core would give a 10 MHz SQI clock. The synchronous command ports are intended for a future host adapter.

- Upload the existing 1,152-byte SNN-0x21 image with byte writes on `upload_valid && upload_ready`. Each accepted write completes on `upload_done`. Uploads change external storage and leave the resident model available.
- Pulse `load_model` with the image base address while idle. The loader reads three sequential bursts per neuron from the graph, parameter, and initial membrane sections. It validates each row and clears the previous spike history for an in-range load. A successful load pulses `load_done` and sets `model_ready`.
- A bad base reports `load_error=1` and preserves the previous model. An invalid row reports `load_error=2` and blocks all steps until a complete reload succeeds. Reset invalidates the model.
- Pulse `start` with `events` while idle and `model_ready` is high. The engine remains independent of the SQI bus during a step and publishes `spikes` with `step_done`. An idle load request takes priority over a simultaneous step or upload.

The pin-level SQI regression uploaded the whole image, loaded it in **19,264 core cycles** after SRAM bus initialization, and checked subsequent 38-cycle steps against the Python oracle with chip select high, the serial clock low, and the data drivers disabled. It also checked rejected addresses, a malformed final row, successful retry, and reset during a load. At an assumed 40 MHz, the one-time load is 481.6 µs and each resident step is 0.95 µs.

```sh
.venv/bin/python -m pytest -q test/test_talos2b_load_once.py test/test_talos2b_step.py test/test_spiking_engine.py test/test_spiking_system.py
```

The two-lane integration, including the uploader and SQI controller, maps to **82,154 µm²** with clock gating and **100,031 µm²** without, with configuration SRAM banks omitted. For that load-once configuration, this left a gross ceiling of **71,959 µm²** for both SRAM banks, the host pin wrapper, and physical overhead in the 4×2 SKY130 outline. The area run uses the same SKY130 Liberty and flows as above, adds the loader and `spi_ram.v` sources, and uses `talos2b_load_once` as top. The test uses behavioral models for the on-chip banks and external SRAM. Physical macro selection, host pin integration, placement, and timing closure remain open.

## Tiny Tapeout build and pin interface

The [Talos 2B workflow](../.github/workflows/talos2b-gds.yaml) selects the [4×2 IHP SG13G2 project](../config/talos2b/info.yaml) and a 25 ns clock. The [IHP tile outline](https://github.com/TinyTapeout/tt-support-tools/blob/79afbe46fc267e44c38d2e36814ee03293078acb/tech/ihp-sg13g2/tile_sizes.yaml) is 854.40 × 313.74 µm. The workflow hardens the streaming backend with the Tiny Tapeout IHP flow and runs Tiny Tapeout precheck on the resulting GDS. The first SKY130 run below used the load-once RTL and synthesized its configuration arrays as standard cells.

The [pin wrapper](../src/talos2b_project.v) uses the Talos 2A host SPI and SQI pin assignments with the following Talos 2B registers. SPI is Mode 0 with bit 7 of the header set for a read.

| Address | Read | Write |
| --- | --- | --- |
| `00` | Status bits 0–6 report busy, model ready, upload ready, load completion, step completion, upload completion, and command error | `01` loads at the address pointer, `02` starts a step, `04` acknowledges completion flags and command errors |
| `01–02` | Event frame, little-endian | Set the event frame |
| `03` | Load error code | — |
| `08–0f` | Last completed spike bitmap, little-endian | — |
| `10–12` | External SRAM address pointer, little-endian | Set the 17-bit pointer |
| `13` | — | Upload one byte and advance the pointer if upload-ready is set |

Check upload-ready before a byte write. Reset the address pointer to the image base before loading. Load and step completion flags are sticky until acknowledged, and `uo[1]` signals any pending completion or command error. Read the spike bitmap after a step completes and before starting another step.

The [first SKY130 CI run](https://github.com/kazenoko-git/Talos/actions/runs/47876564060) passed the RTL job, lint, synthesis, and floorplanning. The mapped design occupied 447,691 µm² of instance area against a usable core area of 137,006 µm². OpenROAD stopped at global placement with `GPL-0301` and 375.887% reported utilization after its pin-density area adjustment. The run retained its build logs. No Talos 2B GDS or routed timing result was generated.

## External-SRAM streaming backend

The default [Tiny Tapeout pin wrapper](../src/talos2b_project.v) now selects the [streaming core](../src/talos2b_stream.v). The original load-once design remains available with `STREAM_MODEL=0` for RTL comparisons.

Use [`encode_stream_model`](../software/reference/talos2b_image.py) to build the external image. It has 64 contiguous 15-byte records (960 bytes). Each record starts with a little-endian 16-bit threshold and signed 16-bit bias, followed by three little-endian bytes containing recurrent gain (bits 6–0), leak (9–7), external channel (13–10), external sign code (15–14), and external gain (23–16). The final eight bytes are the original ternary edge slots. The streaming image carries no initial membrane values.

The register addresses and pins above apply to both modes. In streaming mode, command `01` selects the external image base and zeros the local membranes and spike history. Each command `02` reads the entire model in a single SQI transaction while accumulating synapses and applying LIF updates. The previous spike vector remains frozen until the new step completes. An invalid record sets error `2`, preserves the last complete spike bitmap, and requires model reselection before another step. A host upload into the selected image also requires reselection. Check the model-ready bit and error register when a step completes.

The pin-level RTL regression counted **1,930 SQI clock pulses in a single continuous transaction** and measured **3,867 core cycles** from accepted start to completion. This gives **96.675 µs at 40 MHz** with a 20 MHz SQI clock, including the compute pipeline. Keeping the clock running between bytes saves 1,918 core cycles per step compared with the original 5,785-cycle streaming design. It excludes host SPI commands and assumes the core and external interface can meet their clock targets. The test checked every membrane and spike over 20 steps against the software oracle. It also exercised invalid model addresses, a corrupted edge, recovery, and writing to the selected image. The retained load-once backend still completes in 38 simulated cycles.

An independent Yosys 0.62 screen of the full streaming top with the same typical SKY130 HD Liberty above mapped **63,515 µm²** of standard cells, including the host wrapper, SQI controller, and 128-byte membrane bank. No configuration SRAM macro is needed for this backend.


## IHP SRAM area screen for the 0.95 µs resident step

The two-lane resident engine issues 32 pairs of 120-bit configuration reads per step. Its two synchronous banks need to deliver 240 bits per core cycle. The [passing IHP floorplan](https://github.com/kazenoko-git/Talos/actions/runs/47888313139) has an 842.88 × 306.18 µm placement core, or 258,073 µm². This screen uses the same [PDK revision](https://github.com/IHP-GmbH/IHP-Open-PDK/tree/22f43352dd8219f9007eb659e422e0d5fe28c5fb/ihp-sg13g2/libs.ref).

| Macro organization | Raw footprint | Logic plus macros | Share of usable core |
| --- | ---: | ---: | ---: |
| Four single-port 64×64 macros, two per lane | 201,957 µm² | 413,750 µm² | 160.3% |
| Four dual-port 64×32 macros, one lane per port | 210,484 µm² | 422,277 µm² | 163.6% |
| Optimistic area bound allowing arbitrary aggregation of stock ports | 197,189 µm² | 408,983 µm² | 158.5% |

The optimistic bound minimizes summed LEF area over stock macros with at least 32 rows and 240 combined output bits, counting both ports of dual-port macros. It ignores per-lane packing, bank placement, and routing. Four 64×64 macros alone form a 784.48 × 257.44 µm stack before spacing. They leave 56,116 µm² for logic and physical overhead. The mapped resident logic already needs 211,794 µm², including the host/SQI wrapper, loader, and membrane storage. The area shortfall rules out the existing two-lane resident implementation even before placement.

The 64×64 single-port and 64×32 dual-port slow Liberty models (1.08 V, 125 °C) show maximum tabulated clock-to-data delays of 5.46 ns and 5.52 ns respectively. The largest tabulated rising-edge setup requirement for each is 0.97 ns. These macro arc values are compatible with screening a 25 ns clock. The entire SRAM-to-logic path has no placed timing result because the area screen failed.

Yosys 0.71 mapped the full resident pin wrapper against the typical 1.20 V, 25 °C IHP standard-cell library. Both instantiated configuration banks were black-boxed and their measured LEF footprints were added separately. The clock-gating pass converted zero flip-flops and produced the same mapped area.

```sh
yosys -p "read_verilog -sv src/lif_update.v src/spi_ram.v src/host_spi.v src/talos2b*.v;
  hierarchy -top tt_um_kazenoko_talos2b -chparam STREAM_MODEL 0;
  blackbox *talos2b_config_bank*;
  synth -flatten -noabc -top tt_um_kazenoko_talos2b;
  dffunmap; dfflibmap -liberty $lib; abc -liberty $lib;
  clean; stat -liberty $lib"
```

## Single-lane IHP resident redesign

The single lane reads a 120-bit configuration row from two single-port 64×64 IHP SRAMs. A separate dual-port 64×22 IHP SRAM supplies the old membrane and accepts an updated membrane each cycle. Keeping state in this macro removes the 64×16 inferred flip-flop array. The lane processes 64 neurons in 70 cycles including pipeline fill and drain. The pin regression with IHP functional models and a 14 ns simulation clock measured a 980 ns step, from accepted start to completion, after the external model was loaded once. Host SPI transfer time is excluded.

The slow-corner synthesis mapped the full pin top to 86,303 µm² of logic and 140,362 µm² of SRAM. The total of 226,666 µm² is 87.8% of the 258,073 µm² core. The three LEF outlines can stack in a raw rectangle 784.48 × 203.59 µm inside the 842.88 × 306.18 µm core. The 31,407 µm² area difference still needs to cover placement, routing, power rails, and clock distribution. The functional models do not establish timing at a 14 ns period.

The build defaults still select the external streaming core. To simulate the resident macro candidate, use the pinned PDK's `ihp-sg13g2/libs.ref/sg13g2_sram/verilog` folder with the pin tests. The test selects one lane and enables `TALOS2B_IHP_SRAM` and the PDK's `FUNCTIONAL` define.

```sh
TALOS2B_IHP_SRAM_MODELS=/path/to/pinned/pdk/ihp-sg13g2/libs.ref/sg13g2_sram/verilog \
  python -m pytest -q test/test_talos2b_project.py
```

To reproduce the synthesis area, use the previous Yosys command with `read_liberty -lib $one $two` before reading RTL. Here `one` and `two` are the slow 1.08 V, 125 °C Liberty files for `RM_IHPSG13_1P_64x64_c2_bm_bist` and `RM_IHPSG13_2P_64x22_c2_bm_bist`. Use `read_verilog -D TALOS2B_IHP_SRAM -sv`, add `-chparam RESIDENT_LANES 1` to hierarchy, and remove the `blackbox` command. Map logic against the same slow-corner standard-cell library and pass all three Liberty files to `stat`.
