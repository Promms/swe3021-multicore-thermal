"""Thermal summaries for items 1 and 4 -> summary_thermal.json, table_dcl.md, table_grid.md.
usage: summ.py <p2check dir> <out dir>
"""
import json, sys
from pathlib import Path

P = Path(sys.argv[1]); O = Path(sys.argv[2])
W = P / 'synergy_check/work'
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
W4 = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine', 'fluidanimate']
W4M = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine']          # width_power mean set (fluidanimate out)
RS, ES = (0, 10, 20, 30, 40), (0, 5, 10, 15, 20)


def ld(p):
    p = Path(p)
    if not p.exists():
        return None
    d = json.load(open(p))
    return {'sp': d['steady_peak_k'], 'blk': d['steady_peak_block'], 'tp': d['tr_peak_k'], 'tblk': d['tr_peak_block'],
            'sa': d['steady_amean_k'], 'conv': d['converged'], 'passes': d['passes'], 'w': d['history'][-1]['in_total_w'],
            'ren_k': max(v for k, v in d['steady_k'].items() if k.endswith('_ren')),
            'exu_k': max(v for k, v in d['steady_k'].items() if k.endswith('_exu')),
            'ren_dyn': sum(v for k, v in d['avg_dynamic_w'].items() if k.endswith('_ren')),
            'exu_dyn': sum(v for k, v in d['avg_dynamic_w'].items() if k.endswith('_exu'))}


base = {a: ld(P / f'bound_hotspot/work/{a}_base/base/bound_base.json') for a in APPS}
dcl = {a: ld(W / a / 'dcl_base/bound_dcl_base.json') for a in APPS}
grid = {(r, e): {a: (base[a] if r == e == 0 else ld(W / a / f'r{r}e{e}/bound_r{r}e{e}.json')) for a in APPS} for r in RS for e in ES}
gdcl = {(r, e): {a: (dcl[a] if r == e == 0 else ld(W / a / f'dcl_r{r}e{e}/bound_dcl_r{r}e{e}.json')) for a in APPS}
        for r in (0, 20, 40) for e in (0, 10, 20)}
w4 = {a: {'stock_model': ld(W / f'{a}_w4/stockw4_model/bound_stockw4_model.json'),
          'stock_gate': ld(P / f'width_power/work/{a}_w4/gate/bound_gate.json'),
          'stock_mcpR': ld(P / f'width_power/work/{a}_w4/mcpR/bound_mcpR.json'),
          'dcl_gate': ld(W / f'{a}_w4/dclw4_gate/bound_dclw4_gate.json'),
          'dcl_mcpR': ld(W / f'{a}_w4/dclw4_mcpR/bound_dclw4_mcpR.json')} for a in W4}
C = lambda k: k - 273.15


def kind(b):
    return b.split('_')[-1] if b.startswith('core') else ''.join(c for c in b if not c.isdigit())


S = {'base': base, 'dcl_base': dcl, 'grid': {f'r{r}e{e}': v for (r, e), v in grid.items()},
     'grid_dcl': {f'r{r}e{e}': v for (r, e), v in gdcl.items()}, 'w4': w4}
json.dump(S, open(O / 'summary_thermal.json', 'w'), indent=1)

# ---- table_dcl.md ----
L = ['# Item 1: stock vs corrected DCL (base policy, r_convec 0.14, own steady state)', '',
     'stock = bound_hotspot base run (McPAT DCL as is). corrected = bound_dcl.py: per record and core, ren dynamic minus '
     'E_DCL x (int + fp RAT reads) plus 10.5 comparisons per decoded instruction at 4 bit (int) / 5 bit (fp). '
     'd = corrected - stock (K). ren-exu = hottest ren block - hottest exu block on the chip (K).', '',
     '| app | ren dyn W chip stock / corr | sp stock C (block) | sp corr C (block) | d sp K | tp stock C | tp corr C (block) | d tp K | ren-exu stock K | ren-exu corr K | conv |',
     '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
ds, dt, n = [], [], 0
for a in APPS:
    b, c = base[a], dcl[a]
    if not (b and c):
        L.append(f'| {a} | missing | | | | | | | | | |'); continue
    ds.append(c['sp'] - b['sp']); dt.append(c['tp'] - b['tp'])
    L.append(f"| {a} | {b['ren_dyn']:.2f} / {c['ren_dyn']:.2f} | {C(b['sp']):.2f} ({b['blk']}) | {C(c['sp']):.2f} ({c['blk']}) | {c['sp'] - b['sp']:+.2f} | "
             f"{C(b['tp']):.2f} | {C(c['tp']):.2f} ({c['tblk']}) | {c['tp'] - b['tp']:+.2f} | {b['ren_k'] - b['exu_k']:+.2f} | {c['ren_k'] - c['exu_k']:+.2f} | {c['conv']} |")
if ds:
    L.append(f'| **mean ({len(ds)})** | | | | **{sum(ds) / len(ds):+.2f}** | | | **{sum(dt) / len(dt):+.2f}** | | | |')
L += ['', '## Static rename width 4 under stock vs corrected DCL', '',
      'd = width 4 - width 8 steady peak (K), each against its own width-8 reference (stock: bound_hotspot base; corrected: dcl_base). '
      'width 4 runs = width_static gem5 runs (events and run length of a 4-wide rename). model = energy model as built (no per-event '
      'change); gate = only the comparators of a 4-group switch (stock: ren x 0.464, width_power; corrected: 4.5 comparisons per '
      'instruction); mcpR = rename unit designed 4-wide (stock: ren x 0.418; corrected: non-DCL ren x 0.855 + 4.5 comparisons).', '',
      '| app | stock model | stock gate | stock mcpR | corr gate | corr mcpR | corr gate block |', '| --- | --- | --- | --- | --- | --- | --- |']
agg = {k: [] for k in ('stock_model', 'stock_gate', 'stock_mcpR', 'dcl_gate', 'dcl_mcpR')}
for a in W4:
    row, ref = [], {'stock': base[a], 'dcl': dcl[a]}
    for k in agg:
        x, r0 = w4[a][k], ref[k.split('_')[0]]
        v = x['sp'] - r0['sp'] if x and r0 else None
        if v is not None and a in W4M:
            agg[k].append(v)
        row.append(f'{v:+.2f}' if v is not None else 'n/a')
    blk = w4[a]['dcl_gate']['blk'] if w4[a]['dcl_gate'] else ''
    L.append(f'| {a} | ' + ' | '.join(row) + f' | {blk} |')
L.append('| **mean 4 apps (fluidanimate out)** | ' + ' | '.join(f'**{sum(v) / len(v):+.2f}**' if v else 'n/a' for v in agg.values()) + ' | |')
open(O / 'table_dcl.md', 'w').write('\n'.join(L) + '\n')


# ---- table_grid.md ----
def cell(g, key):
    vals = [g[a] for a in APPS if g[a]]
    return vals


G = ['# Item 4: ren x exu dynamic cut grid (base policy, all 16 tiles, bound.py)', '',
     'Cell = mean over the 8 apps of d steady peak (K) vs the same baseline without cut; in brackets the number of apps whose '
     'hottest block is a ren / exu / other block. Cut = core<t>_ren / core<t>_exu dynamic power x (1 - X) in every record and tile.', '']
for name, g, ref, rs, es in [('stock McPAT DCL', grid, base, RS, ES), ('corrected DCL baseline', gdcl, dcl, (0, 20, 40), (0, 10, 20))]:
    G += [f'## {name}: d steady peak K, mean 8 apps [ren/exu/other hottest]', '', '| ren cut \\ exu cut | ' + ' | '.join(f'{e} %' for e in es) + ' |',
          '| --- | ' + ' | '.join('---' for _ in es) + ' |']
    for r in rs:
        row = []
        for e in es:
            cells = g[(r, e)]
            ok = [a for a in APPS if cells[a] and ref[a]]
            if len(ok) < len(APPS):
                row.append(f'({len(ok)}/8)'); continue
            d = sum(cells[a]['sp'] - ref[a]['sp'] for a in ok) / len(ok)
            kinds = [kind(cells[a]['blk']) for a in ok]
            row.append(f"{d:+.2f} [{kinds.count('ren')}/{kinds.count('exu')}/{len(kinds) - kinds.count('ren') - kinds.count('exu')}]")
        G.append(f'| {r} % | ' + ' | '.join(row) + ' |')
    G += ['', f'### {name}: d transient peak K, mean 8 apps', '', '| ren cut \\ exu cut | ' + ' | '.join(f'{e} %' for e in es) + ' |',
          '| --- | ' + ' | '.join('---' for _ in es) + ' |']
    for r in rs:
        row = []
        for e in es:
            cells = g[(r, e)]; ok = [a for a in APPS if cells[a] and ref[a]]
            row.append(f"{sum(cells[a]['tp'] - ref[a]['tp'] for a in ok) / len(ok):+.2f}" if len(ok) == len(APPS) else f'({len(ok)}/8)')
        G.append(f'| {r} % | ' + ' | '.join(row) + ' |')
    G.append('')
G += ['## Per app, stock grid: d steady peak K (hottest block after)', '']
for a in APPS:
    G += [f'### {a} (base {C(base[a]["sp"]):.2f} C, {base[a]["blk"]})', '', '| ren \\ exu | ' + ' | '.join(f'{e} %' for e in ES) + ' |',
          '| --- | ' + ' | '.join('---' for _ in ES) + ' |']
    for r in RS:
        G.append(f'| {r} % | ' + ' | '.join((f"{grid[(r, e)][a]['sp'] - base[a]['sp']:+.2f} ({grid[(r, e)][a]['blk']})" if grid[(r, e)][a] else 'n/a') for e in ES) + ' |')
    G.append('')
open(O / 'table_grid.md', 'w').write('\n'.join(G) + '\n')
print('\n'.join(L)); print('\n'.join(G[:40]))
