"""Small offline reference for mirrored three-tool blocks. No printer connection."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


def propose(auto, target):
    """Produce one alternate order or None. IDs are 1-based project filaments.

    auto covers the entire block. Its first and last layers stay unchanged.
    Keep the last tool of each layer as the first on the next layer.
    """
    auto = [tuple(row) for row in auto]
    if len(auto) < 6 or len(auto) % 2:
        return None
    if len(auto[0]) != 3 or len(set(auto[0])) != 3 or target not in auto[0]:
        return None
    if any(a[::-1] != b for a, b in zip(auto, auto[1:])):
        return None
    if target == auto[0][1]:
        return None

    # Try the smallest symmetric trim that leaves the target free for the middle.
    trim = 1 if auto[0][-1] != target else 2
    if len(auto) - 2 * trim < 4:
        return None
    alt = auto.copy()
    for i in range(trim, len(auto) - trim):
        first = alt[i - 1][-1]
        last = next(f for f in auto[i] if f not in (first, target))
        alt[i] = (first, target, last)
    return alt


def schedule_counts(rows):
    """Exclude the first tool load, then count transitions per layer."""
    last = rows[0][0]
    result = []
    for row in rows:
        result.append(sum(a != b for a, b in zip((last,) + tuple(row), row)))
        last = row[-1]
    return result


def variation(values):
    """Mean absolute jump between adjacent wall revisit intervals."""
    v = list(values)
    if len(v) < 2 or not all(math.isfinite(x) and x >= 0 for x in v):
        raise ValueError('need at least two valid intervals for the same wall point')
    return statistics.mean(abs(b-a) for a, b in zip(v, v[1:]))


def choose(auto, alt, target, protected, times, intervals):
    """Compare two *sliced* candidates. Caller supplies raw total seconds and
    aligned per-wall sequences, e.g. measured or simulated revisit intervals.
    Missing protected wall data or invalid inputs retain Auto.
    """
    if alt is None or len(auto) != len(alt) or not auto:
        return auto
    if any(not x or sorted(x) != sorted(y) for x, y in zip(auto, alt)):
        return auto
    if auto[0][0] != alt[0][0] or auto[-1][-1] != alt[-1][-1]:
        return auto
    if schedule_counts(auto) != schedule_counts(alt):
        return auto
    if not all(math.isfinite(x) and x > 0 for x in times) or times[1] > times[0]:
        return auto
    for t in (target, *protected):
        if t not in intervals:
            return auto
        before, after = intervals[t]
        if len(before) != len(after):
            return auto
        try:
            a, b = variation(before), variation(after)
        except ValueError:
            return auto
        if b > a or (t == target and b == a):
            return auto
    return alt


def write_project(source, dest, first_layer, auto, target):
    """Set Other Layers in a one-plate editable Bambu project. No G-code edits."""
    alt = propose(auto, target)
    if alt is None or first_layer < 1:
        raise ValueError('no eligible mirrored block')
    key = 'Metadata/model_settings.config'
    with zipfile.ZipFile(source) as src:
        if any(n.lower().endswith('.gcode') for n in src.namelist()):
            raise ValueError('use a fresh editable project, not the sliced archive')
        cfg = json.loads(src.read('Metadata/project_settings.config'))
        if cfg.get('printer_model') != 'Bambu Lab H3C' or cfg.get('enable_prime_tower') != '1':
            raise ValueError('expected H3C with prime tower')
        if cfg.get('print_sequence') == 'by object' or cfg.get('spiral_mode') == '1':
            raise ValueError('incompatible print sequence')
        if len(cfg.get('other_layers_print_sequence', [])) > 1:
            raise ValueError('preserve custom order')
        data = src.read(key)
        root = ET.fromstring(data)
        if len(root.findall('plate')) != 1 or b'other_layers_print_sequence' in data:
            raise ValueError('need a single Auto plate')
        meta = {e.get('key'): e.get('value') for e in root.find('plate').findall('metadata')}
        if meta.get('print_sequence') == 'by object' or meta.get('spiral_mode') == '1':
            raise ValueError('incompatible plate')
        ids = range(1, len(cfg['filament_colour']) + 1)
        if not set(auto[0]).issubset(ids):
            raise ValueError('invalid filament ID')
        values = []
        for i, (x, y) in enumerate(zip(auto, alt), first_layer):
            if tuple(x) != y:
                values.extend([i, i, *y, *(j for j in ids if j not in y)])
        assert values and data.count(b'</plate>') == 1
        xml = ('<metadata key="other_layers_print_sequence" value="' +
               ' '.join(map(str, values)) + '"/>\n' +
               f'<metadata key="other_layers_print_sequence_nums" value="{len(values)//(2+len(ids))}"/>\n')
        with zipfile.ZipFile(dest, 'x', zipfile.ZIP_DEFLATED) as out:
            for k in src.namelist():
                out.writestr(k, data.replace(b'</plate>', xml.encode()+b'</plate>') if k == key else src.read(k))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Regenerate the supplied three-box example.')
    parser.add_argument('destination', type=Path, help='new editable .3mf file')
    args = parser.parse_args()
    file = Path(__file__).parent / 'example' / 'auto.3mf'
    write_project(file, args.destination, 1, [(1,3,2),(2,3,1)] * 25, 1)
