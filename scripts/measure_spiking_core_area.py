"""Synthesize complete host + SNN + burst SPI SRAM core for all candidates."""
import argparse,collections,hashlib,json,re,subprocess
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cached-neurons',type=int,choices=[0,4],default=0)
    parser.add_argument('--quad',action='store_true')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    cached=args.cached_neurons
    lib=Path('build/area/gf180.lib')
    body=lib.read_text()
    areas={name:float(area) for name,area in re.findall(r'cell\s*\(\s*"?([^"\s)]+)"?\s*\)\s*\{.*?\barea\s*:\s*([\d.]+)',body,re.S)}
    out=args.output or Path('reports/spiking-sqi' if args.quad else 'reports/spiking-cache' if cached else 'reports/spiking-burst-2026-11-24');out.mkdir(parents=True,exist_ok=True)
    build=Path('build/area');build.mkdir(parents=True,exist_ok=True)
    files=['lif_update.v','spiking_engine.v','spi_ram.v','host_spi.v','talos_spiking_core.v']
    source_hashes={f:hashlib.sha256((Path('src')/f).read_bytes()).hexdigest() for f in files}
    results=[]
    for n,f in [(32,8),(32,16),(64,8)]:
        name=f'core_{n}_{f}';net=build/f'{name}_cache{cached}_quad{int(args.quad)}.json';top='talos_spiking_core'
        command='read_verilog '+' '.join('src/'+s for s in files)+f'; chparam -set NEURONS {n} -set FANIN {f} -set CACHE_NEURONS {cached} -set RAM_QUAD {int(args.quad)} {top}; synth -flatten -noabc -top {top}; dffunmap; dfflibmap -liberty {lib}; abc -liberty {lib}; clean; check; stat -liberty {lib}; write_json {net}'
        with (out/f'{name}.log').open('w') as stream:
            subprocess.run(['.venv/bin/yowasp-yosys','-p',command],stdout=stream,stderr=subprocess.STDOUT,check=True)
        module=json.loads(net.read_text())['modules'][top]
        counts=collections.Counter(c['type'] for c in module['cells'].values() if c['type']!='$scopeinfo')
        assert all(c in areas for c in counts),counts
        area=sum(areas[c]*count for c,count in counts.items())
        sequential=sum(count for c,count in counts.items() if any(s in c for s in ['dff','latch']))
        row=dict(neurons=n,fanin=f,area_um2=area,area_mm2=area/1e6,cells=dict(counts),sequential_cells=sequential,command=command)
        results.append(row);print(n,f,area,sequential,flush=True)
    payload=dict(quad=args.quad,cached_neurons=cached,results=results,source_sha256=source_hashes,liberty_sha256=hashlib.sha256(lib.read_bytes()).hexdigest(),library_subset=True,corner='tt_025C_5v00',scope='complete RTL core, no pads/clock tree/place-route/timing closure')
    (out/'area.json').write_text(json.dumps(payload,indent=2)+'\n')

if __name__=='__main__':main()
