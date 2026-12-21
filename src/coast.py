"""TOAW hex access. Terrain 10 is shallow, 11 deep, and flag 38 & 1 an anchorage."""
from collections import deque
from dataclasses import dataclass
from heapq import heapify, heappop, heappush


def neighbors(width, height):
    result = []
    for x in range(width):
        for y in range(height):
            t = y - x % 2
            result.append(tuple(i * height + j if 0 <= i < width and 0 <= j < height else -1
                                for i, j in [(x, y-1), (x+1, t), (x+1, t+1),
                                             (x, y+1), (x-1, t+1), (x-1, t)]))
    return result


def flood(nb, allowed, seeds):
    parent = {i: None for i in sorted(allowed.intersection(seeds))}
    queue = deque(parent)
    while queue:
        i = queue.popleft()
        for j in nb[i]:
            if j in allowed and j not in parent:
                parent[j] = i
                queue.append(j)
    return parent


@dataclass
class Access:
    ocean: set
    deep: set
    normal: set
    amphibious_only: set
    routes: dict


def inspect(nb, shallow, deep, ports, offshore):
    """Recompute access from actual water flags. All indices are zero based."""
    if shallow & deep or (deep | shallow) & ports:
        raise ValueError('Overlapping water types or anchorage on water')
    ocean = set(flood(nb, shallow | deep, offshore))
    parent = flood(nb, deep, offshore)
    coast = {j for i in ocean for j in nb[i] if j >= 0 and j not in ocean}
    normal = {i for i in coast if any(j in parent for j in nb[i])}
    routes = {}
    for i in sorted(ports):
        paths = []
        for j in nb[i]:
            if j not in parent:
                continue
            path = []
            while j is not None:
                path.append(j)
                j = parent[j]
            paths.append(path)
        if not paths:
            raise ValueError(f'Anchorage {i} has no uninterrupted deep-water route')
        routes[i] = min(paths, key=lambda p: (len(p), p))
    return Access(ocean, set(parent), normal, coast - normal, routes)


def approaches(nb, ocean, offshore, ports, restricted, banks):
    """Connect all ports. Penalize exposing additional restricted shore hexes."""
    protect = {i: len(restricted.intersection(nb[i])) for i in ocean}
    initial = {i for i in ocean if not protect[i] and i not in banks}
    deep = set(flood(nb, initial, offshore))
    if not deep:
        raise ValueError('Missing open sea')
    for port in sorted(ports):
        if deep.intersection(nb[port]):
            continue
        paths = [(1 + 100*protect[j], j, [j]) for j in sorted(ocean.intersection(nb[port]))]

        heapify(paths)
        visited = set()
        while paths:
            cost, i, path = heappop(paths)
            if i in visited:
                continue
            visited.add(i)
            if i in deep:
                deep.update(path)
                break
            for j in nb[i]:
                if j in ocean and j not in visited:
                    heappush(paths, (cost + 1 + 100*protect[j], j, path+[j]))
        else:
            raise ValueError(f'No sea access at anchorage {port}')
    return set(flood(nb, initial | deep, offshore))


def shorelines(nb, cells, shallow, deep):
    for i, row in enumerate(cells):
        row[10] = 63 if i in shallow else 0
        row[11] = 63 if i in deep else 0
        for field, water in ((35, shallow), (36, deep)):
            mask = sum(1 << d for d, j in enumerate(nb[i]) if j in water)
            row[field] = 0 if not mask or i in deep or i in water else (63 ^ mask) or 64
