"""Full-loop (bound_layout.py) results -> table_full.md, table_full_apps.md, summary.json.
  python3 make_tables.py <PC1 layout_bound dir> <repo layout_bound dir>
Baseline = c6_gating/work/<app>_<pol>/<bl>_r<r>/base (team floorplan, same code path; --layout team reproduces it to 0.000 K).
own = own steady-state peak. win = time mean over the first 1000 records (33.3 ms; whole run if shorter) of the record
peak: base policy from the run's own steady state, WaFFLe from the same layout's base-policy steady state (team baseline:
its base-policy steady state, as c6_gating). scr = screening (lin.py) value for the same cell.
"""
import json, sys, collections
from pathlib import Path
P, O = Path(sys.argv[1]), Path(sys.argv[2])
C6 = P.parent / 'c6_gating/work'
APPS = 'blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions'.split()
VARS = ['A10g', 'A20g', 'A10d', 'A20d', 'R1']
CELLS = [(pol, bl, r) for pol in ('base', 'waffle') for bl in ('corr', 'stock') for r in ('0.14', '0.10', '0.15')]
scr = {}
for f in ('c6_combo.jsonl',):
    for l in open(P / 'screen' / f):
        x = json.loads(l)
        if 'd' in x:
            scr[(x['variant'], x['app'], x['pol'], x['bl'], x['r'])] = x['d']


def win(d, pol):
    if pol == 'waffle':
        return d['window']['closed']['mean_peak_k'] if d.get('window') else None
    x = d['tr_rec_peak_k'][:1000]; return sum(x) / len(x)


rows = []
for v in VARS:
    for pol, bl, r in CELLS:
        for a in APPS:
            bp = C6 / f'{a}_{pol}/{bl}_r{r}/base/bound_base.json'
            vp = P / f'work/{a}_{pol}/{bl}_r{r}/{v}/bound_{v}.json'
            if not (bp.exists() and vp.exists()):
                continue
            b, d = json.load(open(bp)), json.load(open(vp))
            if not (b['converged'] and d['converged']):
                rows.append(dict(v=v, app=a, pol=pol, bl=bl, r=r, conv=False)); continue
            wb, wv = win(b, pol), win(d, pol)
            rows.append(dict(v=v, app=a, pol=pol, bl=bl, r=r, conv=True, d=d['steady_peak_k'] - b['steady_peak_k'],
                             dpiece=d.get('steady_piece_peak_k', d['steady_peak_k']) - b['steady_peak_k'],
                             dwin=None if wb is None or wv is None else wv - wb, block0=b['steady_peak_block'], block=d['steady_peak_block'],
                             dW=sum(d['avg_power_w'].values()) - sum(b['avg_power_w'].values()), tile_mm2=d.get('tile_mm2'),
                             scr=scr.get((v, a, pol, bl, r)), passes=d['passes']))
G = collections.defaultdict(list)
for x in rows:
    if x['conv']:
        G[(x['v'], x['pol'], x['bl'], x['r'])].append(x)
mean = lambda xs: sum(xs) / len(xs) if xs else float('nan')
S = {}
L = ['# 전체 loop 결과 (bound_layout.py)', '', __doc__.split('\n', 2)[2].strip(), '',
     '칸: 8앱 평균 own / win (앱별 own 최소 / 최대) [n앱]. 괄호 밖 마지막 값 = screening − 전체 loop 평균 차.', '']
for pol in ('base', 'waffle'):
    L += [f'## {pol} 정책', '', '| layout | tile mm² | ' + ' | '.join(f'{bl} r{r}' for p, bl, r in CELLS if p == pol) + ' |', '|---' * 8 + '|']
    for v in VARS:
        cells = []
        tm = None
        for p, bl, r in CELLS:
            if p != pol:
                continue
            x = G.get((v, pol, bl, r), [])
            if not x:
                cells.append('–'); continue
            tm = x[0]['tile_mm2']
            m = {k: mean([y[k] for y in x if y[k] is not None]) for k in ('d', 'dwin', 'dW')}
            es = mean([y['scr'] - y['d'] for y in x if y['scr'] is not None])
            S.setdefault(v, {})[f'{pol}|{bl}|{r}'] = m | {'min': min(y['d'] for y in x), 'max': max(y['d'] for y in x), 'n': len(x), 'scr_minus_full': es}
            cells.append(f"{m['d']:+.2f} / {m['dwin']:+.2f} ({min(y['d'] for y in x):+.2f} / {max(y['d'] for y in x):+.2f}) [{len(x)}] {es:+.3f}")
        L.append(f'| {v} | {tm:.2f} | ' + ' | '.join(cells) + ' |')
    L.append('')
nc = [x for x in rows if not x['conv']]
L += [f'수렴 안 한 run: {len(nc)}개' + (': ' + ', '.join(f"{x['v']} {x['app']} {x['pol']} {x['bl']} {x['r']}" for x in nc) if nc else ''), '']
(O / 'table_full.md').write_text('\n'.join(L) + '\n')
A = ['# 앱별 (전체 loop): Δown / Δwin K, 열점 블록 전 → 후', '']
for v in VARS:
    for pol in ('base', 'waffle'):
        A += [f'## {v}, {pol} 정책', '', '| 앱 | corr r0.14 | corr r0.10 | corr r0.15 | stock r0.14 | 열점 corr r0.14 |', '| --- | --- | --- | --- | --- | --- |']
        for a in APPS:
            c = []
            for bl, r in (('corr', '0.14'), ('corr', '0.10'), ('corr', '0.15'), ('stock', '0.14')):
                x = [y for y in G.get((v, pol, bl, r), []) if y['app'] == a]
                c.append(f"{x[0]['d']:+.2f} / {x[0]['dwin']:+.2f}" if x and x[0]['dwin'] is not None else (f"{x[0]['d']:+.2f}" if x else '–'))
            x = [y for y in G.get((v, pol, 'corr', '0.14'), []) if y['app'] == a]
            A.append(f'| {a} | ' + ' | '.join(c) + ' | ' + (f"{x[0]['block0']} → {x[0]['block']}" if x else '–') + ' |')
        A.append('')
(O / 'table_full_apps.md').write_text('\n'.join(A) + '\n')
json.dump({'mean': S, 'runs': rows}, open(O / 'summary.json', 'w'), indent=0)
print('\n'.join(L))
