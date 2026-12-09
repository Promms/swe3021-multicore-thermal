"""Check that the result-bus number is McPAT's bus, not the L2 block printed after it (the
synergy_check parser bug). McPAT print_level-5 'Results Broadcast Bus' runtime of core0..15 vs
(a) cdb accesses x per-access energy of the debug build (EXUDBG) / record time and (b) the energy
model's cdb_* coefficients, and vs the 'L2' runtime that follows it.
usage: bus_check.py <out.txt> <mcpat.xml> <model.json>"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'projects/swe3021-multicore-thermal'))
import problem2.p2_energy as E
text = open(sys.argv[1]).read().splitlines()
_, st = E.read_stats(sys.argv[2]); m = json.load(open(sys.argv[3]))
bus, l2, cur = [], [], None
for ln in text:
    s = ln.strip()
    if s.startswith('Results Broadcast Bus:'): cur = 'bus'
    elif s == 'L2' or s.startswith('L2:'): cur = 'l2'
    elif s.endswith(':') and '=' not in s: cur = None
    mm = re.fullmatch(r'Runtime Dynamic = (\S+) W', s)
    if mm and cur == 'bus': bus.append(float(mm.group(1))); cur = None
    elif mm and cur == 'l2': l2.append(float(mm.group(1))); cur = None
cyc = E.cycles_of(st); t = cyc / m['cycles'] * m['seconds']
EA = {'cdb_alu_accesses': 8.65474e-11 + 1.51955e-11, 'cdb_mul_accesses': 9.50601e-11 + 1.62595e-11,
      'cdb_fpu_accesses': 1.08433e-10 + 2.19328e-11}
rows = []
for i in range(16):
    c = f'system.core{i}'
    a = sum(st[(c, k)] * e for k, e in EA.items()) / t
    b = sum(st[(c, k)] * m['energy'][f'core*/{k}'][4] for k in EA) / t
    rows.append((i, bus[i], a, b, l2[i] if i < len(l2) else None))
for r in rows[:4]: print('core %d mcpat_bus %.4f  dbg %.4f  model %.4f  L2 %s' % r)
print('max |mcpat-model|/mcpat', max(abs(r[1] - r[3]) / r[1] for r in rows if r[1]), 'max |mcpat-dbg|/mcpat', max(abs(r[1] - r[2]) / r[1] for r in rows if r[1]), 'max L2/bus', max(r[4] / r[1] for r in rows if r[1]))
