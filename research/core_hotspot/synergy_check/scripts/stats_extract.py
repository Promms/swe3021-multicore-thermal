"""Per-record, per-core extraction of a few gem5 O3 stats from a stats file (gz).

usage: stats_extract.py <stats.txt.gz | power.txt.gz> <out.json>
Writes {"stats": [names], "dumps": [[ [value per stat] per core ] per dump]}.
A stat missing in a dump is null. Core index from 'board.processor.cores<N>.core.'.
"""
import gzip, json, re, sys

WANT = ['numCycles', 'quiesceCycles', 'idleCycles', 'decode.decodedInsts', 'commitStats0.numOps',
        'commitStats0.numInsts', 'rename.renamedInsts', 'rename.squashedInsts', 'rename.undoneMaps',
        'rename.committedMaps', 'rename.intLookups', 'rename.fpLookups', 'rename.ROBFullEvents',
        'rename.IQFullEvents', 'rename.LQFullEvents', 'rename.SQFullEvents', 'rename.fullRegistersEvents',
        'rename.status::Running', 'rename.status::Idle', 'rename.status::Squashing', 'rename.status::Blocked',
        'rename.status::Unblocking', 'rename.status::SerializeStall', 'rename.status::StartSquash',
        'iew.iqFullEvents', 'iew.lsqFullEvents', 'commit.commitSquashedInsts', 'numSquashedInsts',
        'decode.squashedInsts', 'iew.dispSquashedInsts', 'intInstQueueWakeupAccesses', 'intInstQueueReads',
        'intInstQueueWrites', 'executeStats0.numIntRegReads', 'executeStats0.numFpRegReads',
        'rename.renamedOperands', 'rename.lookups']
IDX = {n: i for i, n in enumerate(WANT)}
pat = re.compile(r'^board\.processor\.cores(\d+)\.core\.(\S+)\s+(\S+)')
src, out = sys.argv[1], sys.argv[2]
dumps, cur = [], None
with gzip.open(src, 'rt', errors='replace') as f:
    for line in f:
        if line.startswith('---------- Begin'):
            cur = {}
            dumps.append(cur)
            continue
        if cur is None or not line.startswith('board.processor.cores'):
            continue
        m = pat.match(line)
        if not m or m.group(2) not in IDX:
            continue
        c = int(m.group(1))
        try:
            v = float(m.group(3))
        except ValueError:
            continue
        cur.setdefault(c, [None] * len(WANT))[IDX[m.group(2)]] = v
ncore = max((max(d) for d in dumps if d), default=-1) + 1
rows = [[d.get(c, [None] * len(WANT)) for c in range(ncore)] for d in dumps]
json.dump({'src': src, 'stats': WANT, 'ncore': ncore, 'dumps': rows}, open(out, 'w'))
print(src, len(rows), 'dumps', ncore, 'cores')
