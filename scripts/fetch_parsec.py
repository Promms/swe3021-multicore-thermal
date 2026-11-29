"""Download pinned official resources; verify expanded files before use."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

project = Path(__file__).resolve().parents[1]
root = Path(os.environ.get('TOOL_ROOT', Path.home() / 'projects/swe3021-toolchain'))
destination = root / 'resources'
destination.mkdir(parents=True, exist_ok=True)
resources = json.loads((project / 'configs/resources.lock.json').read_text())


def checksum(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'md5').hexdigest()


for resource in resources:
    target = destination / resource['filename']
    if target.exists():
        if checksum(target) != resource['md5sum']:
            raise SystemExit(f'Existing file has a different checksum; preserved: {target}')
        print(f'Verified existing {target.name}', flush=True)
        continue
    download = target.with_suffix(target.suffix + ('.gz.part' if resource['is_zipped'] else '.part'))
    print(f'Downloading {resource["id"]} to {download}', flush=True)
    subprocess.run(['aria2c', '--continue=true', '--max-connection-per-server=8', '--split=8',
                    '--file-allocation=none', '--auto-file-renaming=false',
                    '--console-log-level=warn', '--show-console-readout=false',
                    '--summary-interval=30', '--download-result=hide',
                    '--dir', str(destination), '--out', download.name, resource['url']], check=True)
    candidate = download
    if resource['is_zipped']:
        candidate = target.with_suffix(target.suffix + '.unpacked.part')
        print(f'Extracting {target.name}', flush=True)
        with gzip.open(download, 'rb') as source, candidate.open('wb') as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
    print(f'Verifying {target.name}', flush=True)
    actual = checksum(candidate)
    if actual != resource['md5sum']:
        raise SystemExit(f'Checksum mismatch for {candidate}: {actual}; files preserved for inspection')
    candidate.rename(target)
    if resource['is_zipped']:
        download.unlink()
    print(f'Verified {target} ({target.stat().st_size} bytes)', flush=True)

print('Resources downloaded and checked. PARSEC boot/ROI and gem5 25.1 compatibility still require validation.')

