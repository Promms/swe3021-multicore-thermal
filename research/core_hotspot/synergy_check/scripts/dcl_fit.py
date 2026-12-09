"""Comparator energy vs width from the dcl_mcpat.sh runs.

usage: dcl_fit.py <dcl dir (…/dcl/<app>_<dump>)> <mcpat.xml of that record> <out.json>
P_DCL(bits) = (ren(W8) - ren(W2)) * 168 / 162   (chip, W; 168 / 6 comparators per RAT read)
E_dcl per RAT read (J) = P_DCL * t / (sum over cores of rename_reads + fp_rename_reads)
Fit e(bits) = a * bits + b on the runs, ratio r(bits) = e(bits) / e(40) (40 = log2(168 phys regs) + 32).
"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcpat_parse import parse
import xml.etree.ElementTree as ET

d, xml, out = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
root = ET.parse(xml)
reads = sum(float(s.get('value')) for c in root.iter('component') if re.fullmatch(r'system\.core\d+', c.get('id') or '')
            for s in c.findall('stat') if s.get('name') in ('rename_reads', 'fp_rename_reads'))
cyc = next(float(s.get('value')) for c in root.iter('component') if c.get('id') == 'system.core0'
           for s in c.findall('stat') if s.get('name') == 'total_cycles')
clock = next(float(p.get('value')) for c in root.iter('component') if c.get('id') == 'system.core0'
             for p in c.findall('param') if p.get('name') == 'clock_rate') * 1e6
t = cyc / clock
rows = []
for n in sorted({int(p.name[1:].split('_')[0]) for p in d.glob('p*_w*')}):
    r8 = parse((d / f'p{n}_w8' / 'out.txt').read_text())['Renaming Unit']['Runtime Dynamic']
    r2 = parse((d / f'p{n}_w2' / 'out.txt').read_text())['Renaming Unit']['Runtime Dynamic']
    bits = (n - 1).bit_length() + 32
    p_dcl = (r8 - r2) * 168 / 162
    rows.append({'phy_regs': n, 'compare_bits': bits, 'ren_w8_W': r8, 'ren_w2_W': r2, 'p_dcl_W': p_dcl,
                 'e_dcl_per_read_J': p_dcl * t / reads, 'e_cmp_J': p_dcl * t / reads / 168})
ref = next(r for r in rows if r['compare_bits'] == 40)
xs = [r['compare_bits'] for r in rows]; ys = [r['e_cmp_J'] for r in rows]
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); b = my - a * mx
fit = {'a_J_per_bit': a, 'b_J': b, 'max_rel_resid': max(abs(a * x + b - y) / y for x, y in zip(xs, ys))}
ratio = {str(k): (a * k + b) / ref['e_cmp_J'] for k in (4, 5, 6, 8, 40)}
ratio_prop = {str(k): k / 40 for k in (4, 5, 6, 8)}
json.dump({'record': str(d), 'rat_reads': reads, 'time_s': t, 'ren_w8_chip_W': ref['ren_w8_W'], 'rows': rows,
           'ref_bits40': ref, 'fit': fit, 'r_fit': ratio, 'r_prop': ratio_prop}, open(out, 'w'), indent=1)
print(json.dumps({'ref': ref, 'fit': fit, 'r_fit': ratio}, indent=1))
