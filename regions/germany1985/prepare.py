"""Optional offline reduction of cached terrain and boundary data. See the region notes."""

import json
from collections import Counter
from math import cos, pi, sin, sqrt

import numpy as np
import shapely as sh
from grid import ROOT, XY, D, H, I, P, W, keys
from PIL import Image
from scipy.ndimage import map_coordinates
from shapely.geometry import shape

cache = ROOT / "out"
dem = np.zeros((1024, 1024))
for x0 in range(134, 138):
    for y0 in range(84, 88):
        if not (cache / f"terrain-{x0}-{y0}.png").is_file():
            raise FileNotFoundError((x0, y0))
for f in cache.glob("terrain-*.png"):
    _, x, y = f.stem.split("-")
    x, y = (int(x) - 134) * 256, (int(y) - 84) * 256
    if not (0 <= x < 4 and 0 <= y < 4):
        continue
    im = np.array(Image.open(f), float)
    dem[y : y + 256, x : x + 256] = (
        im[:, :, 0] * 256 + im[:, :, 1] + im[:, :, 2] / 256 - 32768
    )
u, v = np.mgrid[-8.6:8.61:0.5, -7.5:7.51:0.5]
s = np.abs(u) * sqrt(3) + np.abs(v) <= 15
lon, lat = XY.transform(P[:, 0, None] + u[s], P[:, 1, None] + v[s], direction="INVERSE")
xx = ((lon + 180) * 256 / 360 - 134) * 256 - 0.5
yy = ((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) * 128 - 84) * 256 - 0.5
print(xx.min(), xx.max(), yy.min(), yy.max())
assert min(xx.min(), yy.min()) >= 0 and max(xx.max(), yy.max()) <= 1023
heights = map_coordinates(dem, [yy, xx], order=1)
polys = sh.polygons(
    P[:, None, :]
    + 15 / sqrt(3) * np.array([(cos(d * pi / 3), sin(d * pi / 3)) for d in range(6)])
)
regions = {}
for f in json.loads((cache / "laender.json").read_text(encoding="utf8"))["features"]:
    geom = sh.transform(shape(f["geometry"]), XY.transform, interleaved=False).buffer(0)
    regions[f["properties"]["id"][3:]] = sh.area(sh.intersection(polys, geom))
regions["CZ"] = sh.area(polys) - sum(regions.values())
best = [max(regions, key=lambda n: regions[n][i]) for i in I]
print(Counter(best))
with open(D / "base.tsv", "w", encoding="utf8") as f:
    print("x y area elevation relief".replace(" ", "\t"), file=f)
    for i, (x, y) in enumerate(keys):
        print(
            x,
            y,
            best[i],
            round(np.mean(heights[i])),
            round(np.percentile(heights[i], 98) - np.percentile(heights[i], 2)),
            sep="\t",
            file=f,
        )
for y in range(H):
    print(y, " ".join(best[x * H + y] for x in range(W)))
