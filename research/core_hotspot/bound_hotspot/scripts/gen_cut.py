"""Write candidate-2 job lines (stdout) for runs.sh.
usage: gen_cut.py SPEC...   SPEC = <unit>:<X percent>:<all|thr>[:spread], e.g. ren:50:all
thr tiles: tiles whose hottest core block in the run's own base steady state
(tag base of the same policy) is >= that steady peak - 2 K (thr) or - 0.5 K (thr05)."""
import json, sys
from pathlib import Path
D = Path.home() / 'projects/swe3021-toolchain/p2check/bound_hotspot'
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
for spec in sys.argv[1:]:
    f = spec.split(':'); unit, x, which = f[0], int(f[1]), f[2]; spread = len(f) > 3
    for a in APPS:
        for p in ['base', 'waffle']:
            tag = f"{'spread_' if spread else ''}{unit}{x}_{which}"
            opts = f'--cut-{unit} {x / 100}'
            if which.startswith('thr'):
                margin = {'thr': 2.0, 'thr05': 0.5}[which]
                b = json.load(open(D / 'work' / f'{a}_{p}' / 'base' / 'bound_base.json'))
                s, pk = b['steady_k'], b['steady_peak_k']
                tiles = [t for t in range(16) if max(v for n, v in s.items() if n.startswith(f'core{t}_')) >= pk - margin]
                if not tiles:      # empty --cut-tiles would mean all tiles in bound.py
                    print(f'# {a} {p} {tag}: no core tile within {margin} K of the peak, skipped', file=sys.stderr)
                    continue
                opts += ' --cut-tiles ' + ','.join(map(str, tiles))
            if spread:
                opts += ' --spread'
            print(a, p, tag, opts)
