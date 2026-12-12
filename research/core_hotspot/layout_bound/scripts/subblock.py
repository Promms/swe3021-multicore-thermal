"""Does candidate 1a survive a finer exu? exu split into McPAT sub-units (print_level 5, synergy_check/try/out.txt,
core 0: RF 0.703, scheduler 0.385 (IQ 0.046, FP IQ 0.166, ROB 0.173), int ALU 0.154, FPU 1.113, complex ALU 0.115 mm^2;
the result bus has no area and is spread over the exu by area). Power of the pieces: the run's per-core sub-unit
power (bound json unit_w_per_core: accounting of that baseline, event energy + FU base), exu leakage + remainder
split by area. Screening model (lin.py), base policy.
  python3 subblock.py <out.json>
Variants per baseline: team floorplan with split exu (S), S + A10g areas (every exu piece scaled alike), and two piece
orders (sensitivity to the unknown placement inside the exu).
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, screen
AREA = {'rf': 0.703394, 'iq': 0.0459417 + 0.165666, 'rob': 0.173198, 'ialu': 0.153818, 'fpu': 1.11344, 'mul': 0.115363}
ORDERS = {'o1': ['fpu', 'rf', 'ialu', 'iq', 'rob', 'mul'], 'o2': ['ialu', 'fpu', 'iq', 'rf', 'rob', 'mul']}
A10 = json.load(open(Path(__file__).resolve().parent.parent / 'layouts/A10g.json'))['scale']
if __name__ == '__main__':
    out = []
    for key, p in screen.baselines({'pol': 'base', 'r': '0.14'}):
        b = lin.Base(p)
        u = b.d['unit_w_per_core']
        exu = sum(b.P[f'core{i}_exu'] for i in range(16)) / 16          # mean exu power per core (dyn + leak)
        tot_a = sum(AREA.values())
        rest = exu - sum(u.values())                                   # leakage + anything not in a unit
        pw = {k: u[k] + (u['bus'] + rest) * AREA[k] / tot_a for k in AREA}
        pw = {k: max(v, 1e-6) for k, v in pw.items()}
        row = dict(key, exu_w=exu, piece_w=pw, piece_density={k: pw[k] / AREA[k] for k in AREA})
        for oname, order in ORDERS.items():
            rows = [['llc', 'router'], ['l2', 'lsu'], ['mmu'] + [f'exu:{j}' for j in range(6)] + ['ren'], ['ifu', 'rest']]
            split = {'exu': [AREA[k] for k in order]}
            sp = {'exu': [pw[k] for k in order]}
            S = {'rows': rows, 'split': split, 'split_power': sp}
            SA = dict(S, scale=A10)
            o0 = lin.steady(b, S); o1 = lin.steady(b, SA); oa = lin.steady(b, {'scale': A10})
            row[oname] = {'S_minus_base': o0['peak_k'] - b.d['steady_peak_k'], 'S_block': o0['peak_block'],
                          'A10g_on_S': o1['peak_k'] - o0['peak_k'], 'A10g_on_S_block': o1['peak_block'],
                          'A10g_block_model': oa['peak_k'] - b.d['steady_peak_k']}
        out.append(row)
        print(key['app'], key['bl'], {o: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in row[o].items()} for o in ORDERS}, flush=True)
    json.dump(out, open(sys.argv[1], 'w'), indent=1)
