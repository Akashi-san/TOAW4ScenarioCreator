from math import sqrt
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
D = Path(__file__).resolve().parent / "data"
OUT = ROOT / "out" / "Germany-1985"
W, H = 23, 19
XY = Transformer.from_crs(
    4326, "+proj=aeqd +lat_0=50.62 +lon_0=11.05 +ellps=WGS84 +units=km", always_xy=True
)
keys = [(x, y) for x in range(W) for y in range(H)]
I = range(len(keys))
P = np.array(
    [((x - 11) * 15 * sqrt(3) / 2, (8.75 - y + 0.5 * (x % 2)) * 15) for x, y in keys]
)
tree = cKDTree(P)


def nb(x, y):
    t = y - x % 2
    return [
        i * H + j if 0 <= i < W and 0 <= j < H else -1
        for i, j in [
            (x, y - 1),
            (x + 1, t),
            (x + 1, t + 1),
            (x, y + 1),
            (x - 1, t + 1),
            (x - 1, t),
        ]
    ]


N = [nb(*p) for p in keys]


def edge(i, j):
    return (min(i, j), max(i, j))
