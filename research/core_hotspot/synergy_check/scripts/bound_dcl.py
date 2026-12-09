"""Own-power steady state + transient with a per-record power change (upper-bound study).

Same loop as p2check/rconv_sweep/scripts/sweep.py (= p2_thermal.run: power at the
current record temperatures -> HotSpot steady at the average power -> transient
over the records from that steady -> new record temperatures; start 350 K,
0.02 K rule), stopped at the pass where the rule is met (no tail). Changes are
applied to the per-record DYNAMIC power before leakage is added at the block
temperature (interval_power), so leakage follows the moved / reduced power
through the temperature only.

Changes (any combination):
  --perm a,b,...      thread on core i runs on tile perm[i] for every record:
                      the 7 core<i>_* dynamic powers (and the WaFFLe FG-DVFS
                      share of core i, which sets its FG leakage mix and switch
                      energy) move to tile perm[i]. LLC banks, routers, mc stay.
  --perm-file f.json  {"perms": [perm per record, in --dumps order]} (dynamic
                      remapping; migration cost 0).
  --cut-ren X / --cut-exu X   dynamic power of core<t>_ren / core<t>_exu x (1-X)
                      on tiles --cut-tiles (default all 16). Tiles are physical
                      positions (after --perm).
  --spread            instead of cutting ren/exu, remove the same watts from the
                      tile's 7 core blocks in proportion to their dynamic power
                      (= a core-wide V/f scale with the same dynamic saving).
  --dyn u=f,...       (width_power) core<t>_<u> dynamic power x f on every tile, after --cut-*.
  --leak u=f,...      (width_power) leakage table of core<t>_<u> x f (all temperatures, every tile).
  --area u=f,...      (width_power) area of core<t>_<u> x f; the freed area goes to core<t>_rest
                      (tile size and the other blocks unchanged; rest leakage unchanged).
Writes <work>/bound_<tag>.json.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_thermal as T
from problem2.p2_mcpat import dump_range
from problem2.p2_energy import cycles_of

ap = argparse.ArgumentParser()
ap.add_argument('run_dir'); ap.add_argument('work', type=Path)
ap.add_argument('--dumps', required=True); ap.add_argument('--energy', type=Path, required=True)
ap.add_argument('--rconv', type=float, required=True); ap.add_argument('--tag', required=True)
ap.add_argument('--max-passes', type=int, default=40); ap.add_argument('--tol', type=float, default=0.02)
ap.add_argument('--perm'); ap.add_argument('--perm-file', type=Path)
ap.add_argument('--cut-ren', type=float, default=0.0); ap.add_argument('--cut-exu', type=float, default=0.0)
ap.add_argument('--cut-tiles'); ap.add_argument('--spread', action='store_true')
ap.add_argument('--stop-k', type=float, default=1000.0)
ap.add_argument('--dyn', default=''); ap.add_argument('--leak', default=''); ap.add_argument('--area', default='')
# synergy_check: corrected DCL (see synergy_check/README.md)
ap.add_argument('--dcl-es', type=float, default=None, help='stock McPAT DCL energy per RAT read (J)')
ap.add_argument('--dcl-cpi', type=float, default=10.5, help='corrected comparisons per renamed instruction, 3(W-1)/2')
ap.add_argument('--dcl-rint', type=float, default=1.0, help='int comparator energy at corrected width / at 40 bit')
ap.add_argument('--dcl-rfp', type=float, default=1.0, help='fp comparator energy at corrected width / at 40 bit')
a = ap.parse_args()
dumps, work, energy_work, run_dir = dump_range(a.dumps), a.work, a.energy, a.run_dir
work.mkdir(parents=True, exist_ok=True)
N, PARTS = T.BANKS, T.PARTS
model = json.load(open(energy_work / 'model.json'))
table = json.load(open(energy_work / 'leakage' / 'leakage.json'))
# moving a thread's power between tiles assumes every tile has the same leakage table
T.require(all(table['leakage_w'][f'core{i}_{u}'] == table['leakage_w'][f'core0_{u}'] for i in range(N) for u in PARTS),
          'core leakage tables differ between tiles')
def _kv(x): return {k: float(v) for k, v in (p.split('=') for p in x.split(',') if p)}
dyn_f, leak_f, area_f = _kv(a.dyn), _kv(a.leak), _kv(a.area)
for u, f in leak_f.items():
    for i in range(N):
        table['leakage_w'][f'core{i}_{u}'] = [w * f for w in table['leakage_w'][f'core{i}_{u}']]
for u, f in area_f.items():
    for i in range(N):
        old_a = table['area_mm2'][f'core{i}_{u}']
        table['area_mm2'][f'core{i}_{u}'] = old_a * f
        table['area_mm2'][f'core{i}_rest'] += old_a * (1 - f)
blocks = T.floorplan(table['area_mm2']); names = [b['name'] for b in blocks]
area = {n: table['area_mm2'][n] for n in names}; atot = sum(area.values())
T.write_flp(work / 'chip.flp', blocks)
norms = {d: json.load(open(work / 'inputs' / f'dump{d}' / 'normalized.json')) for d in dumps}
interval_s = norms[dumps[0]]['seconds']
T.require(len({round(norms[d]['seconds'], 15) for d in dumps}) == 1, 'Intervals differ in length')
T.thermal_config(work, interval_s, json.load(open(T.PROJECT / 'configs/power_thermal_p2.json'))['ambient_kelvin'])
cfg = (work / 'thermal.config').read_text()
cfg, n = re.subn(r'(?m)^(\s*-r_convec\s+)\S+', rf'\g<1>{a.rconv}', cfg); T.require(n == 1, 'r_convec')
(work / 'thermal.config').write_text(cfg)
path = Path(run_dir) / 'waffle.json'
waffle = json.load(open(path)) if path.exists() else {}
fg, ways = waffle.get('fg'), waffle.get('ways_off')
fg_table = json.load(open(energy_work / 'leakage_fg' / 'leakage.json')) if fg else None
dynamic, dcl_log = {}, {'stock_j': 0.0, 'corr_j': 0.0, 'ren_j': 0.0}
for d in dumps:
    st = T.read_stats(work / 'inputs' / f'dump{d}' / 'mcpat.xml')[1]
    dynamic[d] = T.predict(model, st, T.fg_scale(fg[d]) if fg else None)
    if a.dcl_es is None:
        continue
    # synergy_check: replace McPAT's DCL energy (168 comparators of 40 bit on every RAT read,
    # core.cc 2603) by cpi comparisons per decoded instruction at the corrected width.
    t_rec = cycles_of(st) / model['cycles'] * model['seconds']
    for i in range(N):
        c = f'system.core{i}'
        ri, rf = st[(c, 'rename_reads')], st[(c, 'fp_rename_reads')]
        insts = st[(c, 'total_instructions')]
        stock = a.dcl_es * (ri + rf)
        mix = (ri * a.dcl_rint + rf * a.dcl_rfp) / (ri + rf) if ri + rf else a.dcl_rint
        corr = a.dcl_es / 168.0 * a.dcl_cpi * insts * mix
        dcl_log['stock_j'] += stock; dcl_log['corr_j'] += corr; dcl_log['ren_j'] += dynamic[d][f'core{i}_ren'] * t_rec
        dynamic[d][f'core{i}_ren'] -= (stock - corr) / t_rec
        T.require(dynamic[d][f'core{i}_ren'] > 0, 'negative ren after DCL correction')
if a.dcl_es is not None:
    print(json.dumps({'dcl': dcl_log, 'stock_share_of_ren': dcl_log['stock_j'] / dcl_log['ren_j']}), flush=True)
routers = {d: [r['crossbar_activity'] for r in norms[d]['routers']] for d in dumps}
on = T.bank_states(run_dir, dumps)

ident = list(range(N))
if a.perm_file:
    perms = json.load(open(a.perm_file))['perms']; T.require(len(perms) == len(dumps), 'perm-file length')
elif a.perm:
    perms = [[int(x) for x in a.perm.split(',')]] * len(dumps)
else:
    perms = [ident] * len(dumps)
for p in perms:
    T.require(sorted(p) == ident, 'not a permutation')
cut_tiles = [int(x) for x in a.cut_tiles.split(',')] if a.cut_tiles else ident
cut = {'ren': a.cut_ren, 'exu': a.cut_exu}


def changed(j, d):
    """Dynamic power and FG shares of record j after the mapping and the cut."""
    dyn, perm = dict(dynamic[d]), perms[j]
    shares = [None] * N if fg else None
    for i in range(N):
        for u in PARTS:
            dyn[f'core{perm[i]}_{u}'] = dynamic[d][f'core{i}_{u}']
        if fg:
            shares[perm[i]] = fg[d][i]
    saved = 0.0
    for t in cut_tiles:
        s = sum(x * dyn[f'core{t}_{u}'] for u, x in cut.items() if x)
        saved += s
        if not s:
            continue
        if a.spread:
            tot = sum(dyn[f'core{t}_{u}'] for u in PARTS)
            for u in PARTS:
                dyn[f'core{t}_{u}'] *= 1 - s / tot
        else:
            for u, x in cut.items():
                dyn[f'core{t}_{u}'] *= 1 - x
    return dyn, shares, saved


for d in dumps:
    for u, f in dyn_f.items():
        for i in range(N):
            dynamic[d][f'core{i}_{u}'] *= f
recs = [changed(j, d) for j, d in enumerate(dumps)]
del dynamic


def power_of(j, d, t):
    dyn, shares, _ = recs[j]
    p = T.interval_power(dyn, routers[d], on[d], table, t, fg=fg and (fg_table, shares), ways_off=ways and ways[d])
    for i, share in enumerate(shares or []):
        p[f'core{i}_rest'] += share[4] * T.FG_SWITCH_J / interval_s
    return p


def amean(t): return sum(t[n] * area[n] for n in names) / atot


temps = [{n: 350.0 for n in names} for _ in dumps]
hist, met = [], None
for p in range(a.max_passes):
    rows = [power_of(j, d, t) for j, (d, t) in enumerate(zip(dumps, temps))]
    average = [sum(r[n] for r in rows) / len(rows) for n in names]
    T.write_ptrace(work / 'average.ptrace', names, [average])
    T.hotspot(work, 'average.ptrace', steady='start.steady')
    steady = T.read_temperatures(work / 'start.steady', names)
    T.write_ptrace(work / 'intervals.ptrace', names, [[r[n] for n in names] for r in rows])
    T.hotspot(work, 'intervals.ptrace', init='start.steady', ttrace='intervals.ttrace')
    new = T.read_ttrace(work / 'intervals.ttrace', names)
    ch = max(abs(x[n] - y[n]) for x, y in zip(new, temps) for n in names)
    rec = {'pass': p, 'max_change_k': ch, 'in_total_w': sum(average), 'steady_peak_k': max(steady.values()),
           'steady_peak_block': max(steady, key=steady.get), 'steady_amean_k': amean(steady)}
    hist.append(rec); print(json.dumps(rec), flush=True)
    temps = new
    if rec['steady_peak_k'] > a.stop_k or ch < a.tol:
        met = p if ch < a.tol else None
        break
dyn_avg = {n: sum(r[0].get(n, 0.0) for r in recs) / len(recs) for n in names if n.startswith('core')}
out = {'run_dir': str(run_dir), 'dumps': [dumps[0], dumps[-1]], 'r_convec': a.rconv, 'tag': a.tag,
       'perm': a.perm, 'perm_file': str(a.perm_file) if a.perm_file else None, 'cut': cut, 'cut_tiles': cut_tiles,
       'spread': a.spread, 'dyn_f': dyn_f, 'leak_f': leak_f, 'area_f': area_f, 'converged': met is not None, 'passes': len(hist), 'history': hist,
       'saved_dyn_w': sum(r[2] for r in recs) / len(recs),
       'steady_k': steady, 'avg_power_w': dict(zip(names, average)), 'avg_dynamic_w': dyn_avg,
       'steady_peak_k': max(steady.values()), 'steady_peak_block': max(steady, key=steady.get), 'steady_amean_k': amean(steady),
       'tr_peak_k': max(max(t.values()) for t in temps),
       'tr_amean_mean_k': sum(amean(t) for t in temps) / len(temps),
       'tr_block_max_k': {n: max(t[n] for t in temps) for n in names},
       'tr_rec_peak_k': [max(t.values()) for t in temps]}
best = max(temps, key=lambda t: max(t.values()))
out['tr_peak_block'] = max(best, key=best.get)
json.dump(out, open(work / f'bound_{a.tag}.json', 'w'))
print('CONVERGED' if met is not None else 'NOT CONVERGED', len(hist))
