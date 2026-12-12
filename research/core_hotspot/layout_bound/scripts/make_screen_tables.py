"""Screening tables (lin.py / perm_bound.py) -> layout_bound/table_screen_*.md, screen_summary.json.
  python3 make_screen_tables.py <PC1 layout_bound dir> <repo layout_bound dir>
"""
import json, sys, collections
from pathlib import Path
P, O = Path(sys.argv[1]), Path(sys.argv[2])
COLS = [('corr', '0.14'), ('corr', '0.10'), ('corr', '0.15'), ('stock', '0.14'), ('stock', '0.10'), ('stock', '0.15')]
summary = {}


def table(files, title, note, pols=('base', 'waffle'), keep=None):
    rows = [json.loads(l) for f in files for l in open(P / 'screen' / f)]
    G = collections.defaultdict(list)
    for r in rows:
        if 'error' not in r:
            G[(r['variant'], r['pol'], r['bl'], r['r'])].append(r)
    names = sorted({k[0] for k in G if k[0] != 'base'})
    if keep:
        names = [n for n in names if keep(n)]
    L = [f'# {title}', '', note, '',
         '칸: 8앱 평균 Δ자기 정상 상태 peak K (앱별 최소 / 최대), 같은 정책·회계·r의 팀 floorplan 대비. r 0.15 stock은 freqmine·swaptions가 수렴하지 않아 6앱 평균.', '']
    for pol in pols:
        L += [f'## {pol} 정책', '', '| variant | ' + ' | '.join(f'{b} r{r}' for b, r in COLS) + ' |', '|---' * (len(COLS) + 1) + '|']
        names.sort(key=lambda v: sum(x['d'] for x in G[(v, pol, 'corr', '0.14')]) / max(1, len(G[(v, pol, 'corr', '0.14')])))
        for v in names:
            cells = []
            for b, r in COLS:
                x = G.get((v, pol, b, r), [])
                if not x:
                    cells.append('–'); continue
                d = [y['d'] for y in x]; m = sum(d) / len(d)
                summary.setdefault(v, {})[f'{pol}|{b}|{r}'] = {'mean': m, 'min': min(d), 'max': max(d), 'n': len(d),
                                                             'apps': {y['app']: [round(y['d'], 3), y['block']] for y in x}}
                cells.append(f'{m:+.2f} ({min(d):+.2f} / {max(d):+.2f})')
            L.append(f'| {v} | ' + ' | '.join(cells) + ' |')
        L.append('')
    return L


A = table(['c1_area.jsonl', 'c1_control.jsonl'], '후보 1: 열점 블록 면적 (screening)',
          'area_<kind>_<f>_<mode>: kind 면적 ×f. HOT = 기준선 최고 블록 종류(라우터 포함), HOTCORE = 가장 뜨거운 core 블록 종류, allhot = exu·mmu·ren·lsu·router 모두. mode grow = tile이 커짐(a), l2 / llc / l2llc = 그 블록에서 면적을 가져옴(b, tile 고정). uniform_eq<f> = 같은 면적만큼 tile의 모든 블록을 같은 비율로 키움(대조), coolgrow_eq<f> = 같은 면적을 l2·ifu·rest·llc에만(대조).')
(O / 'table_screen_area.md').write_text('\n'.join(A) + '\n')
B = table(['c3_mirror.jsonl', 'c2_hand.jsonl', 'c6_combo.jsonl'], '후보 2·3·6: 배치, 뒤집기, 조합 (screening)',
          'H* = 손으로 만든 tile 안 배치, R1/R2 = 탐색으로 찾은 배치(R2는 exu·lsu를 반으로 나눔), mirror_* = tile 뒤집기 패턴, A10/A20 = 탐색한 면적 배분(+1.0 / +2.0 mm² per tile; g = tile이 커짐, d = l2·llc에서 가져옴), 조합은 이름을 이어 붙임. 배치는 `layouts/<이름>.json`.')
(O / 'table_screen_layout.md').write_text('\n'.join(B) + '\n')

# area search paths
L = ['# 면적 배분 탐색 (greedy, screening)', '', '한 단계마다 tile당 0.1 mm²를 목적함수(8앱 평균 Δpeak, base 정책)를 가장 많이 낮추는 블록 종류에 준다. 칸: 누적 면적(mm²/tile, tile 면적 13.77 mm² 대비 %)에서의 목적함수 K.', '',
     '| 탐색 | 0.2 | 0.4 | 0.6 | 0.8 | 1.0 | 1.2 | 1.4 | 1.6 | 1.8 | 2.0 | 2.0에서 배분 (mm²) |', '|---' * 12 + '|']
for f, name in [('area_grow_corr', 'corr r0.14 grow'), ('area_grow_corr_r010', 'corr r0.10 grow'), ('area_donor_corr', 'corr r0.14 l2+llc에서'),
                ('area_donorllc_corr', 'corr r0.14 llc에서'), ('area_grow_stock', 'stock r0.14 grow')]:
    d = json.load(open(P / 'search' / f'{f}.json'))
    summary.setdefault('area_search', {})[f] = [{'mm2': p['spent_mm2'], 'obj': p['obj'], 'add': p['add_mm2']} for p in d['path']]
    L.append(f'| {name} | ' + ' | '.join(f"{p['obj']:+.2f}" for p in d['path'][1::2]) + ' | ' +
             ', '.join(f'{k} {v:.1f}' for k, v in d['path'][-1]['add_mm2'].items() if v) + ' |')
L += ['', '+1.0 mm² = tile +7.3%, +2.0 mm² = +14.5%. +1.0에서 배분: exu 0.5, lsu 0.3, mmu 0.1, router 0.1 (corr grow).', '',
      '# 배치 탐색 (screening, corr r0.14 base 정책)', '', '| 탐색 | 나눈 블록 | 최선 목적함수 K | 행(아래→위) |', '| --- | --- | --- | --- |']
for f in ['rows_corr', 'rows_corr_s2', 'rows_split_corr', 'rows_split_corr_s2', 'rows_split_corr_s3', 'rows_split3_corr', 'rows_stock']:
    d = json.load(open(P / 'search' / f'{f}.json'))
    summary.setdefault('rows_search', {})[f] = d['best']
    L.append(f"| {f} | {','.join(d['split']) or '-'} | {d['best']['obj']:+.2f} | {d['best']['rows']} |")
(O / 'table_search.md').write_text('\n'.join(L) + '\n')

# thread mapping, position, ways
pr = [json.loads(l) for l in open(P / 'perm.jsonl')]
L = ['# 후보 4: thread 배치 (R 행렬 선형 모델, 정상 상태)', '',
     'static = 평균 core 동적 전력이 큰 thread → 같은 전력일 때 차가운 tile. search = 쌍 교환 국소 탐색(시작 4개, 앱별 oracle, run 전체 고정). loo = 나머지 7앱 평균을 최소화한 고정 배치를 그 앱에 적용(앱과 무관한 고정 규칙). Δ K, 팀 기준선 대비.', '',
     '| 정책 | 회계 | r | static 평균 | search 평균 (최선) | loo 평균 |', '| --- | --- | --- | --- | --- | --- |']
G = collections.defaultdict(list)
for r in pr:
    G[(r['pol'], r['bl'], r['r'])].append(r)
for k in sorted(G):
    x = G[k]; n = len(x)
    s = {m: sum(r[m] for r in x) / n for m in ('static', 'search', 'loo')}
    summary.setdefault('perm', {})['|'.join(k)] = s | {'search_best': min(r['search'] for r in x), 'n': n}
    L.append(f"| {k[0]} | {k[1]} | {k[2]} | {s['static']:+.2f} | {s['search']:+.2f} ({min(r['search'] for r in x):+.2f}) | {s['loo']:+.2f} |")
L += ['', '## 앱별, base 정책, corr r0.14', '', '| 앱 | thread core W 최대−최소 | static | search | search 뒤 열점 | loo |', '| --- | --- | --- | --- | --- | --- |']
for r in pr:
    if (r['pol'], r['bl'], r['r']) == ('base', 'corr', '0.14'):
        L.append(f"| {r['app']} | {max(r['thread_w']) - min(r['thread_w']):.2f} | {r['static']:+.2f} | {r['search']:+.2f} | {r['search_block']} | {r['loo']:+.2f} |")
pos = json.load(open(P / 'position.json'))
L += ['', '## tile 위치 효과: 모든 tile이 그 앱의 평균 thread를 돌릴 때 tile 최고 블록 °C (base 정책, r0.14)', '',
      '| 앱 | 회계 | 모서리 4 | 가장자리 8 | 가운데 4 | 가운데−모서리 K | 최대−최소 K |', '| --- | --- | --- | --- | --- | --- | --- |']
for p in pos:
    if p['r'] == '0.14':
        g = p['ring_mean_k']
        L.append(f"| {p['app']} | {p['bl']} | {g['corner']-273.15:.2f} | {g['edge']-273.15:.2f} | {g['center']-273.15:.2f} | {p['center_minus_corner']:.2f} | {p['spread']:.2f} |")
summary['position'] = pos
wy = [json.loads(l) for l in open(P / 'ways.jsonl')]
L += ['', '# 후보 5: core를 보는 WaFFLe (꺼진 way를 가장 뜨거운 블록에 가까운 bank부터, 기록마다 개수 유지, bank당 최대 8)', '',
      'Δ K = WaFFLe run의 정상 상태 peak 변화(R 행렬, 선형 누설). way 하나 = 그 bank 누설의 (1−0.6128)/8.', '',
      '| 앱 | 회계 | r | 꺼진 way 평균 (16 bank 합) | Δpeak | Δ열점 블록 |', '| --- | --- | --- | --- | --- | --- |']
for r in wy:
    L.append(f"| {r['app']} | {r['bl']} | {r['r']} | {r['mean_ways_off']:.1f} | {r['d']:+.3f} | {r['d_hot']:+.3f} |")
summary['ways'] = [{k: r[k] for k in ('app', 'bl', 'r', 'mean_ways_off', 'd', 'd_hot')} for r in wy]
(O / 'table_perm_ways.md').write_text('\n'.join(L) + '\n')
json.dump(summary, open(O / 'screen_summary.json', 'w'), indent=0)
print('ok')
