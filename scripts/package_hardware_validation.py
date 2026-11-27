"""Create a reproducible hardware handoff bundle, without claiming a bitstream."""
import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ['info.yaml', 'hardware/validation.md', 'software/host/talos.c',
         'software/host/talos.h', 'software/host/linux_replay.c',
         'software/host/arduino/talos_bringup.ino', 'scripts/prepare_arduino_bringup.py',
         'test/fixtures/shared64x8.bin', 'test/fixtures/shared64x8_episodes.json']
FILES += ['src/' + name + '.v' for name in
          ['project', 'talos_spiking_core', 'spiking_engine', 'lif_update', 'host_spi', 'spi_ram']]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'build/talos2-hardware-validation.tar.gz')
    args = parser.parse_args()
    manifest = dict(scope='Source and test data only; not a board-specific FPGA bitstream or signed-off tapeout.',
                    image_bytes=1152, neurons=64, fanin=8, quad=True, cache=False,
                    source_sha256={name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in FILES})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('wb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode='w') as archive:
            payloads = {name: (ROOT / name).read_bytes() for name in FILES}
            payloads['manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
            for name, data in sorted(payloads.items()):
                entry = tarfile.TarInfo('talos2/' + name)
                entry.size = len(data)
                entry.mode = 0o644
                archive.addfile(entry, io.BytesIO(data))
    print(args.output)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest())

if __name__ == '__main__':
    main()
