"""Robustness of subsearch.py allocations (+0.2 / +0.5 / +1.0 mm^2 per tile): both piece orders, bus power by area or
all on the int ALU + complex ALU pieces (result bus next to the FUs), r 0.10 / 0.14, corr and stock. Delta vs the split
floorplan without added area, and vs the team block floorplan. python3 subrobust.py <sub_grow_corr.json> <out.json>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, screen
from subblock import AREA, ORDERS
from multiprocessing import Pool
BASE_A = {'lsu': 2.12049, 'mmu': 0.10038, 'ren': 0.161322, 'router': 0.144}
path = json.load(open(sys.argv[1]))['path']
ALLOC = {f"{p['mm2']:.2f}": p['add'] for p in path if f"{p['mm2']:.2f}" in ('0.20', '0.50', '0.95')}
ALLOC['0.00'] = {}
def rows(order): return [['llc', 'router'], ['l2', 'lsu'], ['mmu'] + [f'exu:{j}' for j in range(6)] + ['ren'], ['ifu', 'rest']]
def job(x):
    key, p, oname, bus, aname = x
    b = lin.Base(p); u = b.d['unit_w_per_core']; order = ORDERS[oname]
    exu = sum(b.P[f'core{i}_exu'] for i in range(16)) / 16; tot = sum(AREA.values()); rest = exu - sum(u.values())
    if bus == 'area':
        pw = {k: u[k] + (u['bus'] + rest) * AREA[k] / tot for k in AREA}
    else:
        fu = AREA['ialu'] + AREA['mul']
        pw = {k: u[k] + rest * AREA[k] / tot + (u['bus'] * AREA[k] / fu if k in ('ialu', 'mul') else 0) for k in AREA}
    add = ALLOC[aname]; a = [AREA[k] + add.get(k, 0.0) for k in order]
    sc = {'exu': sum(a) / tot}
    for k in BASE_A:
        if add.get(k): sc[k] = (BASE_A[k] + add[k]) / BASE_A[k]
    s = {'rows': rows(order), 'split': {'exu': a}, 'split_power': {'exu': [max(pw[k], 1e-6) for k in order]}, 'scale': sc}
    o = lin.steady(b, s)
    return dict(key, order=oname, bus=bus, alloc=aname, peak=o['peak_k'], block=o['peak_block'], team=b.d['steady_peak_k'])
J = [(k, p, o, bus, a) for k, p in screen.baselines({'pol': 'base'}) if k['r'] in ('0.10', '0.14')
     for o in ORDERS for bus in ('area', 'fu') for a in ALLOC]
with Pool(14) as pool:
    R = pool.map(job, J)
json.dump(R, open(sys.argv[2], 'w'))
import collections
G = collections.defaultdict(dict)
for r in R: G[(r['bl'], r['r'], r['order'], r['bus'], r['app'])][r['alloc']] = r
print('bl r order bus | S-team | dS +0.20 +0.50 +0.95 | d team +0.20 +0.50')
agg = collections.defaultdict(list)
for k, v in G.items():
    s = v['0.00']['peak']
    agg[k[:4]].append([s - v['0.00']['team']] + [v[a]['peak'] - s for a in ('0.20', '0.50', '0.95')] + [v[a]['peak'] - v['0.00']['team'] for a in ('0.20', '0.50')])
for k in sorted(agg):
    m = [sum(c) / len(c) for c in zip(*agg[k])]
    print(*k, '|', ' '.join(f'{x:+.2f}' for x in m), len(agg[k]))
