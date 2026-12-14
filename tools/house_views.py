#!/usr/bin/env python3
"""One Street View view per home on a street: from the nearest point of the street's centre line, looking at
the house. Writes .downloads/ref/sv/houses/<street>.tsv (osm id, number, url) for a house-by-house look; what is
seen goes in docs/house_looks.json. Screenshots stay in .downloads (never committed).

    .venv/bin/python tools/house_views.py "Albert Road"
    .venv/bin/python tools/house_views.py "Church Street" shops   # every other building not yet seen -> <street>_shops.tsv
"""
import csv
import json
import math
import os
import sys

import numpy as np

from survey import to_ll

HOMES = {"house", "detached", "semidetached_house", "terrace", "bungalow", "residential", "yes", "cottage"}


def main(street, which="homes"):
    osm = json.load(open("build/osm.json"))
    segs = [np.array(ln["pts"]) for ln in osm["lines"]
            if ln["tags"].get("highway") and ln["tags"].get("name") == street]
    pts = np.concatenate([np.linspace(s[i], s[i + 1], max(2, int(np.hypot(*(s[i + 1] - s[i]))) + 1))
                          for s in segs for i in range(len(s) - 1)])
    areas = {a["id"]: a for a in osm["areas"]}
    nums = {b["id"]: b["tags"].get("addr:housenumber") for b in json.load(open("build/buildings.json")) if b}
    seen = json.load(open("docs/house_looks.json"))
    rows = [r for r in csv.DictReader(open("docs/buildings.csv")) if r["street"] == street and r["osm"] in areas
            and (r["kind"] in HOMES and float(r["footprint_m2"]) >= 35 if which == "homes" else
                 r["kind"] not in ("garage", "garages", "shed", "roof", "hut") and float(r["footprint_m2"]) >= 20
                 and seen.get(r["osm"], {}).get("seen") != "street_view")]
    out = []
    for r in rows:
        c = np.array(areas[r["osm"]]["rings"][0])[:-1].mean(0)
        cam = pts[np.argmin(np.hypot(*(pts - c).T))]
        lon, lat = to_ll.transform(*cam)
        hd = math.degrees(math.atan2(c[0] - cam[0], c[1] - cam[1])) % 360
        dist = float(np.hypot(*(c - cam)))
        out.append((r["osm"], nums.get(r["osm"]) or "", f"{dist:.0f}",
                    f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat:.6f},{lon:.6f}"
                    f"&heading={hd:.0f}&pitch=8&fov=80"))
    out.sort(key=lambda o: (int("".join(ch for ch in o[1] if ch.isdigit()) or 9999), o[0]))
    os.makedirs(".downloads/ref/sv/houses", exist_ok=True)
    fn = f".downloads/ref/sv/houses/{street.replace(' ', '_')}{'_shops' if which == 'shops' else ''}.tsv"
    with open(fn, "w") as f:
        f.write("osm\tnumber\tmetres\turl\n")
        for o in out:
            f.write("\t".join(o) + "\n")
    print(fn, len(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
