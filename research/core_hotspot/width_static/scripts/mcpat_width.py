"""How much McPAT's Renaming Unit power changes with a narrower front end.

McPAT has no rename-width input: its renaming unit (RAT ports, dependency
check) is sized by decode_width. The P2 per-event energy model
(pw/energy/model.json) was built at decode_width 8, so a gem5 renameWidth
change reaches the power model only through event counts. Here the same
per-record McPAT input (an HF team record, made by p2_mcpat.convert) is run
with decode_width 8 / 6 / 4 in every core (nothing else changed) and the
Renaming Unit runtime dynamic, leakage and area are compared. Ratios
(w / 8) are the per-event scaling applied in the "McPAT width" variant.
usage: mcpat_width.py <out dir> <mcpat.xml>...
"""
import json, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
from problem2.p2_energy import MCPAT, unit_sections

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
jobs = []
for k, xml in enumerate(sys.argv[2:]):
    text = Path(xml).read_text()
    for w in [8, 6, 4]:
        d = out / f'ref{k}_dw{w}'; d.mkdir(exist_ok=True)
        t, n = re.subn(r'(<param name="decode_width" value=")\d+(")', rf'\g<1>{w}\2', text)
        assert n == 16, n
        (d / 'mcpat.xml').write_text(t)
        jobs.append((k, xml, w, d))


def run(job):
    k, xml, w, d = job
    log = d / 'mcpat.log'
    if not log.exists() or 'Renaming Unit' not in log.read_text():
        with open(log, 'w') as f:
            subprocess.run([str(MCPAT), '-infile', 'mcpat.xml', '-print_level', '5'], cwd=d, stdout=f, stderr=subprocess.STDOUT, check=True)
    text = log.read_text()
    res = {}
    for unit, head in [('ren', 'Renaming Unit:'), ('ifu', 'Instruction Fetch Unit:'), ('exu', 'Execution Unit:')]:
        s = unit_sections(text, head)[:16]
        res[unit] = {m: sum(x[m] for x in s) for m in ['Area', 'Leakage', 'Runtime Dynamic']}
    return k, xml, w, res


with ThreadPoolExecutor(6) as ex:
    results = list(ex.map(run, jobs))
summary = {}
for k, xml, w, res in results:
    summary.setdefault(k, {'xml': xml})[w] = res
for k, s in summary.items():
    for w in [6, 4]:
        s[f'ratio{w}'] = {u: {m: s[w][u][m] / s[8][u][m] for m in s[8][u]} for u in ['ren', 'ifu', 'exu']}
    print(s['xml'])
    for w in [8, 6, 4]:
        print(f'  dw{w}: ' + ', '.join(f"{u} dyn {s[w][u]['Runtime Dynamic']:.3f} W leak {s[w][u]['Leakage']:.4f} W area {s[w][u]['Area']:.3f} mm2"
                                       for u in ['ren', 'ifu']))
    for w in [6, 4]:
        print(f'  ratio {w}/8: ' + ', '.join(f"{u} {m} {v:.3f}" for u in ['ren', 'ifu'] for m, v in s[f'ratio{w}'][u].items()))
json.dump(summary, open(out / 'mcpat_width.json', 'w'), indent=1)
