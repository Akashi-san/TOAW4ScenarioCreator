"""Historical names are date-specific. A template index is never a unit designation."""
import csv
from datetime import date
from urllib.parse import urlsplit

from .sce import SIZES

REFERENCE = 'https://www.ww2.dk/new/newindex.htm'
FIELDS = 'Date Country Formation Spec Short Full Size Evidence URL Basis'
EVIDENCE = {'史料', '邻年推定', '架空沿用', '合成', '待考'}


def load(path, roster, when, countries):
    """Match the effective roster by country, formation and complete template key."""
    required = {}
    for form in roster:
        if form['Country'] not in countries and form['Role'] != 'air':
            continue
        for spec in form['Units'].split():
            key = form['Country'], form['Name'], spec
            if key in required:
                raise ValueError(f'Ambiguous unit key: {key}')
            required[key] = form
    records = {}
    names = set()
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS.split():
            raise ValueError(f'Expected designation columns: {FIELDS}')
        for row in reader:
            key = row['Country'], row['Formation'], row['Spec']
            if key not in required or key in records:
                raise ValueError(f'Extra or repeated designation: {key}')
            form = required[key]
            name = row['Short']
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError(f'Incomplete evidence: {key}')
            if row['Evidence'] == '待考' and name.endswith('?'):
                # Normalize old research tables in memory, without changing the sources.
                row['Short'] = name = name[:-1].rstrip()
                if not name:
                    raise ValueError(f'Empty unresolved designation: {key}')
            if date.fromisoformat(row['Date']) != when:
                raise ValueError(f'Recheck designation for {when}: {key}')
            if row['Evidence'] not in EVIDENCE or row['Size'] not in SIZES:
                raise ValueError(f'Invalid attribution or size: {key}')
            if key[2].split(':')[-1] == 'HQ' and row['Size'] != form['HQSize']:
                raise ValueError(f'HQ echelon mismatch: {key}')
            if (('/' in name and key[2].split(':')[-1]!='HQ') or not name.isascii() or not name.isprintable() or name.strip() != name or
                    len(name)>16 or (form['Side'],form['Name'],name.casefold()) in names):
                raise ValueError(f'Invalid or duplicate short name: {name}')
            if '?' in name or (row['Evidence'] == '待考' and any(c.isdigit() for c in name)):
                raise ValueError(f'Use an unnumbered designation for an unresolved unit: {key}')
            for url in row['URL'].split():
                parsed = urlsplit(url)
                if parsed.scheme not in ('http','https') or not parsed.hostname:
                    raise ValueError(f'Invalid historical source: {key}')
            names.add((form['Side'],form['Name'],name.casefold()))
            records[key] = row
    missing = required.keys() - records.keys()
    if missing:
        raise ValueError(f'Unreviewed designations: {sorted(missing)}')
    return records
