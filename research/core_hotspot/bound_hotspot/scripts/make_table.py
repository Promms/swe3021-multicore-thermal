"""table.md + summary.json from work/*/<tag>/bound_<tag>.json and ipc/*.json."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import summ as S
D = S.D
APPS = S.APPS
MAP = ['map_static', 'map_search', 'map_win50', 'map_win10']
CUT = ['ren10_all', 'ren25_all', 'ren50_all', 'ren10_thr', 'ren25_thr', 'ren50_thr',
       'exu10_all', 'exu25_all', 'exu50_all', 'exu10_thr', 'exu25_thr', 'exu50_thr', 'renexu50_all',
       'ren50_thr05', 'spread_ren10_all', 'spread_ren25_all', 'spread_ren50_all', 'spread_ren50_thr', 'spread_ren50_thr05']
t = S.table(MAP + CUT)
L = []
f2 = lambda v: f'{v:+.2f}'


def stats(tag, pol, k):
    v = [t[(a, pol, tag)][k] for a in APPS if (a, pol, tag) in t]
    return (np.mean(v), min(v), len(v)) if v else (np.nan, np.nan, 0)


L += ['# bound_hotspot: upper bounds of two core-hotspot ideas (post-processing only)', '',
      'Method and limits: README.md. HF team runs (8 apps x base/waffle, 3-level, 22 nm), r_convec 0.14. '
      'sp = own steady-state peak, tp = transient peak (hottest block over all records, transient from that steady state), '
      'sa = steady area mean, ta = transient area mean (mean over records). d = variant - same policy without the change (K); '
      'dB = variant - base policy without the change (WaFFLe + variant vs base). Negative = cooler. '
      'Mean / best = mean and most negative over the 8 apps.', '']

# ---- reference
L += ['## Reference (no change)', '',
      '| app | policy | sp C | sp block | sa C | tp C | tp block | ren - exu K (peak tile) | ren - hottest other core block K | core power W/core (mean) | max - min W | CV % |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
ref = {}
for a in APPS:
    for p in ['base', 'waffle']:
        r = S.load(a, p, 'base'); m = S.metrics(r); ref[(a, p)] = m
        tp = np.array(m['tile_power_w'])
        L.append(f"| {a} | {p} | {m['sp']:.2f} | {m['sblk']} | {m['sa']:.2f} | {m['tp']:.2f} | {m['tblk']} | "
                 f"{m.get('ren_minus_exu', float('nan')):.2f} | {m.get('ren_minus_next', float('nan')):.2f} | {tp.mean():.2f} | "
                 f"{tp.max() - tp.min():.2f} | {100 * tp.std() / tp.mean():.1f} |")
L += ['', 'Core power = 7 core blocks incl. private L2, dynamic + leakage, average over records at the steady state. '
      'ren - exu / ren - hottest other: steady state, on the tile with the hottest block (empty when it is not a core block).', '']

# ---- candidate 1
L += ['## Candidate 1: thread-to-tile mapping', '',
      'static = hottest thread (mean core dynamic) to the coolest tile (tile ranking under equal per-tile power); '
      'search = greedy + pairwise-swap local search on the linear steady model (best of 3 starts), then the full loop; '
      'win50 / win10 = search redone every 50 / 10 records (5M / 1M cycles) on that window\'s mean power, migration cost 0.', '',
      '### Summary', '',
      '| mapping | policy | d sp mean | d sp best | d tp mean | d tp best | d sa mean | d ta mean | dB sp mean | dB tp mean |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for tag in MAP:
    for p in ['base', 'waffle']:
        s = {k: stats(tag, p, k) for k in ['d_sp', 'd_tp', 'd_sa', 'd_ta', 'dB_sp', 'dB_tp']}
        L.append(f"| {tag[4:]} | {p} | {f2(s['d_sp'][0])} | {f2(s['d_sp'][1])} | {f2(s['d_tp'][0])} | {f2(s['d_tp'][1])} | "
                 f"{f2(s['d_sa'][0])} | {f2(s['d_ta'][0])} | {f2(s['dB_sp'][0])} | {f2(s['dB_tp'][0])} |")
for p in ['base', 'waffle']:
    L += ['', f'### Per app, {p}: d sp / d tp (K), steady peak block after', '',
          '| app | sp block before | ' + ' | '.join(x[4:] for x in MAP) + ' |', '| --- | --- | ' + ' | '.join('---' for _ in MAP) + ' |']
    for a in APPS:
        cells = []
        for tag in MAP:
            m = t.get((a, p, tag))
            cells.append(f"{f2(m['d_sp'])} / {f2(m['d_tp'])} ({m['sblk']})" if m else '')
        L.append(f"| {a} | {ref[(a, p)]['sblk']} | " + ' | '.join(cells) + ' |')
L += ['', 'Perms (thread i -> tile perm[i]) in `perms/`.', '']

# ---- candidate 2
L += ['## Candidate 2: less rename / exu dynamic power', '',
      'renX / exuX = dynamic power of core<t>_ren / core<t>_exu x (1 - X%) in every record; all = every tile; '
      'thr = tiles whose hottest core block in the own base steady state is >= that peak - 2 K (thr05: - 0.5 K).Leakage unchanged except through temperature. '
      'spread_* = the same watts per tile and record removed from all 7 core blocks in proportion to their dynamic power '
      '(a core-wide V/f cut with the same dynamic saving). saved W = mean dynamic power removed per chip.', '',
      '### Summary', '',
      '| variant | policy | saved W (mean) | d sp mean | d sp best | d tp mean | d tp best | d sa mean | d ta mean | dB sp mean | dB tp mean |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for tag in CUT:
    for p in ['base', 'waffle']:
        s = {k: stats(tag, p, k) for k in ['d_sp', 'd_tp', 'd_sa', 'd_ta', 'dB_sp', 'dB_tp', 'saved_w']}
        if not s['d_sp'][2]:
            continue
        L.append(f"| {tag} | {p} | {s['saved_w'][0]:.2f} | {f2(s['d_sp'][0])} | {f2(s['d_sp'][1])} | {f2(s['d_tp'][0])} | {f2(s['d_tp'][1])} | "
                 f"{f2(s['d_sa'][0])} | {f2(s['d_ta'][0])} | {f2(s['dB_sp'][0])} | {f2(s['dB_tp'][0])} |")
for p in ['base']:
    sel = ['ren10_all', 'ren25_all', 'ren50_all', 'ren50_thr', 'ren50_thr05', 'exu50_all', 'renexu50_all', 'spread_ren50_all']
    L += ['', f'### Per app, {p}: d sp / d tp (K), steady peak block after', '',
          '| app | sp block before | ' + ' | '.join(sel) + ' |', '| --- | --- | ' + ' | '.join('---' for _ in sel) + ' |']
    for a in APPS:
        cells = []
        for tag in sel:
            m = t.get((a, p, tag))
            cells.append(f"{f2(m['d_sp'])} / {f2(m['d_tp'])} ({m['sblk']})" if m else '')
        L.append(f"| {a} | {ref[(a, p)]['sblk']} | " + ' | '.join(cells) + ' |')

# thr tiles and core-wide V/f equivalent
L += ['', '### thr tiles and the core-wide V/f equivalent of ren50_all (base)', '',
      '| app | thr tiles (ren50_thr) | thr05 tiles | core dynamic W (chip) | ren50_all saved W | share of core dynamic | f at the same saving (MHz, V/f line) |',
      '| --- | --- | --- | --- | --- | --- | --- |']
for a in APPS:
    b = S.load(a, 'base', 'base'); r = S.load(a, 'base', 'ren50_all'); th = S.load(a, 'base', 'ren50_thr')
    th5 = S.load(a, 'base', 'ren50_thr05')
    if not r:
        continue
    core_dyn = sum(b['avg_dynamic_w'].values())
    share = r['saved_dyn_w'] / core_dyn
    # P2 V/f points (3000 MHz, 1.12 V) and (2250 MHz, 0.97 V): dynamic ratio 0.75 * (0.97/1.12)^2 = 0.563 at 2250.
    lo = 0.75 * (0.97 / 1.12) ** 2
    f = 3000 - 750 * share / (1 - lo)
    L.append(f"| {a} | {','.join(map(str, th['cut_tiles'])) if th else ''} | "
             f"{','.join(map(str, th5['cut_tiles'])) if th5 else 'none'} | {core_dyn:.2f} | {r['saved_dyn_w']:.2f} | "
             f"{100 * share:.1f} % | {f:.0f} |")
L += ['', 'f: linear between the two P2 operating points in dynamic power ratio, every core at that frequency (whole-chip '
      'saving = ren50_all saving). The spread_ren50_all row above is the temperature of that same saving spread over the core.', '']

# ---- IPC
L += ['## Rough IPC cost of narrower rename / issue (cmp_paper16c, paper configuration)', '',
      'HF team runs have no per-cycle histograms (power.txt.gz; stats.txt.gz not fetched). cmp_paper16c stats.txt.gz, all records and cores. '
      'gem5 O3 has no rename-per-cycle histogram: commit.numCommittedDist stands in for rename, numIssuedDist for issue. '
      'cyc>k = share of cycles above k; exc k = instructions above k in those cycles / all instructions (pessimistic first-order loss; '
      'buffers absorb part of it, so the real loss is between 0 and exc). Paper configuration FU pool is 2/1/1/1 (issue max 5-6 seen); '
      'the team configuration has a wider FU pool (4 IntAlu, 2 FP mult, 2 loads, 3 SIMD ...), so its issue numbers would be larger. Estimate only.', '',
      '| app | policy | commit/cycle | commit cyc>6 | commit exc 6 | commit cyc>4 | commit exc 4 | issue/cycle | issue max | issue exc 6 | issue exc 4 | fetch exc 6 | fetch exc 4 |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for a in APPS:
    for p in ['base', 'waffle']:
        f = D / 'ipc' / f'{a}_{p}.json'
        if not f.exists():
            continue
        o = json.load(open(f)); c, i, fe = o['commit.numCommittedDist'], o['numIssuedDist'], o['fetch.nisnDist']
        pc = lambda v: f'{100 * v:.1f} %'
        L.append(f"| {a} | {p} | {c['per_cycle_mean']:.2f} | {pc(c['cyc_gt6'])} | {pc(c['excess6'])} | {pc(c['cyc_gt4'])} | {pc(c['excess4'])} | "
                 f"{i['per_cycle_mean']:.2f} | {i['max']} | {pc(i['excess6'])} | {pc(i['excess4'])} | {pc(fe['excess6'])} | {pc(fe['excess4'])} |")
(D / 'table.md').write_text('\n'.join(L) + '\n')
json.dump({'|'.join(k): {kk: vv for kk, vv in v.items() if kk != 'tile_power_w'} for k, v in t.items()},
          open(D / 'summary.json', 'w'), indent=1)
print('\n'.join(L))
