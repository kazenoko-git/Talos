"""Prepare the RP2350 image upload source; execute only after loading Talos."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
image = (ROOT / 'test/fixtures/shared64x8.bin').read_bytes()
source = (ROOT / 'fpga/fabricfox/replay_micropython.py').read_text()
source += '\nstop_all_monitoring()\nenable_ui_in(True)\ntt.ui_in.value=64\nset_clock_hz(20000000)\nreset_project()\ntime.sleep_ms(10)\ninit_spi()\n'
source += 'upload(bytes.fromhex(' + repr(image.hex()) + '))\n'
out = ROOT / 'build/fpgas-online/upload_image.py'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(source)
print(out)
