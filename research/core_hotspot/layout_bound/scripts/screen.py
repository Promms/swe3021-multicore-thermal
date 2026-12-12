"""layout_bound screening: lin.py (own steady state, linearised leakage) for layout variants over all baselines.

  python3 screen.py <out.jsonl> <variants.json> [--only bl=corr,r=0.14,pol=base]
variants.json: {"<name>": spec} ; spec may use "scale": {"HOT": f} / {"HOTCORE": f} = the baseline's hottest block kind
(any block) / hottest core-part kind (exu, ren, lsu, mmu, ...), resolved per baseline.
Baselines: c6_gating/work/<app>_<pol>/<bl>_r<r>/base/bound_base.json (converged only).
"""
import json, sys, os, itertools
from pathlib import Path
from multiprocessing import Pool
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lin, layout as L

C6 = Path.home() / 'projects/swe3021-toolchain/p2check/c6_gating/work'
APPS = 'blackscholes bodytrack canneal dedup fluidanimate freqmine streamcluster swaptions'.split()


def baselines(only=None):
    out = []
    for a, pol, bl, r in itertools.product(APPS, ('base', 'waffle'), ('stock', 'corr'), ('0.10', '0.14', '0.15')):
        key = dict(app=a, pol=pol, bl=bl, r=r)
        if only and any(key[k] != v for k, v in only.items()):
            continue
        p = C6 / f'{a}_{pol}/{bl}_r{r}/base/bound_base.json'
        if p.exists() and json.load(open(p))['converged']:
            out.append((key, str(p)))
    return out


def kind(b):
    return b.split('_', 1)[1] if b.startswith('core') else ''.join(c for c in b if not c.isdigit())


def resolve(spec, T0):
    spec = json.loads(json.dumps(spec))
    sc = spec.get('scale') or {}
    hot = kind(max(T0, key=T0.get))
    hc = kind(max((b for b in T0 if b.startswith('core')), key=T0.get))
    new = {}
    for k, f in sc.items():
        new[{'HOT': hot, 'HOTCORE': hc}.get(k, k)] = f
    spec['scale'] = new
    return spec, hot, hc


def job(args):
    name, spec, key, path = args
    b = lin.Base(path)
    s, hot, hc = resolve(spec, b.T0)
    try:
        o = lin.steady(b, s, perm=spec.get('perm'))
    except AssertionError as e:
        return dict(key, variant=name, error=str(e))
    return dict(key, variant=name, base_peak=b.d['steady_peak_k'], base_block=b.d['steady_peak_block'], hot=hot, hotcore=hc,
                peak=o['peak_k'], block=o['peak_block'], d=o['peak_k'] - b.d['steady_peak_k'], iters=o['iters'])


if __name__ == '__main__':
    out, vfile = sys.argv[1], sys.argv[2]
    only = None
    if len(sys.argv) > 3 and sys.argv[3] == '--only':
        only = dict(x.split('=') for x in sys.argv[4].split(','))
    V = json.load(open(vfile))
    jobs = [(n, s, k, p) for n, s in V.items() for k, p in baselines(only)]
    with Pool(int(os.environ.get('NJ', 16))) as pool, open(out, 'w') as f:
        for r in pool.imap_unordered(job, jobs, chunksize=2):
            f.write(json.dumps(r) + '\n')
    print(len(jobs), 'done')
