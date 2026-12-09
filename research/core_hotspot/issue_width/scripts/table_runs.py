"""issue_width table_runs.md / summary_runs.json: gem5 runs I4 (issueWidth 4) and RI4 (renameWidth 4 + issueWidth 4)
vs width 8 (HF base LP runs) and R4 (width_static renameWidth 4).
cycles = warm-up marker to end marker; insts = committed instructions of all 16 cores (kernel incl.); IPC = insts / cycles.
Power / temperature: records 0..n-2, own steady state at r_convec 0.14 + transient from it (bound2.py loop);
chip power at the converged temperatures; energy = chip power x marker-to-marker time.
Power cases (ratio applied to every record, all 16 cores):
  model : per-event model as built (width only through event counts / run length)
  cons  : conservative gating: ren dyn x 0.610 if renameWidth 4 (physical DCL count), exu x 1
  gate  : comparator gating (McPAT DCL accounting): ren dyn x 0.464 if renameWidth 4, exu x 1
  mcpR  : McPAT redesigned narrow core, dynamic: ren x 0.418 if renameWidth 4, exu x 0.800 if issueWidth 4
  full  : mcpR + leakage (ren 0.918, exu 0.884) + area (ren 0.526, exu 0.685)
For I4 cons = gate = model (issue: gating keeps the 8-port array energy)."""
import gzip, json, re
from pathlib import Path
import numpy as np
P = Path.home() / 'projects/swe3021-toolchain/p2check'
W = P / 'issue_width'
APPS = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine']
CASES = ['model', 'cons', 'gate', 'mcpR', 'full']
CFG = ['8', 'R4', 'I4', 'RI4']
C = 273.15


def run_facts(stage, key):
    e = {x['event']: x['sim_tick'] for x in json.load(open(stage / 'phases.json'))}
    cyc = (e['marker_end'] - e['warmup_end']) // 333
    cache = W / 'cache' / f'insts_{key}.json'
    cache.parent.mkdir(exist_ok=True)
    if cache.exists():
        ins = json.load(open(cache))['insts']
    else:
        pat = re.compile(r'^board\.processor\.cores\d+\.core\.commitStats0\.numInsts\s+(\S+)')
        ins = 0.0
        with gzip.open(stage / 'power.txt.gz', 'rt') as f:
            for line in f:
                m = pat.match(line)
                if m:
                    ins += float(m.group(1))
        json.dump({'insts': ins}, open(cache, 'w'))
    return cyc, ins


def thermal(f):
    r = json.load(open(f))
    ap = r['avg_power_w']
    kind = lambda n: n.split('_')[1] if n.startswith('core') else re.sub(r'\d+', '', n)
    by = {}
    for n, v in ap.items():
        by[kind(n)] = by.get(kind(n), 0) + v
    return {'conv': r['converged'], 'chip_w': sum(ap.values()), 'by_w': by,
            'sp': r['steady_peak_k'] - C, 'sblk': r['steady_peak_block'], 'sa': r['steady_amean_k'] - C,
            'tp': r['tr_peak_k'] - C, 'tblk': r['tr_peak_block']}


def src(a, cfg, case):
    """(stage dir, cache key, bound json) or None."""
    if cfg == '8':
        return P / 'rconv_sweep/stage' / f'{a}_base', f'{a}_w8hf', P / 'bound_hotspot/work' / f'{a}_base/base/bound_base.json'
    if cfg == 'R4':
        st = P / 'width_static/stage' / f'{a}_w4'
        if case == 'model':
            return st, f'{a}_R4', P / 'width_static/work' / f'{a}_w4/model/bound_model.json'
        tag = {'cons': 'gphys'}.get(case, case)
        return st, f'{a}_R4', P / 'width_power/work' / f'{a}_w4/{tag}/bound_{tag}.json'
    if not (W / 'work' / f'{a}_{cfg}' / 'post_done').exists():
        return None
    tag = 'model' if (cfg == 'I4' and case in ('cons', 'gate')) else case
    return W / 'stage' / f'{a}_{cfg}', f'{a}_{cfg}', W / 'work' / f'{a}_{cfg}/{tag}/bound_{tag}.json'


rows = {}
for a in APPS:
    for cfg in CFG:
        for case in CASES:
            s = src(a, cfg, case)
            if s is None or not s[2].exists():
                continue
            cyc, ins = run_facts(s[0], s[1])
            r = dict(cyc=cyc, ins=ins, **thermal(s[2]))
            r['ipc'] = ins / cyc; r['energy_j'] = r['chip_w'] * cyc * 333e-12
            rows[(a, cfg, case)] = r


def d(a, cfg, case, ref='8'):
    r, b = rows.get((a, cfg, case)), rows.get((a, ref, case if ref != '8' else 'model'))
    if r is None or b is None:
        return None
    return dict(cyc=100 * (r['cyc'] / b['cyc'] - 1), ins=100 * (r['ins'] / b['ins'] - 1), ipc=100 * (r['ipc'] / b['ipc'] - 1),
                w=r['chip_w'] - b['chip_w'], e=100 * (r['energy_j'] / b['energy_j'] - 1),
                ren=r['by_w']['ren'] - b['by_w']['ren'], exu=r['by_w']['exu'] - b['by_w']['exu'],
                ifu=r['by_w']['ifu'] - b['by_w']['ifu'], lsu=r['by_w']['lsu'] - b['by_w']['lsu'],
                sp=r['sp'] - b['sp'], sa=r['sa'] - b['sa'], tp=r['tp'] - b['tp'])


f2 = lambda x: f'{x:+.2f}'
per_k = lambda dc, dt: f'{dc / -dt:.2f}' if dt < -0.05 else ''
L = ['# issue_width gem5 runs: issueWidth 4 (I4) and renameWidth 4 + issueWidth 4 (RI4) vs width 8 and rename 4 (R4)', '',
     'Method: README.md (section B3). 3-level, 22 nm, LP=1 checkpoints and markers, base policy, r_convec 0.14, own steady state '
     '(team approach) + transient from it, records 0..n-2. 8 = HF base LP runs, R4 = width_static renameWidth 4 runs. '
     'd = vs width 8. Means: 4 apps (fluidanimate out).', '',
     'Power cases (all 16 cores, every record): model = per-event model as built; cons = conservative gating '
     '(ren dyn x 0.610 when rename 4, exu x 1); gate = comparator gating, McPAT DCL accounting (ren x 0.464, exu x 1); '
     'mcpR = McPAT narrow design, dynamic (ren x 0.418 when rename 4, exu x 0.800 when issue 4); full = mcpR + leakage '
     '(ren 0.918, exu 0.884) + area (ren 0.526, exu 0.685). For I4 cons = gate = model.', '']

# performance
L += ['## Performance', '', '| app | config | cycles | d cycles % | insts (G) | d insts % | IPC (chip) | d IPC % |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
for a in APPS:
    for cfg in CFG:
        r, x = rows.get((a, cfg, 'model')), d(a, cfg, 'model')
        if r:
            L.append(f"| {a} | {cfg} | {r['cyc']:,} | {x['cyc']:+.2f} | {r['ins'] / 1e9:.4f} | {x['ins']:+.3f} | {r['ipc']:.3f} | {x['ipc']:+.2f} |")
for cfg in CFG[1:]:
    xs = [d(a, cfg, 'model') for a in APPS]
    xs = [x for x in xs if x]
    if xs:
        L.append(f"| **mean {len(xs)}** | {cfg} | | {np.mean([x['cyc'] for x in xs]):+.2f} | | | | {np.mean([x['ipc'] for x in xs]):+.2f} |")

# mean summary per case
L += ['', '## Mean of 4 apps per power case', '',
      '| config | case | d cycles % | d IPC % | d chip W | d energy % | d ren W | d exu W | d ifu W | d lsu W | d steady peak K (min / max app) | d area mean K | d transient peak K | cycle % per K |',
      '| ' + ' | '.join(['---'] * 14) + ' |']
summ = {}
for case in CASES:
    for cfg in CFG[1:]:
        xs = [d(a, cfg, case) for a in APPS]
        xs = [x for x in xs if x]
        if not xs:
            continue
        m = {k: float(np.mean([x[k] for x in xs])) for k in xs[0]}
        m['n'] = len(xs); m['sp_min'] = min(x['sp'] for x in xs); m['sp_max'] = max(x['sp'] for x in xs)
        summ[f'{cfg}|{case}'] = m
        L.append(f"| {cfg} | {case} | {m['cyc']:+.2f} | {m['ipc']:+.2f} | {m['w']:+.2f} | {m['e']:+.2f} | {m['ren']:+.2f} | {m['exu']:+.2f} | "
                 f"{m['ifu']:+.2f} | {m['lsu']:+.2f} | {m['sp']:+.2f} ({m['sp_min']:+.2f} / {m['sp_max']:+.2f}) | {m['sa']:+.2f} | {m['tp']:+.2f} | "
                 f"{per_k(m['cyc'], m['sp'])} |" + ('' if m['n'] == 4 else f' ({m["n"]} apps)'))

# per app
for case in CASES:
    L += ['', f'## Per app, case {case}', '',
          '| app | config | chip W | d chip W | energy J | d energy % | ren W (16 cores) | d ren W | exu W | d exu W | ifu W | d ifu W | lsu W | d lsu W | '
          'steady peak C | d K | peak block | area mean C | d K | transient peak C | d K | tr peak block | cycle % per K |',
          '| ' + ' | '.join(['---'] * 23) + ' |']
    for a in APPS:
        for cfg in CFG:
            r = rows.get((a, cfg, case if cfg != '8' else 'model'))
            if not r:
                continue
            x = d(a, cfg, case); w = r['by_w']
            L.append(f"| {a} | {cfg} | {r['chip_w']:.2f} | {x['w']:+.2f} | {r['energy_j']:.3f} | {x['e']:+.2f} | {w['ren']:.2f} | {x['ren']:+.2f} | "
                     f"{w['exu']:.2f} | {x['exu']:+.2f} | {w['ifu']:.2f} | {x['ifu']:+.2f} | {w['lsu']:.2f} | {x['lsu']:+.2f} | "
                     f"{r['sp']:.2f} | {x['sp']:+.2f} | {r['sblk']} | {r['sa']:.2f} | {x['sa']:+.2f} | {r['tp']:.2f} | {x['tp']:+.2f} | {r['tblk']} | "
                     f"{per_k(x['cyc'], x['sp']) if cfg != '8' else ''} |")

# issue increment: RI4 vs R4
L += ['', '## Issue increment on top of rename 4 (RI4 vs R4, same power case)', '',
      '| app | case | d cycles % | d IPC % | d chip W | d energy % | d exu W | d steady peak K | d transient peak K | cycle % per K |',
      '| ' + ' | '.join(['---'] * 10) + ' |']
for case in CASES:
    xs = []
    for a in APPS:
        x = d(a, 'RI4', case, ref='R4')
        if x:
            xs.append(x)
            L.append(f"| {a} | {case} | {x['cyc']:+.2f} | {x['ipc']:+.2f} | {x['w']:+.2f} | {x['e']:+.2f} | {x['exu']:+.2f} | {x['sp']:+.2f} | {x['tp']:+.2f} | {per_k(x['cyc'], x['sp'])} |")
    if xs:
        m = {k: float(np.mean([x[k] for x in xs])) for k in xs[0]}
        summ[f'RI4-R4|{case}'] = m
        L.append(f"| **mean {len(xs)}** | {case} | {m['cyc']:+.2f} | {m['ipc']:+.2f} | {m['w']:+.2f} | {m['e']:+.2f} | {m['exu']:+.2f} | {m['sp']:+.2f} | {m['tp']:+.2f} | {per_k(m['cyc'], m['sp'])} |")

# side by side
L += ['', '## Cost per K (steady peak, 4-app means) next to the team result', '',
      '| case | cycles % | d steady peak K | cycle % per K |', '| --- | --- | --- | --- |',
      '| team (Seungha) fluidanimate cb2l2d vs base | +7.72 | -2.4 | 3.22 |',
      '| bound (issue_width/bound): issue 4 McPAT, no cycle change | 0 (assumed) | -2.08 ... -2.27 (8 apps) | |',
      '| bound: rename+issue 4 McPAT, no cycle change | 0 (assumed) | -4.15 ... -5.25 (8 apps) | |']
for cfg in CFG[1:]:
    for case in CASES:
        m = summ.get(f'{cfg}|{case}')
        if m and not (cfg == 'I4' and case in ('cons', 'gate')):
            L.append(f"| {cfg} {case} | {m['cyc']:+.2f} | {m['sp']:+.2f} | {per_k(m['cyc'], m['sp'])} |")
L += ['', 'cycle % per K: cycle increase (%) per 1 K of steady-peak decrease (empty when the peak falls by less than 0.05 K).', '']
(W / 'table_runs.md').write_text('\n'.join(L) + '\n')
json.dump({'rows': {f'{a}|{c}|{t}': v for (a, c, t), v in rows.items()}, 'means': summ}, open(W / 'summary_runs.json', 'w'), indent=1)
print('\n'.join(L))
