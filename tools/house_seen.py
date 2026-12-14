#!/usr/bin/env python3
"""Street-by-street house looks from Street View, after house_views.py has listed a street's homes.

    house_seen.py thumbs <Street_Name> panos.json   # panos.json: {"lat,lon|heading": "lat lon panoid" or "none"}
        -> .downloads/ref/sv/houses/<Street>_thumbs.tsv: the pano each house is seen from and the yaw to face it
    house_seen.py merge <Street_Name>                # reads .downloads/ref/sv/houses/<Street>_seen.txt
        -> docs/house_looks.json (walls, upper, tudor, quoins, roof_seen; seen = street_view)

seen.txt lines: number walls upper tudor quoins roof [fascia=<colour>_concrete], "-" for none or unseen; the number is the gallery label: the
house number, or "number/" plus the end of the osm id where a number repeats or is missing. Images stay in .downloads, never committed.
"""
import csv
import json
import math
import sys

import numpy as np

from survey import to_ll

DIR = ".downloads/ref/sv/houses"
LOOKS = "docs/house_looks.json"


def thumbs(street, panos_fn):
    panos = json.load(open(panos_fn))
    areas = {a["id"]: a for a in json.load(open("build/osm.json"))["areas"]}
    out = open(f"{DIR}/{street}_thumbs.tsv", "w")
    out.write("osm\tnumber\tmetres\tpano\tyaw\n")
    n = 0
    for r in csv.DictReader(open(f"{DIR}/{street}.tsv"), delimiter="\t"):
        u = r["url"]
        p = panos.get(u.split("viewpoint=")[1].split("&")[0] + "|" + u.split("heading=")[1].split("&")[0], "none")
        if p == "none":
            continue
        lat, lon, pid = p.split()
        c = np.array(areas[r["osm"]]["rings"][0])[:-1].mean(0)
        x, y = to_ll.transform(float(lon), float(lat), direction="INVERSE")
        yaw = math.degrees(math.atan2(c[0] - x, c[1] - y)) % 360
        out.write(f"{r['osm']}\t{r['number']}\t{math.hypot(c[0] - x, c[1] - y):.0f}\t{pid}\t{yaw:.0f}\n")
        n += 1
    print(street, n, "views")


def merge(street):
    rows = list(csv.DictReader(open(f"{DIR}/{street}.tsv"), delimiter="\t"))
    num2osm = {r["number"]: r["osm"] for r in rows if r["number"] and sum(q["number"] == r["number"] for q in rows) == 1}
    d = json.load(open(LOOKS))
    n = 0
    for ln in open(f"{DIR}/{street}_seen.txt"):
        if ln.startswith("#") or not ln.strip():
            continue
        fascia = ln.split("fascia=")[1].split()[0] if "fascia=" in ln else None   # a shop's fascia colour
        ln = ln.split("fascia=")[0]
        num, walls, upper, tudor, quoins, roof = ln.rsplit(None, 5)  # labels like "185 & 187" hold spaces
        o = num2osm.get(num) or next(r["osm"] for r in rows if r["osm"].endswith(num.split("/")[-1]))
        e = d.setdefault(o, {})
        for k in ("walls", "upper", "tudor", "quoins", "roof_seen", "fascia"):
            e.pop(k, None)
        e.update(walls=walls, seen="street_view")
        if upper != "-":
            e["upper"] = upper
        if tudor != "-":
            e["tudor"] = True
        if quoins != "-":
            e["quoins"] = quoins
        if roof != "-":
            e["roof_seen"] = roof
        if fascia:
            e["fascia"] = fascia
        n += 1
    json.dump(dict(sorted(d.items())), open(LOOKS, "w"), indent=0)
    print(street, n, "homes merged")


if __name__ == "__main__":
    {"thumbs": thumbs, "merge": merge}[sys.argv[1]](*sys.argv[2:])
