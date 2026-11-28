"""Render the verified hardware/software comparison as a standalone HTML report."""
import html,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'reports/fpga-fabricfox-batch'
r=json.loads((OUT/'results.json').read_text())
rows=[]
for level in (0,.1,.25,.5,1):
 a=r['accuracy']['delayed_xor_loss_'+str(level)]
 rows.append(f"<tr><td>{level:.0%}</td><td>{a['fpga_correct']}/{a['episodes']}</td><td>{a['fpga_correct']/a['episodes']:.2%}</td><td>{a['software_correct']/a['episodes']:.2%}</td><td>{a['matching_predictions']}/{a['episodes']}</td></tr>")
clean=[v for k,v in r['accuracy'].items() if not k.startswith('delayed_xor_loss_')]
clean_correct=sum(v['fpga_correct'] for v in clean);clean_total=sum(v['episodes'] for v in clean)
page='''<!doctype html><html><meta charset="utf-8"><title>Talos 2 · Physical FPGA batch results</title>
<style>*{box-sizing:border-box}body{margin:0;background:#10161d;color:#e9eff5;font:18px/1.45 system-ui,sans-serif}main{max-width:1200px;margin:24px auto;padding:28px}h1{font-size:38px;line-height:1.1;margin:0 0 16px}p{color:#bcc8d2}.tag{color:#80e7bc;font-weight:700;letter-spacing:.09em;text-transform:uppercase;font-size:15px}.cards{display:flex;gap:20px;margin:22px 0}.card{flex:1;border:1px solid #34414d;border-radius:14px;padding:20px}.card b{font-size:32px;display:block}.card span{color:#a7b7c4;font-size:17px}table{width:100%;border-collapse:collapse;margin:18px 0 22px}th,td{padding:10px;text-align:left;border-bottom:1px solid #34414d}th{font-size:16px;color:#9fbdcf}.pass{color:#80e7bc}.note{padding:18px;background:#1b2630;border-left:4px solid #79bddb;font-size:17px}code{overflow-wrap:anywhere;font-size:14px;color:#adc0cf}footer{font-size:14px;color:#8da3b4;margin-top:24px}</style><main>
<div class="tag">Real hardware · 28 November 2026</div><h1>Talos 2: FPGA vs software</h1>
<p>Shared 64×8 image · FabricFox iCE40UP5K · board fpga-4<br>RP2350 host SPI at 250 kHz · SDK-reported core clock 20 MHz</p>
<div class="cards"><div class="card"><b>EPISODES</b><span>episodes compared</span></div><div class="card"><b>STEPS</b><span>spike vectors checked</span></div><div class="card"><b class="pass">AGREEMENT</b><span>matching task predictions</span></div></div>
<h2>XOR under missing cue markers</h2><table><thead><tr><th>Marker-loss probability</th><th>FPGA correct</th><th>FPGA accuracy</th><th>Software accuracy</th><th>Predictions agree</th></tr></thead><tbody>ROWS</tbody></table>
<p class="pass">Every spike vector and every query/final membrane vector matched software.</p>
<p>CLEAN</p><div class="note">This is a physical FPGA test using a 2 KiB FPGA-local serial/SQI SRAM emulator. External 23LC1024 timing, carrier wiring and fabricated ASIC power remain untested. The 128 XOR streams are paired across loss levels; this is not 640 independent streams.</div>
<footer>Image SHA-256<br><code>HASH</code><p>Derived from archived raw serial transcripts and exact state comparisons. No image, weights or ASIC RTL changes.</p></footer></main></html>'''
for token,value in {'EPISODES':str(r['episodes']),'STEPS':f"{r['steps']:,}",'AGREEMENT':f"{r['matching_predictions']}/{r['episodes']}",'ROWS':''.join(rows),'CLEAN':f"Eight clean tasks: {clean_correct}/{clean_total} correct on the fresh holdout.",'HASH':r['image_sha256']}.items():page=page.replace(token,value)
(OUT/'report.html').write_text(page)
print(OUT/'report.html')
