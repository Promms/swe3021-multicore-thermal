"""Ruby random tester with LLC banks turned off and on at random (step 3 check).

Wraps configs/example/ruby_random_test.py. Adds a BankPowerController and,
every --period ticks, asks it to turn a random bank off (to a random target)
or turn an off bank back on. The tester checks every load, so a coherence or
remap bug shows up as a check failure or a deadlock panic.

Run (from the gem5 tree):
  build/X86_P2/gem5.opt -d OUT problem2/gem5/bank_toggle_test.py \
      [--three] [--period 20000] [--seed 1] -- configs/example/ruby_random_test.py ARGS
"""
import argparse
import os
import random
import runpy
import sys

import m5
import m5.defines
import m5.objects

p = argparse.ArgumentParser()
p.add_argument('--three', action='store_true', help='MESI_Three_Level (default Two_Level)')
p.add_argument('--period', type=int, default=20000, help='ticks between power commands')
p.add_argument('--seed', type=int, default=1)
p.add_argument('--banks', type=int, default=16)
p.add_argument('--migrate', action='store_true', help='move blocks (step 4) instead of writing back')
p.add_argument('--hold-requests', action='store_true',
               help='hold every L1 request to a bank while it turns off (GDP 4.1.1)')
p.add_argument('script')
args, rest = p.parse_known_args()

if args.three:
    m5.defines.buildEnv['PROTOCOL'] = 'MESI_Three_Level'
    # configs/ruby/Ruby.py falls back to the generic Directory_Controller name
    m5.objects.Directory_Controller = m5.objects.MESI_Three_Level_Directory_Controller
    # The flush check hits a known deadlock (docs/GEM5_KNOWN_ISSUES.md 0.2)
    _T = m5.objects.RubyTester

    class NoFlushTester(_T):
        def __init__(self, **kw):
            kw['check_flush'] = False
            super().__init__(**kw)

    m5.objects.RubyTester = NoFlushTester

rng = random.Random(args.seed)
_instantiate = m5.instantiate
_simulate = m5.simulate
power = []


def instantiate(*a, **kw):
    ruby = m5.objects.Root.getInstance().system.ruby
    ruby.bank_power = m5.objects.BankPowerController(num_banks=args.banks,
                                                     migrate=args.migrate,
                                                     hold_requests=args.hold_requests)
    power.append(ruby.bank_power)
    return _instantiate(*a, **kw)


def command(bpc, counts):
    states = [bpc.bankState(b) for b in range(args.banks)]
    off = [b for b in range(args.banks) if states[b] == 2]
    if off and rng.random() < 0.5:
        if bpc.turnOn(rng.choice(off)):
            counts['on'] += 1
        return
    targets = {bpc.targetOf(b) for b in range(args.banks) if states[b] != 0}
    victims = [b for b in range(args.banks) if states[b] == 0 and b not in targets]
    if not victims:
        return
    v = rng.choice(victims)
    ts = [b for b in range(args.banks) if states[b] == 0 and b != v]
    if ts and bpc.turnOff(v, rng.choice(ts)):
        counts['off'] += 1


def simulate(max_ticks=m5.MaxTick):
    bpc = power[0]
    counts = {'off': 0, 'on': 0}
    while True:
        ev = _simulate(min(args.period, max_ticks - m5.curTick()))
        if ev.getCause() != 'simulate() limit reached' or m5.curTick() >= max_ticks:
            break
        command(bpc, counts)
    states = [bpc.bankState(b) for b in range(args.banks)]
    print(f"BANK_TOGGLE turnOff={counts['off']} turnOn={counts['on']} "
          f"final_states={states}", flush=True)
    return ev


m5.instantiate = instantiate
m5.simulate = simulate
script = os.path.abspath(args.script)
sys.path.insert(0, os.path.dirname(os.path.dirname(script)))
sys.argv = [script] + [a for a in rest if a != '--']
runpy.run_path(script, run_name='__main__')
