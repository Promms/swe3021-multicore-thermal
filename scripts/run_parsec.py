"""Execute one full-system PARSEC run and retain independently checked ROI evidence."""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from problem1.gem5_to_mcpat import read_stats, require, write_json


def validate_output(folder, workload, cores):
    log = (folder/'benchmark.log').read_text(errors='replace')
    require('PARSEC Benchmark Suite Version 3.0' in log, 'Unexpected benchmark version')
    require('[HOOKS] Entering ROI' in log and '[HOOKS] Leaving ROI' in log, 'Missing guest ROI hooks')
    if workload == 'blackscholes':
        rows = (folder/'prices.txt').read_text().splitlines()
        require(int(rows[0]) == 4096 and len(rows) == 4097, 'Expected 4096 prices')
        prices=list(map(float,rows[1:]))
        require(all(math.isfinite(x) for x in prices), 'Invalid option price')
        return {'prices':4096, 'minimum_price':min(prices), 'negative_prices':sum(x < 0 for x in prices),
                'output_sha256':hashlib.sha256((folder/'prices.txt').read_bytes()).hexdigest()}
    if workload == 'canneal':
        match = re.search(r'Final routing is:\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)', log)
        require(match and float(match[1]) > 0, 'Missing final routing cost')
        require(f'Threadcount: {cores}' in log, 'Canneal thread count mismatch')
        return {'routing_cost':float(match[1]), 'thread_count':cores}
    if workload == 'freqmine':
        require('the data preparation cost' in log and 'the FPgrowth cost' in log, 'Missing mining completion')
        counts = [int(x) for x in re.findall(r'(?m)^\s*(-?\d+)\s*$',log)]
        require(counts and all(x >= 0 for x in counts) and sum(counts) > 0, 'Missing frequent-itemset counts')
        return {'mining_completed':True, 'itemset_counts_by_length':counts,
                'log_sha256':hashlib.sha256((folder/'benchmark.log').read_bytes()).hexdigest()}
    rows = [line.split() for line in (folder/'output.txt').read_text().splitlines() if line.strip()]
    require(len(rows) % 3 == 0 and len(rows) > 0, 'Invalid cluster records')
    weights = []
    for i in range(0,len(rows),3):
        require(len(rows[i]) == 1 and 0 <= int(rows[i][0]) < 4096, 'Invalid center ID')
        require(len(rows[i+1]) == 1 and len(rows[i+2]) == 32, 'Invalid center dimensions')
        weight = float(rows[i+1][0]); weights.append(weight)
        require(math.isfinite(weight) and weight > 0, 'Invalid center weight')
        require(all(math.isfinite(float(x)) and 0 <= float(x) <= 1 for x in rows[i+2]), 'Invalid coordinates')
    require(math.isclose(sum(weights),4096,abs_tol=.01), 'Cluster weights do not cover input points')
    return {'centers':len(weights), 'total_weight':sum(weights)}



def validate_saved(output, workload, cores):
    folder = output/'gem5'
    phases = json.loads((folder/'phases.json').read_text())
    require([x['event'] for x in phases] == ['initialization_begin','roi_begin','roi_end','guest_exit'], 'Incomplete ROI sequence')
    console = (folder/'board.pc.com_1.device').read_text(errors='replace')
    require('__PARSEC_RUN_EXIT__:0' in console and '__PARSEC_LOG_EXPORT_EXIT__:0' in console, 'Guest run/export failed')
    checked = validate_output(folder,workload,cores)
    stats = read_stats(folder/'roi-stats.txt')
    require(stats['simTicks'] > 0 and stats['simInsts'] > 0, 'Empty ROI')
    require(phases[2]['sim_tick']-phases[1]['sim_tick'] == stats['simTicks'], 'ROI time mismatch')
    config = json.loads((folder/'config.json').read_text())
    core_paths = [c['core']['path'] for c in config['board']['processor']['detailed']]
    require(len(core_paths) == cores, 'CPU configuration count mismatch')
    insts = [int(stats[path+'.commitStats0.numInsts']) for path in core_paths]
    require(all(n > 0 for n in insts) and sum(insts) == stats['simInsts'], 'Core instruction mismatch')
    return dict(output_validation=checked, roi_o3_instructions_per_core=insts,
                   roi_seconds=stats['simTicks']/stats['simFreq'],
                   pre_roi_wall_seconds=phases[1]['elapsed_seconds'],
                   roi_wall_seconds=phases[2]['elapsed_seconds']-phases[1]['elapsed_seconds'],
                   post_roi_wall_seconds=phases[3]['elapsed_seconds']-phases[2]['elapsed_seconds'])

def run(workload, cores, width, output, root, experiments_path, core_config_path):
    output.mkdir(parents=True, exist_ok=False)
    config = PROJECT/'problem1/parsec_run.py'
    shutil.copyfile(config,output/'parsec_run.py')
    shutil.copyfile(experiments_path,output/'experiments.json')
    shutil.copyfile(core_config_path,output/'core_config.json')
    experiments = json.loads(experiments_path.read_text())
    core_config = json.loads(core_config_path.read_text())
    command = [str(root/'gem5/build/X86/gem5.opt'), '-d', str(output/'gem5'),
               str(output/'parsec_run.py'), '--workload',workload,'--cores',str(cores),'--width',str(width),
               '--core-config',str(output/'core_config.json'),'--experiments',str(output/'experiments.json'),
               '--toolchain',str(root)]
    metadata = {'started_at':datetime.now().astimezone().isoformat(), 'workload':workload,
                'input':experiments['input'], 'threads':cores, 'simulated_cores':cores, 'pipeline_width':width,
                'width_parameters':experiments['width_parameters'],
                'fixed_widths':experiments['fixed_widths'],
                'clock':core_config['clock'], 'core_model':core_config['name'],
                'core_config_sha256':hashlib.sha256(core_config_path.read_bytes()).hexdigest(),
                'boot_cpu':'AtomicSimpleCPU', 'roi_cpu':'O3CPU',
                'warmup':'Fresh Atomic boot/pre-ROI state; no separate O3 warmup or checkpoint',
                'sampling':'One run per configuration; no repeatability confidence interval',
                'command':command, 'config_sha256':hashlib.sha256(config.read_bytes()).hexdigest(),
                'gem5_commit':subprocess.check_output(['git','-C',str(root/'gem5'),'rev-parse','HEAD'],text=True).strip(),
                'meminfo_before':Path('/proc/meminfo').read_text(),
                'uptime_before':subprocess.check_output(['uptime'],text=True).strip()}
    with (root/'gem5/build/X86/gem5.opt').open('rb') as f:
        metadata['gem5_binary_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    write_json(output/'metadata.json',metadata)
    summary = {'completed':False}
    started = time.monotonic()
    timer = '{"wall_seconds":%e,"user_seconds":%U,"system_seconds":%S,"max_rss_kib":%M,"major_page_faults":%F,"exit_status":%x}'
    try:
        with (output/'gem5.log').open('w') as log:
            result = subprocess.run(['/usr/bin/time','-q','-f',timer,'-o',str(output/'process-resource.json'),*command],
                                    cwd=PROJECT,stdout=log,stderr=subprocess.STDOUT)
        summary.update(process_returncode=result.returncode, **json.loads((output/'process-resource.json').read_text()))
        require(result.returncode == 0, 'gem5 process failed; see gem5.log')
        summary.update(completed=True, **validate_saved(output,workload,cores))
    except Exception as exc:
        summary['validation_error'] = f'{type(exc).__name__}: {exc}'
    finally:
        summary['wrapper_wall_seconds'] = time.monotonic()-started
        write_json(output/'summary.json',summary)
    print(json.dumps(summary),flush=True)
    return summary['completed']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workload')
    parser.add_argument('--cores',type=int)
    parser.add_argument('--width',type=int)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--experiments',type=Path,default=PROJECT/'configs/experiments.json')
    parser.add_argument('--core-config',type=Path,help='default: core_config named in the experiments file')
    parser.add_argument('--toolchain',type=Path,default=Path.home()/'projects/swe3021-toolchain')
    parser.add_argument('--validate-only',action='store_true')
    args = parser.parse_args()
    if args.validate_only:
        output=args.output.resolve()
        original=json.loads((output/'summary.json').read_text())
        require(original['process_returncode']==0, 'Cannot validate failed gem5 process')
        meta=json.loads((output/'metadata.json').read_text())
        checked=validate_saved(output,meta['workload'],meta['simulated_cores'])
        if not (output/'summary.original.json').exists():
            shutil.copyfile(output/'summary.json',output/'summary.original.json')
        original.pop('validation_error',None)
        original.update(completed=True,**checked,revalidated_at=datetime.now().astimezone().isoformat())
        write_json(output/'summary.json',original)
        print(json.dumps(original),flush=True)
        raise SystemExit(0)
    if args.workload is None or args.cores is None or args.width is None:
        parser.error('--workload, --cores and --width are required for simulation')
    experiments_path = args.experiments.resolve()
    core_config_path = (args.core_config or PROJECT/json.loads(experiments_path.read_text())['core_config']).resolve()
    raise SystemExit(0 if run(args.workload,args.cores,args.width,args.output.resolve(),args.toolchain.resolve(),
                              experiments_path,core_config_path) else 1)
