"""Design B post-processing: python3 post_B.py <D> run <app> | table <out dir>
run: p2_thermal replay (team Stepper, r 0.15, stock) from startB/<app>.steady, records 0..n-2, of
  c6     the GDVFS+C6 run (must reproduce the online temperatures / levels),
  noc6   the same run with the same levels and timing but no power gating (temperature share of C6),
  gdvfs  the GDVFS-only run (run_B0.sh),
  base   the HF base run (no GDVFS, no C6) from the same start state.
table: table_B.md + B.json."""
import json, subprocess, sys
from pathlib import Path
D = Path(sys.argv[1]).resolve(); P = D.parent
APPS = 'blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions'.split()
E = P / 'rconv_sweep/hf/pw/energy'


def nrec(run): return int(subprocess.run(f"zcat '{run}/power.txt.gz' | grep -c Begin", shell=True, capture_output=True, text=True).stdout)


if sys.argv[2] == 'run':
    a = sys.argv[3]; run = D / f'runs_B/{a}_gdvfs_c6'; no = D / f'postB/{a}/stage_noc6'; no.mkdir(parents=True, exist_ok=True)
    for f in ('config.json', 'power.txt.gz', 'phases.json', 'trace.json', 'gdvfs.json'):
        if not (no / f).exists(): (no / f).symlink_to(run / f)
    g0 = D / f'runs_B/{a}_gdvfs'; ok = (g0.parent / f'{a}_gdvfs.log').exists() and 'rc=0' in (g0.parent / f'{a}_gdvfs.log').read_text()
    for tag, src in (('c6', run), ('noc6', no)) + ((('gdvfs', g0),) if ok else ()) + (('base', P / f'rconv_sweep/stage/{a}_base'),):
        w = D / f'postB/{a}/{tag}'
        if (w / 'thermal.json').exists(): continue
        w.mkdir(parents=True, exist_ok=True)
        if tag == 'base' and not (w / 'inputs').exists(): (w / 'inputs').symlink_to(P / f'rconv_sweep/inputs/{a}_base')
        if tag == 'noc6' and not (w / 'inputs').exists(): (w / 'inputs').symlink_to(D / f'postB/{a}/c6/inputs')
        with open(w / 'replay.log', 'w') as log:
            subprocess.run([sys.executable, '-m', 'problem2.p2_thermal', 'replay', str(src), str(w), '--dumps', f'0-{nrec(src) - 2}',
                            '--start', str(D / f'startB/{a}.steady'), '--energy', str(E)], cwd=D / 'repo', stdout=log, stderr=subprocess.STDOUT, check=True)
    sys.exit()


def therm(a, tag, n=None):
    t = json.load(open(D / f'postB/{a}/{tag}/thermal.json')); T, W = t['temperature_k'][:n], t['power_w'][:n]
    pk = [max(x) - 273.15 for x in T]
    # steady state if the run's average power went on (leakage as in the run, no further loop)
    sys.path.insert(0, str(D / 'repo')); import problem2.p2_thermal as TH
    w = D / f'postB/{a}/{tag}'; TH.write_ptrace(w / 'avg.ptrace', t['blocks'], [[sum(c) / len(W) for c in zip(*W)]])
    TH.hotspot(w, 'avg.ptrace', steady='avg.steady'); sp = max(TH.read_temperatures(w / 'avg.steady', t['blocks']).values()) - 273.15
    return {'mean_peak_c': sum(pk) / len(pk), 'max_peak_c': max(pk), 'steady_peak_c': sp, 'chip_w': sum(map(sum, W)) / len(W), 'records': len(T)}


def cyc(f):
    e = {x['event']: x['sim_tick'] for x in json.load(open(f))}
    return (e['marker_end'] - e['warmup_end']) // 333


O, R = Path(sys.argv[3]), {}
emu = json.load(open(O / 'emu_gdvfs.json')); sl = json.load(open(D / 'sleeps_summary.json'))
for a in APPS:
    run = D / f'runs_B/{a}_gdvfs_c6'
    if not (D / f'postB/{a}/base/thermal.json').exists(): continue
    g, c = json.load(open(run / 'gdvfs.json')), json.load(open(run / 'c6.json')); n = len(g['levels'])
    t = json.load(open(D / f'postB/{a}/c6/thermal.json')); core = {}
    for i, b in enumerate(t['blocks']):
        if b.startswith('core'): core.setdefault(int(b[4:].split('_')[0]), []).append(i)
    err = max(abs(max(T[j] for j in core[k]) - 273.15 - g['core_temp_c'][d][k]) for d, T in enumerate(t['temperature_k']) for k in core)
    x = {'cycles': cyc(run / 'phases.json'), 'cycles_base': cyc(P / f'rconv_sweep/stage/{a}_base/phases.json'),
         'low_pct': 100 * sum(map(sum, g['levels'])) / n / 16, 'off_pct': 100 * sum(map(sum, c['off'])) / n / 16, 'entries': sum(map(sum, c['entries'])),
         'online_vs_replay_k': err, 'c6': therm(a, 'c6'), 'noc6': therm(a, 'noc6'), 'base': therm(a, 'base'),
         'off_pct_post': 100 * sl[f'{a}_base']['rules']['causal100']['gated_share']}
    for p in ('gdvfs', 'gdvfs_c6'):
        e = emu.get(f'{a}|{p}')
        x['emu_' + p] = {k: e['history'][-1][k] for k in ('low_pct', 'stretch_mean_pct', 'stretch_max_pct')} if e else None
    x['emu_fixed'] = {}
    for p in ('gdvfs', 'gdvfs_c6'):
        f = D / f'emu/{a}_{p}_causal100_startB/emu.json'
        if f.exists(): x['emu_fixed'][p] = json.load(open(f))['history'][-1]
    if (D / f'postB/{a}/gdvfs/thermal.json').exists():
        g0 = D / f'runs_B/{a}_gdvfs'; lv = json.load(open(g0 / 'gdvfs.json'))['levels']
        x['gdvfs'] = therm(a, 'gdvfs') | {'cycles': cyc(g0 / 'phases.json'), 'low_pct': 100 * sum(map(sum, lv)) / len(lv) / 16}
        x['d_cycles_gdvfs_pct'] = 100 * (x['gdvfs']['cycles'] / x['cycles_base'] - 1)
        x['d_c6_vs_gdvfs_pct'] = 100 * (x['cycles'] / x['gdvfs']['cycles'] - 1)
        loss = x['gdvfs']['cycles'] - x['cycles_base']
        # share of the GDVFS slowdown won back; undefined where GDVFS costs nothing (< 0.5 %)
        x['recovery_pct'] = 100 * (x['gdvfs']['cycles'] - x['cycles']) / loss if loss > 0.005 * x['cycles_base'] else None
    x['d_cycles_pct'] = 100 * (x['cycles'] / x['cycles_base'] - 1); R[a] = x
json.dump(R, open(O / 'B.json', 'w'), indent=1)
L = ['# 설계 B: GDVFS(74.5 °C) + causal C6 (T_th 100 µs), gem5, LP=1, r 0.15', '', '온도는 자기 정상 상태(예측)에서 시작한 run 전체의 기록별 최고 블록 온도. "C6 없음"은 같은 run(같은 시간·동작점)에서 gating 전력만 되돌린 replay. base는 같은 시작 상태에서 HF base run을 replay한 것.', '',
     '| 앱 | cycles vs base % | 낮은 동작점 % (예측 +C6 / GDVFS만) | 꺼진 % (후처리 예측) | peak 평균 / 최고 °C | C6 없음 평균 °C | base 평균 / 최고 °C | 칩 W: run / C6 없음 / base |', '| --- |' + ' --- |' * 7]
for a, x in R.items():
    e = lambda p: f"{x[p]['low_pct']:.1f}" if x[p] else '–'
    L.append(f"| {a} | {x['d_cycles_pct']:+.2f} | {x['low_pct']:.1f} ({e('emu_gdvfs_c6')} / {e('emu_gdvfs')}) | {x['off_pct']:.1f} ({x['off_pct_post']:.1f}) | {x['c6']['mean_peak_c']:.2f} / {x['c6']['max_peak_c']:.2f} | {x['noc6']['mean_peak_c']:.2f} | {x['base']['mean_peak_c']:.2f} / {x['base']['max_peak_c']:.2f} | {x['c6']['chip_w']:.1f} / {x['noc6']['chip_w']:.1f} / {x['base']['chip_w']:.1f} |")
L += ['', '## GDVFS-only 대비 (같은 바이너리·checkpoint·시작 상태, --c6만 다름)', '', '| 앱 | cycles vs base %: GDVFS / +C6 | +C6 vs GDVFS cycles % | 성능 회수 % | 낮은 동작점 %: GDVFS / +C6 | 예측(같은 시작 상태) GDVFS / +C6 | peak 평균 °C: GDVFS / +C6 | peak 최고 °C: GDVFS / +C6 | 평균 전력의 정상 상태 peak °C: GDVFS / +C6 | 칩 W: GDVFS / +C6 |', '| --- |' + ' --- |' * 9]
for a, x in R.items():
    if 'gdvfs' not in x: continue
    q = x['gdvfs']; y = x['recovery_pct']; e = ' / '.join(f"{x['emu_fixed'][p]['low_pct']:.1f}" if p in x['emu_fixed'] else '–' for p in ('gdvfs', 'gdvfs_c6'))
    L.append(f"| {a} | {x['d_cycles_gdvfs_pct']:+.2f} / {x['d_cycles_pct']:+.2f} | {x['d_c6_vs_gdvfs_pct']:+.2f} | {'–' if y is None else f'{y:+.0f}'} | {q['low_pct']:.1f} / {x['low_pct']:.1f} | {e} | {q['mean_peak_c']:.2f} / {x['c6']['mean_peak_c']:.2f} | {q['max_peak_c']:.2f} / {x['c6']['max_peak_c']:.2f} | {q['steady_peak_c']:.2f} / {x['c6']['steady_peak_c']:.2f} | {q['chip_w']:.1f} / {x['c6']['chip_w']:.1f} |")
(O / 'table_B.md').write_text('\n'.join(L) + '\n', encoding='utf8'); print('\n'.join(L)); print({a: round(x['online_vs_replay_k'], 3) for a, x in R.items()})
