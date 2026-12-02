"""Warm-up and end markers of a LoopPoint window, for p2_fs.py restore.

Input: lp_profile.jsonl of `p2_fs.py three lpprofile` run FROM the window's
checkpoint (lp_three_<app>_simlarge), so every marker count starts at that
checkpoint, as PcCountTracker counts in the restore run.

Each region ends at a loop branch: marker = (branch PC, how many times it had
run, all cores together, since the checkpoint). The warm-up ends at the end of
region --warmup-regions, the measurement --measure-regions later ([LP]: a
region before the simulation region warms the caches).

Run: python3 lp_marks.py <lp_profile.jsonl> -o lp_marks.json [--warmup-regions 1 --measure-regions 5]
Prints the p2_fs.py options: --warmup-marker PC:N --end-marker PC:N
"""
import argparse
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('profile', type=Path)
    ap.add_argument('-o', '--out', type=Path, required=True)
    ap.add_argument('--warmup-regions', type=int, default=1)
    ap.add_argument('--measure-regions', type=int, default=5)
    a = ap.parse_args()

    recs = []
    for line in a.profile.read_text().splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            break
        if r['region'] >= 0 and r['marker'][1]:
            recs.append(r)
    assert recs, 'no complete region with a marker'

    bounds, app = [], 0
    for r in recs:
        app += r['insts']
        total = sum(r.get('core_total_cum', []))
        bounds.append({'after_regions': r['region'] + 1, 'marker': f"{r['marker'][0]}:{r['marker'][1]}",
                       'app_insts': app, 'total_insts': total or None, 'atomic_tick': r['tick']})
    w = a.warmup_regions
    e = min(w + a.measure_regions, len(bounds))
    assert e > w, f'only {len(bounds)} regions after the checkpoint: no room after a {w}-region warm-up'
    warm, end = bounds[w - 1], bounds[e - 1]
    share = (end['app_insts'] / end['total_insts']) if end['total_insts'] else None
    out = {
        'profile': str(a.profile), 'region_insts': recs[0]['insts'],
        'warmup_regions': w, 'measure_regions': e - w,
        'warmup_marker': warm['marker'], 'end_marker': end['marker'],
        'measure_app_insts': end['app_insts'] - warm['app_insts'],
        'measure_total_insts': (end['total_insts'] - warm['total_insts']) if share else None,
        'app_share_of_all_insts': round(share, 3) if share else None,
        'short': e - w < a.measure_regions,
        'boundaries': bounds,
    }
    a.out.write_text(json.dumps(out, indent=2) + '\n')
    tot = f", all insts {out['measure_total_insts'] / 1e9:.2f}G (app share {out['app_share_of_all_insts']})" if share else ''
    print(f"warm-up {w} region(s), measure {e - w} region(s) = app insts {out['measure_app_insts'] / 1e9:.2f}G{tot}"
          + (' [ROI ends sooner]' if out['short'] else ''))
    print(f"--warmup-marker {warm['marker']} --end-marker {end['marker']}")


if __name__ == '__main__':
    main()
