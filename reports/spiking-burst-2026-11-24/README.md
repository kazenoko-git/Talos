# Talos 2 sequential SRAM bursts

| Candidate | Previous step | Burst step | Speedup | Mapped cell area | Area increase |
|---|---:|---:|---:|---:|---:|
| 32×8 | 6.482 ms | 2.386 ms | 2.72× | 0.074360 mm² | 0.000233 mm² |
| 32×16 | 9.074 ms | 2.930 ms | 3.10× | 0.074185 mm² | 0.000580 mm² |
| 64×8 | 12.964 ms | 4.772 ms | 2.72× | 0.085095 mm² | 0.000799 mm² |

Step time runs from accepted start to result publication in simulation at 16 MHz core and 4 MHz SRAM SCK. Mapped area uses the same limited GF180 5 V library as the original build. Physical SRAM startup and timing, placement, and routing still need validation.

The state machine uses four SRAM bursts per neuron and keeps CS low across each burst. SCK pauses while the engine consumes a byte. The existing shift registers and neuron working registers provide the storage. No separate burst buffer is required. At these clock settings, the two cycles between bytes account for about 3–5% of step time, so a buffer that only removes those pauses has limited upside.

The pin-level SRAM model starts in byte mode and advances addresses only after Talos writes sequential mode. Tests cover neuron updates against the oracle, host register and RAM access, and abort and recovery. The step-cycle assertions also check the expected number of transaction headers.

Run `make test-spiking test-host` and `make area-spiking`. See the [working build guide](../../docs/spiking-build.md) for protocol and startup requirements.
