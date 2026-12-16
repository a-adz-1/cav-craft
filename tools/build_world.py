#!/usr/bin/env python3
"""Builds the Cavcraft Java world from build/layers.npz (+ lidar, buildings, features).

    .venv/bin/python tools/build_world.py world/Cavcraft

Minecraft x = easting - E0, z = N1 - northing, y = metres above Ordnance Datum.
"""
import json
import multiprocessing as mp
import os
import shutil
import sys
import time
import zlib

import numpy as np

import anvil
from box import E0, N1
from surfaces import SURFACE
import glass_check

Y_MIN, Y_MAX = -64, 256
H = Y_MAX - Y_MIN


class Palette:
    def __init__(self):
        self.entries, self.index = [], {}
        self("air")

    def __call__(self, name, **props):
        key = ("minecraft:" + name, tuple(sorted((k, str(v).lower()) for k, v in props.items())) or None)
        if key not in self.index:
            self.index[key] = len(self.entries)
            self.entries.append(key)
        return self.index[key]


P = Palette()
AIR, BEDROCK, STONE, DIRT, GRASS = P("air"), P("bedrock"), P("stone"), P("dirt"), P("grass_block")
WATER, GRAVEL, SAND, GLASS = P("water", level=0), P("gravel"), P("sand"), P("glass")

TOP = {  # surface class -> top block
    "void": AIR, "grass": GRASS, "water": GRAVEL, "road": P("gray_concrete"), "minor_road": P("gray_concrete"),
    "footway": P("polished_andesite"), "path": P("dirt_path"), "track": P("coarse_dirt"), "parking": P("stone"),
    "paved": P("smooth_stone"), "sand": SAND, "farmland": P("farmland", moisture=7),
    "allotment": P("farmland", moisture=7), "sports": GRASS, "tennis": P("green_terracotta"), "woodland": GRASS,
    "scrub": GRASS, "cemetery": GRASS, "railway": GRAVEL, "rock": STONE, "wetland": P("mud"), "bridge": STONE,
}
ROAD_IDX = [SURFACE.index(n) for n in ("road", "minor_road", "footway")]
ROAD_SLAB = P("deepslate_tile_slab", type="bottom")   # no concrete slab exists; the nearest colour to the tarmac
FOOT_SLAB = P("polished_andesite_slab", type="bottom")
STONE_SLAB = P("smooth_stone_slab", type="bottom")       # kerb on paved (town centre) pavements
SUB = {"sand": SAND, "water": DIRT, "railway": GRAVEL, "rock": STONE}
TOP_LUT = np.array([TOP[n] for n in SURFACE], np.int32)
DRIVE_LUT = np.array([TOP["track"], GRAVEL, P("gray_concrete"), P("mud_bricks")], np.int32)
SUB_LUT = np.array([SUB.get(n, DIRT) for n in SURFACE], np.int32)

PLANTS = {
    "grass": [(0.08, P("short_grass")), (0.004, P("dandelion")), (0.004, P("poppy"))],
    "woodland": [(0.15, P("fern")), (0.05, P("short_grass"))],
    "scrub": [(0.25, P("sweet_berry_bush", age=3)), (0.1, P("short_grass"))],
    "cemetery": [(0.02, P("cobblestone_wall", up="true", north="none", south="none", east="none", west="none"))],   # headstones
    "farmland": [(1.0, P("wheat", age=7))],
    "allotment": [(0.5, P("carrots", age=7)), (0.5, P("potatoes", age=7))],
    "wetland": [(0.3, P("short_grass"))],
}

G = {}   # globals shared with forked workers
ENTITY_BLOCKS = {"minecraft:sign": {"minecraft:oak_sign", "minecraft:dark_oak_wall_sign", "minecraft:oak_wall_sign",
                                   "minecraft:spruce_wall_sign", "minecraft:birch_wall_sign"},
                 "minecraft:command_block": {"minecraft:command_block"}, "minecraft:chest": {"minecraft:chest"}}


def make_chunk(cx, cz):
    x0, z0 = cx * 16, cz * 16
    sl = np.s_[z0:z0 + 16, x0:x0 + 16]
    mask = G["mask"][sl]
    if mask.shape != (16, 16) or not mask.any():
        if mask.size == 0 or not mask.any():
            return None
        pad = ((0, 16 - mask.shape[0]), (0, 16 - mask.shape[1]))
    else:
        pad = None

    def get(name, fill=0):
        a = G[name][sl]
        return np.pad(a, pad, constant_values=fill) if pad else a

    mask = get("mask", False)
    g = get("ground").astype(np.int32)
    w = get("water", -999).astype(np.int32)
    s = get("surface").astype(np.int32)
    Y = np.arange(Y_MIN, Y_MAX, dtype=np.int32)[:, None, None]

    b = np.zeros((H, 16, 16), np.int32)
    b[(Y < g - 3)] = STONE
    sub = (Y >= g - 3) & (Y < g)
    b[:] = np.where(sub, SUB_LUT[s][None], b)
    b[:] = np.where(Y == g, TOP_LUT[s][None], b)
    if "drive" in G:                                       # front drives: gravel, tarmac or block paving
        b[:] = np.where((Y == g) & (s == SURFACE.index("track")), DRIVE_LUT[get("drive")][None], b)
    # road steps: a half slab on each road cell that sits a block below a road neighbour makes a ramp
    # (worked out for the whole world in ramp_cells, so steps across chunk borders get one too)
    zz, xx = np.nonzero(get("ramp", False))
    yy = g[zz, xx] + 1 - Y_MIN
    ok = (yy >= 0) & (yy < H)
    slab = np.where(s[zz, xx] == SURFACE.index("footway"), FOOT_SLAB, ROAD_SLAB)
    b[yy[ok], zz[ok], xx[ok]] = slab[ok]
    b[(Y > g) & (Y <= w)] = WATER
    if "sandy_bed" in G:
        b[:] = np.where(get("sandy_bed", False)[None] & (Y == g), SAND, b)
    b[0] = BEDROCK

    # plants on top of open ground
    rng = np.random.default_rng((cx * 73856093) ^ (cz * 19349663) & 0xffffffff)
    r = rng.random((16, 16))
    top = np.zeros((16, 16), np.int32)
    for cls, plants in PLANTS.items():
        acc = 0.0
        here = s == SURFACE.index(cls)
        for p, block in plants:
            top[here & (r >= acc) & (r < acc + p)] = block
            acc += p
    top[w > -999] = 0
    zz, xx = np.nonzero(top)
    yy = g[zz, xx] + 1 - Y_MIN
    ok = (yy >= 0) & (yy < H)
    b[yy[ok], zz[ok], xx[ok]] = top[zz[ok], xx[ok]]

    for stamp in G.get("stamps", []):
        stamp(b, x0, z0, g, w, s, Y)
    # a half-step a stamp cleared to air (a doorstep's headroom over the pavement) goes back
    zz, xx = np.nonzero(get("ramp", False))
    yy = g[zz, xx] + 1 - Y_MIN
    ok = (yy >= 0) & (yy < H)
    zz, xx, yy = zz[ok], xx[ok], yy[ok]
    gone = b[yy, zz, xx] == AIR
    b[yy[gone], zz[gone], xx[gone]] = np.where(s[zz[gone], xx[gone]] == SURFACE.index("footway"), FOOT_SLAB, ROAD_SLAB)

    # kerbs: the pavement's road edge stands half a block proud (a slab on top). Done after the stamps so anything
    # already on the pavement, and the tactile paving at crossings, stays as it is: those are the dropped kerbs.
    # A ramp slab under a kerb becomes a full block, so a sloping pavement still climbs half a block at a time.
    zz, xx = np.nonzero(get("kerb", False))
    yy = g[zz, xx] - Y_MIN
    ok = (yy >= 0) & (yy + 1 < H)
    zz, xx, yy = zz[ok], xx[ok], yy[ok]
    top = b[yy, zz, xx]
    paved = (top == TOP["footway"]) | (top == TOP["paved"])
    above = b[yy + 1, zz, xx]
    b[yy + 1, zz, xx] = np.where(paved & (above == AIR), np.where(top == TOP["paved"], STONE_SLAB, FOOT_SLAB),
                                 np.where(paved & (above == FOOT_SLAB), top, above))

    open_doors(b, x0, z0)
    trim_arms(b)

    # where the world is cut off, water stops at glass so it can't pour out
    m = mask
    edge_cells = np.zeros_like(m)
    full = G["mask"]
    for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        zi = np.clip(np.arange(z0, z0 + 16) + dz, 0, full.shape[0] - 1)
        xi = np.clip(np.arange(x0, x0 + 16) + dx, 0, full.shape[1] - 1)
        nb = full[zi][:, xi]
        if pad:
            nb = np.pad(nb[:16 - pad[0][1], :16 - pad[1][1]], pad, constant_values=False)
        edge_cells |= m & ~nb
    b[:] = np.where(edge_cells[None] & (b == WATER), GLASS, b)
    b[:, ~m] = AIR
    return b


_DOOR_CH = {}   # chunk -> doorstep cells (x, floor, z) in it
_BOUNDARY = {}  # palette id -> True for garden walls, fences, gates, railings, hedges and plants


def open_doors(b, x0, z0):
    """Last but one in a chunk: the cell in front of every door is cleared of garden walls, fences, railings,
    hedges and plants, whichever stamp put them there. Anything else (a house, a bay) is left for door_check."""
    if not _DOOR_CH:
        for d in G.get("doorsteps", ()):
            _DOOR_CH.setdefault((d[0] // 16, d[2] // 16), []).append(d)
        _DOOR_CH[None] = []
    for i in range(len(P.entries)):
        if i not in _BOUNDARY:
            n = P.entries[i][0][10:]
            _BOUNDARY[i] = (n.endswith(("_wall", "_fence", "_fence_gate", "_leaves", "_bush", "_sapling", "_tulip"))
                            or n in ("iron_bars", "short_grass", "tall_grass", "fern", "large_fern", "sugar_cane",
                                     "sweet_berry_bush", "potatoes", "carrots", "wheat", "beetroots")
                            or n in glass_check.FLOWERS)
    for x, fl, z in _DOOR_CH.get((x0 // 16, z0 // 16), ()):
        for y in (fl + 1, fl + 2):
            yy = y - Y_MIN
            if 0 <= yy < H and _BOUNDARY.get(int(b[yy, z - z0, x - x0])):
                b[yy, z - z0, x - x0] = AIR


ARMS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
_ARMED = {}     # palette id -> (name, props) for walls, fences, panes and bars; None for everything else
_OPEN = {}      # palette id -> True if nothing joins to it (air, doors, plants...); fence gates do join


def trim_arms(b):
    """Last thing in a chunk: a bent, T or cross-shaped wall, fence or pane loses any arm pointing at something
    that doesn't join (air, a door, a plant), whichever stamp put it there or cut its neighbour away. Straight
    pieces and arms over the chunk edge stay."""
    for i in range(len(P.entries)):
        if i not in _ARMED:
            name, pr = P.entries[i]
            n = name[10:]
            pr = dict(pr or ())
            _ARMED[i] = (n, pr) if glass_check.kind(n) == 1 and set(pr) & set(ARMS) else None
            _OPEN[i] = glass_check.kind(n) == 0 and not n.endswith("_fence_gate")
    ids = np.array([k for k, v in _ARMED.items() if v])
    if not len(ids):
        return
    for y, z, x in zip(*np.nonzero(np.isin(b, ids))):
        n, pr = _ARMED[int(b[y, z, x])]
        wall = n.endswith("_wall")
        arms = {d: pr.get(d, "none" if wall else "false") not in ("none", "false") for d in ARMS}
        if arms["north"] == arms["south"] != arms["east"] == arms["west"]:
            continue                                # a straight piece: open ends are fine, a lone sheet stays a sheet
        new = dict(arms)
        for d, (dx, dz) in ARMS.items():
            X, Z = x + dx, z + dz
            if arms[d] and 0 <= X < 16 and 0 <= Z < 16 and _OPEN.get(int(b[y, Z, X])):
                new[d] = False
        if new == arms or not (any(new.values()) or wall or n.endswith("_fence")):
            continue                                # (a pane needs an arm; a wall or fence post can stand alone)
        if wall:
            straight = new["north"] == new["south"] != new["east"] == new["west"]
            pr = {**pr, "up": str(not straight or not any(new.values())).lower(),
                  **{d: (pr[d] if v else "none") for d, v in new.items()}}
        else:
            pr = {**pr, **{d: str(v).lower() for d, v in new.items()}}
        b[y, z, x] = P(n, **pr)


def ramp_cells(ground, surface):
    """Road cells (road, minor road, pavement) with a road neighbour exactly one block higher."""
    g = ground.astype(np.int32)
    rd = np.isin(surface, ROAD_IDX)
    up = np.zeros_like(rd)
    for a, b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:, 1:], np.s_[:, :-1]),
                 (np.s_[:-1, :], np.s_[1:, :]), (np.s_[1:, :], np.s_[:-1, :])):
        up[a] |= rd[a] & rd[b] & (g[b] == g[a] + 1)
    return up


def build_region(args):
    rx, rz, out = args
    chunks = {}
    for lz in range(32):
        for lx in range(32):
            cx, cz = rx * 32 + lx, rz * 32 + lz
            if cx < 0 or cz < 0:
                continue
            blk = make_chunk(cx, cz)
            if blk is not None:
                # drop block entities whose block was overwritten by a later stamp (e.g. a neighbour's fascia)
                ents = G.get("block_entities", {}).get((cx, cz), [])
                keep = []
                for e in ents:
                    want = ENTITY_BLOCKS.get(e["id"])
                    if want is None or P.entries[blk[e["y"] - Y_MIN, e["z"] - cz * 16, e["x"] - cx * 16]][0] in want:
                        keep.append(e)
                if len(keep) != len(ents):
                    G["block_entities"][(cx, cz)] = keep
                chunks[(lx, lz)] = anvil.chunk_nbt(cx, cz, blk, P.entries, Y_MIN, G.get("block_entities", {}).get((cx, cz), []),
                                                 G.get("block_ticks", {}).get((cx, cz), []))
    if chunks:
        anvil.write_region(os.path.join(out, "region", f"r.{rx}.{rz}.mca"), chunks)
    ents = {(cx - rx * 32, cz - rz * 32): {"DataVersion": anvil.DATA_VERSION, "Position": anvil.int_array([cx, cz]),
                                           "Entities": e}
            for (cx, cz), e in G.get("entities", {}).items() if cx // 32 == rx and cz // 32 == rz}
    if ents:
        anvil.write_region(os.path.join(out, "entities", f"r.{rx}.{rz}.mca"), ents)
    return len(chunks)


def main():
    out = sys.argv[1]
    t0 = time.time()
    layers = dict(np.load("build/layers.npz"))
    lidar = np.load("build/lidar.npz")
    buildings = json.load(open("build/buildings.json"))
    G.update(layers)
    # lone one-block bumps and pits in open ground (LiDAR noise) are levelled to their neighbours
    g = G["ground"]
    soft = np.isin(G["surface"], [SURFACE.index(n) for n in
                                  ("grass", "farmland", "allotment", "woodland", "scrub", "cemetery", "wetland")]) \
        & (G["building"] == 0)
    c, nb = g[1:-1, 1:-1], np.stack([g[:-2, 1:-1], g[2:, 1:-1], g[1:-1, :-2], g[1:-1, 2:]])
    lo, hi = nb.min(0), nb.max(0)
    s_ = soft[1:-1, 1:-1]
    print("lone bumps/pits levelled:", int((s_ & (c > hi)).sum()), int((s_ & (c < lo)).sum()))
    c[:] = np.where(s_ & (c > hi), hi, np.where(s_ & (c < lo), lo, c))
    import houses
    houses.prepare(G, P, layers, lidar, buildings)
    import features
    features.setup(G, P, lidar)
    G["stamps"].insert(0, houses.stamp_factory(G, P))
    G["ramp"] = ramp_cells(G["ground"], G["surface"])
    from scipy import ndimage
    # the kerb: the row of pavement touching the road, except where a building (and so a doorway) is right
    # beside it, so narrow town pavements still walk straight into shops
    road = np.isin(G["surface"], (SURFACE.index("road"), SURFACE.index("minor_road")))
    cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
    G["kerb"] = np.isin(G["surface"], (SURFACE.index("footway"), SURFACE.index("paved"))) & ndimage.binary_dilation(road, cross) \
        & ~ndimage.binary_dilation(G["building"] > 0, iterations=2) \
        & ~ndimage.binary_dilation(G["surface"] == SURFACE.index("track"), np.ones((3, 3), bool), iterations=2)
    # (dropped kerbs: a driveway's crossover stays flush, as Arnis does). Only straight runs: a cell needs a
    # kerb beside it, so a diagonal street's staircase of single slabs stays flat
    k = G["kerb"]
    nb = np.zeros_like(k)
    nb[1:] |= k[:-1]
    nb[:-1] |= k[1:]
    nb[:, 1:] |= k[:, :-1]
    nb[:, :-1] |= k[:, 1:]
    G["kerb"] = k & nb
    for x0, z0, x1, z1 in G.get("no_kerb", []):
        G["kerb"][z0:z1 + 1, x0:x1 + 1] = False
    # a pavement a block above its neighbour already has that neighbour's half-step up to it: a kerb slab on
    # top would make the climb a full block again
    gi, rp = G["ground"].astype(np.int32), G["ramp"]
    stepped = np.zeros_like(rp)
    for a, b in ((np.s_[:, :-1], np.s_[:, 1:]), (np.s_[:, 1:], np.s_[:, :-1]),
                 (np.s_[:-1, :], np.s_[1:, :]), (np.s_[1:, :], np.s_[:-1, :])):
        stepped[a] |= rp[b] & (gi[b] == gi[a] - 1)
    G["kerb"] &= ~stepped
    print(f"prepared in {time.time() - t0:.0f}s, palette {len(P.entries)}")

    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "region"))
    os.makedirs(os.path.join(out, "entities"))
    hgt, wid = layers["mask"].shape
    jobs = [(rx, rz, out) for rz in range(-(-hgt // 512)) for rx in range(-(-wid // 512))]
    os.nice(10)   # stay out of the way of whoever is using the PC (and their own Minecraft)
    procs = int(os.environ.get("CAVCRAFT_JOBS", max(1, os.cpu_count() - 4)))
    with mp.get_context("fork").Pool(min(len(jobs), procs)) as pool:
        n = sum(pool.map(build_region, jobs))
    sx, sy, sz = G["spawn"]
    anvil.write_level_dat(os.path.join(out, "level.dat"), "Cavcraft", (sx, sy, sz), (wid / 2, hgt / 2), max(wid, hgt) + 64,
                        angle=G.get("spawn_yaw", 0.0))
    json.dump(G.get("shop_audit", []), open("build/shops.json", "w"))   # for tools/shop_check.py
    if "wheel_lever" in G:
        import wheel
        wheel.write_pack(out, G["wheel_lever"])
    with open(os.path.join(out, "CREDITS.txt"), "w") as f:
        f.write(open("CREDITS.md").read())
    print(f"{n} chunks in {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
