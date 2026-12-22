"""Buildings as close to the real thing as blocks allow.

For every building: its OSM outline, its floor at the mean ground under it, and a roof fitted to the EA
LiDAR surface model: flat, hipped (rises from every wall) or gabled (rises from the two long walls, with
gable-end walls up to the ridge), whichever matches the measured roof best, with the measured eave and ridge
heights. Roof slopes are stairs blocks. Walls get rows of windows per storey, floors inside, a front door
on the side nearest the street, and houses get a chimney. Materials come from the street's style (from the
photo survey: docs/street_styles.json), falling back to the building's kind.
"""
import json
import math
import os
import zlib

import numpy as np
from scipy import ndimage

import landmarks

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}   # (dx, dz)
OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}

# roof materials: (full block, stairs, slab)
ROOFS = {
    "slate": ("deepslate_tiles", "deepslate_tile_stairs", "deepslate_tile_slab"),
    "red_tile": ("bricks", "brick_stairs", "brick_slab"),
    "dark_tile": ("red_nether_bricks", "red_nether_brick_stairs", "red_nether_brick_slab"),
    "brown_tile": ("mud_bricks", "mud_brick_stairs", "mud_brick_slab"),
    "clay_tile": ("granite", "granite_stairs", "granite_slab"),
    "grey_tile": ("cobbled_deepslate", "cobbled_deepslate_stairs", "cobbled_deepslate_slab"),
    "flat": ("gray_concrete", None, None),
    "felt": ("blackstone", "blackstone_stairs", "blackstone_slab"),
}
WALLS = {
    "red_brick": "bricks", "orange_brick": "granite", "buff_brick": "mud_bricks", "grey_brick": "tuff_bricks",
    "white_render": "white_concrete", "cream_render": "smooth_sandstone", "pebbledash": "diorite",
    "stone": "stone_bricks", "concrete": "light_gray_concrete", "timber": "spruce_planks",
    "tile_hung": "red_terracotta", "glass": "light_blue_stained_glass", "flint": "andesite",
    "sandstone": "smooth_sandstone", "painted_teal": "cyan_terracotta", "painted_grey": "polished_deepslate", "weatherboard": "birch_planks", "black_weatherboard": "dark_oak_planks", "green_tile_hung": "green_terracotta",
}
FASCIAS = ["black_concrete", "blue_concrete", "green_concrete", "red_concrete", "white_concrete", "cyan_concrete",
           "gray_concrete", "purple_concrete", "orange_concrete"]
DOORS = ["oak_door", "spruce_door", "dark_oak_door", "birch_door", "jungle_door"]

ROOMLOG = open(os.environ["CAV_ROOMLOG"], "w") if os.environ.get("CAV_ROOMLOG") else None   # debug: where each house's rooms are
ROOFLOG = open(os.environ["CAV_ROOFLOG"], "w") if os.environ.get("CAV_ROOFLOG") else None   # debug: why each roof
# separate buildings that are one business inside: a wide doorway through the wall between them
JOINS = {frozenset(("w968604071", "w140485408"))}   # Alto Lounge: no. 30 and 32-32a Church Street
HOUSE_KINDS = {"house", "detached", "semidetached_house", "terrace", "bungalow", "residential", "yes",
               "cottage", "farm"}
DEFAULT_STYLE = {"walls": ["red_brick", "red_brick", "white_render", "pebbledash", "buff_brick"],
                 "roof": ["dark_tile", "slate", "brown_tile"], "tudor": 0.0}


def fit_roof(rel, inside, edge, attached=None, force=None, ridge_pct=95, low=False, house=False):
    """rel: DSM - floor (m) over the building's crop; returns (kind, eave, ridge, dist field).
    low: single-storey outbuildings (garages, sheds), which the DSM often confuses with trees over them."""
    vals = rel[inside]
    if vals.size < 6:
        return "flat", 3, 3, np.zeros_like(rel)
    ridge = float(np.percentile(vals, ridge_pct))
    # eaves: a couple of metres in from the walls (the outline's edge cells often catch the ground beside it)
    d_in = ndimage.distance_transform_edt(inside)
    ring = inside & (d_in > 1.5) & (d_in <= 2.5)
    eave = float(np.percentile(rel[ring], 25)) if ring.sum() > 3 else float(np.percentile(vals, 30))
    if low:
        eave, ridge = 2.5, min(ridge, 4.5)
    elif force is None and ridge < 2.5 and vals.size <= 300:
        force, eave, ridge = "gable", 5.6, 8.5   # built after the LiDAR survey: a plain two-storey house
    elif force in (None, "flat") and ridge < 2.5:
        return "flat", 7.5, 7.5, np.zeros_like(rel)   # a bigger building put up after the survey: two storeys, flat
    elif force is None:
        # tree canopy over a roof reads as a tall spike: no house roof rises more than 45 deg from its eaves,
        # and no ordinary house is taller than 13 m
        ridge = min(ridge, 13.0 if vals.size <= 300 else 99.0, max(eave, 5.6) + max(float(d_in.max()) - 0.5, 1.0))
    # a house with a real upstairs has eaves at 4.5 m or more; only low ridges (bungalows) sit lower
    raw = min(eave, ridge)
    eave = max(5.6 if ridge >= 6.3 and not low else 2.5, raw)   # two storeys: walls to y+6 (bungalow ridges stop near 6 m)
    if force is None and not low and (vals.size <= 400 or house):   # house: a long terrace row too
        # Minecraft storeys are taller than real ones: when the walls go up to fit two, the roof goes up with
        # them, so it keeps the pitch the LiDAR shows instead of being squashed flat
        ridge += min(eave - max(raw, 2.5), 2.0)   # only the storey added, not the lift to bungalow walls
    region = inside | (attached if attached is not None else False)
    lab, _ = ndimage.label(region)
    region = lab == np.bincount(lab[inside]).argmax()
    # chessboard, not euclidean: an inside corner then gets a straight valley, not wavy circular bands
    d_hip = ndimage.distance_transform_cdt(np.pad(region, 1), metric="chessboard")[1:-1, 1:-1].astype(float)
    zz, xx = np.nonzero(region)
    pts = np.stack([xx, zz], 1).astype(float)
    c = pts.mean(0)
    u, s, vt = np.linalg.svd(pts - c, full_matrices=False)
    minor = vt[1]
    off = (np.stack(np.meshgrid(np.arange(rel.shape[1]), np.arange(rel.shape[0])), -1) - c) @ minor
    half = np.abs(off[region]).max() + 0.5
    d_gab = np.where(region, half - np.abs(off), 0)
    if force in ("hip", "gable"):
        return force, eave, max(ridge, eave + 2.5), d_hip if force == "hip" else d_gab   # landmarks keep a pitch
    if ridge - eave < 1.2 or vals.size > 900:
        return "flat", eave, ridge, d_hip
    # one straight ridge only fits a near-rectangle; L- and T-shaped outlines get hips that follow every wing
    p = (pts - c) @ vt.T
    rect = len(pts) / ((np.ptp(p[:, 0]) + 1) * (np.ptp(p[:, 1]) + 1))
    best = None
    for kind, d in (("hip", d_hip), ("gable", d_gab)) if rect >= 0.75 else (("hip", d_hip),):
        dm = d[inside].max()
        k = (ridge - eave) / max(dm - 0.5, 0.5)
        model = np.clip(eave + k * (d - 0.5), eave, ridge)
        err = np.median(np.abs(model[inside] - vals))
        if best is None or err < best[0]:
            best = (err, kind, d)
    flat_err = np.median(np.abs(ridge - vals))
    if flat_err < best[0] * 0.8:
        return "flat", eave, ridge, d_hip
    return best[1], eave, ridge, best[2]


def shared_roofs(buildings, bid, crop):
    """Attached houses (semis, terraces) on the same level share one roof: the group's median eave and ridge
    height above datum and its commonest roof kind. Fitted one by one, the halves of a pair of semis come out
    a block or two apart from noise. Returns {building index: (kind, eave y, ridge y)} (y in metres AOD)."""
    fits = {}
    for i in range(1, len(buildings)):
        b = buildings[i]
        if b is None or b["tags"].get("building", "yes") not in HOUSE_KINDS | {"retail", "commercial"} \
                or landmarks.LANDMARKS.get(b["id"]) \
                or "part" in b:                      # a wing split off a big building keeps its own height
            continue
        c_ = crop(i)
        if c_ is None or c_[4].sum() > 400:
            continue
        inside, fl, rel, edge, attached = c_[4:]
        kind, eave, ridge, _ = fit_roof(rel, inside, edge, attached)
        fits[i] = (kind, fl + eave, fl + ridge, fl, b["tags"].get("building", "yes") in HOUSE_KINDS)
    parent = {i: i for i in fits}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in ((bid[:, :-1], bid[:, 1:]), (bid[:-1], bid[1:])):
        m = (a != b) & (a > 0) & (b > 0)
        for p, q in set(zip(a[m].tolist(), b[m].tolist())):
            if p in fits and q in fits and abs(fits[p][3] - fits[q][3]) <= 1:   # a terrace stepping down a hill keeps its steps
                parent[find(p)] = find(q)
    groups = {}
    for i in fits:
        groups.setdefault(find(i), []).append(i)
    out = {}
    for members in groups.values():
        if len(members) < 2:
            continue
        vote = [i for i in members if fits[i][4]] or members   # houses set the roof; a shop in their row follows it
        kinds = [fits[i][0] for i in vote]
        kind = max(("hip", "gable", "flat"), key=kinds.count)     # a fixed order, so a tie falls the same way every build
        eave = float(np.median([fits[i][1] for i in vote]))
        ridge = float(np.median([fits[i][2] for i in vote]))
        fl_ = float(np.median([fits[i][3] for i in vote]))
        if ridge - fl_ >= 6.3:                 # two storeys by the ridge: a few bungalow-read halves mustn't pull the eaves down
            eave = max(eave, fl_ + 5.6)
        fls = [fits[i][3] for i in members]
        for i in members:
            # a row stepping down a hill (joined a step at a time): each house keeps the group's heights above
            # its own floor, so the top house isn't left with bungalow walls under one level roof line
            off = fits[i][3] - fl_ if max(fls) - min(fls) > 1 else 0
            out[i] = (kind, eave + off, ridge + off)
    print(f"shared roofs: {len(out)} houses in {sum(len(m) > 1 for m in groups.values())} attached groups")
    return out


def church_dress(P, blocks, inside, edge, x0, z0, fl, ground, bidcrop):
    """Inside a church: rows of oak pews facing the altar either side of a central aisle, a white altar with
    lit candles at the east end, and hidden lights so the stained glass glows at night. Outside: hidden
    floodlights (light blocks) a couple of metres off the walls, lighting the stone."""
    zz, xx = np.nonzero(inside)
    c = np.array([xx.mean(), zz.mean()])
    _, _, vt = np.linalg.svd(np.stack([xx, zz], 1) - c, full_matrices=False)
    ang = np.arctan2(vt[0][1], vt[0][0])
    ang = np.round(ang / (np.pi / 2)) * (np.pi / 2)              # the nave, squared to the grid
    u = np.array([np.cos(ang), np.sin(ang)]).round().astype(int)
    if u[0] < 0 or (u[0] == 0 and u[1] < 0):
        u = -u                                                   # point the nave east (or south): altar end
    v = np.array([-u[1], u[0]])
    toward = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}
    deep = ndimage.distance_transform_edt(inside)
    rel = np.stack([xx, zz], 1) - c
    along, across = rel @ u, rel @ v
    end = along.max()
    for (x, z), a, b_ in zip(zip(xx, zz), along, across):
        if deep[z, x] < 2:
            continue
        X, Z = x0 + x, z0 + z
        if end - a < 1.5 and abs(b_) < 1.6:                     # the altar, with candles
            blocks[(X, fl + 1, Z)] = P("white_concrete")
            blocks[(X, fl + 2, Z)] = P("white_candle", candles=3, lit="true")
        elif end - a > 4 and round(a) % 2 == 0 and abs(b_) >= 1.5:
            # pews: seats facing the altar (a stair's back is on its "facing" side, away from the altar)
            blocks[(X, fl + 1, Z)] = P("oak_stairs", facing=toward[tuple(-u)], half="bottom", shape="straight")
        if round(a) % 4 == 0 and round(b_) % 4 == 0:
            blocks.setdefault((X, fl + 4, Z), P("light", level=12))  # glowing windows at night
    # floodlights: hidden light blocks 2 m out from the walls, every 3rd cell round the outside
    ring = ndimage.binary_dilation(inside, iterations=2) & ~ndimage.binary_dilation(inside, iterations=1) & (bidcrop == 0)
    for k, (z, x) in enumerate(np.argwhere(ring)):
        if k % 3 == 0:
            blocks.setdefault((x0 + x, int(ground[z, x]) + 1, z0 + z), P("light", level=15))
        if k % 6 == 0:                                           # higher up, to reach the tower and gables
            for dy in (6, 11, 16):
                blocks.setdefault((x0 + x, int(ground[z, x]) + dy, z0 + z), P("light", level=15))


def extras(P, blocks, inner, ok, wall_dir, wallside, taken, x0, z0, y, kinds):
    """Bigger rooms get more against the walls: one piece per 15 m2 past 25, spaced apart, from kinds
    ("armchair" is a single seat facing into the room)."""
    n = min(len(kinds), max(0, (int(inner.sum()) - 25) // 15))
    placed = set()
    for a, c in wallside:
        if n == 0:
            break
        if not ok(a, c) or any((a + i, c + j) in taken | placed for i in (-1, 0, 1) for j in (-1, 0, 1)):
            continue
        name = wall_dir(a, c)[0]
        kind = kinds[len(placed)]
        if kind == "armchair":
            blk = P("spruce_stairs", facing=name, half="bottom", shape="straight")
        elif kind == "desk":
            blk = P("spruce_slab", type="top")
        elif kind == "barrel":
            blk = P("barrel", facing="up", open="false")
        else:
            blk = P(kind)
        blocks.setdefault((x0 + c, y, z0 + a), blk)
        placed.add((a, c))
        n -= 1
    taken |= placed


def bedside(P, blocks, ok, taken, x0, z0, y, a, c, fa, fc, dx, dz, rug):
    """Beside a bed's head: a bedside cupboard with a lit candle; past its foot: a rug."""
    for s_ in (1, -1):
        ba, bc = a + dx * s_, c + dz * s_                   # sideways along the wall
        if ok(ba, bc):
            blocks.setdefault((x0 + bc, y, z0 + ba), P("barrel", facing="up", open="false"))
            blocks.setdefault((x0 + bc, y + 1, z0 + ba), P("white_candle", candles="1", lit="true"))
            taken.add((ba, bc))
            break
    for ra, rc in ((fa - dz, fc - dx), (fa + dx, fc + dz), (fa - dx, fc - dz)):
        if ok(ra, rc):
            blocks.setdefault((x0 + rc, y, z0 + ra), P(rug))
            taken.add((ra, rc))


def rooms(P, blocks, inner, edge, x0, z0, fl, ey, keep, hall, h, up=3, split=True, back_fn=None):
    """Splits a house into a front room and a back room on each floor: a plastered wall across the middle
    of the long side with a doorway, kept off the stairs and the hall. The front (door side) is a lounge
    (sofa, rug, bookcase, light; upstairs a second bedroom), the back gets furnish()'s kitchen-diner and main
    bedroom. Small or odd plans stay one room. Big halves (50+ m2) split once more, so a big house has
    four rooms a floor (the front pair both lounge-type: lounge and dining room, two more bedrooms)."""
    back_fn = back_fn or furnish
    H, W = inner.shape
    zs, xs = np.nonzero(inner)
    if len(zs) < 30:
        back_fn(P, blocks, inner, edge, x0, z0, fl, ey, keep, h, up)
        return False
    along_z = (zs.max() - zs.min()) >= (xs.max() - xs.min())    # cut across the long side
    pos = zs if along_z else xs
    m = int(round((pos.min() + pos.max()) / 2))
    line = inner & ((np.arange(H)[:, None] == m) if along_z else (np.arange(W)[None, :] == m))
    near = set(keep)
    for a, c in list(keep):
        near |= {(a + dz, c + dx) for dx, dz in DIRS.values()}
    cells = [tuple(v) for v in np.argwhere(line)]
    wall_cells = [v for v in cells if v not in near]
    side_a = inner & ((np.arange(H)[:, None] < m) if along_z else (np.arange(W)[None, :] < m))
    side_b = inner & ~side_a & ~line
    if len(wall_cells) < 3 or side_a.sum() < 12 or side_b.sum() < 12:
        back_fn(P, blocks, inner, edge, x0, z0, fl, ey, keep, h, up)
        return False
    # the doorway: the wall cell nearest the middle of the line, unless the stairs or hall already open it
    gap = [] if len(wall_cells) < len(cells) else [cells[len(cells) // 2]]
    plaster = P("white_terracotta")
    floors = (fl,) + ((fl + up,) if up else ())
    for a, c in wall_cells:
        if (a, c) in gap:
            continue
        for f in floors:
            for y in (f + 1, f + 2):
                blocks.setdefault((x0 + c, y, z0 + a), plaster)
    clear = set(near) | {(a, c) for a, c in cells}
    for a, c in gap:
        clear |= {(a + dz, c + dx) for dx, dz in DIRS.values()}
    if hall is not None:
        front = side_a if side_a[hall] else side_b
    else:                                                  # no hall here: the lounge side takes the stairs, the kitchen needs the wall
        front = side_a if sum(side_a[v] for v in keep if 0 <= v[0] < H and 0 <= v[1] < W) > sum(
            side_b[v] for v in keep if 0 <= v[0] < H and 0 <= v[1] < W) else side_b
    back = side_b if front is side_a else side_a
    for room, fn, h_ in ((back, back_fn, h), (front, lounge, h + 3)):
        if split and room.sum() >= 50:
            rooms(P, blocks, room, edge | line, x0, z0, fl, ey, clear, None, h_, up, False, fn)
        else:
            fn(P, blocks, room, edge | line, x0, z0, fl, ey, clear, h_, up)
    return True


def lounge(P, blocks, inner, edge, x0, z0, fl, ey, keep, h, up):
    """Front room: a three-seat sofa (stairs) against a wall with a rug in front, a bookcase, a ceiling
    light. Upstairs (if any): a single bed, a wardrobe (barrel) and a light."""
    rng = np.random.default_rng(h + 1)
    H, W = inner.shape
    taken = set(keep)

    def ok(a, c):
        return 0 <= a < H and 0 <= c < W and inner[a, c] and (a, c) not in taken

    def wall_dir(a, c):
        for name, (dx, dz) in DIRS.items():
            if 0 <= a + dz < H and 0 <= c + dx < W and edge[a + dz, c + dx]:
                return name, dx, dz
        return None
    wallside = [tuple(v) for v in np.argwhere(inner) if wall_dir(*v) and ok(*v)]
    rng.shuffle(wallside)
    rug = ["light_gray", "red", "blue", "green", "brown", "cyan"][h % 6] + "_carpet"
    for a, c in wallside:                                  # sofa: 3 along a wall, seats facing into the room
        name, dx, dz = wall_dir(a, c)
        ax, az = dz, dx
        run = [(a + az * k, c + ax * k) for k in (-1, 0, 1)]
        rug_cells = [(ra - dz * j, rc - dx * j) for ra, rc in run for j in (1, 2)]
        if all(ok(*v) and wall_dir(*v) and wall_dir(*v)[0] == name for v in run) and all(ok(*v) for v in rug_cells):
            for k, (ra, rc) in enumerate(run):
                shape = "straight"
                blocks.setdefault((x0 + rc, fl + 1, z0 + ra), P("spruce_stairs", facing=name, half="bottom", shape=shape))
            for ra, rc in rug_cells:
                blocks.setdefault((x0 + rc, fl + 1, z0 + ra), P(rug))
            taken |= set(run) | set(rug_cells)
            break
    for a, c in wallside:
        if ok(a, c):
            blocks.setdefault((x0 + c, fl + 1, z0 + a), P("bookshelf"))
            blocks.setdefault((x0 + c, fl + 2, z0 + a), P("flower_pot"))
            taken.add((a, c))
            break
    free = [tuple(v) for v in np.argwhere(inner & ~ndimage.binary_dilation(edge)) if ok(*v)]
    if free:
        a, c = free[len(free) // 2]
        blocks.setdefault((x0 + c, fl + 2, z0 + a), P("lantern", hanging="true"))
    extras(P, blocks, inner, ok, wall_dir, wallside, taken, x0, z0, fl + 1, ["armchair", "potted_azalea_bush", "bookshelf", "armchair"])
    if not up:
        return
    colour = ["white", "light_blue", "yellow", "lime", "orange", "purple"][h % 6]
    for a, c in wallside:
        if (a, c) in taken:
            continue
        name, dx, dz = wall_dir(a, c)
        fa, fc = a - dz, c - dx
        if ok(fa, fc):
            blocks.setdefault((x0 + c, fl + 1 + up, z0 + a), P(colour + "_bed", facing=name, part="head", occupied="false"))
            blocks.setdefault((x0 + fc, fl + 1 + up, z0 + fa), P(colour + "_bed", facing=name, part="foot", occupied="false"))
            taken |= {(a, c), (fa, fc)}
            bedside(P, blocks, ok, taken, x0, z0, fl + 1 + up, a, c, fa, fc, dx, dz, colour + "_carpet")
            break
    for a, c in wallside:
        if (a, c) not in taken:
            name = wall_dir(a, c)[0]
            blocks.setdefault((x0 + c, fl + 1 + up, z0 + a), P("barrel", facing=OPP[name], open="false"))
            blocks.setdefault((x0 + c, fl + 2 + up, z0 + a), P("barrel", facing=OPP[name], open="false"))
            taken.add((a, c))
            break
    extras(P, blocks, inner, ok, wall_dir, wallside, taken, x0, z0, fl + 1 + up, ["desk", "potted_fern", "barrel"])
    if free and ey - fl >= 6:
        a, c = free[len(free) // 2]
        blocks.setdefault((x0 + c, fl + 2 + up, z0 + a), P("lantern", hanging="true"))


def furnish(P, blocks, inner, edge, x0, z0, fl, ey, stair_cells, h, up=3):
    """Furniture for a house you can walk into. Downstairs: a kitchen run along one wall (smoker, sink,
    worktop, cupboard), a dining table with two chairs, a ceiling light. Upstairs: a double bed with its head
    to a wall, a bookshelf, a ceiling light. Floors are 3 blocks apart (2 clear); only free cells are used."""
    rng = np.random.default_rng(h)
    H, W = inner.shape
    taken = set(stair_cells)

    def ok(a, c):
        return 0 <= a < H and 0 <= c < W and inner[a, c] and (a, c) not in taken

    def wall_dir(a, c):
        """The direction (name, dx, dz) from cell (a, c) to an adjacent wall, if any."""
        for name, (dx, dz) in DIRS.items():
            if 0 <= a + dz < H and 0 <= c + dx < W and edge[a + dz, c + dx]:
                return name, dx, dz
        return None
    wallside = [tuple(v) for v in np.argwhere(inner) if wall_dir(*v) and ok(*v)]
    rng.shuffle(wallside)
    # kitchen: 4 cells along a wall, appliances facing into the room
    for a, c in wallside:
        name, dx, dz = wall_dir(a, c)
        ax, az = dz, dx                                     # along the wall
        run = [(a + az * k, c + ax * k) for k in range(4)]
        if all(ok(*v) and wall_dir(*v) and wall_dir(*v)[0] == name for v in run):
            into = OPP[name]
            for (ra, rc), blk in zip(run, (P("smoker", facing=into, lit="false"), P("cauldron"),
                                           P("polished_andesite_slab", type="top"),
                                           P("barrel", facing="up", open="false"))):
                blocks.setdefault((x0 + rc, fl + 1, z0 + ra), blk)
                taken.add((ra, rc))
            break
    # dining table (fence post + pressure plate top) with a chair either side
    free = [tuple(v) for v in np.argwhere(inner & ~ndimage.binary_dilation(edge)) if ok(*v)]
    rng.shuffle(free)
    for a, c in free:
        if ok(a, c - 1) and ok(a, c + 1):
            blocks.setdefault((x0 + c, fl + 1, z0 + a), P("spruce_fence", north="false", south="false", east="false", west="false"))    # a table leg
            blocks.setdefault((x0 + c, fl + 2, z0 + a), P("spruce_pressure_plate"))
            blocks.setdefault((x0 + c - 1, fl + 1, z0 + a), P("oak_stairs", facing="west", half="bottom", shape="straight"))
            blocks.setdefault((x0 + c + 1, fl + 1, z0 + a), P("oak_stairs", facing="east", half="bottom", shape="straight"))
            taken |= {(a, c), (a, c - 1), (a, c + 1)}
            break
    # upstairs: a bed, head against a wall (bed "facing" = from the foot towards the head)
    colour = ["red", "blue", "white", "light_gray", "green", "pink"][h % 6]
    for a, c in wallside:
        if (a, c) in taken:
            continue
        name, dx, dz = wall_dir(a, c)
        fa, fc = a - dz, c - dx
        if ok(fa, fc):
            blocks.setdefault((x0 + c, fl + 1 + up, z0 + a), P(colour + "_bed", facing=name, part="head", occupied="false"))
            blocks.setdefault((x0 + fc, fl + 1 + up, z0 + fa), P(colour + "_bed", facing=name, part="foot", occupied="false"))
            taken |= {(a, c), (fa, fc)}
            if up:
                bedside(P, blocks, ok, taken, x0, z0, fl + 1 + up, a, c, fa, fc, dx, dz, colour + "_carpet")
            break
    for a, c in wallside:
        if (a, c) not in taken:
            blocks.setdefault((x0 + c, fl + 1 + up, z0 + a), P("bookshelf"))
            taken.add((a, c))
            break
    if up:                                                  # the kitchen-diner, then the main bedroom
        extras(P, blocks, inner, ok, wall_dir, wallside, taken, x0, z0, fl + 1, ["barrel", "potted_fern", "bookshelf", "barrel"])
        extras(P, blocks, inner, ok, wall_dir, wallside, taken, x0, z0, fl + 1 + up, ["barrel", "desk", "potted_azalea_bush"])
    # a light hanging from each ceiling (first-floor planks at fl + 3, the next at fl + 6)
    rest = [v for v in free if v not in taken]
    if rest:
        a, c = rest[len(rest) // 2]
        blocks.setdefault((x0 + c, fl + 2, z0 + a), P("lantern", hanging="true"))
        if up and ey - fl >= 6:
            blocks.setdefault((x0 + c, fl + 5, z0 + a), P("lantern", hanging="true"))


def big_interior(P, blocks, inside, edge, top, x0, z0, fl, school):
    """Inside a big building: a flight of stairs up from every storey (each flight in its own place, so the
    wells don't cut through each other), rooms of about 7x7 with a doorway in the middle of each wall, a
    lantern in each room and, in schools, rows of desks. Returns the number of flights."""
    H, W = inside.shape
    inner = inside & ~edge
    near_wall = inner & ndimage.binary_dilation(edge)
    cells = np.argwhere(near_wall)
    used = np.zeros_like(inside)
    flights = 0
    for k in range(20 * max(1, inside.sum() // 600)):
        y0 = fl + 3 * (k // max(1, inside.sum() // 600))   # this storey's floor; one flight per 600 m2
        if y0 + 5 >= ey_of(top, inside):
            break
        run = None
        for zl, xl in cells[(k * 7919) % max(len(cells), 1):].tolist() + cells.tolist():
            for name, (dx, dz) in DIRS.items():
                path = [(zl + dz * j, xl + dx * j) for j in range(-1, 4)]
                if all(0 <= a < H and 0 <= c < W and inner[a, c] and not used[a, c]
                       and top[a, c] >= y0 + 6 for a, c in path):
                    run = (path, name)
                    break
            if run:
                break
        if not run:
            break
        path, name = run
        for j, (a, c) in enumerate(path[1:4]):
            blocks[(x0 + c, y0 + 1 + j, z0 + a)] = P("oak_stairs", facing=name, half="bottom", shape="straight")
            for y in range(y0 + 2 + j, y0 + 6):
                blocks[(x0 + c, y, z0 + a)] = P("air")       # the well through the floor above
        for y in (y0 + 1, y0 + 2):
            blocks[(x0 + path[0][1], y, z0 + path[0][0])] = P("air")
        for y in (y0 + 4, y0 + 5):
            blocks[(x0 + path[4][1], y, z0 + path[4][0])] = P("air")
        for a, c in path:
            used[max(a - 1, 0):a + 2, max(c - 1, 0):c + 2] = True
        flights += 1
    # rooms: partition walls on a grid every 8 blocks, a doorway in the middle of each stretch
    zz, xx = np.nonzero(inner & ~used)
    gx, gz = (x0 + xx) % 8, (z0 + zz) % 8
    part = ((gx == 0) & (gz != 4)) | ((gz == 0) & (gx != 4))
    room_mid = (gx == 4) & (gz == 4)
    desk = school & (gx % 2 == 0) & (gx > 0) & np.isin(gz, (2, 6))
    wall, lamp, table = P("white_terracotta"), P("lantern", hanging="true"), P("spruce_slab", type="top")
    for a, c, p, m, d in zip(zz, xx, part, room_mid, desk):
        for y0 in range(fl, int(top[a, c]) - 3, 3):
            if p:
                blocks.setdefault((x0 + c, y0 + 1, z0 + a), wall)
                blocks.setdefault((x0 + c, y0 + 2, z0 + a), wall)
            elif m:
                blocks.setdefault((x0 + c, y0 + 2, z0 + a), lamp)
            elif d:
                blocks.setdefault((x0 + c, y0 + 1, z0 + a), table)
    return flights


def doorstep(P, blocks, G, X, Z, dx, dz, fl, name):
    """Steps outside a door (X, Z; outward dx, dz; floor block fl) to the ground in front, up to two blocks
    above or below the floor: stone stairs climbing towards the door, or away from it out of a sunk doorway,
    with headroom cleared and a block under any step that would float."""
    g = G["ground"]
    keep = {}                                                    # the steps themselves: stamped again last of all,
    lvl = fl                                                     # so a later yard, path or kerb can't bury them
    sx, sz = X + dx, Z + dz                                      # (garden walls, fences and hedges in the way
    if 0 <= sz < g.shape[0] and 0 <= sx < g.shape[1] and not G["building"][sz, sx]:   # go in build_world.open_doors)
        wl = int(G["water"][sz, sx])
        if wl > -999:                                            # a door onto the river: a plank landing
            if wl > fl:
                keep[(sx, fl + 1, sz)] = P("spruce_slab", type="bottom", waterlogged="true")
            else:
                keep[(sx, fl, sz)] = P("spruce_planks")
            blocks.update(keep)
            G.setdefault("doorstep_blocks", {}).update(keep)
            return
    for k in (1, 2):
        sx, sz = X + dx * k, Z + dz * k
        if not (0 <= sz < g.shape[0] and 0 <= sx < g.shape[1]) or G["building"][sz, sx]:
            break
        g0 = int(g[sz, sx])
        if g0 == lvl:
            break
        if g0 < lvl:                                             # ground lower: a step up towards the door
            keep[(sx, lvl, sz)] = P("stone_brick_stairs", facing=OPP[name], half="bottom", shape="straight",
                                    waterlogged="false")
            for y in range(g0 + 1, lvl):
                keep[(sx, y, sz)] = P("stone_bricks")
            lvl -= 1
        else:                                                    # ground higher: a step up away from the door
            keep[(sx, lvl + 1, sz)] = P("stone_brick_stairs", facing=name, half="bottom", shape="straight",
                                        waterlogged="false")
            for y in range(lvl + 2, lvl + 4):
                blocks[(sx, y, sz)] = P("air")
            lvl += 1
    blocks.update(keep)
    G.setdefault("doorstep_blocks", {}).update(keep)


def side_doors(P, blocks, G, inside, edge, bid, x0, z0, fl, door):
    """Big buildings: a door in the middle of each side (N, S, E, W) as well as the front one, where the wall
    is straight and the ground outside is level with the floor. Returns how many."""
    H, W = inside.shape
    placed = 0
    for name, (dx, dz) in DIRS.items():
        cands = []
        for a, c in zip(*np.nonzero(edge)):
            outs = [(ex, ez) for ex, ez in DIRS.values()
                    if not (0 <= a + ez < H and 0 <= c + ex < W and inside[a + ez, c + ex])]
            a2, c2 = a - dz, c - dx
            X, Z = x0 + c + dx, z0 + a + dz
            if outs == [(dx, dz)] and 0 <= a2 < H and 0 <= c2 < W and inside[a2, c2] and not edge[a2, c2] \
                    and bid[Z, X] == 0 and abs(int(G["ground"][Z, X]) - fl) <= 1:
                cands.append((a, c))
        if not cands:
            continue
        cands.sort(key=lambda v: v[1] if dz else v[0])           # along the wall
        a, c = cands[len(cands) // 2]
        X, Z = x0 + c, z0 + a
        blocks[(X, fl + 1, Z)] = P(door, facing=name, half="lower", hinge="left", open="false")
        blocks[(X, fl + 2, Z)] = P(door, facing=name, half="upper", hinge="left", open="false")
        for y in (fl + 1, fl + 2):
            blocks[(X - dx, y, Z - dz)] = P("air")
            G.setdefault("doorstep_blocks", {})[(X - dx, y, Z - dz)] = P("air")
        G.setdefault("doorsteps", []).append((X + dx, fl, Z + dz))
        G.setdefault("door_xz", set()).add((X + dx, Z + dz))
        doorstep(P, blocks, G, X, Z, dx, dz, fl, name)
        placed += 1
    return placed


def num_text(num):
    """A plaque's number line: '2 & 4', or 'first-last' when the list is too long for a sign."""
    parts = [p_.strip() for p_ in (num or "").replace(";", ",").split(",") if p_.strip()]
    full = " & ".join(parts)
    return full if len(full) <= 14 or len(parts) < 2 else parts[0].split("-")[0] + "-" + parts[-1].split("-")[-1]


assert num_text("2,4") == "2 & 4" and num_text("42;43;44;45;46;47") == "42-47" and num_text("1-6,12,14-19") == "1-19"

def ey_of(top, inside):
    """The lowest roof block over the building: storeys stop below it."""
    return int(top[inside].min())


def ivy(P, blocks, edge, bid, ground, x0, z0, fl, top, share):
    """Ivy (vines) in clumps over about `share` of the outside walls, up from the ground."""
    for zl, xl in zip(*np.nonzero(edge)):
        for name, (dx, dz) in DIRS.items():
            X, Z = x0 + xl + dx, z0 + zl + dz
            if bid[Z, X]:
                continue
            if zlib.crc32(f"{X // 4},{Z // 4}".encode()) % 100 >= share * 100:
                continue
            for y in range(max(fl, int(ground[Z, X])) + 1, int(top[zl, xl])):
                blocks.setdefault((X, y, Z), P("vine", **{k: ("true" if k == OPP[name] else "false")
                                                         for k in ("north", "south", "east", "west", "up")}))


def stacks(P, blocks, inside, top, x0, z0, spacing):
    """Tall brick chimney stacks along the ridges, at least `spacing` blocks apart."""
    ridge = inside & (top >= ndimage.maximum_filter(np.where(inside, top, 0), 5)) & ndimage.binary_erosion(inside)
    picked = []
    for zl, xl in sorted(np.argwhere(ridge).tolist(), key=lambda v: zlib.crc32(f"{x0 + v[1]},{z0 + v[0]}".encode())):
        if all(abs(zl - a) + abs(xl - c) >= spacing for a, c in picked):
            picked.append((zl, xl))
            for y in range(int(top[zl, xl]), int(top[zl, xl]) + 3):
                blocks[(x0 + xl, y, z0 + zl)] = P("bricks")
            blocks[(x0 + xl, int(top[zl, xl]) + 3, z0 + zl)] = P("flower_pot")


BAY_FAMILIES = {"grey_terrace": 2, "riverside_villa": 2, "victorian_terrace": 2, "victorian_villa": 2, "interwar_semi": 2, "interwar_detached": 2,
                "postwar_council": 0}


def add_bay(P, blocks, inside, bidcrop, dz_, dx_, dx, dz, x0, z0, fl, ey, wall, roof, family, stats,
            upper=None, gable=False, roof_top=None, stair=None, G=None):
    """A bay window beside the front door: 3 wide, 1 out from the wall, glazed on its three faces, up one or
    two storeys (Victorian and 1930s houses), with a tiled cap."""
    storeys = BAY_FAMILIES[family]
    if not storeys:
        return
    ax, az = dz, dx            # along the wall
    for sign, k0 in ((1, 1), (-1, 1), (1, 2), (-1, 2), (1, 0), (-1, 0)):
        cells = [(dz_ + az * sign * k, dx_ + ax * sign * k) for k in (k0 + 1, k0 + 2, k0 + 3)]
        ok = all(0 <= a < inside.shape[0] and 0 <= c < inside.shape[1] and inside[a, c] for a, c in cells)
        out = [(a + dz, c + dx) for a, c in cells]
        ok &= all(0 <= a < inside.shape[0] and 0 <= c < inside.shape[1] and bidcrop[a, c] == 0 for a, c in out)
        doors = G.get("door_xz", ()) if G is not None else ()
        ok &= not any((x0 + c, z0 + a) in doors for a, c in out)          # not in front of anyone's door
        if not ok:
            continue
        if G is not None:
            G.setdefault("bay_xz", set()).update((x0 + c, z0 + a) for a, c in out)
        top = min(fl + 3 * storeys, ey - 1)
        pane = P("glass_pane", **{k: "true" if k in (("east", "west") if dx == 0 else ("north", "south")) else "false"
                                  for k in ("north", "south", "east", "west")})
        for i, (a, c) in enumerate(out):
            X, Z = x0 + c, z0 + a
            for y in range(fl + 1, top + 1):
                corner = i != 1
                sill = (y - fl) % 3 == 0 or y == fl + 1
                # rendered or tile-hung above the first floor like the house; a mock-Tudor bay is white all the
                # way up with a brick band between the floors
                mat = upper if upper and (y > fl + 3 or (gable and y != fl + 3)) else wall
                blocks[(X, y, Z)] = mat if corner or sill else pane
            blocks[(X, fl, Z)] = wall
            blocks[(X, top + 1, Z)] = roof
        stats["bays"] = stats.get("bays", 0) + 1
        if gable and top >= fl + 4:           # the bay reaches the upper windows
            # a half-timbered gable over a two-storey bay, its little roof running back into the main one
            # (1930s semis: seen in the street survey's mock-Tudor streets)
            name = {v: k for k, v in DIRS.items()}
            up_, down_ = name[(dz * sign, dx * sign)], name[(-dz * sign, -dx * sign)]
            white, beam = upper or wall, P("dark_oak_log")
            T = top
            # j along the wall (-1..3, the bay is 0..2): (y of the roof line, stair facing or None for the ridge)
            line = {-1: (T + 1, up_), 0: (T + 2, up_), 1: (T + 3, None), 2: (T + 2, down_), 3: (T + 1, down_)}
            for t in range(0, 6):                 # 0 = the bay's own cells, then back into the house
                placed = 0
                for j, (ry, facing) in line.items():
                    a = out[1][0] + az * sign * (j - 1) - dz * t
                    c = out[1][1] + ax * sign * (j - 1) - dx * t
                    if not (0 <= a < inside.shape[0] and 0 <= c < inside.shape[1]):
                        continue
                    if t == 0 and (inside[a, c] or bidcrop[a, c]):
                        continue
                    if t > 0 and not inside[a, c]:
                        continue
                    floor_y = T if t == 0 else int(roof_top[a, c])      # nothing below the main roof's surface
                    X, Z = x0 + c, z0 + a
                    for y in range(T + 1, ry):
                        if y > floor_y:
                            blocks[(X, y, Z)] = (beam if j == 1 and y == T + 1 else white) if t == 0 else roof
                            placed += 1
                    if ry > floor_y:
                        blocks[(X, ry, Z)] = P(stair, facing=facing, half="bottom", shape="straight") \
                            if stair and facing else roof
                        placed += 1
                if not placed:
                    break
            stats["bay_gables"] = stats.get("bay_gables", 0) + 1
        return


def load_styles():
    path = "docs/street_styles.json"
    return json.load(open(path)) if os.path.exists(path) else {}


def street_of_buildings():
    import csv
    path = "docs/buildings.csv"
    if not os.path.exists(path):
        return {}
    return {r["osm"]: r["street"] for r in csv.DictReader(open(path))}


def prepare(G, P, layers, lidar, buildings):
    ground = layers["ground"].astype(np.int32)
    bid = layers["building"]
    dsm = np.nan_to_num(lidar["dsm"], nan=0.0)
    surface = layers["surface"]
    n = len(buildings)
    landmarks.add_pub_points(layers, buildings)
    styles = load_styles()
    streets = street_of_buildings()
    objs = ndimage.find_objects(bid)
    H, W = bid.shape
    roofY = np.zeros((H, W), np.int16)      # top roof block y
    base = np.zeros((H, W), np.int16)
    blocks = {}                              # (x, y, z) -> palette index (sparse extras: doors, chimneys, stairs)
    wallmat = np.zeros((H, W), np.int32)
    upmat = np.zeros((H, W), np.int32)       # upper-storey wall material where it differs (render over brick)
    roofmat = np.zeros((H, W), np.int32)
    edge_all = np.zeros((H, W), bool)
    floors_every = np.zeros((H, W), np.int8)
    winstyle = np.zeros((H, W), np.int8)     # 0 houses (2x2), 1 lancets, 2 tall mullioned
    roadish = np.isin(surface, (3, 4, 5, 6, 9))
    road_iz, road_ix = ndimage.distance_transform_edt(~roadish, return_indices=True)[1]
    main_road = surface == 3
    stats = {"flat": 0, "hip": 0, "gable": 0}
    plaqued = set()
    # shop names from OSM points (most shops are mapped as a point inside the building, not on the outline)
    shop_names = {}
    import shops
    for nd in json.load(open("build/osm.json"))["nodes"]:
        tt = nd["tags"]
        tt = shops.NOW.get(tt.get("name")) or shops.NOW.get(shops.addr_key(tt)) or tt   # changed hands since mapped
        if tt.get("name") in shops.GONE:
            continue
        if tt.get("name") and (tt.get("shop") or tt.get("amenity") in ("cafe", "restaurant", "fast_food", "pub", "bar",
                                                                    "bank", "pharmacy", "post_office", "dentist")):
            from box import E0 as _E0, N1 as _N1
            xx_, zz_ = int(nd["pt"][0] - _E0), int(_N1 - nd["pt"][1])
            if 0 <= zz_ < H and 0 <= xx_ < W and bid[zz_, xx_]:
                shop_names.setdefault(buildings[bid[zz_, xx_]]["id"], tt["name"])
    import shops
    from box import E0 as _E0, N1 as _N1
    _osm = json.load(open("build/osm.json"))
    shop_units = shops.units_by_building(_osm, bid, buildings, _E0, _N1)
    # ways mapped as passing through a building (an alley under the upper floors): 2 wide
    from PIL import Image, ImageDraw
    _img = Image.new("L", (W, H), 0)
    for ln in _osm["lines"]:
        if ln["tags"].get("tunnel") == "building_passage":
            ImageDraw.Draw(_img).line([(p_[0] - _E0, _N1 - p_[1]) for p_ in ln["pts"]], fill=1, width=2)
    passage = np.asarray(_img).astype(bool)
    comp, ncomp = ndimage.label(bid > 0)
    lead = ndimage.minimum(bid, comp, index=np.arange(1, ncomp + 1)) if ncomp else np.zeros(0)
    # house by house looks (docs/house_looks.json, from the aerial photo: tools/roof_colours.py); an attached
    # group (semis, a terrace) takes the roof most of its houses show, so the halves still match
    import collections
    looks = json.load(open("docs/house_looks.json")) if os.path.exists("docs/house_looks.json") else {}
    group_roof, group_look = {}, {}
    for i_, sl_ in enumerate(ndimage.find_objects(bid), 1):
        lk_ = looks.get(buildings[i_]["id"], {}) if sl_ is not None and buildings[i_] else {}
        if lk_.get("roof_seen") or lk_.get("roof"):           # seen on Street View beats read from the air
            c_ = int(comp[sl_][bid[sl_] == i_][0])
            group_roof.setdefault(c_, collections.Counter())[lk_.get("roof_seen") or lk_["roof"]] += \
                3 if lk_.get("roof_seen") else 1
        if lk_.get("walls"):                                   # a half hidden by a hedge looks like its partner
            c_ = int(comp[sl_][bid[sl_] == i_][0])
            group_look.setdefault(c_, collections.Counter())[
                tuple(lk_.get(k) for k in ("walls", "upper", "tudor", "quoins"))] += 1

    def crop(i):
        sl = objs[i - 1] if i - 1 < len(objs) else None
        if sl is None or buildings[i] is None:
            return None
        # crop with a margin
        z0, z1 = max(0, sl[0].start - 12), min(H, sl[0].stop + 12)
        x0, x1 = max(0, sl[1].start - 12), min(W, sl[1].stop + 12)
        inside = bid[z0:z1, x0:x1] == i
        if inside.sum() < 4 or landmarks.LANDMARKS.get(buildings[i]["id"], {}).get("skip"):
            return None
        fl = int(round(ground[z0:z1, x0:x1][inside].mean()))
        edge = inside & ~ndimage.binary_erosion(inside)
        # attached neighbours (semis, terraces) count as roof, not as outside: the roof runs over the party wall
        top = dsm[z0:z1, x0:x1]
        if buildings[i].get("turn"):
            # squared to the grid: the LiDAR still has the house at its real angle, so read each cell's height
            # from where that part of the house really stands
            th, cx, cz = buildings[i]["turn"]
            zz, xx = np.mgrid[z0:z1, x0:x1]
            dx, dz = xx - cx, zz - cz
            xo = np.clip(np.rint(cx + np.cos(th) * dx + np.sin(th) * dz).astype(int), 0, W - 1)
            zo = np.clip(np.rint(cz - np.sin(th) * dx + np.cos(th) * dz).astype(int), 0, H - 1)
            top = dsm[zo, xo]
        return z0, z1, x0, x1, inside, fl, top - fl, edge, bid[z0:z1, x0:x1] > 0

    shared = shared_roofs(buildings, bid, crop)
    wings_axis = {}
    for i in range(1, n):
        c_ = crop(i)
        if c_ is None:
            continue
        z0, z1, x0, x1, inside, fl, rel, edge, attached = c_
        b = buildings[i]
        t = b["tags"]
        kind = t.get("building", "yes")
        lm = landmarks.LANDMARKS.get(b["id"])
        for part in (lm or {}).get("parts", []):               # a wing with a look of its own
            if bid[part["at"][1], part["at"][0]] == i:
                lm = dict(lm, **part)
        if lm and lm["roof"] != "flat":
            # landmarks: gabled; a tower's height mustn't set the nave's ridge
            rkind, eave, ridge, d = fit_roof(rel, inside, edge, attached, force=lm.get("roof_kind", "gable"),
                                             ridge_pct=70 if "tower" in lm else 95)
            if lm.get("eave") and eave >= 5:            # LiDAR eaves read low under deep overhangs; single-storey backs stay
                eave, ridge = lm["eave"], max(ridge, lm["eave"] + 3)
        elif i in shared:
            rkind, eave, ridge = shared[i][0], shared[i][1] - fl, shared[i][2] - fl
            d = fit_roof(rel, inside, edge, attached, force=rkind)[3] if rkind != "flat" else np.zeros_like(rel)
        else:
            rkind, eave, ridge, d = fit_roof(rel, inside, edge, attached,
                                             low=kind in ("garage", "garages", "shed", "hut", "carport", "service"),
                                             house=kind in HOUSE_KINDS - {"yes", "residential"} and inside.sum() <= 1500)
        small_shop = kind in ("retail", "commercial") and inside.sum() <= 400
        if small_shop and not lm and rkind == "flat" and ridge - eave >= 2.5:
            # a high street shop whose LiDAR rises 2.5 m+ has a pitched front range (a flat back extension
            # had outvoted it): gabled along the street like its neighbours
            rkind = "gable"
            d = fit_roof(rel, inside, edge, attached, force="gable")[3]
        stats[rkind] += 1
        h = zlib.crc32(b["id"].encode())
        st = styles.get(streets.get(b["id"].lstrip("wr"), ""), None) or styles.get(streets.get(b["id"], ""), None)
        big = kind not in HOUSE_KINDS or inside.sum() > 400 or "part" in b
        if big and not lm and rkind != "flat" and ridge - eave > 5:
            # a big building's eaves read low where open ground or an archway is inside its outline: no roof
            # here rises more than 5 m, so the walls go up to meet it (a 4-storey block, not 2 under a spire)
            eave = ridge - 5
        if st is None:
            st = DEFAULT_STYLE if not big else {"walls": ["concrete", "red_brick", "buff_brick", "white_render"],
                                                  "roof": ["flat"], "tudor": 0}
        if kind in ("school", "kindergarten", "college") or t.get("amenity") in ("school", "kindergarten"):
            st = {"walls": ["red_brick", "buff_brick", "orange_brick", "red_brick"], "roof": ["flat", "dark_tile", "slate"],
                  "tudor": 0, "family": "school"}
        if kind in ("church", "chapel") or t.get("amenity") == "place_of_worship":
            st = {"walls": ["stone", "flint"], "roof": ["slate"], "tudor": 0}
        if kind in ("garage", "garages", "shed", "hut", "carport"):
            st = {"walls": ["red_brick", "concrete", "timber"], "roof": ["felt"], "tudor": 0}
            rkind = "flat" if rkind == "flat" or ridge - eave < 1.5 else rkind
        if lm:
            st = {"walls": [lm["walls"]], "roof": [lm["roof"]], "tudor": 0}
            if lm.get("upper"):                                        # a different finish on the upper storey
                st.update(upper=[lm["upper"]], upper_p=1.0)
            if lm["roof"] == "flat":
                rkind = "flat"
            elif rkind == "flat":
                rkind = lm.get("roof_kind", "gable")
        # one look for the whole attached group: both halves of a pair of semis, every house of a terrace
        hm = zlib.crc32(buildings[int(lead[comp[z0:z1, x0:x1][inside][0] - 1])]["id"].encode()) if not big else h
        wname = st["walls"][hm % len(st["walls"])]
        upper = st.get("upper") and ((hm >> 13) % 100) < st.get("upper_p", 0.5) * 100
        uname = st["upper"][(hm >> 17) % len(st["upper"])] if upper else None
        rname = st["roof"][(hm >> 5) % len(st["roof"])]
        c_ = int(comp[z0:z1, x0:x1][inside][0])
        if not lm and c_ in group_roof:
            rname = group_roof[c_].most_common(1)[0][0]
            stats["roof_from_photo"] = stats.get("roof_from_photo", 0) + 1
        tudor = bool(lm and lm.get("tudor_gable")) or bool(st.get("tudor", 0) and ((hm >> 9) % 100) < st["tudor"] * 100)
        lk = {} if lm else looks.get(buildings[i]["id"], {})        # seen house by house on Street View
        if not lm and not big and not lk.get("walls") and c_ in group_look:
            lk = dict(lk, **dict(zip(("walls", "upper", "tudor", "quoins"), group_look[c_].most_common(1)[0][0])))
            stats["walls_from_partner"] = stats.get("walls_from_partner", 0) + 1
        if lk.get("walls"):
            wname, uname = lk["walls"], lk.get("upper")
            tudor = bool(lk.get("tudor"))
            stats["walls_seen"] = stats.get("walls_seen", 0) + 1
        if tudor and not lm and not lk.get("upper"):
            uname = "white_render"                  # black beams on white, over whatever the ground floor is
        if rkind == "flat":
            rname = "flat" if big or lm else "felt"
        elif rname == "flat":
            rname = "slate"
        if ROOFS[rname][0] == WALLS.get(wname):    # same block as the walls: the roof would vanish into them
            rname = {"red_tile": "clay_tile", "clay_tile": "red_tile", "brown_tile": "dark_tile"}.get(rname, rname)
        full, stair, slab = ROOFS[rname]
        if ROOFLOG is not None:
            ROOFLOG.write(f"{b['id']}\t{kind}\t{int(inside.sum())}\t{big}\t{rkind}\t{rname}\t{eave:.1f}\t{ridge:.1f}\t{bool(lk)}\t{c_ in group_roof}\t{i in shared}\t{fl:.1f}\n")
        ey = fl + max(3, int(round(eave)))
        ry = fl + max(3, int(round(ridge)))
        if rkind == "flat":
            top = np.full(inside.shape, ry, np.int32)
        else:
            k = (ridge - eave) / max(d[inside].max() - 0.5, 0.5)
            top = np.clip(np.round(fl + eave + k * (d - 0.5)), ey, ry).astype(np.int32)
        sub = np.s_[z0:z1, x0:x1]
        roofY[sub] = np.where(inside, top, roofY[sub])
        base[sub] = np.where(inside, fl, base[sub])
        wallmat[sub] = np.where(inside, P(WALLS[wname]), wallmat[sub])
        if lm and lm.get("wings"):          # brick wings either side of a painted centre block: measured along the
            wg = lm["wings"]                 # whole building's long axis, so every split-off wing agrees
            if b["id"] not in wings_axis:
                ids = [j for j in range(1, len(buildings)) if buildings[j]["id"] == b["id"]]
                zz_, xx_ = np.nonzero(np.isin(bid, ids))
                pts_ = np.c_[xx_, zz_].astype(float)
                m_ = pts_.mean(0)
                ax_ = np.linalg.eigh((pts_ - m_).T @ (pts_ - m_))[1][:, -1]
                wings_axis[b["id"]] = (m_, ax_, np.abs((pts_ - m_) @ ax_).max())
            m_, ax_, L_ = wings_axis[b["id"]]
            zz_, xx_ = np.nonzero(inside)
            along = (np.c_[x0 + xx_, z0 + zz_] - m_) @ ax_
            far = np.abs(along) > wg["centre"] * L_
            wm_ = wallmat[sub].copy()
            wm_[zz_[far], xx_[far]] = P(WALLS[wg["walls"]])
            wallmat[sub] = wm_
        if lk.get("part_walls"):            # a parade whose shops are finished differently: nearest listed point wins
            pw = lk["part_walls"]
            zz_, xx_ = np.nonzero(inside)
            near_ = np.argmin([(x0 + xx_ - px_) ** 2 + (z0 + zz_ - pz_) ** 2 for px_, pz_, _ in pw], axis=0)
            wm_ = wallmat[sub].copy()
            wm_[zz_, xx_] = np.array([P(WALLS[pw[j][2]]) for j in range(len(pw))])[near_]
            wallmat[sub] = wm_
        if uname and uname != wname:
            upmat[sub] = np.where(inside, P(WALLS[uname]), upmat[sub])
        # grey-brick terraces: red brick band at every floor and over the windows
        if st.get("family") == "grey_terrace":
            zz, xx = np.nonzero(edge)
            for zl, xl in zip(zz, xx):
                for y in range(fl + 3, int(top[zl, xl]), 3):
                    blocks.setdefault((x0 + xl, y, z0 + zl), P("bricks"))
        # brick quoins on the corners of grey-brick and rendered houses
        if wname in ("grey_brick", "white_render", "cream_render") and not lk.get("walls") \
                and st.get("quoins", 0) > ((h >> 21) % 100) / 100:
            corner = edge & (ndimage.convolve(inside.astype(int), np.ones((3, 3), int), mode="constant") <= 4)
            zz, xx = np.nonzero(corner)
            for zl, xl in zip(zz, xx):
                for y in range(fl + 1, int(top[zl, xl])):
                    blocks.setdefault((x0 + xl, y, z0 + zl), P("bricks"))
        if lk.get("quoins"):                    # stone or contrasting brick dressings up the corners
            corner = edge & (ndimage.convolve(inside.astype(int), np.ones((3, 3), int), mode="constant") <= 4)
            q = P({"cream": "smooth_sandstone", "buff": "smooth_sandstone", "red": "bricks"}[lk["quoins"]])
            for zl, xl in zip(*np.nonzero(corner)):
                for y in range(fl + 1, int(top[zl, xl])):
                    blocks.setdefault((x0 + xl, y, z0 + zl), q)
        roofmat[sub] = np.where(inside, P(full), roofmat[sub])
        # shopfronts: glazed ground floor with a coloured fascia on the road side of shops, pubs, cafés
        shop_colour = (lm or {}).get("shopfront")
        fascias = [lk["fascia"]] if lk.get("fascia") else st.get("fascias") or FASCIAS  # this shop's, else the street's
        if not shop_colour and (kind in ("retail", "commercial", "supermarket") or t.get("shop") or i in shop_units or
                                lk.get("fascia") or                   # a shopfront seen on Street View
                                t.get("amenity") in ("pub", "cafe", "restaurant", "bar", "fast_food", "bank",
                                                     "pharmacy", "post_office")):
            shop_colour = fascias[(h >> 7) % len(fascias)]
        if not shop_colour and st.get("family") == "town" and inside.sum() < 400:
            near_main = ndimage.binary_dilation(main_road[z0:z1, x0:x1], iterations=12)
            if (near_main & inside).any() and (h % 3):
                shop_colour = fascias[(h >> 7) % len(fascias)]
        if shop_colour:
            front = edge & ndimage.binary_dilation(roadish[z0:z1, x0:x1], iterations=4)
            for zl, xl in zip(*np.nonzero(front)):
                X, Z = x0 + xl, z0 + zl
                pf = shops.plain_front(X, Z)
                if pf is not None:                           # a plain brick front (Waitrose), with picture panels
                    if pf:
                        blocks[(X, fl + 1, Z)] = blocks[(X, fl + 2, Z)] = P(pf)
                    continue
                if lm and lm.get("sign_only"):              # sash windows, just the name board
                    continue
                blocks[(X, fl + 1, Z)] = P("glass") if (X + Z) % 4 else P("dark_oak_planks")
                blocks[(X, fl + 2, Z)] = P("glass") if (X + Z) % 4 else P("dark_oak_planks")
                blocks[(X, fl + 3, Z)] = P(shop_colour)
                if lm and lm.get("canopy"):   # a canopy over the shop windows, one block out
                    for dx_c, dz_c in DIRS.values():
                        a_, c_ = zl + dz_c, xl + dx_c
                        if 0 <= a_ < inside.shape[0] and 0 <= c_ < inside.shape[1] and not inside[a_, c_]:
                            blocks.setdefault((X + dx_c, fl + 3, Z + dz_c), P(lm["canopy"], type="top"))
            if front.any():
                stats.setdefault("shopfronts", 0)
                stats["shopfronts"] += 1
                # the shop's real name on a sign on the fascia, facing the street
                sname = (shops.NOW.get(t.get("name")) or t).get("name") or (shop_names.get(b["id"]) if not b.get("part") else None)
                snum = num_text(t.get("addr:housenumber"))
                if (sname or snum) and not (lm or {}).get("gables", {}).get("sign"):   # else it goes on the gable
                    fz, fx = np.argwhere(front)[len(np.argwhere(front)) // 2]
                    for name_, (dx, dz) in DIRS.items():
                        a_, c_ = fz + dz, fx + dx
                        if 0 <= a_ < inside.shape[0] and 0 <= c_ < inside.shape[1] and not inside[a_, c_]:
                            SX, SZ = int(x0 + c_), int(z0 + a_)
                            blocks[(SX, fl + 3, SZ)] = P("dark_oak_wall_sign", facing=name_)
                            words = (sname or "").split()
                            lines, cur = [], ""
                            for w_ in words:
                                if len(cur) + len(w_) + 1 > 15 and cur:
                                    lines.append(cur)
                                    cur = w_
                                else:
                                    cur = (cur + " " + w_).strip()
                            lines = ([l_ for l_ in lines + [cur] if l_][:3 if snum else 4]) + ([snum] if snum else [])
                            G.setdefault("sign_texts", []).append((SX, int(fl) + 3, SZ, lines) +
                                                                  (((lm or {}).get("sign_colour"),) if (lm or {}).get("sign_colour") else ()))
                            stats["named"] = stats.get("named", 0) + 1
                            if snum:
                                plaqued.add(b["id"])
                            break
        church = kind in ("church", "chapel") or t.get("amenity") == "place_of_worship" or bool(lm and lm.get("church"))
        ws = {"lancet": 1, "tall": 2, "sash": 4}.get(lm.get("windows"), 0) if lm else (1 if church else 2 if st.get("family") == "school" else 0)
        if not lm and ws == 0 and shop_colour:
            ws = 5   # over a shop: white-framed sash windows, like the Victorian shopping streets (no proud sills)
        if kind in ("garage", "garages"):
            ws = 3   # no windows
        if ws:
            winstyle[sub] = np.where(inside, ws, winstyle[sub])
        if ws == 1:
            church_dress(P, blocks, inside, edge, x0, z0, fl, G["ground"][z0:z1, x0:x1], bid[z0:z1, x0:x1])
        if lm:
            if lm.get("dress"):
                landmarks.dressings(P, blocks, inside, edge, x0, z0, fl, top, lm)
            if "tower" in lm and not b.get("part"):          # on the main wing only
                pk = np.unravel_index(np.argmax(np.where(inside, rel, -99)), rel.shape)
                landmarks.tower(P, blocks, inside, fl, fl + int(round(rel[pk])), (x0 + pk[1], z0 + pk[0]),
                                lm["tower"], P(full), P(stair) if stair else None)
            if lm.get("colonnade") and not b.get("part"):
                landmarks.colonnade(P, blocks, inside, x0, z0, fl, (ry - 1) if rkind == "flat" else ey, lm["colonnade"])
            if lm.get("terrace") and not b.get("part"):
                # a paved terrace at floor level along the south front, balustraded, steps down at its middle
                south = np.zeros_like(inside)
                for k in range(1, 7):
                    south[k:] |= inside[:-k]
                south &= ~inside & (bid[z0:z1, x0:x1] == 0)
                rim = south & ~np.roll(south, -1, 0)
                mid = int(np.median(np.nonzero(rim)[1])) if rim.any() else -1
                for zl, xl in zip(*np.nonzero(south)):
                    X, Z = x0 + xl, z0 + zl
                    for y in range(int(G["ground"][Z, X]) + 1, fl + 1):
                        blocks[(X, y, Z)] = P("smooth_stone")
                    if rim[zl, xl] and abs(xl - mid) > 2:
                        blocks[(X, fl + 1, Z)] = P("sandstone_wall", up="true", east="low", west="low",
                                                   north="none", south="none")
                    elif rim[zl, xl]:
                        for k in range(fl - int(G["ground"][Z, X])):
                            blocks[(X, fl - k, Z + k)] = P("sandstone_stairs", facing="north", half="bottom",
                                                         shape="straight")
            if lm.get("glass_bay"):
                # a tall glazed bay up the middle of the road-facing wall, framed in the wall's brick
                d_r = ndimage.distance_transform_edt(~roadish[z0:z1, x0:x1])
                face = np.argwhere(edge & (d_r <= d_r[edge].min() + 3))
                if len(face):
                    zc, xc = face[len(face) // 2]
                    for zl, xl in face:
                        if abs(zl - zc) + abs(xl - xc) <= 3:
                            for y in range(fl + 2, int(top[zl, xl])):
                                frame = abs(zl - zc) + abs(xl - xc) == 3 or (y - fl) % 4 == 0
                                blocks[(x0 + xl, y, z0 + zl)] = P(WALLS[lm["walls"]]) if frame else P(lm["glass_bay"])
            if lm.get("parapet"):
                blocks.update(connect({(x0 + xl, int(top[zl, xl]) + 1, z0 + zl) for zl, xl in zip(*np.nonzero(edge))},
                                      lm["parapet"], P))
            if lm.get("yews"):
                # flint wall + a row of clipped yew drums along the nearest road, 2 m inside it
                rd = np.isin(surface[z0:z1, x0:x1], (3, 5))
                dist_r = ndimage.distance_transform_edt(~rd)
                line = (dist_r >= 2) & (dist_r < 3) & ~inside & (bid[z0:z1, x0:x1] == 0)
                for k, (zl, xl) in enumerate(np.argwhere(line)):
                    g0 = int(G["ground"][z0 + zl, x0 + xl])
                    blocks[(x0 + xl, g0 + 1, z0 + zl)] = P("andesite_wall", up="true", north="none", south="none",
                                                             east="none", west="none")
                    if k % 3 == 0:
                        for dy in range(2, 6):
                            blocks[(x0 + xl, g0 + dy, z0 + zl)] = P("spruce_leaves", persistent="true")
            if lm.get("gables") and not b.get("part"):
                gs = lm["gables"]
                cen = [] if gs.get("sign") else None
                landmarks.gables(P, blocks, inside, edge, bid, x0, z0, top, P(WALLS[wname]), P(full),
                                 P(gs.get("cope") or lm["dress"] or WALLS[wname]), gs, cen)
                for SX, SY, SZ, side in (cen or [])[:1]:          # the name board up on the gable
                    blocks[(SX, SY, SZ)] = P("dark_oak_wall_sign", facing=side)
                    G.setdefault("sign_texts", []).append((SX, SY, SZ, gs["sign"]) +
                                                          ((lm["sign_colour"],) if lm.get("sign_colour") else ()))
            if lm.get("ivy"):
                ivy(P, blocks, edge, bid, G["ground"], x0, z0, fl, top, lm["ivy"])
            if lm.get("stacks"):
                stacks(P, blocks, inside, top, x0, z0, lm["stacks"])
            if lm.get("vane"):
                pk = np.argwhere(inside & (top == top[inside].max()))[0]
                blocks[(x0 + pk[1], int(top.max()) + 1, z0 + pk[0])] = P("lightning_rod")
            print(f"landmark: {lm['name']} ({rkind} roof, eave {eave:.1f} m, ridge {ridge:.1f} m)")
        edge_all[sub] |= edge
        floors_every[sub] = np.where(inside, 3, floors_every[sub])
        # stairs on the slopes: each faces up its own slope (the low side's opposite neighbour is higher);
        # ridge and hip-corner cells with no clear uphill keep the full block
        if stair and rkind != "flat":
            zz, xx = np.nonzero(inside)
            for zl, xl in zip(zz, xx):
                y = top[zl, xl]
                if y <= ey - 1:
                    continue

                def nb(dx, dz):
                    a_, c_ = zl + dz, xl + dx
                    if 0 <= a_ < top.shape[0] and 0 <= c_ < top.shape[1] and inside[a_, c_]:
                        return top[a_, c_]
                    return -999
                def straight(dx, dz):   # the roof edge runs on level both sides (not a zigzag on a diagonal wall)
                    return nb(dz, dx) == y and nb(-dz, -dx) == y
                faces = [OPP[name] for name, (dx, dz) in DIRS.items()
                         if nb(dx, dz) < y and nb(-dx, -dz) > y and straight(dx, dz)]
                if len(faces) == 1:
                    blocks[(x0 + xl, int(y), z0 + zl)] = P(stair, facing=faces[0], half="bottom", shape="straight")
                elif not faces:
                    lows = [name for name, (dx, dz) in DIRS.items() if nb(dx, dz) < y and straight(dx, dz)]
                    if len(lows) == 1:   # eaves row: one low side, the rest level
                        blocks[(x0 + xl, int(y), z0 + zl)] = P(stair, facing=OPP[lows[0]], half="bottom",
                                                                shape="straight")
                        # the eave: the slope carries on one block past the wall, a step lower (not over a
                        # neighbour, so party walls stay flush)
                        ox, oz = DIRS[lows[0]]
                        X_, Z_ = x0 + xl + ox, z0 + zl + oz
                        if 0 <= Z_ < bid.shape[0] and 0 <= X_ < bid.shape[1] and bid[Z_, X_] == 0 \
                                and int(y) - 1 > fl + 2:
                            blocks.setdefault((X_, int(y) - 1, Z_), P(stair, facing=OPP[lows[0]], half="bottom",
                                                                      shape="straight", waterlogged="false"))
        # inside: a staircase up to the first floor along one wall, and a few furnishings per floor
        stair_xz = set()
        furn, hall = None, None
        pas = passage[z0:z1, x0:x1] & inside
        pas_wall = ndimage.binary_dilation(pas, structure=np.ones((3, 3), bool)) & inside & ~pas & ~edge
        if i in shop_units and ws != 1:                      # a shop: fitted out for what it sells, no stairs
            rd = roadish[z0:z1, x0:x1]
            shops.fit(G, P, blocks, inside, edge, bid[z0:z1, x0:x1] != 0, x0, z0, fl, shop_units[i],
                      ndimage.distance_transform_edt(~rd) if rd.any() else np.zeros(rd.shape), h, stats, top, pas | pas_wall,
                      seen=lk.get("fascia"))
        elif kind in HOUSE_KINDS and not big and not lm and ey - fl >= 5:
            stats["two_storey"] = stats.get("two_storey", 0) + 1
            inner = inside & ~edge
            cells = np.argwhere(inner & ndimage.binary_dilation(edge))   # just inside the walls
            run = None
            for zl, xl in cells:
                for name, (dx, dz) in DIRS.items():
                    # a cell to step on from, 3 steps, and a landing on the first floor at the top
                    path = [(zl + dz * k, xl + dx * k) for k in range(-1, 4)]
                    if all(0 <= a < inside.shape[0] and 0 <= c < inside.shape[1] and inner[a, c] for a, c in path):
                        run = (path, name)
                        break
                if run:
                    break
            if run:
                stats["stairs"] = stats.get("stairs", 0) + 1
                path, name = run
                for k, (a, c) in enumerate(path[1:4]):
                    X, Z = x0 + c, z0 + a
                    blocks[(X, fl + 1 + k, Z)] = P("oak_stairs", facing=name, half="bottom", shape="straight")
                    for y in range(fl + 2 + k, min(fl + 5 + k, fl + 6, top[a, c])):   # not into the floor above
                        blocks[(X, y, Z)] = P("air")                    # stairwell through the first floor (or the roof)
                a, c = path[0]
                for y in (fl + 1, fl + 2):
                    blocks[(x0 + c, y, z0 + a)] = P("air")              # the foot of the stairs
                a, c = path[4]
                for y in (fl + 4, fl + 5):
                    if y < top[a, c]:
                        blocks[(x0 + c, y, z0 + a)] = P("air")          # the landing
                stair_xz = {(x0 + c, z0 + a) for a, c in path}
            furn = (inner, set(run[0]) if run else set(), 3)
        elif kind in HOUSE_KINDS and not big and not lm and inside.sum() >= 20:
            stats["one_storey"] = stats.get("one_storey", 0) + 1     # a bungalow: bed and all on the ground floor
            furn = (inside & ~edge, set(), 0)
        elif big and ws != 1 and kind not in ("garage", "garages", "shed", "hut", "carport", "church", "chapel") \
                and inside.sum() >= 40:
            n = big_interior(P, blocks, inside, edge, top, x0, z0, fl, kind in ("school", "college") or st.get("family") == "school")
            stats["big_stairs"] = stats.get("big_stairs", 0) + n
            stats["side_doors"] = stats.get("side_doors", 0) + side_doors(
                P, blocks, G, inside, edge, bid, x0, z0, fl, DOORS[(h >> 9) % len(DOORS)])
        if pas.any():                                         # the passage: paved, open at both ends, walled
            for zl, xl in zip(*np.nonzero(pas_wall)):
                for y in (fl + 1, fl + 2):
                    blocks[(x0 + xl, y, z0 + zl)] = P(WALLS[wname])
            for zl, xl in zip(*np.nonzero(pas)):
                blocks[(x0 + xl, fl, z0 + zl)] = P("stone_bricks")
                for y in (fl + 1, fl + 2):
                    blocks[(x0 + xl, y, z0 + zl)] = P("air")
            stats["passages"] = stats.get("passages", 0) + 1
        # flat-roofed blocks: a parapet round the roof edge, a plant room on top of the big ones, and balconies
        # on apartment blocks (a slab ledge + glass rail under every other upper-floor window row)
        if rkind == "flat" and not lm and kind not in ("garage", "garages", "shed", "hut", "carport"):
            cap = P("smooth_stone_slab", type="bottom")
            for zl, xl in zip(*np.nonzero(edge)):
                blocks.setdefault((x0 + xl, int(top[zl, xl]) + 1, z0 + zl), cap)
            if inside.sum() > 300:
                core = np.argwhere(inside & (ndimage.distance_transform_edt(inside) >= 4))
                if len(core):
                    zc, xc = core[len(core) // 2]
                    for dz in range(-2, 3):
                        for dx in range(-2, 3):
                            a_, c_ = zc + dz, xc + dx
                            if 0 <= a_ < inside.shape[0] and 0 <= c_ < inside.shape[1] and inside[a_, c_]:
                                blocks[(x0 + c_, int(top[a_, c_]) + 1, z0 + a_)] = P("light_gray_concrete")
                                blocks[(x0 + c_, int(top[a_, c_]) + 2, z0 + a_)] = P("light_gray_concrete")
            if kind == "apartments" and ry - fl >= 8:
                front = edge & ndimage.binary_dilation(roadish[z0:z1, x0:x1], iterations=15)
                balc = {}
                for zl, xl in zip(*np.nonzero(front)):
                    for name, (dx, dz) in DIRS.items():
                        a_, c_ = zl + dz, xl + dx
                        if 0 <= a_ < inside.shape[0] and 0 <= c_ < inside.shape[1] and not inside[a_, c_] and \
                                bid[z0 + a_, x0 + c_] == 0:
                            for y in range(fl + 3, ry - 1, 3):
                                if ((x0 + xl) + (z0 + zl)) % 4 in (1, 2):
                                    blocks.setdefault((x0 + c_, y, z0 + a_), P("smooth_stone_slab", type="top"))
                                    balc.setdefault((x0 + c_, y + 1, z0 + a_), dx == 0)
                            break
                for (X, y, Z), ew in balc.items():                 # balcony glass: along the wall, bent at corners
                    nb = {k for k, (dx, dz) in DIRS.items() if (X + dx, y, Z + dz) in balc}
                    along = {"east", "west"} if ew else {"north", "south"}
                    blocks.setdefault((X, y, Z), P("glass_pane", **{k: str(k in (nb if nb - along else along)).lower()
                                                                    for k in DIRS}))
        # Tudor beams on the upper storey for some streets
        if tudor:
            zz, xx = np.nonzero(edge)
            for zl, xl in zip(zz, xx):
                if (x0 + xl + z0 + zl) % 3 == 0:
                    for y in range(fl + 4, min(ey, top[zl, xl])):
                        blocks[(x0 + xl, y, z0 + zl)] = P("dark_oak_log")
        # chimney for houses with pitched roofs: on the ridge near one end
        # (high street shops too)
        if rkind != "flat" and (not big or small_shop) and not lm and kind not in ("garage", "garages", "shed"):
            ridge = inside & (top >= top[inside].max() - 1)
            # attached houses: the stack sits on the party wall (the ridge cell next to the neighbour)
            party = ridge & ndimage.binary_dilation((bid[z0:z1, x0:x1] > 0) & ~inside)
            ridge_cells = np.argwhere(party) if party.any() else np.argwhere(ridge & (top == top[inside].max()))
            if len(ridge_cells):
                zl, xl = ridge_cells[len(ridge_cells) // 2] if party.any() else (
                    ridge_cells[0] if (h & 1) else ridge_cells[-1])
                for y in range(int(top[zl, xl]) - 1, int(top[zl, xl]) + 2):
                    blocks[(x0 + xl, y, z0 + zl)] = P("bricks")
                blocks[(x0 + xl, int(top[zl, xl]) + 2, z0 + zl)] = P("flower_pot")
        # front door: the wall cell nearest a road/path, on the outside face (garages: an up-and-over door)
        garage = kind in ("garage", "garages")
        if kind not in ("shed", "hut") and inside.sum() >= 12:
            rz, rx = np.nonzero(roadish[z0 - 15 if z0 >= 15 else 0:z1 + 15, x0 - 15 if x0 >= 15 else 0:x1 + 15])
            oz, ox = (z0 - 15 if z0 >= 15 else 0), (x0 - 15 if x0 >= 15 else 0)
            ez, ex = np.nonzero(edge)
            if not len(rz):                 # up a long drive: face the nearest road or path, however far
                zc, xc = (z0 + z1) // 2, (x0 + x1) // 2
                rz, rx = np.array([road_iz[zc, xc] - oz]), np.array([road_ix[zc, xc] - ox])
            if len(rz) and len(ez):
                dd = (ez[:, None] + z0 - (rz[None] + oz)) ** 2 + (ex[:, None] + x0 - (rx[None] + ox)) ** 2
                if not garage:
                    # a door only in a straight wall: one outside face, wall both sides, a room behind it, so a
                    # closed door seals the house (on a stair-stepped corner you could walk round it)
                    def sealed(a, c):
                        outs = [(dx, dz) for dx, dz in DIRS.values()
                                if not (0 <= a + dz < inside.shape[0] and 0 <= c + dx < inside.shape[1]
                                        and inside[a + dz, c + dx])]
                        if len(outs) != 1:
                            return False
                        dx, dz = outs[0]
                        if bid[z0 + a + dz, x0 + c + dx] or (x0 + c + dx, z0 + a + dz) in G.get("bay_xz", ()):
                            return False                        # a party wall or a neighbour's bay, not a way out
                        a2, c2 = a - dz, c - dx
                        return (0 <= a2 < inside.shape[0] and 0 <= c2 < inside.shape[1] and inside[a2, c2]
                                and not edge[a2, c2])
                    ok = np.array([sealed(a, c) for a, c in zip(ez, ex)])
                    if not ok.any():            # too small or crooked for a sealed door: any wall with open
                        ok = np.array([any(bid[z0 + a + dz, x0 + c + dx] == 0 for dx, dz in DIRS.values())
                                       for a, c in zip(ez, ex)])   # ground outside, so it still gets its number
                        stats["odd_doors"] = stats.get("odd_doors", 0) + 1
                    if not ok.any():
                        stats["no_door"] = stats.get("no_door", 0) + 1
                        continue
                    dd = np.where(ok[:, None], dd, np.inf)
                j = int(np.argmin(dd.min(1)))
                dz_, dx_ = ez[j], ex[j]
                # which side is outside
                for name, (dx, dz) in DIRS.items():
                    a, c = dz_ + dz, dx_ + dx
                    if 0 <= a < inside.shape[0] and 0 <= c < inside.shape[1] and not inside[a, c] and garage:
                        # white up-and-over doors on the road-facing wall: one 2 wide on a garage, a row with a
                        # pier between each on a block of lock-ups
                        line = [(a2, c2) for a2, c2 in zip(*np.nonzero(edge)) if abs((a2 - dz_) * dz + (c2 - dx_) * dx) <= 2
                                and not (0 <= a2 + dz < inside.shape[0] and 0 <= c2 + dx < inside.shape[1]
                                         and inside[a2 + dz, c2 + dx])]
                        line.sort(key=lambda v: v[1] * abs(dz) + v[0] * abs(dx))   # along the wall
                        k0 = next(k for k, v in enumerate(line) if v == (dz_, dx_))
                        doors = line[1:-1] if kind == "garages" else line[max(0, min(k0 - 1, len(line) - 2)):][:2]
                        for k, (a2, c2) in enumerate(doors):
                            if kind == "garages" and k % 3 == 2:
                                continue
                            for y in (fl + 1, fl + 2):
                                blocks[(x0 + c2, y, z0 + a2)] = P("white_concrete")
                        break
                    if not (0 <= a < inside.shape[0] and 0 <= c < inside.shape[1] and inside[a, c]) \
                            and bid[z0 + a, x0 + c] == 0:
                        door = DOORS[(h >> 9) % len(DOORS)]
                        X, Z = x0 + dx_, z0 + dz_
                        blocks[(X, fl + 1, Z)] = P(door, facing=name, half="lower", hinge="left", open="false")
                        blocks[(X, fl + 2, Z)] = P(door, facing=name, half="upper", hinge="left", open="false")
                        hall = (Z - dz - z0, X - dx - x0)
                        if (X - dx, Z - dz) not in stair_xz:          # the hall inside the door stays clear,
                            for y in (fl + 1, fl + 2):                    # stamped again last like the steps
                                blocks[(X - dx, y, Z - dz)] = P("air")
                                G.setdefault("doorstep_blocks", {})[(X - dx, y, Z - dz)] = P("air")
                        G.setdefault("doorsteps", []).append((X + dx, fl, Z + dz))
                        G.setdefault("door_xz", set()).add((X + dx, Z + dz))
                        G.setdefault("front_doors", []).append((X, Z, dx, dz))
                        doorstep(P, blocks, G, X, Z, dx, dz, fl, name)
                        # porch canopy over the door: a slab hood on brackets (Victorian/Edwardian), a tiled
                        # lean-to porch (1930s), a flat timber canopy (1960s)
                        fam = st.get("family")
                        OX, OZ = X + dx, Z + dz
                        # (no hood where steps climb out of a sunk doorway: you'd hit your head on it)
                        if not lm and not shop_colour and G["ground"][OZ, OX] <= fl:
                            if fam in ("victorian_terrace", "victorian_villa", "grey_terrace", "riverside_villa"):
                                blocks[(OX, fl + 3, OZ)] = P("stone_brick_slab", type="top")
                            elif fam in ("interwar_semi", "interwar_detached", "postwar_council"):
                                for k in (-1, 0, 1):
                                    PX, PZ = OX + dz * k, OZ + dx * k
                                    blocks.setdefault((PX, fl + 3, PZ), P(stair, facing=OPP[name], half="bottom",
                                                                          shape="straight") if stair else P(full))
                            elif fam in ("estate_6070", "modern"):
                                for k in (-1, 0, 1):
                                    blocks.setdefault((OX + dz * k, fl + 3, OZ + dx * k), P("spruce_slab", type="bottom"))
                        if st.get("family") in BAY_FAMILIES and not lm and not shop_colour:
                            add_bay(P, blocks, inside, bid[z0:z1, x0:x1], dz_, dx_, dx, dz, x0, z0, fl,
                                    ey, P(WALLS[wname]), P(full), st["family"], stats,
                                    upper=P(WALLS[uname]) if uname and st["family"].startswith("interwar") else None,
                                    gable=tudor and rkind != "flat" and st["family"].startswith("interwar"),
                                    roof_top=top, stair=stair, G=G)
                        # the house number on a plaque beside the door, facing the street (after the bay, so it
                        # takes the free side); no room either side: over the door, in place of the porch hood
                        num = t.get("addr:housenumber")
                        hname = t.get("addr:housename") or (t.get("name") if kind in ("house", "detached", "bungalow")
                                                             else None)   # e.g. the Lock House, mapped by name
                        words, lines = (hname or "").split(), []
                        for w_ in words:                    # a house name over up to three lines of the plaque
                            if lines and len(lines[-1]) + len(w_) < 14:
                                lines[-1] += " " + w_
                            else:
                                lines.append(w_)
                        lines = lines[:3] + ([num_text(num)] if num else [])
                        if lines and not shop_colour:
                            spots = [(X + dx + dz * k, fl + 2, Z + dz + dx * k) for k in (1, -1)]
                            spots = [(SX, SY, SZ) for SX, SY, SZ in spots
                                     if 0 <= SZ - dz - z0 < inside.shape[0] and 0 <= SX - dx - x0 < inside.shape[1]
                                     and edge[SZ - dz - z0, SX - dx - x0] and (SX, SY, SZ) not in blocks]
                            SX, SY, SZ = (spots or [(X + dx, fl + 3, Z + dz)])[0]
                            blocks[(SX, SY, SZ)] = P("dark_oak_wall_sign", facing=name)
                            G.setdefault("sign_texts", []).append(
                                (int(SX), int(SY), int(SZ), lines, "white"))
                            stats["numbered"] = stats.get("numbered", 0) + 1
                            plaqued.add(b["id"])
                        break
        if furn:
            inner_, keep_, up_ = furn
            if hall:                                           # the hall inside the front door and the cell past it
                keep_ = keep_ | {hall, (2 * hall[0] - (Z - z0), 2 * hall[1] - (X - x0))}
            before = set(blocks)
            two = rooms(P, blocks, inner_, edge, x0, z0, fl, ey, keep_, hall, h, up_)
            # a low upstairs under a hipped roof: furniture where the roof comes down would replace the tiles
            # (seen from above as holes); drop it, and a bed's other half with it
            H_, W_ = top.shape
            gone = {k for k in set(blocks) - before
                    if 0 <= k[2] - z0 < H_ and 0 <= k[0] - x0 < W_ and k[1] >= top[k[2] - z0, k[0] - x0]}
            for k in list(gone):
                if P.entries[blocks[k]][0].endswith("_bed"):
                    gone |= {(k[0] + a, k[1], k[2] + c) for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1))
                             if (k[0] + a, k[1], k[2] + c) in blocks and (k[0] + a, k[1], k[2] + c) not in before
                             and P.entries[blocks[(k[0] + a, k[1], k[2] + c)]][0].endswith("_bed")}
            for k in gone:
                del blocks[k]
            stats["under_roof"] = stats.get("under_roof", 0) + len(gone)
            if two:
                stats["two_rooms"] = stats.get("two_rooms", 0) + 1
            if ROOMLOG is not None:                           # debug: a camera spot in the middle of each house
                a_, c_ = np.unravel_index(np.argmax(ndimage.distance_transform_cdt(inner_)), inner_.shape)
                ROOMLOG.write(f"{b['id']}\t{kind}\t{int(inner_.sum())}\t{two}\t{x0 + c_}\t{z0 + a_}\t{fl}\t{up_}\n")
    # wings split off one big building (layers.split_big): a doorway through the wall between two of them
    # where their floors are level, so the inside joins up
    links = {}
    for dz, dx in ((0, 1), (1, 0)):
        a_, b_ = bid[:bid.shape[0] - dz, :bid.shape[1] - dx], bid[dz:, dx:]
        for z, x in zip(*np.nonzero((a_ != b_) & (a_ > 0) & (b_ > 0))):
            p, q = int(a_[z, x]), int(b_[z, x])
            joined = frozenset((buildings[p]["id"], buildings[q]["id"])) in JOINS
            if (joined or "part" in buildings[p] and buildings[p]["id"] == buildings[q]["id"]) \
                    and base[z, x] == base[z + dz, x + dx]:
                links.setdefault((p, q, dz), []).append((z, x))
    for (p, q, dz), cells in links.items():
        dx = 1 - dz
        cells = [(z, x) for z, x in cells                    # a straight stretch of wall, not a corner
                 if all(bid[z + k * dx, x + k * dz] == p and bid[z + dz + k * dx, x + dx + k * dz] == q for k in (-1, 1))]
        if cells:
            z, x = cells[len(cells) // 2]
            fl = int(base[z, x])
            wide = (-1, 0, 1) if frozenset((buildings[p]["id"], buildings[q]["id"])) in JOINS else (0,)
            for j in wide:                                   # along the wall
                for k in (-1, 0, 1, 2):                      # through it, both buildings' walls
                    for y in (fl + 1, fl + 2):
                        blocks[(x + k * dx + j * dz, y, z + k * dz + j * dx)] = P("air")
    print("doorways between wings:", len(links))
    missed = [b_ for b_ in buildings[1:] if b_ and b_["id"] not in plaqued
              and (b_["tags"].get("addr:housenumber") or b_["tags"].get("addr:housename"))
              and b_["tags"].get("building") in HOUSE_KINDS]
    # the rest (too small or odd for a front door): a plaque on the outside wall nearest a road or path
    rd_d, (rd_z, rd_x) = ndimage.distance_transform_edt(~roadish, return_indices=True)
    idx_of = {b_["id"]: i_ for i_, b_ in enumerate(buildings) if b_}
    late = 0
    _area = {a_["id"]: a_ for a_ in _osm["areas"]}
    for b_ in missed:
        zz, xx = np.nonzero(bid == idx_of[b_["id"]])
        if not len(zz) and b_["id"] in _area:              # swallowed by a bigger outline drawn over it: the
            ring = np.array(_area[b_["id"]]["rings"][0])      # cells of that outline within 4 of where it stands
            pt = ring[:-1].mean(0)                                # (turned to the grid like its neighbours)
            if b_.get("turn"):
                th, tx, tz = b_["turn"]
                c_ = np.array([_E0 + tx, _N1 - tz])
                R = np.array([[np.cos(-th), -np.sin(-th)], [np.sin(-th), np.cos(-th)]])
                pt = R @ (pt - c_) + c_
            cx_, cz_ = pt[0] - _E0, _N1 - pt[1]
            Z_, X_ = np.nonzero(bid)
            near = (Z_ - cz_) ** 2 + (X_ - cx_) ** 2 <= 9
            zz, xx = Z_[near], X_[near]
        best = None
        for up in (2, 3):                                   # eye level, else one higher above a porch or wall
            for z, x in zip(zz, xx):
                for name, (dx, dz) in DIRS.items():
                    X, Z = x + dx, z + dz
                    if not (0 <= Z < H and 0 <= X < W) or bid[Z, X] or (X, int(base[z, x]) + up, Z) in blocks:
                        continue
                    d_ = rd_d[Z, X]
                    if best is None or d_ < best[0]:
                        best = (d_, X, Z, name, int(base[z, x]) + up - 2)
            if best:
                break
        if best:
            t = b_["tags"]
            num = t.get("addr:housenumber")
            lines = [w_ for w_ in (t.get("addr:housename") or "").split()][:2] + ([num_text(num)] if num else [])
            _, X, Z, name, fl = best
            blocks[(X, fl + 2, Z)] = P("dark_oak_wall_sign", facing=name)
            G.setdefault("sign_texts", []).append((int(X), fl + 2, int(Z), lines, "white"))
            plaqued.add(b_["id"])
            late += 1
    missed = [b_ for b_ in missed if b_["id"] not in plaqued]
    print("late plaques:", late, "numbered homes without a plaque:", len(missed), [b_["id"] for b_ in missed[:12]])
    print("roofs:", stats)
    G["h_blocks"] = blocks
    front_paths(G, surface, bid)
    front_boundaries(G, P, bid, surface, buildings, styles, streets)
    # lowest roof block per cell: down to one above the lowest neighbour in the same building, so slopes are solid
    lo = roofY.astype(np.int32)
    for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
        same = np.roll(bid, sh, ax) == bid
        lo = np.where(same & (bid > 0), np.minimum(lo, np.roll(roofY, sh, ax).astype(np.int32) + 1), lo)
    lo = np.minimum(lo, roofY)
    # a lone top tile (every neighbour lower) would only touch them at its edges: fill one under it
    nbmax = np.full(roofY.shape, -999, np.int32)
    for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
        nbmax = np.where(np.roll(bid, sh, ax) == bid, np.maximum(nbmax, np.roll(roofY, sh, ax).astype(np.int32)), nbmax)
    lo = np.where((bid > 0) & (nbmax > -999) & (nbmax < roofY), np.minimum(lo, roofY.astype(np.int32) - 1), lo)
    # windows only in outside walls: a wall cell with one side open to the garden (not a party wall, not the wall
    # between a house and its extension, not a stepped corner), 2 wide with 3 of wall between, like real houses
    diff = sum((np.roll(bid, s, a) != bid).astype(np.int8) for a in (0, 1) for s in (1, -1))
    open_ = sum((np.roll(bid, s, a) == 0).astype(np.int8) for a in (0, 1) for s in (1, -1))
    faces_ew = (np.roll(bid, 1, 1) != bid) | (np.roll(bid, -1, 1) != bid)
    zz, xx = np.indices(bid.shape)
    outer = edge_all & (bid > 0) & (diff == 1) & (open_ == 1)
    winok = outer & np.isin(np.where(faces_ew, zz, xx) % 5, (1, 2))
    # a wall at an angle to the grid is a staircase of cells open on two sides: windows there too (not at a
    # real corner, whose neighbours are straight wall), every third cell, so a diagonal street isn't blank
    ns_open = (np.roll(bid, 1, 0) == 0) | (np.roll(bid, -1, 0) == 0)
    ew_open = (np.roll(bid, 1, 1) == 0) | (np.roll(bid, -1, 1) == 0)
    stair = edge_all & (bid > 0) & (diff == 2) & (open_ == 2) & ns_open & ew_open
    stair &= sum(np.roll(np.roll(stair, s, 0), t, 1) for s in (1, -1) for t in (1, -1)) > 0   # steps touch corner to corner
    outer = outer | stair
    winok = winok | (stair & (xx % 3 == 1))
    # a narrow front (the gable end to the street) can fall between the grid's windows and be all door:
    # a window two cells either side of a front door with none near it
    for X, Z, dx, dz in G.get("front_doors", []):
        along = [(Z + dx * k, X + dz * k) for k in (-4, -3, -2, 2, 3, 4)]   # the door's own cell doesn't count
        along = [(a, c) for a, c in along if 0 <= a < bid.shape[0] and 0 <= c < bid.shape[1] and bid[a, c] == bid[Z, X]]
        if not any(winok[a, c] and outer[a, c] for a, c in along):
            for k in (-2, 2):
                a, c = Z + dx * k, X + dz * k
                if 0 <= a < bid.shape[0] and 0 <= c < bid.shape[1] and outer[a, c]:
                    winok[a, c] = True
    # over shops: one tall narrow sash every third cell, the rhythm of a Victorian shopping street
    winok5 = (outer & ~stair & (np.where(faces_ew, zz, xx) % 3 == 1)) | (stair & (xx % 3 == 1))
    G.update(h_out=outer, h_wok=winok, h_wok5=winok5)
    G.update(h_win=winstyle, h_up=upmat, h_roof=roofY, h_base=base, h_wall=wallmat, h_rooftop=roofmat, h_edge=edge_all, h_lo=lo.astype(np.int16),
             h_blocks=blocks)


BRICK_WALLS = []
STAINED = None


def stamp_factory(G, P):
    BRICK_WALLS[:] = [P(WALLS[k]) for k in ("red_brick", "orange_brick", "buff_brick", "grey_brick")]
    global STAINED
    STAINED = np.array([P(c + "_stained_glass") for c in ("blue", "red", "yellow", "blue", "purple", "light_blue")])
    sill_block = P("smooth_stone")
    white = P("smooth_quartz")
    proud = P("smooth_stone_slab", type="top", waterlogged="false")
    glass, floor = P("gray_stained_glass"), P("oak_planks")   # reads dark from outside like real windows, lets daylight in
    by_chunk = {}
    for (x, y, z), blk in G["h_blocks"].items():
        by_chunk.setdefault((x // 16, z // 16), []).append((x, y, z, blk))
    dirt = P("dirt")

    def stamp(b, x0, z0, g, w, s, Y):
        sl = np.s_[z0:z0 + 16, x0:x0 + 16]
        wall = G["h_wall"][sl]
        if wall.shape != (16, 16) or not wall.any():
            extra = by_chunk.get((x0 // 16, z0 // 16))
            if not extra:
                return
        inb = wall > 0
        fl = G["h_base"][sl].astype(np.int32)
        top = G["h_roof"][sl].astype(np.int32)
        edge = G["h_edge"][sl]
        rooftop = G["h_rooftop"][sl]
        if inb.any():
            b[:] = np.where(inb[None] & (Y > fl) & (Y <= top + 6), 0, b)            # clear the volume
            b[:] = np.where(inb[None] & (Y <= fl) & (Y > g), dirt, b)              # fill under the floor
            b[:] = np.where(inb[None] & (Y == fl), floor, b)
            rel = Y - fl
            storey_floor = inb & ~edge & (G["h_win"][sl] != 1)    # churches: one open nave, no upper floors
            b[:] = np.where(storey_floor[None] & (rel > 0) & (rel % 3 == 0) & (Y < top - 1), floor, b)
            walls = edge & inb
            b[:] = np.where(walls[None] & (Y > fl) & (Y < top), wall[None], b)
            up = G["h_up"][sl]
            b[:] = np.where((walls & (up > 0))[None] & (Y > fl + 3) & (Y < top), up[None], b)
            X = np.arange(16)[None, None, :] + x0
            Z = np.arange(16)[None, :, None] + z0
            ws = G["h_win"][sl][None]
            outer = G["h_out"][sl][None]
            win = np.where(ws == 5, G["h_wok5"][sl][None], G["h_wok"][sl][None]) & ((ws == 0) | (ws >= 4)) \
                & ((rel % 3 == 1) | (rel % 3 == 2))
            # churches: tall narrow lancets; civic: tall mullioned pairs
            win |= outer & (ws == 1) & (rel >= 2) & (rel <= 5) & ((X + Z) % 3 == 1)
            win |= outer & (ws == 2) & ((rel % 4 == 1) | (rel % 4 == 2) | (rel % 4 == 3)) & ((X + Z) % 3 != 0)
            placed = win & (Y > fl) & (Y < top) & ((b == wall[None]) | (b == up[None]))
            b[:] = np.where(placed, glass, b)
            # churches: stained glass in the lancets
            b[:] = np.where(placed & (ws == 1), STAINED[(X * 7 + Y * 3 + Z * 5) % len(STAINED)], b)
            # sash windows: a white head and sill on each (white sides too read as pillars between windows)
            sash = placed & (ws >= 4)
            if sash.any():
                ring = np.zeros_like(sash)
                ring[1:] |= sash[:-1]
                ring[:-1] |= sash[1:]
                b[:] = np.where(ring & ~placed & walls[None] & ((b == wall[None]) | (b == up[None])), white, b)
            # pale sills under and lintels over the windows, on brick walls only
            brickish = np.isin(wall, BRICK_WALLS)[None]
            lintel, sill = np.zeros_like(placed), np.zeros_like(placed)
            lintel[1:] = placed[:-1]         # cell above a window = lintel
            sill[:-1] = placed[1:]           # cell below = sill
            sill = lintel ^ sill             # brick between storeys stays brick, so windows don't run together
            b[:] = np.where(sill & ~placed & brickish & (b == wall[None]), sill_block, b)
            # proud sills: a stone slab sticking out under each window, where there's air outside (upper floors;
            # ground-floor windows start at knee height on the ground). shortcut: not across a chunk edge
            under = np.zeros_like(placed)
            under[:-1] = placed[1:] & ~placed[:-1]
            under &= walls[None] & (rel >= 3)              # upper floors only: never in front of a door
            under &= ws != 5                                # over shops the sash's white sill is enough (a slab reads as a shelf)
            for ax, sh in ((1, 1), (1, -1), (2, 1), (2, -1)):
                out = np.roll(under, sh, axis=ax)
                if ax == 1:
                    out[:, 0 if sh == 1 else -1, :] = False
                else:
                    out[:, :, 0 if sh == 1 else -1] = False
                b[:] = np.where(out & ~inb[None] & (b == 0), proud, b)
            lo = G["h_lo"][sl].astype(np.int32)
            b[:] = np.where(inb[None] & (Y >= lo) & (Y <= top), rooftop[None], b)
        for x, y, z, blk in by_chunk.get((x0 // 16, z0 // 16), ()):
            if 0 <= y + 64 < b.shape[0]:
                b[y + 64, z - z0, x - x0] = blk
    return stamp


FRONT = {"grey_terrace": "wall", "riverside_villa": "hedge", "victorian_terrace": "wall", "victorian_villa": "wall", "cottage": "hedge", "interwar_semi": "hedge",
         "interwar_detached": "hedge", "postwar_council": "hedge", "estate_6070": None, "modern": "wall",
         "town": None}


LEAFY = {"riverside_villa", "victorian_villa", "cottage", "interwar_semi", "interwar_detached"}   # gardens behind hedges


def front_paths(G, surface, bid):
    """A paved path from each front door straight to the nearest pavement or road, over the front lawn.
    Front walls and hedges are laid on grass only, so they leave a gap where the path meets them."""
    road = np.isin(surface, (3, 4, 5))
    _, (rz, rx) = ndimage.distance_transform_edt(~road, return_indices=True)
    # houses set well back (a wide verge or a slip road in front): a pavement runs along the row ~8 m out from
    # the doors, joining each house to its neighbours, and the front paths stop at it
    SET_BACK, OUT = 14, 8
    drive = G.setdefault("drive", np.zeros(surface.shape, np.int8))
    far = []
    for x, _, z in G.get("doorsteps", []):
        if 0 <= z < surface.shape[0] and 0 <= x < surface.shape[1]:
            tz, tx = rz[z, x], rx[z, x]
            dist = np.hypot(tz - z, tx - x)
            if SET_BACK < dist <= 45:
                far.append((x + (tx - x) * OUT / dist, z + (tz - z) * OUT / dist))
    far = np.array(far).reshape(-1, 2)
    for i, (ax, az) in enumerate(far):
        d = np.hypot(far[:, 0] - ax, far[:, 1] - az)
        d[i] = np.inf
        for j in np.argsort(d)[:2]:                              # the neighbour each side
            if d[j] > 30:
                break
            bx, bz = far[j]
            for k in range(int(d[j] * 2) + 1):
                t = k / max(d[j] * 2, 1)
                cx, cz = ax + (bx - ax) * t, az + (bz - az) * t
                for ox, oz in ((0, 0), (1, 0), (0, 1), (1, 1)):     # 2 wide
                    X, Z = int(cx) + ox, int(cz) + oz
                    if 0 <= Z < surface.shape[0] and 0 <= X < surface.shape[1] and not bid[Z, X] \
                            and surface[Z, X] == 1:
                        surface[Z, X] = 5
    print("set-back rows: pavement along", len(far), "front doors")
    road = np.isin(surface, (3, 4, 5))
    _, (rz, rx) = ndimage.distance_transform_edt(~road, return_indices=True)
    n = 0
    for x, _, z in G.get("doorsteps", []):
        if not (0 <= z < surface.shape[0] and 0 <= x < surface.shape[1]):
            continue
        tz, tx = rz[z, x], rx[z, x]
        steps = int(max(abs(tz - z), abs(tx - x)))
        if steps > 20:
            continue
        pz, px = z, x
        for k in range(steps + 1):
            cz = int(round(z + (tz - z) * k / max(steps, 1)))
            cx = int(round(x + (tx - x) * k / max(steps, 1)))
            if bid[cz, cx] or surface[cz, cx] not in (1, 9):
                break
            surface[cz, cx] = 9   # "paved": a front path, not pavement (front walls follow pavements only)
            if cz != pz and cx != px and not bid[pz, cx] and surface[pz, cx] == 1:
                surface[pz, cx] = 9   # a slanting path joins edge to edge, not only at the corners
            pz, px = cz, cx
        n += 1
        # driveway: 3 wide, parallel to the path, 4 m to one side, across the front garden (track = gravel)
        if steps < 3:
            continue
        dz_, dx_ = (tz - z) / steps, (tx - x) / steps
        side = (-dx_, dz_)
        cells = set()
        for off in (4, 5, 6):
            for k in range(steps + 1):
                cz = int(round(z + dz_ * k + side[0] * off))
                cx = int(round(x + dx_ * k + side[1] * off))
                if not (0 <= cz < surface.shape[0] and 0 <= cx < surface.shape[1]):
                    break
                if bid[cz, cx] or surface[cz, cx] not in (1, 7):
                    continue
                cells.add((cz, cx))
        for a, c in list(cells):              # a slanting drive's rounding leaves holes: fill any with drive both sides
            for da, dc in ((1, 0), (0, 1)):
                h_ = (a + da, c + dc)
                if (a + 2 * da, c + 2 * dc) in cells and h_ not in cells and 0 <= h_[0] < surface.shape[0] \
                        and 0 <= h_[1] < surface.shape[1] and surface[h_] == 1 and not bid[h_]:
                    cells.add(h_)
        kind_ = 1 + (x * 31 + z * 17) % 3     # gravel, tarmac or block paving, house by house
        for a, c in cells:
            surface[a, c] = 7
            drive[a, c] = kind_
        drives = G.setdefault("drives", [])
        drives.append((int(round(z + dz_ * (steps // 2) + side[0] * 5)), int(round(x + dx_ * (steps // 2) + side[1] * 5)),
                       abs(dx_) > abs(dz_)))
    print("front paths:", n)


def fill_diagonals(cells, ground, ok, blocks):
    """A wall or fence running diagonally only touches at corners (a row of posts): fill one cell of each
    step, on ok ground at the same height, so it joins up."""
    for (x, y, z) in list(cells):
        for dx, dz in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            if (x + dx, y, z + dz) in cells and (x + dx, y, z) not in cells and (x, y, z + dz) not in cells:
                for fx, fz in ((x + dx, z), (x, z + dz)):
                    k = (fx, int(ground[fz, fx]) + 1, fz)
                    if k[1] == y and ok[fz, fx] and k not in blocks:
                        cells[k] = True
                        break


def step_up(cells, blocks):
    """On a slope a wall or fence steps up a block from one cell to the next, and the two don't join: the
    lower one gets a second block, level with its higher neighbour, as a stepped garden wall has."""
    for (x, y, z) in list(cells):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + 1, z + dz) in cells and (x, y + 1, z) not in blocks:
                cells[(x, y + 1, z)] = True
                break


def front_boundaries(G, P, bid, surface, buildings, styles, streets):
    """Front garden walls and hedges: on grass right beside the pavement or road, in front of houses, by family
    (Victorian brick walls, interwar privet hedges, open-plan 1960s lawns)."""
    road = np.isin(surface, (3, 4, 5))
    grass = surface == 1
    beside = grass & ndimage.binary_dilation(road, np.ones((3, 3), bool)) & (bid == 0)   # 3x3, so a wall along a diagonal street joins up
    d, (iz, ix) = ndimage.distance_transform_edt(bid == 0, return_indices=True)
    near = beside & (d <= 14)
    zz, xx = np.nonzero(near)
    wall, cap = P("brick_wall"), None
    hedge0 = P("oak_leaves", persistent="true")
    HEDGES = [P(n, persistent="true") for n in ("dark_oak_leaves", "spruce_leaves", "oak_leaves", "jungle_leaves")]
    droad = ndimage.distance_transform_edt(~road)
    blocks = G["h_blocks"]
    ground = G["ground"]
    n = 0
    walls_at, fences_at = {}, {}
    for z, x in zip(zz, xx):
        b = buildings[bid[iz[z, x], ix[z, x]]]
        if not b or b["tags"].get("building") not in HOUSE_KINDS:
            continue
        st = styles.get(streets.get(b["id"], ""), {})
        kind = st["front"] if "front" in st else FRONT.get(st.get("family"), None)   # surveyed, or by era
        if kind == "mixed":                          # a different boundary house by house
            kind = ("hedge", "wall", "fence", None)[zlib.crc32(b["id"].encode()) % 4]
        if not kind:                                 # (front paths and drives already break it: the gateways)
            continue
        g = int(ground[z, x])
        h_ = zlib.crc32(b["id"].encode())
        leafy = st.get("family") in LEAFY or st.get("front") == "hedge"   # or surveyed as hedged
        # leafy streets: privet, conifer, laurel or beech, two or three blocks tall, one kind per house
        hedge = HEDGES[(h_ >> 4) % len(HEDGES)] if leafy else hedge0
        tall = 3 if leafy and (h_ >> 8) % 2 else 2
        if kind == "wall":
            walls_at[(x, g + 1, z)] = True
            if leafy and (h_ >> 12) % 2:          # a hedge just inside the wall, as most Heights front walls have
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    X, Z = x + dx, z + dz
                    if 0 <= Z < grass.shape[0] and 0 <= X < grass.shape[1] and grass[Z, X] and not near[Z, X] \
                            and droad[Z, X] > droad[z, x] and bid[Z, X] == 0 and abs(int(ground[Z, X]) - g) <= 1:
                        gz = int(ground[Z, X])
                        for k in range(1, tall + 1):
                            blocks.setdefault((X, gz + k, Z), hedge)
        elif kind == "fence":
            fences_at[(x, g + 1, z)] = True
        else:
            for k in range(1, tall + 1):
                blocks.setdefault((x, g + k, z), hedge)
        n += 1
    fill_diagonals(walls_at, ground, grass & (bid == 0), blocks)
    step_up(walls_at, blocks)
    # gate piers: the wall cell either side of a front path or drive is a brick post with a stone cap
    for (x, y, z) in walls_at:
        if any(0 <= z + dz < surface.shape[0] and 0 <= x + dx < surface.shape[1]
               and surface[z + dz, x + dx] in (7, 9) and (x + dx, y, z + dz) not in walls_at
               and (x - dx, y, z - dz) in walls_at             # the gap is in line with the wall, not beside it
               for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            if (x, y, z) not in blocks:                 # never over a doorstep the house builder kept
                blocks[(x, y, z)] = P("bricks")
                blocks.setdefault((x, y + 1, z), P("smooth_stone_slab", type="bottom"))
    for k, v in connect(walls_at, "brick_wall", P).items():
        blocks.setdefault(k, v)
    fences_at = {k: True for k in fences_at if k not in blocks}    # joined up with the garden fences below
    print("front garden walls/hedges/fences:", n, "of them fence:", len(fences_at))
    garden_fences(G, P, bid, surface, buildings, d, iz, ix, road, fences_at)


def garden_fences(G, P, bid, surface, buildings, d, iz, ix, road, front=()):
    """Fences between neighbouring gardens: where the nearest house changes, on grass within 25 m of the
    houses, away from the road (fronts are open, walled or hedged instead)."""
    near = bid[iz, ix]
    house = np.zeros(len(buildings), bool)
    for i, b in enumerate(buildings):
        if b and b["tags"].get("building") in HOUSE_KINDS:
            house[i] = True
    ok = (surface == 1) & (bid == 0) & (d <= 25) & house[near]
    droad = ndimage.distance_transform_edt(~road)
    ok &= droad > droad[iz, ix] + 1          # behind the house (back gardens only; fronts stay open)
    split = np.zeros_like(ok)
    split[:, :-1] |= near[:, :-1] != near[:, 1:]
    split[:-1, :] |= near[:-1, :] != near[1:, :]
    cells = ok & split
    for z, x in zip(*np.nonzero(cells)):     # a house across the road isn't this garden's (verges at junctions)
        t = np.linspace(0, 1, int(d[z, x]) + 2)
        if road[np.rint(z + (iz[z, x] - z) * t).astype(int), np.rint(x + (ix[z, x] - x) * t).astype(int)].any():
            cells[z, x] = False
    ground = G["ground"]
    blocks = G["h_blocks"]
    fence = {}
    for z, x in zip(*np.nonzero(cells)):
        k = (int(x), int(ground[z, x]) + 1, int(z))
        if k not in blocks:
            fence[k] = True
    fence.update(front)                      # front and side fences as one set, so they join where they meet
    # a boundary running diagonally only touches at corners: fill one cell of each step so the fence joins up,
    # then drop posts still standing alone
    fill_diagonals(fence, ground, (surface == 1) & (bid == 0), blocks)
    step_up(fence, blocks)
    fence = {k: v for k, v in fence.items()
             if any((k[0] + dx, k[1], k[2] + dz) in fence for dx, dz in DIRS.values())}
    for k, v in connect(fence, "spruce_fence", P, wall=False).items():
        blocks[k] = v
    print("garden fence blocks:", len(fence))
    garden_life(G, P, bid, surface, buildings, d, iz, ix, road, house, droad)


def garden_life(G, P, bid, surface, buildings, d, iz, ix, road, house, droad):
    """Front gardens: flower beds and shrubs along the house front. Back gardens: a shed near the far end."""
    rng = np.random.default_rng(71)
    ground = G["ground"]
    blocks = G["h_blocks"]
    grass = (surface == 1) & (bid == 0) & house[bid[iz, ix]]
    front = grass & (droad < droad[iz, ix]) & (d <= 2)
    for x, _, z in G.get("doorsteps", []):                  # nothing planted in or beside a doorway
        front[max(0, z - 2):z + 3, max(0, x - 2):x + 3] = False
    flowers = [P("poppy"), P("dandelion"), P("blue_orchid"), P("allium"), P("oxeye_daisy"), P("cornflower"),
               P("pink_tulip"), P("red_tulip"), P("white_tulip"), P("lilac", half="lower")]
    shrub = P("azalea_leaves", persistent="true")
    nf = 0
    for z, x in zip(*np.nonzero(front)):
        r = rng.random()
        g = int(ground[z, x])
        if r < 0.45:
            f = flowers[rng.integers(len(flowers))]
            blocks.setdefault((int(x), g + 1, int(z)), f)
            if f == flowers[-1]:
                blocks.setdefault((int(x), g + 2, int(z)), P("lilac", half="upper"))
            nf += 1
        elif r < 0.6:
            blocks.setdefault((int(x), g + 1, int(z)), shrub)
    # back gardens: a stone patio against the back wall, and planted borders along the fences between gardens
    behind = grass & (droad > droad[iz, ix] + 1) & (d <= 25)
    patio = P("polished_andesite")
    npat = 0
    for z, x in zip(*np.nonzero(behind & (d <= 2))):
        g = int(ground[z, x])
        if (int(x), g + 1, int(z)) not in blocks and (int(x), g, int(z)) not in blocks:
            blocks[(int(x), g, int(z))] = patio
            npat += 1
    # sheds: for each house, the back-garden cell furthest from the road (within 25 m) gets a 3x2 shed
    back = grass & (droad > droad[iz, ix] + 6) & (d >= 8) & (d <= 25)
    owner = np.where(back, bid[iz, ix], 0)
    # a spot where the whole 3x3 is this garden's level grass, with the door's step (2 north of the middle) too
    gi = ground.astype(np.int32)
    fit = (ndimage.minimum_filter(owner, 3) == ndimage.maximum_filter(owner, 3)) & (owner > 0) \
        & (ndimage.minimum_filter(gi, 3) == ndimage.maximum_filter(gi, 3))
    fit[2:] &= (owner[:-2] == owner[2:]) & (gi[:-2] == gi[2:])
    fit[:2] = False
    centre = ndimage.maximum_position(np.where(fit, d, 0), np.where(fit, owner, 0), index=np.arange(1, len(buildings)))
    idx = [(zc - 1, xc - 1) for zc, xc in centre]                 # the shed's north-west corner
    # only big back gardens: a 3x3 shed would swallow a small terrace garden
    room = ndimage.sum(back, owner, index=np.arange(1, len(buildings)))
    wall, roof = P("spruce_planks"), P("dark_oak_slab", type="bottom")
    ns = 0
    for i, pos in enumerate(idx, start=1):
        if not house[i] or (i * 2654435761) % 10 >= 6 or room[i - 1] < 150:
            continue
        z, x = pos
        if not fit[z + 1, x + 1]:
            continue
        g = int(ground[z, x])
        # 3x3 with a room in the middle, the door in the middle of the north wall, so you go in, not round it
        cells = [(z + a, x + b) for a in (0, 1, 2) for b in (0, 1, 2)]
        if not all(0 <= a < back.shape[0] and 0 <= b < back.shape[1] and back[a, b] and owner[a, b] == i
                   for a, b in cells):
            continue
        fz, fx = z - 1, x + 1                                      # in front of the door: open, level grass
        if not (0 <= fz and back[fz, fx] and int(ground[fz, fx]) == g and (fx, g + 1, fz) not in blocks):
            continue
        for a, b in cells:
            hollow = (a, b) == (z + 1, x + 1)
            blocks[(b, g + 1, a)] = P("air") if hollow else wall
            blocks[(b, g + 2, a)] = P("air") if hollow else wall
            blocks[(b, g + 3, a)] = roof
        blocks[(x + 1, g, z + 1)] = P("spruce_planks")                 # a wooden floor
        blocks[(x + 1, g + 1, z)] = P("spruce_door", facing="south", half="lower", hinge="left", open="false")
        blocks[(x + 1, g + 2, z)] = P("spruce_door", facing="south", half="upper", hinge="left", open="false")
        G.setdefault("keep_clear", []).extend([(fx, fz), (x + 1, z + 1)])   # no tree trunk in it or on its doorstep
        G.setdefault("shed_xz", set()).update([(b, a) for a, b in cells] + [(fx, fz)])   # nor a mapped fence
        ns += 1
    print(f"front-garden flowers: {nf}, sheds: {ns}")
    # (after the sheds, so a flower never takes a shed's doorstep)
    near = bid[iz, ix]
    split = np.zeros_like(behind)
    split[:, :-1] |= near[:, :-1] != near[:, 1:]
    split[:-1, :] |= near[:-1, :] != near[1:, :]
    border = behind & (d > 3) & ~split & ndimage.binary_dilation(split & behind)
    for x, z in G.get("keep_clear", []):
        border[z, x] = False                                         # shed doorsteps
    for z, x in zip(*np.nonzero(border)):
        r = rng.random()
        k = (int(x), int(ground[z, x]) + 1, int(z))
        if r < 0.3:
            f = flowers[rng.integers(len(flowers) - 1)]          # no lilac: tall ones would top the fence
            blocks.setdefault(k, f)
        elif r < 0.45:
            blocks.setdefault(k, shrub)
    print(f"back-garden patio blocks: {npat}, border cells: {int(border.sum())}")


def connect(cells, name, P, wall=True):
    """Gives walls/fences their side connections (Minecraft draws a lone post otherwise)."""
    out = {}
    for (x, y, z) in cells:
        sides = {}
        for side, (dx, dz) in DIRS.items():
            on = (x + dx, y, z + dz) in cells
            sides[side] = ("low" if on else "none") if wall else ("true" if on else "false")
        if wall:
            straight = (sides["north"] == sides["south"] == "low" and sides["east"] == sides["west"] == "none") or \
                       (sides["east"] == sides["west"] == "low" and sides["north"] == sides["south"] == "none")
            sides["up"] = "false" if straight else "true"
        out[(x, y, z)] = P(name, **sides)
    return out
