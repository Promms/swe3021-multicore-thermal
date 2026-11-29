"""Adapter B: conserve modeled die power and area across named thermal blocks."""
import math
from pathlib import Path
import re
import shutil

from problem1.gem5_to_mcpat import require, write_json


def sections(text, heading):
    lines = text.splitlines()
    result = []
    for i, line in enumerate(lines):
        if not re.fullmatch(heading, line.strip()):
            continue
        values = {}
        for following in lines[i+1:]:
            if values and not following.strip():
                break
            match = re.fullmatch(r'\s*(Area|Runtime Dynamic|Subthreshold Leakage|Gate Leakage|Total Leakage)\s*=\s*(\S+)\s+(W|mm\^2)\s*', following)
            if match:
                name, number, unit = match.groups()
                require(unit == ('mm^2' if name == 'Area' else 'W'), f'Wrong unit for {name}')
                require(name not in values, f'Duplicate McPAT metric: {name}')
                value = float(number)
                require(math.isfinite(value) and value >= 0, f'Invalid McPAT output: {name}')
                values[name] = value
        require({'Area','Runtime Dynamic','Subthreshold Leakage','Gate Leakage'} <= values.keys(),
                f'Incomplete McPAT section: {line}')
        result.append(values)
    return result


def parse_power(text, core_count):
    def one(heading):
        items = sections(text, heading)
        require(len(items) == 1, f'Expected one section: {heading}')
        return items[0]
    processor = one('Processor:')
    cores = sections(text, 'Core:')
    require(len(cores) == core_count, 'Missing/extra detailed core power; use print_level 5')
    # A private L2 is reported inside each Core section; only shared cache levels have a total.
    shared = []
    for name, heading in [('L2', 'Total L2s:'), ('L3', 'Total L3s:')]:
        found = sections(text, heading)
        require(len(found) <= 1, f'Expected at most one section: {heading}')
        shared += [(name, found[0])] if found else []
    require(shared, 'No shared cache level in McPAT output')
    buses = one(r'Total NoCs \(Network/Bus\):')
    controllers = one(r'Total MCs: \d+ Memory Controllers')
    uncore = {key: buses[key] + controllers[key] for key in buses}
    components = []
    for name, values in [(f'core{i}', c) for i, c in enumerate(cores)] + shared + [('uncore', uncore)]:
        components.append({'name': name, 'area_mm2':values['Area'],
                           'dynamic_w':values['Runtime Dynamic'],
                           'subthreshold_w':values['Subthreshold Leakage'], 'gate_w':values['Gate Leakage'],
                           'leakage_w':values['Subthreshold Leakage']+values['Gate Leakage'],
                           'total_w':values['Runtime Dynamic']+values['Subthreshold Leakage']+values['Gate Leakage']})
    differences = {}
    for output_key, raw_key in [('area_mm2','Area'),('dynamic_w','Runtime Dynamic'),
                                ('subthreshold_w','Subthreshold Leakage'),('gate_w','Gate Leakage')]:
        total = sum(c[output_key] for c in components)
        differences[output_key] = total-processor[raw_key]
        require(math.isclose(total, processor[raw_key], rel_tol=3e-5, abs_tol=1e-5),
                f'Component accounting mismatch: {output_key}, {total} != {processor[raw_key]}')
    require(math.isclose(processor['Total Leakage'], processor['Subthreshold Leakage']+processor['Gate Leakage'],
                         rel_tol=3e-5, abs_tol=1e-5), 'Processor leakage accounting mismatch')
    return {'components':components, 'processor_raw':processor,
            'rounding_differences':differences, 'sum_power_w':sum(c['total_w'] for c in components),
            'sum_area_mm2':sum(c['area_mm2'] for c in components),
            'uncore_sources':{'buses':buses,'memory_controllers':controllers},
            'policy':'Core totals include private L1s (and private L2s when present). Each shared cache level once; '
                     'uncore = both buses + both MCs. No parent/child double counting.'}


def validate_floorplan(blocks):
    names = [b['name'] for b in blocks]
    require(len(set(names)) == len(names), 'Duplicate floorplan names')
    for block in blocks:
        require(all(math.isfinite(block[k]) for k in ['width_m','height_m','x_m','y_m']), 'Nonfinite geometry')
        require(block['width_m'] > 0 and block['height_m'] > 0 and block['x_m'] >= 0 and block['y_m'] >= 0,
                'Invalid floorplan dimensions')
    for i, a in enumerate(blocks):
        for b in blocks[i+1:]:
            overlap_x = min(a['x_m']+a['width_m'], b['x_m']+b['width_m'])-max(a['x_m'],b['x_m'])
            overlap_y = min(a['y_m']+a['height_m'], b['y_m']+b['height_m'])-max(a['y_m'],b['y_m'])
            require(overlap_x <= 1e-12 or overlap_y <= 1e-12, f'Overlapping blocks: {a["name"]}/{b["name"]}')
    width = max(b['x_m']+b['width_m'] for b in blocks)
    height = max(b['y_m']+b['height_m'] for b in blocks)
    require(math.isclose(sum(b['width_m']*b['height_m'] for b in blocks), width*height, rel_tol=1e-9),
            'Floorplan does not tile its bounding rectangle')
    return width, height


def write_trace(path, names, powers):
    require(len(names) == len(powers) and len(names) == len(set(names)), 'Invalid power columns')
    require(all(math.isfinite(p) and p >= 0 for p in powers), 'Invalid block power')
    Path(path).write_text(' '.join(names)+'\n'+' '.join(f'{p:.12g}' for p in powers)+'\n')


def validate_inputs(flp_path, trace_path):
    blocks = []
    for line in Path(flp_path).read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        name, *numbers = line.split()
        require(len(numbers) == 4, 'Invalid floorplan row')
        blocks.append(dict(zip(['name','width_m','height_m','x_m','y_m'], [name]+list(map(float,numbers)))))
    validate_floorplan(blocks)
    lines = [line.split() for line in Path(trace_path).read_text().splitlines() if line.strip()]
    require(len(lines) == 2, 'Expected one ROI-average power row')
    names, powers = lines[0], list(map(float,lines[1]))
    require(len(names) == len(set(names)) and set(names) == {b['name'] for b in blocks}, 'Floorplan/trace names differ')
    require(len(names) == len(powers) and all(math.isfinite(p) and p >= 0 for p in powers), 'Invalid power row')
    return blocks, dict(zip(names,powers))


def convert(mcpat_log, model, hotspot_root, output, core_count):
    output = Path(output)
    require(core_count >= 1, 'Core count must be positive')
    power = parse_power(Path(mcpat_log).read_text(),core_count)
    components = power['components']
    core_area = components[0]['area_mm2']
    require(all(math.isclose(c['area_mm2'],core_area,rel_tol=1e-8) for c in components[:core_count]),
            'Floorplan requires equal-area cores')
    # Nearest-to-square core grid that tiles exactly: the largest divisor not above sqrt(cores).
    columns = max(d for d in range(1, math.isqrt(core_count) + 1) if core_count % d == 0)
    rows = core_count // columns
    side = math.sqrt(power['sum_area_mm2'])*1e-3
    core_height = core_area*1e-6/(side/columns)
    blocks = []
    for i, c in enumerate(components[:core_count]):
        blocks.append({'name':c['name'], 'width_m':side/columns, 'height_m':core_height,
                       'x_m':(i%columns)*side/columns, 'y_m':(i//columns)*core_height})
    y = rows*core_height
    for c in components[core_count:]:
        height = c['area_mm2']*1e-6/side
        blocks.append({'name':c['name'], 'width_m':side,'height_m':height,'x_m':0,'y_m':y})
        y += height
    width, height = validate_floorplan(blocks)
    require(max(width,height) < 0.03, 'Die exceeds example1 spreader dimensions')
    for block, c in zip(blocks,components):
        require(math.isclose(block['width_m']*block['height_m']*1e6,c['area_mm2'],rel_tol=1e-10), 'Block area mismatch')
    (output/'chip.flp').write_text('# name width_m height_m left_x_m bottom_y_m\n'+''.join(
        b['name']+' '+' '.join(f'{b[k]:.12g}' for k in ['width_m','height_m','x_m','y_m'])+'\n' for b in blocks))
    write_trace(output/'roi-average.ptrace', [c['name'] for c in components], [c['total_w'] for c in components])
    _, parsed = validate_inputs(output/'chip.flp', output/'roi-average.ptrace')
    require(math.isclose(sum(parsed.values()),power['sum_power_w'],rel_tol=1e-10), 'Serialized power mismatch')
    example = Path(hotspot_root)/'examples/example1'
    thermal = (example/'example.config').read_text()
    for key in ['ambient','init_temp']:
        thermal, count = re.subn(rf'(?m)^(\s*-{key}\s+)\S+', rf'\g<1>{model["ambient_kelvin"]}', thermal)
        require(count == 1, f'Expected one thermal setting: {key}')
    (output/'thermal.config').write_text(thermal)
    shutil.copyfile(example/'example.materials',output/'materials.config')
    power['floorplan'] = blocks
    write_json(output/'components.json', power)
    return power


def read_temperatures(path, names):
    rows = {}
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        key, number = line.split()
        require(key not in rows, 'Duplicate temperature node')
        value = float(number)
        require(math.isfinite(value) and value > 0, 'Invalid temperature')
        rows[key] = value
    require(set(names) <= rows.keys(), 'Missing chip temperature blocks')
    return {name:rows[name] for name in names}
