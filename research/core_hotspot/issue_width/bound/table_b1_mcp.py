"""McPAT-ratio estimates on the HF base runs (no cycle change): issue / rename+issue width."""
import json
from pathlib import Path
P = Path.home() / 'projects/swe3021-toolchain/p2check'
APPS = ['blackscholes', 'bodytrack', 'canneal', 'dedup', 'fluidanimate', 'freqmine', 'streamcluster', 'swaptions']
A4 = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine']
TAGS = {'renG6phys': 'rename 6, conservative gating (ren x 0.805)', 'renG4phys': 'rename 4, conservative gating (ren x 0.610)',
        'exuI6dyn': 'issue 6, McPAT exu dyn x 0.900', 'exuI6full': 'issue 6, McPAT exu dyn + leak 0.937 + area 0.819',
        'exuI4dyn': 'issue 4, McPAT exu dyn x 0.800', 'exuI4full': 'issue 4, McPAT exu dyn + leak 0.884 + area 0.685',
        'renexuRI6dyn': 'rename+issue 6, McPAT ren x 0.661, exu x 0.900', 'renexuRI6full': 'rename+issue 6, McPAT dyn + leak + area (ren, exu)',
        'renexuRI4dyn': 'rename+issue 4, McPAT ren x 0.418, exu x 0.800', 'renexuRI4full': 'rename+issue 4, McPAT dyn + leak + area (ren, exu)',
        'mcpI6dyn': 'issue 6, McPAT literal: all 5 units dyn (incl. IFU buffer artifact)', 'mcpI6full': 'issue 6, McPAT literal: all units dyn + leak + area',
        'mcpI4dyn': 'issue 4, McPAT literal: all 5 units dyn', 'mcpI4full': 'issue 4, McPAT literal: all units dyn + leak + area',
        'mcpRI6dyn': 'rename+issue 6, McPAT literal all units dyn', 'mcpRI6full': 'rename+issue 6, McPAT literal all units dyn + leak + area',
        'mcpRI4dyn': 'rename+issue 4, McPAT literal all units dyn', 'mcpRI4full': 'rename+issue 4, McPAT literal all units dyn + leak + area'}
out = {}
L = ['| tag | meaning | d steady peak K, 8-app mean (best) | d transient K, 8-app | d steady K, 4-app mean | chip d W (4-app) | peak block after (swaptions, bodytrack, blackscholes, freqmine) |',
     '| --- | --- | --- | --- | --- | --- | --- |']
for t, desc in TAGS.items():
    rows = {}
    for a in APPS:
        ref = json.load(open(P / f'bound_hotspot/work/{a}_base/base/bound_base.json'))
        b = json.load(open(P / f'issue_width/bound/work/{a}_base/{t}/bound_{t}.json'))
        assert b['converged']
        rows[a] = (b['steady_peak_k'] - ref['steady_peak_k'], b['tr_peak_k'] - ref['tr_peak_k'],
                   sum(b['avg_power_w'].values()) - sum(ref['avg_power_w'].values()), b['steady_peak_block'])
    m = lambda i, s=APPS: sum(rows[a][i] for a in s) / len(s)
    out[t] = {'dK8': m(0), 'dT8': m(1), 'dK4': m(0, A4), 'dW4': m(2, A4), 'per_app': rows}
    L.append(f"| {t} | {desc} | {m(0):+.2f} ({min(r[0] for r in rows.values()):+.2f}) | {m(1):+.2f} | {m(0, A4):+.2f} | {m(2, A4):+.2f} | {', '.join(rows[a][3] for a in A4)} |")
json.dump(out, open(P / 'issue_width/bound/summary_mcp.json', 'w'), indent=1)
open(P / 'issue_width/bound/table_mcp.md', 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
