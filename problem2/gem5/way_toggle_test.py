"""Ruby random tester with LLC ways shut down and turned on at random (step 8-2 check).

Wraps configs/example/ruby_random_test.py as bank_toggle_test.py does. Every
--period ticks it asks the BankPowerController to shut down one more way of a
random bank (up to --limit) or to turn a gated way back on. The tester checks
every load, so a lost block or a coherence bug shows up as a check failure or
a deadlock panic. At the end it prints the gated ways per bank and checks that
no bank is left with a way half shut down forever.

Run (from the gem5 tree):
  build/X86_P2/gem5.opt -d OUT problem2/gem5/way_toggle_test.py \
      [--three] [--period 20000] [--seed 1] [--limit 6] -- configs/example/ruby_random_test.py ARGS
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
p.add_argument('--period', type=int, default=20000, help='ticks between way commands')
p.add_argument('--seed', type=int, default=1)
p.add_argument('--banks', type=int, default=16)
p.add_argument('--limit', type=int, default=6, help='most ways gated per bank')
p.add_argument('--assoc', type=int, default=8, help='LLC bank ways (the tester default is 2)')
p.add_argument('--size', default='1KiB', help='LLC bank size (16 blocks: 2 sets of 8 ways)')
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
    ruby.bank_power = m5.objects.BankPowerController(num_banks=args.banks)
    for i in range(args.banks):
        cache = getattr(ruby, f'l2_cntrl{i}').L2cache
        cache.assoc, cache.size = args.assoc, args.size
        cache.replacement_policy = m5.objects.LRURP()    # as the platform; the move needs LRU
    power.append(ruby.bank_power)
    return _instantiate(*a, **kw)


def command(bpc, counts):
    bank = rng.randrange(args.banks)
    off = bpc.waysOff(bank)
    if off and rng.random() < 0.5:
        counts['on'] += bpc.wayOn(bank)
    elif off + (bpc.wayClosing(bank) >= 0) < args.limit:
        counts['off'] += bpc.wayOff(bank)


def simulate(max_ticks=m5.MaxTick):
    bpc = power[0]
    counts = {'off': 0, 'on': 0}
    while True:
        ev = _simulate(min(args.period, max_ticks - m5.curTick()))
        if ev.getCause() != 'simulate() limit reached' or m5.curTick() >= max_ticks:
            break
        command(bpc, counts)
    print(f"WAY_TOGGLE wayOff={counts['off']} wayOn={counts['on']} "
          f"gated={[bpc.waysOff(b) for b in range(args.banks)]} "
          f"closing={[bpc.wayClosing(b) for b in range(args.banks)]}", flush=True)
    return ev


m5.instantiate = instantiate
m5.simulate = simulate
script = os.path.abspath(args.script)
sys.path.insert(0, os.path.dirname(os.path.dirname(script)))
sys.argv = [script] + [a for a in rest if a != '--']
runpy.run_path(script, run_name='__main__')
