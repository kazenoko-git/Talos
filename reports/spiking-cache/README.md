# Four-neuron configuration cache

| Candidate | Cache payload | Cold step | Warm step | Latency reduction | Extra mapped area | Share of prior headroom | Total mapped area |
|---|---:|---:|---:|---:|---:|---:|---:|
| 32×8 | 64 B | 2.386 ms | 2.190 ms | 8.2% | 0.04882 mm² | 59–69% | 0.12308 mm² |
| 32×16 | 96 B | 2.930 ms | 2.668 ms | 8.9% | 0.07141 mm² | 87–101% | 0.14593 mm² |
| 64×8 | 64 B | 4.772 ms | 4.576 ms | 4.1% | 0.04807 mm² | 67–80% | 0.13341 mm² |

The cache keeps eight parameter bytes and all incoming edge records for neurons 0–3. A rotating register bank serves bytes in processing order. Membrane reads and writes still go to carrier SRAM. Configuration uploads, reset, and failed or aborted steps invalidate the cache. The first successful step fills it.

Step times are from pin-level simulation at a 16 MHz core and 4 MHz SRAM clock. Area is mapped against the same limited GF180 5 V library, with cache-off and cache-on built from the same RTL. Headroom is the 65–70% planning budget on a 0.2237 mm² estimated core, minus mapped baseline area. Physical timing and routing remain unverified.

The default top leaves the cache disabled. Reproduce with `SNN_CACHE=4 .venv/bin/python -m pytest -q test/test_spiking_system.py`, `.venv/bin/python scripts/measure_spiking_core_area.py --cached-neurons 4`, and `.venv/bin/python scripts/measure_spiking_core_area.py --output reports/spiking-cache/baseline`.
