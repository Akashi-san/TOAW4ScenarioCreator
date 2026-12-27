"""Read back generated equipment and compare a local archive without building a scenario."""
import csv
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from . import sce, infantry
from .north_region import infantry_rules, replacement_plan, unit_kit


def check_pools(doc, image, expected):
    actual = {}
    for side, force in enumerate(sce.sides(doc, 'REPLACEMENTS'), 1):
        for node, entry in sce.rows(force, 'NODE', 5000):
            actual[side, node-1] = tuple(int(entry.get(k)) for k in
                                         ('available', 'rate', 'start', 'end', 'inventory'))
    if actual != expected:
        diff = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise ValueError(f'GAM pool mismatch (force, ITEM): {diff}')
    # Check unused slots too. The writer clears them to the shell-independent defaults.
    for side in (1, 2):
        for item in range(5000):
            offset = sce.REP + 20 * ((side-1)*5000 + item)
            if sce.read(image, offset, 5) != expected.get((side, item), (0, 0, 0, 1999, 0)):
                raise ValueError(f'SCE pool mismatch: {side}/ITEM {item}')


def check_equipment(doc, image):
    index = sce.equipment_index(image)
    lines = []
    for side, force in enumerate(sce.sides(doc, 'OOB'), 1):
        for unit in force.findall('FORMATION/UNIT'):
            uid = int(unit.get('ID'))
            slot = sce.UNIT + 500 * ((side-1)*10000 + uid-1)
            for row, e in sce.rows(unit, 'EQUIPMENT', 24):
                item = infantry.item_id(index, e.get('NAME'))
                values = (item, int(e.get('NUMBER')), int(e.get('MAX')), int(e.get('DAMAGE', 0)))
                if sce.read(image, slot + 20 + 16*(row-1), 4) != values:
                    raise ValueError(f'Equipment mismatch: {side}/{uid}/{row}')
                lines.append((side, item, values[2]))
    plan = replacement_plan(lines, int(doc.find('CALENDAR').get('finalTurn')))
    check_pools(doc, image, plan)
    return index, plan


def audit(folder, *, rules=None):
    """Compare only the archived stock roster with the current infantry rules."""
    folder = Path(folder)
    gam, = folder.glob('*.gam')
    doc = ET.parse(gam).getroot()
    image = sce.load(gam.with_suffix('.sce'))
    index, old_plan = check_equipment(doc, image)
    source = folder / (gam.stem + ' Meta') / 'out/Hamburg/inputs'
    if rules is None:
        rules = infantry_rules(source)
    year = int(doc.find('CALENDAR').get('startYear')) + 1
    forms = {(int(f.get('ID')), form.get('NAME')): form.findall('UNIT')
             for f in doc.findall('OOB/FORCE') for form in f.findall('FORMATION')}
    changes = Counter()
    final = []
    roster = folder / 'RosterInputs.csv'
    if not roster.exists():
        roster = source / 'formations.csv'
    with roster.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            side = int(row['Side'])
            units = forms.pop((side, row['Name']))
            for spec, u in zip(row['Units'].split(), units, strict=True):
                if spec.split(':')[-1] == 'HQ':
                    # Preserve archived command strengths during an infantry-only comparison.
                    row['HQSize'] = u.get('SIZE')
                _, items, _ = unit_kit(row, spec, year, rules, index, legacy='Profiles' not in row)
                for entry, (new, qty) in zip(u.findall('EQUIPMENT'), items.items(), strict=True):
                    old = infantry.item_id(index, entry.get('NAME'))
                    if old == new and entry.get('NAME') == 'Command Group':
                        qty = int(entry.get('MAX'))
                    if qty != int(entry.get('MAX')) or (old != new and
                            not (10 <= old <= 32 and 10 <= new <= 32)):
                        raise ValueError(f'Unrelated template drift: {row["Name"]}/{spec}')
                    if old != new:
                        changes[side, old, new] += 1
                    final.append((side, new, qty))
    if forms:
        raise ValueError('Incomplete formation inputs')
    plan = replacement_plan(final, int(doc.find('CALENDAR').get('finalTurn')))
    return changes, infantry.demand(final), old_plan, plan


def report(folder):
    # Use the same rules as the next build, even if the archive predates overrides.
    changes, totals, old_plan, plan = audit(folder, rules=infantry_rules(folder.parent / 'inputs'))
    for (side, old, new), count in sorted(changes.items()):
        print(f'Force {side}: ITEM {old} -> {new} ({count} equipment rows)')
    print('Force ITEM Full OnHand Rate GAM-Node')
    for key in sorted(old_plan.keys() | plan.keys()):
        if old_plan.get(key) != plan.get(key):
            side, item = key
            pool = plan.get(key)
            print(side, item, totals[key], *(pool[:2] if pool else ('-', '-')), item+1)
    print('Read-only comparison. No scenario files written.')
