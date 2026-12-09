"""Quick view of acct/*.json (exu_acct.py output)."""
import json, sys
from pathlib import Path
D = Path(sys.argv[1])
for f in sorted(D.glob('*.json')):
    r = json.load(open(f)); c = r['issued_classes']
    fp = {k: v for k, v in c.items() if k.startswith(('Float', 'Simd', 'Bf16')) and 'Mem' not in k and v}
    tot = sum(fp.values()); allops = sum(c.values())
    print(r['app'], f"fp/issued {tot/allops:.3f}", {k: round(v / tot, 3) for k, v in sorted(fp.items(), key=lambda x: -x[1])})
    g = r['groups_j']; T = r['time_s']
    print('   fp inactive', r['fp_inactive_share'], 'fp_act_mean', round(r['fp_act_mean'], 4),
          'fpu ev W/core', round(g.get('core*/fpu_accesses', 0) / T / 16, 3), 'base', {k: round(v, 3) for k, v in r['base_w_per_core'].items()})
