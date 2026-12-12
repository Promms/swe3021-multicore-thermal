"""layout_bound: c6_gating emu_gdvfs.py with a floorplan variant (layout.py spec, no split pieces) for the
thermal model. Output in layout_bound/emu/<app>_<pol>_<layout>/.
python3 emu_layout.py <c6_gating dir> <app> <gdvfs|none> <layout name>

Offline GDVFS (team rule: a core above 74.5 C runs the next record at 2.25 GHz / 0.97 V) with and
without causal C6 over the HF base records. No gem5. Team Stepper model (explicit leakage steps),
r_convec 0.15 (repo config), stock accounting.

A low core does its record's work at speed s = 1 / ((1-m)/0.75 + m) (m = memory share, chip_bound
mem_share.json lo end; m = 0 hi end): event power x s x (V/V0)^2, P0 x 0.75 x (V/V0)^2, leakage table
at 0.97 V. Records are not re-timed. Time stretch per record: max over the cores that are awake >= 50 %
of it ('max', barrier) and mean over them ('mean').
Start state: own steady state of the run's average power, iterated until its hottest block moves < 0.2 K (damped by half).
python3 emu_gdvfs.py <D> <app> <policy: none|c6|gdvfs|gdvfs_c6> [startB]
"""
import json, shutil, sys
from pathlib import Path
D = Path(sys.argv[1]).resolve(); P = D.parent; sys.path.insert(0, str(D / 'repo'))
import problem2.p2_thermal as T
app, pol, lay = sys.argv[2], sys.argv[3], sys.argv[4]; rule = 'causal100'
sys.path.insert(0, str(Path(__file__).resolve().parent)); import layout as LAY
SPEC = LAY.load_spec(str(Path(__file__).resolve().parent.parent / 'layouts' / f'{lay}.json'))
assert not SPEC.get('split'), 'split layouts not supported here'
T.floorplan = lambda areas: LAY.floorplan(areas, SPEC)[0]
FIX = False      # one pass from startB/<app>.steady (the gem5 runs' start state)
E = P / 'rconv_sweep/hf/pw/energy'; LIM, N = 74.5, 16
S, I = P / f'rconv_sweep/stage/{app}_base', P / f'rconv_sweep/inputs/{app}_base'
n = int(open(S / 'nrecords').read()) - 1
g = json.load(open(D / f'gate/{app}_base/{rule}.json')); gate = g['gate'] if 'c6' in pol else None
idle = g['idle']
ms = json.load(open(P / 'chip_bound/mem_share.json')); ms = ms.get('apps', ms)[app]
m = ms if isinstance(ms, (int, float)) else next(ms[k] for k in ms if 'share' in k and 'per' not in k)
m = sum(m) / len(m) if isinstance(m, list) else float(m)
r = T.POINTS[1][0] / T.POINTS[0][0]; s = 1 / ((1 - m) / r + m); v2 = (T.POINTS[1][1] / T.POINTS[0][1]) ** 2
model = json.load(open(E / 'model.json')); J = 14.6e-6     # J per C6 transition (bound_c6.py)
dyn, act = [], []
for d in range(n):
    dyn.append(T.predict(model, T.read_stats(I / f'dump{d}/mcpat.xml')[1]))
    act.append([x['crossbar_activity'] for x in json.load(open(I / f'dump{d}/normalized.json'))['routers']])
interval = json.load(open(I / 'dump0/normalized.json'))['seconds']
W = P / 'layout_bound/emu' / f'{app}_{pol}_{lay}'; W.mkdir(parents=True, exist_ok=True)
start = W / 'seed.steady'
shutil.copyfile(D / (f'startB/{app}.steady' if FIX else f'work/{app}_base/stock_r0.14/base/start.steady'), start)
hist = []
for it in range(15):
    st = T.Stepper(W, E, start, interval); names = st.names; levels = [0] * N; low = []; smax = smean = 0.0; pk = []
    core = [k for k in names if k.startswith('core')]
    for d in range(n):
        x = dict(dyn[d])
        for i in range(N):
            if levels[i]:
                for u in T.PARTS:
                    b = f'core{i}_{u}'
                    if u != 'l2':
                        p0 = model['p0'][b]; x[b] = (x[b] - p0) * s * v2 + p0 * r * v2
                    else: x[b] *= s
        if gate: T.gate_p0(model, x, gate[d], T.scale_for(levels))
        p = T.interval_power(x, act[d], [True] * N, st.tables[0], st.temps, levels, st.tables, gated=gate and gate[d])
        if gate:
            for i in range(N): p[f'core{i}_l2'] += g['entries'][d][i] * J / interval
        st.rows.append([p[k] for k in names]); T.write_ptrace(W / 'step.ptrace', names, st.rows[-1:])
        T.hotspot(W, 'step.ptrace', init='state.steady', ttrace='step.ttrace', final='next.steady')
        (W / 'next.steady').replace(W / 'state.steady')
        st.temps = T.read_ttrace(W / 'step.ttrace', names)[-1]
        busy = [i for i in range(N) if idle[d][i] < 0.5]; t = [1 / s if levels[i] else 1.0 for i in busy] or [1.0]
        smax += max(t) / n; smean += sum(t) / len(t) / n; low.append(sum(levels))
        pk.append(max(st.temps[b] for b in core))
        if 'gdvfs' in pol: levels = [int(max(st.temps[f'core{i}_{u}'] for u in T.PARTS) - 273.15 > LIM) for i in range(N)]
    avg = [sum(c) / n for c in zip(*st.rows)]
    T.write_ptrace(W / 'avg.ptrace', names, [avg]); T.hotspot(W, 'avg.ptrace', steady='own.steady')
    a, b = T.read_temperatures(start, names), T.read_temperatures(W / 'own.steady', names)
    ch = max(abs(a[k] - b[k]) for k in names)
    hist.append({'it': it, 'start_change_k': ch, 'low_pct': 100 * sum(low) / n / N, 'stretch_max_pct': 100 * (smax - 1), 'stretch_mean_pct': 100 * (smean - 1),
                 'mean_peak_c': sum(pk) / n - 273.15, 'max_peak_c': max(pk) - 273.15, 'steady_peak_c': max(b.values()) - 273.15, 'chip_w': sum(avg)})
    print(app, pol, json.dumps(hist[-1]), flush=True)
    if max(b.values()) > 420: break
    if ch < 0.2 or FIX: break
    # damped: GDVFS reacts against the start state, so a full step overshoots
    o, w = [[l.split() for l in open(f) if l.strip()] for f in (start, W / 'own.steady')]
    start.write_text(''.join(f'{x[0]} {(float(x[1]) + float(y[1])) / 2:.4f}' + chr(10) for x, y in zip(o, w)).replace(' ', chr(9)))
json.dump({'layout': lay, 'app': app, 'policy': pol, 'rule': rule, 'mem_share': m, 'speed_low': s, 'converged': ch < 0.2, 'history': hist}, open(W / 'emu.json', 'w'))
