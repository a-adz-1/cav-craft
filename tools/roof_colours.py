#!/usr/bin/env python3
"""Each home's roof colour from the aerial photo (Esri World Imagery, zoom 19, cached in .downloads/ref/aerial),
read inside its real outline, sorted into the builder's roof kinds (houses.ROOFS) and kept in
docs/house_looks.json under "roof" (the photo stays local; only the colour class and mean colour are kept).

    .venv/bin/python tools/roof_colours.py [street ...]     # default: every Caversham Heights street

The sunlit half of the roof is used (one pitch is usually in shadow), shrunk half a metre in from the outline
so gutters, walls and garden don't count."""
import csv
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from aerial import CACHE, Z, tile_xy
from survey import get, to_ll

LOOKS = "docs/house_looks.json"
HOMES = {"house", "detached", "semidetached_house", "terrace", "bungalow", "residential", "yes", "cottage",
         "retail", "commercial"}   # shops too: the high street is pitched roofs over shops


def tile(tx, ty, cache={}):
    if (tx, ty) not in cache:
        fn = f"{CACHE}/{Z}_{tx}_{ty}.jpg"
        if not os.path.exists(fn):
            data = get(f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{Z}/{ty}/{tx}")
            if not data:
                return None
            open(fn, "wb").write(data)
        cache[(tx, ty)] = np.asarray(Image.open(fn).convert("RGB"))
    return cache[(tx, ty)]


def patch(ring, pad=14):
    """The photo round an outline given as (easting, northing) points, and the outline in its pixels."""
    px = np.array([tile_xy(*to_ll.transform(e, n)[::-1]) for e, n in ring]) * 256      # global pixels
    x0, y0 = np.floor(px.min(0)).astype(int) - pad
    x1, y1 = np.ceil(px.max(0)).astype(int) + pad
    sheet = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    for ty in range(y0 // 256, (y1 - 1) // 256 + 1):
        for tx in range(x0 // 256, (x1 - 1) // 256 + 1):
            t = tile(tx, ty)
            if t is None:
                return None, None
            ax, ay = tx * 256, ty * 256
            sx0, sy0 = max(x0, ax), max(y0, ay)
            sx1, sy1 = min(x1, ax + 256), min(y1, ay + 256)
            sheet[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = t[sy0 - ay:sy1 - ay, sx0 - ax:sx1 - ax]
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in px], fill=1)
    mask = ndimage.binary_erosion(np.asarray(m).astype(bool), iterations=3)   # ~1 m in from the edge
    return sheet, mask


def shifted(sheet, mask, dx, dy):
    """Pixels under the outline moved dx, dy pixels (the photo and the map don't line up exactly)."""
    return sheet[np.roll(np.roll(mask, dy, 0), dx, 1)].astype(float)


def best_shift(patches, r=12):
    """The one shift for a whole street that makes its roofs most even in colour (a roof is one colour,
    a roof half over the garden isn't)."""
    best = None
    for dy in range(-r, r + 1, 2):
        for dx in range(-r, r + 1, 2):
            cost = sum(shifted(s, m, dx, dy).std(0).sum() for s, m in patches)
            if best is None or cost < best[0]:
                best = (cost, dx, dy)
    return best[1:]


def classify(rgb):
    """houses.ROOFS key for a mean roof colour, or None under trees. The photo is muted and a little
    yellow-green: tuned on 49 Albert Road roofs seen on Street View (clay vs grey right for 41), red over blue
    by 10 or more is tile."""
    r, g, b = (float(v) for v in rgb)
    v = (r + g + b) / 3
    if g - r >= 12 and g - b >= 12:
        return None                                                  # a tree over it
    if r - b >= 10:                                                  # clay or brown concrete tile
        if r - g >= 13:
            return "red_tile" if v >= 100 else "dark_tile"           # orange-red clay vs weathered dark clay
        return "brown_tile" if v >= 95 else "dark_tile"
    return "slate" if v < 95 else "grey_tile"                        # slate / dark concrete vs light concrete


def main(streets):
    looks = json.load(open(LOOKS)) if os.path.exists(LOOKS) else {}
    areas = {a["id"]: a for a in json.load(open("build/osm.json"))["areas"]}
    rows = [r for r in csv.DictReader(open("docs/buildings.csv")) if r["street"] in streets
            and r["kind"] in HOMES and float(r["footprint_m2"]) >= 35]
    tally = {}
    by_street = {}
    for r in rows:
        a = areas.get(r["osm"])
        if a:
            sheet, mask = patch(a["rings"][0])
            if sheet is not None and mask.sum() >= 12:
                by_street.setdefault(r["street"], []).append((r, sheet, mask))
    for street, items in by_street.items():
        dx, dy = best_shift([(s_, m) for _, s_, m in items])
        for r, sheet, mask in items:
            p = shifted(sheet, mask, dx, dy)
            lum = p.mean(1)
            rgb = np.median(p[lum >= np.median(lum)], 0)    # the sunlit pitch
            k = classify(rgb)
            look = looks.setdefault(r["osm"], {})
            look.update(roof_rgb=[int(v) for v in rgb], roof_shift=[dx, dy])
            if k:
                look["roof"] = k
            else:
                look.pop("roof", None)
            tally.setdefault(street, {}).setdefault(k or "tree", 0)
            tally[street][k or "tree"] += 1
    json.dump(dict(sorted(looks.items())), open(LOOKS, "w"), indent=0)
    for s in sorted(tally):
        n = sum(tally[s].values())
        print(f"{s:28s} {n:4d}  " + "  ".join(f"{k} {v / n:.0%}" for k, v in sorted(tally[s].items(), key=lambda kv: -kv[1])))
    print("homes:", sum(sum(t.values()) for t in tally.values()))


if __name__ == "__main__":
    main(sys.argv[1:] or list(json.load(open("docs/heights_survey.json"))))
