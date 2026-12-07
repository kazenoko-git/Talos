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
