"""width_static table.md / summary.json: renameWidth 6 and 4 vs the HF base runs (width 8).
Width 8 = HF base LP run (rconv_sweep staging) through the same loop (bound_hotspot work/<app>_base/base).
cycles = warm-up marker to end marker; insts = committed instructions of all 16 cores in all records
(kernel included); IPC = insts / cycles (chip). Power / temperatures: records 0..n-2, own steady state at r 0.14
(team approach A) and the transient from it; chip power at the converged temperatures; energy = chip power x
marker-to-marker time. model = per-event energy model as built (width 8); mcpatw = core ren dynamic scaled by the
McPAT decode_width ratio (mcpat_width/)."""
import gzip, json, re, sys
from pathlib import Path
import numpy as np
P = Path.home() / 'projects/swe3021-toolchain/p2check'
W = P / 'width_static'
APPS = ['swaptions', 'bodytrack', 'blackscholes', 'fluidanimate', 'freqmine']
C = 273.15
PARTS = ['l2', 'lsu', 'mmu', 'exu', 'ren', 'ifu', 'rest']


def run_facts(stage):
    e = {x['event']: x['sim_tick'] for x in json.load(open(stage / 'phases.json'))}
    cyc = (e['marker_end'] - e['warmup_end']) // 333
    cache = W / 'cache' / f'insts_{stage.parent.parent.name}_{stage.name}.json'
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
            'tp': r['tr_peak_k'] - C, 'tblk': r['tr_peak_block'], 'ta': r['tr_amean_mean_k'] - C}


rows = {}
for a in APPS:
    hf = P / 'rconv_sweep/stage' / f'{a}_base'
    cyc8, ins8 = run_facts(hf)
    t8 = thermal(P / 'bound_hotspot/work' / f'{a}_base/base/bound_base.json')
    rows[(a, 8, 'model')] = rows[(a, 8, 'mcpatw')] = dict(cyc=cyc8, ins=ins8, **t8)
    own = W / 'work' / f'{a}_w8' / 'model' / 'bound_model.json'
    if (W / 'work' / f'{a}_w8' / 'post_done').exists() and own.exists():
        # own width-8 run is the reference; the HF run is kept as an info row '8hf'
        rows[(a, '8hf', 'model')] = rows[(a, '8hf', 'mcpatw')] = rows[(a, 8, 'model')]
        cyc, ins = run_facts(W / 'stage' / f'{a}_w8')
        rows[(a, 8, 'model')] = rows[(a, 8, 'mcpatw')] = dict(cyc=cyc, ins=ins, **thermal(own))
    for k in [6, 4]:
        st = W / 'stage' / f'{a}_w{k}'
        if not (W / 'work' / f'{a}_w{k}' / 'post_done').exists():
            continue
        cyc, ins = run_facts(st)
        for tag in ['model', 'mcpatw']:
            f = W / 'work' / f'{a}_w{k}' / tag / f'bound_{tag}.json'
            if f.exists():
                rows[(a, k, tag)] = dict(cyc=cyc, ins=ins, **thermal(f))
for r in rows.values():
    r['ipc'] = r['ins'] / r['cyc']; r['energy_j'] = r['chip_w'] * r['cyc'] * 333e-12

L = ['# width_static: fixed renameWidth 6 / 4 on every core vs width 8 (HF base runs; fluidanimate also rerun here, identical)', '',
     'Method and limits: README.md. 3-level, 22 nm, LP=1 checkpoints and markers, base policy, r_convec 0.14. '
     'd = width k - width 8. model = per-event energy model as built (rename width enters only through event counts); '
     'mcpatw = core ren dynamic power also x McPAT decode_width ratio (6: 0.674, 4: 0.443).', '']
L += ['## Performance', '', '| app | width | cycles | d cycles % | insts (G) | d insts % | IPC (chip) | d IPC % |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
for a in APPS:
    b = rows[(a, 8, 'model')]
    for k in [8, '8hf', 6, 4]:
        r = rows.get((a, k, 'model'))
        if not r:
            continue
        L.append(f"| {a} | {k} | {r['cyc']:,} | {100 * (r['cyc'] / b['cyc'] - 1):+.2f} | {r['ins'] / 1e9:.4f} | "
                 f"{100 * (r['ins'] / b['ins'] - 1):+.3f} | {r['ipc']:.3f} | {100 * (r['ipc'] / b['ipc'] - 1):+.2f} |")
for tag in ['model', 'mcpatw']:
    L += ['', f'## Power and temperature ({tag})', '',
          '| app | width | chip W | d chip W | energy J | d energy % | ren W (16 cores) | d ren W | exu W | d exu W | ifu W | lsu W | other core W | llc W | router W | '
          'steady peak C | d K | peak block | area mean C | d K | transient peak C | d K | tr peak block | cycle % per K |',
          '| ' + ' | '.join(['---'] * 24) + ' |']
    for a in APPS:
        b = rows[(a, 8, tag)]
        for k in [8, '8hf', 6, 4]:
            r = rows.get((a, k, tag))
            if not r:
                continue
            w = r['by_w']; bw = b['by_w']
            other = sum(w.get(p, 0) for p in ['l2', 'mmu', 'rest'])
            dcyc = 100 * (r['cyc'] / b['cyc'] - 1); dsp = r['sp'] - b['sp']
            kper = f'{dcyc / -dsp:.2f}' if k != 8 and dsp < -0.05 else ''
            L.append(f"| {a} | {k} | {r['chip_w']:.2f} | {r['chip_w'] - b['chip_w']:+.2f} | {r['energy_j']:.3f} | "
                     f"{100 * (r['energy_j'] / b['energy_j'] - 1):+.2f} | {w['ren']:.2f} | {w['ren'] - bw['ren']:+.2f} | {w['exu']:.2f} | "
                     f"{w['exu'] - bw['exu']:+.2f} | {w['ifu']:.2f} | {w['lsu']:.2f} | {other:.2f} | {w['llc']:.2f} | {w['router']:.2f} | "
                     f"{r['sp']:.2f} | {dsp:+.2f} | {r['sblk']} | {r['sa']:.2f} | {r['sa'] - b['sa']:+.2f} | {r['tp']:.2f} | "
                     f"{r['tp'] - b['tp']:+.2f} | {r['tblk']} | {kper} |")
L += ['', 'cycle % per K: cycle increase (%) per 1 K of steady-peak decrease (empty when the peak falls by less than 0.05 K).', '']

# comparison
L += ['## Side by side (steady peak; fluidanimate rows from the team, bound from bound_hotspot)', '',
      '| case | cycles % | d steady peak K | cycle % per K |', '| --- | --- | --- | --- |',
      '| team fluidanimate bdl2 vs base | +0.01 | -1.0 | 0.01 |', '| team fluidanimate cb2l2d vs base | +7.72 | -2.4 | 3.22 |',
      '| bound: ren dynamic -50 %, all cores, 8-app mean (no IPC change modelled) | 0 (assumed) | -2.91 | 0 (assumed) |']
for k in [6, 4]:
    for tag in ['model', 'mcpatw']:
        dc, dt = [], []
        for a in APPS:
            r, b = rows.get((a, k, tag)), rows[(a, 8, tag)]
            if a == 'fluidanimate':
                continue      # schedule path changes with the width (README); reported on its own row
            if r:
                dc.append(100 * (r['cyc'] / b['cyc'] - 1)); dt.append(r['sp'] - b['sp'])
        if dc:
            L.append(f"| width {k} {tag}, mean of {len(dc)} apps (fluidanimate out) | {np.mean(dc):+.2f} | {np.mean(dt):+.2f} | "
                     f"{(np.mean(dc) / -np.mean(dt)) if np.mean(dt) < -0.05 else float('nan'):.2f} |")
    r, b = rows.get(('fluidanimate', k, 'mcpatw')), rows[('fluidanimate', 8, 'mcpatw')]
    if r:
        dc, dt = 100 * (r['cyc'] / b['cyc'] - 1), r['sp'] - b['sp']
        L.append(f"| width {k} mcpatw, fluidanimate (thread split changes with the width, not a rename cost) | {dc:+.2f} | {dt:+.2f} | {(dc / -dt) if dt < -0.05 else float('nan'):.2f} |")
(W / 'table.md').write_text('\n'.join(L) + '\n')
json.dump({f'{a}|w{k}|{t}': v for (a, k, t), v in rows.items()}, open(W / 'summary.json', 'w'), indent=1)
print('\n'.join(L))
