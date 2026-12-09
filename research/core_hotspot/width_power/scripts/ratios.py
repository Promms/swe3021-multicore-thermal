"""Ratios (variant / w8) of McPAT runtime dynamic, leakage, area per core unit and
sub-structure, from mcpat_vars/mcpat_vars.json (refs = 5 HF base records)."""
import json, statistics as st, sys
from pathlib import Path
H = Path(__file__).resolve().parent.parent
d = json.load(open(H / 'mcpat_vars/mcpat_vars.json'))
refs = list(d)
# check: patched binary without env = original binary
for r in refs:
    a, b = d[r]['w8'], d[r]['w8orig']
    worst = max(abs(a[k][m] - b[k][m]) / max(abs(b[k][m]), 1e-12) for k in b for m in ('Area', 'Leakage', 'Runtime Dynamic'))
    print(f'check {r}: patched w8 vs mcpat_p2 max rel diff {worst:.2e}')
VARS = ['G6', 'G4', 'D6', 'D4', 'R6', 'R4', 'I6', 'I4', 'RI6', 'RI4', 'Iiw6', 'Iiw4', 'Ipk6', 'Ipk4', 'Ifp6', 'Ifp4']
UNITS = ['Renaming Unit', 'Execution Unit', 'Instruction Fetch Unit', 'Load Store Unit', 'Memory Management Unit', 'Core']
SUBS_R = ['Int Front End RAT with 0 internal checkpoints', 'FP Front End RAT with 0 internal checkpoints', 'Free List', 'FP Free List', 'Int Retire RAT', 'FP Retire RAT']
SUBS_E = ['Register Files', 'Instruction Scheduler', 'Instruction Window', 'FP Instruction Window', 'ROB', 'Integer ALUs (Count: 4 )',
          'Floating Point Units (FPUs) (Count: 2 )', 'Complex ALUs (Mul/Div) (Count: 1 )', 'Results Broadcast Bus']
out = {'refs': {r: d[r]['xml'] for r in refs}, 'w8': {}, 'ratio': {}}
for k in UNITS + SUBS_R + SUBS_E:
    out['w8'][k] = {m: st.mean(d[r]['w8'][k][m] for r in refs) / 16 for m in ('Area', 'Leakage', 'Runtime Dynamic')}
for v in VARS:
    out['ratio'][v] = {}
    for k in UNITS + SUBS_R + SUBS_E:
        rr = {m: [d[r][v][k][m] / d[r]['w8'][k][m] for r in refs if d[r]['w8'][k][m]] for m in ('Area', 'Leakage', 'Runtime Dynamic')}
        out['ratio'][v][k] = {m: {'mean': st.mean(x), 'min': min(x), 'max': max(x)} for m, x in rr.items()}
# McPAT DCL share of ren dynamic at width 8 (G6: only the 3(W^2-W) comparators change) and the
# conservative gating ratio with a physical per-instruction comparator count (k-1)/7.
out['dcl_share_w8'] = s = (1 - out['ratio']['G6']['Renaming Unit']['Runtime Dynamic']['mean']) / (1 - 30 / 56)
out['gphys'] = {str(k): 1 - s * (1 - (k - 1) / 7) for k in (6, 4)}
print(f"DCL share {s:.4f}, gphys {out['gphys']}")
json.dump(out, open(H / 'ratios.json', 'w'), indent=1)
short = {'Renaming Unit': 'ren', 'Execution Unit': 'exu', 'Instruction Fetch Unit': 'ifu', 'Load Store Unit': 'lsu', 'Memory Management Unit': 'mmu', 'Core': 'core',
         'Int Front End RAT with 0 internal checkpoints': 'intRAT+DCL', 'FP Front End RAT with 0 internal checkpoints': 'fpRAT+DCL', 'Free List': 'freelist',
         'FP Free List': 'fpfreelist', 'Int Retire RAT': 'intRRAT', 'FP Retire RAT': 'fpRRAT', 'Register Files': 'RF', 'Instruction Scheduler': 'sched(IQ+ROB)',
         'Instruction Window': 'intIQ', 'FP Instruction Window': 'fpIQ', 'ROB': 'ROB', 'Integer ALUs (Count: 4 )': 'ALU', 'Floating Point Units (FPUs) (Count: 2 )': 'FPU',
         'Complex ALUs (Mul/Div) (Count: 1 )': 'MUL', 'Results Broadcast Bus': 'bypass'}
print('\nw8 per core (mean of refs): dyn W / leak W / area mm2')
for k in UNITS + SUBS_R + SUBS_E:
    w = out['w8'][k]; print(f"  {short[k]:14s} {w['Runtime Dynamic']:.4f} {w['Leakage']:.4f} {w['Area']:.4f}")
for m in ('Runtime Dynamic', 'Leakage', 'Area'):
    print(f'\nratio {m} (mean over refs; [min-max] for ren/exu)')
    print('  ' + ' '.join(f'{short[k]:>10s}' for k in UNITS + SUBS_R + SUBS_E))
    for v in VARS:
        print(f'{v:5s}' + ' '.join(f"{out['ratio'][v][k][m]['mean']:10.3f}" for k in UNITS + SUBS_R + SUBS_E))
