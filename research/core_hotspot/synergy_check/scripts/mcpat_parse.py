"""Parse McPAT print_level-5 output: {heading: {Runtime Dynamic, Peak Dynamic, ...}} summed over
the 16 cores (headings below 'Core:' only). Same parser as width_power/scripts/mcpat_vars.py."""
import re

SUBS = ['Renaming Unit', 'Execution Unit', 'Register Files', 'Integer RF', 'Floating Point RF',
        'Instruction Scheduler', 'Instruction Window', 'FP Instruction Window', 'ROB',
        'Integer ALUs (Count: 4 )', 'Floating Point Units (FPUs) (Count: 2 )', 'Complex ALUs (Mul/Div) (Count: 1 )',
        'Results Broadcast Bus', 'Int Front End RAT with 0 internal checkpoints',
        'FP Front End RAT with 0 internal checkpoints', 'Free List', 'FP Free List', 'Int Retire RAT', 'FP Retire RAT',
        'Instruction Decoder', 'Instruction Fetch Unit', 'Load Store Unit', 'Memory Management Unit']


def parse(text, ncores=16):
    out, cur, vals = {}, None, {}

    def flush():
        if cur in SUBS and vals:
            d = out.setdefault(cur, {'n': 0, 'Runtime Dynamic': 0.0, 'Peak Dynamic': 0.0, 'Leakage': 0.0})
            d['n'] += 1
            d['Runtime Dynamic'] += vals.get('Runtime Dynamic', 0.0)
            d['Peak Dynamic'] += vals.get('Peak Dynamic', 0.0)
            d['Leakage'] += vals.get('Subthreshold Leakage', 0.0) + vals.get('Gate Leakage', 0.0)
    for line in text.splitlines():
        s = line.strip()
        m = re.fullmatch(r'(Peak Dynamic|Subthreshold Leakage|Gate Leakage|Runtime Dynamic)\s*=\s*(\S+)\s+W', s)
        if m:
            vals[m.group(1)] = float(m.group(2))
            continue
        if s and '=' not in s and not s.startswith('*'):
            # a heading ('Execution Unit:', also 'L2' printed without colon after the bus)
            flush()
            cur, vals = s.rstrip(':').strip(), {}
    flush()
    for k, d in out.items():
        assert d['n'] == ncores, (k, d['n'])
    return out
