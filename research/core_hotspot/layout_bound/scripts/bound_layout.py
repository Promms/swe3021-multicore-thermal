"""layout_bound: bound_c6.py (c6_gating) + --layout (floorplan variant, layout.py) and --ways-map.

layout_bound options:
  --layout SPEC       layout spec (JSON file or string, see layout.py): rows, area scale / donor, block split,
                      tile mirror, tile order. Leakage tables and dynamic power stay per block (same circuit);
                      a split block's power is divided over its pieces by area and its temperature for leakage
                      is the area mean of the pieces. Without --layout the floorplan is the team's (identical).
  --ways-map F        WaFFLe runs: {"perm": [[bank for bank i's gated ways] per record]}: the gated-way count of
                      bank i is applied to bank perm[i] (same count per record, different banks).

c6_gating: bound_chip.py (chip_bound) + causal C6 gating, open / closed loop, common-start window.

c6_gating options:
  --gate-file f       gate/<app>_<pol>/<rule>.json (sleeps.py): per record and core the share of the record
                      the core is power-gated (leakage of its 7 blocks and P0, residual T.GATE_RESIDUAL),
                      entries and wake-ups; every entry adds E_FLUSH, every wake-up E_REFILL to core<i>_l2.
  --c1                the idle share that is not gated loses P0 (clock-gated hlt = C1; the team model
                      charges P0 to idle cores).  Needs --gate-file (rule 'none' = C1 only).
  --ref DIR           finished run whose converged record temperatures start the loop: pass 0 is then the
                      open-loop steady state (changed power, leakage at the reference temperatures).
  --start F --window N  after convergence: transient over the first N records from steady state F (the
                      base run's), leakage loop to the same rule -> win_*.
Everything below is bound_chip.py unchanged.

chip_bound: bound_exu.py (exu_bound) + chip / core level knobs (--vf-*, --cstate*, --noc-leak-cut).

chip_bound options (applied after every exu_bound / DCL / cut change):
  --vf-f F --vf-v V --vf-tiles t,..  core V/f point on tiles (default all 16): dynamic power of the
                      tile's core blocks except core<t>_l2 (Ruby clock) x F x (V/1.12)^2 (P0 and
                      events alike: dynamic ~ V^2 f); leakage of all its core blocks (core<t>_l2
                      included, as the team's leakage_low / leakage_fg tables) from a table at V,
                      interpolated per block and temperature in log-log between the team's McPAT
                      tables at 1.12 / 0.97 / 0.76 V (McPAT 22 nm: I_off ~ V^2, P_leak ~ V^3).
  --cstate MODE       idle core power gating. Per record and core the idle share s = idle_cycles /
                      total_cycles (McPAT input = 1 - numCycles/record cycles). MODE all: every idle
                      cycle gated; MODE res<N>: only records with s >= 0.99 that lie in a run of at
                      least N such consecutive records (residency filter; partly idle records kept on).
                      Gated share removes s x (leakage of the core blocks) and s x P0 (exu FU base,
                      the model's only per-cycle core term).
  --cstate-l2         also gate core<t>_l2 leakage.
  --noc-leak-cut X    router leakage x (1-X) (use with --cut-noc X for total router + link power).


Own-power steady state + transient with a per-record power change (upper-bound study).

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
exu_bound options (base policy only; per record and core, after the DCL correction, before --cut-*):
  --acct u=f,...      accounting correction of the baseline: exu event energy of unit u x f
                      (bus = cdb_alu/fpu/mul_accesses, fpu = fpu_accesses, ...; see UNIT_EV).
  --ucut u=x,...      remove x of exu sub-unit u's power (after --acct) on --cut-tiles:
                      event energy of UNIT_EV[u] + its McPAT FU base power (fpu, ialu, mul;
                      logic.cc:520,531,543, part of the model's constant P0 of core<i>_exu).
  --ucut-file f.json  {"records": {"<record>": {"<core>": {"<u>": x}}}}: per record and core
                      merged over --ucut (a unit listed in the file replaces --ucut's value
                      for that record and core; all other units keep --ucut).
  --cut-part u=x,...  core<t>_<u> dynamic x (1-x) on --cut-tiles (generalises --cut-ren/exu).
  --cut-noc x         NoC dynamic power (split over routers by crossbar activity) x (1-x).
Writes <work>/bound_<tag>.json.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-toolchain/p2check/c6_gating/repo'))   # this branch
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
# exu_bound
ap.add_argument('--acct', default=''); ap.add_argument('--ucut', default=''); ap.add_argument('--ucut-file', type=Path)
ap.add_argument('--cut-part', default=''); ap.add_argument('--cut-noc', type=float, default=0.0)
# chip_bound
ap.add_argument('--vf-f', type=float, default=1.0); ap.add_argument('--vf-v', type=float, default=None)
ap.add_argument('--vf-tiles', default=''); ap.add_argument('--cstate', default='')
ap.add_argument('--allow-fg-acct', action='store_true', help='--acct on a WaFFLe run: exu event energies taken at 1.12 V (approximate for FG-low time)')
ap.add_argument('--cstate-l2', action='store_true'); ap.add_argument('--noc-leak-cut', type=float, default=0.0)
# c6_gating
ap.add_argument('--layout'); ap.add_argument('--ways-map', type=Path)
ap.add_argument('--gate-file', type=Path); ap.add_argument('--c1', action='store_true')
ap.add_argument('--ref', type=Path); ap.add_argument('--start', type=Path); ap.add_argument('--window', type=int, default=1000)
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
area = {n: table['area_mm2'][n] for n in names}
smap = {}
if a.layout:
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import layout as LAY
    spec = LAY.load_spec(a.layout)
    blocks, smap, tile_a = LAY.floorplan(table['area_mm2'], spec)
    pieces = {b['name']: b['width_m'] * b['height_m'] * 1e6 for b in blocks}
    area = {n: (sum(pieces[m] for m, _ in smap[n]) if n in smap else pieces[n]) for n in names}
    flp_names = [b['name'] for b in blocks]
    T.require(sorted(flp_names) == sorted(sum(([m for m, _ in smap[n]] if n in smap else [n] for n in names), [])), 'layout names')
    _wp, _rt, _rs = T.write_ptrace, T.read_ttrace, T.read_temperatures
    def _expand(row):
        r = dict(zip(names, row)); out = {}
        for n in names:
            for m, s in (smap[n] if n in smap else [(n, 1.0)]):
                out[m] = r[n] * s
        return [out[m] for m in flp_names]
    def _collapse(t):
        return {n: (sum(t[m] * s for m, s in smap[n]) if n in smap else t[n]) for n in names}
    T.write_ptrace = lambda path, nm, rows: _wp(path, flp_names, [_expand(r) for r in rows])
    T.read_ttrace = lambda path, nm: [_collapse(t) for t in _rt(path, flp_names)]
    T.read_temperatures = lambda path, nm: _collapse(_rs(path, flp_names))
    print(json.dumps({'layout': spec, 'tile_mm2': sum(tile_a.values()), 'areas': tile_a}), flush=True)
atot = sum(area.values())
(LAY.write_flp if a.layout else T.write_flp)(work / 'chip.flp', blocks)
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
if a.ways_map:
    wm = json.load(open(a.ways_map))['perm']
    T.require(ways is not None and len(wm) == len(ways), 'ways-map needs a WaFFLe run, one perm per record')
    ways = [[sum(w[i] for i in range(N) if pm[i] == j) for j in range(N)] for w, pm in zip(ways, wm)]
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
# exu_bound: sub-unit accounting and cuts on core<i>_exu
UNIT_EV = {'iq': ['inst_window_reads', 'inst_window_writes', 'inst_window_wakeup_accesses',
                  'fp_inst_window_reads', 'fp_inst_window_writes', 'fp_inst_window_wakeup_accesses'],
           'rob': ['ROB_reads', 'ROB_writes'],
           'rf': ['int_regfile_reads', 'int_regfile_writes', 'float_regfile_reads', 'float_regfile_writes'],
           'ialu': ['ialu_accesses'], 'fpu': ['fpu_accesses'], 'mul': ['mul_accesses'],
           'bus': ['cdb_alu_accesses', 'cdb_fpu_accesses', 'cdb_mul_accesses']}
VDD, SCKT = 1.12, 1.1296   # McPAT 22 nm (debug build print, EXUDBG)
BASE_W = {u: w * VDD * VDD / 1.44 * SCKT for u, w in {'fpu': 89e-3 * 3, 'ialu': 89e-3, 'mul': 89e-3 * 2}.items()}
acct, ucut, cut_part = _kv(a.acct), _kv(a.ucut), _kv(a.cut_part)
T.require(set(acct) <= set(UNIT_EV) and set(ucut) <= set(UNIT_EV), 'unknown exu unit')
T.require(not fg or a.allow_fg_acct or not (acct or ucut or a.ucut_file), 'exu_bound options: base policy only (no FG-DVFS scaling)')
T.require(abs(sum(BASE_W.values()) - model['p0']['core0_exu']) < 1e-3, 'FU base != exu P0')
ufile = json.load(open(a.ucut_file)) if a.ucut_file else None
ctiles = [int(x) for x in a.cut_tiles.split(',')] if a.cut_tiles else list(range(N))
unit_j = {u: 0.0 for u in UNIT_EV}; unit_cut_j = 0.0; t_all = 0.0
EXU = 4
for d in dumps:
    st = T.read_stats(work / 'inputs' / f'dump{d}' / 'mcpat.xml')[1]
    t_rec = cycles_of(st) / model['cycles'] * model['seconds']; t_all += t_rec
    for i in range(N):
        c = f'system.core{i}'
        up = {}
        for u, evs in UNIT_EV.items():
            e = sum(model['energy'][f'core*/{n}'][EXU] * st[(c, n)] for n in evs) / t_rec
            f = acct.get(u, 1.0)
            dynamic[d][f'core{i}_exu'] -= (1 - f) * e
            up[u] = f * e + BASE_W.get(u, 0.0)
            unit_j[u] += up[u] * t_rec
        cu = dict(ucut) if i in ctiles else {}
        if ufile is not None:
            cu.update(ufile['records'].get(str(d), {}).get(str(i), {}))
        s = sum(x * up[u] for u, x in cu.items())
        dynamic[d][f'core{i}_exu'] -= s; unit_cut_j += s * t_rec
        T.require(dynamic[d][f'core{i}_exu'] > 0, 'negative exu')
    for u, x in cut_part.items():
        for i in ctiles:
            dynamic[d][f'core{i}_{u}'] *= 1 - x
    dynamic[d]['noc'] *= 1 - a.cut_noc
unit_w = {u: v / t_all / N for u, v in unit_j.items()}
print(json.dumps({'unit_w_per_core': unit_w, 'unit_cut_w_per_core': unit_cut_j / t_all / N}), flush=True)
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
# chip_bound: V/f point
V0 = T.POINTS[0][1]
vf_tiles = [int(x) for x in a.vf_tiles.split(',')] if a.vf_tiles else list(range(N))
vf_dyn = a.vf_f * ((a.vf_v or V0) / V0) ** 2
tables, levels = None, None
if a.vf_v is not None and abs(a.vf_v - V0) > 1e-9:
    import math, copy
    pts = [(V0, table), (T.POINTS[1][1], json.load(open(energy_work / 'leakage_low' / 'leakage.json'))),
           (T.FG_POINT[1], json.load(open(energy_work / 'leakage_fg' / 'leakage.json')))]
    T.require(pts[2][0] - 1e-9 <= a.vf_v <= V0, 'vf-v outside 0.76-1.12 V')
    lo = 0 if a.vf_v >= pts[1][0] else 1
    (va, ta), (vb, tb) = pts[lo], pts[lo + 1]
    w = math.log(a.vf_v / va) / math.log(vb / va)
    tv = copy.deepcopy(table)
    for b in tv['leakage_w']:
        if b.startswith('core'):
            tv['leakage_w'][b] = [x * (y / x) ** w for x, y in zip(ta['leakage_w'][b], tb['leakage_w'][b])]
    tables, levels = [table, tv], [1 if i in vf_tiles else 0 for i in range(N)]
    vf_leak_ratio = {b: tv['leakage_w'][b][5] / table['leakage_w'][b][5] for b in ('core0_exu', 'core0_l2', 'core0_lsu')}
    print(json.dumps({'vf_leak_ratio_350k': vf_leak_ratio, 'vf_dyn': vf_dyn}), flush=True)
if vf_dyn != 1.0:
    for d in dumps:
        for i in vf_tiles:
            for u in PARTS:
                if u != 'l2':
                    dynamic[d][f'core{i}_{u}'] *= vf_dyn
# chip_bound: C-state shares per record and core
gate = {d: [0.0] * N for d in dumps}
if a.cstate:
    for d in dumps:
        st = T.read_stats(work / 'inputs' / f'dump{d}' / 'mcpat.xml')[1]
        gate[d] = [min(max(st[(f'system.core{i}', 'idle_cycles')] / st[(f'system.core{i}', 'total_cycles')], 0.0), 1.0)
                   for i in range(N)]
    if a.cstate.startswith('res'):
        nmin = int(a.cstate[3:])
        for i in range(N):
            full = [gate[d][i] >= 0.99 for d in dumps]
            keep, j = [False] * len(dumps), 0
            while j < len(dumps):
                k = j
                while k < len(dumps) and full[k]:
                    k += 1
                if k - j >= nmin:
                    keep[j:k] = [True] * (k - j)
                j = max(k, j + 1)
            for j, d in enumerate(dumps):
                if not keep[j]:
                    gate[d][i] = 0.0
    else:
        T.require(a.cstate == 'all', 'cstate mode')
    p0 = model['p0']['core0_exu']
    for d in dumps:
        for i in range(N):
            dynamic[d][f'core{i}_exu'] -= gate[d][i] * p0 * (vf_dyn if i in vf_tiles else 1.0)
            dynamic[d][f'core{i}_exu'] = max(dynamic[d][f'core{i}_exu'], 0.0)
gated_share = sum(sum(g) for g in gate.values()) / len(dumps) / N
print(json.dumps({'cstate_gated_share': gated_share}), flush=True)
# c6_gating: causal C6 shares and transition energy
c6 = None
if a.gate_file:
    T.require(not a.cstate, '--gate-file and --cstate exclude each other')
    gf = json.load(open(a.gate_file)); T.require(len(gf['gate']) == len(dumps), 'gate records')
    e = model['energy']; LINES, HOPS, FLITS = 4096, 11 / 3, 5     # whole L2, mean routers on the path, flits per line
    noc_j = FLITS * HOPS * e['NoC*/total_accesses'][0]
    E_FLUSH = LINES * (sum(e['L2*/read_accesses']) + noc_j + e['L3*/write_accesses'][0])
    E_REFILL = LINES * (sum(e['L2*/write_accesses']) + noc_j + e['L3*/read_accesses'][0])
    print(json.dumps({'e_flush_j': E_FLUSH, 'e_refill_j': E_REFILL}), flush=True)
    c6, sw_w = {}, 0.0
    for j, d in enumerate(dumps):
        g = gf['gate'][j]; c6[d] = g
        T.gate_p0(model, dynamic[d], g, {f'core{i}': (vf_dyn if i in vf_tiles else 1.0, 1) for i in range(N)})
        for i in range(N):
            if a.c1:
                x = max(gf['idle'][j][i] - g[i], 0.0) * model['p0']['core0_exu'] * (vf_dyn if i in vf_tiles else 1.0)
                dynamic[d][f'core{i}_exu'] = max(dynamic[d][f'core{i}_exu'] - x, 0.0)
            s = (gf['entries'][j][i] * E_FLUSH + gf['wakes'][j][i] * E_REFILL) / interval_s
            dynamic[d][f'core{i}_l2'] += s; sw_w += s / len(dumps)
    print(json.dumps({'c6_gated_share': sum(map(sum, gf['gate'])) / len(dumps) / N, 'switch_w': sw_w}), flush=True)
recs = [changed(j, d) for j, d in enumerate(dumps)]
del dynamic


def power_of(j, d, t):
    dyn, shares, _ = recs[j]
    p = T.interval_power(dyn, routers[d], on[d], table, t, levels=levels, tables=tables,
                         fg=fg and (fg_table, shares), ways_off=ways and ways[d], gated=c6 and c6[d])
    for i, s in enumerate(gate[d]):
        if s:
            for u in PARTS:
                if u != 'l2' or a.cstate_l2:
                    b = f'core{i}_{u}'
                    p[b] = max(p[b] - s * (p[b] - dyn[b]), 0.0)   # model P0 of core_rest is -3e-8 W
    if a.noc_leak_cut:
        for i in range(N):
            b = f'router{i}'
            p[b] -= a.noc_leak_cut * T.leak_at(table, b, t[b])
    for i, share in enumerate(shares or []):
        p[f'core{i}_rest'] += share[4] * T.FG_SWITCH_J / interval_s
    return p


def amean(t): return sum(t[n] * area[n] for n in names) / atot


temps = [{n: 350.0 for n in names} for _ in dumps]
if a.ref:
    temps = T.read_ttrace(a.ref / 'intervals.ttrace', names); T.require(len(temps) == len(dumps), 'ref records')
ref_temps = temps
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
out = {'vf_f': a.vf_f, 'vf_v': a.vf_v, 'vf_tiles': vf_tiles, 'vf_dyn': vf_dyn, 'cstate': a.cstate,
       'cstate_l2': a.cstate_l2, 'cstate_gated_share': gated_share, 'noc_leak_cut': a.noc_leak_cut,
       'acct': acct, 'ucut': ucut, 'ucut_file': str(a.ucut_file) if a.ucut_file else None, 'cut_part': cut_part,
       'cut_noc': a.cut_noc, 'unit_w_per_core': unit_w, 'unit_cut_w_per_core': unit_cut_j / t_all / N,
       'run_dir': str(run_dir), 'dumps': [dumps[0], dumps[-1]], 'r_convec': a.rconv, 'tag': a.tag,
       'perm': a.perm, 'perm_file': str(a.perm_file) if a.perm_file else None, 'cut': cut, 'cut_tiles': cut_tiles,
       'spread': a.spread, 'dyn_f': dyn_f, 'leak_f': leak_f, 'area_f': area_f, 'converged': met is not None, 'passes': len(hist), 'history': hist,
       'saved_dyn_w': sum(r[2] for r in recs) / len(recs),
       'steady_k': steady, 'avg_power_w': dict(zip(names, average)), 'avg_dynamic_w': dyn_avg,
       'steady_peak_k': max(steady.values()), 'steady_peak_block': max(steady, key=steady.get), 'steady_amean_k': amean(steady),
       'tr_peak_k': max(max(t.values()) for t in temps),
       'tr_amean_mean_k': sum(amean(t) for t in temps) / len(temps),
       'tr_block_max_k': {n: max(t[n] for t in temps) for n in names},
       'tr_rec_peak_k': [max(t.values()) for t in temps]}
out['gate_file'] = str(a.gate_file) if a.gate_file else None; out['c1'] = a.c1
if a.ref:
    out['open_steady_peak_k'], out['open_in_w'] = hist[0]['steady_peak_k'], hist[0]['in_total_w']
if a.start and met is not None:
    W = min(a.window, len(dumps)); tw = ref_temps[:W] if a.ref else temps[:W]; wh = []
    T.require(a.start.exists(), 'no start state')
    for p in range(a.max_passes):
        rows = [power_of(j, dumps[j], tw[j]) for j in range(W)]
        T.write_ptrace(work / 'window.ptrace', names, [[r[n] for n in names] for r in rows])
        T.hotspot(work, 'window.ptrace', init=str(a.start.resolve()), ttrace='window.ttrace')
        new = T.read_ttrace(work / 'window.ttrace', names)
        ch = max(abs(x[n] - y[n]) for x, y in zip(new, tw) for n in names); tw = new
        pk = [max(t.values()) for t in tw]
        wh.append({'change_k': ch, 'mean_peak_k': sum(pk) / W, 'max_peak_k': max(pk), 'end_peak_k': pk[-1],
                   'mean_amean_k': sum(amean(t) for t in tw) / W})
        if ch < a.tol: break
    out['window'] = {'records': W, 'ms': W * interval_s * 1e3, 'converged': ch < a.tol, 'open': wh[0] if a.ref else None, 'closed': wh[-1]}
best = max(temps, key=lambda t: max(t.values()))
out['tr_peak_block'] = max(best, key=best.get)
out['layout'] = a.layout; out['ways_map'] = str(a.ways_map) if a.ways_map else None
if a.layout:
    raw = _rs(work / 'start.steady', flp_names); pk = max(raw, key=raw.get)
    out['steady_piece_peak_k'], out['steady_piece_peak_block'] = raw[pk], pk
    out['tile_mm2'] = sum(tile_a.values())
json.dump(out, open(work / f'bound_{a.tag}.json', 'w'))
print('CONVERGED' if met is not None else 'NOT CONVERGED', len(hist))
