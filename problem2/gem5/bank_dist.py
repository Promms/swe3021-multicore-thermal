"""Print per-controller demand accesses for every 16-instance cache group in a stats.txt."""
import collections
import re
import sys

groups = collections.defaultdict(dict)
pat = re.compile(r'ruby_system\.([a-z0-9_]+?)(\d+)\.([A-Za-z0-9_]+)\.m_demand_(accesses|misses)\s+(\d+)')
for line in open(sys.argv[1]):
    m = pat.search(line)
    if m:
        name, idx, cache, kind, val = m.groups()
        groups[(name, cache, kind)][int(idx)] = int(val)

for (name, cache, kind), vals in sorted(groups.items()):
    if len(vals) != 16:
        continue
    v = [vals[i] for i in range(16)]
    mean = sum(v) / 16
    dev = max(abs(x - mean) for x in v) / mean * 100 if mean else 0
    print(f'{name}.{cache} {kind}: total {sum(v)} mean {mean:.0f} '
          f'min {min(v)} max {max(v)} max_dev {dev:.1f}%')
    print('   ', v)
