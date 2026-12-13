"""Step through every door in the built world: is there something to stand on at the door's own floor level
on both sides?

    .venv/bin/python tools/door_check.py world/Cavcraft

For each door (lower half) it looks at the cell in front and behind. A side is "level" if you stand at the
door's floor height there (a full block or a top/upper slab or stairs below your feet), "step" if the ground is
one block lower with nothing to step on (you can drop out but have to jump back in), "drop" if it is two or more
lower (you can't get back in) and "blocked" if a solid block fills the doorway's outside. A bottom slab or
bottom stairs, in the doorway or just below its floor, counts as a step you can walk up. Prints totals and the first examples; exits 1 if any door is
blocked or has a drop."""
import collections
import glob
import os
import sys

import numpy as np

import anvil
from glass_check import region_chunks
from shop_check import passable

Y0, Y1 = -16, 208
FACING = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}


def main(world):
    pal, names, props = {}, [], []

    def pid(e):
        key = (e["Name"], tuple(sorted(e.get("Properties", {}).items())))
        if key not in pal:
            pal[key] = len(names)
            names.append(e["Name"][10:])
            props.append(dict(key[1]))
        return pal[key]
    tally, worst = collections.Counter(), collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(world, "region", "r.*.mca"))):
        rx, rz = map(int, os.path.basename(path).split(".")[1:3])
        vol = np.zeros((Y1 - Y0, 512, 512), np.uint16)
        vol[:] = pid({"Name": "minecraft:air"})
        for lx, lz, ch in region_chunks(path):
            for s in ch.get("sections", []):
                y = s["Y"] * 16 - Y0
                if "block_states" not in s or not 0 <= y < Y1 - Y0:
                    continue
                p = s["block_states"]["palette"]
                ids = np.array([pid(e) for e in p], np.uint16)
                idx = np.zeros(4096, int) if len(p) == 1 else anvil.unpack(s["block_states"]["data"],
                                                                             max(4, (len(p) - 1).bit_length()))
                vol[y:y + 16, lz * 16:lz * 16 + 16, lx * 16:lx * 16 + 16] = ids[idx].reshape(16, 16, 16)
        door = np.array([n.endswith("_door") and props[i].get("half") == "lower" for i, n in enumerate(names)])
        walk = np.array([passable(n) or n.endswith(("_sign", "grass", "fern", "_carpet", "torch", "flower_pot"))
                         or n in ("snow", "dandelion", "poppy", "vine") for n in names])
        # what you can stand on: anything solid, but a bottom slab only gives half a block
        low = np.array([(n.endswith("_slab") and props[i].get("type") == "bottom")
                        or (n.endswith("_stairs") and props[i].get("half") == "bottom") for i, n in enumerate(names)])
        ys, zs, xs = np.nonzero(door[vol])
        for y, z, x in zip(ys, zs, xs):
            dx, dz = FACING[props[vol[y, z, x]]["facing"]]
            sides = []
            for sg in (1, -1):
                X, Z = x + sg * dx, z + sg * dz
                if not (0 <= X < 512 and 0 <= Z < 512 and 3 <= y):
                    continue
                feet, under = vol[y, Z, X], vol[y - 1, Z, X]
                if not walk[feet] and not low[feet]:
                    sides.append("blocked")
                elif low[feet] or not walk[under]:
                    sides.append("level")
                elif low[under] or not walk[vol[y - 2, Z, X]]:
                    sides.append("step")
                else:
                    sides.append("drop")
            k = max(sides, key=["level", "step", "drop", "blocked"].index) if sides else "level"
            tally[k] += 1
            if k != "level" and len(worst[k]) < 60:
                worst[k].append((int(rx * 512 + x), int(y + Y0), int(rz * 512 + z)))
    for k in ("level", "step", "drop", "blocked"):
        print(f"{k:8s} {tally[k]:6d}  e.g. {worst[k][:4]}")
    if os.environ.get("DOORS_ALL"):                 # every blocked/drop door, for fixing
        for k in ("drop", "blocked"):
            for w in worst[k]:
                print(k, *w)
    print(f"doors: {sum(tally.values())}, {tally['drop'] + tally['blocked']} that can't be walked through both ways")
    return 1 if tally["drop"] or tally["blocked"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
