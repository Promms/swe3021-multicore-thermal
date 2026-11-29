"""Replay saved gem5 ROI through McPAT and HotSpot; never rerun gem5."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

project = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project))
from problem1 import gem5_to_mcpat, mcpat_to_hotspot
from problem1.gem5_to_mcpat import require, write_json


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mcpat_kelvin(kelvin, feedback):
    """Nearest temperature McPAT accepts; returns (value, clamped)."""
    step = feedback['mcpat_step_kelvin']
    grid = round(kelvin / step) * step
    value = min(max(grid, feedback['mcpat_min_kelvin']), feedback['mcpat_max_kelvin'])
    return value, value != grid


def run(pilot, model_path, root, output=None, core_config=None):
    output = output or project/'results/integrated'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    output.mkdir(parents=True)
    core_config = Path(core_config or pilot/'core_config.json')
    manifest = {'completed':False, 'source_pilot':str(pilot), 'gem5_rerun':False,
                'started_at':datetime.now().astimezone().isoformat(), 'commands':[], 'input_sha256':{}}
    started = time.monotonic()
    try:
        inputs = [pilot/name for name in ['summary.json','metadata.json','gem5/config.json',
                                          'gem5/roi-stats.txt','gem5/phases.json']]
        inputs += [model_path, core_config, root/'mcpat/ProcessorDescriptionFiles/Xeon.xml',
                   root/'hotspot/examples/example1/example.config', root/'hotspot/examples/example1/example.materials',
                   project/'problem1/gem5_to_mcpat.py', project/'problem1/mcpat_to_hotspot.py', Path(__file__)]
        manifest['input_sha256'] = {str(p):sha(p) for p in inputs}
        lock = json.loads((project/'configs/tools.lock.json').read_text())
        manifest['tool_commits'] = {}
        for name in ['gem5','mcpat','hotspot']:
            commit = subprocess.check_output(['git','-C',str(root/name),'rev-parse','HEAD'],text=True).strip()
            require(commit == lock[name]['commit'], f'Tool version changed: {name}')
            manifest['tool_commits'][name] = commit
        meta = json.loads((pilot/'metadata.json').read_text())
        require(meta['gem5_commit'] == lock['gem5']['commit'], 'Pilot gem5 version mismatch')
        manifest['binary_sha256'] = {name:sha(root/name/name) for name in ['mcpat','hotspot']}
        model = json.loads(model_path.read_text())
        shutil.copyfile(model_path, output/'power_thermal.json')
        source_copy = output/'source'; source_copy.mkdir()
        for source in inputs[:5]:
            shutil.copyfile(source,source_copy/source.name)
        for source in inputs[5:]:
            shutil.copyfile(source,source_copy/source.name)
        def invoke(name, command):
            command = list(map(str,command))
            entry = {'name':name, 'argv':command, 'cwd':str(output)}
            manifest['commands'].append(entry)
            begin = time.monotonic()
            with (output/f'{name}.log').open('w') as log:
                result = subprocess.run(command,cwd=output,stdout=log,stderr=subprocess.STDOUT,timeout=300)
            entry.update(returncode=result.returncode,wall_seconds=time.monotonic()-begin)
            require(result.returncode == 0, f'{name} exited {result.returncode}; see log')

        def thermal_run(name, trace, target):
            mcpat_to_hotspot.validate_inputs(output/'chip.flp',output/trace)
            invoke(name,[root/'hotspot/hotspot','-c','thermal.config','-materials_file','materials.config',
                         '-f','chip.flp','-p',trace,'-model_type','block','-steady_file',target])
            return mcpat_to_hotspot.read_temperatures(output/target,names)

        # McPAT leakage depends on its input temperature; rerun it at the HotSpot result until that stops changing.
        feedback = model.get('leakage_feedback')
        leakage_kelvin, clamped, history = model['leakage_reference_kelvin'], False, []
        while True:
            normalized = gem5_to_mcpat.convert(pilot,model_path,root/'mcpat/ProcessorDescriptionFiles/Xeon.xml',output,
                                               core_config,temperature=leakage_kelvin)
            print(f'Adapter A passed: {normalized["roi_seconds"]:.12f} s ROI; {normalized["micro_ops"]:.0f} micro-ops; '
                  f'McPAT at {leakage_kelvin} K',flush=True)
            invoke('mcpat',[root/'mcpat/mcpat','-infile','mcpat.xml','-print_level','5'])
            power = mcpat_to_hotspot.convert(output/'mcpat.log',model,root/'hotspot',output,meta['simulated_cores'])
            print(f'Adapter B passed: {power["sum_power_w"]:.6f} W; {power["sum_area_mm2"]:.6f} mm2',flush=True)
            names = [c['name'] for c in power['components']]
            values = [c['total_w'] for c in power['components']]
            kelvin = thermal_run('hotspot','roi-average.ptrace','steady.k')
            history.append({'mcpat_kelvin':leakage_kelvin, 'max_steady_kelvin':max(kelvin.values()),
                            'total_power_w':power['sum_power_w'],
                            'leakage_w':sum(c['leakage_w'] for c in power['components'])})
            if not feedback:
                break
            following, clamped = mcpat_kelvin(max(kelvin.values()), feedback)
            if following == leakage_kelvin:
                break
            require(following not in [h['mcpat_kelvin'] for h in history], 'Leakage temperature oscillates')
            require(len(history) < feedback['max_iterations'], 'Leakage temperature did not converge')
            leakage_kelvin = following
        ambient = model['ambient_kelvin']
        require(all(t >= ambient for t in kelvin.values()), 'Positive-power steady temperature below ambient')
        checks = {'roi_provenance':True, 'mcpat_time_error_ppm':normalized['time_error_ppm'],
                  'power_accounting':power['rounding_differences'], 'floorplan_and_trace':True}
        mcpat_to_hotspot.write_trace(output/'zero.ptrace',names,[0]*len(names))
        zero = thermal_run('hotspot-zero','zero.ptrace','zero.k')
        require(all(abs(t-ambient) <= .02 for t in zero.values()), 'Zero power did not return ambient')
        mcpat_to_hotspot.write_trace(output/'double.ptrace',names,[2*v for v in values])
        double = thermal_run('hotspot-double','double.ptrace','double.k')
        residuals = {n:double[n]-ambient-2*(kelvin[n]-ambient) for n in names}
        require(all(abs(v) <= .04 for v in residuals.values()), 'Steady thermal scaling check failed')
        mcpat_to_hotspot.write_trace(output/'reordered.ptrace',names[::-1],values[::-1])
        reordered = thermal_run('hotspot-reordered','reordered.ptrace','reordered.k')
        require(all(abs(reordered[n]-kelvin[n]) <= .02 for n in names), 'HotSpot name mapping check failed')
        checks.update(zero_power_kelvin=zero, double_power_linear_residual_kelvin=residuals,
                      reordered_columns_match=True)
        require(all(sha(p) == digest for p,digest in manifest['input_sha256'].items()), 'Source changed during run')
        checks['source_files_unchanged'] = True
        write_json(output/'verification.json',checks)
        metrics = {'scope':model['scope'], 'model_id':model['model_id'], 'workload':meta['workload'],
                   'input':meta['input'], 'cores':meta['simulated_cores'], 'width':meta['pipeline_width'],
                   'roi_seconds':normalized['roi_seconds'], 'dynamic_w':sum(c['dynamic_w'] for c in power['components']),
                   'leakage_w':sum(c['leakage_w'] for c in power['components']),
                   'total_power_w':power['sum_power_w'], 'area_mm2':power['sum_area_mm2'],
                   'temperature_c':{n:round(t-273.15,2) for n,t in kelvin.items()},
                   'max_steady_temperature_c':round(max(kelvin.values())-273.15,2),
                   'hottest_blocks':[n for n,t in kelvin.items() if t == max(kelvin.values())],
                   'assumptions':model['assumptions'],
                   'integration_checks_passed':True, 'silicon_accuracy_validated':False,
                   'leakage_temperature_feedback':bool(feedback), 'leakage_kelvin':leakage_kelvin,
                   'leakage_kelvin_clamped':clamped, 'leakage_iterations':history}
        write_json(output/'metrics.json',metrics)
        manifest['completed'] = True
        print(json.dumps({k:v for k,v in metrics.items() if k != 'assumptions'},indent=2),flush=True)
    except Exception as exc:
        manifest['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        manifest['wall_seconds'] = time.monotonic()-started
        manifest['output_sha256'] = {p.name:sha(p) for p in output.iterdir() if p.is_file() and p.name != 'manifest.json'}
        write_json(output/'manifest.json',manifest)
        print(f'Evidence: {output}',flush=True)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot',type=Path,default=project/'results/pilot/20261025-201536-618041')
    parser.add_argument('--model',type=Path,default=project/'configs/power_thermal.json')
    parser.add_argument('--toolchain',type=Path,default=Path.home()/'projects/swe3021-toolchain')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--core-config',type=Path,help='default: core_config.json saved in the gem5 run folder')
    args = parser.parse_args()
    run(args.pilot.resolve(),args.model.resolve(),args.toolchain.resolve(),args.output.resolve() if args.output else None,
        args.core_config.resolve() if args.core_config else None)
