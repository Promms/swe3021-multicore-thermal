"""layout_bound screening model: own steady state of a layout / thread mapping without re-running the record loop.

For a converged baseline run (bound_c6.py output: avg_power_w, avg_dynamic_w, steady_k at its r_convec) the power of
block b at steady temperature T_b is linearised around the baseline:
    P_b(T) = P_avg_b + f_b * dLeak_b/dT(T0_b) * (T_b - T0_b)
f_b = (average leakage of b in the run) / (table leakage at T0_b) for core blocks (holds the FG-DVFS mix of WaFFLe runs),
P_avg_b / table leakage for LLC banks (bank off, gated ways), 1 for routers and mc. A thread mapping (perm) moves the
7 core dynamic powers of thread i to tile perm[i]; leakage stays with the tile.
The steady state is then a fixed point T = HotSpot_steady(P(T)) (HotSpot block model, same thermal.config) on the
layout's floorplan. Split blocks: power split by area, block temperature = area mean of its pieces.
With the team floorplan and no mapping this returns the baseline steady state (check in selftest).
Only used to choose variants; chosen variants go through bound_layout.py (full record loop).
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout as L

TOOLS = Path.home() / 'projects/swe3021-toolchain'
HOTSPOT = TOOLS / 'hotspot_p2/hotspot'
ENERGY = TOOLS / 'p2check/rconv_sweep/hf/pw/energy'
TABLE = json.load(open(ENERGY / 'leakage' / 'leakage.json'))
KS = np.array(TABLE['kelvin'], float)
N, PARTS = L.N, L.PARTS


def leak_tab(b, k):
    ws = TABLE['leakage_w'][b]; i = int(min(max((k - KS[0]) // 10, 0), len(KS) - 2))
    return ws[i] + (ws[i + 1] - ws[i]) * (k - KS[i]) / 10.0


def leak_slope(b, k):
    ws = TABLE['leakage_w'][b]; i = int(min(max((k - KS[0]) // 10, 0), len(KS) - 2))
    return (ws[i + 1] - ws[i]) / 10.0


class Base:
    def __init__(self, bound_json):
        self.path = Path(bound_json)
        d = json.load(open(bound_json))
        self.d = d
        self.r = d['r_convec']
        self.P = d['avg_power_w']; self.T0 = d['steady_k']; self.dyn = d['avg_dynamic_w']
        self.names = list(self.T0)
        self.slope = {}
        self.leak = {}
        for b in self.names:
            lt = leak_tab(b, self.T0[b])
            if b.startswith('core'):
                self.leak[b] = self.P[b] - self.dyn[b]; f = self.leak[b] / lt
            elif b.startswith('llc'):
                f = self.P[b] / lt
            else:
                f = 1.0
            self.slope[b] = f * leak_slope(b, self.T0[b])
        self.work = self.path.parent

    def power0(self, perm=None, dyn_f=None):
        """Average power at T0 after a thread mapping; dyn_f {part: f} scales the core dynamic power."""
        P = dict(self.P)
        if perm is not None or dyn_f:
            for i in range(N):
                for u in PARTS:
                    P[f'core{i}_{u}'] = self.leak[f'core{i}_{u}']
            for i in range(N):
                t = perm[i] if perm is not None else i
                for u in PARTS:
                    P[f'core{t}_{u}'] += self.dyn[f'core{i}_{u}'] * (dyn_f or {}).get(u, 1.0)
        return P


def steady(base, spec, perm=None, workdir=None, P0=None, tol=0.005, max_it=30, ret_all=False):
    blocks, smap, _ = L.floorplan(TABLE['area_mm2'], L.load_spec(spec))
    fl = [b['name'] for b in blocks]
    own = tempfile.mkdtemp(prefix='lin_') if workdir is None else workdir
    w = Path(own)
    for f in ('thermal.config', 'materials.config'):
        if not (w / f).exists():
            shutil.copyfile(base.work / f, w / f)
    L.write_flp(w / 'chip.flp', blocks)
    P0 = P0 or base.power0(perm)
    T = dict(base.T0)
    for it in range(max_it):
        P = {b: P0[b] + base.slope[b] * (T[b] - base.T0[b]) for b in base.names}
        row = {}
        for b in base.names:
            if b in smap:
                for nm, s in smap[b]:
                    row[nm] = P[b] * s
            else:
                row[b] = P[b]
        (w / 'p.ptrace').write_text(' '.join(fl) + '\n' + ' '.join(f'{row[n]:.9g}' for n in fl) + '\n')
        subprocess.run([str(HOTSPOT), '-c', 'thermal.config', '-materials_file', 'materials.config', '-f', 'chip.flp',
                        '-p', 'p.ptrace', '-model_type', 'block', '-steady_file', 's.steady'], cwd=w,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        tb = {}
        for line in (w / 's.steady').read_text().splitlines():
            f = line.split()
            if len(f) == 2 and f[0] in row:
                tb[f[0]] = float(f[1])
        new = {}
        for b in base.names:
            new[b] = sum(tb[nm] * s for nm, s in smap[b]) if b in smap else tb[b]
        ch = max(abs(new[b] - T[b]) for b in base.names); T = new
        if ch < tol:
            break
    if workdir is None:
        shutil.rmtree(own, ignore_errors=True)
    pk = max(tb, key=tb.get)
    out = {'peak_k': tb[pk], 'peak_block': pk, 'iters': it + 1, 'total_w': sum(P.values())}
    if ret_all:
        out['T'] = T; out['T_pieces'] = tb
    return out


if __name__ == '__main__':
    # selftest: team floorplan reproduces the baseline
    b = Base(sys.argv[1])
    o = steady(b, {})
    print(json.dumps(o), 'baseline', b.d['steady_peak_k'], b.d['steady_peak_block'])
