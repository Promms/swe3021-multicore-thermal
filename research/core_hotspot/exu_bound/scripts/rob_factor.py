"""ROB accounting factor per app (records 0..n-2, 16 cores).
gem5 o3/rob.cc counts a write at insertInst (197) AND at retireHead (232) and a read at every
isHeadReady poll (266); McPAT (core.cc:628) models one write at dispatch and one read at commit.
Corrected: writes = decoded ops (total_instructions), reads = committed ops.
factor = (dec*e_w + com*e_r) / (ROB_writes*e_w + ROB_reads*e_r), e from the energy model.
usage: rob_factor.py <out.json> apps..."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_energy as E
P = Path.home() / 'projects/swe3021-toolchain/p2check/rconv_sweep'
m = json.load(open(P / 'hf/pw/energy/model.json'))
er, ew = m['energy']['core*/ROB_reads'][4], m['energy']['core*/ROB_writes'][4]
res = {}
for app in sys.argv[2:]:
    n = int((P / f'stage/{app}_base/nrecords').read_text())
    s = dict(R=0.0, W=0.0, dec=0.0, com=0.0)
    for d in range(n - 1):
        _, st = E.read_stats(P / f'inputs/{app}_base/dump{d}/mcpat.xml')
        for i in range(16):
            c = f'system.core{i}'
            s['R'] += st[(c, 'ROB_reads')]; s['W'] += st[(c, 'ROB_writes')]
            s['dec'] += st[(c, 'total_instructions')]; s['com'] += st[(c, 'committed_instructions')]
    s['reads_per_commit'] = s['R'] / s['com']; s['writes_per_decoded'] = s['W'] / s['dec']
    s['factor'] = (s['dec'] * ew + s['com'] * er) / (s['W'] * ew + s['R'] * er)
    res[app] = s
    print(app, {k: round(v, 3) for k, v in s.items() if k not in 'RWdeccom'})
json.dump(res, open(sys.argv[1], 'w'), indent=1)
