"""Item 3: squash ratio, full-event ratios and rename activity in stall intervals, core
temperature vs idle (quiesce) correlation. Reads stats/*.json from stats_extract.py.

usage: stats_analysis.py <p2check dir> <out.json>
"""
import json, math, sys
from pathlib import Path
import xml.etree.ElementTree as ET

P = Path(sys.argv[1]); S = P / 'synergy_check/stats'; out = sys.argv[2]
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
PAPER = ['blackscholes', 'bodytrack', 'canneal', 'fluidanimate', 'swaptions']
REC = 100000.0   # cycles per stats dump / power record (trace_cycles), numCycles = ticking cycles
PARTS = ['ifu', 'ren', 'lsu', 'mmu', 'exu', 'l2', 'rest']


def load(f):
    d = json.load(open(f)); ix = {n: i for i, n in enumerate(d['stats'])}
    return d, ix


def tot(rows, ix, name, cores=None):
    """sum over dumps and cores (None -> 0)."""
    s = 0.0
    for dump in rows:
        for c, v in enumerate(dump):
            if cores is None or c in cores:
                x = v[ix[name]]
                s += x or 0.0
    return s


def pearson(x, y):
    n = len(x); mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float('nan')


res = {'hf': {}, 'paper': {}, 'w8_fluidanimate': None}
# ---- HF team runs (power.txt subset of stats) ----
for a in APPS:
    d, ix = load(S / f'hf_{a}.json')
    n = int((P / f'rconv_sweep/stage/{a}_base/nrecords').read_text())
    rows = d['dumps'][:n - 1]                                     # records 0..n-2 as the thermal runs
    # alignment check: record 1 core0 decodedInsts == mcpat.xml total_instructions of dump1
    root = ET.parse(P / f'rconv_sweep/inputs/{a}_base/dump1/mcpat.xml')
    ti = next(float(s.get('value')) for c in root.iter('component') if c.get('id') == 'system.core0'
              for s in c.findall('stat') if s.get('name') == 'total_instructions')
    assert abs(ti - rows[1][0][ix['decode.decodedInsts']]) < 0.5, (a, ti, rows[1][0][ix['decode.decodedInsts']])
    dec, ops = tot(rows, ix, 'decode.decodedInsts'), tot(rows, ix, 'commitStats0.numOps')
    und, com = tot(rows, ix, 'rename.undoneMaps'), tot(rows, ix, 'rename.committedMaps')
    bound = json.load(open(P / f'bound_hotspot/work/{a}_base/base/bound_base.json'))
    per_core = []
    for c in range(16):
        act_c = tot(rows, ix, 'numCycles', {c}); cyc = REC * len(rows)    # numCycles = ticking cycles only
        q = cyc - act_c
        ops_c = tot(rows, ix, 'commitStats0.numOps', {c})
        tst = max(bound['steady_k'][f'core{c}_{u}'] for u in PARTS)
        ttr = max(bound['tr_block_max_k'][f'core{c}_{u}'] for u in PARTS)
        dyn = sum(bound['avg_dynamic_w'][f'core{c}_{u}'] for u in PARTS)
        per_core.append({'core': c, 'idle_frac': q / cyc, 'ops_per_cycle': ops_c / cyc, 'steady_peak_k': tst,
                         'tr_peak_k': ttr, 'core_dyn_w': dyn, 'ren_steady_k': bound['steady_k'][f'core{c}_ren']})
    col = lambda k: [p[k] for p in per_core]
    res['hf'][a] = {'records': [0, n - 2], 'squash_decoded_minus_committed': (dec - ops) / dec,
                    'squash_undone_maps': und / (und + com), 'idle_frac_mean': sum(col('idle_frac')) / 16,
                    'idle_frac_min': min(col('idle_frac')), 'idle_frac_max': max(col('idle_frac')),
                    'r_steady_peak_vs_idle': pearson(col('steady_peak_k'), col('idle_frac')),
                    'r_tr_peak_vs_idle': pearson(col('tr_peak_k'), col('idle_frac')),
                    'r_steady_peak_vs_ops': pearson(col('steady_peak_k'), col('ops_per_cycle')),
                    'r_idle_vs_dyn': pearson(col('idle_frac'), col('core_dyn_w')),
                    'r_steady_peak_vs_idle_excl90': (lambda k: pearson([p['steady_peak_k'] for p in k], [p['idle_frac'] for p in k]) if len(k) > 2 else float('nan'))([p for p in per_core if p['idle_frac'] < 0.9]),
                    'n_cores_idle_ge90': sum(p['idle_frac'] >= 0.9 for p in per_core),
                    'least_idle_core': min(per_core, key=lambda p: p['idle_frac'])['core'],
                    'hottest_core': max(per_core, key=lambda p: p['steady_peak_k'])['core'],
                    'per_core': per_core}


# ---- full stats (paper config, 5 apps; team config w8 fluidanimate) ----
def full(f):
    d, ix = load(f)
    rows = d['dumps']
    g = lambda n: tot(rows, ix, n)
    ren, ops = g('rename.renamedInsts'), g('commitStats0.numOps')
    act = g('numCycles'); cyc = REC * len(rows) * d['ncore']; q = cyc - act
    dec = g('decode.decodedInsts'); und, com = g('rename.undoneMaps'), g('rename.committedMaps')
    r = {'dumps': len(rows), 'renamed': ren, 'committed_ops': ops,
         'squash_renamed_minus_committed': (ren - ops) / ren, 'rename_squashedInsts_per_renamed': g('rename.squashedInsts') / ren,
         'commit_squashedInsts_per_renamed': g('commit.commitSquashedInsts') / ren,
         'proxy_decoded_minus_committed': (dec - ops) / dec, 'proxy_undone_maps': und / (und + com),
         'idle_frac': q / cyc}
    for k in ['ROBFullEvents', 'IQFullEvents', 'LQFullEvents', 'SQFullEvents', 'fullRegistersEvents']:
        r[f'{k}_per_active_cycle'] = g(f'rename.{k}') / act
    for k in ['Running', 'Idle', 'Blocked', 'Unblocking', 'Squashing', 'SerializeStall']:
        r[f'rename_status_{k}'] = g(f'rename.status::{k}') / act
    # intervals (100k-cycle dump x core, >= 50 % ticking): quartiles (by cycles) of the stall share
    samples = []
    for dump in rows:
        for v in dump:
            a_ = v[ix['numCycles']] or 0.0
            if a_ < 0.5 * REC:
                continue                    # mostly quiesced interval: left out
            fe = {k: (v[ix[f'rename.{k}']] or 0.0) / a_ for k in ['ROBFullEvents', 'IQFullEvents', 'LQFullEvents', 'SQFullEvents']}
            samples.append({'all': sum(fe.values()), 'rob': fe['ROBFullEvents'], 'cyc': a_,
                            'ren': v[ix['rename.renamedInsts']] or 0.0,
                            'rdr': (v[ix['rename.intLookups']] or 0.0) + (v[ix['rename.fpLookups']] or 0.0)})
    r['intervals_used'] = len(samples)
    for key in ('all', 'rob'):
        ss = sorted(samples, key=lambda x: x[key]); tc = sum(x['cyc'] for x in ss); qs, acc = [[] for _ in range(4)], 0.0
        for x in ss:
            qs[min(3, int(4 * acc / tc))].append(x); acc += x['cyc']
        allren = sum(x['ren'] for x in ss)
        r[f'quartiles_{key}'] = [{'q': k + 1, 'stall_share_range': [q[0][key], q[-1][key]] if q else None,
                                  'stall_share_mean': sum(x[key] * x['cyc'] for x in q) / sum(x['cyc'] for x in q),
                                  'renamed_per_cycle': sum(x['ren'] for x in q) / sum(x['cyc'] for x in q),
                                  'rat_reads_per_cycle': sum(x['rdr'] for x in q) / sum(x['cyc'] for x in q),
                                  'renamed_share': sum(x['ren'] for x in q) / allren} for k, q in enumerate(qs) if q]
        r[f'r_{key}_vs_renamed_per_cycle'] = pearson([x[key] for x in ss], [x['ren'] / x['cyc'] for x in ss])
    return r


for a in PAPER:
    res['paper'][a] = full(S / f'paper_{a}.json')
res['w8_fluidanimate'] = full(S / 'w8_fluidanimate.json')
json.dump(res, open(out, 'w'), indent=1)
for a, r in res['hf'].items():
    print(a, {k: round(v, 4) for k, v in r.items() if isinstance(v, float)})
for a, r in list(res['paper'].items()) + [('w8_fluid', res['w8_fluidanimate'])]:
    print(a, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if not k.startswith('quartiles')})
    for k in ('quartiles_all', 'quartiles_rob'):
        for bb in r[k]:
            print('   ', k, {x: (round(y, 3) if isinstance(y, float) else y) for x, y in bb.items()})
