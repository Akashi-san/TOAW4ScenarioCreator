"""Shared rules for newly designed TOAW scenarios. Never rewrite imported forces."""
from collections import Counter
from .coast import flood
from . import sce

COMMAND = {'Battalion': 2, 'Regiment': 2, 'Brigade': 2, 'Division': 4, 'Corps': 8,
           'Army': 16, 'Army Group': 32, 'Theater': 32, 'Supreme Command': 32}
FLAGS = {'Warsaw Pact': 105, 'NATO': 114}
FORMATION_HQ_ICON = 0
HIGHER_HQ_ICON = 1
# Explicit roles, never inferred from display names or from a unit's posture.
ROLE_ICONS = {
    'garrison_division': 101,
    'fortified_area': 101,
    'internal_troops': 97,
    'jet_fighter_bomber': 71,
    'jet_front_bomber': 71,
}


def set_role_icon(unit, role):
    """Apply a verified unit role without touching equipment, size or nationality."""
    if role not in ROLE_ICONS:
        raise ValueError(f'Unknown counter role: {role}')
    code = ROLE_ICONS[role]
    label, = (name for name, choices in sce.ICONS.items() if code in choices)
    unit.set('ICON', label)
    unit.set('ICONID', str(code))


PREPARED = 4
MIN_ENTRENCHMENT = 50


def headquarters_icon(size, *, role=None):
    """Explicit role takes precedence. Preserve legacy scale defaults for frozen callers."""
    if size not in COMMAND:
        raise ValueError(f'Unknown HQ echelon: {size}')
    if role is None:
        role = 'higher' if COMMAND[size] >= 8 else 'formation'
    if role not in ('formation', 'higher'):
        raise ValueError(f'Unknown HQ role: {role}')
    return HIGHER_HQ_ICON if role == 'higher' else FORMATION_HQ_ICON


def set_formation_hq(unit):
    """Set the lettered command counter without retaining a specialist secondary."""
    if unit.get('ICON') != 'Headquarters':
        raise ValueError('Expected a headquarters')
    unit.set('ICONID', str(headquarters_icon(unit.get('SIZE'), role='formation')))
    for field in ('SECONDARYICON', 'SECONDARYICONID'):
        unit.attrib.pop(field, None)


def headquarters(size, index):
    """Only call for genuine HQ units. Signals may share the icon."""
    ids = index.get('Command Group', ())
    if len(ids) != 1 or size not in COMMAND:
        raise ValueError(f'Unresolved headquarters echelon or equipment: {size}/{ids}')
    return ids[0], COMMAND[size]


def transport_kg(image, item, mission):
    """Estimate per-item load under the project's rule for ground equipment in SCE 151."""
    # EQ is the NAME field. Flags and weight precede that name in the same record.
    if not 0 <= item < 5000 or mission not in ('drop','landing'):
        raise ValueError('Invalid transport item or mission')
    name = sce.EQ + 156*item
    if mission == 'drop' and not image[name-51] & 1:
        raise ValueError(f'ITEM {item} lacks the air transport flag')
    weight = sce.read(image, name-12, 1)[0] if image[name-56] & 2 else 1000
    if weight <= 0:
        raise ValueError(f'Unknown transport weight: ITEM {item}')
    return weight


def spread(ordered, count):
    """Sample centers of equal sectors on an ordered, irregular hex frontier."""
    if not 0 < count <= len(ordered) or len(set(ordered)) != len(ordered):
        raise ValueError('Not enough distinct friendly border cells')
    return [ordered[(2*i+1)*len(ordered)//(2*count)] for i in range(count)]


def frontier(m, side, measure):
    """Only real friendly land cells opposite foreign land across a border edge."""
    def on_line(i):
        return m.a[i][39] == side-1 and any(
            j in m.land and m.a[j][39] != side-1 and m.a[i][43] & (1 << d)
            for d, j in enumerate(m.nb[i]))
    return sorted((i for i in m.land if on_line(i)), key=lambda i: (measure(i), i))


def allocate(m, roster, measure):
    """Reserve border cells and embarkation stacks before placing any normal unit."""
    fixed = {}
    occupancy = Counter()
    for row in roster:
        mission = row.get('Mission', '')
        if mission not in ('', 'border', 'cover', 'drop', 'landing', 'garrison'):
            raise ValueError(f'Unknown mission: {mission}')
        if mission in ('drop', 'landing'):
            side, origin = int(row['Side']), m.loc[row['Anchor']]
            allowed = m.air if mission == 'drop' else m.ports
            if origin not in allowed or origin not in m.land or m.a[origin][39] != side-1:
                raise ValueError(f'Invalid departure facility: {row["Name"]}')
            count = len(row['Units'].split())
            occupancy[origin] += count
            if occupancy[origin] > 9:
                raise ValueError(f'Embarkation stack exceeds nine units: {row["Name"]}')
            fixed[side,row['Name']] = [origin]*count

    for side in (1, 2):
        groups = [row for row in roster if int(row['Side']) == side and
                  row.get('Mission') in ('border','cover')]
        if not groups:
            continue
        groups.sort(key=lambda row: measure(m.loc[row['Anchor']]))
        cells = [i for i in frontier(m,side,measure) if i not in occupancy]
        slots = iter(spread(cells, sum(len(row['Units'].split()) for row in groups)))
        for row in groups:
            if int(row['Turn']) != 1:
                raise ValueError('Border screens must start on the map')
            positions = [next(slots) for _ in row['Units'].split()]
            # Keep the HQ near the center of its own sector.
            if row['Units'].split()[0] == 'HQ':
                positions.insert(0, positions.pop(len(positions)//2))
            fixed[side,row['Name']] = positions
            for i in positions:
                m.a[i][37] = max(MIN_ENTRENCHMENT, m.a[i][37])
    return fixed


def validate_transfer(m, row, route, capacity):
    mission = row.get('Mission')
    if mission not in ('drop', 'landing'):
        return
    origin = m.loc[row['Anchor']]
    side = int(row['Side'])
    if (capacity <= 0 or len(route) < 3 or route[0] != origin or route[1] == origin
            or route[1] == route[2] or not set(route) <= m.land or m.a[origin][39] != side-1):
        raise ValueError(f'Invalid transfer or missing lift: {row["Name"]}')
    if mission == 'drop':
        if origin not in m.air:
            raise ValueError('Drop must depart from a friendly airfield')
    else:
        if origin not in m.ports or route[1] not in m.ports:
            raise ValueError('Both sea terminals must be ports')
        connected = flood(m.nb, m.access.deep, m.nb[origin])
        if not connected.keys() & set(m.nb[route[1]]):
            raise ValueError('Landing ports lack a continuous deep-water path')


def check_engineer_icons(primary, secondary, *, major_ferry=False, hq_engineers=False):
    """Enforce roles on new designs only. Do not reinterpret existing OOBs."""
    if hq_engineers and (primary != 'Headquarters' or secondary not in ('Engineer','Ferry Engineer')):
        raise ValueError('Engineer HQ requires a secondary engineer icon')
    if major_ferry and (secondary if primary == 'Headquarters' else primary) != 'Ferry Engineer':
        raise ValueError('Use Ferry Engineer for major ferry units')


def check_supply_map(doc, points, *, shared_ports=()):
    """Verify the preview against the GAM. Require an explicit strength in new designs."""
    cells = {n.get('loc'): sce.cell(n) for n in doc.findall('MAP/CELL')}
    shared_ports = set(shared_ports)
    for x,y in shared_ports:
        row = cells.get(f'{x},{y}')
        if (row is None or not row[38] & 1 or row[38] & 16 or row[41] or row[10] or row[11]
                or row[39] not in (0,1) or any((s,x,y) not in points for s in (1,2))):
            raise ValueError('Shared supply requires both sides at a playable land port')
    seen = set()
    for s, f in enumerate(sce.sides(doc,'SUPPLIES'),1):
        for _, p in sce.rows(f,'NODE',499):
            x,y,value = (int(p.get(k)) for k in ('x','y','supply'))
            row = cells.get(f'{x},{y}')
            if row is None or (row[39] != s-1 and (x,y) not in shared_ports) or not 1 <= value <= 250 or (s,x,y) in seen:
                raise ValueError('Invalid supply point or controller')
            if points.get((s,x,y)) != value:
                raise ValueError('Preview supply mismatch')
            seen.add((s,x,y))
    if set(points) != seen or {s for s,x,y in seen} != {1,2}:
        raise ValueError('Missing or extra preview supply points')

def check_fire_screen(units, neighbors, front=()):
    """Return unscreened (side, id) pairs for deployed (side, id, hex, role) rows.

    Role is fire for artillery or SSM, screen for line combat troops, other otherwise.
    front is a set of (side, hex) from the designer's terrain review.
    """
    rows = list(units)
    occupied = {(s, k) for s, _, k, _ in rows}
    guards = {(s, k) for s, _, k, role in rows if role == 'screen'}
    return [(s, uid) for s, uid, k, role in rows
            if role == 'fire' and (s, k) not in guards and
            ((s, k) in front or any((3-s, q) in occupied for q in neighbors(k)))]


def check_major_ferry(available, points_per_team):
    """Use a measured per-team estimate for the selected equipment only."""
    estimate = available * points_per_team
    if available <= 0 or points_per_team <= 0 or estimate <= 10:
        raise ValueError('Estimated Major Ferry must exceed 10 percent')
    return estimate
