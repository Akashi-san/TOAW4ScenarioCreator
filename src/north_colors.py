"""Read-only counter audit. No scenario build, deployment or output directory required."""
import csv
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from . import counter_colors as colors, sce
from .north_region import counter_service


def records(folder, rules):
    def read_csv(path):
        with path.open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    gam, = folder.glob('*.gam')
    meta = folder / (gam.stem + ' Meta')
    roster_path = folder / 'RosterInputs.csv'
    forms = read_csv(roster_path if roster_path.exists() else meta / 'out/Hamburg/inputs/formations.csv')
    roster = read_csv(folder / 'OOB.csv')
    root = ET.parse(gam)
    image = sce.load(gam.with_suffix('.sce'))
    units = {(int(force.get('ID')), int(unit.get('ID'))): (formation.get('NAME'), unit)
             for force in root.findall('OOB/FORCE') for formation in force.findall('FORMATION')
             for unit in formation.findall('UNIT')}
    specs = {}
    for form in forms:
        key = form['Side'], form['Name']
        if key in specs:
            raise ValueError(f'Duplicate formation: {key}')
        specs[key] = form, iter(form['Units'].split())

    for row in roster:
        side, uid = int(row['Force']), int(row['ID'])
        name, u = units.pop((side, uid))
        form, kinds = specs[row['Force'], name]
        spec = next(kinds, None)
        if not spec or (form['Country'], name, u.get('NAME')) != (row['Country'], row['Formation'], row['Unit']):
            raise ValueError(f'Roster mismatch: {side}/{uid}')
        old = int(u.get('COLOR'))
        offset = sce.UNIT + ((side - 1) * 10000 + uid - 1) * 500
        packed, = sce.read(image, offset + 408, 1)
        if divmod(packed, 128) != (old, sce.icon(u)):
            raise ValueError(f'GAM/SCE color or icon mismatch: {side}/{uid}')
        rule = colors.resolve(rules, row['Country'], counter_service(form, spec.rsplit(':', 1)[-1]))
        yield side, uid, name, row['Unit'], old, rule
    if units or any(next(kinds, None) for form, kinds in specs.values()):
        raise ValueError('Inconsistent number of units')


def audit(folder):
    rows = list(records(Path(folder), colors.load_rules()))
    issues = colors.conflicts((s, rule.country, rule) for s, *_, rule in rows)
    if issues:
        raise ValueError(f'Conflicting counter families: {issues}')
    return rows


def report(folder):
    rows = audit(folder)
    counts = Counter((s, c.country, c.service, old, c.id, c.family, c.mark) for s, _, _, _, old, c in rows)
    print('Side Country Service Old Proposed Base Mark Count')
    for key, count in sorted(counts.items()):
        print(*key, count)
    print(len(rows), 'units checked. No scenario files written.')
