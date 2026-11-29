# Pipelined SQI place and route

All three 2×2 layouts passed setup and hold at 36 MHz with zero slew violations under a 2.8 ns maximum transition constraint. The cache was disabled.

| Candidate | Earlier tested clock | Setup slack at 36 MHz | Hold slack | Setup-only clock estimate | Routed cells | Added cell area | Headroom at 65–70% | Step at 36 MHz | Step speedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32×8 | 18 MHz | +4.266 ns | +0.054 ns | 42.53 MHz | 0.10734 mm² | +0.01622 mm² | 0.038–0.049 mm² | 0.316 ms | 1.98× |
| 32×16 | 17 MHz | +2.804 ns | +0.062 ns | 40.04 MHz | 0.10696 mm² | +0.01582 mm² | 0.038–0.050 mm² | 0.388 ms | 2.10× |
| 64×8 | 15 MHz | +4.972 ns | +0.054 ns | 43.85 MHz | 0.11728 mm² | +0.01350 mm² | 0.028–0.039 mm² | 0.633 ms | 2.38× |

The LIF engine registers the shifted leak and recurrent/bias sum, combines membrane and input terms, and registers the total before threshold and writeback. Signed rounding and saturation match the existing oracle. The sequence adds three core cycles per neuron. Step times use the measured simulation cycles divided by 36 MHz and exclude host traffic. The SRAM clock is 9 MHz at this target. Carrier timing has yet to be verified.

Area deltas combine the pipeline registers and the repair settings. The 36 MHz runs exclude the GF180 delay cells from synthesis and placement, size against the slow corner, and enable repair after global routing. The selected 32-neuron layouts add one repair pass after global-route timing repair. The first 25 MHz layout set retained the delay cells and still failed setup and slew. The archived repair runs document the intermediate comparison.

All selected layouts report zero detailed routing errors, Magic DRC errors, antenna violations, and LVS errors. Two clock-net capacitance violations remain on 64×8. The checker reports 30, 30, and 33 fanout violations, respectively. Setup-only clock estimates use the extracted worst slack and are extrapolations from the 36 MHz layouts. The highest tested passing setup and hold target is 36 MHz for all three. KLayout DRC remains disabled in the template.

The nine timing corners use the same GF180MCU D 5 V libraries and RC corners as the earlier run. Each result folder has the merged config and reports. The selected routed GDS and DEF are in `build/pnr/pipeline/<candidate>/final-36MHz-late/` for 32×8 and 32×16 and `build/pnr/pipeline/64x8/final-36MHz/` for 64×8.

`make test-spiking test-host test-sqi` passed, including all three pin-level SQI comparisons against the oracle.
