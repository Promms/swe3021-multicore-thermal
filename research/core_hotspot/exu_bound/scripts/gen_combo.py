"""Combination jobs (after summ.py): FP-inactive FPU gating file + per-app unit fractions from
summary.json 'tech' (narrow-width int ALU; + result-bus significance compression).
usage: gen_combo.py <exu_bound dir>"""
import json, sys
from pathlib import Path
O = Path(sys.argv[1]); S = json.load(open(O / 'summary.json'))
FG = '/home/anzanda/projects/swe3021-toolchain/p2check/exu_bound/fpgate'
acc = {l.split()[0]: ' '.join(l.split()[2:]) for l in (O / 'jobs_base.txt').read_text().splitlines() if l.split()[1] == 'acc'}
L = []
for b, pre in (('base', ''), ('acc', 'acc_')):
    T = S['tech'][b]
    for a in T['narrow_width_alu']:
        n, g = T['narrow_width_alu'][a]['frac'], T['bus_significance_compression'][a]['frac']
        ac = (acc[a] + ' ') if b == 'acc' else ''
        L.append(f'{a} {pre}combo1 {ac}--ucut ialu={n:.4f} --ucut-file {FG}/{a}.json')
        L.append(f'{a} {pre}combo2 {ac}--ucut ialu={n:.4f},bus={g:.4f} --ucut-file {FG}/{a}.json')
L.sort(key=lambda s: s.split()[0] != 'canneal')
(O / 'jobs_combo.txt').write_text('\n'.join(L) + '\n'); print(len(L))
