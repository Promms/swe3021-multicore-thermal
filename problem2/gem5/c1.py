"""C1 observation from a p2_fs.py restore run with --interval (one stats dump per T).

Per interval: LLC accesses per bank, max/min ratio, the hottest bank, how many
banks changed rank from the previous interval, and system IPC
(instructions committed by all cores / cycles).
Run: python3 c1.py <outdir>/stats.txt [--json out.json]
"""
import json
import re
import sys

BANK = re.compile(r'ruby_system\.(l3_controllers|l2_controllers)(\d+)\.L2cache\.m_demand_accesses\s+(\d+)')
INSTS = re.compile(r'cores\d+\.core\.commitStats0\.numInsts\s+(\d+)')
CYCLES = re.compile(r'cores\d+\.core\.numCycles\s+(\d+)')


def intervals(path):
    dump = None
    for line in open(path):
        if 'Begin Simulation Statistics' in line:
            dump = {'banks': {}, 'insts': 0, 'cycles': []}
        elif 'End Simulation Statistics' in line:
            yield dump
        elif dump is not None:
            m = BANK.search(line)
            if m:
                dump['banks'][int(m.group(2))] = int(m.group(3))
            elif m := INSTS.search(line):
                dump['insts'] += int(m.group(1))
            elif m := CYCLES.search(line):
                dump['cycles'].append(int(m.group(1)))


rows, prev_rank = [], None
for i, d in enumerate(intervals(sys.argv[1])):
    acc = [d['banks'][b] for b in range(16)]
    rank = sorted(range(16), key=lambda b: -acc[b])
    cycles = max(d['cycles'])
    row = {'interval': i, 'accesses': acc, 'max_min': round(max(acc) / max(min(acc), 1), 2),
           'hottest': rank[0], 'rank_changes': None if prev_rank is None else
           sum(a != b for a, b in zip(rank, prev_rank)),
           'ipc': round(d['insts'] / cycles, 3) if cycles else 0}
    rows.append(row)
    prev_rank = rank
    print(f"T{i}: max/min {row['max_min']} hottest {row['hottest']} "
          f"rank_changes {row['rank_changes']} IPC {row['ipc']} accesses {acc}")
if '--json' in sys.argv:
    json.dump(rows, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
