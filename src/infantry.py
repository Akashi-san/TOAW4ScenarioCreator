"""Choose infantry equipment by majority weapon and organic AT, independently of icon."""
import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import warnings


@dataclass(frozen=True)
class Weapons:
    primary: str
    lmg: bool | None = None
    disposable: int | None = None
    launcher: int | None = None

    def __post_init__(self):
        if self.primary not in ('old_rifle', 'bolt', 'semi', 'smg', 'automatic', 'assault'):
            raise ValueError(f'Unknown majority weapon: {self.primary}')
        if self.lmg is not None and type(self.lmg) is not bool:
            raise ValueError('LMG must be a boolean or unknown')
        counts = (self.disposable, self.launcher)
        if counts != (None, None) and any(type(n) is not int or n < 0 for n in counts):
            raise ValueError('Supply both nonnegative carrier counts, or neither')

    @property
    def family(self):
        if self.primary in ('automatic', 'assault'):
            return 'Assault'
        if self.primary == 'smg':
            return 'SMG'
        if self.lmg is None:
            raise ValueError('Rifle squad requires explicit LMG presence')
        if self.lmg:
            return 'Heavy Rifle'
        return 'Light Rifle' if self.primary == 'old_rifle' else 'Rifle'

    @property
    def half_points(self):
        # Count members of the squad, never rounds or independent AT teams.
        return None if self.disposable is None else self.disposable + 2 * self.launcher

    def squad(self, fallback=None):
        score = self.half_points
        grade = fallback if score is None else ('none', 'AT-', 'AT', 'AT+')[min(3, score)]
        if grade not in ('none', 'AT-', 'AT', 'AT+'):
            raise ValueError('Missing organic AT counts and no documented grade')
        family = self.family
        # The stock table has no Assault AT-. Do not round up or demote to Rifle.
        if family == 'Assault' and grade == 'AT-':
            grade = 'none'
        return family + ('' if grade == 'none' else ' ' + grade) + ' Squad'

    def recon(self):
        family = 'Assault' if self.primary in ('automatic', 'assault', 'smg') else 'Rifle'
        return f'Reconnaissance {family} Team'


@dataclass(frozen=True)
class Rule:
    country: str
    first: int
    last: int
    service: str
    kind: str
    formation: str
    spec: str
    weapons: Weapons
    basis: str

    @property
    def filters(self):
        return self.service, self.kind, self.formation, self.spec


def load_rules(path):
    rules = []
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            try:
                d = {k: v.strip() for k, v in row.items()}
                weapons = Weapons(d['Primary'], {'': None, '0': False, '1': True}[d['LMG']],
                                  *(int(d[k]) if d[k] else None for k in ('Disposable', 'Launcher')))
                rule = Rule(d['Country'], int(d['First']), int(d['Last']), d['Service'],
                            d['Kind'], d['Formation'], d['Spec'], weapons, d['Basis'])
                if not rule.country or rule.first > rule.last or not rule.basis:
                    raise ValueError('Require country, date interval and source or design assumption')
                if rule.spec and not rule.formation:
                    raise ValueError('An individual unit requires its formation')
                rules.append(rule)
            except (KeyError, ValueError, AttributeError) as exc:
                raise ValueError(f'{path}:{line}: invalid infantry rule: {exc}') from exc
    return rules


def select(rules, country, year, service, kind, formation='', spec=''):
    """Unit exception > formation > kind > service > country, within valid dates."""
    values = (service, kind, formation, spec)
    matches = [r for r in rules if r.country == country and r.first <= year <= r.last
               and all(not k or k == v for k, v in zip(r.filters, values, strict=True))]
    context = f'{year} {country}/{service}/{formation}/{spec or kind}'
    if not matches:
        raise ValueError(f'No infantry rule for {context}')
    def priority(rule):
        return tuple(bool(v) for v in reversed(rule.filters))
    best = max(map(priority, matches))
    winners = [r for r in matches if priority(r) == best]
    if len(winners) != 1:
        raise ValueError(f'Ambiguous infantry rules for {context}')
    chosen = winners[0]
    # Review heuristics only. Unusual, documented units retain their actual arms.
    modern = chosen.weapons.primary in ('automatic', 'assault')
    inconsistent = any((r.weapons.primary in ('automatic', 'assault')) != modern
                       for r in matches if not any(r.filters))
    if inconsistent or (year >= 1970 and not modern) or (year < 1930 and modern):
        warnings.warn(f'Check majority weapon for {context}: {chosen.weapons.primary}. '
                      f'Basis: {chosen.basis}', UserWarning, stacklevel=2)
    return chosen


@dataclass(frozen=True)
class Group:
    """Logical equipment slot. Quantity remains a count of squads or teams."""
    role: str
    fallback: str = ''

    def name(self, weapons):
        if self.role == 'recon':
            return weapons.recon()
        if self.role == 'squad':
            return weapons.squad(self.fallback)
        raise ValueError(f'Unknown group: {self.role}')


def item_id(index, name):
    ids = index.get(name, ())
    if len(ids) != 1 or not 0 < ids[0] < 5000:
        raise ValueError(f'Expected exactly one usable ITEM for {name}: {ids}')
    return ids[0]


def resolve(template, rule, index):
    """Bind logical slots to this library's exact labels. Never guess a near match."""
    items = {}
    for slot, quantity in template.items():
        key = item_id(index, slot.name(rule.weapons)) if isinstance(slot, Group) else slot
        if key in items:
            raise ValueError(f'Duplicate equipment after infantry selection: ITEM {key}')
        items[key] = quantity
    return items


def demand(lines):
    """Count final authorized strength including reinforcements, by side and ITEM."""
    result = Counter()
    for side, item, full in lines:
        if side not in (1, 2) or not 0 < item < 5000 or type(full) is not int or full <= 0:
            raise ValueError(f'Invalid replacement demand: {side}/{item}/{full}')
        result[side, item] += full
    return result
