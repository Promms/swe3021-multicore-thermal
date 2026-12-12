"""Mean / most negative / worst Delta steady peak per variant from screen.py jsonl files.
  python3 summ_screen.py a.jsonl [b.jsonl ...] [--pol base] [--cols corr_0.14,corr_0.10,...] [--sort corr_0.14] [--top 40] [--json out]
"""
import json, sys, collections
args = sys.argv[1:]
opt = {}
files = []
i = 0
while i < len(args):
    if args[i].startswith('--'):
        opt[args[i][2:]] = args[i + 1]; i += 2
    else:
        files.append(args[i]); i += 1
pol = opt.get('pol', 'base')
cols = opt.get('cols', 'corr_0.14,corr_0.10,corr_0.15,stock_0.14,stock_0.10').split(',')
rows = [json.loads(l) for f in files for l in open(f)]
G = collections.defaultdict(list)
for r in rows:
    if 'error' in r or r['pol'] != pol:
        continue
    G[(r['variant'], f"{r['bl']}_{r['r']}")].append(r)
names = sorted({v for v, _ in G})
def stat(v, c):
    x = G.get((v, c), [])
    if not x: return None
    d = [r['d'] for r in x]
    return {'n': len(d), 'mean': sum(d) / len(d), 'best': min(d), 'worst': max(d),
            'apps': {r['app']: (round(r['d'], 3), r['block']) for r in x}}
S = {v: {c: stat(v, c) for c in cols} for v in names}
key = opt.get('sort', cols[0])
names.sort(key=lambda v: (S[v][key] or {'mean': 9})['mean'])
print(f'pol {pol}; cells: mean (best / worst) over apps, n apps')
print('| variant | ' + ' | '.join(cols) + ' |')
print('|---' * (len(cols) + 1) + '|')
for v in names[:int(opt.get('top', 1000))]:
    print(f'| {v} | ' + ' | '.join('–' if S[v][c] is None else f"{S[v][c]['mean']:+.2f} ({S[v][c]['best']:+.2f} / {S[v][c]['worst']:+.2f}) n{S[v][c]['n']}" for c in cols) + ' |')
if 'json' in opt:
    json.dump(S, open(opt['json'], 'w'), indent=1)
