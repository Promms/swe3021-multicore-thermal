"""Collect exu_bound thermal runs into summary.json and table_*.md.
usage: summ.py <PC1 p2check/exu_bound> <repo exu_bound dir>
Baselines: base = corrected DCL (synergy_check dcl_base); acc = base + exu accounting correction
(bus x 0.5, FPU class weight, ROB factor); acclo = acc with bus x 0.175. Stock DCL numbers come from
synergy_check/summary_thermal.json (comparison only).
"""
import json, sys
from pathlib import Path

W, O = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
UNITS = ['fpu', 'bus', 'rob', 'ialu', 'mul', 'iq', 'rf']
UNAME = {'fpu': 'FPU', 'bus': 'result bus', 'rob': 'ROB', 'ialu': 'int ALU', 'mul': 'complex ALU', 'iq': 'IQ', 'rf': 'RF'}
BASE_W = {u: w * 1.12 * 1.12 / 1.44 * 1.1296 for u, w in {'fpu': 89e-3 * 3, 'ialu': 89e-3, 'mul': 89e-3 * 2}.items()}
syn = json.load(open(O.parent / 'synergy_check/summary_thermal.json'))
acct = {a: json.load(open(W / 'acct' / f'{a}.json')) for a in APPS}
robf = json.load(open(O / 'rob_factor.json'))
fpw = json.load(open(O / 'fpu_class_weight.json'))


def run(a, tag):
    f = W / 'work' / a / tag / f'bound_{tag}.json'
    if not f.exists():
        return None
    r = json.load(open(f))
    exu_dyn = sum(v for k, v in r['avg_dynamic_w'].items() if k.endswith('_exu')) / 16
    return {'sp': r['steady_peak_k'], 'blk': r['steady_peak_block'], 'tp': r['tr_peak_k'], 'tblk': r['tr_peak_block'],
            'conv': r['converged'], 'passes': r['passes'], 'unit_w': r['unit_w_per_core'], 'exu_dyn_w': exu_dyn,
            'cut_w': r['unit_cut_w_per_core'],
            'hot_exu_k': max(v for k, v in r['steady_k'].items() if k.endswith('_exu')),
            'hot_lsu_k': max(v for k, v in r['steady_k'].items() if k.endswith('_lsu')),
            'hot_router_k': max(v for k, v in r['steady_k'].items() if k.startswith('router')),
            'hot_ren_k': max(v for k, v in r['steady_k'].items() if k.endswith('_ren')),
            'hot_nonexu_k': max(v for k, v in r['steady_k'].items() if not k.endswith('_exu')),
            'hot_nonexu_blk': max((k for k in r['steady_k'] if not k.endswith('_exu')), key=r['steady_k'].get)}


S = {'runs': {}, 'delta': {}}
for a in APPS:
    for d in sorted((W / 'work' / a).iterdir()) if (W / 'work' / a).exists() else []:
        r = run(a, d.name)
        if r:
            S['runs'].setdefault(a, {})[d.name] = r
R = S['runs']
C = lambda k: round(k - 273.15, 2)
sh = lambda b: b.replace('core', 'c').replace('router', 'rt')


def dl(a, tag, ref):
    x, y = R.get(a, {}).get(tag), R.get(a, {}).get(ref)
    if not x or not y:
        return None
    return {'dsp': x['sp'] - y['sp'], 'dtp': x['tp'] - y['tp'], 'blk': x['blk'], 'tblk': x['tblk'], 'conv': x['conv']}


for a in APPS:
    for b, pre in (('base', ''), ('acc', 'acc_')):
        for u in UNITS:
            for x in (25, 50):
                S['delta'].setdefault(b, {}).setdefault(a, {})[f'{u}{x}'] = dl(a, f'{pre}{u}{x}', b)
        S['delta'][b][a]['fpgate'] = dl(a, f'{pre}fpgate', b)
        for k in ('lsu25', 'lsu50', 'noc25', 'noc50'):
            S['delta'][b][a][k] = dl(a, f'{pre}{k}', b)
    S['delta'].setdefault('acct', {})[a] = {'acc': dl(a, 'acc', 'base'), 'acclo': dl(a, 'acclo', 'base')}


def fmt(d, blk=True):
    if d is None:
        return 'n/a'
    s = f"{d['dsp']:+.2f}"
    if blk and not d['blk'].endswith('_exu'):
        s += f" ({sh(d['blk'])})"
    return s + ('' if d['conv'] else '*')


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float('nan')


md = []
# ---------- table_acct: baselines and unit shares
md.append('# exu accounting: baselines and sub-unit power\n')
md.append('base = corrected DCL (synergy_check dcl_base, reproduced exactly). acc = base + bus x 0.5, FPU per-access x class weight, '
          'ROB x rob factor. acclo = acc with bus x 0.175. sp = own steady peak (C), tp = transient peak (C). '
          'stock = stock McPAT DCL (bound_hotspot base), comparison only.\n')
md.append('| app | stock sp (blk) | base sp (blk) | base tp | acc sp (blk) | d acc K | acclo sp (blk) | d acclo K | FPU w | ROB f | conv |')
md.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
for a in APPS:
    st, b, c, l = syn['base'][a], R[a].get('base'), R[a].get('acc'), R[a].get('acclo')
    if not (b and c and l):
        md.append(f'| {a} | n/a |'); continue
    md.append(f"| {a} | {C(st['sp'])} ({sh(st['blk'])}) | {C(b['sp'])} ({sh(b['blk'])}) | {C(b['tp'])} | {C(c['sp'])} ({sh(c['blk'])}) | "
              f"{c['sp'] - b['sp']:+.2f} | {C(l['sp'])} ({sh(l['blk'])}) | {l['sp'] - b['sp']:+.2f} | {fpw[a]:.3f} | {robf[a]['factor']:.3f} | "
              f"{b['conv'] and c['conv'] and l['conv']} |")
md.append(f"| **mean** | | | | | **{mean([R[a]['acc']['sp'] - R[a]['base']['sp'] for a in APPS if 'acc' in R[a]]):+.2f}** | | "
          f"**{mean([R[a]['acclo']['sp'] - R[a]['base']['sp'] for a in APPS if 'acclo' in R[a]]):+.2f}** | | | |")
md.append('\nSub-unit power, W per core (chip mean over 16 cores and records 0..n-2; McPAT FU base power included in FPU, int ALU, '
          'complex ALU) and share of core exu dynamic power (%), base / acc.\n')
md.append('| app | exu W base / acc | ' + ' | '.join(f'{UNAME[u]} W' for u in UNITS) + ' | ' + ' | '.join(f'{UNAME[u]} %' for u in UNITS) + ' |')
md.append('| --- | --- |' + ' --- |' * (2 * len(UNITS)))
for a in APPS:
    b, c = R[a].get('base'), R[a].get('acc')
    if not (b and c):
        continue
    md.append(f"| {a} | {b['exu_dyn_w']:.3f} / {c['exu_dyn_w']:.3f} | " +
              ' | '.join(f"{b['unit_w'][u]:.3f} / {c['unit_w'][u]:.3f}" for u in UNITS) + ' | ' +
              ' | '.join(f"{100 * b['unit_w'][u] / b['exu_dyn_w']:.1f} / {100 * c['unit_w'][u] / c['exu_dyn_w']:.1f}" for u in UNITS) + ' |')
(O / 'table_acct.md').write_text('\n'.join(md) + '\n')

# ---------- table_cut: per-unit cuts
md = ['# Sub-unit cuts on all 16 tiles (base policy)\n',
      'd = steady peak change (K) against the baseline of the same accounting. Unit power = its event energy + its McPAT FU '
      'base power (FPU, int ALU, complex ALU). ( ) = new hottest block when it is not an exu block. * = not converged.\n']
for b, title in (('base', 'base (corrected DCL, McPAT exu accounting as is)'), ('acc', 'acc (corrected DCL + exu accounting correction)')):
    md.append(f'## {title}\n')
    md.append('| app | base blk | ' + ' | '.join(f'{UNAME[u]} 25 / 50' for u in UNITS) + ' |')
    md.append('| --- | --- |' + ' --- |' * len(UNITS))
    for a in APPS:
        dd = S['delta'][b][a]
        md.append(f"| {a} | {sh(R[a][b]['blk']) if b in R[a] else 'n/a'} | " +
                  ' | '.join(f"{fmt(dd[u + '25'])} / {fmt(dd[u + '50'])}" for u in UNITS) + ' |')
    md.append('| **mean** | | ' + ' | '.join(
        f"**{mean([S['delta'][b][a][u + '25']['dsp'] for a in APPS if S['delta'][b][a][u + '25']]):+.2f} / "
        f"{mean([S['delta'][b][a][u + '50']['dsp'] for a in APPS if S['delta'][b][a][u + '50']]):+.2f}**" for u in UNITS) + ' |')
    md.append('')
    md.append('Transient peak change (K), 50 % cut:\n')
    md.append('| app | ' + ' | '.join(UNAME[u] for u in UNITS) + ' |')
    md.append('| --- |' + ' --- |' * len(UNITS))
    for a in APPS:
        dd = S['delta'][b][a]
        md.append(f'| {a} | ' + ' | '.join(f"{dd[u + '50']['dtp']:+.2f}" if dd[u + '50'] else 'n/a' for u in UNITS) + ' |')
    md.append('')
(O / 'table_cut.md').write_text('\n'.join(md) + '\n')

# ---------- dominant sub-unit per app
md = ['# Dominant exu sub-unit per app\n',
      'Ranked by steady-peak change at a 50 % cut (most negative first). fp/issued = FP+SIMD non-memory share of issued '
      'micro-ops (gem5 issuedInstType). headroom = hottest exu block - hottest non-exu block (named) in the baseline (K); '
      'a negative headroom means an exu cut cannot lower the chip peak until that block is also handled.\n',
      '| app | fp/issued | base: 1st (d50) | 2nd | 3rd | headroom base K | acc: 1st (d50) | 2nd | 3rd | headroom acc K |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
S['dominant'] = {}
for a in APPS:
    c = acct[a]['issued_classes']
    fp = sum(v for k, v in c.items() if k.startswith(('Float', 'Simd', 'Bf16')) and 'Mem' not in k) / sum(c.values())
    row = [a, f'{fp:.3f}']
    for b in ('base', 'acc'):
        dd = S['delta'][b][a]
        rk = sorted((u for u in UNITS if dd[u + '50']), key=lambda u: dd[u + '50']['dsp'])
        S['dominant'].setdefault(b, {})[a] = [(u, dd[u + '50']['dsp']) for u in rk]
        row += [f"{UNAME[u]} ({dd[u + '50']['dsp']:+.2f})" for u in rk[:3]]
        r = R[a].get(b)
        row.append(f"{r['hot_exu_k'] - r['hot_nonexu_k']:+.2f} ({sh(r['hot_nonexu_blk'])})" if r else 'n/a')
    md.append('| ' + ' | '.join(row) + ' |')
(O / 'table_dominant.md').write_text('\n'.join(md) + '\n')

# ---------- lsu / router apps
md = ['# lsu / router hotspot apps\n', 'freqmine (lsu hotspot after corrected DCL) and canneal (router hotspot). lsu = core<t>_lsu dynamic x (1-x) on all 16 tiles; '
      'router = NoC dynamic x (1-x) (all routers). d = steady / transient peak change (K).\n',
      '| app | baseline | baseline sp C (blk) | lsu 25 | lsu 50 | router 25 | router 50 |', '| --- | --- | --- | --- | --- | --- | --- |']
for a in ('freqmine', 'canneal'):
    for b in ('base', 'acc'):
        dd = S['delta'][b][a]; r = R[a].get(b)
        cell = lambda d: 'n/a' if d is None else f"{d['dsp']:+.2f} / {d['dtp']:+.2f} ({sh(d['blk'])})"
        md.append(f"| {a} | {b} | {C(r['sp'])} ({sh(r['blk'])}) | " + ' | '.join(cell(dd[k]) for k in ('lsu25', 'lsu50', 'noc25', 'noc50')) + ' |')
(O / 'table_lsu_router.md').write_text('\n'.join(md) + '\n')

# ---------- technique estimates (interpolated on the per-unit cuts)
TAG = {'cdb_alu_accesses': 1.51955e-11 / 1.01743e-10, 'cdb_mul_accesses': 1.62595e-11 / 1.11320e-10, 'cdb_fpu_accesses': 2.19328e-11 / 1.30366e-10}


def interp(a, b, u, f):
    d25, d50 = S['delta'][b][a][u + '25'], S['delta'][b][a][u + '50']
    if not d25 or not d50:
        return None
    y25, y50 = d25['dsp'], d50['dsp']
    return y25 * f / 0.25 if f <= 0.25 else y25 + (y50 - y25) * (f - 0.25) / 0.25


def frac(a, b):
    """Technique -> (unit, fraction of that unit's power in baseline b) per app."""
    g, T = acct[a]['groups_j'], acct[a]['time_s']
    gw = lambda k: g.get('core*/' + k, 0.0) / T / 16
    uw = R[a][b]['unit_w']
    ev = {u: uw[u] - BASE_W.get(u, 0.0) for u in UNITS}
    iq_w = gw('inst_window_wakeup_accesses') + gw('fp_inst_window_wakeup_accesses')
    rf_r = gw('int_regfile_reads') + gw('float_regfile_reads')
    bus_all = sum(gw(k) for k in TAG)
    tag = sum(gw(k) * t for k, t in TAG.items()) / bus_all if bus_all else 0
    return {
        'narrow_width_alu': ('ialu', 0.5 * ev['ialu'] / uw['ialu']),
        'bus_tag_consumer_only': ('bus', tag * 1.0),
        'bus_significance_compression': ('bus', 0.35 * (1 - tag)),
        'bus_segmented_half': ('bus', 0.5),
        'rob_retention_latches': ('rob', 0.25),
        'iq_wakeup_gating': ('iq', 0.9 * iq_w / uw['iq']),
        'rf_bypass_read_skip_50': ('rf', 0.5 * rf_r / uw['rf']),
    }


S['tech'] = {}
for b in ('base', 'acc'):
    for a in APPS:
        if b not in R[a]:
            continue
        for t, (u, f) in frac(a, b).items():
            S['tech'].setdefault(b, {}).setdefault(t, {})[a] = {'unit': u, 'frac': f, 'dsp': interp(a, b, u, f)}
        fg = S['delta'][b][a]['fpgate']
        S['tech'][b].setdefault('fpu_fp_inactive_gating', {})[a] = {'unit': 'fpu', 'frac': None, 'dsp': fg['dsp'] if fg else None}
md = ['# Technique estimates from the per-unit cuts\n',
      'dsp = steady-peak change (K) interpolated linearly through (0, 0), (25 %, d25), (50 %, d50) of the unit cut (table_cut.md); '
      'frac = cut share of that unit power (mean over apps). FPU gating is a direct run (record x core with <= 0.001 FP ops/cycle '
      'gated: FPU event + base power removed).\n',
      '| technique | unit | frac base | mean d base | min d base (app) | frac acc | mean d acc | min d acc (app) |',
      '| --- | --- | --- | --- | --- | --- | --- | --- |']
for t in S['tech'].get('base', {}):
    row = [t]
    for b in ('base', 'acc'):
        v = S['tech'].get(b, {}).get(t, {})
        xs = {a: x['dsp'] for a, x in v.items() if x['dsp'] is not None}
        fr = [x['frac'] for x in v.values() if x['frac'] is not None]
        if b == 'base':
            row.append(UNAME[next(iter(v.values()))['unit']])
        mn = min(xs, key=xs.get) if xs else None
        row += [f'{mean(fr):.3f}' if fr else '-', f'{mean(list(xs.values())):+.2f}' if xs else 'n/a',
                f'{xs[mn]:+.2f} ({mn})' if mn else 'n/a']
    md.append('| ' + ' | '.join(row) + ' |')
md.append('\nPer app (d steady peak K, acc baseline):\n')
md.append('| technique | ' + ' | '.join(APPS) + ' |')
md.append('| --- |' + ' --- |' * len(APPS))
for t, v in S['tech'].get('acc', {}).items():
    md.append(f'| {t} | ' + ' | '.join(f"{v[a]['dsp']:+.2f}" if a in v and v[a]['dsp'] is not None else 'n/a' for a in APPS) + ' |')
md.append('\nPer app (d steady peak K, base baseline):\n')
md.append('| technique | ' + ' | '.join(APPS) + ' |')
md.append('| --- |' + ' --- |' * len(APPS))
for t, v in S['tech'].get('base', {}).items():
    md.append(f'| {t} | ' + ' | '.join(f"{v[a]['dsp']:+.2f}" if a in v and v[a]['dsp'] is not None else 'n/a' for a in APPS) + ' |')
S['combo'] = {}
md.append('\nCombinations (direct runs, jobs_combo.txt): combo1 = FP-inactive FPU gating + narrow-width int ALU; combo2 = combo1 + '
          'result-bus significance compression. sum = sum of the single-technique estimates above. d steady peak K (new hottest block if not exu).\n')
md.append('| app | base combo1 | base sum1 | base combo2 | base sum2 | acc combo1 | acc sum1 | acc combo2 | acc sum2 |')
md.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
for a in APPS:
    row = [a]
    for b, pre in (('base', ''), ('acc', 'acc_')):
        T = S['tech'].get(b, {})
        s1 = sum(T[t][a]['dsp'] for t in ('fpu_fp_inactive_gating', 'narrow_width_alu')) if a in T.get('narrow_width_alu', {}) else None
        s2 = s1 + T['bus_significance_compression'][a]['dsp'] if s1 is not None else None
        c1, c2 = dl(a, f'{pre}combo1', b), dl(a, f'{pre}combo2', b)
        S['combo'].setdefault(b, {})[a] = {'combo1': c1, 'sum1': s1, 'combo2': c2, 'sum2': s2}
        row += [fmt(c1), f'{s1:+.2f}' if s1 is not None else 'n/a', fmt(c2), f'{s2:+.2f}' if s2 is not None else 'n/a']
    md.append('| ' + ' | '.join(row) + ' |')
row = ['**mean**']
for b in ('base', 'acc'):
    v = S['combo'].get(b, {})
    for k in ('combo1', 'sum1', 'combo2', 'sum2'):
        xs = [(x[k]['dsp'] if isinstance(x[k], dict) else x[k]) for x in v.values() if x[k] is not None]
        row.append(f'**{mean(xs):+.2f}**' if xs else 'n/a')
md.append('| ' + ' | '.join(row) + ' |')
(O / 'table_tech.md').write_text('\n'.join(md) + '\n')

S['inputs'] = {'fpu_class_weight': fpw, 'rob_factor': {a: v['factor'] for a, v in robf.items()}, 'base_w_per_core': BASE_W,
               'fp_inactive_share_0.001': {a: acct[a]['fp_inactive_share']['0.001'] for a in APPS}}
n = sum(len(v) for v in R.values()); nc = sum(1 for v in R.values() for r in v.values() if r['conv'])
S['n_runs'], S['n_converged'] = n, nc
json.dump(S, open(O / 'summary.json', 'w'), indent=1)
print('runs', n, 'converged', nc)
