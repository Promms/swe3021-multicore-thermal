"""Step 8 differential check for a p2_fs.py --ways / --fg-dvfs run.

Way rule: sums each bank's LLC accesses and misses per interval from the run's
full statistics (stats.txt.gz: m_demand_accesses, and as misses either the LLC
controller's NP transitions = fetches from memory, or m_demand_misses, as the
run's waffle.json 'miss_source' says; read here and not by p2_fs.py), feeds them with
the logged number of ways off to problem2.waffle_policy.decide, and compares
the commands with the ones the run logged in waffle.json.
FG-DVFS: the fetches the controller saw per record must equal the fetches the
LLC banks started, and every time share must lie in [0, 1].
Run: python3 waffle_replay.py <outdir>
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from problem2.waffle_policy import decide

out = sys.argv[1]
log = json.load(open(os.path.join(out, 'waffle.json')))
source = log.get('miss_source', 'fetch')     # runs before --way-miss logged no source: fetch
pat = (r"Begin Simulation|l3_controllers[0-9]+\.L2cache\.m_demand_(accesses|misses) "
       r"|L2Cache_Controller\.NP\.L1_(GETS|GET_INSTR|GETX) ")
text = subprocess.run(f"zcat '{out}/stats.txt.gz' | grep -E '{pat}'", shell=True, capture_output=True,
                      text=True, check=True).stdout
records = []
for line in text.splitlines():
    if 'Begin Simulation' in line:
        records.append({'acc': [0] * 16, 'miss': [0] * 16, 'dmiss': [0] * 16})
    elif 'L2Cache_Controller' in line:
        cols = [int(c.split()[0]) for c in line.split('|')[1:17]]
        records[-1]['miss'] = [a + b for a, b in zip(records[-1]['miss'], cols)]
    else:
        f = line.split()
        key = 'acc' if 'm_demand_accesses' in f[0] else 'dmiss'
        records[-1][key][int(re.search(r'controllers(\d+)\.', f[0]).group(1))] += int(f[1])

steps = log['interval_records']
same = differ = refused = 0
for i, entry in enumerate(log['way_log']):
    window = records[i * steps:(i + 1) * steps]
    acc = [sum(r['acc'][b] for r in window) for b in range(16)]
    miss = [sum(r['miss' if source == 'fetch' else 'dmiss'][b] for r in window) for b in range(16)]
    want = {str(b): c for b, c in decide(acc, miss, entry['off']).items()}
    got = {b: c for b, (c, ok) in entry['commands'].items()}
    refused += sum(not ok for _, ok in entry['commands'].values())
    if want == got and acc == entry['accesses'] and miss == entry['misses']:
        same += 1
    else:
        differ += 1
        print(f"interval {i}: replay {want} run {got}; counters equal {acc == entry['accesses']}, {miss == entry['misses']}")
if log['way_log']:
    ways = log['ways_off']
    print(f"WAY_REPLAY: intervals {len(log['way_log'])}, same {same}, differ {differ}, refused commands {refused}; "
          f"ways off per bank, time mean {sum(map(sum, ways)) / len(ways) / 16:.2f}, max {max(map(max, ways))}, at the end {ways[-1]}")

if log['fg']:
    seen = sum(map(sum, log['fg_fetches']))
    started = sum(sum(r['miss']) for r in records[:len(log['fg'])])
    # Record by record too: a count carried over from the warm-up shows in record 0
    differ_records = [k for k, f in enumerate(log['fg_fetches']) if sum(f) != sum(records[k]['miss'])]
    bad = sum(1 for row in log['fg'] for low, ramp, e1, e2, _ in row
              if not (0 <= low <= 1 and 0 <= ramp <= 1 and low + ramp <= 1 + 1e-9 and 0 <= e1 + e2 <= 1 + 1e-9))
    n = len(log['fg'])
    share = [sum(row[c][0] + row[c][1] for row in log['fg']) / n for c in range(16)]
    events = [sum(row[c][2] + row[c][3] for row in log['fg']) / n for c in range(16)]
    print(f"FG_REPLAY: records {n}, fetches seen by the controller {seen:.0f}, started by the LLC banks {started}, "
          f"records that differ {len(differ_records)} {differ_records[:5]}, "
          f"shares out of range {bad}; time at the low frequency per core {100 * min(share):.2f}..{100 * max(share):.2f}% "
          f"(mean {100 * sum(share) / 16:.2f}%), instruction share in it mean {100 * sum(events) / 16:.2f}%, "
          f"down/up pairs {sum(row[c][4] for row in log['fg'] for c in range(16)):.0f}")
