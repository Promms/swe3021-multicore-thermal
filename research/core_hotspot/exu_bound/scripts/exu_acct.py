"""exu accounting inputs per app (HF base run, records 0..n-2, 16 cores).

usage: exu_acct.py <app> <out.json>
- energy of every exu event group in the team energy model (what bound.py heats with) and the
  McPAT FU base power inside P0 (logic.cc:520,531,543: FPU 89e-3*3, ALU 89e-3, MUL 89e-3*2 W x Vdd^2/1.44,
  x sckt_co_eff; not per unit, not activity scaled);
- issued op classes (power.txt.gz issuedInstType_0) for the FP / SIMD part of fpu_accesses
  (gem5_to_mcpat.py:217: every Float*/Simd*/Bf16* class without Mem is one McPAT FPU access);
- per record x core FP activity (fpu_accesses / total_cycles) for FP-inactive gating.
"""
import gzip, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_energy as E

P = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep'
app, out = sys.argv[1], sys.argv[2]
model = json.load(open(P / 'hf/pw/energy/model.json'))
n = int((P / f'stage/{app}_base/nrecords').read_text())
dumps = list(range(0, n - 1))
EXU = 4
VDD, SCKT = 1.12, 1.1296          # McPAT 22 nm values printed by the debug build (EXUDBG)
BASE = {'fpu': 89e-3 * 3, 'ialu': 89e-3, 'mul': 89e-3 * 2}
BASE = {k: v * VDD * VDD / 1.44 * SCKT for k, v in BASE.items()}
p0 = model['p0']['core0_exu']
assert abs(sum(BASE.values()) - p0) < 1e-3, (BASE, p0)
groups, t_total = {}, 0.0
fp_act = []          # (fpu_accesses / cycles) per record x core
cyc_rec = []
for d in dumps:
    _, st = E.read_stats(P / f'inputs/{app}_base/dump{d}/mcpat.xml')
    cyc = E.cycles_of(st)
    t = cyc / model['cycles'] * model['seconds']
    t_total += t
    cyc_rec.append(cyc)
    for (comp, name), v in st.items():
        g = f'{E.group(comp)}/{name}'
        e = model['energy'].get(g)
        if not e or len(e) != 7 or not e[EXU]:
            continue
        groups[g] = groups.get(g, 0.0) + e[EXU] * E.x_value(st, (comp, name), cyc)
    for i in range(16):
        fp_act.append(st[(f'system.core{i}', 'fpu_accesses')] / cyc)
# FP-inactive record x core shares at several thresholds (FP ops per cycle)
thr = {}
for th in (0.0, 1e-4, 1e-3, 1e-2):
    thr[str(th)] = sum(1 for x in fp_act if x <= th) / len(fp_act)
# issued op classes from power.txt.gz, dumps 0..n-2 (block k = record k)
cls, k = {}, -1
pat = re.compile(r'cores(\d+)\.core\.issuedInstType_0::(\w+)\s+(\S+)')
with gzip.open(P / f'stage/{app}_base/power.txt.gz', 'rt') as f:
    for line in f:
        if 'Begin Simulation Statistics' in line:
            k += 1
            continue
        if k > n - 2 or 'issuedInstType_0::' not in line:
            continue
        m = pat.search(line)
        if m and m.group(2) not in ('total',):
            cls[m.group(2)] = cls.get(m.group(2), 0.0) + float(m.group(3))
res = {'app': app, 'records': [0, n - 2], 'time_s': t_total, 'groups_j': groups,
       'base_w_per_core': BASE, 'base_j': {u: w * t_total * 16 for u, w in BASE.items()},
       'p0_exu_w_per_core': p0, 'fp_inactive_share': thr,
       'fp_act_mean': sum(fp_act) / len(fp_act), 'issued_classes': cls}
json.dump(res, open(out, 'w'), indent=1)
print(app, 'done', k + 1, 'blocks')
