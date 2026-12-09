"""Rough IPC cost of a narrower rename / issue stage, from per-cycle histograms
(cmp_paper16c stats.txt.gz; the HF team runs have no histograms in power.txt.gz).
gem5 O3 has no per-cycle rename histogram, so commit.numCommittedDist (insts
committed per cycle) stands in for the rename rate and numIssuedDist for issue.
Sums every core and every stats dump of the run.
For width k: share of cycles with more than k, and the excess share
E_k = sum_n max(0, n-k) c_n / sum_n n c_n (instructions above k in those cycles).
E_k is a first-order loss if the excess is never absorbed later (pessimistic);
with buffering the real loss is between 0 and E_k. Estimate only.
usage: ipc_est.py <stats.txt.gz> <out.json>"""
import gzip, json, re, sys
from collections import defaultdict
pat = re.compile(r'^board\.processor\.cores\d+\.core\.(commit\.numCommittedDist|numIssuedDist|fetch\.nisnDist)::(\d+)\s+(\d+)')
h = defaultdict(lambda: defaultdict(int))
with gzip.open(sys.argv[1], 'rt') as f:
    for line in f:
        if 'Dist::' not in line:
            continue
        m = pat.match(line)
        if m:
            h[m.group(1)][int(m.group(2))] += int(m.group(3))
out = {}
for name, c in h.items():
    cyc = sum(c.values()); ins = sum(n * v for n, v in c.items())
    out[name] = {'hist': dict(sorted(c.items())), 'cycles': cyc, 'per_cycle_mean': ins / cyc if cyc else 0,
                 'max': max((n for n, v in c.items() if v), default=0)}
    for k in [2, 4, 6]:
        out[name][f'cyc_gt{k}'] = sum(v for n, v in c.items() if n > k) / cyc if cyc else 0
        out[name][f'excess{k}'] = sum((n - k) * v for n, v in c.items() if n > k) / ins if ins else 0
json.dump(out, open(sys.argv[2], 'w'), indent=1)
for name, o in out.items():
    print(sys.argv[1].split('/')[-2], name, f"mean {o['per_cycle_mean']:.3f} max {o['max']}",
          ' '.join(f"k{k}: cyc>{o[f'cyc_gt{k}']:.4f} exc {o[f'excess{k}']:.4f}" for k in [2, 4, 6]))
