"""Find dodgy glass in the built world: panes, iron bars, walls and fences whose arms don't match what is
next to them.

    .venv/bin/python tools/glass_check.py world/Cavcraft [out.json]

The builder writes the arms itself (the game only fixes them when a neighbour changes), so a mistake stays.
Three kinds, per block:
  post     no arms at all beside another of the same block: a row of thin sticks instead of a sheet
  dangling a bent, T or cross-shaped piece with an arm pointing at air, a door, a fence...: glass sticking
           out into nothing (the open ends of a straight piece are fine)
  gap      no arm towards the same block next to it: a slit in the glass
A bar, wall or fence standing alone with no arms is a pole, which the game draws the same way; those are only
counted. So is a wall or fence post beside another when the builder wrote its arms out as none (a headstone, a
table leg, a bollard): only one left with no arms given at all counts. A glass pane with no arms always counts.
Prints totals per block and the worst 40 places (32-block squares) with one example each; exits 1 if any."""
import collections
import glob
import json
import os
import struct
import sys
import zlib

import numpy as np

import anvil

Y0, Y1 = -16, 208                       # Caversham sits between about 30 and 130
NO = {"air", "cave_air", "water", "light", "lever", "ladder", "vine", "snow", "rail", "lantern", "torch",
      "wall_torch", "chain", "iron_chain", "lightning_rod", "flower_pot", "lily_pad", "sugar_cane", "end_rod",
      "short_grass", "tall_grass", "fern", "large_fern", "bell", "barrier", "scaffolding", "cobweb", "campfire"}
NO_END = ("_door", "_fence", "_fence_gate", "_sign", "_carpet", "_button", "_pressure_plate", "_leaves", "_banner",
          "_sapling", "_bed", "_candle", "_head", "_skull", "_torch", "_rail", "_tulip", "_bush", "_lantern")
MAYBE_END = ("_stairs", "_slab", "_trapdoor", "chest", "anvil", "cauldron", "hopper", "_shulker_box", "lectern",
             "composter", "grindstone", "stonecutter", "farmland", "dirt_path", "_cake", "cake", "piston", "_bars",
             "barrel", "brewing_stand", "enchanting_table", "daylight_detector", "conduit", "dragon_egg")
FLOWERS = {"dandelion", "poppy", "blue_orchid", "allium", "azure_bluet", "oxeye_daisy", "cornflower",
           "lily_of_the_valley", "sunflower", "lilac", "rose_bush", "peony", "dead_bush", "seagrass", "kelp"}
KINDS = ("post", "dangling", "gap", "pole")
DIRS = (("north", 0, -1), ("south", 0, 1), ("east", 1, 0), ("west", -1, 0))


def kind(name):
    """1 pane or bars, 2 connects (full block, wall), 0 doesn't, 3 can't tell from the name."""
    if name.endswith(("_pane", "_wall", "_fence")) or name == "iron_bars":
        return 1
    if name in NO or name in FLOWERS or name.endswith(NO_END):
        return 0
    return 3 if name.endswith(MAYBE_END) else 2


def region_chunks(path):
    data = open(path, "rb").read()
    for i in range(1024):
        loc, = struct.unpack(">I", data[4 * i:4 * i + 4])
        if loc:
            off = (loc >> 8) * 4096
            n, = struct.unpack(">I", data[off:off + 4])
            yield i % 32, i // 32, anvil.read_nbt(zlib.decompress(data[off + 5:off + 4 + n]))


def main(world, out=None):
    pal, names, kinds, arms, bare = {}, [], [], [], []          # one palette for the whole world

    def pid(e):
        props = e.get("Properties", {})
        key = (e["Name"], tuple(sorted(props.items())))
        if key not in pal:
            pal[key] = len(names)
            names.append(e["Name"][10:])
            kinds.append(kind(names[-1]))
            arms.append([props.get(d, "none") not in ("false", "none") for d, _, _ in DIRS])   # walls: low/tall
            bare.append(not any(d in props for d, _, _ in DIRS))
        return pal[key]
    found = []                                         # (kind of fault, block, x, y, z)
    for path in sorted(glob.glob(os.path.join(world, "region", "r.*.mca"))):
        rx, rz = map(int, os.path.basename(path).split(".")[1:3])
        # shortcut: arms pointing across a region border (every 512 blocks) aren't checked; pad with the
        # neighbouring regions if a fault ever hides there
        vol = np.zeros((Y1 - Y0, 512, 512), np.uint16)
        air = pid({"Name": "minecraft:air"})
        vol[:] = air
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
        K, A = np.array(kinds, np.uint8), np.array(arms, bool)
        N = np.unique(names, return_inverse=True)[1]
        G = np.array([n.endswith("_pane") for n in names])
        F, B = np.array([n.endswith(("_wall", "_fence")) for n in names]), np.array(bare)
        ys, zs, xs = np.nonzero(K[vol] == 1)
        if not len(ys):
            continue
        a = A[vol[ys, zs, xs]]
        nk = np.full((len(ys), 4), 3, np.uint8)        # what is on each side
        for d, (_, dx, dz) in enumerate(DIRS):
            x2, z2 = xs + dx, zs + dz
            ok = (x2 >= 0) & (x2 < 512) & (z2 >= 0) & (z2 < 512)
            nk[ok, d] = K[vol[ys[ok], z2[ok], x2[ok]]]
            same = np.zeros(len(ys), bool)             # only the same block has to join: a bus stop pole
            same[ok] = N[vol[ys[ok], z2[ok], x2[ok]]] == N[vol[ys[ok], zs[ok], xs[ok]]]   # by its shelter is fine
            nk[(nk[:, d] == 1) & ~same, d] = 3
        straight = (a.sum(1) == 2) & ((a[:, 0] & a[:, 1]) | (a[:, 2] & a[:, 3]))
        loose = a & (nk == 0)
        fault = np.zeros(len(ys), int)                 # 1 post, 2 dangling, 3 gap, 4 pole
        fault[~straight & loose.any(1)] = 2
        fault[(~a & (nk == 1)).any(1)] = 3
        fault[~a.any(1)] = 4
        fault[~a.any(1) & (nk == 1).any(1)] = 1
        me = vol[ys, zs, xs]
        fault[(fault == 1) & F[me] & ~B[me]] = 4       # a wall or fence post written out arm by arm is meant
        fault[~a.any(1) & G[me]] = 1                   # a glass pane is never meant as a pole
        for i in np.nonzero(fault)[0]:
            found.append((KINDS[fault[i] - 1], names[vol[ys[i], zs[i], xs[i]]],
                          int(rx * 512 + xs[i]), int(ys[i] + Y0), int(rz * 512 + zs[i])))
    poles = sum(f[0] == "pole" for f in found)
    found = [f for f in found if f[0] != "pole"]
    totals = collections.Counter((f[0], f[1]) for f in found)
    for (k, b), n in sorted(totals.items(), key=lambda t: -t[1]):
        print(f"{n:7d}  {k:9s} {b}")
    places = collections.defaultdict(list)
    for f in found:
        places[(f[2] // 32, f[4] // 32)].append(f)
    print("\nworst places:")
    for (cx, cz), fs in sorted(places.items(), key=lambda t: -len(t[1]))[:40]:
        k = collections.Counter(f[0] + " " + f[1] for f in fs).most_common(2)
        print(f"{len(fs):6d}  x {cx * 32}-{cx * 32 + 31}, z {cz * 32}-{cz * 32 + 31}  e.g. {fs[0][2]} {fs[0][3]} {fs[0][4]}"
              f"  ({', '.join(f'{n} {t}' for t, n in k)})")
    print(f"\nglass: {len(found)} faults in {len(places)} places ({poles} lone poles not counted)")
    if out:
        json.dump(found, open(out, "w"))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
