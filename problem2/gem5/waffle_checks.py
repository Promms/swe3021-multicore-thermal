"""Step 8 closing checks on a finished p2_fs.py --ways / --fg-dvfs run (plan,
"8단계 검증 마무리"). Prints each check with PASS/FAIL against the fixed criteria.

  clock     (--fg-dvfs, fg_totals.json) per core with low time: core cycles in the
            low periods within 1% of low time / 833 ps (gem5's 1.2 GHz period)
  shutdown  (--ways, stats.txt.gz) per bank finished <= started shutdowns and at
            most one still running; mean shutdown time between 1,024 LLC cycles
            (one set per cycle) and one record (100,000 cycles)
  write-backs are reported, not judged.
Run: python3 waffle_checks.py <outdir>
"""
import json
import os
import re
import subprocess
import sys

out = sys.argv[1]
CYCLE = 333          # ticks per 3 GHz cycle (core high point and the LLC)
LOW_PERIOD = 833     # ticks per 1.2 GHz cycle as gem5 rounds it

totals = os.path.join(out, 'fg_totals.json')
if os.path.exists(totals):
    t = json.load(open(totals))
    errs = []
    for c, (ticks, cycles) in enumerate(zip(t['lowFreqTicks'], t['lowFreqCycles'])):
        if ticks > 0:
            want = ticks / LOW_PERIOD
            errs.append((abs(cycles - want) / want, c, cycles, want))
    worst = max(errs) if errs else None
    ok = bool(errs) and worst[0] <= 0.01
    print(f"clock: {'PASS' if ok else 'FAIL'}; cores with low time {len(errs)}, worst error "
          f"{100 * worst[0]:.3f}% (core {worst[1]}: {worst[2]:.0f} cycles vs {worst[3]:.0f})" if errs
          else "clock: FAIL; no core spent time at the low frequency")

stats = os.path.join(out, 'stats.txt.gz')
pat = (r"bank_power\.(wayOffs|wayGated|wayCloseTicks|wayBlocks|wayMovedToEmpty|wayDirtyEvicted)::[0-9]+ "
       r"|\.writeReqs ")
text = subprocess.run(f"zcat '{stats}' | grep -E '{pat}'", shell=True, capture_output=True, text=True).stdout
sums, writes = {}, 0.0
for line in text.splitlines():
    f = line.split()
    m = re.search(r'bank_power\.(\w+)::(\d+)$', f[0])
    if m:
        sums.setdefault(m.group(1), [0.0] * 16)[int(m.group(2))] += float(f[1])
    else:
        writes += float(f[1])
if sums.get('wayOffs') and sum(sums['wayOffs']):
    started, done, ticks = sums['wayOffs'], sums.get('wayGated', [0.0] * 16), sums.get('wayCloseTicks', [0.0] * 16)
    count_ok = all(d <= s and s - d <= 1 for s, d in zip(started, done))
    mean = sum(ticks) / sum(done) / CYCLE if sum(done) else 0.0
    ok = count_ok and 1024 <= mean < 100000
    print(f"shutdown: {'PASS' if ok else 'FAIL'}; started {sum(started):.0f}, finished {sum(done):.0f}, "
          f"per bank started-finished {[int(s - d) for s, d in zip(started, done)]}, mean {mean:.0f} LLC cycles")
    # A block moved into an empty way leaves nothing behind; every other valid
    # block found (or the clean block it displaced) is sent out once.
    sent = sum(sums.get('wayBlocks', [0])) - sum(sums.get('wayMovedToEmpty', [0]))
    print(f"write-backs: blocks sent out by way shutdowns {sent:.0f}, of them dirty "
          f"{sum(sums.get('wayDirtyEvicted', [0])):.0f}; memory write requests {writes:.0f}")
elif sums:
    print(f"shutdown: no way shutdown in this run; memory write requests {writes:.0f}")
