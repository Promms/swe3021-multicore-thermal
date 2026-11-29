"""Step 5 differential check for a p2_fs.py --policy run.

Reads the per-interval counters from stats.txt, or for a --trace run from the
power records in power.txt.gz summed per T (parsed here, not by p2_fs.py),
feeds them to a fresh P1Policy or P2Policy, and compares every decision with
the actions the run logged in policy.json. Intervals the run skipped (a bank
was OFFING or ONING) are skipped here too. Also checks IPC protection: after
an interval with degradation >= delta the policy only turns a bank on.
Run: python3 policy_replay.py <outdir> p1|p2
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gdp_policy import Mesh, P1Policy, P2Policy

BANK = re.compile(r'ruby_system\.(l3_controllers|l2_controllers)(\d+)\.L2cache\.m_demand_accesses\s+(\d+)')
INSTS = re.compile(r'cores\d+\.core\.commitStats0\.numInsts\s+(\d+)')
SIMTICKS = re.compile(r'^simTicks\s+(\d+)')
CYCLE_TICKS = round(1e12 / 3e9)   # as p2_fs.py: IPC is per elapsed cycle of the nominal clock


def dumps(path):
    dump = None
    for line in open(path):
        if 'Begin Simulation Statistics' in line:
            dump = {'banks': {}, 'insts': 0, 'ticks': 0}
        elif 'End Simulation Statistics' in line:
            yield [dump['banks'][b] for b in range(16)], dump['insts'] / (dump['ticks'] / CYCLE_TICKS)
        elif dump is not None:
            if m := BANK.search(line):
                dump['banks'][int(m.group(2))] = int(m.group(3))
            elif m := INSTS.search(line):
                dump['insts'] += int(m.group(1))
            elif m := SIMTICKS.search(line):
                dump['ticks'] = int(m.group(1))


def trace_windows(out):
    """--trace runs: sum the power records of each T as p2_fs.trace_window does."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from problem2.p2_mcpat import parse_dumps
    meta = json.load(open(os.path.join(out, 'trace.json')))
    steps = meta['interval_cycles'] // meta['trace_cycles']
    records, _ = parse_dumps(os.path.join(out, 'power.txt.gz'))
    ruby = 'board.cache_hierarchy.ruby_system.'
    for t in range(len(records) // steps):
        window = records[t * steps:(t + 1) * steps]
        total = lambda key: sum(r.get(key, 0) for r in window)
        accesses = [int(total(f'{ruby}l3_controllers{b}.L2cache.m_demand_accesses')) for b in range(16)]
        insts = sum(total(f'board.processor.cores{c}.core.commitStats0.numInsts') for c in range(16))
        yield accesses, insts / (steps * meta['trace_cycles'])


out, name = sys.argv[1], sys.argv[2]
log = json.load(open(os.path.join(out, 'policy.json')))
if os.path.exists(os.path.join(out, 'trace.json')):
    stats = list(trace_windows(out))
else:
    stats = list(dumps(os.path.join(out, 'stats.txt')))
policy = (P1Policy if name == 'p1' else P2Policy)(Mesh(4, 4))
same = differ = busy = protected = 0
for entry, (accesses, ipc) in zip(log, stats):
    if entry.get('busy'):
        busy += 1
        continue
    ref = policy.reference_ipc
    action = policy.step(accesses, ipc)
    got = [action.kind, action.bank, action.target] if action else None
    if got == entry.get('action') and accesses == entry['accesses']:
        same += 1
    else:
        differ += 1
        print(f"T{entry['interval']}: replay {got} run {entry.get('action')}")
    if ref is not None and (ref - ipc) / ref >= policy.delta:
        protected += 1
        if got and got[0] != 'on':
            print(f"T{entry['interval']}: IPC protection broken: {got}")
            differ += 1
print(f'POLICY_REPLAY {name}: intervals {len(log)} (stats dumps {len(stats)}), '
      f'same {same}, differ {differ}, busy {busy}, degraded {protected}')

# Isolation: a bank that was OFF at the end of interval i-1 and was not turned
# on then stayed OFF for all of interval i, so it must have 0 LLC accesses.
checked = leaked = 0
for prev, (accesses, _) in zip(log, stats[1:]):
    act = prev.get('action')
    turned_on = act[1] if act and act[0] == 'on' else None
    for b in range(16):
        if prev['states'][b] == 2 and b != turned_on:
            checked += 1
            if accesses[b]:
                leaked += 1
                print(f"T{prev['interval'] + 1}: off bank {b} has {accesses[b]} accesses")
print(f'ISOLATION {name}: off bank-intervals {checked}, with accesses {leaked}')
