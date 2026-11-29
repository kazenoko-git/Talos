# Quad SRAM comparison

| Configuration | Single SPI step | SQI step | Speedup | SQI mapped area | Added area |
|---|---:|---:|---:|---:|---:|
| 32×8 | 2.386 ms | 0.706 ms | 3.38× | 0.07521 mm² | +0.00085 mm² |
| 32×16 | 2.930 ms | 0.866 ms | 3.38× | 0.07526 mm² | +0.00099 mm² |
| 64×8 | 4.772 ms | 1.412 ms | 3.38× | 0.08662 mm² | +0.00139 mm² |

Step latency is from accepted start to result publication in pin-level simulation at 16 MHz core and 4 MHz SRAM clock. Both area runs map the complete core with cache disabled against the same limited GF180 5 V library. Pad area, clock routing, physical timing and carrier validation remain outside these measurements.

The 23LC1024 uses SQI for commands, addresses, and payloads once initialized. Each read includes two dummy clocks. Talos releases all four data pins after the address and resumes driving for a write. Initialization sends the two-clock SQI reset command, programs sequential mode in single SPI, then enters SQI. The test model keeps its mode across Talos reset and checks the restart sequence and bus drive direction. See the [23LC1024 datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/20005142C.pdf).

The default wrapper still selects single SPI. Build with `RAM_QUAD=1` for an SQI carrier. RAM SCK and CS remain on `uio[0]` and `uio[3]`. SIO0–3 map to `uio[1]`, `uio[2]`, `uio[4]`, and `uio[5]`. Wire SIO2 and SIO3 as data pins on that carrier. The host protocol and RAM image format are compatible across both builds.

Run `make test-sqi` with the usual simulation environment. Run `.venv/bin/python scripts/measure_spiking_core_area.py --quad` and `.venv/bin/python scripts/measure_spiking_core_area.py --output reports/spiking-sqi/baseline` with the existing analysis library.
