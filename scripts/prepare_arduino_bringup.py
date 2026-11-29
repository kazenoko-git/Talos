"""Assemble a sketch with flash-resident image storage for small AVR boards."""
import shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
output = ROOT / 'build/arduino/talos_bringup'
output.mkdir(parents=True, exist_ok=True)
for source in ['software/host/arduino/talos_bringup.ino', 'software/host/talos.c', 'software/host/talos.h']:
    shutil.copyfile(ROOT / source, output / Path(source).name)
image = (ROOT / 'test/fixtures/shared64x8.bin').read_bytes()
(output / 'shared64x8.h').write_text('// Generated from the frozen shared image.\nconst uint8_t shared64x8[] PROGMEM = {\n' + ',\n'.join(','.join(str(x) for x in image[i:i+24]) for i in range(0, len(image), 24)) + '\n};\n')
print(output)
