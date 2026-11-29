"""Print the required sweep rows; this does not run simulations."""
import csv
import json
from pathlib import Path
import sys


def rows(config):
    for workload in config['workloads']:
        for cores in config['sweeps']['cores']['values']:
            width = config['sweeps']['cores']['fixed_width']
            baseline = min(config['sweeps']['cores']['values'])
            yield ['cores', workload, config['input'], cores, width,
                   f'{workload}_c{cores}_w{width}', f'{workload}_c{baseline}_w{width}']
        for width in config['sweeps']['width']['values']:
            cores = config['sweeps']['width']['fixed_cores']
            baseline = min(config['sweeps']['width']['values'])
            yield ['width', workload, config['input'], cores, width,
                   f'{workload}_c{cores}_w{width}', f'{workload}_c{cores}_w{baseline}']


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1] / 'configs/experiments.json'
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['sweep', 'workload', 'input', 'cores', 'width', 'run_id', 'baseline_run_id'])
    writer.writerows(rows(json.loads(path.read_text(encoding='utf-8'))))

