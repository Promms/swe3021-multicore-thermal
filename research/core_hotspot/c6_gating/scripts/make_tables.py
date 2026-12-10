"""python3 make_tables.py <D> <out dir> : collects work/*/*/*/bound_*.json, sleeps_summary.json, noise.json ->
table_metric.md, table_apps.md, table_rule.md, table_designA.md, table_noise.md, summary.json"""
import json, sys
from pathlib import Path
D, O = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
APPS = 'blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions'.split()
NOSLEEP = ('freqmine', 'streamcluster')      # no sleep >= 50 us: every gate share is 0, d = 0 without a run
RS, BLS = ('0.10', '0.14', '0.15'), ('stock', 'corr')
SL = json.load(open(D / 'sleeps_summary.json')); cache = {}


def win_of_base(d, n):
    f = open(d / 'intervals.ttrace'); f.readline(); pk = []
    for l in f:
        if l.strip(): pk.append(max(map(float, l.split())))
        if len(pk) == n: break
    return {'mean_peak_k': sum(pk) / len(pk), 'max_peak_k': max(pk), 'end_peak_k': pk[-1]}


def get(app, pol, bl, r, tag):
    k = (app, pol, bl, r, tag)
    if k not in cache:
        d = D / f'work/{app}_{pol}/{bl}_r{r}/{tag}'; f = d / f'bound_{tag}.json'; cache[k] = None
        if f.exists():
            j = json.load(open(f))
            if j['converged']:
                w = j.get('window')
                cache[k] = {'peak': j['steady_peak_k'], 'block': j['steady_peak_block'], 'w': sum(j['avg_power_w'].values()),
                            'open': j.get('open_steady_peak_k'), 'open_w': j.get('open_in_w'),
                            'win': w['closed'] if w else win_of_base(d, 1000), 'win_open': w['open'] if w else None}
    return cache[k]


def delta(app, bl, r, tag, pol='base', ref='base'):
    """tag on pol against ref/base (own steady state, open loop, common-start window)"""
    if pol == ref and app in NOSLEEP and ('causal' in tag or 'oracle' in tag) and not tag.startswith('c1'):
        return {'d': 0.0, 'do': 0.0, 'dw': 0.0, 'win': 0.0, 'wino': 0.0, 'winmax': 0.0, 'block': '-'}
    if app == 'freqmine' and tag.startswith('c1'):
        return {'d': 0.0, 'do': 0.0, 'dw': 0.0, 'win': 0.0, 'wino': 0.0, 'winmax': 0.0, 'block': '-'}
    if app == 'streamcluster' and tag.startswith('c1_'): tag = 'c1'
    b, x = get(app, ref, bl, r, 'base'), get(app, pol, bl, r, tag)
    if pol != ref and app in NOSLEEP and 'causal' in tag: x = get(app, pol, bl, r, 'base')
    if not b or not x: return None
    o = lambda v, u: v - u if v is not None else None
    return {'d': x['peak'] - b['peak'], 'do': o(x['open'], b['peak']), 'dw': x['w'] - b['w'], 'win': x['win']['mean_peak_k'] - b['win']['mean_peak_k'],
            'winmax': x['win']['max_peak_k'] - b['win']['max_peak_k'],
            'wino': x['win_open']['mean_peak_k'] - b['win']['mean_peak_k'] if x['win_open'] else None, 'block': x['block']}


def mean(bl, r, tag, key, pol='base', ref='base'):
    v = [(a, delta(a, bl, r, tag, pol, ref)) for a in APPS]; ok = [x[key] for _, x in v if x and x[key] is not None]
    return (sum(ok) / len(ok) if ok else None), len(ok)


f2 = lambda x: '–' if x is None else f'{x:+.2f}'
fm = lambda t: '–' if t[0] is None else f'{t[0]:+.2f}' + ('' if t[1] == 8 else f' ({t[1]}앱)')
KN = [('oracle400', 'oracle ≥400 µs (tick, 전이 비용 없음)'), ('causal50', 'C6 causal T_th 50'), ('causal100', 'C6 causal T_th 100'), ('causal200', 'C6 causal T_th 200'),
      ('causal400', 'C6 causal T_th 400'), ('c1', 'C1만 (idle core의 P0 제거)'), ('c1_causal50', 'C1 + C6 T_th 50'), ('c1_causal100', 'C1 + C6 T_th 100'), ('vf90', 'vf90 (전 core f −10%, 1.06 V)')]
S = {'mean': {}, 'apps': {}, 'designA': {}}
L = ['# r_convec x 지표 (8앱 평균 Δpeak, K; base 정책 대비)', '', 'own = 자기 정상 상태, win = base 정상 상태에서 시작한 앞 1000 기록(33.3 ms, 짧은 앱은 전체)의 기록별 최고 블록 온도의 시간 평균. open = 누설을 base 온도에 고정, loop = 누설-온도 되먹임 수렴.',
     '괄호 "(n앱)": base가 수렴하지 않은 앱을 뺀 평균.', '', '| knob | 회계 | r | own open | own loop | win open | win loop | win 최고점 | ΔW (loop) |', '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for t, name in KN:
    for bl in BLS:
        for r in RS:
            m = {k: mean(bl, r, t, k) for k in ('do', 'd', 'wino', 'win', 'winmax', 'dw')}
            S['mean'][f'{t}|{bl}|{r}'] = {k: v[0] for k, v in m.items()} | {'apps': m['d'][1]}
            L.append(f"| {name} | {bl} | {r} | " + ' | '.join(fm(m[k]) for k in ('do', 'd', 'wino', 'win', 'winmax', 'dw')) + ' |')
(O / 'table_metric.md').write_text('\n'.join(L) + '\n', encoding='utf8')

L = ['# 앱별 Δpeak (own loop, K) / Δ칩 W / 새 열점', '', '| knob | 회계 | r | ' + ' | '.join(APPS) + ' |', '| --- | --- | --- |' + ' --- |' * 8]
for bl in BLS:
    for r in RS:
        L.append(f'| base peak (K) | {bl} | {r} | ' + ' | '.join((lambda b: f"{b['peak']:.2f} ({b['block'].replace('core', 'c')}), {b['w']:.1f} W" if b else '수렴 안 함')(get(a, 'base', bl, r, 'base')) for a in APPS) + ' |')
for t, name in KN:
    for bl in BLS:
        for r in RS:
            v = {a: delta(a, bl, r, t) for a in APPS}; S['apps'][f'{t}|{bl}|{r}'] = v
            L.append(f'| {t} | {bl} | {r} | ' + ' | '.join('–' if not x else f"{x['d']:+.2f} / {x['dw']:+.1f} / {x['block'].replace('core', 'c')}" for x in v.values()) + ' |')
(O / 'table_apps.md').write_text('\n'.join(L) + '\n', encoding='utf8')

L = ['# causal 규칙: 꺼진 시간과 시간 비용 (HF stats의 power_state, tick 기준)', '',
     '꺼진 비율 = 전 core·시간 대비 power-off 비율(진입 87 µs, 복귀 133 µs 제외). 비용 % = work wake-up 수 x wake-up 지연 / 실행 시간, 지연 56 / 133 / 340 µs. worst = work wake-up이 가장 많은 core, serial = 어느 core든 work wake-up이 있는 기록(33.3 µs) 수로 센 것(모든 wake-up이 한 줄로 이어진다고 본 상한).',
     'work wake-up: 깬 뒤 10 µs 이상 깨어 있는 것. 나머지는 쉬는 core의 1 ms timer tick(2–4 µs)이다.', '',
     '| run | idle % (tick) | idle % (numCycles) | 규칙 | 꺼진 % | wake-up 전체 | work wake-up (worst core) | worst % 56/133/340 | serial % 56/133/340 |', '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for run in sorted(SL, key=lambda x: (x.split('_')[1], x)):
    s = SL[run]
    for t, v in s['rules'].items():
        c = lambda k: ' / '.join(f'{x:.1f}' for x in v[k].values())
        L.append(f"| {run} | {100 * sum(s['idle_share']) / 16:.1f} | {100 * sum(s['numcycles_idle_share']) / 16:.1f} | {t} | {100 * v['gated_share']:.1f} | {v['wakes_total']} | {v['work_wakes_total']} ({v['work_wakes_worst_core']}) | {c('cost_worst_core_pct')} | {c('cost_serial_pct')} |")
L += ['', '8앱 평균', '', '| 정책 | 규칙 | 꺼진 % | worst % 56/133/340 | serial % 133 |', '| --- | --- | --- | --- | --- |']
S['rule'] = {}
for pol in ('base', 'waffle'):
    for t in ('causal50', 'causal100', 'causal200', 'causal400', 'oracle400'):
        v = [SL[f'{a}_{pol}']['rules'][t] for a in APPS]; m = lambda f: sum(map(f, v)) / 8
        x = {'gated_pct': 100 * m(lambda q: q['gated_share'])} | {k: m(lambda q: q['cost_worst_core_pct'][k]) for k in ('56', '133', '340')} | {'serial133': m(lambda q: q['cost_serial_pct']['133'])}
        S['rule'][f'{pol}|{t}'] = x
        L.append(f"| {pol} | {t} | {x['gated_pct']:.1f} | {x['56']:.1f} / {x['133']:.1f} / {x['340']:.1f} | {x['serial133']:.1f} |")
(O / 'table_rule.md').write_text('\n'.join(L) + '\n', encoding='utf8')

L = ['# 설계 A: 후처리 C6을 base와 WaFFLe에 얹음 (Δpeak K, base 정책 대비)', '', 'own = 자기 정상 상태(loop), win = base 정상 상태에서 시작한 33.3 ms 창의 시간 평균(loop). 합과의 차 = (WaFFLe+C6) − [(base+C6) + WaFFLe]; 양수 = 덜 더해짐.']
for T in ('causal100', 'causal200'):
    for bl in BLS:
        for r in RS:
            L += ['', f'## {T}, {bl}, r {r}', '', '| 앱 | base+C6 own | WaFFLe own | WaFFLe+C6 own | 합과의 차 | base+C6 win | WaFFLe win | WaFFLe+C6 win | ΔW base+C6 / WaFFLe / 둘 다 |', '| --- |' + ' --- |' * 8]
            acc = []
            for a in APPS:
                x, y, z = delta(a, bl, r, T), delta(a, bl, r, 'base', 'waffle'), delta(a, bl, r, T, 'waffle')
                if not (x and y and z): L.append(f'| {a} | ' + '– | ' * 8); continue
                row = [x['d'], y['d'], z['d'], z['d'] - x['d'] - y['d'], x['win'], y['win'], z['win'], x['dw'], y['dw'], z['dw']]; acc.append(row)
                L.append(f'| {a} | ' + ' | '.join(f2(v) for v in row[:7]) + ' | ' + ' / '.join(f'{v:+.1f}' for v in row[7:]) + ' |')
            if acc:
                m = [sum(c) / len(acc) for c in zip(*acc)]; S['designA'][f'{T}|{bl}|{r}'] = dict(zip('c6 waffle both nonadd c6_win waffle_win both_win c6_w waffle_w both_w'.split(), m)) | {'apps': len(acc)}
                L.append(f'| **평균 ({len(acc)}앱)** | ' + ' | '.join(f2(v) for v in m[:7]) + ' | ' + ' / '.join(f'{v:+.1f}' for v in m[7:]) + ' |')
(O / 'table_designA.md').write_text('\n'.join(L) + '\n', encoding='utf8')

N = json.load(open(D / 'noise.json'))
L = ['# 잡음 바닥: 같은 앱의 gem5 run 사이 차이', '', '## A. base vs WaFFLe, 활동(이벤트) 전력만', '', 'FG-DVFS scale과 way 누설을 뺀 두 run의 활동 차이(waffle − base). ΔT = R x ΔP(기준 열점, open loop).', '',
     '| 앱 | Δ활동 W | Δ칩 W (전체) | ΔT 열점 K | ΔT 최대 core 블록 K | cycles % | FG 낮은 시간 % |', '| --- |' + ' --- |' * 6]
for a, v in N['base_vs_waffle'].items():
    L.append(f"| {a} | {v['d_activity_w']:+.2f} | {v['d_chip_w']:+.2f} | {v['dT_hot_k']:+.2f} | {v['dT_any_core_max_k']:.2f} | {v['d_cycles_pct']:+.2f} | {v['fg_low_share_pct']:.1f} |")
L += ['', '## B. 폭 설정만 바꾼 run (이벤트당 에너지 고정, r 0.14, stock)', '', '| run | cycles % | Δpeak K | Δ칩 W |', '| --- | --- | --- | --- |']
L += [f"| {k} | {v['d_cycles_pct']:+.2f} | {v['d_peak_k']:+.2f} | {v['d_chip_w']:+.2f} |" for k, v in N['config'].items()]
(O / 'table_noise.md').write_text('\n'.join(L) + '\n', encoding='utf8')
json.dump(S, open(O / 'summary.json', 'w'), indent=1)
for k in S['mean']:
    if '|corr' in k or '|stock' in k: print(k, {a: round(b, 2) if b is not None else None for a, b in S['mean'][k].items()})
