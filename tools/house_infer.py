#!/usr/bin/env python3
"""Homes Street View couldn't show (blurred, behind hedges, views that never loaded, private roads) take, feature by feature, what
most of their nearest seen neighbours have: first from the same street, else any seen home close by.

    house_infer.py    -> docs/house_looks.json (walls, upper, tudor, quoins, roof_seen; seen = inferred)

Reruns are safe: inferred looks are recomputed, Street View looks are never touched.
"""
import collections
import csv
import glob
import json

import numpy as np

DIR = ".downloads/ref/sv/houses"
LOOKS = "docs/house_looks.json"
KEYS = ("walls", "upper", "tudor", "quoins", "roof_seen")
# the Emmer Green Drive estate already has the developer's look in docs/street_survey.csv
SKIP = {"The_Fairway", "James_Braid_Drive", "Jono_View", "Michael_King_Way", "Putting_Green", "Saunders_Drive"}
K, NEAR = 4, 120  # neighbours voted, metres for a home on a street with none seen


def main():
    d = json.load(open(LOOKS))
    for e in d.values():
        if e.get("seen") == "inferred":
            for k in KEYS + ("seen",):
                e.pop(k, None)
    areas = {a["id"]: a for a in json.load(open("build/osm.json"))["areas"]}
    centre = lambda o: np.array(areas[o]["rings"][0])[:-1].mean(0)
    seen = [o for o, e in d.items() if e.get("seen") == "street_view" and o in areas]
    seen_xy = np.array([centre(o) for o in seen])
    street_of = {}
    for f in glob.glob(f"{DIR}/*.tsv"):
        if not f.endswith("_thumbs.tsv"):
            for r in csv.DictReader(open(f), delimiter="\t"):
                street_of.setdefault(r["osm"], f.split("/")[-1][:-4])
    n = collections.Counter()
    for o, st in street_of.items():
        if st in SKIP or d.get(o, {}).get("walls") or o not in areas:
            continue
        dist = np.hypot(*(seen_xy - centre(o)).T)
        same = [i for i in np.argsort(dist) if street_of.get(seen[i]) == st][:K]
        pick = same or [i for i in np.argsort(dist)[:K] if dist[i] < NEAR]
        if not pick:
            n["none near"] += 1
            continue
        # an average of the homes around it: each feature on its own goes with most of them, a tie with the nearest
        best = []
        for k in KEYS:
            vals = [d[seen[i]].get(k) for i in pick]
            best.append(max(vals, key=lambda v: (vals.count(v), -vals.index(v))))
        e = d.setdefault(o, {})
        # the roof colour read from the aerial photo is this home's own, so it beats a neighbour's
        e.update({k: v for k, v in zip(KEYS, best) if v is not None and not (k == "roof_seen" and e.get("roof"))},
                 seen="inferred")
        n["same street" if same else "close by"] += 1
    json.dump(dict(sorted(d.items())), open(LOOKS, "w"), indent=0)
    print(dict(n))


if __name__ == "__main__":
    main()
