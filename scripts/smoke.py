"""Run three independent installation examples, never label them project results."""
from datetime import datetime
import json
import math
from pathlib import Path
import subprocess

project = Path(__file__).resolve().parents[1]
root = Path.home() / 'projects/swe3021-toolchain'
output = project / 'results/smoke' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
output.mkdir(parents=True)
checks = {}


def run(name, command, cwd):
    with (output / f'{name}.log').open('w') as log:
        subprocess.run([str(arg) for arg in command], cwd=cwd, stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=300)
    return (output / f'{name}.log').read_text()


try:
    log = run('gem5', [root / 'gem5/build/X86/gem5.opt', '-d', output / 'gem5',
                      project / 'problem1/smoke_o3.py', '--binary',
                      root / 'gem5/tests/test-progs/hello/bin/x86/linux/hello'], project)
    if 'Hello world!' not in log:
        raise RuntimeError('gem5 did not produce the expected guest output')
    stats = (output / 'gem5/stats.txt').read_text()
    if 'simInsts' not in stats:
        raise RuntimeError('gem5 did not write instruction statistics')
    checks['gem5_o3_hello'] = 'passed'

    log = run('mcpat', [root / 'mcpat/mcpat', '-infile',
                       root / 'mcpat/ProcessorDescriptionFiles/Xeon.xml', '-print_level', '0'], root / 'mcpat')
    if 'Runtime Dynamic' not in log or 'Subthreshold Leakage' not in log:
        raise RuntimeError('McPAT power fields are missing')
    checks['mcpat_official_xeon_example'] = 'passed'

    steady = output / 'hotspot.steady'
    example = root / 'hotspot/examples/example1'
    run('hotspot', [root / 'hotspot/hotspot', '-c', example / 'example.config',
                   '-f', example / 'ev6.flp', '-p', example / 'gcc.ptrace',
                   '-materials_file', example / 'example.materials',
                   '-model_type', 'block', '-steady_file', steady.name], output)
    temperatures = [float(line.split()[1]) for line in steady.read_text().splitlines() if line.strip()]
    if not temperatures or not all(math.isfinite(value) and value > 0 for value in temperatures):
        raise RuntimeError('HotSpot steady-state output is empty or invalid')
    checks['hotspot_official_example1'] = 'passed'
finally:
    summary = {'scope': 'independent installation smoke tests; not PARSEC results',
               'checks': checks, 'all_passed': len(checks) == 3,
               'integrated_flow_validated': False}
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    print(f'Evidence: {output}')

