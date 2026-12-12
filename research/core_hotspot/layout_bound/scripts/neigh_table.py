"""Neighbour table of tile 9 (an interior tile) blocks for a layout: shared edge length and the neighbour's
power density (corr, r 0.14, base policy, 8-app mean of the run's average power).
  python3 neigh_table.py <layout spec json> <out.md> [<flp out>]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, layout as L, screen

spec = L.load_spec(sys.argv[1])
blocks, smap, a = L.floorplan(lin.TABLE['area_mm2'], spec)
if len(sys.argv) > 3:
    L.write_flp(sys.argv[3], blocks)
nb = L.neighbours(blocks)
bases = [lin.Base(p) for k, p in screen.baselines({'pol': 'base', 'bl': 'corr', 'r': '0.14'})]
geo = {b['name']: b for b in blocks}
def dens(n):
    orig = n.rsplit('_s', 1)[0] if '_s' in n.split('_')[-1] else n
    share = dict(smap.get(orig, [(orig, 1.0)]))[n]
    ar = geo[n]['width_m'] * geo[n]['height_m'] * 1e6
    return sum(b.P[orig] for b in bases) / len(bases) * share / ar
def short(n):
    return n
L_ = [f'# 이웃 표: tile 9 (가운데 tile), layout `{Path(sys.argv[1]).name}`', '',
      '밀도 = 블록 평균 전력 / 면적(W/mm², corr r 0.14 base 8앱 평균). 이웃 = 변을 맞댄 블록, 괄호는 맞댄 길이 mm.', '',
      '| 블록 | 크기 mm (w×h) | 밀도 | 이웃 (맞댄 길이 mm, 밀도) |', '| --- | --- | --- | --- |']
for n in sorted(geo):
    if not (n.startswith('core9_') or n in ('llc9', 'router9') or n.startswith('llc9_') or n.startswith('router9_')):
        continue
    g = geo[n]
    nbs = sorted(nb[n].items(), key=lambda x: -x[1])
    L_.append(f"| {n} | {g['width_m']*1e3:.2f}×{g['height_m']*1e3:.2f} | {dens(n):.2f} | " +
              ', '.join(f"{m} ({l*1e3:.2f}, {dens(m):.2f})" for m, l in nbs) + ' |')
Path(sys.argv[2]).write_text('\n'.join(L_) + '\n')
print('\n'.join(L_))
