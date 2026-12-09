"""Job lists for runs.sh.  usage: gen_jobs.py <acct dir> <out dir>
FPU class weight per app (accounting correction 'acc'): McPAT charges every Float*/Simd* non-memory
issued op one full FPU access (gem5_to_mcpat.py:217, logic.cc:522: 3x the int ALU access energy,
logic.cc:533). Integer-SIMD / move / misc classes are charged at the int ALU access instead (1/3).
ROB x rob_factor.json (one write per decoded op, one read per committed op instead of gem5's
insert+retire writes and per-poll reads). acc: + result bus x 0.5 (data activity, see README);
acclo: bus x 0.175 (activity 0.25 and wire length clipped to the side of the EXU area).
tech: FP-inactive FPU gating (--ucut-file from fpgate.py, PC1 p2check/exu_bound/fpgate/<app>.json).
usage: gen_jobs.py <acct dir> <out dir> <rob_factor.json>
"""
import json, sys
from pathlib import Path
A, O = Path(sys.argv[1]), Path(sys.argv[2])
rob = {a: v['factor'] for a, v in json.load(open(sys.argv[3])).items()}
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
INT_LIKE = {'SimdAlu', 'SimdMisc', 'SimdAdd', 'SimdAddAcc', 'SimdShift', 'SimdShiftAcc', 'SimdCmp', 'SimdCvt',
            'FloatMisc', 'SimdFloatMisc'}
UNITS = ['fpu', 'bus', 'rob', 'ialu', 'mul', 'iq', 'rf']
w = {}
for a in APPS:
    c = json.load(open(A / f'{a}.json'))['issued_classes']
    fp = {k: v for k, v in c.items() if k.startswith(('Float', 'Simd', 'Bf16')) and 'Mem' not in k}
    tot = sum(fp.values())
    w[a] = 1 - 2 / 3 * sum(v for k, v in fp.items() if k in INT_LIKE) / tot if tot else 1.0
json.dump(w, open(O / 'fpu_class_weight.json', 'w'), indent=1)
acc = {a: f'--acct bus=0.5,fpu={w[a]:.4f},rob={rob[a]:.4f}' for a in APPS}
lo = {a: f'--acct bus=0.175,fpu={w[a]:.4f},rob={rob[a]:.4f}' for a in APPS}
L = {'base': [], 'cut': [], 'lsr': [], 'tech': []}
FG = '/home/anzanda/projects/swe3021-toolchain/p2check/exu_bound/fpgate'
for a in APPS:
    L['base'] += [f'{a} base', f'{a} acc {acc[a]}', f'{a} acclo {lo[a]}']
    L['tech'] += [f'{a} fpgate --ucut-file {FG}/{a}.json', f'{a} acc_fpgate {acc[a]} --ucut-file {FG}/{a}.json']
    for u in UNITS:
        for x in (25, 50):
            L['cut'] += [f'{a} {u}{x} --ucut {u}={x / 100}', f'{a} acc_{u}{x} {acc[a]} --ucut {u}={x / 100}']
for a, kind in (('freqmine', 'lsu'), ('canneal', 'noc')):
    for x in (25, 50):
        opt = f'--cut-part lsu={x / 100}' if kind == 'lsu' else f'--cut-noc {x / 100}'
        for b in ('lsu', 'noc'):
            opt = f'--cut-part lsu={x / 100}' if b == 'lsu' else f'--cut-noc {x / 100}'
            L['lsr'] += [f'{a} {b}{x} {opt}', f'{a} acc_{b}{x} {acc[a]} {opt}']
L['lsr'] = sorted(set(L['lsr']), key=L['lsr'].index)
# canneal (4106 records) first so that it does not finish last
for k, v in L.items():
    v.sort(key=lambda s: s.split()[0] != 'canneal')
    (O / f'jobs_{k}.txt').write_text('\n'.join(v) + '\n')
print(w)
