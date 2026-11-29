"""Per-event energy model from McPAT (plan step 2, D2) and its linearity check.

McPAT takes 56 s per run, too slow for every 0.1M-cycle interval. So McPAT is
run a few dozen times on one reference interval and the model is
    E_out = P0_out * t + sum_f e_f * x_f
for each output (the seven parts of core i, LLC bank i, NoC, memory
controller). x_f are the McPAT input stats that change between intervals;
ratio stats (pipeline_duty_cycle) enter as value * total_cycles so that E
stays proportional to time. P0 comes from a run with all activity 0, each
e_f from a run with that stat doubled in every instance.

Run:
  python3 -m problem2.p2_energy build <gem5 outdir> <work dir> --ref 7 --dumps 0-19
  python3 -m problem2.p2_energy check <gem5 outdir> <work dir> --dumps 0-19
"""
import argparse
import concurrent.futures
import copy
import json
import re
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

from problem1.mcpat_to_hotspot import sections
from problem1.gem5_to_mcpat import require
from problem2.p2_mcpat import convert, dump_range, parse_dumps, stats_file

MCPAT = Path.home() / 'projects/swe3021-toolchain/mcpat_p2/mcpat'     # McPAT + patches/mcpat-l1d-ports.patch
BANKS = 16
RATIO = {'pipeline_duty_cycle'}
# Thermal blocks of one core (plan section 6, 2026-11-27): McPAT's five core
# units, the private L2 that McPAT prints inside the core, and 'rest' = the
# core total minus those six (area and leakage that McPAT lists under no unit).
UNITS = {'ifu': 'Instruction Fetch Unit:', 'ren': 'Renaming Unit:', 'lsu': 'Load Store Unit:',
         'mmu': 'Memory Management Unit:', 'exu': 'Execution Unit:', 'l2': 'L2'}
PARTS = list(UNITS) + ['rest']
METRICS = ['Area', 'Leakage', 'Runtime Dynamic']


def unit_sections(text, heading):
    """As problem1 sections(), but Gate Leakage may be absent: McPAT prints
    none for the MMU (5e-5 W, which then stays in 'rest')."""
    lines, result = text.splitlines(), []
    for i, line in enumerate(lines):
        if line.strip() != heading:
            continue
        values = {}
        for following in lines[i + 1:]:
            if values and not following.strip():
                break
            match = re.fullmatch(r'\s*(Area|Runtime Dynamic|Subthreshold Leakage|Gate Leakage)\s*=\s*(\S+)\s+(W|mm\^2)\s*',
                                 following)
            if match:
                require(match.group(1) not in values, f'Duplicate McPAT metric: {match.group(1)}')
                values[match.group(1)] = float(match.group(2))
        require({'Area', 'Runtime Dynamic', 'Subthreshold Leakage'} <= values.keys(), f'Incomplete McPAT section: {line}')
        result.append({'Area': values['Area'], 'Runtime Dynamic': values['Runtime Dynamic'],
                       'Leakage': values['Subthreshold Leakage'] + values.get('Gate Leakage', 0.0)})
    return result


def core_parts(log_text):
    """{core{i}_{part}: {Area mm^2, Leakage W, Runtime Dynamic W}} from a print_level 5 McPAT log."""
    cores = unit_sections(log_text, 'Core:')
    units = {u: unit_sections(log_text, heading) for u, heading in UNITS.items()}
    require(len(cores) == BANKS and all(len(v) == BANKS for v in units.values()), 'Unexpected McPAT core layout')
    out = {}
    for i in range(BANKS):
        for u in UNITS:
            out[f'core{i}_{u}'] = units[u][i]
        out[f'core{i}_rest'] = {m: cores[i][m] - sum(units[u][i][m] for u in UNITS) for m in METRICS}
    return out


def outputs(log_text):
    """Runtime dynamic power (W) per output from a print_level 5 McPAT log."""
    dyn = lambda items: [x['Runtime Dynamic'] for x in items]
    llc = dyn(sections(log_text, 'L3'))
    noc, mc = dyn(sections(log_text, 'NOC')), dyn(sections(log_text, 'Memory Controller:'))
    require(len(llc) == BANKS and len(noc) == 1 and len(mc) == 1, 'Unexpected McPAT output layout')
    return {**{b: v['Runtime Dynamic'] for b, v in core_parts(log_text).items()},
            **{f'llc{i}': v for i, v in enumerate(llc)}, 'noc': noc[0], 'mc': mc[0]}


def outs(out):
    """Outputs of an owner: a core's seven parts, or the output itself."""
    return [f'{out}_{u}' for u in PARTS] if out.startswith('core') else [out]


def whole(power):
    """Per-output power with each core's parts summed (for the checks)."""
    result = {}
    for out, p in power.items():
        key = out.split('_')[0]
        result[key] = result.get(key, 0.0) + p
    return result


def owner(comp_id):
    """Owner of a McPAT component's power: core{i} (reported as its parts), llc{i}, noc or mc."""
    name = comp_id.split('.')[1]
    for prefix, out in [('core', 'core'), ('L2', 'core'), ('L3', 'llc')]:
        if name.startswith(prefix):
            return out + name[len(prefix):]
    return {'NoC0': 'noc', 'mc': 'mc'}.get(name)


def group(comp_id):
    """Feature group: the same stat of every instance (core3.icache -> core*.icache)."""
    parts = comp_id.split('.')
    head = re.sub(r'^(core|L2|L3|NoC)\d+$', r'\1*', parts[1])
    return '.'.join([head] + parts[2:])


def read_stats(xml_path):
    """{(comp_id, stat): value} for the stats of components that own an output."""
    tree = ET.parse(xml_path)
    result = {}
    for comp in tree.iter('component'):
        if comp.get('id').count('.') == 0 or owner(comp.get('id')) is None:
            continue
        for st in comp.findall('stat'):
            result[(comp.get('id'), st.get('name'))] = float(st.get('value'))
    return tree, result


def cycles_of(stats):
    return next(v for (c, n), v in stats.items() if c == 'system.core0' and n == 'total_cycles')


def features(stats_list):
    """Stats that change between the given intervals, grouped over instances."""
    keys = stats_list[0].keys()
    varying = {k for k in keys if len({s[k] for s in stats_list}) > 1}
    groups = {}
    for comp, name in sorted(varying):
        if name in ('idle_cycles', 'total_cycles'):
            continue     # idle = total - busy; total is the interval length
        groups.setdefault(f'{group(comp)}/{name}', []).append((comp, name))
    return groups


def x_value(stats, key, cycles):
    return stats[key] * (cycles if key[1] in RATIO else 1)


def write_variant(tree, stats, changes, path):
    tree = copy.deepcopy(tree)
    for comp in tree.iter('component'):
        for st in comp.findall('stat'):
            key = (comp.get('id'), st.get('name'))
            if key in changes:
                st.set('value', repr(changes[key]))
    tree.write(path, encoding='utf-8', xml_declaration=True)


def run_mcpat(xml_path):
    log = xml_path.with_suffix('.log')
    if not log.exists():
        with open(log, 'w') as out:
            subprocess.run([str(MCPAT), '-infile', xml_path.name, '-print_level', '5'],
                           cwd=xml_path.parent, stdout=out, stderr=subprocess.DEVNULL, check=True)
    return outputs(log.read_text())


def run_all(paths, jobs=3):
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        return dict(zip(paths, pool.map(run_mcpat, paths)))


def interval_inputs(run, work, dumps, model_path=None):
    """McPAT input of every interval (cheap: no McPAT run). model_path: power
    config (default configs/power_thermal_p2.json); only build needs another."""
    result, parsed = {}, None
    for d in dumps:
        out = work / f'dump{d}'
        if not (out / 'mcpat.xml').exists():
            parsed = parsed or parse_dumps(stats_file(run))
            convert(run, out, [d], parsed=parsed, **({'model_path': model_path} if model_path else {}))
        result[d] = read_stats(out / 'mcpat.xml')
    return result


def set_busy(stats, comp, busy):
    total = stats[(comp, 'total_cycles')]
    return {(comp, 'busy_cycles'): busy, (comp, 'idle_cycles'): total - busy}


def build(run, work, ref, dumps, model_path=None):
    work.mkdir(parents=True, exist_ok=True)
    inputs = interval_inputs(run, work, dumps, model_path)
    tree, base = inputs[ref]
    groups = features([s for _, s in inputs.values()])
    cycles = cycles_of(base)
    var = work / 'variants'
    var.mkdir(exist_ok=True)
    plans = {'ref': {}}
    zero = {}
    for keys in groups.values():
        for comp, name in keys:
            if name == 'busy_cycles':
                zero.update(set_busy(base, comp, 0))
            else:
                zero[(comp, name)] = 0.0
    plans['zero'] = zero
    for g, keys in groups.items():
        change = {}
        for comp, name in keys:
            v = base[(comp, name)]
            if name == 'busy_cycles':
                change.update(set_busy(base, comp, v + (base[(comp, 'total_cycles')] - v) / 2))
            elif name in RATIO:
                change[(comp, name)] = min(1.0, 2 * v) if v else 0.05
            else:
                change[(comp, name)] = 2 * v if v else 1000.0
        plans[g] = change
    paths = {}
    for i, (name, change) in enumerate(plans.items()):
        p = var / f'v{i:03d}.xml'
        write_variant(tree, base, change, p)
        paths[name] = p
    power = run_all(list(paths.values()))
    t = cycles / (float(tree.getroot().find("component/param[@name='target_core_clockrate']").get('value')) * 1e6)
    p_ref, p_zero = power[paths['ref']], power[paths['zero']]
    model = {'ref_dump': ref, 'seconds': t, 'cycles': cycles, 'p0': p_zero, 'energy': {}, 'groups': {}}
    for g, keys in groups.items():
        p_g = power[paths[g]]
        per = []
        for comp, name in keys:
            key = (comp, name)
            new = plans[g][key]
            dx = (new - base[key]) * (cycles if name in RATIO else 1)
            if dx == 0:
                continue     # e.g. a core already busy for the whole interval
            # Several stats of one group can share an output only for core
            # subcomponents, which are distinct groups; so one key per output here.
            per.append([(p_g[o] - p_ref[o]) * t / dx for o in outs(owner(comp))])
        # Instances share one structure; their energy per event should agree.
        # One value per output of the owner (seven parts for a core feature).
        model['energy'][g] = [sum(col) / len(per) for col in zip(*per)]
        totals = [sum(p) for p in per]
        model['groups'][g] = {'instances': len(per), 'min': min(totals), 'max': max(totals)}
    json.dump(model, open(work / 'model.json', 'w'), indent=1)
    print(f'model: {len(groups)} features, {len(plans)} McPAT runs, interval {t:.3e} s')
    return model


def predict(model, stats, scale=None):
    """Dynamic power (W) per output. scale: {output: (P0 factor, core event factor)}
    for a core at another V/F point (step 6). The event factor applies to the
    McPAT core's own stats (core*), not to its private L2, which stays on the
    Ruby clock; P0 is the McPAT core's (its L2 has none)."""
    scale = scale or {}
    t = cycles_of(stats) / model['cycles'] * model['seconds']
    energy = {out: p * t * scale.get(out.split('_')[0], (1, 1))[0] for out, p in model['p0'].items()}
    for (comp, name), v in stats.items():
        g = f'{group(comp)}/{name}'
        if g in model['energy']:
            out = owner(comp)
            factor = scale.get(out, (1, 1))[1] if g.startswith('core*') else 1
            x = x_value(stats, (comp, name), cycles_of(stats))
            for o, e in zip(outs(out), model['energy'][g]):
                energy[o] += factor * e * x
    return {out: e / t for out, e in energy.items()}


def check(run, work, dumps):
    model = json.load(open(work / 'model.json'))
    inputs = interval_inputs(run, work, dumps)
    direct = run_all([work / f'dump{d}' / 'mcpat.xml' for d in dumps])
    rows = []
    for d in dumps:
        got_parts = direct[work / f'dump{d}' / 'mcpat.xml']
        pred_parts = predict(model, inputs[d][1])
        got, pred = whole(got_parts), whole(pred_parts)
        err = {k: (pred[k] - got[k]) / got[k] if got[k] else 0.0 for k in got}
        total = (sum(pred.values()) - sum(got.values())) / sum(got.values())
        worst = max(err, key=lambda k: abs(err[k]))
        # Core parts: error against the core's total, so that a part near 0 W cannot dominate.
        part = {k: (pred_parts[k] - v) / got[k.split('_')[0]] for k, v in got_parts.items() if '_' in k and got[k.split('_')[0]]}
        worst_part = max(part, key=lambda k: abs(part[k]))
        rows.append({'dump': d, 'direct_w': sum(got.values()), 'model_w': sum(pred.values()),
                     'total_error': total, 'worst': worst, 'worst_error': err[worst],
                     'worst_part': worst_part, 'worst_part_error_of_core': part[worst_part],
                     'per_output': {k: [got_parts[k], pred_parts[k]] for k in got_parts}})
        print(f"dump {d}: direct {sum(got.values()):.3f} W model {sum(pred.values()):.3f} W "
              f"total {100 * total:+.2f}% worst {worst} {100 * err[worst]:+.2f}% "
              f"worst part {worst_part} {100 * part[worst_part]:+.3f}% of its core")
    json.dump(rows, open(work / 'check.json', 'w'), indent=1)


def check_points(run, work, dumps):
    """Step 6 (C3): for records of a GDVFS run, McPAT run directly with each
    low core's vdd against the V^2-scaled model. McPAT keeps the design
    clock_rate and the nominal total cycles here, so P0 is compared at V^2 only
    (the f factor on P0 is the cycle count, not a McPAT result)."""
    from problem2.p2_thermal import POINTS, scale_for
    model = json.load(open(work / 'model.json'))
    levels = json.load(open(Path(run) / 'gdvfs.json'))['levels']
    parsed = parse_dumps(stats_file(run))
    inputs = interval_inputs(run, work / 'points', dumps)
    xmls = []
    for d in dumps:
        out = work / 'points' / f'dump{d}' / 'direct'
        if not (out / 'mcpat.xml').exists():
            convert(run, out, [d], parsed=parsed,
                    core_points={i: (None, POINTS[l][1]) for i, l in enumerate(levels[d]) if l})
        xmls.append(out / 'mcpat.xml')
    direct = run_all(xmls)
    for d, x in zip(dumps, xmls):
        got, pred = whole(direct[x]), whole(predict(model, inputs[d][1], scale_for(levels[d], clock=False)))
        err = {k: (pred[k] - got[k]) / got[k] for k in got if got[k]}
        low = [i for i, l in enumerate(levels[d]) if l]
        worst = max(err, key=lambda k: abs(err[k]))
        low_err = max((abs(err[f'core{i}']) for i in low), default=0)
        print(f'dump {d}: {len(low)} low cores, total {100 * (sum(pred.values()) / sum(got.values()) - 1):+.2f}%, '
              f'worst {worst} {100 * err[worst]:+.2f}%, worst low core {100 * low_err:.2f}%')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['build', 'check', 'check-points'])
    ap.add_argument('run')
    ap.add_argument('work', type=Path)
    ap.add_argument('--ref', type=int, default=7)
    ap.add_argument('--dumps', default='0-19')
    ap.add_argument('--model', type=Path, help='build: power config (default configs/power_thermal_p2.json)')
    a = ap.parse_args()
    if a.mode == 'build':
        build(a.run, a.work, a.ref, dump_range(a.dumps), a.model)
    elif a.mode == 'check':
        check(a.run, a.work, dump_range(a.dumps))
    else:
        check_points(a.run, a.work, dump_range(a.dumps))
