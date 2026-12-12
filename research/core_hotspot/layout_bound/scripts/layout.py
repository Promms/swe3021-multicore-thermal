"""layout_bound: floorplan variants of the team's 4x4 tile floorplan (p2_thermal.floorplan).

A layout spec (dict / JSON) describes one tile; every tile uses it, optionally mirrored:
  rows    tile rows bottom -> top, each a list of block kinds (core parts, 'llc', 'router',
          or a split piece '<kind>:<k>' of a block in 'split'). Default = team floorplan:
          [['llc','router'], ['l2','lsu'], ['mmu','exu','ren'], ['ifu','rest']]
          (p2_thermal.floorplan: LLC bank + router strip below the core rows ROWS).
          Row height = row area / tile side, widths in a row in proportion to area (as the team code).
  scale   {kind: f}: area of that kind x f (same power: lower power density).
  donor   None: the tile grows by the added area (option a).
          [kinds]: those kinds give the added area back in proportion to their area, tile area fixed (option b).
  split   {kind: [w0, w1, ...]}: the block is cut into pieces '<kind>:0', '<kind>:1', ... with those area
          shares; the power of the block is split over its pieces by area (bound_layout.py).
  split_power {kind: [p0, p1, ...]}: power shares of the pieces instead of the area shares (e.g. [1, 0]: piece 1 is a
          zero-power filler / whitespace next to the block). Block temperature for its leakage = power-weighted
          mean of its pieces.
  mirror  per tile 'xy' flags: '' none, 'x' (left-right), 'y' (top-bottom), 'xy'; a string of 16 entries
          separated by ',' or a named pattern (see MIRRORS).
  order   optional list of 16 tile slots: tile i is drawn at grid slot order[i] (default identity).
HotSpot block names: core<i>_<part>, llc<i>, router<i>, mc, split pieces core<i>_<part>_s<k> / llc<i>_s<k>.
"""
import json, math
from pathlib import Path

PARTS = ['l2', 'lsu', 'mmu', 'exu', 'ren', 'ifu', 'rest']   # p2_energy.PARTS order
N = 16
DEFAULT_ROWS = [['llc', 'router'], ['l2', 'lsu'], ['mmu', 'exu', 'ren'], ['ifu', 'rest']]
MIRRORS = {
    'none': [''] * N,
    'checker_x': ['x' if (t % 4 + t // 4) % 2 else '' for t in range(N)],
    'checker_y': ['y' if (t % 4 + t // 4) % 2 else '' for t in range(N)],
    'checker_xy': ['xy' if (t % 4 + t // 4) % 2 else '' for t in range(N)],
    'cols_x': ['x' if t % 2 else '' for t in range(N)],          # odd grid columns mirrored left-right
    'rows_y': ['y' if (t // 4) % 2 else '' for t in range(N)],   # odd grid rows mirrored top-bottom
    'cols_x_rows_y': [('x' if t % 2 else '') + ('y' if (t // 4) % 2 else '') for t in range(N)],
    'all_x': ['x'] * N, 'all_y': ['y'] * N,
}


def block_name(t, kind, piece=None):
    base = f'core{t}_{kind}' if kind in PARTS else f'{kind}{t}'
    return base if piece is None else f'{base}_s{piece}'


def tile_areas(base_area, spec):
    """mm^2 per kind for one tile (from the team leakage table's areas, tile 0)."""
    a = {u: base_area[f'core0_{u}'] for u in PARTS}
    a['llc'], a['router'] = base_area['llc0'], base_area['router0']
    added = 0.0
    for k, f in (spec.get('scale') or {}).items():
        added += a[k] * (f - 1); a[k] *= f
    donor = spec.get('donor')
    if donor:
        tot = sum(a[k] for k in donor)
        for k in donor:
            a[k] -= added * a[k] / tot
            assert a[k] > 0, 'donor area exhausted'
    return a


def floorplan(base_area, spec):
    """Blocks (HotSpot .flp, metres) and the split map {orig block: [(piece name, share)]}."""
    rows = spec.get('rows') or DEFAULT_ROWS
    split = spec.get('split') or {}
    a = tile_areas(base_area, spec)
    kinds = [k for r in rows for k in r]
    want = []
    for k in PARTS + ['llc', 'router']:
        want += [f'{k}:{j}' for j in range(len(split[k]))] if k in split else [k]
    assert sorted(kinds) == sorted(want), f'rows must hold each block once: {sorted(kinds)} vs {sorted(want)}'

    def piece_area(k):
        if ':' in k:
            b, j = k.split(':'); return a[b] * split[b][int(j)] / sum(split[b])
        return a[k]
    tile = sum(a.values()); side = math.sqrt(tile) * 1e-3
    mc_h = base_area['mc'] * 1e-6 / (4 * side)
    mir = spec.get('mirror', 'none')
    mir = MIRRORS[mir] if isinstance(mir, str) and mir in MIRRORS else (mir.split(',') if isinstance(mir, str) else mir)
    order = spec.get('order') or list(range(N))
    blocks = [{'name': 'mc', 'width_m': 4 * side, 'height_m': mc_h, 'x_m': 0.0, 'y_m': 0.0}]
    for t in range(N):
        s = order[t]; x0, y0 = (s % 4) * side, mc_h + (s // 4) * side
        y = 0.0
        for r in rows:
            ra = sum(piece_area(k) for k in r) * 1e-6; h = ra / side; x = 0.0
            for k in r:
                w = piece_area(k) * 1e-6 / h
                bx, by = x, y
                if 'x' in mir[t]: bx = side - x - w
                if 'y' in mir[t]: by = side - y - h
                if ':' in k:
                    b, j = k.split(':'); name = block_name(t, b, int(j))
                else:
                    name = block_name(t, k)
                blocks.append({'name': name, 'width_m': w, 'height_m': h, 'x_m': x0 + bx, 'y_m': y0 + by})
                x += w
            y += h
    smap = {}
    for k, ws in split.items():
        for t in range(N):
            pw = (spec.get('split_power') or {}).get(k, ws)     # power shares (default: by area)
            smap[block_name(t, k)] = [(block_name(t, k, j), w / sum(pw)) for j, w in enumerate(pw)]
    return blocks, smap, a


def write_flp(path, blocks):
    Path(path).write_text('# name width_m height_m left_x_m bottom_y_m\n' + ''.join(
        b['name'] + ' ' + ' '.join(f'{b[k]:.12g}' for k in ['width_m', 'height_m', 'x_m', 'y_m']) + '\n'
        for b in blocks))


def neighbours(blocks, tol=1e-9):
    """{name: {neighbour: shared edge length (m)}} for blocks that touch along an edge."""
    out = {b['name']: {} for b in blocks}
    for i, p in enumerate(blocks):
        for q in blocks[i + 1:]:
            px0, px1, py0, py1 = p['x_m'], p['x_m'] + p['width_m'], p['y_m'], p['y_m'] + p['height_m']
            qx0, qx1, qy0, qy1 = q['x_m'], q['x_m'] + q['width_m'], q['y_m'], q['y_m'] + q['height_m']
            L = 0.0
            if abs(px1 - qx0) < tol or abs(qx1 - px0) < tol:
                L = min(py1, qy1) - max(py0, qy0)
            elif abs(py1 - qy0) < tol or abs(qy1 - py0) < tol:
                L = min(px1, qx1) - max(px0, qx0)
            if L > tol:
                out[p['name']][q['name']] = L; out[q['name']][p['name']] = L
    return out


def load_spec(x):
    if isinstance(x, dict):
        return x
    p = Path(x)
    return json.loads(p.read_text()) if p.exists() else json.loads(x)
