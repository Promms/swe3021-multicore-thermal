"""Split saved McPAT power into core logic / caches by level / bus / memory controller; never rerun tools.

The parts follow whatever cache levels McPAT reported (private L2 inside each core, shared L2 or L3),
and the workloads and sweep values come from configs/experiments.json.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from problem1.gem5_to_mcpat import require
from problem1.mcpat_to_hotspot import sections
from scripts.experiment_matrix import rows as matrix_rows

PART_STYLE = {'core_logic': ('Core logic', '#157f8c'), 'l1_cache': ('L1 caches', '#5761bd'),
              'private_l2': ('Private L2s', '#3f8fd2'), 'shared_l2': ('Shared L2', '#db8446'),
              'shared_l3': ('Shared L3', '#db8446'), 'bus': ('Buses (interconnect)', '#b0457b'),
              'memory_controller': ('Memory controllers', '#7a8691')}


def breakdown(log, cores):
    text = Path(log).read_text()

    def total(heading, count):
        items = sections(text, heading)
        require(len(items) == count, f'Expected {count} sections: {heading} in {log}')
        return (sum(i['Runtime Dynamic'] for i in items),
                sum(i['Subthreshold Leakage'] + i['Gate Leakage'] for i in items))

    shared = {name: total(heading, 1) for name, heading in [('shared_l2', 'Total L2s:'), ('shared_l3', 'Total L3s:')]
              if sections(text, heading)}
    core = total('Core:', cores)
    l1 = [a + b for a, b in zip(total('Instruction Cache:', cores), total('Data Cache:', cores))]
    # Without a shared L2 total, McPAT reports one private L2 inside each Core section.
    private = total('L2', cores) if 'shared_l2' not in shared else (0, 0)
    logic = tuple(c - a - b for c, a, b in zip(core, l1, private))
    require(all(x >= 0 for x in logic), f'Cache parts exceed core power: {log}')
    parts = {'core_logic': logic, 'l1_cache': tuple(l1)}
    if 'shared_l2' not in shared:
        parts['private_l2'] = private
    parts.update(shared)
    parts['bus'] = total(r'Total NoCs \(Network/Bus\):', 1)
    parts['memory_controller'] = total(r'Total MCs: \d+ Memory Controllers', 1)
    return parts


def main(base, experiments):
    table = list(csv.DictReader((base / 'comparison.csv').open(encoding='utf-8')))
    out = []
    for row in table:
        parts = breakdown(base / 'integrated' / row['run_id'] / 'mcpat.log', int(row['cores']))
        total = sum(d + s for d, s in parts.values())
        require(math.isclose(total, float(row['total_power_w']), rel_tol=1e-4),
                f'Breakdown does not sum to total power: {row["run_id"]}')
        record = {k: row[k] for k in ['sweep', 'workload', 'cores', 'width', 'run_id']}
        for name, (dynamic, static) in parts.items():
            record.update({f'{name}_dynamic_w': dynamic, f'{name}_static_w': static, f'{name}_w': dynamic + static})
        record.update(dynamic_w=sum(d for d, _ in parts.values()), static_w=sum(s for _, s in parts.values()),
                      total_power_w=total)
        out.append(record)
    names = [n for n in PART_STYLE if f'{n}_w' in out[0]]
    require(all(set(names) == {n for n in PART_STYLE if f'{n}_w' in r} for r in out), 'Mixed cache layouts in one sweep')
    with (base / 'power-breakdown.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(out[0]))
        writer.writeheader()
        writer.writerows(out)

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    matrix = list(matrix_rows(experiments))
    workloads = experiments['workloads']
    stacks = {'components': ([f'{n}_w' for n in names], [PART_STYLE[n][0] for n in names], [PART_STYLE[n][1] for n in names]),
              'dynamic-static': (['dynamic_w', 'static_w'], ['Runtime dynamic', 'Static (leakage)'], ['#db8446', '#5761bd'])}
    for sweep in experiments['sweeps']:
        key = 'cores' if sweep == 'cores' else 'width'
        settings = sorted({int(r[3 if key == 'cores' else 4]) for r in matrix if r[0] == sweep})
        step = .8 / len(settings)
        for stem, (fields, labels, colors) in stacks.items():
            fig, ax = plt.subplots(figsize=(10, 3.8), layout='constrained')
            ticks, ticklabels = [], []
            for w, workload in enumerate(workloads):
                group = sorted((r for r in out if r['sweep'] == sweep and r['workload'] == workload), key=lambda r: int(r[key]))
                require(len(group) == len(settings), f'Expected {len(settings)} rows: {sweep}/{workload}')
                for i, r in enumerate(group):
                    x, bottom = w + (i - (len(settings) - 1) / 2) * step, 0
                    for field, label, color in zip(fields, labels, colors):
                        ax.bar(x, r[field], step * .85, bottom=bottom, color=color, label=label if not ticks else None)
                        bottom += r[field]
                    ax.text(x, bottom, f'{bottom:.0f}', ha='center', va='bottom', fontsize=7)
                    ticks.append(x)
                    ticklabels.append(f'{r[key]}\n{workload}' if i == len(group) // 2 else r[key])
            ax.set_xticks(ticks, ticklabels)
            ax.set_ylabel('Average modeled die power (W)')
            ax.set_xlabel(f"Configuration ({'cores' if key == 'cores' else 'wide'}) per workload")
            ax.margins(y=.18)
            ax.grid(axis='y', color='#e6ebef', linewidth=.6)
            ax.set_axisbelow(True)
            ax.spines[['top', 'right']].set_visible(False)
            ax.legend(ncols=len(fields), frameon=False, loc='upper left', fontsize=8)
            for suffix in ['png', 'svg']:
                fig.savefig(base / 'figures' / f'{sweep}-power-{stem}.{suffix}', dpi=180)
            plt.close(fig)
    return out, names


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--experiments', type=Path, default=PROJECT / 'configs/experiments.json')
    args = parser.parse_args()
    records, names = main(args.input.resolve(), json.loads(args.experiments.read_text(encoding='utf-8')))
    print(f'{len(records)} rows; share of total power by part:')
    for r in records:
        print(f"{r['sweep']:6}{r['run_id']:22}" + ' '.join(f"{n}={r[n + '_w'] / r['total_power_w'] * 100:5.1f}%" for n in names)
              + f"  static={r['static_w'] / r['total_power_w'] * 100:5.1f}%  total={r['total_power_w']:.1f}W")
