"""jobs_base.txt, jobs_waffle0.txt (WaFFLe without C6), jobs_knob.txt. python3 gen_jobs.py <D>"""
import sys
from pathlib import Path
D = Path(sys.argv[1])
A = 'canneal dedup fluidanimate blackscholes streamcluster swaptions bodytrack freqmine'.split()
GATED = [a for a in A if a not in ('freqmine', 'streamcluster')]   # no sleep >= 50 us in those two: gate share 0
L = [(bl, r) for r in ('0.14', '0.10', '0.15') for bl in ('stock', 'corr')]
w = lambda f, x: (D / f).write_text(''.join(' '.join(j) + '\n' for j in x))
w('jobs_base.txt', [(a, 'base', bl, r, 'base') for bl, r in L for a in A])
w('jobs_waffle0.txt', [(a, 'waffle', bl, r, 'base') for bl, r in L for a in A])
T = ['causal50', 'causal100', 'causal200', 'causal400']
K = []
for bl, r in L:
    for a in GATED:
        K += [(a, 'base', bl, r, t, 'gate=' + t) for t in T]
        K += [(a, 'base', bl, r, 'oracle400', 'gate=oracle400'), (a, 'base', bl, r, 'c1', 'gate=none --c1')]
        K += [(a, 'base', bl, r, 'c1_' + t, f'gate={t} --c1') for t in ('causal50', 'causal100')]
        K += [(a, 'waffle', bl, r, t, 'gate=' + t) for t in T]
    K += [(a, 'base', bl, r, 'c1', 'gate=none --c1') for a in ('streamcluster',)]
    K += [(a, 'base', bl, r, 'vf90', '--vf-f 0.9 --vf-v 1.06') for a in A]
w('jobs_knob.txt', K)
print(len(K))
