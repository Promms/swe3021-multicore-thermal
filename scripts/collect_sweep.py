"""Collect verified configurations into comparison rows, plots, and a working HTML report.

The matrix, workloads and sweep values come from configs/experiments.json; the cache layout
used for miss statistics comes from each run's core_config.json."""
import argparse
import csv
from datetime import datetime
import hashlib
import html
import json
import math
import os
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from scripts.experiment_matrix import rows
from problem1.gem5_to_mcpat import require, write_json, read_stats

# Outputs that must not change with core count or width (benchmark knowledge, not configuration).
INVARIANT_OUTPUTS = {'blackscholes': 'output_sha256', 'freqmine': 'itemset_counts_by_length'}


def sweep_settings(config):
    return [(name, sorted(set(row[3 if name == 'cores' else 4] for row in rows(config) if row[0] == name)))
            for name in config['sweeps']]


def collect(base, partial=False):
    config = json.loads((PROJECT/'configs/experiments.json').read_text())
    matrix = list(rows(config))
    unique = list(dict.fromkeys(row[5] for row in matrix))
    found = {}
    for key in unique:
        run = base/'runs'/key;out = base/'integrated'/key
        if not (out/'manifest.json').exists():continue
        manifest = json.loads((out/'manifest.json').read_text())
        if not manifest['completed']:continue
        summary = json.loads((run/'summary.json').read_text())
        require(summary['completed'],f'Unverified simulation {key}')
        for name,digest in manifest['output_sha256'].items():
            require(hashlib.sha256((out/name).read_bytes()).hexdigest() == digest,f'Changed output {key}/{name}')
        for name,digest in manifest['input_sha256'].items():
            require(hashlib.sha256((out/'source'/Path(name).name).read_bytes()).hexdigest() == digest,
                    f'Changed input snapshot {key}/{Path(name).name}')
        for name in ['summary.json','metadata.json','gem5/config.json','gem5/roi-stats.txt','gem5/phases.json']:
            require((run/name).read_bytes()==(out/'source'/Path(name).name).read_bytes(),
                    f'Changed simulation input {key}/{name}')
        metrics = json.loads((out/'metrics.json').read_text())
        require(metrics['integration_checks_passed'],f'Unverified integration {key}')
        meta = json.loads((run/'metadata.json').read_text())
        require(meta.get('width_parameters')==config['width_parameters'] and
                meta.get('fixed_widths')==config['fixed_widths'],f'Width policy mismatch: {key}')
        norm = json.loads((out/'normalized-roi.json').read_text())
        power = json.loads((out/'components.json').read_text())
        stats = read_stats(run/'gem5/roi-stats.txt')
        last_level = json.loads((run/'core_config.json').read_text())['caches']['levels'][-1]
        require(last_level['scope'] == 'shared', 'Last-level cache must be shared')
        llc = 'board.cache_hierarchy.' + last_level['gem5_name']
        metrics.update(run_id=key,host_wall_seconds=summary['wall_seconds'],max_rss_mib=summary['max_rss_kib']/1024,
                       energy_j=metrics['total_power_w']*metrics['roi_seconds'],
                       isa_ipc_per_core=norm['isa_instructions']/(norm['cycles']*metrics['cores']),
                       active_fraction=sum(c['active_cycles'] for c in norm['cores'])/(norm['cycles']*metrics['cores']),
                       core_power_w=sum(c['total_w'] for c in power['components'] if c['name'].startswith('core')),
                       shared_cache_power_w=sum(c['total_w'] for c in power['components']
                                                if not c['name'].startswith('core') and c['name'] != 'uncore'),
                       uncore_power_w=next(c['total_w'] for c in power['components'] if c['name']=='uncore'),
                       isa_instructions=norm['isa_instructions'],
                       llc_miss_rate=stats[llc+'.overallMissRate::total'],
                       llc_mpki=1000*stats[llc+'.overallMisses::total']/norm['isa_instructions'],
                       config_sha256=meta['config_sha256'],
                       gem5_binary_sha256=meta['gem5_binary_sha256'],
                       model_sha256=hashlib.sha256((out/'power_thermal.json').read_bytes()).hexdigest(),
                       output_validation=summary['output_validation'])
        found[key] = metrics
    require(partial or len(found)==len(unique),
            f'Only {len(found)}/{len(unique)} verified configurations; pass --partial for progress report')
    if found:
        require(len({v['config_sha256'] for v in found.values()})==1,'Mixed simulator harness versions')
        require(len({v['gem5_binary_sha256'] for v in found.values()})==1,'Mixed gem5 executable versions')
        require(len({v['model_sha256'] for v in found.values()})==1,'Mixed power model policies')
    for workload, key in INVARIANT_OUTPUTS.items():
        outputs = [v['output_validation'] for v in found.values() if v['workload']==workload]
        require(len({json.dumps(v[key]) for v in outputs}) <= 1,f'{workload} results differ across configurations')
    compared = []
    for sweep,workload,input_name,cores,width,key,baseline in matrix:
        if key not in found:continue
        value = found[key]
        record = {k:value[k] for k in ['run_id','workload','cores','width','roi_seconds','dynamic_w','leakage_w','total_power_w',
                  'max_steady_temperature_c','area_mm2','energy_j','isa_ipc_per_core','active_fraction',
                  'core_power_w','shared_cache_power_w','uncore_power_w','isa_instructions','llc_miss_rate','llc_mpki','host_wall_seconds','max_rss_mib']}
        record.update(sweep=sweep,baseline_run_id=baseline,
                      speedup=found[baseline]['roi_seconds']/value['roi_seconds'] if baseline in found else None)
        compared.append(record)
    write_json(base/'comparison.json',{'completed':len(found)==len(unique),'unique_complete':len(found),
                                      'comparison_rows':compared,'configurations':found})
    if compared:
        with (base/'comparison.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(compared[0]));writer.writeheader();writer.writerows(compared)
    else:
        (base/'comparison.csv').write_text('run_id,sweep,workload,cores,width,roi_seconds,speedup,total_power_w,max_steady_temperature_c\n')
    report(base,found,compared,config,len(unique),len(matrix))
    return found,compared


def conditions(config):
    core = json.loads((PROJECT/config['core_config']).read_text())
    model = json.loads((PROJECT/'configs/power_thermal.json').read_text())
    caches = core['caches']
    levels = ', '.join(f"{lv['scope']} {lv['params']['size']} {lv['params']['assoc']}-way" for lv in caches['levels'])
    sweeps = config['sweeps']
    return [f"코어 비교: {'·'.join(map(str, sweeps['cores']['values']))}코어, 폭 {sweeps['cores']['fixed_width']} 고정. 속도 향상 = 가장 작은 구성의 시간 ÷ 현재 시간.",
            f"폭 비교: {'·'.join(map(str, sweeps['width']['values']))}-wide, {sweeps['width']['fixed_cores']}코어 고정.",
            f"폭 비교에서 바꾸는 값: {', '.join(config['width_parameters'])}. 고정: "
            + ', '.join(f'{k} {v}' for k, v in config['fixed_widths'].items()) + '. 스레드 수는 코어 수와 같습니다.',
            f"코어: {core['name']}. 클럭 {core['clock']}, 전압 {core['voltage']}. L1I {caches['l1i']['params']['size']}, "
            f"L1D {caches['l1d']['params']['size']}, 그 아래 {levels}. 메모리 {core['memory']['gem5_class']} {core['memory']['size']}.",
            f"전력·온도 모델: 공정 {model['technology_nm']} nm, {model['vdd']} V, "
            + ("누설 온도는 HotSpot 최고 온도로 반복 결정(McPAT 하한 300 K), " if 'leakage_feedback' in model
               else f"누설 기준 {model['leakage_reference_kelvin']} K, ")
            + f"주변 {model['ambient_kelvin'] - 273.15:.0f}°C. 가정 전체는 configs/power_thermal.json.",
            '매번 새 Atomic 부팅 후 ROI에서 O3로 전환합니다. 별도 O3 준비 구간은 없습니다.']


def report(base,found,compared,config,n_unique,n_rows):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    figures = base/'figures';figures.mkdir(exist_ok=True)
    workloads = config['workloads']
    colors = ['#157f8c','#5761bd','#db8446','#b0457b','#7a8691']
    charts = []
    for sweep,settings in sweep_settings(config):
        for metric,label in [('speedup','Normalized speedup (x)'),('total_power_w','Average modeled die power (W)'),
                              ('max_steady_temperature_c','Maximum steady temperature (C)')]:
            fig,ax=plt.subplots(figsize=(10,3.8),layout='constrained')
            plotted=[]
            for i,setting in enumerate(settings):
                vals=[]
                for workload in workloads:
                    row=next((r for r in compared if r['sweep']==sweep and r['workload']==workload and r[sweep]==setting),None)
                    vals.append(row[metric] if row and row[metric] is not None else float('nan'))
                plotted.extend(v for v in vals if math.isfinite(v))
                step=.8/len(settings)
                bars=ax.bar(np.arange(len(workloads))+(i-(len(settings)-1)/2)*step,vals,step*.9,color=colors[i%len(colors)],
                            label=f'{setting} '+('cores' if sweep=='cores' else 'wide'))
                ax.bar_label(bars,labels=['' if not math.isfinite(v) else f'{v:.2f}' for v in vals],fontsize=8,padding=3)
            ax.set_xticks(range(len(workloads)),workloads);ax.set_ylabel(label)
            ax.set_ylim(0,max(plotted,default=1)*1.3)
            ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
            ax.legend(frameon=False,ncol=3,loc='upper left')
            if metric=='speedup':ax.axhline(1,color='#839099',linewidth=.8,linestyle='--')
            if not plotted:ax.text(.5,.5,'Awaiting verified results',transform=ax.transAxes,ha='center',color='#607583')
            stem=f'{sweep}-{metric}'
            fig.savefig(figures/f'{stem}.png',dpi=180);fig.savefig(figures/f'{stem}.svg');plt.close(fig)
            charts.append((sweep,label,figures/f'{stem}.png'))
    out = PROJECT/'docs/problem1-sweep-report.html'
    out.parent.mkdir(exist_ok=True)
    link = lambda p: html.escape(os.path.relpath(p,out.parent).replace(os.sep,'/'),quote=True)
    status = json.loads((base/'status.json').read_text()) if (base/'status.json').exists() else {}
    updated = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
    cards = ''.join(f'<div class="card"><b>{html.escape(k)}</b><span>{html.escape(v)}</span></div>' for k,v in [
        ('검증 완료',f'{len(found)} / {n_unique}개'),('비교 데이터',f'{len(compared)} / {n_rows}행'),
        ('집계 당시 실행 중',str(sum(s=='running' for s in status.get('states',{}).values()))+'개'),('표본 수','구성당 1회')])
    body = f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Problem 1 구성별 실험 결과</title><style>
*{{box-sizing:border-box}}p,li,a{{overflow-wrap:anywhere}}body{{margin:0;background:#f3f6f8;color:#1d3040;font:16px/1.65 "Malgun Gothic",sans-serif}}main{{max-width:1180px;margin:auto;padding:40px 24px}}header{{background:#133749;color:#fff;padding:36px;border-radius:20px}}h1{{font-size:32px;line-height:1.25}}h2{{margin-top:40px}}p{{max-width:940px}}.tag{{color:#81d2d4;font-weight:bold}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:24px 0}}.card,section{{background:white;padding:24px;border-radius:16px}}.card span{{display:block;font-size:24px;color:#157f8c}}section{{margin:20px 0}}img{{width:100%;height:auto}}table{{width:100%;border-collapse:collapse;font-size:13px;white-space:nowrap}}td,th{{text-align:right;padding:10px;border-bottom:1px solid #dce4e9}}td:first-child,th:first-child{{text-align:left}}th{{background:#edf4f6}}.scroll{{overflow:auto}}.note{{border-left:4px solid #db8446;padding:12px 18px;background:#fff5e8}}a{{color:#157f8c}}.flow{{display:flex;flex-wrap:wrap;align-items:center;gap:14px}}.flow b{{background:#e8f3f4;padding:16px;border-radius:10px}}li{{margin:9px 0}}@media(max-width:700px){{main{{padding:18px 12px}}header{{padding:24px}}h1{{font-size:26px}}.cards{{grid-template-columns:repeat(2,1fr)}}section{{padding:16px}}}}@media print{{body{{background:white}}main{{padding:0}}section{{break-inside:avoid}}}}
</style><main><header><div class="tag">SWE3021 · 문제 1 · 실험 결과</div><h1>코어 수와 처리 폭이<br>성능·전력·온도에 미치는 영향</h1><p>PARSEC 3.0 / simsmall / 실제 ROI 통계 → McPAT → HotSpot</p><small>실험 결과 집계 시각: {updated}</small></header><div class="cards">{cards}</div>
<p class="note">{f'전체 {n_unique}개 구성의 연결 검증이 완료되었습니다.' if len(found)==n_unique else '실험 진행 중입니다. 빈 그래프와 빠진 행은 미완료이며 0으로 계산하지 않습니다.'} 전력과 온도는 가정한 칩의 모델 추정값입니다. 현재 PC의 소비전력·온도 측정값이 아닙니다. 이 문서는 제출용 최종 보고서가 아닙니다.</p>
<p><a href="problem1-analysis-audit.html">결과 해석과 변환 코드 재검토 읽기 · duty cycle 설명 정정 포함</a></p>
<section><h2>변경한 조건과 고정한 조건</h2><div class="flow"><b>gem5<br>ROI 시간·실행 통계</b>→<b>McPAT<br>동적 + 누설 전력</b>→<b>HotSpot<br>정상상태 블록 온도</b></div><ul>
''' + ''.join(f'<li>{html.escape(c)}</li>' for c in conditions(config)) + '''
</ul></section>'''
    for sweep,title in [('cores','코어 수에 따른 변화'),('width','처리 폭에 따른 변화')]:
        body+=f'<section><h2>{title}</h2>'
        for s,label,path in charts:
            if s==sweep:body+=f'<img src="{link(path)}" alt="{html.escape(label)}">'
        body+='</section>'
    body+='<section><h2>관측 결과와 추가 측정이 필요한 원인</h2>'
    for workload in workloads:
        body+=f'<h3>{workload}</h3><ul>'
        for sweep,settings in sweep_settings(config):
            candidates=[r for r in compared if r['workload']==workload and r['sweep']==sweep]
            if len(candidates)<len(settings) or any(r['speedup'] is None for r in candidates):
                body+=f'<li>{"코어" if sweep=="cores" else "폭"} 비교: 모든 구성이 완료되면 분석합니다.</li>';continue
            candidates.sort(key=lambda r:r[sweep]);lo,hi=candidates[0],candidates[-1]
            body+=f'<li>{lo[sweep]}→{hi[sweep]}{"코어" if sweep=="cores" else "-wide"}: 속도 {hi["speedup"]:.3f}배, 평균 전력 {hi["total_power_w"]/lo["total_power_w"]:.3f}배, 최고 정상상태 온도 {hi["max_steady_temperature_c"]-lo["max_steady_temperature_c"]:+.2f}°C. ROI 에너지는 {hi["energy_j"]/lo["energy_j"]:.3f}배입니다.</li>'
            body+=f'<li>끝점의 코어당 ISA IPC는 {lo["isa_ipc_per_core"]:.3f}→{hi["isa_ipc_per_core"]:.3f}, 활성 사이클 비율은 {100*lo["active_fraction"]:.1f}%→{100*hi["active_fraction"]:.1f}%, 마지막 단계 cache 미스율은 {100*lo["llc_miss_rate"]:.2f}%→{100*hi["llc_miss_rate"]:.2f}%입니다. 명령 1,000개당 미스 수는 {lo["llc_mpki"]:.3f}→{hi["llc_mpki"]:.3f}입니다. 접근 자체가 줄어도 미스율은 올라갈 수 있어 두 지표를 함께 봅니다. 활성 비율에는 동기화 중 바쁜 대기도 포함되므로 병렬 효율과 같지 않습니다.</li>'
        body+='</ul>'
    body+='''<p>코어 증설은 작업 분담뿐 아니라 누설 전력과 공유 캐시 경쟁을 늘릴 수 있습니다. 폭 확대는 한 사이클의 처리 한도를 높이지만 명령 간 의존성·메모리 대기·고정된 큐와 실행 유닛 때문에 같은 비율의 속도 향상을 보장하지 않습니다. 위의 IPC·활성 비율·미스율은 원인 후보를 좁히는 관측값이며 단독으로 병목을 확정하지 않습니다.</p></section>'''
    body+=f'<section><h2>구성별 성능·전력·온도: {n_rows}개 비교 행</h2><div class="scroll"><table><thead><tr>'+''.join(f'<th>{s}</th>' for s in ['워크로드 / 비교','코어','폭','ROI (ms)','속도 (×)','전력 (W)','최고 (°C)','에너지 (J)'])+'</tr></thead><tbody>'
    for r in compared:
        speed='대기' if r['speedup'] is None else f'{r["speedup"]:.3f}'
        values=[r['workload']+' / '+('코어' if r['sweep']=='cores' else '폭'),r['cores'],r['width'],f'{r["roi_seconds"]*1000:.4f}',speed,f'{r["total_power_w"]:.3f}',f'{r["max_steady_temperature_c"]:.2f}',f'{r["energy_j"]:.5f}']
        body+='<tr>'+''.join(f'<td>{v}</td>' for v in values)+'</tr>'
    body+='</tbody></table></div></section><section><h2>전력 구성·면적·PC 실행 시간과 메모리</h2><div class="scroll"><table><thead><tr>'+''.join(f'<th>{s}</th>' for s in ['구성','동적 W','누설 W','코어 W','공유 cache W','버스+MC W','면적 mm²','PC 시간 min','최대 RSS MiB'])+'</tr></thead><tbody>'
    for key,r in found.items():
        values=[key,*[f'{r[k]:.2f}' for k in ['dynamic_w','leakage_w','core_power_w','shared_cache_power_w','uncore_power_w','area_mm2']],f'{r["host_wall_seconds"]/60:.1f}',f'{r["max_rss_mib"]:.1f}']
        body+='<tr>'+''.join(f'<td>{v}</td>' for v in values)+'</tr>'
    body+='''</tbody></table></div><p>PC 실행 시간은 동시 실행과 호스트 부하의 영향을 받습니다. 속도 향상 계산에는 이 시간이 아닌 gem5의 가상 ROI 시간을 사용했습니다. 최대 RSS는 개별 gem5 프로세스 기준이며 WSL·Windows 전체 사용량이 아닙니다.</p></section>
<section><h2>검증 범위와 모델 가정</h2><ul><li>정상 종료·ROI 1쌍·코어별 실행·출력 형식을 검사하고, 전력 합계와 면적 보존, 열원 이름 대응, 0W·2배 전력·열 순서 교환 검사를 거친 결과만 수록합니다.</li><li>blackscholes는 4096개 가격의 일치, freqmine은 길이별 패턴 수의 일치를 구성 간 확인합니다. canneal은 유효한 최종 배선 비용, streamcluster는 중심 좌표·가중치 합을 검사합니다. 이 검사는 모든 워크로드의 기준 정답 대비 정확성 증명과 같지는 않습니다.</li><li>최고 정상상태 온도는 평균 전력이 충분히 오래 지속될 때의 모델 평형값입니다. 짧은 ROI가 실제로 그 온도에 도달했다는 뜻이 아니며 순간 최고 온도도 아닙니다.</li><li>구성당 1회 실행입니다. canneal·streamcluster의 스케줄링 및 확률적 알고리즘, 시뮬레이터의 초기 상태 때문에 반복 실행 검증 전에는 작은 차이를 확정적인 우열로 해석하지 않습니다.</li></ul>'''
    body+=f'<p><a href="{link(base/"comparison.csv")}">비교 CSV</a> · <a href="{link(base/"comparison.json")}">원본 수치·검증 정보</a> · <a href="{link(base/"status.json")}">실행 상태</a> · <a href="INTEGRATION_RESULT.md">연결 모델 설명</a></p></section></main></html>'
    out.write_text(body,encoding='utf-8')
    print(f'{len(found)}/{n_unique} verified; {out}',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--partial',action='store_true')
    args=parser.parse_args();collect(args.input.resolve(),args.partial)
