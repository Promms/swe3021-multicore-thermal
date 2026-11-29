"""Inspect local installation; tool availability does not imply flow validation."""
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

project = Path(__file__).resolve().parents[1]
root = Path.home() / 'projects/swe3021-toolchain'
lock = json.loads((project / 'configs/tools.lock.json').read_text())
executables = {'gem5': 'gem5/build/X86/gem5.opt', 'mcpat': 'mcpat/mcpat', 'hotspot': 'hotspot/hotspot'}
checks = {}
for name, relative in executables.items():
    binary = root / relative
    checkout = root / name
    actual = None
    if (checkout / '.git').exists():
        actual = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    checks[name] = {'binary': str(binary), 'executable': os.access(binary, os.X_OK),
                    'commit': actual, 'matches_lock': actual == lock[name]['commit']}
    if 'patch' in lock[name]:
        patch = project / lock[name]['patch']
        checks[name]['patch_applied'] = (checkout / '.git').exists() and subprocess.run(
            ['git', '-C', str(checkout), 'apply', '--reverse', '--check', str(patch)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
packages = {}
for name in ('numpy', 'matplotlib'):
    try:
        packages[name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        packages[name] = None
ready = all(c['executable'] and c['matches_lock'] and c.get('patch_applied', True)
            for c in checks.values()) and all(packages.values())
print(json.dumps({'platform': platform.platform(), 'python': sys.version.split()[0],
                  'tool_root': str(root), 'tools': checks, 'packages': packages,
                  'scons': shutil.which('scons'), 'kvm_available': os.access('/dev/kvm', os.R_OK | os.W_OK),
                  'installation_ready': ready,
                  'integrated_parsec_flow_validated': False}, indent=2))
sys.exit(0 if ready else 1)

