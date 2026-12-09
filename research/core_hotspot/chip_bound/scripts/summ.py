"""chip_bound summary: per (app, policy, baseline, tag) peak / power, deltas vs that baseline's base,
wall-time cost estimates, table_*.md and summary.json.

usage: summ.py <chip_bound dir on PC1> <out dir>
"""
import json, sys
from pathlib import Path
D, OUT = Path(sys.argv[1]), Path(sys.argv[2])
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
RECORD_US = 100000 / 3.0e3          # one record = 100k board cycles at 3 GHz = 33.3 us
C6_EXIT_US, C6_RES_US = 133, 400    # Linux intel_idle hsw_cstates C6 (exit latency, target residency)
runs = {}
for f in sorted(D.glob('work/*/*/*/bound_*.json')):
    j = json.load(open(f))
    ap, bl, tag = f.parts[-4], f.parts[-3], f.parts[-2]
    a, pol = ap.rsplit('_', 1)
    h = j['history'][-1]
    runs[(a, pol, bl, tag)] = {
        'converged': j['converged'], 'passes': j['passes'], 'steady_peak_k': j['steady_peak_k'],
        'steady_peak_block': j['steady_peak_block'], 'tr_peak_k': j['tr_peak_k'], 'tr_peak_block': j['tr_peak_block'],
        'steady_amean_k': j['steady_amean_k'], 'total_w': h['in_total_w'], 'cstate_gated_share': j.get('cstate_gated_share'),
        'vf_tiles': j.get('vf_tiles'), 'vf_f': j.get('vf_f'),
        'core_block_k': {k: v for k, v in j['steady_k'].items() if k.startswith('core')},
        'router_max_k': max(v for k, v in j['steady_k'].items() if k.startswith('router')),
        'avg_power_w': j['avg_power_w']}
mem = json.load(open(D / 'mem_share.json'))
idle = json.load(open(D / 'idle.json'))


def stretch(a, core, r, m=None):
    """busy-time stretch of a core at clock ratio r; m = memory share (None: MLP=1 estimate)."""
    if m is None:
        m = mem[a]['share_mem'][core] if 'share_mem' in mem[a] else 0.0
    return (1 - m) / r + m


def vf_cost(a, tiles, r):
    """(lo, hi, slack) wall-time cost %. hi: all core-bound (m=0); lo: MLP=1 memory share;
    both assume the slowest slowed core sets wall time (barrier). slack: wall time =
    max over cores of busy x stretch, against max busy (idle slack absorbs part)."""
    busy = mem[a]['busy_cycles']
    hi = 100 * (1 / r - 1)
    lo = 100 * (max(stretch(a, i, r) for i in tiles) - 1)
    slack = 100 * (max(busy[i] * (stretch(a, i, r) if i in tiles else 1) for i in range(16)) / max(busy) - 1)
    return lo, hi, slack


def cstate_cost(a, mode):
    """C6 exit latency x wake-ups that lead to work (idle run then a record with idle < 50 %) / run
    time, worst core, % (record-level count: a lower bound on wake-ups; an upper bound on the
    critical-path share, as it assumes each such wake-up delays wall time)."""
    w = idle[a]['wakeups_res12_work' if mode.startswith('cs_res12') else 'wakeups_all_work']
    n = idle[a]['records']
    return 100 * max(w) * C6_EXIT_US / (n * RECORD_US)


RM = json.load(open(D / 'R.json')); RI = {n: i for i, n in enumerate(RM['names'])}


def decomp(b, r):
    """steady dT at the baseline's peak block = sum_j R[pk][j] dP_j (HotSpot is linear in P; the
    leakage loop is inside dP): own block / other blocks of the same tile / everything else."""
    pk = b['steady_peak_block']; t = pk.split('_')[0][4:] if pk.startswith('core') else pk.lstrip('routerlc')
    row = RM['R'][RI[pk]]; out = {'own': 0.0, 'tile': 0.0, 'rest': 0.0}
    for n, j in RI.items():
        dp = r['avg_power_w'][n] - b['avg_power_w'][n]
        same = n.startswith(f'core{t}_') or n in (f'llc{t}', f'router{t}')
        out['own' if n == pk else 'tile' if same else 'rest'] += row[j] * dp
    return out


rows = []
for (a, pol, bl, tag), r in sorted(runs.items()):
    b = runs.get((a, pol, bl, 'base'))
    if not b or tag == 'base':
        continue
    row = {'app': a, 'pol': pol, 'bl': bl, 'tag': tag, 'd_steady_k': r['steady_peak_k'] - b['steady_peak_k'],
           'd_tr_k': r['tr_peak_k'] - b['tr_peak_k'], 'd_w': r['total_w'] - b['total_w'],
           'block': r['steady_peak_block'], 'base_block': b['steady_peak_block'], 'converged': r['converged'],
           'd_at_base_block_k': r['core_block_k'].get(b['steady_peak_block'], r['router_max_k'] if 'router' in b['steady_peak_block'] else None)
           and (r['core_block_k'].get(b['steady_peak_block']) or 0) - (b['core_block_k'].get(b['steady_peak_block']) or 0),
           'decomp': decomp(b, r)}
    if tag.startswith('vf') or tag.startswith('hot'):
        rr = r['vf_f']
        row['cost_lo'], row['cost_hi'], row['cost_slack'] = vf_cost(a, r['vf_tiles'], rr)
    elif tag.startswith('cs_'):
        if pol == 'waffle':
            continue     # FG-DVFS: numCycles counts slowed-clock cycles, idle share not valid
        c = cstate_cost(a, tag)
        # all: ideal (every idle cycle gated, no residency rule) -> lo 0; res12: C6 rule -> lo = hi
        row['cost_lo'], row['cost_hi'], row['cost_slack'] = (0.0 if tag.startswith('cs_all') else c), c, c
        row['gated_share'] = r['cstate_gated_share']
    rows.append(row)
json.dump({'runs': {'|'.join(k): v for k, v in runs.items()}, 'rows': rows}, open(OUT / 'summary_all.json', 'w'))
print(len(runs), 'runs', len(rows), 'rows', 'not converged', sum(not r['converged'] for r in runs.values()))
