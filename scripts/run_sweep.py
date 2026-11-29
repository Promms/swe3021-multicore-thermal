"""Run every unique configuration of configs/experiments.json; adopt existing active runs."""
import argparse
import fcntl
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from scripts.experiment_matrix import rows
from problem1.gem5_to_mcpat import write_json


def active_run_ids(base):
    ids = set()
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            args = p.read_bytes().split(b'\0')
        except (FileNotFoundError,PermissionError,ProcessLookupError):
            continue
        if not args or not args[0].endswith(b'/gem5.opt'):
            continue
        decoded = [a.decode(errors='replace') for a in args]
        if '-d' in decoded:
            folder = Path(decoded[decoded.index('-d')+1])
            if folder.parent.parent == base/'runs':
                ids.add(folder.parent.name)
    return ids


def main(base, jobs, toolchain, order_file=None):
    base.mkdir(parents=True,exist_ok=True)
    lock=(base/'manager.lock').open('w')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    configs = json.loads((PROJECT/'configs/experiments.json').read_text())
    matrix = list(rows(configs))
    # Exercise all workloads early: each (cores, width) point in matrix order, workloads inner.
    points = list(dict.fromkeys((row[3], row[4]) for row in matrix))
    order = [(workload,c,w) for c,w in points for workload in configs['workloads']]
    if order_file:
        # One run per line, e.g. streamcluster_c8_w4; listed runs start first, in that order.
        keys = {f'{w}_c{c}_w{p}':(w,c,p) for w,c,p in order}
        listed = [line.strip() for line in order_file.read_text().splitlines() if line.strip()]
        unknown = [k for k in listed if k not in keys]
        if unknown:
            raise SystemExit(f'Runs not in experiments.json: {unknown}')
        order = [keys[k] for k in dict.fromkeys(listed)] + [run for k,run in keys.items() if k not in listed]
    children = {}
    retry_delay = {}
    collected = None
    collection_ok = False
    plan = {'started_at':datetime.now().astimezone().isoformat(),'max_concurrent_gem5':jobs,
            'unique_configurations':len(order),'comparison_rows':matrix,
            'pilot_reused':False,'samples_per_configuration':1}
    if not (base/'plan.json').exists():write_json(base/'plan.json',plan)
    with (base/'manager-sessions.jsonl').open('a') as f:
        f.write(json.dumps({'started_at':plan['started_at'],'max_concurrent_gem5':jobs})+'\n')
    while True:
        active = active_run_ids(base)
        states = {}
        for workload,c,w in order:
            key = f'{workload}_c{c}_w{w}'
            run = base/'runs'/key
            summary = run/'summary.json'
            if key in children and children[key].poll() is not None:
                children.pop(key)
            if summary.exists():
                data = json.loads(summary.read_text())
                states[key] = 'simulation_complete' if data['completed'] else 'simulation_failed'
                integrated = base/'integrated'/key
                if data['completed'] and not integrated.exists():
                    with (base/f'{key}-integration.log').open('w') as log:
                        subprocess.run([sys.executable,str(PROJECT/'scripts/integrate_pilot.py'),
                                        '--pilot',str(run),'--output',str(integrated),'--toolchain',str(toolchain)],
                                       cwd=PROJECT,stdout=log,stderr=subprocess.STDOUT)
                if (integrated/'manifest.json').exists():
                    states[key] = 'complete' if json.loads((integrated/'manifest.json').read_text())['completed'] else 'integration_failed'
            elif key in active or key in children:
                states[key] = 'running'
            elif run.exists():
                # Allow the wrapper to finish validation after gem5 exits.
                retry_delay.setdefault(key,time.monotonic())
                states[key] = 'finishing' if time.monotonic()-retry_delay[key] < 60 else 'interrupted'
            else:
                states[key] = 'pending'
        in_flight = sum(s in {'running','finishing'} for s in states.values())
        mem = {line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()}
        for workload,c,w in order:
            key = f'{workload}_c{c}_w{w}'
            if states[key] != 'pending' or in_flight >= jobs or mem['MemAvailable'] < 2*1024*1024:
                continue
            with (base/f'{key}-wrapper.log').open('w') as log:
                children[key] = subprocess.Popen([sys.executable,str(PROJECT/'scripts/run_parsec.py'),
                    '--workload',workload,'--cores',str(c),'--width',str(w),'--output',str(base/'runs'/key),'--toolchain',str(toolchain)],
                    cwd=PROJECT,stdout=log,stderr=subprocess.STDOUT)
            states[key] = 'running';in_flight += 1
            # One admission per refresh lets physical memory usage settle.
            break
        status = {'updated_at':datetime.now().astimezone().isoformat(),'states':states,
                  'complete':sum(s == 'complete' for s in states.values()),'total':len(states),
                  'memory_available_mib':round(mem['MemAvailable']/1024),
                  'swap_used_mib':round((mem['SwapTotal']-mem['SwapFree'])/1024)}
        write_json(base/'status.tmp',status);(base/'status.tmp').replace(base/'status.json')
        if collected != status['complete']:
            with (base/'collection.log').open('a') as log:
                result=subprocess.run([sys.executable,str(PROJECT/'scripts/collect_sweep.py'),
                    '--input',str(base),'--partial'],cwd=PROJECT,stdout=log,stderr=subprocess.STDOUT)
            collection_ok=result.returncode==0
            collected=status['complete']
        status['collection_ok']=collection_ok
        write_json(base/'status.tmp',status);(base/'status.tmp').replace(base/'status.json')
        print(json.dumps(status),flush=True)
        if all(s not in {'running','finishing','pending','simulation_complete'} for s in states.values()):
            return 0 if status['complete'] == len(order) and collection_ok else 1
        time.sleep(30)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=3)
    parser.add_argument('--toolchain',type=Path,default=Path.home()/'projects/swe3021-toolchain',
                        help='folder holding gem5, mcpat, hotspot and resources/ (made by scripts/setup.sh)')
    parser.add_argument('--order',type=Path,help='text file listing runs to start first, one per line')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be at least 1')
    raise SystemExit(main(args.output.resolve(),args.jobs,args.toolchain.resolve(),
                          args.order.resolve() if args.order else None))
