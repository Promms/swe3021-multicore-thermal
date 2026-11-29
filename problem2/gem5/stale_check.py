"""Read a gem5 debug stream (ProtocolTrace,RubySequencer,RubyTest) on stdin.

For every stale completion (L0 Data_Stale for MESI_Three_Level, L1 IS_I>I for
MESI_Two_Level) find the request reissued at the same tick and report:
  - how many stale completions there were and how many reissued a request
  - for each reissued request, whether a store from another core to the line
    completed after the request was created by the tester (the case the old
    code got wrong), and whether the line it read differs from the stale line
  - requests completed together with a stale completion (unfixed code); those
    created after a remote store to the line are the failing case
Usage: gem5 ... | python3 stale_check.py three|two
"""
import re
import sys
from collections import Counter, defaultdict

proto = sys.argv[1]
pt = re.compile(r'^\s*(\d+)\s+(\d+)\s+(\S+)\s+(\S+)\s+(\S*)>(\S*)\s+\[(0x[0-9a-f]+), line (0x[0-9a-f]+)\]\s*(.*)$')
seqbeg = re.compile(r'^\s*(\d+)\s+(\d+)\s+Seq\s+Begin\s+>\s+\[(0x[0-9a-f]+), line (0x[0-9a-f]+)\]\s*(\S*)')
seqdone = re.compile(r'^\s*(\d+)\s+(\d+)\s+Seq\s+Done\s+>\s+\[(0x[0-9a-f]+), line (0x[0-9a-f]+)\]')
rdata = re.compile(r'^\s*(\d+): system\.ruby\.l[01]_cntrl(\d+)\.sequencer: read data \[ (.*) \]')
compl = re.compile(r'^\s*(\d+): system\.ruby\.l[01]_cntrl(\d+)\.sequencer: hitCallback ReadReq (0x[0-9a-f]+) using RubyTester')
prog = re.compile(r'^\s*(\d+): system\.cpu: Update progress: index: (\d+)\s+address: (0x[0-9a-f]+)')

init_tick = {}                      # (core, addr) -> tick the tester created it
begin_type = {}                     # (core, line) -> type of the issued request
last_done = {}                      # core -> [tick, addr, line, block]
store_done = defaultdict(list)      # line -> [(tick, core)]
first_begin = {}                    # (core, line) -> tick of the Begin that caused the miss
reissue_watch = {}                  # (core, line) -> record awaiting its Done/read data

n_stale = n_reissue = 0
n_after_store = n_diff = n_after_store_diff = 0
examples = []
hit_calls = {}                      # core -> [tick, addrs given to the tester in that tick]
n_coal = n_coal_after = 0           # loads served together with a stale completion
reissue_types = Counter()
results = []
tick_begins = defaultdict(list)     # (core, line) -> Begins seen in the current tick
cur_tick = -1


def stale_event(comp, ev, frm, to):
    if proto == 'three':
        return comp == 'L0Cache' and ev == 'Data_Stale'
    return comp == 'L1Cache' and frm == 'IS_I' and to == 'I'


for line in sys.stdin:
    m = seqbeg.match(line)
    if m:
        t, c, a, l, typ = int(m[1]), int(m[2]), int(m[3], 16), int(m[4], 16), m[5]
        if t != cur_tick:
            tick_begins.clear(); cur_tick = t
        tick_begins[(c, l)].append((a, typ))
        if (c, l) not in first_begin:
            first_begin[(c, l)] = t
        begin_type[(c, l)] = typ
        continue
    m = seqdone.match(line)
    if m:
        t, c, a, l = int(m[1]), int(m[2]), int(m[3], 16), int(m[4], 16)
        last_done[c] = [t, a, l, None, first_begin.pop((c, l), None)]
        if begin_type.get((c, l)) == 'ST':
            store_done[l].append((t, c))
            del store_done[l][:-64]
        r = reissue_watch.get((c, l))
        if r is not None and r['addr'] == a:
            r['done'] = t
        continue
    m = rdata.match(line)
    if m:
        c = int(m[2])
        blk = [int(x, 16) for x in m[3].split()]
        if c in last_done:
            last_done[c][3] = blk
            t, a, l = last_done[c][:3]
            r = reissue_watch.get((c, l))
            if r is not None and r['addr'] == a and r.get('done') == t:
                r['value'] = blk
                results.append(r)
                del reissue_watch[(c, l)]
        continue
    m = compl.match(line)
    if m:
        t, c, a = int(m[1]), int(m[2]), int(m[3], 16)
        h = hit_calls.get(c)
        if h is None or h[0] != t:
            h = hit_calls[c] = [t, []]
        h[1].append(a)
        continue
    m = prog.match(line)
    if m:
        init_tick[(int(m[2]), int(m[3], 16))] = int(m[1])
        continue
    m = pt.match(line)
    if m and stale_event(m[3], m[4], m[5], m[6]):
        t, c, l = int(m[1]), int(m[2]), int(m[8], 16)
        n_stale += 1
        d = last_done.get(c)
        stale_blk = d[3] if d and d[0] == t and d[2] == l else None
        fb = d[4] if d and d[0] == t and d[2] == l else None
        h = hit_calls.get(c)
        served = [a for a in h[1] if (a & ~63) == l] if h and h[0] == t else []
        for a in served[1:]:
            n_coal += 1
            cr = init_tick.get((c, a))
            if cr is not None and any((fb or 0) <= st < cr and sc != c for st, sc in store_done[l]):
                n_coal_after += 1
                print('served stale after a remote store:', dict(core=c, addr=hex(a), created=cr, stale_tick=t))
        rb = tick_begins.get((c, l), []) if cur_tick == t else []
        # the reissue is the Begin printed in this tick after the first request's Done
        if rb and d and d[0] == t:
            a, typ = rb[-1]
            n_reissue += 1
            reissue_types[typ] += 1
            first_begin[(c, l)] = t
            if typ == 'ST':
                reissue_watch.pop((c, l), None)
                continue
            reissue_watch[(c, l)] = dict(core=c, line=l, addr=a, typ=typ, tick=t,
                                         stale=stale_blk,
                                         created=init_tick.get((c, a)), miss_begin=fb)
            cr = reissue_watch[(c, l)]['created']
            reissue_watch[(c, l)]['after'] = cr is not None and any(
                (fb or 0) <= st < cr and sc != c for st, sc in store_done[l])
        continue

for r in results:
    created, mb = r['created'], r['miss_begin']
    after = r['after']
    diff = r['stale'] is not None and r['value'] != r['stale']
    n_after_store += after
    n_diff += diff
    n_after_store_diff += after and diff
    if after and len(examples) < 5:
        examples.append(r)

print(f'stale completions: {n_stale}')
print(f'other requests completed with a stale completion: {n_coal}, of them created after a remote store: {n_coal_after}')
print(f'reissued requests: {n_reissue} {dict(reissue_types)}, loads completed and matched: {len(results)}')
print(f'reissued, created after a remote store to the line completed: {n_after_store}')
print(f'reissued, value differs from the stale block: {n_diff}')
print(f'both: {n_after_store_diff}')
for r in examples:
    print({k: v for k, v in r.items() if k not in ('stale', 'value')})
