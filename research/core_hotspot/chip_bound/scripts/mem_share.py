"""Rough core-bound / memory split per app and core for the wall-time cost of V/f knobs.

usage: mem_share.py <rconv_sweep dir> <misslat dir> <out.json> <idle.json>
Also writes idle.json: per core idle share (1 - numCycles / 100k per record), and wake-up counts
at record level (lower bounds): wakeups_all = partly idle records (1-99 %, >= 1 transition each) + runs of
fully idle (>= 99 %) records; *_work: only idle runs followed by a record with idle < 50 %.
wakeups_res12 = runs of >= 12 consecutive records with idle >= 99 % (C6 target residency 400 us).
Per core (records 0..n-2 of the HF base run): busy = sum numCycles (ticking cycles at 3 GHz),
L1 misses = Dcache + Icache m_demand_misses (Ruby L0 = L1 controller i). Mean L1 miss latency
(Ruby cycles = board clock = 3 GHz) from the HF full stats: sum over dumps of
m_missLatencyHistSeqr samples x mean / samples (chip-wide; streamed by miss_lat.sh).
mem = L1 misses x mean miss latency / MLP, MLP = 1 (no overlap: the largest memory share);
share_mem = min(1, mem / busy). Time at core clock ratio r = f/f0 (memory time fixed in ns,
Ruby on the board clock): t(r) = busy x ((1 - share_mem) / r + share_mem).
"""
import gzip, json, re, sys
from pathlib import Path
R, ML, out, out_idle = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
def _keep(x, nmin=12):
    out, j = [False] * len(x), 0
    while j < len(x):
        k = j
        while k < len(x) and x[k] >= 0.99:
            k += 1
        if k - j >= nmin:
            out[j:k] = [True] * (k - j)
        j = max(k, j + 1)
    return out


def _work(x, cond, nmin):
    """idle runs (records meeting cond, >= nmin long) followed by a record with idle < 50 %:
    wake-ups that lead to work (timer ticks inside a long idle stretch are not counted)."""
    c = k = 0
    for v in x:
        if cond(v):
            k += 1
        else:
            c += k >= nmin and k > 0 and v < 0.5; k = 0
    return c


pc = re.compile(r'^board\.processor\.cores(\d+)\.core\.numCycles\s+(\S+)')
pl = re.compile(r'^board\.cache_hierarchy\.ruby_system\.l1_controllers(\d+)\.(Dcache|Icache)\.m_demand_misses\s+(\S+)')
res, idl = {}, {}
for a in APPS:
    n = int(open(R / 'stage' / f'{a}_base' / 'nrecords').read())
    busy, miss, dump = [0.0] * 16, [0.0] * 16, -1
    rec = []
    with gzip.open(R / 'stage' / f'{a}_base' / 'power.txt.gz', 'rt') as f:
        for line in f:
            if line.startswith('---------- Begin'):
                dump += 1
                if dump > n - 2:
                    break
                rec.append([0.0] * 16)
                continue
            m = pc.match(line)
            if m:
                busy[int(m.group(1))] += float(m.group(2)); rec[-1][int(m.group(1))] = float(m.group(2)); continue
            m = pl.match(line)
            if m:
                miss[int(m.group(1))] += float(m.group(3))
    lat = None
    p = ML / f'{a}.txt'
    if p.exists():
        s = m_ = 0.0; cur = {}
        for line in open(p):
            if line.startswith('board.cache_hierarchy.ruby_system.m_missLatencyHistSeqr::samples'):
                cur['n'] = float(line.split()[1])
            elif line.startswith('board.cache_hierarchy.ruby_system.m_missLatencyHistSeqr::mean'):
                x = line.split()[1]
                if x not in ('nan', 'inf') and cur.get('n'):
                    s += cur['n'] * float(x); m_ += cur['n']
                cur = {}
        lat = s / m_ if m_ else None
    sh = [[min(max(1 - r[i] / 100000.0, 0.0), 1.0) for r in rec] for i in range(16)]
    def segs(x, cond, nmin):
        c = k = 0
        for v in x + [None]:
            if v is not None and cond(v):
                k += 1
            else:
                c += k >= nmin and k > 0; k = 0
        return c
    idl[a] = {'records': len(rec), 'idle_share': [sum(x) / len(x) for x in sh],
              'wakeups_all': [sum(0.01 < v < 0.99 for v in x) + segs(x, lambda v: v >= 0.99, 1) for x in sh],
              'wakeups_res12': [segs(x, lambda v: v >= 0.99, 12) for x in sh],
              'wakeups_all_work': [_work(x, lambda v: v > 0.01, 1) for x in sh],
              'wakeups_res12_work': [_work(x, lambda v: v >= 0.99, 12) for x in sh],
              'res12_share': [sum(v for v, keep in zip(x, _keep(x)) if keep) / len(x) for x in sh]}
    res[a] = {'records': n - 1, 'busy_cycles': busy, 'l1_misses': miss, 'miss_lat_cycles': lat}
    if lat:
        res[a]['share_mem'] = [min(1.0, mi * lat / b) if b else 0.0 for mi, b in zip(miss, busy)]
    print(a, n - 1, 'lat', lat, 'share_mem', [round(x, 3) for x in res[a].get('share_mem', [])], flush=True)
json.dump(res, open(out, 'w'), indent=1)
json.dump(idl, open(out_idle, 'w'), indent=1)
