"""Per-run activity summary from power.txt.gz: committed insts per core, quiesce (hlt) share,
records with <= 1 busy core, per-core insts spread. usage: activity.py <power.txt.gz>..."""
import gzip, re, sys
pat = re.compile(r'^board\.processor\.cores(\d+)\.core\.(commitStats0\.numInsts|quiesceCycles|numCycles)\s+(\S+)')
for path in sys.argv[1:]:
    recs, cur = [], None
    with gzip.open(path, 'rt') as f:
        for line in f:
            if 'Begin Simulation' in line:
                cur = {}; continue
            if 'End Simulation' in line:
                recs.append(cur); continue
            m = pat.match(line)
            if m and cur is not None:
                cur[(int(m.group(1)), m.group(2))] = float(m.group(3))
    recs = recs[:-1]
    ins = [sum(r.get((c, 'commitStats0.numInsts'), 0) for r in recs) for c in range(16)]
    q = sum(r.get((c, 'quiesceCycles'), 0) for r in recs for c in range(16))
    cyc = sum(r.get((c, 'numCycles'), 0) for r in recs for c in range(16))
    # busy core in a record: committed >= 10% of the record's mean per-core insts in a full-IPC record (>= 5000 insts)
    busy = [sum(1 for c in range(16) if r.get((c, 'commitStats0.numInsts'), 0) >= 5000) for r in recs]
    print(path.split('/')[-2] if 'runs_w' in path else path.split('/')[-2],
          f'records {len(recs)} insts {sum(ins) / 1e9:.4f} G, quiesce share {q / cyc:.4f}, mean busy cores {sum(busy) / len(busy):.2f}, '
          f'records <=1 busy {sum(1 for b in busy if b <= 1)}, per-core insts min/max {min(ins) / 1e6:.1f}/{max(ins) / 1e6:.1f} M')
