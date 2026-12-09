"""hottest-k jobs: tiles ranked by their hottest core block in that baseline's own base steady state.
usage: gen_hot.py <chip_bound dir> > jobs_hot.txt  (also writes hot_tiles.json)"""
import json, sys
from pathlib import Path
D = Path(sys.argv[1]); out = {}
for f in sorted(D.glob('work/*_base/*/base/bound_base.json')):
    a, bl = f.parts[-4].rsplit('_', 1)[0], f.parts[-3]
    st = json.load(open(f))['steady_k']
    tk = {i: max(v for k, v in st.items() if k.startswith(f'core{i}_')) for i in range(16)}
    order = sorted(tk, key=tk.get, reverse=True)
    out[f'{a}|{bl}'] = {'order': order, 'tile_k': [tk[i] for i in order]}
    for k in (1, 2, 4):
        print(f'{a} base {bl} hot{k} --vf-f 0.8 --vf-v 1.00 --vf-tiles {",".join(map(str, order[:k]))}')
json.dump(out, open(D / 'hot_tiles.json', 'w'), indent=1)
