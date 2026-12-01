"""Pick one representative contiguous window from a LoopPoint profile.

Input: <outdir>/lp_profile.jsonl from `p2_fs.py three lpprofile` (one record per
region of --region global user instructions, each with its global BBV).

Method ([SP] Sherwood et al., ASPLOS 2002 / SimPoint 3.0; [LP] Sabu et al.,
HPCA 2022 for the global, loop-bounded regions of a multi-threaded program):
  1. each region's BBV (instructions per basic block, all threads together),
     normalized to 1, randomly projected to --dims dimensions;
  2. k-means for k = 1..--maxk (k-means++ seeding, --restarts each), scored by
     BIC; k = the smallest k with BIC >= min + 0.9 (max - min), as SimPoint does;
  3. cluster weight = its share of the ROI's instructions; the main phase is the
     heaviest cluster, and the simpoint is its region closest to the centroid;
  4. the window: the thermal and WaFFLe runs need one contiguous stretch
     (warm-up + measurement), so among all windows of --window regions that end
     at least --tail-margin regions before ROI end (the run may go past the
     window), the default --pick mix takes the one whose phase mix (instruction
     share per cluster) is closest in L1 to the whole ROI's; for a program that
     repeats (e.g. fluidanimate's frames) that is one full period. Ties: the
     window that holds the simpoint, then the earliest. --pick phase instead
     takes the largest share of the heaviest phase, the earliest such window
     (inside one long phase all windows are alike, and the earliest is the
     cheapest to reach); use it when no window holds the whole mix, e.g. a
     program made of a few long phases (swaptions, dedup).

Output (-o select.json): start_region (the window's first region; lpsave saves
the checkpoint where the region before it ends), start_marker (that region's
end marker, checked by lpsave), cluster weights, the window's phase share and
active cores, and a one-line timeline (one letter per region, A = main phase,
lower case = fewer than half the cores active).

Run: python3 lp_select.py <lp_profile.jsonl> -o select.json [--window 10 --pick mix]
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


def load(path):
    recs = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError:   # the last line of a profile still being written
                break
    return recs


def kmeans(x, k, rng, iters=100):
    """k-means++ seeding then Lloyd. Returns labels, centers, sum of squared distances."""
    centers = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        d = np.min(((x[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        if d.sum() == 0:
            centers.append(x[rng.integers(len(x))])
        else:
            centers.append(x[rng.choice(len(x), p=d / d.sum())])
    c = np.array(centers)
    labels = np.zeros(len(x), dtype=int)
    for it in range(iters):
        d = ((x[:, None, :] - c[None]) ** 2).sum(-1)
        new = d.argmin(1)
        if it and (new == labels).all():
            break
        labels = new
        for j in range(k):
            if (labels == j).any():
                c[j] = x[labels == j].mean(0)
    sse = float(((x - c[labels]) ** 2).sum())
    return labels, c, sse


def bic(x, labels, c, sse):
    """BIC of a k-means clustering under the identical spherical Gaussian model
    (Pelleg & Moore, X-means, ICML 2000), as SimPoint scores k."""
    n, m = x.shape
    k = len(c)
    if n <= k:
        return -math.inf
    var = max(sse / (m * (n - k)), 1e-12)
    ll = 0.0
    for j in range(k):
        rn = int((labels == j).sum())
        if rn == 0:
            continue
        ll += (rn * math.log(rn) - rn * math.log(n) - rn * m / 2 * math.log(2 * math.pi * var)
               - (rn - k) / 2)
    p = (k - 1) + m * k + 1
    return ll - p / 2 * math.log(n)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('profile', type=Path)
    ap.add_argument('-o', '--out', type=Path, required=True)
    ap.add_argument('--window', type=int, default=10,
                    help='regions per window (warm-up + measurement); 10 x 200M = 2G instructions')
    ap.add_argument('--tail-margin', type=int, default=3,
                    help='regions to keep between the window end and ROI end')
    ap.add_argument('--maxk', type=int, default=10)
    ap.add_argument('--dims', type=int, default=15)
    ap.add_argument('--restarts', type=int, default=5)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--pick', choices=['phase', 'mix'], default='mix')
    a = ap.parse_args()

    recs = load(a.profile)
    full = [r for r in recs if r['region'] >= 0]
    tail = [r for r in recs if r['region'] < 0]
    assert full, 'no complete region in the profile'
    # The partial region at ROI end joins only if it is at least half a region long.
    region_len = max(r['insts'] for r in full)
    regs = full + [r for r in tail if r['insts'] >= region_len / 2]
    n = len(regs)

    pcs = sorted({pc for r in regs for pc in r['bbv']})
    col = {pc: i for i, pc in enumerate(pcs)}
    bbv = np.zeros((n, len(pcs)), dtype=np.float32)
    for i, r in enumerate(regs):
        for pc, w in r['bbv'].items():
            bbv[i, col[pc]] = w
    bbv /= np.maximum(bbv.sum(1, keepdims=True), 1)
    rng = np.random.default_rng(a.seed)
    x = bbv @ rng.uniform(-1, 1, (len(pcs), a.dims))

    insts = np.array([r['insts'] for r in regs], dtype=float)
    core = np.array([r['core_insts'] for r in regs], dtype=float)
    active = (core >= 0.25 * np.maximum(core.max(1, keepdims=True), 1)).sum(1)

    runs = {}
    for k in range(1, min(a.maxk, n) + 1):
        best = min((kmeans(x, k, rng) for _ in range(a.restarts)), key=lambda t: t[2])
        runs[k] = (best, bic(x, *best))
    scores = {k: s for k, (_, s) in runs.items() if math.isfinite(s)}   # k = n has no BIC
    scores = scores or {1: 0.0}
    lo, hi = min(scores.values()), max(scores.values())
    k = min(kk for kk, s in scores.items() if s >= lo + 0.9 * (hi - lo)) if hi > lo else 1
    (labels, centers, _), _ = runs[k]

    weight = np.array([insts[labels == j].sum() for j in range(k)]) / insts.sum()
    first = [int(np.where(labels == j)[0][0]) if (labels == j).any() else n for j in range(k)]
    # cluster letters by weight (A = heaviest); equal weights: the one met first in the ROI
    order = np.array(sorted(range(k), key=lambda j: (-round(float(weight[j]), 3), first[j])))
    letter = {int(j): chr(65 + r) for r, j in enumerate(order)}
    main_c = int(order[0])
    dist = ((x - centers[labels]) ** 2).sum(1)
    members = np.where(labels == main_c)[0]
    simpoint = int(members[dist[members].argmin()])

    w = min(a.window, n)
    last = max(n - w - a.tail_margin, 0)        # latest window start
    cands = []
    for s in range(0, last + 1):
        sl = slice(s, s + w)
        share = float(insts[sl][labels[sl] == main_c].sum() / insts[sl].sum())
        mix = np.array([insts[sl][labels[sl] == j].sum() for j in range(k)]) / insts[sl].sum()
        l1 = float(np.abs(mix - weight).sum())
        cdist = float(((x[sl].mean(0) - centers[main_c]) ** 2).sum())
        cands.append((s, share, l1, cdist))
    if a.pick == 'phase':
        s, share, l1, _ = max(cands, key=lambda t: (round(t[1], 6), -t[0]))
    else:
        s, share, l1, _ = min(cands, key=lambda t: (round(t[2], 6), not t[0] <= simpoint < t[0] + w, t[0]))
    win = slice(s, s + w)

    timeline = ''.join(letter[int(j)] if active[i] >= 8 else letter[int(j)].lower()
                       for i, j in enumerate(labels))
    out = {
        'profile': str(a.profile), 'regions': n, 'region_insts': int(region_len),
        'roi_insts': int(insts.sum()), 'k': k, 'bic': {str(kk): round(v, 1) for kk, v in scores.items()},
        'weights': {letter[int(j)]: round(float(weight[j]), 4) for j in order},
        'simpoint_region': simpoint, 'pick': a.pick, 'window_regions': w,
        'tail_margin': a.tail_margin, 'start_region': s,
        'start_marker': ({'marker': regs[s - 1]['marker'], 'tick': regs[s - 1]['tick']} if s > 0 else None),
        'window_main_phase_share': round(share, 4), 'window_mix_l1': round(l1, 4),
        'window_active_cores_mean': round(float(active[win].mean()), 2),
        'roi_active_cores_mean': round(float((active * insts).sum() / insts.sum()), 2),
        'window_contains_simpoint': s <= simpoint < s + w,
        'timeline': timeline[:s] + '[' + timeline[win] + ']' + timeline[s + w:],
        'labels': [letter[int(j)] for j in labels],
    }
    a.out.write_text(json.dumps(out, indent=2) + '\n')
    print(f"regions={n} k={k} weights={out['weights']} simpoint={simpoint} "
          f"window={s}..{s + w - 1} main_share={share:.2f} active={out['window_active_cores_mean']}"
          f"/16 (ROI {out['roi_active_cores_mean']})")
    print('timeline ' + out['timeline'])


if __name__ == '__main__':
    main()
