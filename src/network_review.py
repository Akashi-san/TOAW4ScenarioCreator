"""Review TOAW six-direction networks, including entirely missing edges."""
from dataclasses import dataclass

WATERWAY = (21, 22, 23, 24, 25)
ROAD = (31, 32)
RAIL = (33, 34)


@dataclass(frozen=True)
class NetworkReport:
    ends: frozenset
    adjacent_ends: frozenset
    unmatched: frozenset
    water_contacts: frozenset
    shore_ends: frozenset


def _mask(row, fields):
    values = [int(row[k]) for k in fields if row[k]]
    if len(values) > 1 or (values and not 1 <= values[0] <= 64):
        raise ValueError(f"Conflicting or invalid masks in {fields}: {values}")
    return (values[0] & 63) if values else 0


def inspect_network(neighbors, cells, fields):
    """Report candidate gaps, without joining unrelated branches or border crossings.

    Contacts are directed land-to-water edges. Shore ends are land terminals
    adjacent to water without an outlet. Sources and deltas need manual review.
    """
    if len(neighbors) != len(cells):
        raise ValueError('Grid and neighbor table differ')
    masks = [_mask(row, fields) for row in cells]
    ends = {i for i, v in enumerate(masks) if v.bit_count() == 1}
    wet = {i for i, row in enumerate(cells) if row[10] or row[11]}
    adjacent, unmatched, contacts, shore = set(), set(), set(), set()
    for i, mask in enumerate(masks):
        if not mask:
            continue
        for direction, j in enumerate(neighbors[i]):
            reverse = 1 << ((direction + 3) % 6)
            if mask & (1 << direction):
                if j < 0 or not masks[j] & reverse:
                    unmatched.add((i, direction))
                elif i not in wet and j in wet:
                    contacts.add((i, j))
            elif i in ends and j in ends and i < j and not masks[j] & reverse:
                adjacent.add((i, j))
            if i in ends and i not in wet and j in wet:
                shore.add(i)
    shore.difference_update(i for i, _ in contacts)
    return NetworkReport(*(frozenset(s) for s in (ends, adjacent, unmatched, contacts, shore)))


def connect(neighbors, cells, i, j, fields, default):
    """Add one confirmed edge, respecting class changes and isolated marker 64."""
    if default not in fields or not (0 <= i < len(cells) and 0 <= j < len(cells)):
        raise ValueError('Invalid layer or coordinates')
    direction = neighbors[i].index(j)
    opposite = (direction + 3) % 6
    if neighbors[j][opposite] != i:
        raise ValueError('Inconsistent neighbor table')
    updates = []
    for index, d in ((i, direction), (j, opposite)):
        row = cells[index]
        if (row[10] or row[11]) and default not in WATERWAY:
            raise ValueError('Ground transport cannot cross a water cell')
        mask = _mask(row, fields)
        layer = next((k for k in fields if row[k]), default)
        updates.append((index, layer, mask | (1 << d)))
    for index, layer, value in updates:
        cells[index][layer] = value
