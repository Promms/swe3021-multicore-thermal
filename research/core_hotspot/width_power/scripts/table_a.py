"""Table for part A: width_static rename runs recomputed with the width_power power cases."""
import json
from pathlib import Path
P = Path.home() / 'projects/swe3021-toolchain/p2check'
W, WS = P / 'width_power', P / 'width_static'
S = json.load(open(WS / 'summary.json'))
R = json.load(open(W / 'ratios.json'))
APPS = ['swaptions', 'bodytrack', 'blackscholes', 'freqmine', 'fluidanimate']
MEAN = APPS[:4]
CASES = ['model', 'gphys', 'gate', 'mcpatw', 'mcpR', 'full']
DESC = {'model': 'per-event model as built (ratio 1)', 'gphys': 'gating, physical DCL count', 'gate': 'gating, McPAT DCL accounting',
        'mcpatw': 'McPAT decode_width (int RAT only; width_static)', 'mcpR': 'McPAT rename width (int+fp), dynamic only', 'full': 'mcpR + leakage + area'}
def res(a, k, c):
    if c in ('model', 'mcpatw'):
        s = S[f'{a}|w{k}|{c}']; return {'sp': s['sp'], 'blk': s['sblk'], 'tp': s['tp'], 'cyc': s['cyc'], 'w': s['chip_w']}
    f = W / f'work/{a}_w{k}/{c}/bound_{c}.json'
    if not f.exists(): return None
    b = json.load(open(f)); cyc = S[f'{a}|w{k}|model']['cyc']
    return {'sp': b['steady_peak_k'] - 273.15, 'blk': b['steady_peak_block'], 'tp': b['tr_peak_k'] - 273.15, 'cyc': cyc,
            'w': sum(b['avg_power_w'].values()), 'conv': b['converged']}
out, lines = {}, []
lines.append('| app | width | case | ren dyn factor | cycles % | chip W | d chip W | steady peak C | d K | peak block | transient d K | cycle % per K |')
lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
fac = lambda k, c: {'model': 1.0, 'gphys': R['gphys'][str(k)], 'gate': R['ratio'][f'G{k}']['Renaming Unit']['Runtime Dynamic']['mean'],
                    'mcpatw': R['ratio'][f'D{k}']['Renaming Unit']['Runtime Dynamic']['mean'], 'mcpR': R['ratio'][f'R{k}']['Renaming Unit']['Runtime Dynamic']['mean'],
                    'full': R['ratio'][f'R{k}']['Renaming Unit']['Runtime Dynamic']['mean']}[c]
for a in APPS:
    b = S[f'{a}|w8|model']
    for k in (6, 4):
        for c in CASES:
            r = res(a, k, c)
            if not r: continue
            dc = 100 * (r['cyc'] / b['cyc'] - 1); dk = r['sp'] - b['sp']; dt = r['tp'] - b['tp']
            out[f'{a}|w{k}|{c}'] = {'dcyc': dc, 'dK': dk, 'dTK': dt, 'blk': r['blk'], 'dW': r['w'] - b['chip_w']}
            per = f'{dc / -dk:.2f}' if dk < -0.05 else ''
            lines.append(f"| {a} | {k} | {c} | {fac(k, c):.3f} | {dc:+.2f} | {r['w']:.2f} | {r['w'] - b['chip_w']:+.2f} | {r['sp']:.2f} | {dk:+.2f} | {r['blk']} | {dt:+.2f} | {per} |")
lines.append('')
lines.append('Mean of 4 apps (fluidanimate out)')
lines.append('')
lines.append('| width | case | ren dyn x | leak x | area x | cycles % | d steady peak K (min / max app) | d transient peak K | cycle % per K (of means) |')
lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
for k in (6, 4):
    for c in CASES:
        v = [out.get(f'{a}|w{k}|{c}') for a in MEAN]
        if None in v: continue
        dc = sum(x['dcyc'] for x in v) / 4; dk = sum(x['dK'] for x in v) / 4; dt = sum(x['dTK'] for x in v) / 4
        lk = R['ratio'][f'R{k}']['Renaming Unit']['Leakage']['mean'] if c == 'full' else 1
        ar = R['ratio'][f'R{k}']['Renaming Unit']['Area']['mean'] if c == 'full' else 1
        out[f'mean|w{k}|{c}'] = {'dcyc': dc, 'dK': dk, 'dTK': dt}
        lines.append(f"| {k} | {c} ({DESC[c]}) | {fac(k, c):.3f} | {lk:.3f} | {ar:.3f} | {dc:+.2f} | {dk:+.2f} ({min(x['dK'] for x in v):+.2f} / {max(x['dK'] for x in v):+.2f}) | {dt:+.2f} | {dc / -dk:.2f} |")
open(W / 'table_a_rows.md', 'w').write('\n'.join(lines) + '\n')
json.dump(out, open(W / 'summary_a.json', 'w'), indent=1)
print('\n'.join(lines[-16:]))
