"""Thread-to-tile permutation search on a linear steady-state model.

HotSpot's block model is linear in power, so the steady state is
T = T_amb + R P. R (blocks x blocks, K/W) is built once from one HotSpot steady
run per block with 1 W in that block (same floorplan / thermal.config as the
bound.py runs, r_convec 0.14) -> work/R/R.json, and checked against the base runs.

Model of a permutation (thread i on tile perm[i]): P = moved per-thread average
core dynamic power (bound.py base: avg_dynamic_w) + core leakage at the model
temperature (leak_at, fixed-point iteration); LLC / router / mc power fixed at
the base run's average. The model is only used to choose permutations; every
chosen permutation is then run through bound.py (the full loop).

  python3 search.py R      build R
  python3 search.py static|search <base bound json> <out json>
  python3 search.py window <base bound json> <run_dir> <dumps> <inputs dir> <records per window> <out perm-file>
"""
import json, subprocess, sys, itertools
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_thermal as T

D = Path.home() / 'projects/swe3021-toolchain/p2check/bound_hotspot'
REF = D / 'work/freqmine_base/base'          # floorplan + thermal.config (r 0.14) to copy
N, PARTS = T.BANKS, T.PARTS
energy = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep/hf/pw/energy'
table = json.load(open(energy / 'leakage' / 'leakage.json'))
names = [l.split()[0] for l in (REF / 'chip.flp').read_text().splitlines()[1:]]
idx = {n: k for k, n in enumerate(names)}
area = np.array([table['area_mm2'][n] for n in names])
AMB = float(next(l.split()[1] for l in (REF / 'thermal.config').read_text().splitlines() if l.strip().startswith('-ambient')))


def build_R():
    w = D / 'work/R'; w.mkdir(parents=True, exist_ok=True)
    for f in ['chip.flp', 'thermal.config', 'materials.config']:
        (w / f).write_text((REF / f).read_text())
    R = np.zeros((len(names), len(names)))
    for k, n in enumerate(names):
        p = [0.0] * len(names); p[k] = 1.0
        T.write_ptrace(w / 'unit.ptrace', names, [p])
        T.hotspot(w, 'unit.ptrace', steady='unit.steady')
        t = T.read_temperatures(w / 'unit.steady', names)
        R[:, k] = [t[m] - AMB for m in names]
    json.dump({'names': names, 'ambient': AMB, 'R': R.tolist()}, open(w / 'R.json', 'w'))
    return R


def load_R():
    return np.array(json.load(open(D / 'work/R/R.json'))['R'])


core_idx = np.array([[idx[f'core{t}_{u}'] for u in PARTS] for t in range(N)])   # tile x part
leak_tab = {u: table['leakage_w'][f'core0_{u}'] for u in PARTS}
KS = np.array(table['kelvin'], float)


def leak(u, kelvin):
    ws = leak_tab[u]
    i = np.clip(((kelvin - KS[0]) // 10).astype(int), 0, len(KS) - 2)
    return np.array(ws)[i] + (np.array(ws)[i + 1] - np.array(ws)[i]) * (kelvin - KS[i]) / 10.0


class Model:
    def __init__(self, R, base):
        self.R = R
        self.fixed = np.array([0.0 if n.startswith('core') else base['avg_power_w'][n] for n in names])
        # per-thread dynamic, thread x part
        self.dyn = np.array([[base['avg_dynamic_w'][f'core{i}_{u}'] for u in PARTS] for i in range(N)])
        self.t0 = np.array([base['steady_k'][n] for n in names])

    def temps(self, perm, dyn=None):
        dyn = self.dyn if dyn is None else dyn
        p = self.fixed.copy()
        for i in range(N):
            p[core_idx[perm[i]]] += dyn[i]
        t = self.t0.copy()
        for _ in range(30):
            q = p.copy()
            for j, u in enumerate(PARTS):
                q[core_idx[:, j]] += leak(u, t[core_idx[:, j]])
            tn = AMB + self.R @ q
            if np.max(np.abs(tn - t)) < 1e-4:
                t = tn; break
            t = tn
        return t

    def peak(self, perm, dyn=None):
        return float(self.temps(perm, dyn).max())


def static_perm(m, dyn=None):
    """Hottest thread (mean core dynamic power) -> coolest tile. Tile coolness =
    its hottest core block when every tile runs the mean thread."""
    dyn = m.dyn if dyn is None else dyn
    mean = np.tile(dyn.mean(0), (N, 1))
    t = m.temps(list(range(N)), mean)
    tile_t = np.array([t[core_idx[k]].max() for k in range(N)])
    threads = np.argsort(-dyn.sum(1), kind='stable'); tiles = np.argsort(tile_t, kind='stable')
    perm = [0] * N
    for th, ti in zip(threads, tiles):
        perm[int(th)] = int(ti)
    return perm


def local_swap(m, perm, dyn=None):
    perm, best = list(perm), m.peak(perm, dyn)
    while True:
        cand = None
        for i, j in itertools.combinations(range(N), 2):
            q = list(perm); q[i], q[j] = q[j], q[i]
            v = m.peak(q, dyn)
            if v < best - 1e-6 and (cand is None or v < cand[0]):
                cand = (v, q)
        if cand is None:
            return perm, best
        best, perm = cand


def greedy(m, dyn=None):
    dyn = m.dyn if dyn is None else dyn
    order = np.argsort(-dyn.sum(1), kind='stable')
    placed = {}
    for th in order:
        best = None
        for ti in range(N):
            if ti in placed.values():
                continue
            trial = dict(placed); trial[int(th)] = ti
            d = np.zeros_like(dyn); perm = [0] * N
            free = [k for k in range(N) if k not in trial.values()]
            rest = [k for k in range(N) if k not in trial]
            for a_, b_ in trial.items():
                perm[a_] = b_; d[a_] = dyn[a_]
            for a_, b_ in zip(rest, free):
                perm[a_] = b_          # unplaced threads: no dynamic power yet
            v = m.peak(perm, d)
            if best is None or v < best[0]:
                best = (v, ti)
        placed[int(th)] = best[1]
    return [placed[i] for i in range(N)]


def search(m, dyn=None):
    out = []
    for start in [static_perm(m, dyn), greedy(m, dyn), list(range(N))]:
        out.append(local_swap(m, start, dyn))
    return min(out, key=lambda x: x[1])


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'R':
        R = build_R(); print('R built', R.shape); sys.exit()
    R = load_R()
    base = json.load(open(sys.argv[2]))
    m = Model(R, base)
    ident = list(range(N))
    pred_base = m.peak(ident)
    if cmd in ('static', 'search'):
        perm = static_perm(m) if cmd == 'static' else search(m)[0]
        res = {'perm': perm, 'model_peak_k': m.peak(perm), 'model_base_peak_k': pred_base,
               'real_base_peak_k': base['steady_peak_k'],
               'thread_core_dyn_w': m.dyn.sum(1).tolist()}
        json.dump(res, open(sys.argv[3], 'w'))
        print(cmd, Path(sys.argv[2]).parent.parent.name, 'perm', ','.join(map(str, perm)),
              f'model base {pred_base - 273.15:.2f} C (real {base["steady_peak_k"] - 273.15:.2f}) -> {res["model_peak_k"] - 273.15:.2f} C')
    elif cmd == 'window':
        run_dir, dumps_s, inputs, win, out = sys.argv[3], sys.argv[4], Path(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
        from problem2.p2_mcpat import dump_range
        dumps = dump_range(dumps_s)
        model = json.load(open(energy / 'model.json'))
        path = Path(run_dir) / 'waffle.json'
        fg = json.load(open(path)).get('fg') if path.exists() else None
        perms = []
        for s in range(0, len(dumps), win):
            ds = dumps[s:s + win]
            dyn = np.zeros((N, len(PARTS)))
            for d in ds:
                p = T.predict(model, T.read_stats(inputs / f'dump{d}' / 'mcpat.xml')[1], T.fg_scale(fg[d]) if fg else None)
                dyn += np.array([[p[f'core{i}_{u}'] for u in PARTS] for i in range(N)])
            dyn /= len(ds)
            perm = search(m, dyn)[0]
            perms += [perm] * len(ds)
        json.dump({'perms': perms, 'window_records': win}, open(out, 'w'))
        print('window', win, 'distinct perms', len({tuple(p) for p in perms}), 'windows', -(-len(dumps) // win))
