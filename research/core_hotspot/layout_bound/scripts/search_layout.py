"""layout_bound searches on the screening model (lin.py), objective = mean over the 8 apps of the own steady peak
(base policy, given accounting and r_convec).

  python3 search_layout.py area  <out.json> [--bl corr] [--r 0.14] [--step 0.1] [--budget 2.0] [--donor l2,llc]
      greedy area allocation: each step gives <step> mm^2 per tile to the block kind with the largest drop of the
      objective (tile grows unless --donor). Records the path (area per kind, objective).
  python3 search_layout.py rows  <out.json> [--bl corr] [--r 0.14] [--split exu,lsu] [--iters 400] [--seed 1] [--aspect 6]
      local search over tile row arrangements (swap two blocks, move a block to another / a new row, swap rows),
      every block aspect ratio <= --aspect; first improvement, random restarts from the team layout and H2.
"""
import json, os, random, sys, copy
from pathlib import Path
from multiprocessing import Pool
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, layout as L, screen

opt = {}
args = sys.argv[1:]
mode, out = args[0], args[1]
i = 2
while i < len(args):
    opt[args[i][2:]] = args[i + 1]; i += 2
BL, R = opt.get('bl', 'corr'), opt.get('r', '0.14')
BASES = [p for k, p in screen.baselines({'pol': 'base', 'bl': BL, 'r': R})]
_cache = {}


def one(args):
    path, spec = args
    if path not in _cache:
        _cache[path] = lin.Base(path)
    b = _cache[path]
    return lin.steady(b, spec)['peak_k'] - b.d['steady_peak_k']


POOL = Pool(int(os.environ.get('NJ', 16)))


def objective(spec):
    d = POOL.map(one, [(p, spec) for p in BASES])
    return sum(d) / len(d), d


def aspect_ok(spec, lim):
    blocks, _, _ = L.floorplan(lin.TABLE['area_mm2'], spec)
    return all(max(b['width_m'], b['height_m']) / min(b['width_m'], b['height_m']) <= lim for b in blocks if b['name'] != 'mc')


if mode == 'area':
    step, budget = float(opt.get('step', 0.1)), float(opt.get('budget', 2.0))
    donor = opt['donor'].split(',') if 'donor' in opt else None
    kinds = ['exu', 'lsu', 'mmu', 'ren', 'router', 'ifu']
    base_a = L.tile_areas(lin.TABLE['area_mm2'], {})
    add = {k: 0.0 for k in kinds}
    path = []
    spent = 0.0
    while spent < budget - 1e-9:
        best = None
        for k in kinds:
            a2 = dict(add); a2[k] += step
            spec = {'scale': {q: (base_a[q] + a2[q]) / base_a[q] for q in kinds}, 'donor': donor}
            m, d = objective(spec)
            if best is None or m < best[0]:
                best = (m, k, d, spec)
        add[best[1]] += step; spent += step
        path.append({'spent_mm2': round(spent, 3), 'kind': best[1], 'obj': best[0], 'apps': best[2], 'spec': best[3],
                     'add_mm2': dict(add)})
        print(json.dumps({'spent': round(spent, 3), 'kind': best[1], 'obj': round(best[0], 3)}), flush=True)
        json.dump({'bl': BL, 'r': R, 'donor': donor, 'path': path}, open(out, 'w'), indent=1)

elif mode == 'rows':
    lim = float(opt.get('aspect', 6)); iters = int(opt.get('iters', 400))
    rnd = random.Random(int(opt.get('seed', 1)))
    split = {k: [0.5, 0.5] for k in opt.get('split', '').split(',') if k}
    def items():
        out = []
        for k in L.PARTS + ['llc', 'router']:
            out += [f'{k}:0', f'{k}:1'] if k in split else [k]
        return out
    def start_rows(which):
        if which == 'team':
            rows = copy.deepcopy(L.DEFAULT_ROWS)
        else:
            rows = [['lsu', 'router'], ['llc'], ['mmu', 'exu', 'ren'], ['l2', 'rest'], ['ifu']]
        for k in split:
            for r in rows:
                if k in r:
                    j = r.index(k); r[j:j + 1] = [f'{k}:0', f'{k}:1']
        return rows
    def mutate(rows):
        rows = copy.deepcopy(rows)
        m = rnd.randrange(4)
        flat = [(i, j) for i, r in enumerate(rows) for j in range(len(r))]
        if m == 0:      # swap two blocks
            (a, b), (c, d) = rnd.sample(flat, 2); rows[a][b], rows[c][d] = rows[c][d], rows[a][b]
        elif m == 1:    # move a block to another row
            a, b = rnd.choice(flat); x = rows[a].pop(b); t = rnd.randrange(len(rows)); rows[t].insert(rnd.randrange(len(rows[t]) + 1), x)
        elif m == 2:    # move a block to a new row
            a, b = rnd.choice(flat); x = rows[a].pop(b); rows.insert(rnd.randrange(len(rows) + 1), [x])
        else:           # swap two rows
            if len(rows) > 1:
                a, c = rnd.sample(range(len(rows)), 2); rows[a], rows[c] = rows[c], rows[a]
        return [r for r in rows if r]
    hist = []
    best_all = None
    for start in ('team', 'h2'):
        cur = start_rows(start); spec = {'rows': cur, 'split': split}
        cm, cd = objective(spec)
        hist.append({'start': start, 'it': 0, 'obj': cm, 'rows': cur})
        for it in range(iters // 2):
            cand = mutate(cur); spec = {'rows': cand, 'split': split}
            if not aspect_ok(spec, lim):
                continue
            m, d = objective(spec)
            if m < cm - 1e-4:
                cur, cm, cd = cand, m, d
                hist.append({'start': start, 'it': it + 1, 'obj': cm, 'rows': cur, 'apps': cd})
                print(json.dumps({'start': start, 'it': it + 1, 'obj': round(cm, 3), 'rows': cur}), flush=True)
        if best_all is None or cm < best_all['obj']:
            best_all = {'obj': cm, 'rows': cur, 'apps': cd, 'start': start}
        json.dump({'bl': BL, 'r': R, 'aspect': lim, 'split': split, 'best': best_all, 'hist': hist}, open(out, 'w'), indent=1)
    print('BEST', json.dumps(best_all))
POOL.close()
