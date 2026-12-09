"""chip_bound tables from summary_all.json (summ.py) + mem_share.json / idle.json / hot_tiles.json.
usage: make_table.py <dir with those json> <out dir>"""
import json, sys
from pathlib import Path
I, O = Path(sys.argv[1]), Path(sys.argv[2])
S = json.load(open(I / 'summary_all.json')); rows = S['rows']; runs = S['runs']
mem = json.load(open(I / 'mem_share.json')); idle = json.load(open(I / 'idle.json'))
hot = json.load(open(I / 'hot_tiles.json')) if (I / 'hot_tiles.json').exists() else {}
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
SH = {'blackscholes': 'bs', 'bodytrack': 'bt', 'canneal': 'cn', 'dedup': 'dd', 'fluidanimate': 'fa', 'freqmine': 'fm',
      'streamcluster': 'sc', 'swaptions': 'sw'}
KN = [('vf90', 'global V/f f-10% (1.06 V)'), ('vf80', 'global V/f f-20% (1.00 V)'), ('vf70', 'global V/f f-30% (0.94 V)'),
      ('hot1', 'hottest-1 tile f-20%'), ('hot2', 'hottest-2 tiles f-20%'), ('hot4', 'hottest-4 tiles f-20%'),
      ('cs_all', 'C-state, all idle, core only'), ('cs_all_l2', 'C-state, all idle, core + L2'),
      ('cs_res12', 'C-state, idle runs >= 400 us, core only'), ('cs_res12_l2', 'C-state, idle runs >= 400 us, core + L2'),
      ('noc25', 'NoC router + link -25%'), ('noc50', 'NoC router + link -50%'),
      ('lsu25', 'lsu dyn -25%'), ('lsu50', 'lsu dyn -50%'), ('mmu25', 'mmu dyn -25%'), ('mmu50', 'mmu dyn -50%')]
KN += [(t, t) for t in sorted({r['tag'] for r in rows if r['tag'].startswith('cmb')})]
R = {(r['app'], r['pol'], r['bl'], r['tag']): r for r in rows}
def f(x, n=2): return '' if x is None else f'{x:+.{n}f}'
def mean(xs): xs = [x for x in xs if x is not None]; return sum(xs) / len(xs) if xs else None
def get(a, pol, bl, t, k): r = R.get((a, pol, bl, t)); return r.get(k) if r else None
def agg(pol, bl, t, k):
    v = [get(a, pol, bl, t, k) for a in APPS]
    return mean(v), (min([x for x in v if x is not None]) if any(x is not None for x in v) else None), sum(x is not None for x in v)
top, J = [], {}
top.append('| knob | dpeak stock mean (min) K | dpeak corr mean (min) K | dW stock / corr | cost % lo-hi (mean) | K/% corr (lo / hi cost) | K/W chip corr | n |')
top.append('| --- | --- | --- | --- | --- | --- | --- | --- |')
for t, name in KN:
    ms, mn_s, n1 = agg('base', 'stock', t, 'd_steady_k'); mc, mn_c, n2 = agg('base', 'corr', t, 'd_steady_k')
    ws, _, _ = agg('base', 'stock', t, 'd_w'); wc, _, _ = agg('base', 'corr', t, 'd_w')
    lo, _, _ = agg('base', 'corr', t, 'cost_lo'); hi, _, _ = agg('base', 'corr', t, 'cost_hi')
    if n1 + n2 == 0:
        continue
    kpc = '' if not hi or mc is None else f'{mc / lo:.2f} / {mc / hi:.2f}' if lo and lo > 1e-3 else f'– / {mc / hi:.2f}'
    kw = mean([get(a, 'base', 'corr', t, 'd_steady_k') / get(a, 'base', 'corr', t, 'd_w') for a in APPS
               if get(a, 'base', 'corr', t, 'd_w')])
    cost = '' if hi is None else f'{lo:.1f}-{hi:.1f}'
    top.append(f'| {name} | {f(ms)} ({f(mn_s)}) | {f(mc)} ({f(mn_c)}) | {f(ws,1)} / {f(wc,1)} | {cost} | {kpc} | {f(kw,3)} | {n1}/{n2} |')
    J[t] = {'name': name, 'dpeak_stock_mean': ms, 'dpeak_stock_min': mn_s, 'dpeak_corr_mean': mc, 'dpeak_corr_min': mn_c,
            'dw_stock': ws, 'dw_corr': wc, 'cost_lo': lo, 'cost_hi': hi, 'k_per_w_corr': kw}
wl = ['| knob (waffle policy, stock) | dpeak mean (min) K | dW | per app dpeak |', '| --- | --- | --- | --- |']
for t, name in KN:
    m, mn, n = agg('waffle', 'stock', t, 'd_steady_k')
    if n:
        w, _, _ = agg('waffle', 'stock', t, 'd_w')
        wl.append(f'| {name} | {f(m)} ({f(mn)}) | {f(w,1)} | ' + ' '.join(f'{SH[a]} {f(get(a,"waffle","stock",t,"d_steady_k"))}' for a in APPS) + ' |')
        J[t + '|waffle'] = {'dpeak_mean': m, 'dpeak_min': mn, 'dw': w}
# base temperatures
bt = ['| app | stock peak K (block) | corr peak K (block) | waffle stock peak K | total W stock / corr | hottest tiles corr (K) |', '| --- | --- | --- | --- | --- | --- |']
for a in APPS:
    s, c, w = runs.get(f'{a}|base|stock|base'), runs.get(f'{a}|base|corr|base'), runs.get(f'{a}|waffle|stock|base')
    h = hot.get(f'{a}|corr', {})
    ht = ', '.join(f't{i} {k:.2f}' for i, k in zip(h.get('order', [])[:4], h.get('tile_k', [])[:4]))
    bt.append(f'| {a} | {s["steady_peak_k"]:.2f} ({s["steady_peak_block"]}) | {c["steady_peak_k"]:.2f} ({c["steady_peak_block"]}) | '
              f'{w["steady_peak_k"]:.2f} ({w["steady_peak_block"]}) | {s["total_w"]:.1f} / {c["total_w"]:.1f} | {ht} |')
# per app table
pa = ['| knob | bl | ' + ' | '.join(APPS) + ' |', '| --- | --- | ' + ' | '.join(['---'] * 8) + ' |']
for t, name in KN:
    for bl in ('stock', 'corr'):
        if any((a, 'base', bl, t) in R for a in APPS):
            pa.append(f'| {t} | {bl} | ' + ' | '.join(
                '' if (a, 'base', bl, t) not in R else f'{f(R[a,"base",bl,t]["d_steady_k"])} / {f(R[a,"base",bl,t]["d_w"],1)} W ({R[a,"base",bl,t]["block"].replace("core","c")})'
                for a in APPS) + ' |')
# cost table
ct = ['| app | mean L1 miss latency (cycles) | mem share MLP=1, critical core | vf90 / vf80 / vf70 cost lo-hi % | hot1 / hot2 / hot4 cost lo / slack % | idle mean % | hottest-core idle % (corr) | wake-ups to work all / res12 (worst core) | C6 cost % all / res12 |',
      '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for a in APPS:
    m = mem[a]; busy = m['busy_cycles']; crit = max(range(16), key=lambda i: busy[i])
    vf = ' / '.join(f'{get(a,"base","corr",t,"cost_lo"):.1f}-{get(a,"base","corr",t,"cost_hi"):.1f}' for t in ('vf90', 'vf80', 'vf70') if get(a,'base','corr',t,'cost_lo') is not None)
    hk = ' / '.join(f'{get(a,"base","corr",t,"cost_lo"):.1f} / {get(a,"base","corr",t,"cost_slack"):.1f}' for t in ('hot1', 'hot2', 'hot4') if get(a,'base','corr',t,'cost_lo') is not None)
    i_ = idle[a]; h = hot.get(f'{a}|corr', {}).get('order', [None])[0]
    ct.append(f'| {a} | {m["miss_lat_cycles"]:.0f} | {m["share_mem"][crit]:.3f} | {vf} | {hk} | {100*mean(i_["idle_share"]):.1f} | '
              f'{"" if h is None else f"{100*i_["idle_share"][h]:.1f} (t{h})"} | {max(i_["wakeups_all_work"])} / {max(i_["wakeups_res12_work"])} | '
              f'{f(get(a,"base","corr","cs_all","cost_hi"))} / {f(get(a,"base","corr","cs_res12","cost_hi"))} |')
(O / 'table_top.md').write_text('# Top: chip / core knobs, 8-app mean (base policy)\n\n' + '\n'.join(top) + '\n\n## WaFFLe policy (stock accounting)\n\n' + '\n'.join(wl) + '\n')
(O / 'table_base.md').write_text('# Baselines\n\n' + '\n'.join(bt) + '\n')
(O / 'table_apps.md').write_text('# Per app: d steady peak K / d total W (new hottest block)\n\n' + '\n'.join(pa) + '\n')
(O / 'table_cost.md').write_text('# Cost inputs per app (corrected baseline)\n\n' + '\n'.join(ct) + '\n')
json.dump(J, open(O / 'summary.json', 'w'), indent=1)
print('\n'.join(top)); print('\n'.join(wl))
