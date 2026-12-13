"""Walk every shop in the built world: is there a doorway, is it clear on both sides, can you reach the floor?

    .venv/bin/python tools/shop_check.py world/Cavcraft        # reads build/shops.json, written by the build

Reads the saved blocks (not the builder's plan), so anything stamped over a doorway later shows up. Prints
one line per shop with a problem and a total; exits 1 if any shop can't be entered."""
import json
import os
import sys

import numpy as np

import anvil

PASS = {"air", "cave_air", "light"}


def passable(n):
    return n in PASS or n.endswith(("_door", "_carpet", "_wall_sign", "_pressure_plate")) or n == "lever"


def main(world):
    chunks = {}

    def name(x, y, z):
        key = (x // 16, z // 16)
        if key not in chunks:
            ch = anvil.read_chunk(os.path.join(world, "region", f"r.{key[0] // 32}.{key[1] // 32}.mca"),
                                  key[0] % 32, key[1] % 32)
            secs = {}
            for s in (ch or {}).get("sections", []):
                p = s["block_states"]["palette"]
                idx = np.zeros(4096, int) if len(p) == 1 else anvil.unpack(s["block_states"]["data"],
                                                                             max(4, (len(p) - 1).bit_length()))
                secs[s["Y"]] = np.array([e["Name"][10:] for e in p], object)[idx].reshape(16, 16, 16)
            chunks[key] = secs
        sec = chunks[key].get(y // 16)
        return "air" if sec is None else sec[y % 16, z % 16, x % 16]

    def clear(x, z, fl):
        return passable(name(x, fl + 1, z)) and passable(name(x, fl + 2, z))
    shops = json.load(open("build/shops.json"))
    bad = no_entry = 0
    for s in shops:
        label = f"{s['name'] or '(no name)'} [{s['cat']}] at {s['at'][0]},{s['at'][1]}"
        if not s["doors"]:
            print("NO DOOR      ", label)
            no_entry += 1
            continue
        fl, cells = s["fl"], {tuple(c) for c in s["cells"]}
        problems, starts = [], []
        for x, z, dx, dz in s["doors"]:
            if not name(x, fl + 1, z).endswith("_door"):
                problems.append(f"door at {x},{z} is {name(x, fl + 1, z)}")
            elif not (clear(x + dx, z + dz, fl) or (name(x + dx, fl + 1, z + dz).endswith("_stairs")   # a doorstep
                      and clear(x + dx, z + dz, fl + 1))):                                      # up the hill
                problems.append(f"blocked outside the door at {x},{z} by {name(x + dx, fl + 1, z + dz)}")
            elif name(x + dx, fl, z + dz) in PASS and name(x + dx, fl - 1, z + dz) in PASS:
                problems.append(f"a drop outside the door at {x},{z}")
            elif not clear(x - dx, z - dz, fl):
                problems.append(f"blocked inside the door at {x},{z} by {name(x - dx, fl + 1, z - dz)}")
            else:
                starts.append((x - dx, z - dz))
        free = {c for c in cells if clear(c[0], c[1], fl)}
        seen, todo = set(starts) & free, [c for c in starts if c in free]
        while todo:
            x, z = todo.pop()
            for n in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if n in free and n not in seen:
                    seen.add(n)
                    todo.append(n)
        if not starts:
            no_entry += 1
        elif len(seen) < 0.9 * len(free):
            problems.append(f"only {len(seen)} of {len(free)} floor cells can be reached")
        if len(free) < 6:
            problems.append(f"almost no floor ({len(free)} cells of {len(cells)})")
        if problems:
            bad += 1
            print("PROBLEM      " if starts else "CAN'T ENTER  ", label, "|", "; ".join(problems))
    print(f"shops: {len(shops)} checked, {len(shops) - bad - sum(1 for s in shops if not s['doors'])} fine, "
          f"{bad} with a problem, {no_entry} that can't be entered")
    return 1 if no_entry else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
