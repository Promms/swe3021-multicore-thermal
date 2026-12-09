"""Collect work/<app>_<pol>/<tag>/bound_<tag>.json -> summary.json and printed rows.
Per run: steady peak / area mean (own steady state at the rule pass), transient
peak (hottest block over all records of the last pass, from that steady) and
transient area mean (mean over records). d = variant - same policy's base;
dB = variant - base policy's base (WaFFLe + variant vs base)."""
import json, sys
from pathlib import Path
import numpy as np
D = Path.home() / 'projects/swe3021-toolchain/p2check/bound_hotspot'
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
PARTS = ['l2', 'lsu', 'mmu', 'exu', 'ren', 'ifu', 'rest']
C = 273.15


def load(a, p, tag):
    f = D / 'work' / f'{a}_{p}' / tag / f'bound_{tag}.json'
    return json.load(open(f)) if f.exists() else None


def metrics(r):
    s = r['steady_k']
    hot = r['steady_peak_block']
    tile = hot.split('_')[0] if hot.startswith('core') else None
    m = {'converged': r['converged'], 'passes': r['passes'], 'sp': r['steady_peak_k'] - C, 'sblk': hot,
         'sa': r['steady_amean_k'] - C, 'tp': r['tr_peak_k'] - C, 'tblk': r['tr_peak_block'], 'ta': r['tr_amean_mean_k'] - C,
         'saved_w': r['saved_dyn_w'], 'total_w': sum(r['avg_power_w'].values())}
    # ren vs neighbours on the tile holding the steady peak, and over all tiles
    if tile:
        ren = s[f'{tile}_ren']
        m['ren_minus_exu'] = ren - s[f'{tile}_exu']
        m['ren_minus_next'] = ren - max(s[f'{tile}_{u}'] for u in PARTS if u != 'ren')
    m['tile_power_w'] = [sum(r['avg_power_w'][f'core{t}_{u}'] for u in PARTS) for t in range(16)]
    return m


def table(tags):
    out = {}
    for a in APPS:
        for p in ['base', 'waffle']:
            ref, bb = load(a, p, 'base'), load(a, 'base', 'base')
            for tag in tags:
                r = load(a, p, tag)
                if not r or not ref:
                    continue
                m, m0, mb = metrics(r), metrics(ref), metrics(bb)
                for k in ['sp', 'sa', 'tp', 'ta']:
                    m['d_' + k] = m[k] - m0[k]; m['dB_' + k] = m[k] - mb[k]
                out[(a, p, tag)] = m
    return out


if __name__ == '__main__':
    tags = sys.argv[1:]
    t = table(tags)
    json.dump({'|'.join(k): v for k, v in t.items()}, open(D / 'summary_partial.json', 'w'), indent=1)
    for tag in tags:
        for p in ['base', 'waffle']:
            rows = [(a, t[(a, p, tag)]) for a in APPS if (a, p, tag) in t]
            if not rows:
                continue
            print(f'== {tag} {p}')
            for a, m in rows:
                print(f"{a:14s} conv {m['converged']!s:5} sp {m['sp']:.2f} ({m['d_sp']:+.2f}) sa {m['sa']:.2f} ({m['d_sa']:+.2f}) "
                      f"tp {m['tp']:.2f} ({m['d_tp']:+.2f}) ta {m['ta']:.2f} ({m['d_ta']:+.2f}) blk {m['sblk']}/{m['tblk']} "
                      f"dB_sp {m['dB_sp']:+.2f} saved {m['saved_w']:.2f} W")
            for k in ['d_sp', 'd_sa', 'd_tp', 'd_ta']:
                v = [m[k] for _, m in rows]
                print(f'  {k}: mean {np.mean(v):+.2f} min {min(v):+.2f} (n={len(v)})')
