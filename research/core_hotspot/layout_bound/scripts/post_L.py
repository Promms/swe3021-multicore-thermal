"""gem5 GDVFS runs on two floorplans (run_L.sh) -> table_gem5.md, gem5.json.
  python3 post_L.py <PC1 layout_bound dir> <repo layout_bound dir>
cycles = ROI ticks / 333 (phases.json, warmup_end -> marker_end; same markers, same work). Low % = core x record share at
the low V/F point (gdvfs.json levels). Temperatures: online per-record core temperature (hottest part of each core,
gdvfs.json core_temp_c): time mean and max of the chip maximum. Recovery = (team cycles - A10g cycles) / (team cycles -
HF base cycles). Prediction = emu_layout.py (same start state as the run).
"""
import json, sys
from pathlib import Path
P, O = Path(sys.argv[1]), Path(sys.argv[2])
HF = P.parent / 'rconv_sweep/stage'
APPS = ['swaptions', 'blackscholes', 'freqmine', 'bodytrack']


def cyc(f):
    e = {x['event']: x['sim_tick'] for x in json.load(open(f))}
    return (e['marker_end'] - e['warmup_end']) // 333


R = {}
for a in APPS:
    x = {'cycles_hf_base': cyc(HF / f'{a}_base/phases.json')}
    for l in ('team', 'A10g'):
        run = P / f'runs_L/{a}_{l}'; log = P / f'runs_L/{a}_{l}.log'
        if not (log.exists() and 'rc=0' in log.read_text(errors='ignore')):
            continue
        g = json.load(open(run / 'gdvfs.json')); n = len(g['levels'])
        pk = [max(r) for r in g['core_temp_c']]
        emu = json.load(open(P / f'emu/{a}_gdvfs_{l}/emu.json'))['history'][-1]
        x[l] = {'cycles': cyc(run / 'phases.json'), 'records': n, 'low_pct': 100 * sum(map(sum, g['levels'])) / n / 16,
                'mean_peak_c': sum(pk) / n, 'max_peak_c': max(pk),
                'emu_low_pct': emu['low_pct'], 'emu_stretch_mean_pct': emu['stretch_mean_pct'], 'emu_stretch_max_pct': emu['stretch_max_pct']}
        x[l]['d_cycles_vs_hf_base_pct'] = 100 * (x[l]['cycles'] / x['cycles_hf_base'] - 1)
    if 'team' in x and 'A10g' in x:
        t, v = x['team']['cycles'], x['A10g']['cycles']
        x['A10g_vs_team_pct'] = 100 * (v / t - 1)
        loss = t - x['cycles_hf_base']
        x['recovery_pct'] = 100 * (t - v) / loss if loss > 0.005 * x['cycles_hf_base'] else None
    R[a] = x
json.dump(R, open(O / 'gem5.json', 'w'), indent=1)
L = ['# gem5: GDVFS(74.5 °C)가 A10g floorplan에서 덜 걸리는가', '', __doc__.split('\n', 2)[2].strip(), '',
     '| 앱 | cycles vs HF base %: team / A10g | A10g vs team cycles % | 회수 % | 낮은 동작점 %: team / A10g (예측) | peak 시간 평균 °C: team / A10g | peak 최고 °C: team / A10g |',
     '| --- | --- | --- | --- | --- | --- | --- |']
for a, x in R.items():
    if 'team' not in x or 'A10g' not in x:
        L.append(f'| {a} | 진행 중 / 없음 | | | | | |'); continue
    t, v = x['team'], x['A10g']; r = x['recovery_pct']
    L.append(f"| {a} | {t['d_cycles_vs_hf_base_pct']:+.2f} / {v['d_cycles_vs_hf_base_pct']:+.2f} | {x['A10g_vs_team_pct']:+.2f} | "
             f"{'–' if r is None else f'{r:+.0f}'} | {t['low_pct']:.1f} / {v['low_pct']:.1f} ({t['emu_low_pct']:.1f} / {v['emu_low_pct']:.1f}) | "
             f"{t['mean_peak_c']:.2f} / {v['mean_peak_c']:.2f} | {t['max_peak_c']:.2f} / {v['max_peak_c']:.2f} |")
(O / 'table_gem5.md').write_text('\n'.join(L) + '\n', encoding='utf8'); print('\n'.join(L))
