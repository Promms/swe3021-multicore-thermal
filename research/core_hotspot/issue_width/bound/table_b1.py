import json
from pathlib import Path
P = Path.home() / 'projects/swe3021-toolchain/p2check'
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
A4 = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine']
def get(a, pol, tag):
    for root in (P / 'issue_width/bound/work', P / 'bound_hotspot/work'):
        f = root / f'{a}_{pol}/{tag}/bound_{tag}.json'
        if f.exists():
            b = json.load(open(f)); return b
TAGS = ['ren10_all', 'ren25_all', 'ren50_all', 'exu10_all', 'exu25_all', 'exu50_all', 'renexu10_all', 'renexu25_all', 'renexu50_all']
out = {}; L = ['| variant | policy | saved dyn W | d steady peak K, 8-app mean (best) | d transient K, 8-app mean | d steady K, 4-app mean | blocks after (4 apps) |', '| --- | --- | --- | --- | --- | --- | --- |']
for t in TAGS:
    for pol in ('base', 'waffle'):
        rows = {}
        for a in APPS:
            b0, b = get(a, pol, 'base' if pol == 'base' else 'base'), get(a, pol, t)
            ref = json.load(open(P / f'bound_hotspot/work/{a}_{pol}/base/bound_base.json')) if (P / f'bound_hotspot/work/{a}_{pol}/base/bound_base.json').exists() else None
            if ref is None:
                ref = json.load(open(next((P / f'bound_hotspot/work/{a}_{pol}').glob('base/bound_*.json'))))
            assert b['converged'], (a, pol, t)
            rows[a] = (b['steady_peak_k'] - ref['steady_peak_k'], b['tr_peak_k'] - ref['tr_peak_k'], b['saved_dyn_w'], b['steady_peak_block'])
        m = lambda i, s=APPS: sum(rows[a][i] for a in s) / len(s)
        out[f'{t}|{pol}'] = {'dK8': m(0), 'dT8': m(1), 'dK4': m(0, A4), 'saved': m(2), 'per_app': rows}
        L.append(f"| {t} | {pol} | {m(2):.2f} | {m(0):+.2f} ({min(r[0] for r in rows.values()):+.2f}) | {m(1):+.2f} | {m(0, A4):+.2f} | {', '.join(rows[a][3] for a in A4)} |")
json.dump(out, open(P / 'issue_width/bound/summary.json', 'w'), indent=1)
open(P / 'issue_width/bound/table.md', 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
