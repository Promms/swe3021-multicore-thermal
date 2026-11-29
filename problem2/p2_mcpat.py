"""McPAT input for a Problem 2 gem5 run (plan step 2, D2-D4).

Reads one or more stats dumps of a p2_fs.py run (3-level Ruby, Garnet 4x4 mesh,
16 O3 cores) and writes mcpat.xml, normalized.json and mapping-audit.json.
The core model is Problem 1's (problem1.gem5_to_mcpat.core_component). Caches
are Ruby: see configs/power_thermal_p2.json for how their counters map.

Run: python3 -m problem2.p2_mcpat <gem5 outdir> <output dir> [--dumps 0-19] [--temperature K]
"""
import argparse
import copy
import gzip
import json
import math
import re
from pathlib import Path
import xml.etree.ElementTree as ET

from problem1.gem5_to_mcpat import (Mapping, buffer_sizes, core_component, finish_template,
                                    memory_controller, require, write_json)

PROJECT = Path(__file__).resolve().parents[1]
BANKS = 16


def stats_file(run):
    """power.txt.gz (step 2 trace records) if the run has one, else stats.txt."""
    run = Path(run)
    return run / 'power.txt.gz' if (run / 'power.txt.gz').exists() else run / 'stats.txt'


def parse_dumps(path):
    """Every dump of a stats file as {name: value}, plus every name printed."""
    path = Path(path)
    text = gzip.open(path, 'rt').read() if path.suffix == '.gz' else path.read_text()
    dumps, seen, cur = [], set(), None
    for line in text.splitlines():
        if 'Begin Simulation Statistics' in line:
            cur = {}
            continue
        if 'End Simulation Statistics' in line:
            dumps.append(cur)
            cur = None
            continue
        fields = line.split()
        if cur is None or len(fields) < 2 or fields[0].startswith(('#', '-')):
            continue
        seen.add(fields[0])
        try:
            cur[fields[0]] = float(fields[1])
        except ValueError:
            continue
    return dumps, seen


def read_dumps(path, chosen, parsed=None):
    """Sum the chosen dumps (0-based). Only count stats are used, so sums are valid.
    Also returns every stat name printed in any dump of the file."""
    dumps, seen = parsed or parse_dumps(path)
    require(len(dumps) >= max(chosen) + 1, f'{path} has {len(dumps)} dumps')
    result = {}
    for i in chosen:
        for k, v in dumps[i].items():
            result[k] = result.get(k, 0) + v
    return result, seen


def stat_path(path):
    """config.json pads list indices (cores00); stats.txt does not (cores0)."""
    return re.sub(r'(?<=[a-z_])0+(?=\d)', '', path)


def ruby_cache(m, component, cache, kind):
    """Map one Ruby CacheMemory to McPAT read/write accesses and misses."""
    path = stat_path(cache['path']) + '.'
    m.count(path + 'm_demand_accesses')    # must exist: proves the cache is in this dump
    counts = {}
    for name in ['m_demand_misses', 'numDataArrayReads', 'numDataArrayWrites']:
        key = path + name
        if key in m.stats:
            counts[name] = m.count(key)
        else:
            counts[name] = 0
            m.audit['zero_suppressed/' + key] = {'value': 0, 'source': key, 'unit': 'count',
                                                 'rule': 'CacheMemory stat has nozero; absent means 0'}
    rule = 'power_thermal_p2.json assumption 2'
    m.set(component, 'stat', 'read_accesses', counts['numDataArrayReads'] + counts['m_demand_misses'],
          [path + 'numDataArrayReads', path + 'm_demand_misses'], rule)
    m.set(component, 'stat', 'read_misses', counts['m_demand_misses'], path + 'm_demand_misses', rule)
    m.set(component, 'stat', 'write_accesses', counts['numDataArrayWrites'], path + 'numDataArrayWrites', rule)
    # L1D: McPAT's write-back branch drives the miss, fill, prefetch and
    # write-back buffers (and one more tag read) from write_misses only; every
    # demand miss counts as one (plan section 6, 2026-11-27). Other caches: 0.
    if kind == 'dcache':
        m.set(component, 'stat', 'write_misses', counts['m_demand_misses'], path + 'm_demand_misses', rule)
    else:
        m.set(component, 'stat', 'write_misses', 0, 'model policy', rule)
    m.set(component, 'stat', 'conflicts', 0, 'model policy', 'Not separately modeled')
    return {'kind': kind, 'path': path[:-1], **counts}


def cache_config(cache, latency, mc_model, tbes, extra):
    fields = [cache['size'], 64, cache['assoc'], mc_model['cache_banks'], mc_model['cache_throughput'], latency]
    return ','.join(map(str, fields + extra)), f"{tbes},{tbes},{mc_model['absent_prefetch_buffer_entries']},{tbes}"


def convert(run, output, dumps, model_path=PROJECT / 'configs/power_thermal_p2.json',
            template_path=Path.home() / 'projects/swe3021-toolchain/mcpat/ProcessorDescriptionFiles/Xeon.xml',
            temperature=None, parsed=None, core_points=None):
    """core_points: {core: (MHz or None, V)} for cores at another V/F point (step 6 GDVFS).
    Such a core gets that clock_rate and vdd, and total cycles = interval x clock."""
    run, output = Path(run), Path(output)
    core_points = core_points or {}
    output.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((run / 'config.json').read_text())
    spec = json.loads((PROJECT / 'configs/core_haswell.json').read_text())
    model = json.loads(Path(model_path).read_text())
    mc_model, lat = model['mcpat'], model['cache_latency_cycles']
    stats, seen = read_dumps(stats_file(run), sorted(set(dumps)), parsed)
    m = Mapping(stats)
    board = cfg['board']
    ruby = board['cache_hierarchy']['ruby_system']
    cores = [c['core'] for c in board['processor']['cores']]
    l1s, l2s, llcs = ruby['l1_controllers'], ruby['l2_controllers'], ruby['l3_controllers']
    routers = ruby['network']['routers']
    require(len(cores) == len(l1s) == len(l2s) == len(llcs) == len(routers) == BANKS,
            'Expected 16 cores, L1s, L2s, LLC banks and routers')
    require(ruby['block_size_bytes'] == 64, 'Expected 64 B blocks')
    # A core that slept through the dumps omits its nozero counters. Every core
    # counter printed by any core in any dump of the run is 0 when absent.
    prefixes = [stat_path(c['path']) + '.' for c in cores]
    suffixes = {k[len(pre):] for pre in prefixes for k in seen if k.startswith(pre)}
    for pre in prefixes:
        for suffix in suffixes - {k[len(pre):] for k in m.stats if k.startswith(pre)}:
            m.stats[pre + suffix] = 0
            m.audit['absent_core_counter/' + pre + suffix] = {
                'value': 0, 'source': pre + suffix, 'unit': 'count',
                'rule': 'Printed by some core in some dump of this run but not here (nozero); 0'}
    ticks, freq = m.count('simTicks'), m.count('simFreq') / len(dumps)
    period = board['clk_domain']['clock'][0]
    cycles, clock = ticks / period, round(freq / period / 1e6)
    core_points = {i: (mhz or clock, vdd) for i, (mhz, vdd) in core_points.items()}   # None = board clock
    core_cycles = [ticks / freq * core_points[i][0] * 1e6 if i in core_points else cycles
                   for i in range(BANKS)]
    for i, pre in enumerate(prefixes):
        cycles_i = core_cycles[i]
        # quiesceCycles is added on wake-up for the whole sleep, which can start
        # before the stats reset (seen: 1.2e10 in a 5e5-cycle dump). Not per dump.
        m.audit['ignored/' + pre + 'quiesceCycles'] = {
            'value': m.stats.get(pre + 'quiesceCycles', 0), 'source': pre + 'quiesceCycles', 'unit': 'count',
            'rule': 'Accumulated over the whole sleep at wake-up, not per dump; replaced by 0'}
        m.stats[pre + 'quiesceCycles'] = 0
        # numCycles also takes the slept cycles at wake-up, so it can pass the dump length.
        if m.stats[pre + 'numCycles'] > cycles_i:
            m.audit['clamped/' + pre + 'numCycles'] = {
                'value': m.stats[pre + 'numCycles'], 'source': pre + 'numCycles', 'unit': 'count',
                'rule': 'Wake-up accounting spans the stats reset; clamped to the dump cycles'}
            m.stats[pre + 'numCycles'] = cycles_i
    tree = ET.parse(template_path)
    system = tree.getroot().find('component')
    templates = {c.get('name'): copy.deepcopy(c) for c in system.findall('component')}
    for c in system.findall('component'):
        system.remove(c)
    p = lambda c, n, v, s='config.json + power_thermal_p2.json', r='explicit model parameter': m.set(c, 'param', n, v, s, r, 'model parameter')
    s = lambda c, n, v, src='model policy', r='explicit approximation': m.set(c, 'stat', n, v, src, r)
    for name, value in dict(number_of_cores=BANKS, number_of_L1Directories=0, number_of_L2Directories=0,
                            number_of_L2s=BANKS, Private_L2=1, number_of_L3s=BANKS, number_of_NoCs=1,
                            homogeneous_cores=0, homogeneous_NoCs=0, homogeneous_L1Directories=0,
                            homogeneous_L2Directories=0, homogeneous_L2s=0, homogeneous_L3s=0,
                            number_cache_levels=3, core_tech_node=model['technology_nm'],
                            target_core_clockrate=clock,
                            temperature=model['leakage_reference_kelvin'] if temperature is None else temperature,
                            interconnect_projection_type=mc_model['interconnect_projection_type'],
                            device_type=mc_model['device_type'], longer_channel_device=mc_model['longer_channel_device'],
                            power_gating=mc_model['power_gating'], machine_bits=spec['isa']['machine_bits'],
                            virtual_address_width=spec['isa']['virtual_address_width'],
                            physical_address_width=spec['isa']['physical_address_width']).items():
        p(system, name, value)
    s(system, 'total_cycles', cycles, ['simTicks', 'board.clk_domain.clock'], 'simTicks / clock ticks')
    s(system, 'idle_cycles', 0, 'system envelope', 'Per-core idle retained separately')
    s(system, 'busy_cycles', cycles, 'system envelope', 'Whole interval')
    normalized = {'dumps': sorted(dumps), 'seconds': ticks / freq, 'ticks': ticks, 'cycles': cycles,
                  'clock_mhz_mcpat': clock,
                  'core_points': {str(i): list(v) for i, v in sorted(core_points.items())},
                  'cores': [], 'caches': [], 'routers': []}
    for i, core in enumerate(cores):
        core = dict(core, path=stat_path(core['path']))

        def l1_caches(component, i=i):
            for label, cache, latency in [('icache', l1s[i]['Icache'], lat['l1i']),
                                          ('dcache', l1s[i]['Dcache'], lat['l1d'])]:
                target = component.find(f"component[@name='{label}']")
                config, buffers = cache_config(cache, latency, mc_model, l1s[i]['number_of_TBEs'],
                                               [64 * 8, int(label == 'dcache')])
                p(target, label + '_config', config, cache['path'], 'Ruby size/assoc; Haswell latency')
                p(target, 'buffer_sizes', buffers, l1s[i]['path'], 'number_of_TBEs for all buffers')
                normalized['caches'].append(ruby_cache(m, target, cache, label))
        mhz, vdd = core_points.get(i, (clock, model['vdd']))
        normalized['cores'].append(core_component(m, templates, system, core, i, core_cycles[i], mhz,
                                                  dict(model, vdd=vdd), spec['isa']['machine_bits'],
                                                  l1_caches, allow_idle=True))

    def shared(name, slot, i, ctrl, cache, latency, extra, kind):
        comp = copy.deepcopy(templates[name[:2] + '0'])
        comp.set('id', f'system.{name}{i}')
        comp.set('name', f'{name}{i}')
        system.append(comp)
        config, buffers = cache_config(cache, latency, mc_model, ctrl['number_of_TBEs'], extra)
        p(comp, slot, config, cache['path'], 'Ruby size/assoc; Haswell latency')
        p(comp, 'buffer_sizes', buffers, ctrl['path'], 'number_of_TBEs for all buffers')
        for n, v in dict(clockrate=clock, vdd=model['vdd'], ports=mc_model['cache_ports'],
                         device_type=mc_model['device_type']).items():
            p(comp, n, v)
        normalized['caches'].append(ruby_cache(m, comp, cache, kind))
        s(comp, 'duty_cycle', mc_model['unit_duty_cycle'], 'peak model policy', 'Peak only')

    for i in range(BANKS):
        shared('L2', 'L2_config', i, l2s[i], l2s[i]['cache'], lat['l2'], [64 * 8, 1], 'l2')
    for i in range(BANKS):
        shared('L3', 'L3_config', i, llcs[i], llcs[i]['L2cache'], lat['llc_bank'], [1], 'llc')
    noc = copy.deepcopy(templates['noc0'])
    noc.set('id', 'system.NoC0')
    noc.set('name', 'noc0')
    system.append(noc)
    net = ruby['network']
    for n, v in dict(clockrate=clock, vdd=model['vdd'], flit_bits=net['ni_flit_size'] * 8, **mc_model['noc']).items():
        p(noc, n, v, net['path'] + ' + power_thermal_p2.json', 'Garnet 4x4 mesh')
    # Router stats are legacy stats named after the padded config path (routers00).
    keys = [r['path'] + '.crossbar_activity' for r in routers]
    activity = [m.count(k) for k in keys]
    s(noc, 'total_accesses', sum(activity), keys, 'Sum of router crossbar traversals (flits)')
    s(noc, 'duty_cycle', mc_model['unit_duty_cycle'], 'peak model policy', 'Peak only')
    normalized['routers'] = [{'path': r['path'], 'crossbar_activity': a} for r, a in zip(routers, activity)]
    controllers = [dict(c, path=stat_path(c['path'])) for c in board['memory']['mem_ctrl']]
    memory_controller(m, templates, system, controllers, freq, model, 64, spec['isa']['physical_address_width'])
    finish_template(m, templates, system, template_path)
    ET.indent(tree, space='  ')
    tree.write(output / 'mcpat.xml', encoding='utf-8', xml_declaration=True)
    write_json(output / 'normalized.json', normalized)
    write_json(output / 'mapping-audit.json', m.audit)
    return normalized


def dump_range(text):
    a, _, b = text.partition('-')
    return list(range(int(a), int(b or a) + 1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('output')
    ap.add_argument('--dumps', default='0', help='e.g. 3 or 0-19 (summed)')
    ap.add_argument('--temperature', type=int)
    a = ap.parse_args()
    convert(a.run, a.output, dump_range(a.dumps), temperature=a.temperature)
