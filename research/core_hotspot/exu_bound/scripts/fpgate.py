"""--ucut-file for FP-inactive FPU gating at record (100k-cycle) x core granularity: fpu=1.0 (event
energy and the McPAT FPU base power) in every record x core whose fpu_accesses <= thr x cycles.
usage: fpgate.py <app> <thr> <out.json>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_energy as E
P = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep'
app, thr, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
n = int((P / f'stage/{app}_base/nrecords').read_text())
recs, cnt = {}, 0
for d in range(n - 1):
    _, st = E.read_stats(P / f'inputs/{app}_base/dump{d}/mcpat.xml')
    cyc = E.cycles_of(st)
    r = {str(i): {'fpu': 1.0} for i in range(16) if st[(f'system.core{i}', 'fpu_accesses')] <= thr * cyc}
    cnt += len(r)
    if r:
        recs[str(d)] = r
json.dump({'app': app, 'thr': thr, 'gated_share': cnt / (16 * (n - 1)), 'records': recs}, open(out, 'w'))
print(app, thr, cnt / (16 * (n - 1)))
