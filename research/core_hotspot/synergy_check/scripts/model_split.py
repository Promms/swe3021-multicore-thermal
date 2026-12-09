"""Split of core<i>_ren and core<i>_exu dynamic power in the team energy model (the one
bound.py uses: problem2.p2_energy.predict on the per-record McPAT inputs) by event group,
for every record 0..n-2 of an HF base run. Also per core: rename reads, decoded insts.

usage: model_split.py <app> <out.json>
Output: per group, energy (J) summed over records and cores, for ren and exu; P0 parts;
per core: sums of rename_reads, fp_rename_reads, total_instructions, time (s).
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_energy as E

P = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep'
app, out = sys.argv[1], sys.argv[2]
model = json.load(open(P / 'hf/pw/energy/model.json'))
n = int((P / f'stage/{app}_base/nrecords').read_text())
dumps = range(0, n - 1)
REN, EXU = 1, 4  # positions in model['energy'][g] (ifu, ren, lsu, mmu, exu, l2, rest)
groups = {'ren': {}, 'exu': {}}
per_core = {}
t_total = 0.0
p0 = {'ren': 0.0, 'exu': 0.0}
for d in dumps:
    _, st = E.read_stats(P / f'inputs/{app}_base/dump{d}/mcpat.xml')
    cyc = E.cycles_of(st)
    t = cyc / model['cycles'] * model['seconds']
    t_total += t
    for o, p in model['p0'].items():
        if o.endswith('_ren'):
            p0['ren'] += p * t
        elif o.endswith('_exu'):
            p0['exu'] += p * t
    for (comp, name), v in st.items():
        g = f'{E.group(comp)}/{name}'
        if comp.startswith('system.core') and comp.count('.') == 1:
            c = int(comp.split('core')[1])
            pc = per_core.setdefault(c, {})
            if name in ('rename_reads', 'fp_rename_reads', 'total_instructions', 'rename_writes', 'fp_rename_writes'):
                pc[name] = pc.get(name, 0.0) + v
        if g not in model['energy'] or len(model['energy'][g]) != 7:
            continue
        x = E.x_value(st, (comp, name), cyc)
        e = model['energy'][g]
        if e[REN]:
            groups['ren'][g] = groups['ren'].get(g, 0.0) + e[REN] * x
        if e[EXU]:
            groups['exu'][g] = groups['exu'].get(g, 0.0) + e[EXU] * x
json.dump({'app': app, 'records': [0, n - 2], 'time_s': t_total, 'p0_j': p0, 'groups_j': groups,
           'per_core': per_core}, open(out, 'w'), indent=1)
print(app, 'ren W/core', (sum(groups['ren'].values()) + p0['ren']) / t_total / 16,
      'exu W/core', (sum(groups['exu'].values()) + p0['exu']) / t_total / 16)
