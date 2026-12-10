"""Run-to-run differences of same-app gem5 runs that the technique does not explain (step 1-4).

A. base vs WaFFLe (HF): event (activity) power of both runs at the nominal point, i.e. without the
   FG-DVFS scaling and without the gated-way leakage. d = waffle - base is what the two runs *did*
   differently. dT at the base hot block = sum_j R[hot][j] dP_j (open loop; the leakage loop adds
   the gain in table_metric.md).
B. base at width 8 vs small core-config changes (I4, w6, w4, RI4) in the 'model' accounting, which keeps
   the energy per event: the change is activity and run length only.
python3 noise.py <D> -> noise.json
"""
import json, sys
from pathlib import Path
D = Path(sys.argv[1]).resolve(); P = D.parent; sys.path.insert(0, str(D / 'repo'))
import problem2.p2_thermal as T
model = json.load(open(P / 'rconv_sweep/hf/pw/energy/model.json'))
R = json.load(open(P / 'chip_bound/R.json')); ix = {n: i for i, n in enumerate(R['names'])}
APPS = 'blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions'.split()


def cyc(app, pol):
    e = {x['event']: x['sim_tick'] for x in json.load(open(P / f'rconv_sweep/stage/{app}_{pol}/phases.json'))}
    return (e['marker_end'] - e['warmup_end']) // 333


def activity(app, pol):
    S = P / f'rconv_sweep/stage/{app}_{pol}'; n = int(open(S / 'nrecords').read()) - 1; tot = {}
    for d in range(n):
        I = P / f'rconv_sweep/inputs/{app}_{pol}/dump{d}'
        dyn = T.predict(model, T.read_stats(I / 'mcpat.xml')[1])
        act = [r['crossbar_activity'] for r in json.load(open(I / 'normalized.json'))['routers']]; noc = dyn.pop('noc')
        for i, a in enumerate(act): dyn[f'router{i}'] = noc * a / (sum(act) or 1)
        for k, v in dyn.items(): tot[k] = tot.get(k, 0) + v / n
    return tot


out = {'base_vs_waffle': {}, 'config': {}}
for app in APPS:
    b, w = activity(app, 'base'), activity(app, 'waffle')
    j = json.load(open(P / f'chip_bound/work/{app}_base/stock/base/bound_base.json')); hot = j['steady_peak_block']
    w2 = json.load(open(P / f'chip_bound/work/{app}_waffle/stock/base/bound_base.json'))
    fg = json.load(open(P / f'rconv_sweep/stage/{app}_waffle/waffle.json'))['fg']
    low = sum(x[0] + x[1] for r in fg for x in r) / len(fg) / 16
    dT = {n: sum(R['R'][ix[n]][ix[k]] * (w[k] - b[k]) for k in b) for n in R['names']}
    cb, cw = cyc(app, 'base'), cyc(app, 'waffle')
    out['base_vs_waffle'][app] = {'hot': hot, 'd_activity_w': sum(w.values()) - sum(b.values()), 'd_chip_w': sum(w2['avg_power_w'].values()) - sum(j['avg_power_w'].values()),
        'd_activity_energy_pct': 100 * (sum(w.values()) * cw / (sum(b.values()) * cb) - 1), 'dT_hot_k': dT[hot],
        'dT_any_core_max_k': max((abs(v) for n, v in dT.items() if n.startswith('core'))), 'd_peak_total_k': w2['steady_peak_k'] - j['steady_peak_k'],
        'd_cycles_pct': 100 * (cw / cb - 1), 'fg_low_share_pct': 100 * low}
    print(app, out['base_vs_waffle'][app], flush=True)
for app in ('blackscholes', 'bodytrack', 'fluidanimate', 'freqmine', 'swaptions'):
    b = json.load(open(P / f'chip_bound/work/{app}_base/stock/base/bound_base.json')); nb = b['dumps'][1] + 1
    for cfg, root in (('I4', 'issue_width'), ('w6', 'width_static'), ('w4', 'width_static'), ('RI4', 'issue_width'), ('w8', 'width_static')):
        f = list((P / root / 'work' / f'{app}_{cfg}' / 'model').glob('bound_*.json'))
        if f:
            j = json.load(open(f[0]))
            out['config'][f'{app}_{cfg}'] = {'d_cycles_pct': 100 * ((j['dumps'][1] + 1) / nb - 1), 'd_peak_k': j['steady_peak_k'] - b['steady_peak_k'],
                                             'd_chip_w': sum(j['avg_power_w'].values()) - sum(b['avg_power_w'].values())}
            print(app, cfg, out['config'][f'{app}_{cfg}'], flush=True)
json.dump(out, open(D / 'noise.json', 'w'), indent=1)
