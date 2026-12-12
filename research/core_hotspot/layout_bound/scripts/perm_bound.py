"""layout_bound candidates 4 (thread-to-tile mapping) and 5 (core-aware WaFFLe bank choice) on the linear steady model.

R (K/W, team floorplan) per r_convec from one HotSpot steady run per block with 1 W -> <D>/R/R_<r>.json.
Steady state of a baseline with changed average power: T = T0 + (I - R S)^-1 R dP0, S = diag(leakage slope f_b dLeak/dT)
(lin.py linearisation; exact for the block model given the linear leakage).

  python3 perm_bound.py R                       build R for r 0.10 / 0.14 / 0.15
  python3 perm_bound.py position <out.json>     tile position effect: every tile runs the app's mean thread
  python3 perm_bound.py perm <out.jsonl>        per baseline: static rule, local search (oracle, whole run), fixed
                                                app-independent rules, leave-one-out fixed permutation
  python3 perm_bound.py ways <out.jsonl>        WaFFLe baselines: gated ways moved to the banks next to the hottest core
"""
import json, os, sys, itertools, random
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, layout as L, screen

D = Path.home() / 'projects/swe3021-toolchain/p2check/layout_bound'
STAGE = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep/stage'
N, PARTS = L.N, L.PARTS
RS = ('0.10', '0.14', '0.15')


def build_R():
    import shutil, subprocess
    for r in RS:
        base = lin.Base(screen.baselines({'app': 'freqmine', 'pol': 'base', 'bl': 'corr', 'r': r})[0][1])
        w = D / 'R' / r; w.mkdir(parents=True, exist_ok=True)
        for f in ('thermal.config', 'materials.config', 'chip.flp'):
            shutil.copyfile(base.work / f, w / f)
        names = base.names
        amb = float(next(l.split()[1] for l in (w / 'thermal.config').read_text().splitlines() if l.strip().startswith('-ambient')))
        R = np.zeros((len(names), len(names)))
        for k, n in enumerate(names):
            (w / 'u.ptrace').write_text(' '.join(names) + '\n' + ' '.join('1' if j == k else '0' for j in range(len(names))) + '\n')
            subprocess.run([str(lin.HOTSPOT), '-c', 'thermal.config', '-materials_file', 'materials.config', '-f', 'chip.flp',
                            '-p', 'u.ptrace', '-model_type', 'block', '-steady_file', 'u.steady'], cwd=w, check=True,
                           stdout=subprocess.DEVNULL)
            t = {l.split()[0]: float(l.split()[1]) for l in (w / 'u.steady').read_text().splitlines() if len(l.split()) == 2}
            R[:, k] = [t[m] - amb for m in names]
        json.dump({'names': names, 'ambient': amb, 'R': R.tolist()}, open(D / 'R' / f'R_{r}.json', 'w'))
        # check: R P_avg + amb reproduces the baseline steady state
        P = np.array([base.P[n] for n in names]); T0 = np.array([base.T0[n] for n in names])
        print(r, 'max |R P + amb - T0| =', float(np.abs(R @ P + amb - T0).max()))


_R = {}
def getR(r):
    if r not in _R:
        d = json.load(open(D / 'R' / f'R_{r}.json')); _R[r] = (d['names'], np.array(d['R']))
    return _R[r]


class Lin:
    def __init__(self, path):
        self.b = lin.Base(path); r = f"{self.b.r:.2f}"
        self.names, self.R = getR(r)
        self.ix = {n: k for k, n in enumerate(self.names)}
        S = np.diag([self.b.slope[n] for n in self.names])
        self.A = np.linalg.solve(np.eye(len(self.names)) - self.R @ S, self.R)   # dT = A dP0
        self.T0 = np.array([self.b.T0[n] for n in self.names])
        self.P = np.array([self.b.P[n] for n in self.names])
        self.cidx = np.array([[self.ix[f'core{t}_{u}'] for u in PARTS] for t in range(N)])
        self.dyn = np.array([[self.b.dyn[f'core{i}_{u}'] for u in PARTS] for i in range(N)])
        self.leak = np.array([[self.b.leak[f'core{i}_{u}'] for u in PARTS] for i in range(N)])

    def P_perm(self, perm, dyn=None):
        dyn = self.dyn if dyn is None else dyn
        P = self.P.copy()
        for t in range(N):
            P[self.cidx[t]] = self.leak[t]
        for i in range(N):
            P[self.cidx[perm[i]]] += dyn[i]
        return P

    def temps(self, P):
        return self.T0 + self.A @ (P - self.P)

    def peak(self, perm, dyn=None):
        T = self.temps(self.P_perm(perm, dyn)); k = int(T.argmax())
        return float(T[k]), self.names[k], T


def local_search(m, start, rnd=None, max_rounds=50):
    cur = list(start); best = m.peak(cur)[0]
    for _ in range(max_rounds):
        improved = False
        pairs = list(itertools.combinations(range(N), 2))
        if rnd: rnd.shuffle(pairs)
        for i, j in pairs:
            cur[i], cur[j] = cur[j], cur[i]
            v = m.peak(cur)[0]
            if v < best - 1e-6:
                best = v; improved = True
            else:
                cur[i], cur[j] = cur[j], cur[i]
        if not improved:
            break
    return cur, best


def position_order(m):
    """tiles coolest first when every tile runs the mean thread (hottest block of the tile)."""
    mean = m.dyn.mean(axis=0); dyn = np.tile(mean, (N, 1))
    T = m.temps(m.P_perm(list(range(N)), dyn))
    tp = [max(T[m.cidx[t]]) for t in range(N)]
    return sorted(range(N), key=lambda t: tp[t]), tp


def static_rule(m, order):
    """hottest thread (mean core dynamic) -> coolest tile."""
    pw = m.dyn.sum(axis=1); thr = sorted(range(N), key=lambda i: -pw[i])
    perm = [0] * N
    for th, t in zip(thr, order):
        perm[th] = t
    return perm


RING = {'corner': [0, 3, 12, 15], 'edge': [1, 2, 4, 7, 8, 11, 13, 14], 'center': [5, 6, 9, 10]}

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'R':
        build_R()
    elif mode == 'position':
        out = []
        for key, p in screen.baselines({'pol': 'base'}):
            m = Lin(p); order, tp = position_order(m)
            ring = {k: float(np.mean([tp[t] for t in v])) for k, v in RING.items()}
            out.append(dict(key, tile_peak_k=tp, coolest_first=order, ring_mean_k=ring,
                            center_minus_corner=ring['center'] - ring['corner'], spread=max(tp) - min(tp)))
        json.dump(out, open(sys.argv[2], 'w'), indent=1)
    elif mode == 'perm':
        rows = []
        allb = screen.baselines()
        ms = {json.dumps(k): Lin(p) for k, p in allb}
        # app-independent fixed permutation per (pol, bl, r): local search on the mean peak over the other 7 apps
        def loo(keys, skip):
            mm = [ms[k] for k in keys if json.loads(k)['app'] != skip]
            f = lambda perm: float(np.mean([x.peak(perm)[0] - x.b.d['steady_peak_k'] for x in mm]))
            cur = list(range(N)); best = f(cur)
            for _ in range(20):
                imp = False
                for i, j in itertools.combinations(range(N), 2):
                    cur[i], cur[j] = cur[j], cur[i]; v = f(cur)
                    if v < best - 1e-6: best = v; imp = True
                    else: cur[i], cur[j] = cur[j], cur[i]
                if not imp: break
            return cur
        groups = {}
        for k in ms:
            kk = json.loads(k); groups.setdefault((kk['pol'], kk['bl'], kk['r']), []).append(k)
        for (pol, bl, r), keys in groups.items():
            for k in keys:
                kk = json.loads(k); m = ms[k]; p0 = m.b.d['steady_peak_k']
                ident = list(range(N)); pid = m.peak(ident)[0]
                order, tp = position_order(m)
                st = static_rule(m, order); pst = m.peak(st)
                rnd = random.Random(1)
                cands = [local_search(m, s, rnd) for s in (ident, st, rnd.sample(range(N), N), rnd.sample(range(N), N))]
                srch, ps = min(cands, key=lambda x: x[1])
                fx = loo(keys, kk['app']); pfx = m.peak(fx)
                rows.append(dict(kk, base_peak=p0, lin_ident=pid, static=pst[0] - p0, static_block=pst[1], static_perm=st,
                                 search=ps - p0, search_block=m.peak(srch)[1], search_perm=srch,
                                 loo=pfx[0] - p0, loo_block=pfx[1], loo_perm=fx,
                                 thread_w=[float(x) for x in m.dyn.sum(axis=1)]))
                print(json.dumps({k2: (round(v, 3) if isinstance(v, float) else v) for k2, v in rows[-1].items()
                                  if k2 in ('app', 'pol', 'bl', 'r', 'static', 'search', 'loo')}), flush=True)
        with open(sys.argv[2], 'w') as f:
            for r_ in rows: f.write(json.dumps(r_) + '\n')
    elif mode == 'ways':
        rows = []
        for key, p in screen.baselines({'pol': 'waffle'}):
            m = Lin(p); p0 = m.b.d['steady_peak_k']
            wo = np.array(json.load(open(STAGE / f"{key['app']}_waffle" / 'waffle.json'))['ways_off'], float)
            n = int(json.load(open(m.b.path)).get('dumps', [0, len(wo) - 2])[1]) + 1
            wo = wo[:n]
            hot = m.b.d['steady_peak_block']
            h = m.ix[hot]
            # leakage of one gated way per bank at the bank's steady temperature (bank on), W
            way_w = np.array([lin.leak_tab(f'llc{j}', m.b.T0[f'llc{j}']) * (1 - 0.6128) / 8 for j in range(N)])
            cur = wo.mean(axis=0)                                  # mean gated ways per bank
            # same count per record, banks ordered by R[hot][llc_j] (largest first: closest to the hot block), cap 8
            pref = sorted(range(N), key=lambda j: -m.R[h, m.ix[f'llc{j}']])
            new = np.zeros_like(wo)
            for k_, rec in enumerate(wo):
                left = rec.sum()
                for j in pref:
                    x = min(8.0, left); new[k_, j] = x; left -= x
                    if left <= 0: break
            nw = new.mean(axis=0)
            dP = np.zeros(len(m.names))
            for j in range(N):
                dP[m.ix[f'llc{j}']] = -(nw[j] - cur[j]) * way_w[j]
            T = m.temps(m.P + dP); k = int(T.argmax())
            rows.append(dict(key, base_peak=p0, hot=hot, mean_ways_off=float(cur.sum()), d=float(T[k] - p0), block=m.names[k],
                             d_hot=float(T[h] - m.T0[h]), ways_now=cur.tolist(), ways_new=nw.tolist(),
                             R_hot_llc=[float(m.R[h, m.ix[f'llc{j}']]) for j in range(N)]))
            print(json.dumps({k2: rows[-1][k2] for k2 in ('app', 'bl', 'r', 'mean_ways_off', 'd', 'd_hot')}), flush=True)
        with open(sys.argv[2], 'w') as f:
            for r_ in rows: f.write(json.dumps(r_) + '\n')
