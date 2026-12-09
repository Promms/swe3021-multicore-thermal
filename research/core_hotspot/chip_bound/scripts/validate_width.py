"""Post-processing prediction vs gem5-measured d steady peak for the static-width runs (R4, I4, RI4).

prediction: issue_width/bound/summary_mcp.json (width-8 HF runs, dynamic power of ren / exu x ratio,
            same bound loop, no cycle or event change).
measured:   issue_width/summary_runs.json (gem5 run at that width -> per-event model -> same ratio case
            -> same thermal loop); d = run - width-8 run, steady peak.
usage: validate_width.py <core_hotspot dir> <out.json>"""
import json, sys
from pathlib import Path
B = Path(sys.argv[1])
pred = json.load(open(B / 'issue_width/bound/summary_mcp.json'))
runs = json.load(open(B / 'issue_width/summary_runs.json'))['rows']
APPS = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine']
PAIRS = [('R4', 'cons', 'renG4phys'), ('I4', 'mcpR', 'exuI4dyn'), ('I4', 'full', 'exuI4full'),
         ('RI4', 'mcpR', 'renexuRI4dyn'), ('RI4', 'full', 'renexuRI4full'),
         ('R4', 'model', None), ('I4', 'model', None), ('RI4', 'model', None)]
out = []
for cfg, case, tag in PAIRS:
    for a in APPS:
        r, b = runs[f'{a}|{cfg}|{case}'], runs[f'{a}|8|{case}' if f'{a}|8|{case}' in runs else f'{a}|8|model']
        meas = r['sp'] - b['sp']
        p = pred[tag]['per_app'][a][0] if tag else 0.0
        mod = runs[f'{a}|{cfg}|model']['sp'] - runs[f'{a}|8|model']['sp']
        out.append({'cfg': cfg, 'case': case, 'pred_tag': tag, 'app': a, 'pred_k': p, 'meas_k': meas,
                    'err_k': meas - p, 'model_part_k': mod, 'cycles_pct': 100 * (r['cyc'] / b['cyc'] - 1),
                    'blk_meas': r['sblk']})
json.dump(out, open(sys.argv[2], 'w'), indent=1)
print('| config | case (prediction tag) | pred K (4-app) | measured K | error K mean (min / max app) | rel. error % | measured event-only part K | cycles % |')
print('| --- | --- | --- | --- | --- | --- | --- | --- |')
for cfg, case, tag in PAIRS:
    xs = [o for o in out if o['cfg'] == cfg and o['case'] == case]
    m = lambda k: sum(o[k] for o in xs) / len(xs)
    e = [o['err_k'] for o in xs]
    rel = 100 * m('err_k') / m('pred_k') if tag else float('nan')
    print(f"| {cfg} | {case} ({tag or 'no change predicted'}) | {m('pred_k'):+.2f} | {m('meas_k'):+.2f} | {m('err_k'):+.2f} ({min(e):+.2f} / {max(e):+.2f}) | "
          f"{'' if not tag else f'{rel:+.0f}'} | {m('model_part_k'):+.2f} | {m('cycles_pct'):+.2f} |")
