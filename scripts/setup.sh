#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
TOOL_ROOT="${TOOL_ROOT:-$HOME/projects/swe3021-toolchain}"
export TOOL_ROOT PROJECT_DIR
mkdir -p "$TOOL_ROOT/logs"
python3 - <<'PY'
import json
import os
from pathlib import Path
import subprocess

root = Path(os.environ['TOOL_ROOT'])
lock = json.loads((Path(os.environ['PROJECT_DIR']) / 'configs/tools.lock.json').read_text())
for name, spec in lock.items():
    target = root / name
    if not target.exists():
        subprocess.run(['git', 'clone', '--depth', '1', '--branch', spec['ref'], spec['url'], str(target)], check=True)
        subprocess.run(['git', '-C', str(target), 'fetch', '--depth', '1', 'origin', spec['commit']], check=True)
        subprocess.run(['git', '-C', str(target), 'checkout', '--detach', spec['commit']], check=True)
    actual = subprocess.check_output(['git', '-C', str(target), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != spec['commit']:
        raise SystemExit(f'{name}: existing checkout differs from tools.lock.json; preserve and inspect it before continuing')
    if 'patch' in spec:
        patch = Path(os.environ['PROJECT_DIR']) / spec['patch']
        command = ['git', '-C', str(target), 'apply']
        applied = subprocess.run(command + ['--reverse', '--check', str(patch)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if not applied:
            subprocess.run(command + ['--check', str(patch)], check=True)
            subprocess.run(command + [str(patch)], check=True)
    print(f'{name}: {actual}', flush=True)
PY
if [[ ! -x "$TOOL_ROOT/venv/bin/python" ]]; then
    /usr/bin/python3 -m venv "$TOOL_ROOT/venv"
fi
"$TOOL_ROOT/venv/bin/python" -m pip install -r "$PROJECT_DIR/requirements.txt"
"$TOOL_ROOT/venv/bin/python" -m pip freeze > "$TOOL_ROOT/logs/python-packages.txt"
make -C "$TOOL_ROOT/mcpat" -j2 CXX=g++ CC=gcc > "$TOOL_ROOT/logs/build-mcpat.log" 2>&1
make -C "$TOOL_ROOT/hotspot" -j2 > "$TOOL_ROOT/logs/build-hotspot.log" 2>&1
cd "$TOOL_ROOT/gem5"
scons build/X86/gem5.opt -j4 --linker=lld > "$TOOL_ROOT/logs/build-gem5.log" 2>&1
printf 'Build complete. Logs: %s/logs\n' "$TOOL_ROOT"

