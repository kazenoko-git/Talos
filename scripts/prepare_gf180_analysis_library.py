"""Rebuild the pinned, limited Liberty subset used by the helper-area experiment."""
import concurrent.futures,hashlib,json,urllib.request
from pathlib import Path

def main():
    manifest=json.loads(Path('reports/spiking-harder-2026-11-18/synthesis/library-manifest.json').read_text())
    base=f"https://raw.githubusercontent.com/{manifest['repository']}/{manifest['revision']}/"
    def fetch(path):
        return path,urllib.request.urlopen(base+path,timeout=60).read().decode()
    _,header=fetch('liberty/gf180mcu_fd_sc_mcu7t5v0__tt_025C_5v00.lib')
    header=header.rstrip()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        cells=list(pool.map(fetch,manifest['paths']))
    body=header[:header.rfind('}')]+ '\n'+'\n'.join(text for path,text in sorted(cells))+'\n}\n'
    assert hashlib.sha256(body.encode()).hexdigest()==manifest['sha256'], 'Library content changed'
    path=Path('build/area/gf180.lib');path.parent.mkdir(parents=True,exist_ok=True);path.write_text(body)
    print(path)

if __name__=='__main__':main()
