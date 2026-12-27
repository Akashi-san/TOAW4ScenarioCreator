"""Counter assignments for new units. Existing GAM COLOR and flags are never remapped."""
import csv
from dataclasses import dataclass
from pathlib import Path

RULES = Path(__file__).with_suffix('.csv')

# Diagram colors only. Actual pixels depend on TOAW and on local .col overrides.
FAMILIES = {
    '黄': '#efde00', '绿': '#008400', '灰': '#adadad', '深红': '#840000',
    '鲜红': '#c61818', '黑': '#171717', '浅蓝': '#9cceef',
}
MARKS = {
    '红': '#ff3030', '蓝': '#1026ce', '灰': '#bbc6b4', '黄': '#fff763',
    '橄榄': '#9fbf70', '浅蓝': '#78c8ff', '黑': '#101010', '白': '#fafafa',
    '金': '#ffd65a', '深蓝': '#000084', '灰绿': '#788c78', '褐灰': '#897b70',
}


@dataclass(frozen=True)
class Color:
    country: str
    service: str
    id: int
    family: str
    mark: str
    basis: str

    @property
    def swatch(self):
        return FAMILIES[self.family], MARKS[self.mark]


def load_rules(path=RULES):
    rules = {}
    ids = {}
    with path.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            key = row['Country'].strip(), row['Service'].strip()
            rule = Color(*key, int(row['Color']), row['Family'], row['Mark'], row['Basis'])
            if key in rules or not all(key) or not rule.basis or not 0 <= rule.id < 110:
                raise ValueError(f'Invalid or duplicate counter assignment: {row}')
            if rule.family not in FAMILIES or rule.mark not in MARKS:
                raise ValueError(f'Missing preview colors: {row}')
            if ids.setdefault(rule.id, rule.swatch) != rule.swatch:
                raise ValueError(f'Inconsistent swatch for COLOR {rule.id}')
            rules[key] = rule
    return rules


def resolve(rules, country, service):
    try:
        return rules[country, service]
    except KeyError:
        raise ValueError(f'No counter color for {country}/{service}') from None


def conflicts(assignments):
    """One row per (side, country, assigned rule). Report shared ground colors."""
    by_id, by_family = {}, {}
    for side, country, rule in assignments:
        if rule.country != country:
            raise ValueError(f'{country} assigned {rule.country} counter')
        for index, value in ((by_id, rule.id), (by_family, rule.family)):
            index.setdefault(value, set()).add((side, country))
    return [(kind, key, sorted(users)) for kind, index in [('COLOR', by_id), ('family', by_family)]
            for key, users in index.items() if len(users) > 1]
