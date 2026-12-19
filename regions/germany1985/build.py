"""Central Germany in 1985. Run via python atlas.py germany1985."""

import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

import networkx as nx
import numpy as np
from grid import OUT, ROOT, XY, D, H, I, N, P, W, edge, keys, tree

sys.path.insert(0, str(ROOT / "src"))
from map_export import save_pair

a = np.zeros((len(I), 48), int)
area, el, rel = [], [], []
for row in (D / "base.tsv").read_text().splitlines()[1:]:
    x, y, z, h, r = row.split()
    assert keys[len(area)] == (int(x), int(y))
    area.append(z)
    el.append(int(h))
    rel.append(int(r))
# Give the Wartha road and the Gerstungen railway separate cells at the frontier.
area[6 * H + 6] = "HE"
country = [
    "E" if z in ("TH", "SN", "ST", "BB") else "C" if z == "CZ" else "W" for z in area
]


def nearest(c, pt):
    return min((i for i in I if country[i] == c), key=lambda i: math.dist(P[i], pt))


town = {}
places = {}
coord = {}
rank = {}
for line in (D / "places.txt").read_text(encoding="utf-8-sig").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    c, l, t, x, y = line.split()
    coord[t] = p = XY.transform(float(x), float(y))
    i = town[t] = nearest(c, p)
    if int(l) and math.dist(P[i], p) < 11 and int(l) < rank.get(i, 10):
        rank[i] = int(l)
        places[i] = t

# Western Laender. East German Bezirke, generalised directly onto the grid.
zone = area.copy()
zone[town["Warburg"]] = "NW"  # Keep this border town in Nordrhein-Westfalen.
districts = {
    "Magdeburg": [(0, 9, 11), (1, 9, 10)],
    "Halle": [
        (0, 12, 21),
        (1, 11, 20),
        (2, 11, 17),
        (3, 11, 17),
        (4, 14, 16),
        (5, 14, 17),
        (6, 17, 17),
    ],
    "Cottbus": [(0, 22, 22), (1, 21, 22)],
    "Leipzig": [
        (2, 18, 22),
        (3, 18, 22),
        (4, 17, 22),
        (5, 18, 22),
        (6, 18, 21),
        (7, 18, 18),
    ],
    "Erfurt": [
        (2, 8, 10),
        (3, 6, 10),
        (4, 6, 13),
        (5, 7, 13),
        (6, 6, 13),
        (7, 6, 12),
        (8, 9, 9),
    ],
    "Suhl": [(8, 6, 8), (8, 10, 10), (9, 6, 11), (10, 7, 11), (11, 9, 12), (12, 9, 9)],
    "Gera": [(6, 14, 16), (7, 13, 17), (8, 11, 17), (9, 12, 17), (10, 12, 15)],
    "Karl-Marx-Stadt": [
        (6, 22, 22),
        (7, 19, 22),
        (8, 18, 22),
        (9, 18, 22),
        (10, 16, 21),
        (11, 17, 18),
    ],
}
for region, spans in districts.items():
    for y, left, right in spans:
        for x in range(left, right + 1):
            if country[x * H + y] == "E":
                zone[x * H + y] = region
assert all(z in districts for i, z in enumerate(zone) if country[i] == "E")
for i in I:
    if country[i] == "C":
        zone[i] = "Zapadocesky" if keys[i] != (22, 10) else "Severocesky"
# Hex sides are edges between integer corners. Alternate separately on each chain
# between district junctions.
corners = [(-1, -1), (1, -1), (2, 0), (1, 1), (-1, 1), (-2, 0)]
arcs = defaultdict(dict)
main = set()
for i in I:
    x, y = keys[i]

    def point(r, x=x, y=y):
        u, v = corners[r % 6]
        return (3 * x + u, 2 * y - x % 2 + v)

    for q, j in enumerate(N[i]):
        if j <= i:
            continue
        if country[i] != country[j]:
            main.add((i, j))
            a[j, 43] |= 1 << ((q + 3) % 6)
            a[i, 43] |= 1 << q
        elif zone[i] != zone[j]:
            arcs[edge(zone[i], zone[j])][edge(point(q), point(q + 1))] = (i, j, q)
minor = set()
runs = []
for pair, d in sorted(arcs.items()):
    G = nx.Graph(sorted(d))
    assert max(dict(G.degree()).values()) <= 2
    while G.number_of_edges():
        start = min((v for v in G if G.degree[v] == 1), default=None)
        if start is None:
            start = min(v for v in G if G.degree[v])
        v = start
        chain = []
        while G.degree[v]:
            w = min(G[v])
            chain.append(d[edge(v, w)])
            G.remove_edge(v, w)
            v = w
        runs.append([list(pair), [(int(i), int(j)) for i, j, q in chain]])
        for i, j, q in chain[::2]:
            a[i, 43] |= 1 << q
            a[j, 43] |= 1 << ((q + 3) % 6)
            minor.add((i, j))
print("boundaries", len(main), len(minor), len(runs), sum(map(len, arcs.values())))

gates = {
    "Wartha": (10.18, 50.995),
    "Worbis": (10.30, 51.47),
    "Eussenhausen": (10.35, 50.50),
    "Eisfeld": (10.997, 50.37),
    "Hirschberg": (11.78, 50.413),
    "Ellrich": (10.64, 51.58),
    "Gerstungen": (10.045, 50.96),
    "Probstzella": (11.38, 50.526),
    "Gutenfuerst": (11.94, 50.40),
    "Schirnding": (12.23, 50.08),
    "Waidhaus": (12.53, 49.65),
    "Schoenberg": (12.32, 50.18),
    "BoziDar": (12.93, 50.41),
    "Vojtanov": (12.32, 50.17),
}
G = nx.Graph()
G.add_edges_from((i, j) for i in I for j in N[i] if j > i)
pathsets = {"road": {}, "rail": {}, "river": {}}
crossings = defaultdict(dict)


def gate(name, c, d):
    # Preserve the A4 axis and keep Schirnding south of the As salient.
    if name == "Wartha":
        return 6 * H + 6, 7 * H + 7
    if name == "Schirnding":
        return 18 * H + 13, 19 * H + 13
    pt = XY.transform(*gates[name])
    choices = [
        (i, j)
        for i in I
        for j in N[i]
        if j >= 0 and country[i] == c and country[j] == d
    ]
    return min(choices, key=lambda ij: math.dist(pt, (P[ij[0]] + P[ij[1]]) / 2))


def locate(t):
    if "," in t:
        return int(tree.query(XY.transform(*map(float, t.split(","))))[1])
    return town[t]


def segment(u, v):
    if u == v:
        return
    delta = P[v] - P[u]

    def cost(i, j, _):
        if kind != "river" and country[i] != country[j]:
            return None
        r = P[j] - P[u]
        deviation = abs(delta[0] * r[1] - delta[1] * r[0]) / math.hypot(*delta)
        return 1 + 0.002 * deviation**2 - 0.24 * (edge(i, j) in paths)

    for i, j in nx.utils.pairwise(nx.dijkstra_path(G, u, v, weight=cost)):
        paths.setdefault(edge(i, j), mode)


for line in (D / "routes.txt").read_text(encoding="utf-8-sig").splitlines():
    if not line or line.startswith("#"):
        continue
    mode, t, *rest = line.split()
    kind = {"R": "road", "M": "road", "F": "river", "L": "river", "T": "rail"}[mode]
    paths = pathsets[kind]
    u = locate(t)
    via = None
    for s in rest:
        if s.startswith("@"):
            via = s[1:]
            continue
        v = locate(s)
        if via:
            b, c = gate(via, country[u], country[v])
            segment(u, b)
            paths[edge(b, c)] = mode
            crossings[kind][edge(b, c)] = via
            via = None
            u = c
        segment(u, v)
        u = v
    assert not via
# Keep trunks and border gates. Retain larger genuine loops on land only.
for kind, paths in pathsets.items():
    graph = nx.Graph()
    keep = {}
    for (u, v), m in sorted(
        paths.items(),
        key=lambda kv: (kv[0] not in crossings[kind], kv[1] not in ("M", "L")),
    ):
        if (
            u in graph
            and v in graph
            and nx.has_path(graph, u, v)
            and (kind == "river" or nx.shortest_path_length(graph, u, v) <= 3)
        ):
            continue
        graph.add_edge(u, v)
        keep[u, v] = m
    pathsets[kind] = keep
    if kind == "river":
        assert nx.is_forest(graph)
    else:
        assert {e for e in keep if country[e[0]] != country[e[1]]} == set(
            crossings[kind]
        )
        print(
            kind, [(name, keys[i], keys[j]) for (i, j), name in crossings[kind].items()]
        )
    print(kind, len(keep), Counter(dict(graph.degree()).values()))
    for i in graph:
        modes = {keep[edge(i, j)] for j in graph[i]}
        col = (
            33
            if kind == "rail"
            else (32 if "M" in modes else 31)
            if kind == "road"
            else (23 if "L" in modes else 22)
        )
        a[i, col] = sum(1 << N[i].index(j) for j in graph[i])

# Label selection for 15 km hexes, ordered by importance.
local = {
    "Einbeck",
    "Osterode",
    "Herzberg",
    "Duderstadt",
    "Hann._Muenden",
    "Eschwege",
    "Melsungen",
    "Fritzlar",
    "Treysa",
    "Alsfeld",
    "Huenfeld",
    "Gelnhausen",
    "Schluechtern",
    "Lohr",
    "Gemuenden",
    "Bad_Kissingen",
    "Bad_Neustadt",
    "Hassfurt",
    "Lichtenfels",
    "Kronach",
    "Kulmbach",
    "Marktredwitz",
    "Kitzingen",
    "Wertheim",
    "Bad_Mergentheim",
    "Miltenberg",
    "Forchheim",
    "Pegnitz",
    "Weiden",
    "Amberg",
    "Warburg",
    "Hoexter",
    "Bitterfeld",
    "Koethen",
    "Bernburg",
    "Quedlinburg",
    "Wernigerode",
    "Eisleben",
    "Sangerhausen",
    "Sondershausen",
    "Leinefelde",
    "Bad_Langensalza",
    "Soemmerda",
    "Arnstadt",
    "Ilmenau",
    "Bad_Salzungen",
    "Hildburghausen",
    "Sonneberg",
    "Schleiz",
    "Greiz",
    "Altenburg",
    "Zeitz",
    "Weissenfels",
    "Grimma",
    "Torgau",
    "Aue",
    "Annaberg-Buchholz",
    "Wittenberg",
    "Sokolov",
    "Marianske_Lazne",
    "Tachov",
    "Domazlice",
}
dense = {"Leipzig", "Halle", "Karl-Marx-Stadt", "Nuernberg", "Erfurt", "Kassel"}
label = {}
for i, t in places.items():
    if rank[i] == 3 and t not in local:
        continue
    name = t.replace("_", " ")
    label[i] = (
        "#1" + name.upper()
        if rank[i] == 1
        else "#0" + name
        if rank[i] == 2
        else "#3" + name
    )
    a[i, 15 if t in dense else 14] = 64
for i in I:
    if a[i, 15] and any(j >= 0 and a[j, 14] and not a[j, 15] for j in N[i]):
        a[i, 14] = 64
peaks = [
    ("Brocken", 1141, 10.618, 51.80),
    ("Wasserkuppe", 950, 9.94, 50.50),
    ("Gr.Beerberg", 983, 10.745, 50.66),
    ("Schneeberg", 1051, 11.855, 50.05),
    ("Fichtelberg", 1215, 12.96, 50.43),
    ("Gr.Inselsberg", 916, 10.47, 50.85),
]
for n, h, x, y in peaks:
    i = nearest("W" if n in ("Wasserkuppe", "Schneeberg") else "E", XY.transform(x, y))
    if i in label:
        continue
    a[i, 38] |= 4
    label[i] = f"#3{n}({h})"
# A selection of period airfields at map scale.
for c, x, y in [
    ("W", 9.286, 51.115),
    ("W", 9.967, 49.65),
    ("W", 11.08, 49.50),
    ("W", 11.855, 50.29),
    ("E", 10.96, 50.98),
    ("E", 12.236, 51.42),
    ("E", 12.506, 50.98),
    ("E", 11.94, 51.36),
]:
    a[nearest(c, XY.transform(x, y)), 38] |= 2
# Generalised cover, using relief as a proxy in the uplands.
for i, (x, y) in enumerate(keys):
    h, r = el[i], rel[i]
    urban = a[i, 14] or a[i, 15]
    mountain = (h >= 535 and r >= 300 or h >= 670 or a[i, 38] & 4) and not urban
    if mountain:
        a[i, 6] = 64
    elif (r >= 218 or h >= 475) and not a[i, 15]:
        a[i, 5] = 64
    woods = (
        h >= 520
        or r >= 330
        or (h > 390 and r > 255)
        or (y <= 2 and 8 <= x <= 11 and h > 300)
        or (x <= 3 and 12 <= y <= 15 and r >= 255)
    )
    if a[i, 15]:
        continue
    if woods and not urban:
        a[i, 27] = 64
    elif (r >= 200 or h >= 400 or (x >= 18 and y <= 1)) and not urban:
        a[i, 28] = 64
    elif not urban and h < 465:
        a[i, 12] = 64
for col in [5, 6, 12, 14, 15, 27, 28]:
    layer = set(np.flatnonzero(a[:, col]))
    for i in layer:
        a[i, col] = sum(1 << q for q, j in enumerate(N[i]) if j in layer) or 64

from xml.sax.saxutils import quoteattr

name = "Germany 1985 15km"
OUT.mkdir(exist_ok=True, parents=True)
gam = OUT / (name + ".gam")
template = (ROOT / "inputs" / "blank.gam").read_text(encoding="utf-8-sig")
head, tail = template.split("<MAP ", 1)
tail = tail.split("</MAP>", 1)[1]
head = (
    head.replace('name="New Scenario"', f'name="{name}"')
    .replace('startYear="1939"', 'startYear="1985"')
    .replace('scale="4"', 'scale="3"')
)
head = head.replace(
    "<description>",
    "<description>Central Germany | Kassel - Leipzig - Wuerzburg | 15 km/hex | Map only",
)
lines = [
    f'<MAP version="100" offsetx="0" offsety="0" minx="0" miny="0" maxx="{W - 1}" maxy="{H - 1}">'
]
for (i, j), v in zip(keys, a):
    lines.append(f'\t\t<CELL loc="{i},{j}" b="/' + "/".join(map(str, v)) + '"/>')
for z, (k, n) in enumerate(sorted(label.items()), 1):
    i, j = keys[k]
    lines.append(f'\t\t<PLACE ID="{z}" loc="{i},{j}" name={quoteattr(n)}/>')
text = head + "\n".join(lines) + "\n\t</MAP>" + tail

root = ET.fromstring(text)
assert root.find("ENVIRONMENT").get("scale") == "3"
assert root.find("CALENDAR").get("startYear") == "1985"
assert all(n.isascii() and len(n) <= 24 for n in label.values())
assert len(root.findall("MAP/CELL")) == W * H
assert not np.any((a[:, 31] > 0) & (a[:, 32] > 0))
assert not np.any((a[:, 22] > 0) & (a[:, 23] > 0))
assert not np.any((a[:, 6] > 0) & ((a[:, 14] + a[:, 15]) > 0))
for i in I:
    for q, j in enumerate(N[i]):
        for cols in (
            [31, 32],
            [22, 23],
            [33],
            [43],
            [5],
            [6],
            [12],
            [14],
            [15],
            [27],
            [28],
        ):
            assert bool(int(sum(a[i, cols])) & (1 << q)) == (
                j >= 0 and bool(int(sum(a[j, cols])) & (1 << ((q + 3) % 6)))
            )
        if j >= 0 and country[i] != country[j]:
            assert a[i, 43] & (1 << q)
for kind, expected in [("road", 5), ("rail", 4)]:
    assert (
        sum({country[i], country[j]} == {"W", "E"} for i, j in crossings[kind])
        == expected
    )
print(len(label), [n for n in label.values() if "(" in n])
print(
    "fields",
    [(c, int(np.count_nonzero(a[:, c]))) for c in range(48) if np.any(a[:, c])],
)
assert nx.is_connected(nx.Graph(list(pathsets["road"])))
assert nx.is_connected(nx.Graph(list(pathsets["rail"])))
assert set(crossings["road"].values()) == {
    "Wartha",
    "Hirschberg",
    "Worbis",
    "Eussenhausen",
    "Eisfeld",
    "Schirnding",
    "Waidhaus",
    "Schoenberg",
    "BoziDar",
}
assert set(crossings["rail"].values()) == {
    "Gerstungen",
    "Ellrich",
    "Probstzella",
    "Gutenfuerst",
    "Vojtanov",
    "Schirnding",
}
for kind in ("road", "rail"):
    assert all(
        len(cycle) >= 5 for cycle in nx.cycle_basis(nx.Graph(list(pathsets[kind])))
    )
# Ensure loop pruning has not turned a trunk link into a long detour.
for line in (D / "routes.txt").read_text(encoding="utf-8-sig").splitlines():
    if not line or line.startswith("#"):
        continue
    m, *pts = line.split()
    kind = {"R": "road", "M": "road", "T": "rail", "F": "river", "L": "river"}[m]
    g = nx.Graph([k for k, v in pathsets[kind].items() if m != "M" or v == "M"])
    route = [locate(n) for n in pts if not n.startswith("@")]
    for u, v in nx.utils.pairwise(route):
        if u != v:
            assert (
                nx.shortest_path_length(g, u, v) <= nx.shortest_path_length(G, u, v) + 1
            ), (line, u, v)
sources = json.loads((D.parent / 'sources.json').read_text('utf8'))
save_pair(gam, text, sources=sources, meta_name='Germany 1985')

records = []
for i, (x, y) in enumerate(keys):
    gates_here = ", ".join(
        sorted({n for v in crossings.values() for ij, n in v.items() if i in ij})
    )
    records.append(
        [
            x,
            y,
            country[i],
            zone[i],
            label.get(i, ""),
            a[i].tolist(),
            N[i],
            el[i],
            gates_here,
        ]
    )
html = (D.parent / "preview.html").read_text(encoding="utf-8-sig")
(OUT / (name + ".html")).write_text(
    html.replace("__DATA__", json.dumps(records, separators=(",", ":"))),
    encoding="utf8",
)
