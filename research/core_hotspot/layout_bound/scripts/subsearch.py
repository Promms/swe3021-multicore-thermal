"""Greedy area allocation with the exu split into McPAT sub-units (subblock.py, order o1), base policy.
Objective: 8-app mean peak change against the split floorplan without added area (S). Each step gives <step> mm^2
per tile (tile grows) to the piece or block with the largest drop. Pieces are scaled by changing their split weights
(area) while keeping their power share.
  python3 subsearch.py <out.json> [--bl corr] [--r 0.14] [--step 0.05] [--budget 1.0]
"""
import json, os, sys
from pathlib import Path
from multiprocessing import Pool
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, screen
from subblock import AREA, ORDERS
opt = dict(zip(sys.argv[2::2], sys.argv[3::2])); opt = {k[2:]: v for k, v in opt.items()}
BL, R = opt.get('bl', 'corr'), opt.get('r', '0.14')
step, budget = float(opt.get('step', 0.05)), float(opt.get('budget', 1.0))
order = ORDERS['o1']
BASE_A = {'lsu': 2.12049, 'mmu': 0.10038, 'ren': 0.161322, 'router': 0.144}   # McPAT / team table (approx. for ratios)
jobs = []
for key, p in screen.baselines({'pol': 'base', 'bl': BL, 'r': R}):
    b = lin.Base(p); u = b.d['unit_w_per_core']
    exu = sum(b.P[f'core{i}_exu'] for i in range(16)) / 16; tot = sum(AREA.values()); rest = exu - sum(u.values())
    pw = {k: max(u[k] + (u['bus'] + rest) * AREA[k] / tot, 1e-6) for k in AREA}
    jobs.append((p, [pw[k] for k in order]))
ROWS = [['llc', 'router'], ['l2', 'lsu'], ['mmu'] + [f'exu:{j}' for j in range(6)] + ['ren'], ['ifu', 'rest']]


def spec(add, sp):
    a = [AREA[k] + add.get(k, 0.0) for k in order]
    exu_f = sum(a) / sum(AREA.values())
    sc = {'exu': exu_f}
    for k in BASE_A:
        if add.get(k):
            sc[k] = (BASE_A[k] + add[k]) / BASE_A[k]
    return {'rows': ROWS, 'split': {'exu': a}, 'split_power': {'exu': sp}, 'scale': sc}


_c = {}
def one(x):
    p, sp, add = x
    if p not in _c: _c[p] = lin.Base(p)
    return lin.steady(_c[p], spec(add, sp))['peak_k']


with Pool(int(os.environ.get('NJ', 16))) as pool:
    ref = pool.map(one, [(p, sp, {}) for p, sp in jobs])
    obj = lambda add: sum(t - r for t, r in zip(pool.map(one, [(p, sp, add) for p, sp in jobs]), ref)) / len(jobs)
    add, path, spent = {}, [], 0.0
    kinds = list(AREA) + list(BASE_A)
    while spent < budget - 1e-9:
        best = None
        for k in kinds:
            a2 = dict(add); a2[k] = a2.get(k, 0.0) + step
            m = obj(a2)
            if best is None or m < best[0]: best = (m, k, a2)
        add = best[2]; spent += step
        path.append({'mm2': round(spent, 3), 'kind': best[1], 'obj': best[0], 'add': dict(add)})
        print(json.dumps({'mm2': round(spent, 3), 'kind': best[1], 'obj': round(best[0], 3)}), flush=True)
        json.dump({'bl': BL, 'r': R, 'ref_peak_k': ref, 'path': path}, open(sys.argv[1], 'w'), indent=1)
