"""Problem 2 interval power and temperature (plan step 2, D3 and D5-D7).

  leakage    McPAT at 300..400 K (10 K steps) -> leakage W per output, interpolated
             at each block's temperature (D5).
  floorplan  4x4 tiles of core (with L1s and L2), LLC bank and router, plus a
             memory-controller strip (D6). Areas are McPAT's.
  power      per interval: dynamic from the per-event energy model
             (problem2.p2_energy), leakage from the table at the block
             temperature. An off LLC bank keeps only its tag/controller share.
  hotspot    steady state at the average power as the start, then a transient
             with one row per interval (D7). Leakage depends on temperature, so
             the trace is recomputed until the temperatures stop changing.

Run:
  python3 -m problem2.p2_thermal leakage <work dir> --xml <mcpat.xml>
  python3 -m problem2.p2_thermal run <gem5 outdir> <work dir> [--dumps 0-19]
  python3 -m problem2.p2_thermal selftest <work dir>
  python3 -m problem2.p2_thermal leakage-low <work dir> --xml <mcpat.xml>
  python3 -m problem2.p2_thermal leakage-fg <work dir> --xml <mcpat.xml>   (energy/leakage_fg, WaFFLe)
  python3 -m problem2.p2_thermal replay <gem5 outdir> <work dir> --start <start.steady> [--dumps 0-199]

Step 6 (GDVFS) uses an explicit stepping instead of the converged loop: the
leakage of record k is taken at the temperatures at the end of record k-1, so
the temperature is known right after each record while gem5 runs (Stepper).
replay runs the same Stepper over a finished run (baseline, or a check of an
online run).
"""
import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET

from problem1.gem5_to_mcpat import require, write_json
from problem1.mcpat_to_hotspot import sections, validate_floorplan, read_temperatures
from problem2.p2_energy import core_parts, interval_inputs, predict, read_stats, run_all, BANKS, PARTS
from problem2.p2_mcpat import convert, dump_range

PROJECT = Path(__file__).resolve().parents[1]
TOOLS = Path.home() / 'projects/swe3021-toolchain'
KELVINS = list(range(300, 401, 10))     # McPAT accepts 300-400 K in 10 K steps (cacti/io.cc)
# Our decision: an off bank keeps its tag array and controller on (plan section 3).
# McPAT does not print the L3 tag/data split, so the tag share is the bit share of
# one way: tag + state bits over tag + state + data bits.
TAG_BITS = 48 - 6 - 10 + 4        # physical address - offset - set index (1024 sets) + state bits
TAG_SHARE = TAG_BITS / (TAG_BITS + 512)
# GDVFS operating points (MHz, V) by gem5 perf level (plan section 3): 0 is the
# nominal point, 1 the low one (GDP ratio 0.75; V interpolated on [WF] Table 1).
POINTS = [(3000, 1.12), (2250, 0.97)]
# WaFFLe (plan step 8). FG-DVFS low point ([WF] Table 1); McPAT's core event
# energies at 0.76 V are 0.4755 of those at 1.12 V (V^2 gives 0.4605; P0 follows
# V^2), and a 16-way bank loses WAY_LEAK of its leakage per gated way, up to 8
# (McPAT: an 8-way bank leaks 0.6128 of a 16-way one). Loss of the per-core
# regulator per down/up pair: plan section 5, 8.2.
FG_POINT = (1200, 0.76)
FG_EVENT = 0.4755
FG_SWITCH_J = 8e-9
WAY_LEAK = (1 - 0.6128) / 8
# Idle core power gating (C6, research/core_hotspot/c6_gating): share of a gated core's
# leakage (private L2 included, flushed on entry) and P0 that stays (C6 about 0.1 W per core, AgileWatts MICRO'22 Table 1).
GATE_RESIDUAL = 0.05
# One entry + wake-up: 4096 private L2 lines read out to the LLC and back (upper bound, event energies of model.json).
GATE_SWITCH_J = 14.6e-6
# Core parts inside a tile's core rectangle, bottom row (next to the LLC bank)
# to top row. Our assumption: McPAT gives no placement (plan section 6, 2026-11-27).
ROWS = [['l2', 'lsu'], ['mmu', 'exu', 'ren'], ['ifu', 'rest']]


def block_values(log_text):
    """Area (mm^2) and leakage (W) per thermal block from a print_level 5 McPAT log."""
    get = lambda heading: sections(log_text, heading)
    llc, noc, mcs = get('L3'), get('NOC'), get(r'Total MCs: \d+ Memory Controllers')
    require(len(llc) == BANKS and len(noc) == 1 and len(mcs) == 1, 'Unexpected McPAT output layout')
    leak = lambda x: x['Subthreshold Leakage'] + x['Gate Leakage']
    out = {b: (v['Area'], v['Leakage']) for b, v in core_parts(log_text).items()}
    for i in range(BANKS):
        out[f'llc{i}'] = (llc[i]['Area'], leak(llc[i]))
        # One McPAT mesh: its area and leakage are split evenly over the 16 routers.
        out[f'router{i}'] = (noc[0]['Area'] / BANKS, leak(noc[0]) / BANKS)
    out['mc'] = (mcs[0]['Area'], leak(mcs[0]))
    return out


def build_leakage(work, xml, core_vdd=None):
    """core_vdd: every McPAT core at that vdd (step 6, low V/F point)."""
    work.mkdir(parents=True, exist_ok=True)
    text = Path(xml).read_text()
    if core_vdd:
        text = core_at(text, core_vdd)
    paths = []
    for k in KELVINS:
        p = work / f'leak{k}.xml'
        p.write_text(re.sub(r'(<param name="temperature" value=")\d+(")', rf'\g<1>{k}\2', text, count=1))
        paths.append(p)
    run_all(paths)      # McPAT logs next to the inputs
    table = {k: block_values(p.with_suffix('.log').read_text()) for k, p in zip(KELVINS, paths)}
    areas = {b: v[0] for b, v in table[KELVINS[0]].items()}
    require(all(math.isclose(table[k][b][0], areas[b], rel_tol=1e-9) for k in KELVINS for b in areas),
            'Area changes with temperature')
    leakage = {b: [table[k][b][1] for k in KELVINS] for b in areas}
    monotonic = all(all(b2 > b1 for b1, b2 in zip(v, v[1:])) for v in leakage.values())
    result = {'kelvin': KELVINS, 'area_mm2': areas, 'leakage_w': leakage, 'monotonic': monotonic,
              'tag_share': TAG_SHARE, 'source_xml': str(xml)}
    write_json(work / 'leakage.json', result)
    print(f'leakage table: {len(areas)} blocks, monotonic {monotonic}, '
          f"chip {sum(v[0] for v in leakage.values()):.2f} W at 300 K, "
          f"{sum(v[-1] for v in leakage.values()):.2f} W at 400 K")
    return result


def core_at(xml_text, vdd):
    """McPAT input with every core's vdd set (not its private L2). clock_rate
    stays: in McPAT it is the design target that sizes the circuits, and DVFS
    runs the same circuits slower (a 2.25 GHz clock_rate alone cut the core's
    dynamic power by 23% at equal activity: a different design)."""
    root = ET.fromstring(xml_text.encode())
    n = 0
    for comp in root.iter('component'):
        if re.fullmatch(r'system\.core\d+', comp.get('id')):
            comp.find("param[@name='vdd']").set('value', str(vdd))
            n += 1
    require(n == BANKS, f'Expected {BANKS} cores, found {n}')
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding='unicode')


def leak_at(table, block, kelvin):
    """Linear interpolation; outside 300-400 K the end segment is extended."""
    ks, ws = table['kelvin'], table['leakage_w'][block]
    i = min(max(int((kelvin - ks[0]) // 10), 0), len(ks) - 2)
    return ws[i] + (ws[i + 1] - ws[i]) * (kelvin - ks[i]) / (ks[i + 1] - ks[i])


def floorplan(areas):
    """Row-major 4x4 tiles above a memory-controller strip. Tile i: core on top
    (its parts in ROWS; row heights and widths follow the areas), LLC bank and
    router below. Returns blocks in metres (HotSpot .flp)."""
    kinds = [f'core{{}}_{u}' for u in PARTS] + ['llc{}', 'router{}']
    core = sum(areas[f'core0_{u}'] for u in PARTS)
    tile = core + areas['llc0'] + areas['router0']
    require(all(math.isclose(areas[n.format(i)], areas[n.format(0)], rel_tol=1e-9)
                for n in kinds for i in range(BANKS)), 'Tiles differ in area')
    side = math.sqrt(tile) * 1e-3
    core_h = core * 1e-6 / side
    low_h = side - core_h
    llc_w = areas['llc0'] * 1e-6 / low_h
    mc_h = areas['mc'] * 1e-6 / (4 * side)
    blocks = [{'name': 'mc', 'width_m': 4 * side, 'height_m': mc_h, 'x_m': 0.0, 'y_m': 0.0}]
    for i in range(BANKS):
        x, y = (i % 4) * side, mc_h + (i // 4) * side
        blocks += [{'name': f'llc{i}', 'width_m': llc_w, 'height_m': low_h, 'x_m': x, 'y_m': y},
                   {'name': f'router{i}', 'width_m': side - llc_w, 'height_m': low_h, 'x_m': x + llc_w, 'y_m': y}]
        row_y = y + low_h
        for row in ROWS:
            row_area = sum(areas[f'core{i}_{u}'] for u in row)
            row_h, part_x = core_h * row_area / core, x
            for u in row:
                width = side * areas[f'core{i}_{u}'] / row_area
                blocks.append({'name': f'core{i}_{u}', 'width_m': width, 'height_m': row_h, 'x_m': part_x, 'y_m': row_y})
                part_x += width
            row_y += row_h
    validate_floorplan(blocks)
    for b in blocks:
        require(math.isclose(b['width_m'] * b['height_m'] * 1e6, areas[b['name']], rel_tol=1e-9),
                f"Block area mismatch: {b['name']}")
    return blocks


def write_flp(path, blocks):
    Path(path).write_text('# name width_m height_m left_x_m bottom_y_m\n' + ''.join(
        b['name'] + ' ' + ' '.join(f'{b[k]:.12g}' for k in ['width_m', 'height_m', 'x_m', 'y_m']) + '\n'
        for b in blocks))


def thermal_config(work, interval_s, ambient):
    """HotSpot example1 package constants (as Problem 1), with our ambient,
    interval and heat-sink convection resistance (configs/power_thermal_p2.json)."""
    example = TOOLS / 'hotspot/examples/example1'
    text = (example / 'example.config').read_text()
    r_convec = json.load(open(PROJECT / 'configs/power_thermal_p2.json'))['r_convec_k_per_w']
    for key, value in [('ambient', ambient), ('init_temp', ambient), ('sampling_intvl', interval_s),
                       ('wrap_l2', 0), ('r_convec', r_convec)]:
        text, n = re.subn(rf'(?m)^(\s*-{key}\s+)\S+', rf'\g<1>{value}', text)
        require(n == 1, f'Expected one thermal setting: {key}')
    (work / 'thermal.config').write_text(text)
    shutil.copyfile(example / 'example.materials', work / 'materials.config')


def write_ptrace(path, names, rows):
    for row in rows:
        require(all(math.isfinite(p) and p >= 0 for p in row), 'Invalid block power')
    Path(path).write_text(' '.join(names) + '\n' + ''.join(' '.join(f'{p:.9g}' for p in r) + '\n' for r in rows))


def hotspot(work, ptrace, steady=None, init=None, ttrace=None, final=None):
    """final: file for every node temperature at the end of the transient
    (hotspot_p2 = HotSpot + patches/hotspot-final-state.patch)."""
    cmd = [str(TOOLS / 'hotspot_p2/hotspot'), '-c', 'thermal.config', '-materials_file', 'materials.config',
           '-f', 'chip.flp', '-p', ptrace, '-model_type', 'block']
    if final:
        cmd += ['-final_file', final]
    if steady:
        cmd += ['-steady_file', steady]
    if init:
        cmd += ['-init_file', init]
    if ttrace:
        cmd += ['-o', ttrace]
    with open(work / 'hotspot.log', 'a') as log:
        subprocess.run(cmd, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True)


def read_ttrace(path, names):
    lines = [l.split() for l in Path(path).read_text().splitlines() if l.strip()]
    head = lines[0]
    require(set(names) <= set(head), 'Missing blocks in ttrace')
    return [{n: float(r[head.index(n)]) for n in names} for r in lines[1:]]


def interval_power(dynamic, routers, bank_on, table, temps, levels=None, tables=None, fg=None, ways_off=None, gated=None):
    """Block power (W) for one interval: dynamic + leakage at the block temperature.
    levels/tables (step 6): core i takes its leakage from tables[levels[i]].
    fg (step 8): (leakage table at the FG-DVFS voltage, per-core shares as in
    fg_scale); a core's leakage is mixed by its time shares, half-way in a ramp.
    ways_off (step 8): gated ways per bank.
    gated (C6): share of the interval each core is power-gated; removes that share of
    its leakage except GATE_RESIDUAL (its P0 is removed from dynamic by gate_p0)."""
    power = {}
    total_act = sum(routers) or 1.0
    for i in range(BANKS):
        core_table = tables[levels[i]] if levels else table
        low, ramp = fg[1][i][:2] if fg else (0, 0)
        for u in PARTS:
            b = f'core{i}_{u}'
            leak = leak_at(core_table, b, temps[b])
            if low or ramp:
                leak += (low + ramp / 2) * (leak_at(fg[0], b, temps[b]) - leak)
            if gated:
                leak *= 1 - gated[i] * (1 - GATE_RESIDUAL)
            power[b] = dynamic[b] + leak
        leak = leak_at(table, f'llc{i}', temps[f'llc{i}'])
        if ways_off:
            leak *= 1 - WAY_LEAK * ways_off[i]
        power[f'llc{i}'] = dynamic[f'llc{i}'] + (leak if bank_on[i] else leak * table['tag_share'])
        # NoC dynamic is split by each router's crossbar traversals (D4).
        power[f'router{i}'] = dynamic['noc'] * routers[i] / total_act + leak_at(table, f'router{i}', temps[f'router{i}'])
    power['mc'] = dynamic['mc'] + leak_at(table, 'mc', temps['mc'])
    return power


def gate_p0(model, dynamic, gated, scale=None):
    """Remove P0 (per core cycle, predict() charges it to idle cores too) for the gated share.
    A sleeping core is at the point of its level, so the record's P0 factor applies."""
    for i, g in enumerate(gated):
        if g:
            f = (scale or {}).get(f'core{i}', (1, 1))[0]
            for u in PARTS:
                b = f'core{i}_{u}'
                dynamic[b] = max(dynamic[b] - g * (1 - GATE_RESIDUAL) * f * model['p0'][b], 0.0)


def bank_starts(run):
    """LLC bank states at the start of each record of a finished policy run.
    Runs since 2026-11-26 log them (banks.json). For older runs they are derived
    from the per-record bank statistics in stats.txt: a bank started a record
    OFF if it was not ON for the whole record and the record has no turn-off,
    turn-on, block migration or held request of that bank."""
    run = Path(run)
    if (run / 'banks.json').exists():
        return json.load(open(run / 'banks.json'))
    path = run / 'stats.txt.gz' if (run / 'stats.txt.gz').exists() else run / 'stats.txt'
    require(path.exists(), f'No banks.json or stats.txt in {run}')
    text = subprocess.run(
        rf"zcat -f '{path}' | grep -E 'Begin Simulation|^simTicks |bank_power\.(offTicks|turnOffs|turnOns|migrations)::[0-9]+ "
        rf"|L2Cache_Controller\.Power_Stall +\|'", shell=True, capture_output=True, text=True, check=True).stdout
    starts, cur = [], None
    for line in text.splitlines():
        f = line.split()
        if 'Begin Simulation' in line:
            cur = {'ticks': 0, 'off': [0] * BANKS, 'busy': [0] * BANKS}
            starts.append(cur)
        elif f[0] == 'simTicks':
            cur['ticks'] = int(f[1])
        elif 'Power_Stall' in f[0]:
            for i, col in enumerate(line.split('|')[1:BANKS + 1]):
                cur['busy'][i] += int(col.split()[0])
        else:
            name, bank = f[0].rsplit('::', 1)
            cur['off' if name.endswith('offTicks') else 'busy'][int(bank)] += int(f[1])
    require(starts and all(r['ticks'] for r in starts), f'No per-record bank statistics in {path}')
    return [[2 if r['off'][i] == r['ticks'] and not r['busy'][i] else 0 for i in range(BANKS)] for r in starts]


def bank_states(run, dumps):
    """LLC bank on/off per record. A bank is off in a record if it started the
    record in state OFF (2): bank commands come only between records, so it
    then stays OFF for the whole record. The record in which a shutdown ends
    counts as on (at most one record, 2% of T, per turn-off)."""
    if not (Path(run) / 'policy.json').exists():
        return {d: [True] * BANKS for d in dumps}
    starts = bank_starts(run)
    return {d: [s != 2 for s in starts[d]] for d in dumps}


def run(run_dir, work, dumps, energy_work, max_passes=10, tol=0.02):
    # tol: HotSpot prints temperatures in 0.01 K steps, so allow two steps.
    work.mkdir(parents=True, exist_ok=True)
    model = json.load(open(energy_work / 'model.json'))
    table = json.load(open(energy_work / 'leakage' / 'leakage.json'))
    blocks = floorplan(table['area_mm2'])
    names = [b['name'] for b in blocks]
    write_flp(work / 'chip.flp', blocks)
    inputs = interval_inputs(run_dir, work / 'inputs', dumps)     # McPAT input per interval
    norms = {d: json.load(open(work / 'inputs' / f'dump{d}' / 'normalized.json')) for d in dumps}
    seconds = {d: norms[d]['seconds'] for d in dumps}
    require(len({round(s, 15) for s in seconds.values()}) == 1, 'Intervals differ in length')
    interval_s = seconds[dumps[0]]
    thermal_config(work, interval_s, json.load(open(PROJECT / 'configs/power_thermal_p2.json'))['ambient_kelvin'])
    # WaFFLe runs (step 8): FG-DVFS shares and gated ways from waffle.json, as in Stepper.step.
    path = Path(run_dir) / 'waffle.json'
    waffle = json.load(open(path)) if path.exists() else {}
    fg, ways = waffle.get('fg'), waffle.get('ways_off')
    fg_table = json.load(open(energy_work / 'leakage_fg' / 'leakage.json')) if fg else None
    dynamic = {d: predict(model, inputs[d][1], fg_scale(fg[d]) if fg else None) for d in dumps}
    routers = {d: [r['crossbar_activity'] for r in norms[d]['routers']] for d in dumps}
    on = bank_states(run_dir, dumps)

    def power_of(d, t):
        power = interval_power(dynamic[d], routers[d], on[d], table, t, fg=fg and (fg_table, fg[d]),
                               ways_off=ways and ways[d])
        for i, share in enumerate(fg[d] if fg else []):
            power[f'core{i}_rest'] += share[4] * FG_SWITCH_J / interval_s
        return power
    temps = [{n: 350.0 for n in names} for _ in dumps]      # McPAT reference temperature as first guess
    history = []
    for p in range(max_passes):
        rows = [power_of(d, t) for d, t in zip(dumps, temps)]
        average = [sum(r[n] for r in rows) / len(rows) for n in names]
        write_ptrace(work / 'average.ptrace', names, [average])
        hotspot(work, 'average.ptrace', steady='start.steady')
        write_ptrace(work / 'intervals.ptrace', names, [[r[n] for n in names] for r in rows])
        hotspot(work, 'intervals.ptrace', init='start.steady', ttrace='intervals.ttrace')
        new = read_ttrace(work / 'intervals.ttrace', names)
        change = max(abs(a[n] - b[n]) for a, b in zip(new, temps) for n in names)
        history.append({'pass': p, 'max_change_k': change, 'peak_k': max(max(t.values()) for t in new)})
        temps = new
        if change < tol:
            break
    require(history[-1]['max_change_k'] < tol, 'Leakage-temperature loop did not converge')
    rows = [power_of(d, t) for d, t in zip(dumps, temps)]
    result = {'dumps': dumps, 'interval_s': interval_s, 'blocks': names, 'passes': history,
              'power_w': [[r[n] for n in names] for r in rows], 'temperature_k': [[t[n] for n in names] for t in temps]}
    write_json(work / 'thermal.json', result)
    for d, r, t in zip(dumps, rows, temps):
        core = [v for n, v in t.items() if n.startswith('core')]
        llc = [t[f'llc{i}'] for i in range(BANKS)]
        print(f'dump {d}: power {sum(r.values()):.2f} W, core max {max(core) - 273.15:.2f} C, '
              f'llc max {max(llc) - 273.15:.2f} C, off banks {on[d].count(False)}')
    print('passes', history)
    return result


def scale_for(levels, clock=True):
    """predict() factors for cores off the nominal point: event energies scale
    with V^2 (McPAT at vdd 0.97 V: 0.757 against V^2 = 0.750); P0 is per core
    cycle, so it scales with f*V^2 (clock=False: V^2 only, as McPAT counts it
    when total cycles stay at the nominal clock, for check_points)."""
    (f0, v0), out = POINTS[0], {}
    for i, level in enumerate(levels):
        if level:
            f, v = POINTS[level]
            out[f'core{i}'] = ((f / f0 if clock else 1) * (v / v0) ** 2, (v / v0) ** 2)
    return out


def fg_scale(shares):
    """predict() factors for cores under FG-DVFS (step 8). shares[i] = (low, ramp,
    ev_low, ev_ramp, pairs): the record's time shares at the low point and in a
    voltage ramp (both at the low frequency), the shares of the core's events
    in them, and the down/up pairs. A ramp counts at the mean V^2 of a linear
    ramp."""
    (f0, v0), (f1, v1) = POINTS[0], FG_POINT
    low_v2, ramp_v2 = (v1 / v0) ** 2, (v0 * v0 + v0 * v1 + v1 * v1) / 3 / (v0 * v0)
    out = {}
    for i, (low, ramp, ev_low, ev_ramp, _) in enumerate(shares):
        if low or ramp:
            out[f'core{i}'] = (1 - low - ramp + f1 / f0 * (low * low_v2 + ramp * ramp_v2),
                               1 - ev_low - ev_ramp + ev_low * FG_EVENT + ev_ramp * ramp_v2)
    return out


def record_inputs(run, out, record, seen):
    """McPAT input of one power record held in memory (online, step 6)."""
    convert(run, out, [0], parsed=([record], seen))
    norm = json.load(open(out / 'normalized.json'))
    return read_stats(out / 'mcpat.xml')[1], [r['crossbar_activity'] for r in norm['routers']], norm['seconds']


class Stepper:
    """Explicit temperature steps, one record at a time (step 6). Leakage of
    record k is at the temperatures at the end of record k-1 (the start state
    for k = 0). Each step is one HotSpot run of one record that starts from the
    full state the previous step saved (state.steady)."""

    def __init__(self, work, energy_work, start_steady, interval_s):
        work.mkdir(parents=True, exist_ok=True)
        self.work = work
        self.model = json.load(open(energy_work / 'model.json'))
        self.tables = [json.load(open(energy_work / 'leakage' / 'leakage.json')),
                       json.load(open(energy_work / 'leakage_low' / 'leakage.json'))]
        blocks = floorplan(self.tables[0]['area_mm2'])
        self.names = [b['name'] for b in blocks]
        write_flp(work / 'chip.flp', blocks)
        thermal_config(work, interval_s, json.load(open(PROJECT / 'configs/power_thermal_p2.json'))['ambient_kelvin'])
        shutil.copyfile(start_steady, work / 'start.steady')
        shutil.copyfile(start_steady, work / 'state.steady')
        self.temps = read_temperatures(work / 'start.steady', self.names)
        self.rows, self.temperatures, self.levels = [], [], []
        self.energy_work, self.interval_s, self.fg_table = energy_work, interval_s, None

    def step(self, stats, routers, bank_on, levels, fg=None, ways_off=None, gated=None, entries=None):
        """fg, ways_off (step 8, WaFFLe): see fg_scale and interval_power.
        gated, entries (C6): power-off share and entries into the OFF state of each core in this record."""
        scale = scale_for(levels)
        if fg:
            scale.update(fg_scale(fg))
            self.fg_table = self.fg_table or json.load(open(self.energy_work / 'leakage_fg' / 'leakage.json'))
        dynamic = predict(self.model, stats, scale)
        if gated:
            gate_p0(self.model, dynamic, gated, scale)
        power = interval_power(dynamic, routers, bank_on, self.tables[0], self.temps, levels, self.tables,
                               fg and (self.fg_table, fg), ways_off, gated)
        for i, n in enumerate(entries or []):
            power[f'core{i}_l2'] += n * GATE_SWITCH_J / self.interval_s
        for i, share in enumerate(fg or []):
            power[f'core{i}_rest'] += share[4] * FG_SWITCH_J / self.interval_s     # regulator loss: our placement
        self.rows.append([power[n] for n in self.names])
        self.levels.append(list(levels))
        write_ptrace(self.work / 'step.ptrace', self.names, self.rows[-1:])
        hotspot(self.work, 'step.ptrace', init='state.steady', ttrace='step.ttrace', final='next.steady')
        (self.work / 'next.steady').replace(self.work / 'state.steady')
        self.temps = read_ttrace(self.work / 'step.ttrace', self.names)[-1]
        self.temperatures.append([self.temps[n] for n in self.names])
        return self.temps

    def save(self, dumps):
        write_ptrace(self.work / 'steps.ptrace', self.names, self.rows)
        write_json(self.work / 'thermal.json', {
            'method': 'explicit', 'dumps': dumps, 'blocks': self.names, 'levels': self.levels,
            'power_w': self.rows, 'temperature_k': self.temperatures})


def replay(run_dir, work, dumps, energy_work, start_steady):
    """The Stepper over a finished run. Levels come from gdvfs.json (all
    nominal without it), bank states from bank_starts(), FG-DVFS shares and
    gated ways from waffle.json ({'fg': per record and core, 'ways_off': per
    record and bank}; either may be missing)."""
    inputs = interval_inputs(run_dir, work / 'inputs', dumps)
    norms = {d: json.load(open(work / 'inputs' / f'dump{d}' / 'normalized.json')) for d in dumps}
    seconds = {round(norms[d]['seconds'], 15) for d in dumps}
    require(len(seconds) == 1, 'Intervals differ in length')
    path = Path(run_dir) / 'gdvfs.json'
    levels = json.load(open(path))['levels'] if path.exists() else [[0] * BANKS] * (max(dumps) + 1)
    on = bank_states(run_dir, dumps)
    path = Path(run_dir) / 'waffle.json'
    waffle = json.load(open(path)) if path.exists() else {}
    fg, ways = waffle.get('fg'), waffle.get('ways_off')
    path = Path(run_dir) / 'c6.json'
    c6 = json.load(open(path)) if path.exists() else None
    stepper = Stepper(work, energy_work, start_steady, seconds.pop())
    for d in dumps:
        stepper.step(inputs[d][1], [r['crossbar_activity'] for r in norms[d]['routers']], on[d], levels[d],
                     fg and fg[d], ways and ways[d], c6 and c6['off'][d], c6 and c6['entries'][d])
    stepper.save(dumps)
    core = [i for i, n in enumerate(stepper.names) if n.startswith('core')]
    peak = max(max(t[i] for i in core) for t in stepper.temperatures)
    print(f'replay: {len(dumps)} records, core max {peak - 273.15:.2f} C')
    return stepper


def selftest(work, energy_work):
    """Floorplan and transient checks with a constant power trace."""
    work.mkdir(parents=True, exist_ok=True)
    table = json.load(open(energy_work / 'leakage' / 'leakage.json'))
    blocks = floorplan(table['area_mm2'])
    names = [b['name'] for b in blocks]
    write_flp(work / 'chip.flp', blocks)
    area = sum(b['width_m'] * b['height_m'] for b in blocks) * 1e6
    # Constant power (0.05 W/mm^2 on every block, about 14 W chip). A transient
    # started at its steady state must stay there. (From ambient it would take
    # minutes of simulated time: the heat sink holds 140 J/K at 0.1 K/W, and
    # HotSpot steps at the chip's short time constants, so that run is too slow.)
    interval = 1e5 / 3e9
    thermal_config(work, interval, json.load(open(PROJECT / 'configs/power_thermal_p2.json'))['ambient_kelvin'])
    row = [0.05 * table['area_mm2'][n] for n in names]
    write_ptrace(work / 'const.ptrace', names, [row])
    hotspot(work, 'const.ptrace', steady='const.steady')
    steady = read_temperatures(work / 'const.steady', names)
    write_ptrace(work / 'const_long.ptrace', names, [row] * 100)
    hotspot(work, 'const_long.ptrace', init='const.steady', ttrace='const.ttrace')
    trace = read_ttrace(work / 'const.ttrace', names)
    diff = max(abs(t[n] - steady[n]) for t in trace for n in names)
    # Step response: double the power for 100 intervals; every block must warm.
    write_ptrace(work / 'step.ptrace', names, [[2 * p for p in row]] * 100)
    hotspot(work, 'step.ptrace', init='const.steady', ttrace='step.ttrace')
    step = read_ttrace(work / 'step.ttrace', names)
    warmed = all(step[-1][n] > steady[n] for n in names)
    monotone = all(b[n] >= a[n] - 1e-6 for a, b in zip(step, step[1:]) for n in names)
    out = {'blocks': len(blocks), 'area_mm2': area, 'mcpat_area_mm2': sum(table['area_mm2'].values()),
           'width_mm': max(b['x_m'] + b['width_m'] for b in blocks) * 1e3,
           'height_mm': max(b['y_m'] + b['height_m'] for b in blocks) * 1e3,
           'transient_vs_steady_max_k': diff, 'steady_peak_k': max(steady.values()),
           'step_all_warm': warmed, 'step_monotone': monotone,
           'step_rise_after_100_intervals_k': max(step[-1][n] - steady[n] for n in names)}
    write_json(work / 'selftest.json', out)
    print(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['leakage', 'leakage-low', 'leakage-fg', 'run', 'selftest', 'replay'])
    ap.add_argument('args', nargs='*')
    ap.add_argument('--xml')
    ap.add_argument('--dumps', default='0-19')
    ap.add_argument('--energy', type=Path, default=TOOLS / 'p2check/pw/energy')
    ap.add_argument('--start', type=Path, help='replay: start state (a baseline start.steady)')
    a = ap.parse_args()
    if a.mode == 'leakage':
        build_leakage(Path(a.args[0]), a.xml)
    elif a.mode == 'leakage-low':
        build_leakage(Path(a.args[0]), a.xml, POINTS[1][1])
    elif a.mode == 'leakage-fg':
        # Stepper.step reads <energy>/leakage_fg/leakage.json for FG-DVFS cores
        # (step 8); same table as 'leakage' with every core at the FG-DVFS voltage.
        build_leakage(Path(a.args[0]), a.xml, FG_POINT[1])
    elif a.mode == 'replay':
        replay(a.args[0], Path(a.args[1]), dump_range(a.dumps), a.energy, a.start)
    elif a.mode == 'run':
        run(a.args[0], Path(a.args[1]), dump_range(a.dumps), a.energy)
    else:
        selftest(Path(a.args[0]), a.energy)
