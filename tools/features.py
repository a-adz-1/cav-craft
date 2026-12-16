"""Extra things stamped into the world on top of terrain and buildings: spawn, trees, bridges,
the beach, the lock, swans. build_world calls setup() once, then each stamp per chunk."""
import json
import os

import numpy as np

from box import E0, N1
import glass_check

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}   # (dx, dz)


def xz(e, n):
    return int(round(e - E0)), int(round(N1 - n))


def setup(G, P, lidar):
    global PAL
    PAL = P
    STAMPED.clear()
    G["stamps"] = []
    G["block_entities"] = {}
    import lock
    for x, y, z, lines, *colour in G.get("sign_texts", []):   # shop names and house numbers from the house builder
        pad = [""] * ((4 - len(lines)) // 2)
        G["block_entities"].setdefault((x // 16, z // 16), []).append(
            lock.sign_entity(x, y, z, (pad + [l.replace('"', "'") for l in lines])[:4], *colour))
    # spawn in the shopping centre: just inside St Martins Precinct (an outline) from its Church Street (north)
    # side, looking south down it between the shops
    way = next(l for l in json.load(open("build/osm.json"))["lines"] if l["tags"].get("name") == "St Martins Precinct")
    pts = np.array([xz(*p) for p in way["pts"]], float)
    north = pts[pts[:, 1] <= pts[:, 1].min() + 1]
    x, z = int(round(north[:, 0].mean())), int(round(north[:, 1].mean())) + 3
    G["spawn"] = (x, int(G["ground"][z, x]) + 1, z)
    G["spawn_yaw"] = 0.0                                  # Minecraft yaw 0 = facing south

    bridge_setup(G, lidar)
    # bridge_setup raises some road: grade the roads again so those lifts ease in, before anything stands on them
    from grade import road_grade
    rd = np.isin(G["surface"], (3, 4, 5)) & G["mask"] & (G["water"] == -999)
    G["ground"][:] = np.floor(road_grade(G["ground"].astype(np.float32), rd, 0.5) + 0.5)
    import lock
    lock.setup(G, P, json.load(open("build/levels.json")))
    G["stamps"].append(beach(G, P))
    G["stamps"].append(bridge_stamp(G, P))
    G["stamps"].append(swans(G, P))
    G["stamps"].extend(streets(G, P))
    G["stamps"].append(credits_sign(G, P))
    bar_stamp = barriers(G, P)
    G["stamps"].append(structures(G, P, lidar))
    moorings(G, P)
    animals(G, P)
    G["stamps"].append(furniture(G, P))
    G["stamps"].append(precincts(G, P))
    G["stamps"].append(alto_terrace(G, P))
    G["stamps"].append(cars(G, P))
    G["stamps"].append(christchurch_mast(G, P))
    G["stamps"].append(churchyards(G, P))
    G["stamps"].append(street_signs(G, P))
    G["stamps"].append(weirs(G, P))
    G["stamps"].append(leisure(G, P))
    G["stamps"].append(car_parks(G, P))
    G["stamps"].insert(1, countryside(G, P))
    G["stamps"].append(allotments(G, P))
    G["stamps"].append(bar_stamp)        # mapped fences and walls after the allotments, so crops don't cut them
    G["stamps"].append(crossings(G, P))
    G["stamps"].append(island_paths(G, P))
    G["stamps"].append(winter_wonderland(G, P))
    G["stamps"].append(data_signs(G, P))
    river_boats(G)
    G["stamps"].append(barges(G, P))
    G["stamps"].append(cinema(G, P))
    G["stamps"].append(heights_school(G, P))
    G["stamps"].append(play_parks(G, P))
    G["stamps"].append(school_treasure(G, P))
    G["stamps"].append(xmas_centre(G, P))
    G["stamps"].append(centre_bollards(G, P))
    G["stamps"].append(petrol_stations(G, P))
    # ways cut by hand between a shop's wings (shops.SPECIAL): after everything the house builder wrote
    G["stamps"].append(block_stamp({k: P(v) if isinstance(v, str) else P(v[0], facing=v[1])
                                    for k, v in G.get("shop_open", {}).items()}))
    G["stamps"].append(duck_pond(G, P))
    marina(G, P)
    G["stamps"].insert(0, waterside(G, P))   # first, so swans, boats-in-lanes and bridges win
    G["trees"] = find_trees(G, lidar["vom"])
    for bx0, bz0, bx1, bz1 in G.get("no_trees", []):           # keep crowns off the cinema screen, treasure trees
        t = G["trees"]
        r = t[:, 4]
        G["trees"] = t[~((t[:, 0] >= bx0 - r) & (t[:, 0] <= bx1 + r) & (t[:, 1] >= bz0 - r) & (t[:, 1] <= bz1 + r))]
    if G.get("no_trunk"):                                      # no trunk through a garden shed
        t = G["trees"]
        G["trees"] = t[[(int(a), int(c)) not in G["no_trunk"] for a, c in t[:, :2]]]
    print("trees:", len(G["trees"]))
    G["stamps"].append(tree_stamp(G, P))
    G["stamps"].append(block_stamp(G.get("doorstep_blocks", {})))   # door steps last: nothing buries them
    join_panes(G["stamps"])


# ---- trees from the EA vegetation object model ------------------------------------------------

def find_trees(G, vom):
    """One tree per canopy peak: (x, z, ground y, height, crown radius, kind)."""
    from scipy import ndimage
    v = np.nan_to_num(vom, nan=0.0)
    v = ndimage.gaussian_filter(v, 1.0)
    peak = (v == ndimage.maximum_filter(v, size=7)) & (v >= 3.0)
    peak &= G["mask"] & (G["building"] == 0) & (G["water"] == -999) & (G["surface"] != 10)   # no trees on the beach
    # a street tree's canopy peak can sit over the road: move its trunk to the nearest verge/garden cell
    hard = np.isin(G["surface"], (3, 4, 5, 6, 8, 9, 18))
    zs, xs = np.nonzero(peak)
    hs = v[zs, xs]
    soft = G["mask"] & ~hard & (G["building"] == 0) & (G["water"] == -999)
    _, (sz, sx) = ndimage.distance_transform_edt(~soft, return_indices=True)
    moved = hard[zs, xs]
    zs, xs = np.where(moved, sz[zs, xs], zs), np.where(moved, sx[zs, xs], xs)
    print("street trees moved off the road:", int(moved.sum()))
    if G.get("keep_clear"):
        kc = np.zeros(G["mask"].shape, bool)
        for cx_, cz_ in G["keep_clear"]:
            kc[max(0, cz_ - 1):cz_ + 2, max(0, cx_ - 1):cx_ + 2] = True
        keep = ~kc[zs, xs]
        zs, xs, hs = zs[keep], xs[keep], hs[keep]
    # crown radius: how far the canopy stays above half the peak height, sampled on 8 rays
    r = np.full(len(zs), 1.0)
    for dz, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        step = np.hypot(dz, dx)
        reach = np.zeros(len(zs))
        alive = np.ones(len(zs), bool)
        for k in range(1, 9):
            zz = np.clip(zs + dz * k, 0, v.shape[0] - 1)
            xx = np.clip(xs + dx * k, 0, v.shape[1] - 1)
            alive &= v[zz, xx] > hs * 0.5
            reach[alive] = k * step
        r += reach / 8
    r = np.clip(r, 1.5, 7.0)
    rng = np.random.default_rng(7)
    kind = rng.choice(4, len(zs), p=[0.6, 0.2, 0.12, 0.08])   # oak, birch, spruce, dark oak
    g = G["ground"][zs, xs]
    return np.stack([xs, zs, g, np.round(hs), r, kind], axis=1)


def tree_stamp(G, P):
    logs = [P("oak_log"), P("birch_log"), P("spruce_log"), P("dark_oak_log")]
    leaves = [P(n, persistent="true") for n in ("oak_leaves", "birch_leaves", "spruce_leaves", "dark_oak_leaves")]
    shrubs = [P(n, persistent="true") for n in ("azalea_leaves", "oak_leaves", "dark_oak_leaves")]
    from scipy import ndimage
    # roadside verges and front gardens: grass within 6 m of a road or pavement (parks and back gardens stay mown)
    under = (G["surface"] == 1) & (G["building"] == 0) & \
        (ndimage.distance_transform_edt(~np.isin(G["surface"], (3, 4, 5))) <= 6)
    buckets = {}
    for t in G["trees"]:
        x, z, r = int(t[0]), int(t[1]), t[4]
        for cz in range((z - int(r) - 1) // 16, (z + int(r) + 1) // 16 + 1):
            for cx in range((x - int(r) - 1) // 16, (x + int(r) + 1) // 16 + 1):
                buckets.setdefault((cx, cz), []).append(t)
    Y_MIN = -64

    def stamp(b, x0, z0, g, w, s, Y):
        X = np.arange(16)[None, None, :] + x0
        Z = np.arange(16)[None, :, None] + z0
        # headroom: no leaves within 4 m over a road, 3 m over pavements, paths and paving (as Arnis does),
        # and none below 2 m anywhere (doorways, garden sheds and paths stay clear; crowns don't sit on the
        # ground) or inside a building
        over = np.where(np.isin(s, (3, 4)), 4, np.where(np.isin(s, (5, 6, 8, 9)), 3, 2))
        bld = np.zeros((16, 16), bool)
        part = G["building"][z0:z0 + 16, x0:x0 + 16] > 0
        bld[:part.shape[0], :part.shape[1]] = part
        solid = b != 0                                   # under a building's roof, not over it: crowns may overhang
        roof = b.shape[0] - 1 - np.argmax(solid[::-1], axis=0)
        clear = (Y <= (g + over)[None]) | (bld & solid.any(0))[None] & (np.arange(b.shape[0])[:, None, None]
                                                                         <= roof[None])
        for x, z, gy, h, r, kind in buckets.get((x0 // 16, z0 // 16), ()):
            x, z, gy, h, kind = int(x), int(z), int(gy), int(h), int(kind)
            if kind == 2:   # spruce: a cone
                cy = gy + h * 0.55
                d = np.hypot(X - x, Z - z)
                cone = (Y > gy + h * 0.25) & (Y <= gy + h) & (d <= r * (gy + h - Y) / (h * 0.75) + 0.5)
                leaf = cone
            else:
                ry = max(2.0, min(r * 1.1, h * 0.35))
                cy = gy + h - ry                    # crown top at the measured height, rounded not flat
                q = ((X - x) ** 2 + (Z - z) ** 2) / r ** 2 + (Y - cy) ** 2 / ry ** 2
                # ragged edge: the outer shell is patchy so neighbouring crowns don't merge into one sheet
                noise = ((X * 73 + Y * 37 + Z * 151 + x * 7) % 10) / 10.0
                leaf = (q <= 0.7) | ((q <= 1.0) & (noise < 0.6))
            put = leaf & (b == 0) & ~clear
            b[put] = leaves[kind]
            if kind != 2:   # undergrowth under a broadleaf crown on a roadside verge or front garden
                gx, gz = np.arange(16) + x0, np.arange(16) + z0
                dd = np.hypot(gx[None, :] - x, gz[:, None] - z)
                noise = ((gx[None, :] * 92821 + gz[:, None] * 68917 + x * 31) % 100) / 100.0
                um = np.zeros((16, 16), bool)
                part_u = under[z0:z0 + 16, x0:x0 + 16]
                um[:part_u.shape[0], :part_u.shape[1]] = part_u
                um &= (dd >= 1.5) & (dd <= r * 0.85) & (noise < 0.35)
                for lz, lx in zip(*np.nonzero(um)):
                    for k in (1, 2) if noise[lz, lx] < 0.12 else (1,):
                        yy = int(g[lz, lx]) + k - Y_MIN
                        if 0 <= yy < b.shape[0] and b[yy, lz, lx] == 0:
                            b[yy, lz, lx] = shrubs[(lx + lz) % len(shrubs)]
            if x0 <= x < x0 + 16 and z0 <= z < z0 + 16:
                top = int(min(gy + h - 1, max(cy, gy + 2)))
                lx, lz = x - x0, z - z0
                ys = np.arange(gy + 1, top + 1) - Y_MIN
                ys = ys[(ys >= 0) & (ys < b.shape[0])]
                col = b[ys, lz, lx]
                b[ys, lz, lx] = np.where((col == 0) | np.isin(col, leaves), logs[kind], col)
    return stamp


# ---- bridges: decks at the DSM height along each OSM bridge way ----------------------------

BRIDGE_WIDTH = {"primary": 11, "secondary": 10, "tertiary": 8, "residential": 6, "unclassified": 6,
                "service": 4, "footway": 3, "cycleway": 4, "path": 3, "pedestrian": 4, "steps": 3}


# the footway along Caversham Weir and its two 2 m side spurs: weirs() builds that walkway itself; a second deck
# here put its railings across the first and blocked it (found by glass_check)
WEIR_WALK = ("w32781514", "w1435657146", "w695107052", "w695107053")


def bridge_setup(G, lidar):
    from scipy import ndimage
    dsm = np.nan_to_num(lidar["dsm"], nan=-999.0)
    Hh, Ww = G["mask"].shape
    deck = np.full((Hh, Ww), -999, np.int32)
    kind = np.zeros((Hh, Ww), np.int8)
    centre = np.zeros((Hh, Ww), bool)
    arch = np.full((Hh, Ww), -999, np.int32)   # underside of the arch (fill from here up to the deck)
    FOOT = ("footway", "cycleway", "path", "pedestrian", "steps")
    # road bridges first: a footbridge mapped alongside a road bridge (its pavement) takes the road's deck
    # rather than sitting beside it at its own height
    for br in sorted(json.load(open("build/bridges.json")), key=lambda b: b["tags"].get("highway") in FOOT):
        t = br["tags"]
        hw = t.get("highway")
        if hw not in BRIDGE_WIDTH or br["id"] in WEIR_WALK:
            continue
        pts = np.array([xz(e, n) for e, n in br["pts"]], float)
        seg = np.diff(pts, axis=0)
        L = np.hypot(seg[:, 0], seg[:, 1])
        samples = np.concatenate([pts[i] + seg[i] * np.linspace(0, 1, max(2, int(L[i] * 2)))[:, None]
                                  for i in range(len(seg))])
        si = np.round(samples).astype(int)
        ok = (si[:, 0] >= 0) & (si[:, 0] < Ww) & (si[:, 1] >= 0) & (si[:, 1] < Hh)
        if not ok.all() or not G["mask"][si[:, 1], si[:, 0]].any():
            continue
        # the deck is the low part of the DSM across the bridge (parapets, lamps and cars stick up)
        w = BRIDGE_WIDTH[hw]
        ys = []
        for x, z in si:
            win = dsm[max(0, z - 2):z + 3, max(0, x - 2):x + 3]
            win = win[win > -999]
            ys.append(np.percentile(win, 30) if win.size else -999)
        ys = ndimage.median_filter(np.array(ys), size=15, mode="nearest")
        # ease the deck down to the road at both ends: no steeper than 1 block per 4 m (samples are 0.5 m)
        gs = np.array([G["ground"][z, x] if 0 <= z < Hh and 0 <= x < Ww else -999 for x, z in si], float)
        dry = np.array([0 <= z < Hh and 0 <= x < Ww and G["water"][z, x] == -999 for x, z in si])

        def street(p, d):
            """Ground of the street just past a bridge end: first dry cell within 12 m out along the road."""
            for r in range(1, 13):
                X, Z = (p + d * r).round().astype(int)
                if 0 <= Z < Hh and 0 <= X < Ww and G["mask"][Z, X] and G["water"][Z, X] == -999:
                    return G["ground"][Z, X]
            return None
        k = np.arange(len(ys))
        u0 = (samples[0] - samples[1]) / max(np.hypot(*(samples[0] - samples[1])), 1e-9)
        u1 = (samples[-1] - samples[-2]) / max(np.hypot(*(samples[-1] - samples[-2])), 1e-9)
        g0, g1 = street(samples[0], u0), street(samples[-1], u1)
        if g0 is not None:                                       # ease down to the street at each end
            ys = np.minimum(ys, g0 + 1 + k / 8)
        if g1 is not None:
            ys = np.minimum(ys, g1 + 1 + (len(ys) - 1 - k) / 8)
        ys = np.where(dry, np.maximum(ys, gs), ys)
        ys = np.round(ys).astype(int)
        r = w / 2
        # arches: over each run of water under the bridge, one arch per ≤45 m, springing from the water at the
        # piers and rising to 2 below the deck at mid-span (road bridges only; footbridges are light girders)
        wet = np.array([G["water"][z, x] > -999 for x, z in si])
        soffit = np.full(len(si), -999)
        if hw not in ("footway", "cycleway", "path", "pedestrian", "steps") and wet.any():
            i = 0
            while i < len(wet):
                if not wet[i]:
                    i += 1
                    continue
                j = i
                while j < len(wet) and wet[j]:
                    j += 1
                n = max(1, int(np.ceil((j - i) / 2 / 45)))           # samples are 0.5 m apart
                bounds = np.linspace(i, j, n + 1)
                for a, b_ in zip(bounds[:-1], bounds[1:]):
                    for k in range(int(a), int(b_)):
                        t = (k - a) / max(b_ - a, 1)
                        wl = G["water"][si[k, 1], si[k, 0]]
                        soffit[k] = int(round(wl + (ys[k] - 2 - wl) * (1 - (2 * t - 1) ** 4)))
                i = j
        for (x, z), y, so in zip(samples, ys, soffit):
            for dz in range(-int(r) - 1, int(r) + 2):
                for dx in range(-int(r) - 1, int(r) + 2):
                    if dx * dx + dz * dz <= r * r:
                        X, Z = int(round(x + dx)), int(round(z + dz))
                        if hw in FOOT and 0 <= X < Ww and 0 <= Z < Hh:
                            near = np.s_[max(0, Z - 3):Z + 4, max(0, X - 3):X + 4]
                            if (kind[near] == 1).any():          # a road's pavement: flush with the road deck
                                rz_, rx_ = np.nonzero(kind[near] == 1)
                                j_ = np.argmin((rz_ + max(0, Z - 3) - Z) ** 2 + (rx_ + max(0, X - 3) - X) ** 2)
                                rd_ = deck[near][rz_[j_], rx_[j_]]       # the nearest road cell's deck
                                if kind[Z, X] != 1:
                                    deck[Z, X], arch[Z, X], kind[Z, X] = rd_, so, 2
                                continue
                        if 0 <= X < Ww and 0 <= Z < Hh and y > deck[Z, X]:
                            deck[Z, X] = y
                            arch[Z, X] = so
                            kind[Z, X] = 2 if hw in ("footway", "cycleway", "path", "pedestrian", "steps") else 1
            centre[int(round(z)), int(round(x))] = True
    # where the deck is just one above the road, raise the road instead (its ramps then come from the road
    # slab rule); only where it is clear of the ground does the deck need building
    lift = (deck == G["ground"] + 1) & G["mask"] & (G["water"] == -999) & (kind == 1)
    G["ground"][lift] += 1
    G["surface"][lift] = 3
    deck[(deck <= G["ground"] + 1) | ~G["mask"]] = -999
    inb = deck > -999
    edge = inb & ~ndimage.binary_erosion(inb)
    # no parapet where the street carries on off the deck, or it walls the road off like a fort
    street = np.isin(G["surface"], (3, 4, 5)) & G["mask"] & (G["water"] == -999) & ~inb
    edge &= ~ndimage.binary_dilation(street)
    G.update(br_deck=deck, br_kind=kind, br_edge=edge, br_arch=arch)
    print("bridge cells:", int(inb.sum()))


def bridge_stamp(G, P):
    road, foot, under = P("gray_concrete"), P("smooth_stone"), P("stone_bricks")
    # parapets and footbridge railings: arms towards the next edge cell of the same kind at the same height
    railm = (G["br_deck"] > -999) & G["br_edge"]
    arm = np.zeros(railm.shape, np.uint8)
    for i, (dx, dz) in enumerate(DIRS.values()):
        to = np.s_[max(dz, 0):railm.shape[0] + min(dz, 0), max(dx, 0):railm.shape[1] + min(dx, 0)]
        at = np.s_[max(-dz, 0):railm.shape[0] + min(-dz, 0), max(-dx, 0):railm.shape[1] + min(-dx, 0)]
        arm[at] |= (railm[at] & railm[to] & (G["br_deck"][at] == G["br_deck"][to]) &
                    ((G["br_kind"][at] == 2) == (G["br_kind"][to] == 2))).astype(np.uint8) << i
    rails = np.array([P("iron_bars", **{d: str(bool(c >> i & 1)).lower() for i, d in enumerate(DIRS)})
                      for c in range(16)])
    walls = np.array([P("stone_brick_wall", up=str(c not in (3, 12)).lower(),       # 3, 12: a straight run
                        **{d: "low" if c >> i & 1 else "none" for i, d in enumerate(DIRS)}) for c in range(16)])
    concrete = P("light_gray_concrete")
    Y_MIN = -64

    slab = P("deepslate_tile_slab", type="bottom")
    Hh, Ww = G["mask"].shape

    def stamp(b, x0, z0, g, w, s, Y):
        d = G["br_deck"][z0:z0 + 16, x0:x0 + 16]
        if d.shape != (16, 16) or not (G["br_deck"][max(0, z0 - 1):z0 + 17, max(0, x0 - 1):x0 + 17] > -999).any():
            return                                               # (a chunk touching a deck still gets its ramps)
        k = G["br_kind"][z0:z0 + 16, x0:x0 + 16]
        e = G["br_edge"][z0:z0 + 16, x0:x0 + 16]
        on = d > -999
        top = np.where(k == 2, foot, road)
        b[:] = np.where(on & (Y > d) & (Y <= d + 4), 0, b)     # headroom: no leaves on the road
        b[:] = np.where(on & (Y == d), top[None], b)
        b[:] = np.where(on & (Y >= d - 1) & (Y < d), under, b)
        a = G["br_arch"][z0:z0 + 16, x0:x0 + 16]
        b[:] = np.where(on & (a > -999) & (Y >= a) & (Y < d - 1), concrete, b)
        ar = arm[z0:z0 + 16, x0:x0 + 16]
        b[:] = np.where(on & e & (Y == d + 1), np.where(k == 2, rails[ar], walls[ar])[None], b)
        # last, or the headroom clearing wipes them: a half slab on the lower side of each one-block step makes a ramp
        za, xa = max(0, z0 - 1), max(0, x0 - 1)
        D = G["br_deck"][za:z0 + 17, xa:x0 + 17]
        Gd = G["ground"][za:z0 + 17, xa:x0 + 17].astype(int)
        R = np.isin(G["surface"][za:z0 + 17, xa:x0 + 17], (3, 4))
        Hs = np.where(D > -999, D, np.where(R, Gd, -999))       # walking height: deck, or road
        oz, ox = z0 - za, x0 - xa
        for zz in range(16):
            for xx in range(16):
                h = Hs[zz + oz, xx + ox]
                if h == -999:
                    continue
                nb = [Hs[zz + oz + dz_, xx + ox + dx_] for dz_, dx_ in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if 0 <= zz + oz + dz_ < Hs.shape[0] and 0 <= xx + ox + dx_ < Hs.shape[1]]
                ondeck = D[zz + oz, xx + ox] > -999
                if ondeck and e[zz, xx]:
                    continue                                     # the parapet stands there
                if h + 1 in nb:
                    yy = h + 1 + 64
                    if 0 <= yy < b.shape[0] and b[yy, zz, xx] == 0:   # only into open air
                        b[yy, zz, xx] = slab
    return stamp


# ---- swans on the Thames (block-built: no swan mob without mods) ---------------------------

def swans(G, P, n=14):
    from scipy import ndimage
    water = G["water"] > -999
    thames = water & (G["water"] >= 35) & (G["water"] <= 36)
    dist = ndimage.distance_transform_edt(thames)
    clear = (dist >= 8) & (G["br_deck"] == -999)
    clear &= ndimage.binary_erosion(G["br_deck"] == -999, iterations=20)
    zs, xs = np.nonzero(clear)
    rng = np.random.default_rng(11)
    picks = []
    for i in rng.permutation(len(zs)):
        x, z = xs[i], zs[i]
        if all(abs(x - a) + abs(z - c) > 120 for a, c in picks):
            picks.append((x, z))
        if len(picks) >= n:
            break
    wool, beak, eye = P("white_wool"), P("orange_concrete"), P("black_concrete")
    blocks = {}
    for x, z in picks:
        lvl = int(G["water"][z, x])
        d = 1 if rng.random() < 0.5 else -1          # facing east or west
        for k in range(3):
            blocks[(x - d * k, lvl, z)] = wool       # body sits in the water
        blocks[(x - d * 2, lvl + 1, z)] = wool       # tail
        blocks[(x, lvl + 1, z)] = wool               # neck
        blocks[(x, lvl + 2, z)] = wool               # head
        blocks[(x + d, lvl + 2, z)] = beak
        # a cygnet or two following some of them
        if rng.random() < 0.5:
            blocks[(x - d * 5, lvl, z)] = P("light_gray_wool")
    print("swans:", len(picks))
    return block_stamp(blocks)


PAL = None      # the build's palette, set in setup
STAMPED = []    # every block_stamp's blocks, so join_panes can see across them


def join_panes(stamps):
    """Panes and bars get an arm to each neighbour of the same block, in any stamp. One written with all four
    arms (or none) keeps only the arms that touch something stamped; a lone one ends up a pole. A piece that
    ends up bent or T-shaped loses the arms that point at nothing. See tools/glass_check.py."""
    P, allb = PAL, {}
    order = [st.blocks for st in stamps if hasattr(st, "blocks")]      # later stamps win, as in the world
    for blocks in [b for b in STAMPED if not any(b is o for o in order)] + order:
        allb.update(blocks)

    def pane(blk):                  # also walls and fences left with no arms given at all
        name, props = P.entries[blk]
        props = dict(props or ())
        bare = name.endswith(("_wall", "_fence")) and not set(props) & set(DIRS)
        return (name[10:], props) if name.endswith("_pane") or name == "minecraft:iron_bars" or bare else None
    is_pane = {blk: pane(blk) for blk in set(allb.values())}
    for blocks in STAMPED:
        for (x, y, z), blk in blocks.items():
            if not is_pane.get(blk):
                continue
            name, pr = is_pane[blk]
            arms = {d: pr.get(d) == "true" for d in DIRS}
            lazy = len(set(arms.values())) == 1
            nbs = {d: allb.get((x + dx, y, z + dz)) for d, (dx, dz) in DIRS.items()}
            for d, nb in nbs.items():
                if nb is not None and (is_pane.get(nb) or ("",))[0] == name:
                    arms[d] = True
                elif lazy:
                    arms[d] = arms[d] and nb is not None and glass_check.kind(P.entries[nb][0][10:]) == 2
            if not (arms["north"] == arms["south"] != arms["east"] == arms["west"]):
                arms = {d: v and nbs[d] is not None for d, v in arms.items()}
            if name.endswith("_wall"):
                if any(arms.values()):
                    straight = arms["north"] == arms["south"] != arms["east"] == arms["west"]
                    blocks[(x, y, z)] = P(name, up=str(not straight).lower(),
                                          **{d: "low" if v else "none" for d, v in arms.items()})
            elif not name.endswith("_fence") or any(arms.values()):
                blocks[(x, y, z)] = P(name, **{**pr, **{d: str(v).lower() for d, v in arms.items()}})


def block_stamp(blocks):
    STAMPED.append(blocks)
    by_chunk = {}

    def stamp(b, x0, z0, g, w, s, Y):
        if not by_chunk:                                   # on first use: join_panes has run by then
            for (x, y, z), blk in blocks.items():
                by_chunk.setdefault((x // 16, z // 16), []).append((x, y, z, blk))
        for x, y, z, blk in by_chunk.get((x0 // 16, z0 // 16), ()):
            b[y + 64, z - z0, x - x0] = blk
    stamp.blocks = blocks
    return stamp


# ---- Caversham Lakes beach (as in docs/caversham-lakes-beach.webp) ----------------------

BEACH_AT = (474040, 174700)   # NW shore of the island lake between the rowing lake and the Thames (BNG);
BEACH_LAKE = (474095, 174635)  # a point in that lake. The user: the beach is on the river side of the lakes


def beach(G, P):
    from scipy import ndimage
    px, pz = xz(*BEACH_AT)
    water = G["water"] > -999
    win = np.s_[pz - 250:pz + 250, px - 250:px + 250]
    wz, wx = np.nonzero(water[win])
    wz += pz - 250
    wx += px - 250
    # the shore point nearest the venue, on a lake (not the Thames)
    lab, _ = ndimage.label(water)
    lake = lab == lab[xz(*BEACH_LAKE)[::-1]]
    land = G["mask"] & ~water
    shore = lake & ndimage.binary_dilation(land)
    sz, sx = np.nonzero(shore[win])
    sz += pz - 250
    sx += px - 250
    i = np.argmin((sx - px) ** 2 + (sz - pz) ** 2)
    cx, cz = int(sx[i]), int(sz[i])
    lvl = int(G["water"][cz, cx])
    Z, X = np.ogrid[:G["mask"].shape[0], :G["mask"].shape[1]]
    near = (X - cx) ** 2 + (Z - cz) ** 2
    sand = land & (near <= 35 ** 2)
    shallow = lake & (near <= 35 ** 2) & (G["water"] == lvl)
    d_land = ndimage.distance_transform_edt(~land)
    d_water = ndimage.distance_transform_edt(~shallow)
    # sand slopes gently down to the water and on out under it: 1 block per 6 m
    G["ground"][sand] = np.minimum(G["ground"][sand], lvl + 1 + (d_water[sand] // 8).astype(np.int16))
    G["surface"][sand] = 10   # sand
    G["building"][sand] = 0
    G["h_wall"][sand] = 0
    G["ground"][shallow] = np.maximum(G["ground"][shallow], lvl - 1 - (d_land[shallow] // 6).astype(np.int16))
    G["ground"][shallow] = np.minimum(G["ground"][shallow], lvl - 1)
    G["sandy_bed"] = shallow
    # props: loungers and parasols on the sand, huts at the back, a buoy rope round the swim area
    rng = np.random.default_rng(5)
    blocks = {}
    lounger = P("smooth_quartz_slab")
    pole = P("oak_fence")
    canopies = [P("red_wool"), P("blue_wool"), P("yellow_wool"), P("white_wool"), P("lime_wool")]
    zs, xs = np.nonzero(sand & (d_water <= 12) & (d_water >= 3))
    placed = []
    for k in rng.permutation(len(zs))[:400]:
        x, z = int(xs[k]), int(zs[k])
        if any(abs(x - a) < 5 and abs(z - c) < 5 for a, c in placed):
            continue
        placed.append((x, z))
        y = int(G["ground"][z, x]) + 1
        if len(placed) % 3:
            blocks[(x, y, z)] = lounger
            blocks[(x + 1, y, z)] = lounger
        else:
            blocks[(x, y, z)] = pole
            blocks[(x, y + 1, z)] = pole
            c = canopies[len(placed) % len(canopies)]
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    blocks[(x + dx, y + 2, z + dz)] = c
        if len(placed) >= 18:
            break
    zs, xs = np.nonzero(sand & (d_water >= 18) & (d_water <= 22))
    huts = []
    walls_c = [P("spruce_planks"), P("birch_planks"), P("cyan_terracotta"), P("orange_terracotta")]
    for k in rng.permutation(len(zs)):
        x, z = int(xs[k]), int(zs[k])
        if any(abs(x - a) < 6 and abs(z - c) < 6 for a, c in huts):
            continue
        huts.append((x, z))
        y = int(G["ground"][z, x])
        wc = walls_c[len(huts) % len(walls_c)]
        for dx in range(3):
            for dz in range(3):
                G["ground"][z + dz, x + dx] = y
                for dy in range(1, 4):
                    edge = dx in (0, 2) or dz in (0, 2)
                    blocks[(x + dx, y + dy, z + dz)] = wc if edge and not (dx == 1 and dz == 0 and dy < 3) else 0
                blocks[(x + dx, y + 4, z + dz)] = P("dark_oak_slab")
        if len(huts) >= 4:
            break
    ring = shallow & (d_land >= 14) & (d_land < 15)
    zs, xs = np.nonzero(ring)
    buoys = [P("red_wool"), P("white_wool")]
    for k, (x, z) in enumerate(zip(xs, zs)):
        if k % 3 == 0:
            blocks[(int(x), lvl, int(z))] = buoys[(k // 3) % 2]
    print(f"beach at x {cx} z {cz} (level {lvl}): {int(sand.sum())} m² sand, {len(placed)} props, {len(huts)} huts")
    G["beach_spot"] = (cx, lvl + 2, cz)
    return block_stamp(blocks)


# ---- street detail: centre lines on main roads, lamp posts, credits sign at spawn ---------------

MARKED = {"primary", "secondary", "tertiary"}
LIT = {"primary": 9, "secondary": 8, "tertiary": 7, "residential": 6, "unclassified": 6}


RANK = {"primary": 5, "secondary": 4, "tertiary": 3, "unclassified": 2, "residential": 2, "living_street": 1}
WIDTH = {"primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6, "residential": 6, "living_street": 5}


def streets(G, P):
    """Road markings and street lamps. A dashed centre line on the main roads, which stops short of junctions
    with other main roads, of crossings and of the road's own end; a dashed give-way line across every side
    road where it meets a road at least as big (and at roundabout entries); a white dot on mini-roundabouts."""
    import roads
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    line_cells = np.zeros((Hh, Ww), bool)
    blocks = {}
    post, lamp = P("dark_oak_fence"), P("lantern")
    column = P("andesite_wall", up="true", north="none", south="none", east="none", west="none")
    road_cls = (3, 4)   # surfaces: road, minor_road
    lamps = give = 0
    # smaller streets the Street View survey saw a centre line on get one too
    import glob
    import os
    import re
    lined = set()
    for path in ["docs/heights_survey.json"] + sorted(glob.glob(".downloads/ref/sv/*/result.json")):
        for name, v in (json.load(open(path)) if os.path.exists(path) else {}).items():
            txt = v.get("road", "").lower()
            if "centre line" in txt and not re.search(r"\b(no|without|lacks?)\b[^,;.]*centre line", txt):
                lined.add(name)
    ways = []
    for ln in osm["lines"]:
        t = ln["tags"]
        hw = "residential" if ln["id"] in roads.SCHOOL_ROADS else t.get("highway")
        if hw not in RANK or (t.get("bridge") not in (None, "no")) or t.get("tunnel") not in (None, "no"):
            continue
        ways.append((hw, t, [tuple(q) for q in ln["pts"]], np.array([xz(e, n) for e, n in roads.smooth(ln["pts"])])))
    # who passes through each mapped point (a road running on through it, not ending there), and the main ones
    through, ends = {}, {}
    for hw, t, raw, pts in ways:
        ring = raw[0] == raw[-1]
        for k, q in enumerate(raw):
            if ring or 0 < k < len(raw) - 1:
                through[q] = max(through.get(q, 0), RANK[hw])
            else:
                ends.setdefault(q, []).append(hw)
    for q, hs in ends.items():                     # two roads meeting end to end at a third's end: a junction too
        if len(hs) >= 3 and q not in through:
            through[q] = sorted(RANK[h] for h in hs)[-2]
    clear = [np.array(xz(*q)) for q, r in through.items() if r >= 3]          # main-road junctions
    clear += [np.array(xz(*nd["pt"])) for nd in osm["nodes"]
              if nd["tags"].get("highway") in ("crossing", "mini_roundabout", "traffic_signals")]
    from scipy import ndimage
    from scipy.spatial import cKDTree
    clear_tree = cKDTree(np.array(clear))
    central = [0, 0]                          # line cells within half a block of mid-road, and all measured

    def inside(x, z):
        return 0 <= x < Ww and 0 <= z < Hh and G["mask"][z, x]

    def off_centre(p, normal):
        """How far the middle of the road is from p, along the normal (nan beside a junction or car park)."""
        r = []
        for sgn in (1, -1):
            j = 0
            while j < 15:
                q = p + normal * sgn * (j + 1)
                qx, qz = int(round(q[0])), int(round(q[1]))
                if not inside(qx, qz) or G["surface"][qz, qx] not in road_cls:
                    break
                j += 1
            r.append(j)
        return np.nan if max(r) >= 15 else (r[0] - r[1]) / 2

    for hw, t, raw, pts in ways:
        seg = np.diff(pts, axis=0)
        L = np.hypot(seg[:, 0], seg[:, 1])
        total = float(L.sum())
        marked = (hw in MARKED or t.get("name") in lined) and t.get("junction") not in ("roundabout", "circular")
        walked = 0.0
        cand = []
        for a, sg, ln_ in zip(pts[:-1], seg, L):
            if ln_ == 0:
                continue
            d = sg / ln_
            normal = np.array([-d[1], d[0]])
            for k in np.arange(0, ln_, 1.0):
                p_ = a + d * k
                x, z = int(round(p_[0])), int(round(p_[1]))
                s_ = walked + k
                if inside(x, z):
                    if (marked and 7 < s_ < total - 7 and G["surface"][z, x] in road_cls
                            and clear_tree.query(p_)[0] > 7):
                        cand.append((s_, p_, normal, off_centre(p_, normal)))
                    if hw in LIT and s_ % 25 < 1:
                        side = 1 if int(s_ // 25) % 2 else -1          # alternate sides, like real streets
                        q = p_ + normal * side * (LIT[hw] / 2 + 1)
                        lx, lz = int(round(q[0])), int(round(q[1]))
                        if (inside(lx, lz) and G["water"][lz, lx] == -999
                                and G["building"][lz, lx] == 0 and G["surface"][lz, lx] not in road_cls
                                and not any(abs(dx_ - lx) <= 1 and abs(dz_ - lz) <= 1     # not in a doorway
                                            for dx_, _, dz_ in near_doors(G, lz, lx))):
                            g = int(G["ground"][lz, lx])
                            tall = hw in MARKED                  # main roads: a tall grey column, not a garden post
                            for dy in range(1, 6 if tall else 4):
                                blocks[(lx, g + dy, lz)] = column if tall else post
                            blocks[(lx, g + (6 if tall else 4), lz)] = lamp
                            lamps += 1
            walked += ln_
        # the line goes down the middle of the road as built, which is often a block or two off the mapped
        # centre (parking bays, a widened side); the shift is smoothed along the road so the line doesn't wobble
        if cand:
            raw_off = np.array([c[3] for c in cand])
            fill = np.nanmedian(raw_off) if np.isfinite(raw_off).any() else 0.0
            sm = ndimage.median_filter(np.where(np.isfinite(raw_off), raw_off, fill), size=15, mode="nearest")
            dash = {}                                      # one shift per dash, so a dash is never split in two
            for (s_, *_), o in zip(cand, sm):
                dash.setdefault(int(s_ // 6), o)
            for s_, p_, normal, _ in cand:
                if (s_ % 6) < 3:
                    q = p_ + normal * np.floor(dash[int(s_ // 6)])
                    x, z = int(round(q[0])), int(round(q[1]))
                    if inside(x, z) and G["surface"][z, x] in road_cls:
                        line_cells[z, x] = True
                        left = off_centre(np.array([x, z], float), normal)
                        if np.isfinite(left):
                            central[0] += abs(left) <= 0.5
                            central[1] += 1
        # give way where this road ends on a road at least as big that runs on through
        if raw[0] == raw[-1] or total < 12:
            continue
        for end, q0, q1 in ((raw[0], pts[0], pts[1]), (raw[-1], pts[-1], pts[-2])):
            if through.get(end, 0) < RANK[hw]:
                continue
            d = (q1 - q0) / max(np.hypot(*(q1 - q0)), 1e-6)
            if abs(d[0]) > abs(d[1]):               # across the road, square to the grid like the crossings
                d, across = np.array([np.sign(d[0]), 0.0]), np.array([0.0, 1.0])
            else:
                d, across = np.array([0.0, np.sign(d[1])]), np.array([1.0, 0.0])
            for back in range(4, 12):               # the first row back from the junction that is all side road
                c = q0 + d * back
                row = [(int(round(c[0] + across[0] * j)), int(round(c[1] + across[1] * j))) for j in range(-7, 8)]
                on = [inside(x, z) and G["surface"][z, x] in road_cls for x, z in row]
                run = [j for j in range(15) if on[j]]
                if on[7] and run and len(run) <= WIDTH[hw] + 2 and run[-1] - run[0] == len(run) - 1:
                    for j in run[::2]:
                        line_cells[row[j][1], row[j][0]] = True
                    give += 1
                    break
    for nd in osm["nodes"]:
        if nd["tags"].get("highway") == "mini_roundabout":
            x, z = (int(round(v)) for v in xz(*nd["pt"]))
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if inside(x + dx, z + dz) and G["surface"][z + dz, x + dx] in road_cls:
                        line_cells[z + dz, x + dx] = True
    G["road_line"] = line_cells
    white = P("white_concrete")

    def stamp(b, x0, z0, g, w, s, Y):
        m = G["road_line"][z0:z0 + 16, x0:x0 + 16]
        if m.shape == (16, 16) and m.any():
            b[:] = np.where(m[None] & (Y == g), white, b)
    print("street lamps:", lamps, "centre-line cells:", int(line_cells.sum()), "give-way lines:", give,
          "lines mid-road: %d of %d" % tuple(central))
    return [stamp, block_stamp(blocks)]


def credits_sign(G, P):
    x, y, z = G["spawn"]
    sx, sz = x + 2, z
    import lock
    G["block_entities"].setdefault((sx // 16, sz // 16), []).append(
        lock.sign_entity(sx, y, sz, ["Cavcraft", "© OpenStreetMap", "© Environment", "Agency, OGL v3"]))
    return block_stamp({(sx, y, sz): P("oak_sign", rotation=8)})


# ---- hedges, walls and fences from OSM barrier lines -----------------------------------------

def barriers(G, P):
    osm = json.load(open("build/osm.json"))
    kinds = {"hedge": (P("oak_leaves", persistent="true"), 2), "wall": (P("cobblestone_wall"), 2),
             "fence": (P("oak_fence"), 1), "retaining_wall": (P("cobblestone_wall"), 1)}
    Hh, Ww = G["mask"].shape
    blocks = {}
    conn = {kinds["wall"][0]: {}, kinds["fence"][0]: {}}
    for ln in osm["lines"]:
        k = kinds.get(ln["tags"].get("barrier"))
        if not k or ln["tags"].get("sport") == "skateboard":            # the skate park draws its own
            continue
        blk, height = k
        pts = np.array([xz(e, n) for e, n in ln["pts"]], float)
        path = []                    # the line's cells in order, 4-connected (a diagonal step gets its corner)
        for a, b in zip(pts[:-1], pts[1:]):
            L = max(1, int(np.hypot(*(b - a)) * 2))
            for t in np.linspace(0, 1, L + 1):
                x, z = (int(round(v)) for v in a + (b - a) * t)
                if path and (x, z) == path[-1]:
                    continue
                if path and abs(x - path[-1][0]) == 1 == abs(z - path[-1][1]):
                    path.append((x, path[-1][1]))
                path.append((x, z))
        runs, run = [], []           # stretches between gaps (water, houses, roads, paving)
        for x, z in path:
            if (0 <= x < Ww and 0 <= z < Hh) and G["mask"][z, x] and G["water"][z, x] == -999 \
                    and not G["building"][z, x] and G["surface"][z, x] not in (3, 4, 8, 9):
                run.append((x, z))
            elif run:
                runs.append(run)
                run = []
        runs.append(run)
        for run in runs:
            if len(set(run)) < 3:     # a scrap left between two gaps: a lone post, not a fence
                continue
            for x, z in run:
                if (x, z) in G.get("shed_xz", ()):
                    continue                     # a garden shed stands there (OSM garden fences are approximate)
                g = int(G["ground"][z, x])
                for dy in range(1, height + 1):
                    if blk in conn:
                        conn[blk][(x, g + dy, z)] = True
                    else:
                        blocks[(x, g + dy, z)] = blk
    import houses
    blocks.update(houses.connect(conn[kinds["wall"][0]], "cobblestone_wall", P))
    blocks.update(houses.connect(conn[kinds["fence"][0]], "oak_fence", P, wall=False))
    print("barrier blocks:", len(blocks))
    return block_stamp(blocks)


# ---- structures that aren't houses: the Emmer Green water tower, war memorial ---------------

def structures(G, P, lidar):
    dsm = np.nan_to_num(lidar["dsm"], nan=0.0)
    blocks = {}
    # water tower (Phillimore Road photos): a pale concrete drum on a narrow shaft
    wt = json.load(open("build/buildings.json"))
    idx = next(i for i, b in enumerate(wt) if b and b["id"] == "w171331924")
    zz, xx = np.nonzero(G["building"] == idx)
    cx, cz = int(round(xx.mean())), int(round(zz.mean()))
    g = int(G["ground"][cz, cx])
    top = int(round(np.percentile(dsm[zz, xx], 90)))
    top = max(top, g + 18)
    for y in range(g + 1, top + 1):
        tank = y > top - 7
        r = 5.5 if tank else 2.5
        for dz in range(-6, 7):
            for dx in range(-6, 7):
                d = (dx * dx + dz * dz) ** 0.5
                if d <= r:
                    shell = d > r - 1.2 or y in (top, top - 7)
                    blocks[(cx + dx, y, cz + dz)] = P("white_concrete" if tank else "light_gray_concrete") if shell \
                        else P("air")
    for dx, dz in ((0, 3), (0, -3), (3, 0), (-3, 0)):
        blocks[(cx + dx, top - 3, cz + dz)] = P("white_concrete")
    blocks[(cx, top + 1, cz)] = P("lightning_rod")
    G["building"][cz - 7:cz + 8, cx - 7:cx + 8] = 0
    G["h_wall"][cz - 7:cz + 8, cx - 7:cx + 8] = 0
    # Caversham war memorial, Christchurch Meadows (Commons photos): a tall pale-stone column with a cross carved
    # near the top, on a two-step plinth on an octagonal paved base, poppy wreaths at its foot
    mx, mz = 3269, 3660
    gm = int(G["ground"][mz, mx])
    for dx in range(-4, 6):
        for dz in range(-4, 6):
            if abs(dx - 0.5) + abs(dz - 0.5) <= 6.5:                 # octagonal flagstones
                blocks[(mx + dx, gm, mz + dz)] = P("smooth_stone")
    for dx in range(-2, 4):                                       # lower step
        for dz in range(-2, 4):
            blocks[(mx + dx, gm + 1, mz + dz)] = P("smooth_sandstone_slab", type="bottom")
    for dx in range(-1, 3):                                       # upper step / plinth
        for dz in range(-1, 3):
            blocks[(mx + dx, gm + 1, mz + dz)] = P("smooth_sandstone")
            blocks[(mx + dx, gm + 2, mz + dz)] = P("cut_sandstone")
    for y in range(gm + 3, gm + 12):                              # the 2 x 2 column
        for dx in (0, 1):
            for dz in (0, 1):
                blocks[(mx + dx, y, mz + dz)] = P("smooth_sandstone")
    for dx in (0, 1):                                             # carved cross near the top, on every face
        for dz in (0, 1):
            blocks[(mx + dx, gm + 10, mz + dz)] = P("chiseled_sandstone")
    for dx in (0, 1):
        for dz in (0, 1):
            blocks[(mx + dx, gm + 12, mz + dz)] = P("smooth_sandstone_slab", type="bottom")
    for (dx, dz) in ((-1, 0), (-1, 1), (2, 0), (2, 1), (0, -1), (1, -1), (0, 2), (1, 2)):
        blocks[(mx + dx, gm + 3, mz + dz)] = P("red_carpet")         # wreaths on the plinth (poppies need soil)
    for dx, dz in ((-2, 0), (-2, 1), (3, 1), (0, 3)):
        blocks[(mx + dx, gm + 2, mz + dz)] = P("red_carpet")
    print(f"water tower at {cx},{cz} top y {top}; war memorial at {mx},{mz}")
    return block_stamp(blocks)


# ---- moored boats along the Thames banks (vanilla boats; Fry's Island and the town reach are full of them) ----

def moorings(G, P, n=70):
    from scipy import ndimage
    import lock
    w = G["water"]
    thames = (w == 35) | (w == 36)
    land = G["mask"] & (w == -999)
    bank = thames & ndimage.binary_dilation(land) & ~ndimage.binary_dilation(G["br_deck"] > -999, iterations=10)
    lockzone = np.zeros_like(bank)
    lockzone[4140:4200, 4010:4110] = True
    bank &= ~lockzone
    zs, xs = np.nonzero(bank)
    rng = np.random.default_rng(3)
    picks = []
    for i in rng.permutation(len(zs)):
        x, z = xs[i], zs[i]
        if all(abs(x - a) + abs(z - c) > 18 for a, c in picks):
            picks.append((x, z))
        if len(picks) >= n:
            break
    kinds = ["oak", "spruce", "birch", "dark_oak", "mangrove", "cherry"]
    for k, (x, z) in enumerate(picks):
        # parallel to the bank: face along the shore
        gz, gx = np.gradient(land[z - 2:z + 3, x - 2:x + 3].astype(float))
        rot = float(np.degrees(np.arctan2(gz[2, 2], gx[2, 2])))
        b = lock.boat(x + 0.5, w[z, x] + 0.9, z + 0.5, rot)
        b["Type"] = kinds[k % len(kinds)]
        lock.add_entity(G, b)
    print("moored boats:", len(picks))


# ---- pedestrian precincts: benches, planters and lamps down the middle -------------------------

def precincts(G, P):
    """Mapped pedestrian areas (St Martins Precinct, Meadway Precinct) have no furniture in OSM, so they read as
    an empty yard. Every 8 m along a grid, on paving at least 3 m from any wall (clear of shop doors), in turn: a
    bench pair back to back, a planter (moss with a flowering azalea) and a lamp post."""
    from PIL import Image, ImageDraw
    from scipy import ndimage
    Hh, Ww = G["mask"].shape
    blocks, n = {}, 0
    walls = ndimage.distance_transform_cdt(G["building"] == 0, metric="chessboard")
    for l in json.load(open("build/osm.json"))["lines"]:
        t = l["tags"]
        if t.get("highway") != "pedestrian" or t.get("area") != "yes":
            continue
        img = Image.new("L", (Ww, Hh), 0)
        ImageDraw.Draw(img).polygon([xz(*p) for p in l["pts"]], fill=1)
        ok = np.asarray(img).astype(bool) & G["mask"] & (G["water"] == -999) & (walls >= 3) \
            & np.isin(G["surface"], (5, 9))                        # footway, paved
        k = 0
        for z, x in zip(*np.nonzero(ok)):
            if x % 8 or z % 8 or not ok[z, x + 1] or not ok[z + 1, x]:
                continue
            g = int(G["ground"][z, x])
            kind = k % 3
            if kind == 0:                                          # two seats back to back
                blocks[(x, g + 1, z)] = P("dark_oak_stairs", facing="south", half="bottom", shape="straight")
                blocks[(x, g + 1, z + 1)] = P("dark_oak_stairs", facing="north", half="bottom", shape="straight")
            elif kind == 1:
                blocks[(x, g + 1, z)] = P("moss_block")
                blocks[(x, g + 2, z)] = P("flowering_azalea")
            else:
                for dy in (1, 2, 3):
                    blocks[(x, g + dy, z)] = P("dark_oak_fence")
                blocks[(x, g + 4, z)] = P("lantern")
            k += 1
            n += 1
    print("precinct furniture:", n)
    return block_stamp(blocks)


def alto_terrace(G, P):
    """Alto Lounge's pavement seating, Church Street (the user's photo, Dec 2026): bistro tables with a chair
    each side, behind a run of black screens along the kerb side with a gap opposite the door (x 3301)."""
    blocks = {}
    z = 3392                                              # one block out from the front, the row at the glass kept clear
    for tx in (3296, 3305):
        g = int(G["ground"][z, tx])
        blocks[(tx, g + 1, z)] = P("dark_oak_fence")
        blocks[(tx, g + 2, z)] = P("birch_pressure_plate")
        blocks[(tx - 1, g + 1, z)] = P("birch_stairs", facing="west", half="bottom", shape="straight")
        blocks[(tx + 1, g + 1, z)] = P("birch_stairs", facing="east", half="bottom", shape="straight")
    run = [x for x in range(3294, 3308) if not 3299 <= x <= 3303]
    for x in run:
        g = int(G["ground"][3393, x])
        blocks[(x, g + 1, 3393)] = P("black_stained_glass_pane", north="false", south="false",
                                     east="true" if x + 1 in run else "false", west="true" if x - 1 in run else "false")
    return block_stamp(blocks)


# ---- street furniture from OSM points ----------------------------------------------------------

def furniture(G, P):
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    blocks = {}
    n = {}
    red = P("red_concrete")
    door_fronts = {(x_ + dx_, z_ + dz_) for s_ in G.get("shop_audit", []) for x_, z_, dx_, dz_ in s_["doors"]}
    for nd in osm["nodes"]:
        t = nd["tags"]
        x, z = xz(*nd["pt"])
        if not (0 <= z < Hh and 0 <= x < Ww) or not G["mask"][z, x] or G["water"][z, x] != -999:
            continue
        if G["building"][z, x]:                              # mapped just inside a wall: stand it outside
            out = np.argwhere(G["building"][max(z - 3, 0):z + 4, max(x - 3, 0):x + 4] == 0)
            if not len(out):
                continue
            j = np.argmin(((out - [min(z, 3), min(x, 3)]) ** 2).sum(1))
            z, x = int(out[j][0] + max(z - 3, 0)), int(out[j][1] + max(x - 3, 0))
            if not G["mask"][z, x] or G["water"][z, x] != -999:
                continue
        if (x, z) in door_fronts:                             # not in a shop's doorway
            continue
        g = int(G["ground"][z, x])
        a, hw, bar = t.get("amenity"), t.get("highway"), t.get("barrier")
        kind = None
        if a == "post_box":
            blocks[(x, g + 1, z)] = red
            blocks[(x, g + 2, z)] = P("red_concrete")
            blocks[(x, g + 3, z)] = P("red_terracotta")          # Royal Mail pillar box with a darker cap
            kind = "post box"
        elif a == "bench":
            # riverside benches look out over the water (a stairs' back is on its "facing" side)
            wz, wx = np.nonzero(G["water"][max(z - 20, 0):z + 21, max(x - 20, 0):x + 21] != -999)
            back = "north"
            if len(wz):
                k = np.argmin((wz - min(z, 20)) ** 2 + (wx - min(x, 20)) ** 2)
                ddx, ddz = wx[k] - min(x, 20), wz[k] - min(z, 20)
                back = ("west" if ddx > 0 else "east") if abs(ddx) > abs(ddz) else ("north" if ddz > 0 else "south")
            blocks[(x, g + 1, z)] = P("dark_oak_stairs", facing=back, half="bottom", shape="straight")
            kind = "bench"
        elif a == "waste_basket":
            blocks[(x, g + 1, z)] = P("composter", level=0)
            kind = "bin"
        elif hw == "bus_stop":
            for dy in (1, 2, 3):
                blocks[(x, g + dy, z)] = P("iron_bars", north="false", south="false", east="false", west="false")
            blocks[(x, g + 4, z)] = P("red_concrete")
            if t.get("shelter") == "yes":
                for dx in (-1, 0, 1):
                    for dy in (1, 2):
                        blocks[(x + dx, g + dy, z + 1)] = P("glass_pane", east="true", west="true", north="false",
                                                            south="false")
                    blocks[(x + dx, g + 3, z + 1)] = P("smooth_stone_slab", type="bottom")
                    blocks[(x + dx, g + 3, z)] = P("smooth_stone_slab", type="bottom")
            kind = "bus stop"
        elif t.get("man_made") == "telephone_box" or a == "telephone":
            for dy in (1, 2):
                for dx, dz in ((0, 0),):
                    blocks[(x, g + dy, z)] = P("red_stained_glass")
            blocks[(x, g + 3, z)] = red
            kind = "phone box"
        elif bar == "bollard":
            blocks[(x, g + 1, z)] = P("polished_blackstone_wall", up="true", north="none", south="none",
                                      east="none", west="none")
            kind = "bollard"
        elif bar in ("gate", "swing_gate"):
            blocks[(x, g + 1, z)] = P("oak_fence_gate", facing="north", open="false", in_wall="false",
                                      powered="false")
            kind = "gate"
        elif a in ("bicycle_parking",):
            blocks[(x, g + 1, z)] = P("iron_bars", north="false", south="false", east="true", west="true")
            kind = "cycle rack"
        elif t.get("tourism") == "information" and t.get("information") in ("board", "map"):
            blocks[(x, g + 1, z)] = P("dark_oak_fence", north="false", south="false", east="false", west="false",
                                      waterlogged="false")
            blocks[(x, g + 2, z)] = P("dark_oak_wall_sign", facing="south")
            kind = "info board"
        elif a == "recycling":
            blocks[(x, g + 1, z)] = P("green_shulker_box", facing="up")
            kind = "recycling"
        if kind:
            n[kind] = n.get(kind, 0) + 1
    print("street furniture:", n)
    return block_stamp(blocks)


# ---- waterside life, the rowing lake's race lanes, pitch markings ----------------------------------

def rect_axes(pts):
    """Centre, long and short axis (rows of a 2x2) and half-length/half-width of an outline's tightest rectangle."""
    from shapely.geometry import Polygon
    r = np.array(Polygon(pts).minimum_rotated_rectangle.exterior.coords)[:4]
    e1, e2 = r[1] - r[0], r[2] - r[1]
    if np.hypot(*e1) < np.hypot(*e2):
        e1, e2 = e2, e1
    l1, l2 = np.hypot(*e1), np.hypot(*e2)
    return r.mean(0), np.array([e1 / l1, e2 / l2]), l1 / 2, l2 / 2


def hidden_pitches(osm):
    """Ids of grass pitches mostly covered by a bigger one (the map has alternative layouts drawn over each other)."""
    from shapely.geometry import Polygon
    ps = [(a["id"], Polygon(a["rings"][0]).buffer(0)) for a in osm["areas"]
          if a["tags"].get("leisure") == "pitch" and a["tags"].get("surface", "grass") == "grass"
          and len(a["rings"][0]) > 3]
    return {i for i, p in ps for j, q in ps if j != i and q.area > p.area and p.intersection(q).area > 0.25 * p.area}


def waterside(G, P):
    from scipy import ndimage
    rng = np.random.default_rng(21)
    w, g = G["water"], G["ground"]
    water = w > -999
    land = G["mask"] & ~water
    shore = water & ndimage.binary_dilation(land)
    blocks = {}
    # reeds and grass along the edge, lily pads on still water (lakes and ponds, not the Thames)
    river = (w == 35) | (w == 36)
    zs, xs = np.nonzero(shore)
    for z, x in zip(zs, xs):
        r = rng.random()
        depth = w[z, x] - g[z, x]
        if r < 0.25 and depth <= 2:
            blocks[(x, int(g[z, x]) + 1, z)] = P("seagrass")
        elif r < 0.30 and not river[z, x]:
            blocks[(x, int(w[z, x]) + 1, z)] = P("lily_pad")
    edge = land & ndimage.binary_dilation(water)
    zs, xs = np.nonzero(edge & (G["surface"] == 1))
    taken = G.get("h_blocks", {})                       # garden fences and sheds by the water stay
    for z, x in zip(zs, xs):
        if rng.random() < 0.35 and (x, int(g[z, x]) + 1, z) not in taken:
            y = int(g[z, x]) + 1
            blocks[(x, y, z)] = P("tall_grass", half="lower")
            blocks[(x, y + 1, z)] = P("tall_grass", half="upper")
    # Redgrave Pinsent Rowing Lake: 6 buoyed lanes 13.5 m apart down the long axis, white buoys every 10 m
    osm = json.load(open("build/osm.json"))
    lake = next(a for a in osm["areas"] if a["tags"].get("name") == "Redgrave Pinsent Rowing Lake")
    pts = np.array([xz(*p) for p in lake["rings"][0]], float)
    c = pts.mean(0)
    u, s_, vt = np.linalg.svd(pts - c, full_matrices=False)
    major, minor = vt[0], vt[1]
    along = (pts - c) @ major
    lvl = None
    n = 0
    for lane in range(7):
        off = (lane - 3) * 13.5
        for t in np.arange(along.min() + 60, along.max() - 60, 10):
            x, z = (int(round(v)) for v in c + major * t + minor * off)
            if 0 <= z < w.shape[0] and 0 <= x < w.shape[1] and w[z, x] > -999:
                blocks[(x, int(w[z, x]), z)] = P("white_wool") if lane % 6 else P("orange_wool")
                n += 1
    # pitch markings: a white line round each football/rugby pitch and across the middle
    lines = 0
    hidden = hidden_pitches(osm)
    for a in osm["areas"]:
        t = a["tags"]
        if t.get("leisure") != "pitch" or t.get("sport") not in ("soccer", "football", "rugby_union", "rugby") \
                or a["id"] in hidden:
            continue
        pts = np.array([xz(*p) for p in a["rings"][0]], float)
        seg = list(zip(pts[:-1], pts[1:]))
        c2, vt2, _, half = rect_axes(pts)
        seg.append((c2 - vt2[1] * half, c2 + vt2[1] * half))
        for p0, p1 in seg:
            for k in np.linspace(0, 1, int(np.hypot(*(p1 - p0))) + 1):
                x, z = (int(round(v)) for v in p0 + (p1 - p0) * k)
                if 0 <= z < w.shape[0] and 0 <= x < w.shape[1] and G["mask"][z, x] and G["surface"][z, x] in (1, 13):
                    blocks[(x, int(g[z, x]), z)] = P("white_concrete")
                    lines += 1
    print(f"waterside plants + lanes: {len(blocks)} blocks, {n} lane buoys, {lines} pitch-line blocks")
    return block_stamp(blocks)


# ---- grazing animals in meadows (vanilla mobs as saved entities; spawning is off so these are all there are) ----

def animals(G, P, per_ha=1.5, cap=6):
    from PIL import Image, ImageDraw
    import lock
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    rng = np.random.default_rng(31)
    total = {}
    for a in osm["areas"]:
        t = a["tags"]
        if t.get("landuse") == "meadow":
            kinds = ["cow", "cow", "sheep"]
        elif t.get("leisure") == "horse_riding" or t.get("landuse") == "paddock":
            kinds = ["horse"]
        else:
            continue
        img = Image.new("L", (Ww, Hh), 0)
        ImageDraw.Draw(img).polygon([xz(*p) for p in a["rings"][0]], fill=1)
        inside = np.asarray(img).astype(bool) & G["mask"] & (G["water"] == -999) & (G["building"] == 0)
        zs, xs = np.nonzero(inside)
        if len(zs) < 400:
            continue
        n = min(cap, int(len(zs) / 10000 * per_ha) + 1)
        kind = kinds[rng.integers(len(kinds))]
        for i in rng.choice(len(zs), n, replace=False):
            x, z = xs[i], zs[i]
            e = {"id": "minecraft:" + kind, "Pos": [x + 0.5, float(G["ground"][z, x] + 1), z + 0.5],
                 "Motion": [0.0, 0.0, 0.0], "Rotation": [anvil_float(rng.uniform(0, 360)), anvil_float(0)],
                 "UUID": lock.uuid_ints(), "OnGround": lock.anvil.Byte(1), "Air": lock.anvil.Short(300),
                 "FallDistance": anvil_float(0), "Fire": lock.anvil.Short(-1), "Health": anvil_float(10),
                 "PersistenceRequired": lock.anvil.Byte(1), "Invulnerable": lock.anvil.Byte(0), "PortalCooldown": 0}
            if kind == "sheep":
                e["Color"] = lock.anvil.Byte(0)
            if kind == "horse":
                e["Variant"] = int(rng.integers(0, 7))
                e["Tame"] = lock.anvil.Byte(0)
            lock.add_entity(G, e)
            total[kind] = total.get(kind, 0) + 1
    print("animals:", total)


def anvil_float(v):
    import anvil
    return anvil.Float(v)


# ---- parked cars on driveways (block-built: a body, glass cabin, black wheels) ------------------------

CAR_COLOURS = ["white_concrete", "black_concrete", "gray_concrete", "light_gray_concrete", "blue_concrete",
               "red_concrete", "light_blue_concrete", "white_concrete", "gray_concrete", "black_concrete"]


def near_doors(G, z, x):
    """Doorsteps within 8 blocks of (x, z): (x, y, z) each."""
    if "door_grid" not in G:
        grid = {}
        for d in G.get("doorsteps", []):
            grid.setdefault((d[0] // 8, d[2] // 8), []).append(d)
        G["door_grid"] = grid
    return [d for gx in (x // 8 - 1, x // 8, x // 8 + 1) for gz in (z // 8 - 1, z // 8, z // 8 + 1)
            for d in G["door_grid"].get((gx, gz), ())]


def cars(G, P):
    rng = np.random.default_rng(41)
    blocks = {}
    n = 0
    from scipy import ndimage
    near_wall = ndimage.binary_dilation(G["building"] > 0)   # a block clear of walls: shop doors come later
    for z, x, along_x in G.get("drives", []):
        if rng.random() > 0.55 or not (0 <= z < G["mask"].shape[0] and 0 <= x < G["mask"].shape[1]):
            continue
        if G["surface"][z, x] != 7:
            continue
        g = int(G["ground"][z, x])
        body = P(CAR_COLOURS[rng.integers(len(CAR_COLOURS))])
        # 4 long x 2 wide; along the drive direction
        cells = [(z + (0 if along_x else k), x + (k if along_x else 0)) for k in (-2, -1, 0, 1)]
        ok = all(0 <= a < G["mask"].shape[0] and 0 <= b < G["mask"].shape[1] and not near_wall[a, b]
                 for a, b in cells) and not any(abs(a - dz_) <= 2 and abs(b - dx_) <= 2 for a, b in cells
                                                for dx_, _, dz_ in near_doors(G, z, x))
        if not ok:
            continue
        for k, (a, b) in enumerate(cells):
            for w in (0, 1):
                A, B = (a + w, b) if along_x else (a, b + w)
                end = k in (0, 3)
                blocks[(B, g + 1, A)] = P("black_concrete") if end and w == 0 and False else body
                if not end:
                    blocks[(B, g + 2, A)] = P("light_gray_stained_glass")
        n += 1
    print("parked cars:", n)
    return block_stamp(blocks)


# ---- Christchurch Bridge: the 39 m white mast and its fan of stay cables (from Commons photos) ----------

def christchurch_mast(G, P):
    br = [b for b in json.load(open("build/bridges.json")) if b["tags"].get("name") == "Christchurch Bridge"
          and b["tags"].get("highway") == "cycleway"]
    pts = np.array([xz(*p) for b in br for p in b["pts"]], float)
    if not len(pts):
        return block_stamp({})
    w = G["water"]
    # the mast stands at the south (Reading) end of the river span; cables fan to the deck across the water
    over = [p for p in pts if w[int(p[1]), int(p[0])] > -999]
    span = np.array(over if over else pts)
    # the river crossing: the two over-water deck points furthest apart (the ramp along the bank is shorter)
    d = ((span[:, None, :] - span[None, :, :]) ** 2).sum(-1)
    i, j = np.unravel_index(np.argmax(d), d.shape)
    south, north = (span[i], span[j]) if span[i][1] > span[j][1] else (span[j], span[i])
    mx, mz = int(round(south[0])), int(round(south[1])) + 3
    g = int(G["ground"][mz, mx])
    top = g + 39
    blocks = {}
    for y in range(g + 1, top + 1):
        blocks[(mx, y, mz)] = P("white_concrete")
    blocks[(mx, top + 1, mz)] = P("end_rod", facing="up")
    deck = G["br_deck"]
    chain = P("iron_chain", axis="y")
    # anchor points: along the deck itself (it bends mid-river), walking out from the mast end
    ways = {b["id"]: [xz(*p) for p in b["pts"]] for b in br}
    path = []
    for wid in ("w373229922", "w373230004"):
        path += ways.get(wid, [])
    if not path:
        path = [tuple(south), tuple(north)]
    path = np.array(path, float)
    if np.hypot(*(path[0] - south)) > np.hypot(*(path[-1] - south)):
        path = path[::-1]
    seg = np.hypot(*np.diff(path, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    for k in range(1, 9):
        s_ = cum[-1] * k / 9
        tx = np.interp(s_, cum, path[:, 0])
        tz = np.interp(s_, cum, path[:, 1])
        tx, tz = int(round(tx)), int(round(tz))
        dy = deck[tz, tx] if deck[tz, tx] > -999 else g + 6
        ay = top - k * 2
        n = max(abs(tx - mx), abs(tz - mz), abs(ay - dy))
        for i in range(n + 1):
            f = i / n
            x = int(round(mx + (tx - mx) * f))
            z = int(round(mz + (tz - mz) * f))
            y = int(round(ay + (dy + 1 - ay) * f))
            blocks.setdefault((x, y, z), chain)
    print(f"Christchurch Bridge mast at {mx},{mz}, top y {top}")
    return block_stamp(blocks)


# ---- churchyard gravestones, marina boats -----------------------------------------------------------

def churchyards(G, P):
    rng = np.random.default_rng(51)
    cem = (G["surface"] == 17) & G["mask"] & (G["building"] == 0)
    zs, xs = np.nonzero(cem)
    blocks = {}
    stones = [P("stone_brick_wall", up="true", north="none", south="none", east="none", west="none"),
              P("cobblestone_wall", up="true", north="none", south="none", east="none", west="none"),
              P("andesite_wall", up="true", north="none", south="none", east="none", west="none"),
              P("stone_brick_slab", type="bottom")]
    n = 0
    for z, x in zip(zs, xs):
        if x % 3 == 0 and z % 4 == 0 and rng.random() < 0.6:     # rows, like a real churchyard
            blocks[(int(x), int(G["ground"][z, x]) + 1, int(z))] = stones[rng.integers(len(stones))]
            n += 1
    print("gravestones:", n)
    return block_stamp(blocks)


def marina(G, P):
    import lock
    from PIL import Image, ImageDraw
    osm = json.load(open("build/osm.json"))
    m = next((a for a in osm["areas"] if a["tags"].get("leisure") == "marina"), None)
    if not m:
        return
    Hh, Ww = G["mask"].shape
    img = Image.new("L", (Ww, Hh), 0)
    ImageDraw.Draw(img).polygon([xz(*p) for p in m["rings"][0]], fill=1)
    area = np.asarray(img).astype(bool) & (G["water"] > -999)
    from scipy import ndimage
    edge = area & ndimage.binary_dilation(~area)
    zs, xs = np.nonzero(edge)
    rng = np.random.default_rng(61)
    picks = []
    for i in rng.permutation(len(zs)):
        if all(abs(xs[i] - a) + abs(zs[i] - c) > 7 for a, c in picks):
            picks.append((xs[i], zs[i]))
        if len(picks) >= 40:
            break
    for k, (x, z) in enumerate(picks):
        b = lock.boat(x + 0.5, G["water"][z, x] + 0.9, z + 0.5, float(rng.uniform(0, 360)))
        b["Type"] = ["oak", "birch", "spruce", "cherry"][k % 4]
        lock.add_entity(G, b)
    print("marina boats:", len(picks))


# ---- street name signs at each end of every named road ---------------------------------------------

def street_signs(G, P):
    import lock
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    from scipy import ndimage
    soft = G["mask"] & ~np.isin(G["surface"], (3, 4, 6, 18)) & (G["building"] == 0) & (G["water"] == -999)
    _, (sz, sx) = ndimage.distance_transform_edt(~soft, return_indices=True)
    ends = {}
    for ln in osm["lines"]:
        t = ln["tags"]
        if t.get("highway") not in ("primary", "secondary", "tertiary", "residential", "unclassified",
                                    "living_street") or not t.get("name"):
            continue
        for p in (ln["pts"][0], ln["pts"][-1]):
            ends.setdefault(t["name"], []).append(xz(*p))
    blocks = {}
    n = 0
    for name, pts in ends.items():
        placed = []
        for x, z in pts:
            if not (0 <= z < Hh and 0 <= x < Ww) or not G["mask"][z, x]:
                continue
            if any(abs(x - a) + abs(z - c) < 60 for a, c in placed):
                continue
            px, pz = int(sx[z, x]), int(sz[z, x])
            if abs(px - x) + abs(pz - z) > 12 or (px, pz) in [(k[0], k[2]) for k in blocks]:
                continue
            placed.append((x, z))
            g = int(G["ground"][pz, px])
            # face the road: rotation 0 = sign text faces south; pick from direction to the road point
            ang = (np.degrees(np.arctan2(x - px, -(z - pz)))) % 360   # 0 = north
            rot = int(round(((ang + 180) % 360) / 22.5)) % 16
            blocks[(px, g + 1, pz)] = P("dark_oak_fence")
            blocks[(px, g + 2, pz)] = P("oak_sign", rotation=rot)
            words = name.split(" ")
            lines = [name] if len(name) <= 15 else [" ".join(words[:len(words) // 2]), " ".join(words[len(words) // 2:])]
            G["block_entities"].setdefault((px // 16, pz // 16), []).append(
                lock.sign_entity(px, g + 2, pz, [""] + lines + ([""] if len(lines) == 1 else [])))
            n += 1
    print("street name signs:", n)
    return block_stamp(blocks)


# ---- Caversham Weir: concrete sill, sluice frames and a railed walkway along the OSM weir lines ---------

def weirs(G, P):
    """Caversham Weir as in the Commons photos: a row of sluice bays between concrete piers, a raised metal
    footbridge along the top with railings both sides, tall white gate frames on the upstream side, the white
    control hut over the middle, and white water (bubble columns over soul sand) churning below it."""
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    lv = json.load(open("build/levels.json"))
    up, down = lv["up"], lv["down"]
    water = G["water"]
    blocks = {}
    n = 0
    for ln in osm["lines"]:
        if ln["tags"].get("waterway") != "weir" or "Caversham" not in ln["tags"].get("name", "Caversham Weir"):
            continue
        pts = np.array([xz(*p) for p in ln["pts"]], float)
        if not all(0 <= z < Hh and 0 <= x < Ww and G["mask"][int(z), int(x)] for x, z in pts):
            continue
        cells = []
        for a, b in zip(pts[:-1], pts[1:]):
            L = int(np.hypot(*(b - a))) + 1
            for t in np.linspace(0, 1, L + 1):
                c = tuple(int(round(v)) for v in a + (b - a) * t)
                if not cells or c != cells[-1]:
                    cells.append(c)
        d = pts[-1] - pts[0]
        nx, nz = (-1, 0) if abs(d[1]) > abs(d[0]) else (0, -1)      # across the weir, on the grid
        mid = np.array(cells[len(cells) // 2])

        def lvl(k):
            x, z = (mid + [nx * k, nz * k]).astype(int)
            return water[z, x] if 0 <= z < Hh and 0 <= x < Ww else -999
        if lvl(4) < lvl(-4):                                        # make (nx, nz) point upstream
            nx, nz = -nx, -nz
        for k, (x, z) in enumerate(cells):
            def at(o):
                return x + nx * o, z + nz * o
            bed = int(G["ground"][z, x])
            pier = k % 5 == 0
            for o in (0, 1):                                        # the weir body; piers are stone
                X, Z = at(o)
                for y in range(bed + 1, up + (2 if pier else 1)):
                    blocks[(X, y, Z)] = P("stone_bricks" if pier else ("gray_concrete" if y >= up - 1 else
                                                                       "light_gray_concrete"))
            for o in (-1, 0, 1, 2):                                 # deck: top slabs, walking level up+2
                X, Z = at(o)
                blocks[(X, up + 1, Z)] = P("smooth_stone_slab", type="top")
            for o in (-1, 2):                                       # railings
                X, Z = at(o)
                blocks[(X, up + 2, Z)] = P("iron_bars", north="true", south="true", east="true", west="true")
            if pier:                                                # gate frame over the upstream side
                X, Z = at(2)
                for y in range(up + 2, up + 7):
                    blocks[(X, y, Z)] = P("white_concrete")
                blocks[(X, up + 7, Z)] = P("smooth_quartz_slab", type="bottom")
            X, Z = at(2)
            blocks[(X, up + 6, Z)] = P("white_concrete")             # the frames' top beam
            for o in range(3, 8):                                   # white water below
                X, Z = at(-o)
                if not (0 <= Z < Hh and 0 <= X < Ww) or water[Z, X] == -999:
                    continue
                g = int(G["ground"][Z, X])
                blocks[(X, g, Z)] = P("soul_sand")
                for y in range(g + 1, int(water[Z, X]) + 1):
                    blocks[(X, y, Z)] = P("bubble_column", drag="false")
        # control hut over the middle of the weir, on the gate frames
        k0 = len(cells) // 2
        for k in range(k0 - 2, k0 + 3):
            x, z = cells[k]
            for o in (0, 1, 2):
                X, Z = x + nx * o, z + nz * o
                for y in range(up + 7, up + 10):
                    edge = k in (k0 - 2, k0 + 2) or o in (0, 2)
                    blocks[(X, y, Z)] = (P("white_concrete") if not edge or y != up + 8 or k == k0 else
                                         P("glass_pane", north="true", south="true", east="true", west="true"))
                blocks[(X, up + 10, Z)] = P("light_gray_concrete")
        n += 1
    print("weirs built:", n)
    return block_stamp(blocks)


# ---- playgrounds, tennis nets, swimming pools ---------------------------------------------------------

def leisure(G, P):
    from PIL import Image, ImageDraw
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    rng = np.random.default_rng(81)
    blocks = {}
    stats = {}
    tennis = np.zeros((Hh, Ww), bool)
    hidden = hidden_pitches(osm)

    def poly(a):
        img = Image.new("L", (Ww, Hh), 0)
        ImageDraw.Draw(img).polygon([xz(*p) for p in a["rings"][0]], fill=1)
        return np.asarray(img).astype(bool) & G["mask"] & (G["building"] == 0)

    for a in osm["areas"]:
        t = a["tags"]
        kind = t.get("leisure")
        if kind not in ("playground", "pitch", "swimming_pool"):
            continue
        pts = np.array([xz(*p) for p in a["rings"][0]], float)
        cx, cz = pts.mean(0).astype(int)
        if not (0 <= cz < Hh and 0 <= cx < Ww) or not G["mask"][cz, cx]:
            continue
        inside = poly(a)
        if inside.sum() < 6:
            continue
        zs, xs = np.nonzero(inside)
        if kind == "playground":
            # bark surface, a swing frame, a slide, a climbing frame
            for z, x in zip(zs, xs):
                blocks[(int(x), int(G["ground"][z, x]), int(z))] = P("coarse_dirt")
            g = int(G["ground"][cz, cx])
            for dx in (-2, 2):
                for y in range(g + 1, g + 5):
                    blocks[(cx + dx, y, cz)] = P("red_concrete")
            for dx in range(-2, 3):
                blocks[(cx + dx, g + 5, cz)] = P("red_concrete")
            for dx in (-1, 1):
                for y in (g + 3, g + 4):
                    blocks[(cx + dx, y, cz)] = P("iron_chain", axis="y")
                blocks[(cx + dx, g + 2, cz)] = P("oak_slab", type="top")
            sx, sz = cx + 5, cz
            for k in range(4):
                blocks[(sx + k, g + 4 - k, sz)] = P("yellow_concrete") if k == 0 else P(
                    "smooth_quartz_stairs", facing="west", half="bottom", shape="straight")
            for y in range(g + 1, g + 4):
                blocks[(sx - 1, y, sz)] = P("ladder", facing="west")
            blocks[(sx, g + 1, sz)] = P("blue_concrete")
            blocks[(sx, g + 2, sz)] = P("blue_concrete")
            blocks[(sx, g + 3, sz)] = P("blue_concrete")
            stats["playgrounds"] = stats.get("playgrounds", 0) + 1
        elif kind == "pitch" and "tennis" in t.get("sport", "") and a["id"] != "w450242572":   # (heights_school's)
            # green courts with white lines in a red surround, a net across each; one outline can hold several
            # courts (a single court with its run-off is about 34 x 17); fenced in groups below
            c, vt, L, W = rect_axes(pts)
            na, nw = max(1, int(2 * L / 34)), max(1, int(2 * W / 17))
            L, W = L / na, W / nw                                       # one court's share of the outline
            lc, wc = min(11.9, L - 1), min(5.5, W - 1)                 # doubles court, or its share if smaller
            u = (np.stack([xs, zs], 1) - c) @ vt[0] + L * na
            v = (np.stack([xs, zs], 1) - c) @ vt[1] + W * nw
            uu = np.abs(u - (np.clip(u // (2 * L), 0, na - 1) + 0.5) * 2 * L)
            vv = np.abs(v - (np.clip(v // (2 * W), 0, nw - 1) + 0.5) * 2 * W)
            sv, sg = lc * 0.54, wc * 0.75                                # service line, singles sideline
            court = (uu <= lc + 0.5) & (vv <= wc + 0.5)
            line = court & ((np.abs(uu - lc) < 0.5) | (np.abs(vv - wc) < 0.5) | ((np.abs(vv - sg) < 0.5) & (uu <= lc))
                            | ((np.abs(uu - sv) < 0.5) & (vv <= sg)) | ((vv < 0.5) & (uu <= sv)))
            for z, x, cl, ln in zip(zs, xs, court, line):
                blocks[(int(x), int(G["ground"][z, x]), int(z))] = P(
                    "white_concrete" if ln else "green_concrete" if cl else "red_terracotta")
            ns = abs(vt[1][1]) > abs(vt[1][0])                           # net runs north-south
            for i in range(na):
                for j in range(nw):
                    cc = c + vt[0] * (2 * L * (i + 0.5) - L * na) + vt[1] * (2 * W * (j + 0.5) - W * nw)
                    for k in np.linspace(-wc - 1, wc + 1, int(2 * wc + 3)):
                        x, z = (int(round(q)) for q in cc + vt[1] * k)
                        if 0 <= z < Hh and 0 <= x < Ww and inside[z, x]:
                            blocks[(x, int(G["ground"][z, x]) + 1, z)] = P(
                                "white_stained_glass_pane", north=str(ns).lower(), south=str(ns).lower(),
                                east=str(not ns).lower(), west=str(not ns).lower(), waterlogged="false")
            stats["tennis courts"] = stats.get("tennis courts", 0) + na * nw
            tennis |= inside
        elif kind == "pitch" and ("soccer" in t.get("sport", "") or "basketball" in t.get("sport", "")) \
                and a["id"] not in hidden:
            # goals (posts and a crossbar, 7 wide) or basketball hoops at both ends of the long axis
            c, vt, L, W = rect_axes(pts)
            ball = "soccer" not in t["sport"]
            for end in (-1, 1):
                if ball:
                    x, z = (int(round(v)) for v in c + vt[0] * end * (L - 1))
                    if not (0 <= z < Hh and 0 <= x < Ww) or not inside[z, x]:
                        continue
                    g = int(G["ground"][z, x])
                    for y in range(g + 1, g + 4):
                        blocks[(x, y, z)] = P("polished_blackstone_wall", up="true", north="none", south="none",
                                              east="none", west="none", waterlogged="false")
                    bx, bz = (int(round(v)) for v in c + vt[0] * end * (L - 2))
                    blocks[(bx, g + 4, bz)] = P("white_concrete")
                    blocks[(bx, g + 3, bz)] = P("orange_stained_glass")          # the hoop under the board
                    continue
                half = min(3.5, W - 1)
                ends = [c + vt[0] * end * (L - 0.5) + vt[1] * k for k in np.linspace(-half, half, int(2 * half) + 1)]
                cells = [tuple(int(round(v)) for v in p) for p in ends]
                if not all(0 <= z < Hh and 0 <= x < Ww and G["mask"][z, x] for x, z in cells):
                    continue
                g = int(np.median([G["ground"][z, x] for x, z in cells]))
                for i, (x, z) in enumerate(cells):
                    if i in (0, len(cells) - 1):
                        blocks[(x, g + 1, z)] = blocks[(x, g + 2, z)] = P("white_concrete")
                    blocks[(x, g + 3, z)] = P("white_concrete")
            stats["goals/hoops"] = stats.get("goals/hoops", 0) + 2
        elif kind == "pitch" and t.get("sport") == "skateboard":
            # concrete with a quarter pipe at each end, a box with a rail in the middle
            c, vt, L, _ = rect_axes(pts)
            g = int(np.median(G["ground"][zs, xs]))
            uu = (np.stack([xs, zs], 1) - c) @ vt[0]
            vv = (np.stack([xs, zs], 1) - c) @ vt[1]
            ax = int(np.argmax(np.abs(vt[0])))                         # long axis is x (0) or z (1)
            from scipy import ndimage
            rim = inside & ~ndimage.binary_erosion(inside, np.ones((3, 3), bool))   # its own fence, joined all round
            fence = {}
            for z, x, u, v in zip(zs, xs, uu, vv):
                x, z = int(x), int(z)
                if rim[z, x] and t.get("barrier") == "fence":             # only where one is mapped
                    blocks[(x, g, z)] = P("smooth_stone")
                    fence[(x, g + 1, z)] = True
                    continue
                for y in range(g + 1, g + 4):
                    blocks.setdefault((x, y, z), P("air"))
                blocks[(x, g, z)] = P("smooth_stone")
                d = L - abs(u)
                face = (("west", "east") if ax == 0 else ("north", "south"))[int(u * vt[0][ax] > 0)]
                if d < 1.5:
                    blocks[(x, g + 1, z)] = P("smooth_stone")
                    blocks[(x, g + 2, z)] = P("smooth_stone_slab", type="bottom")
                elif d < 2.5:
                    blocks[(x, g + 1, z)] = P("stone_stairs", facing=face, half="bottom", shape="straight",
                                              waterlogged="false")
                elif abs(u) < 2.5 and abs(v) < 1.5:
                    blocks[(x, g + 1, z)] = P("smooth_stone_slab", type="bottom")
                elif abs(u) < 2.5 and abs(v - 2) < 0.5:
                    blocks[(x, g + 1, z)] = P("iron_bars", north="false", south="false", east="false", west="false",
                                              waterlogged="false")
            import houses
            blocks.update(houses.connect(fence, "oak_fence", P, wall=False))
            G["surface"][inside] = 9                                    # paved: no grass tufts
            stats["skate parks"] = stats.get("skate parks", 0) + 1
        elif kind == "swimming_pool":
            g = int(np.median(G["ground"][zs, xs]))
            edge = inside & ~__import__("scipy.ndimage", fromlist=["x"]).binary_erosion(inside)
            for z, x in zip(zs, xs):
                if edge[z, x]:
                    blocks[(int(x), g, int(z))] = P("smooth_quartz")
                else:
                    blocks[(int(x), g - 2, int(z))] = P("light_blue_concrete")
                    blocks[(int(x), g - 1, int(z))] = P("water", level=0)
                    blocks[(int(x), g, int(z))] = P("water", level=0)
            stats["pools"] = stats.get("pools", 0) + 1
    # a mesh fence round each group of tennis courts, with a gate in the middle of its south side
    from scipy import ndimage
    from houses import connect
    grp, n = ndimage.label(ndimage.binary_closing(tennis, iterations=3) | tennis)
    fence = set()
    for i in range(1, n + 1):
        r = grp == i
        ring = ndimage.binary_dilation(r) & ~r & G["mask"] & (G["building"] == 0) & (G["water"] == -999)
        G["surface"][r] = 14                                           # tennis: no grass tufts or bushes
        for z, x in zip(*np.nonzero(r & ~tennis)):                  # the gaps between courts: red surround
            blocks[(int(x), int(G["ground"][z, x]), int(z))] = P("red_terracotta")
        zs, xs = np.nonzero(ring)
        gate = (zs == zs.max()) & (np.abs(xs - np.median(xs[zs == zs.max()])) <= 1)
        for z, x, gt in zip(zs, xs, gate):
            if not gt:
                fence.update((int(x), y, int(z)) for y in range(int(G["ground"][z, x]) + 1, int(G["ground"][z, x]) + 4))
    blocks.update(connect(fence, "iron_bars", P, wall=False))
    # sculptures, shelters and picnic tables from the map's points
    import lock

    def name_sign(x, z, g, d, lines):
        """A standing sign d blocks from (x, z) on the first side clear of buildings, facing away from it."""
        for dx, dz, rot in ((0, d, 0), (0, -d, 8), (d, 0, 12), (-d, 0, 4)):
            sx, sz = x + dx, z + dz
            if 0 <= sz < Hh and 0 <= sx < Ww and not G["building"][sz - 1:sz + 2, sx - 1:sx + 2].any():
                blocks[(sx, g + 1, sz)] = P("oak_sign", rotation=rot)
                G["block_entities"].setdefault((sx // 16, sz // 16), []).append(lock.sign_entity(sx, g + 1, sz, lines))
                return
    for nd in osm["nodes"]:
        t = nd["tags"]
        x, z = xz(*nd["pt"])
        if not (0 <= z < Hh and 0 <= x < Ww) or not G["mask"][z, x] or G["water"][z, x] != -999 \
                or G["building"][z, x]:
            continue
        g = int(G["ground"][z, x])
        if t.get("tourism") == "artwork" and t.get("artwork_type") in ("sculpture", "statue", None) \
                or t.get("historic") == "memorial" and t.get("memorial") == "statue":
            wood = t.get("material") == "wood"
            body, arm = ("stripped_oak_log", "stripped_spruce_log") if wood else ("stone_bricks", "stone_brick_wall")
            blocks[(x, g, z)] = P("coarse_dirt" if wood else "smooth_stone")
            for y in range(g + 1, g + 4):
                blocks[(x, y, z)] = P(body, axis="y") if wood else P(body)
            blocks[(x, g + 4, z)] = P("oak_log" if wood else "chiseled_stone_bricks", **({"axis": "y"} if wood else {}))
            if rng.random() < 0.5 and wood:                            # some carvings get arms or wings
                for d in (-1, 1):
                    blocks[(x + d, g + 3, z)] = P(arm, axis="x")
            if t.get("name"):
                name_sign(x, z, g, 1, ["", t["name"][:15], "", ""])
            stats["sculptures"] = stats.get("sculptures", 0) + 1
        elif "well" in t.get("name", "").lower().split() or t.get("tourism") == "attraction":
            # St Anne's Holy Well: a flint well-head round the water; an attraction (the King's Spy Oak, a real
            # tree from the LiDAR) just gets its name on a sign
            if "highway" in t:                              # the bus stop named after the well is not a well
                continue
            if nd["id"] == "n5764226378":
                # St Anne's Well, Priest Hill (the user's photo): a round brick drum with a pale stone plaque
                # facing the road, a domed iron cage over the dry shaft, a drinking bowl at its foot, on a raised
                # round base you can walk right round; a close-board fence behind and a bench beside it. On the grass
                # verge in front of the house, one back and four west of the mapped point: the base's front edge just
                # meets the pavement and keeps off the road, and the fence runs along the verge's back, clear of the house.
                cx, cz = x - 4, z - 1
                b = int(G["ground"][cz - 2:cz + 3, cx - 2:cx + 3].max())
                G.setdefault("no_trees", []).append((cx - 5, cz - 3, cx + 5, cz + 3))
                G.setdefault("no_kerb", []).append((cx - 7, cz - 4, cx + 7, cz + 3))   # a flush pavement in front
                for dx in range(-6, 7):                 # a clear lawn round it: no neighbours' garden walls or hedges
                    for dz in range(-2, 3):             # (the houses' stamp runs first, so this air wins)
                        if not G["building"][cz + dz, cx + dx] and G["surface"][cz + dz, cx + dx] in (1, 5):
                            for y in range(1, 4):
                                blocks[(cx + dx, int(G["ground"][cz + dz, cx + dx]) + y, cz + dz)] = P("air")
                for dx in (-7, 7):                      # a wall cut short by the lawn ends in a brick pier
                    for dz in range(-2, 3):
                        X_, Z_ = cx + dx, cz + dz
                        Y_ = int(G["ground"][Z_, X_]) + 1
                        if (X_, Y_, Z_) in G.get("h_blocks", {}) and not G["building"][Z_, X_]:
                            blocks[(X_, Y_, Z_)] = P("bricks")
                for dx in range(-2, 3):
                    for dz in range(-2, 3):
                        if abs(dx) == 2 == abs(dz):
                            continue
                        drum = max(abs(dx), abs(dz)) == 1
                        inner = dx == 0 == dz
                        blocks[(cx + dx, b, cz + dz)] = P("coarse_dirt" if inner else "bricks")
                        corner = abs(dx) == 1 == abs(dz)
                        for y in (b + 1, b + 2):                        # two courses, so the plaque clears the bowl
                            blocks[(cx + dx, y, cz + dz)] = (
                                P("brick_wall", up="true", north="none", south="none", east="none", west="none",
                                  waterlogged="false") if corner else P("bricks")) if drum \
                                else P("air") if inner or y > b + 1 \
                                else P("brick_slab", type="bottom", waterlogged="false")   # the round step
                        blocks[(cx + dx, b + 3, cz + dz)] = P(
                            "iron_bars", north=str(dz > -1).lower(), south=str(dz < 1).lower(),
                            west=str(dx > -1).lower(), east=str(dx < 1).lower(),
                            waterlogged="false") if drum or inner else P("air")
                for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):    # the dome's crown
                    blocks[(cx + dx, b + 4, cz + dz)] = P(
                        "iron_bars", north=str(dz == 0 or dz > 0).lower() if dx == 0 else "false",
                        south=str(dz == 0 or dz < 0).lower() if dx == 0 else "false",
                        west=str(dx == 0 or dx > 0).lower() if dz == 0 else "false",
                        east=str(dx == 0 or dx < 0).lower() if dz == 0 else "false", waterlogged="false")
                blocks[(cx, b + 2, cz - 1)] = P("smooth_quartz")
                blocks[(cx, b + 2, cz - 2)] = P("birch_wall_sign", facing="north", waterlogged="false")
                G["block_entities"].setdefault((cx // 16, (cz - 2) // 16), []).append(lock.sign_entity(
                    cx, b + 2, cz - 2, ["THE HOLY WELL", "OF S. ANNE", "healing waters", "for pilgrims"]))
                blocks[(cx, b + 1, cz - 2)] = P("cauldron")
                for fx in range(cx - 6, cx + 7):                       # the fence, two high
                    if G["building"][cz + 3, fx] or any(abs(d[0] - fx) <= 1 and abs(d[2] - cz - 3) <= 1
                                                        for d in near_doors(G, cz + 3, fx)):
                        continue
                    fg = int(G["ground"][cz + 3, fx])
                    for y in (fg + 1, fg + 2):
                        blocks[(fx, y, cz + 3)] = P("spruce_fence", north="false", south="false",
                                                    west=str(fx > cx - 6).lower(), east=str(fx < cx + 6).lower(),
                                                    waterlogged="false")
                for bx in (cx + 3, cx + 4):
                    blocks[(bx, int(G["ground"][cz + 2, bx]) + 1, cz + 2)] = P(
                        "spruce_stairs", facing="south", half="bottom", shape="straight", waterlogged="false")
                tx, tz = cx - 4, cz + 1                                # the big tree beside it (second photo)
                tg = int(G["ground"][tz, tx])
                for ddx in range(-3, 4):
                    for ddy in range(-2, 4):
                        for ddz in range(-3, 4):
                            if ddx * ddx + ddy * ddy * 2 + ddz * ddz <= 10 and tz + ddz < cz + 4:
                                blocks[(tx + ddx, tg + 8 + ddy, tz + ddz)] = P("oak_leaves", persistent="true")
                for y in range(tg + 1, tg + 8):
                    blocks[(tx, y, tz)] = P("oak_log", axis="y")
                stats["named spots"] = stats.get("named spots", 0) + 1
                continue
            if t.get("tourism") != "attraction":
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        blocks[(x + dx, g + 1, z + dz)] = P("water", level=0) if dx == dz == 0 else P(
                            "andesite_wall", up="true", north="none", south="none", east="none", west="none",
                            waterlogged="false")
                blocks[(x, g, z)] = P("water", level=0)
            words = t["name"].split()
            name_sign(x, z, g, 2, [" ".join(words[i:i + 2])[:15] for i in range(0, min(len(words), 8), 2)])
            stats["named spots"] = stats.get("named spots", 0) + 1
        elif t.get("amenity") == "shelter":
            # four posts, a slab roof and a bench along the back
            for dx in (-1, 1):
                for dz in (-1, 1):
                    for y in (g + 1, g + 2):
                        blocks[(x + dx, y, z + dz)] = P("dark_oak_fence", north="false", south="false", east="false",
                                                        west="false", waterlogged="false")
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    blocks[(x + dx, g + 3, z + dz)] = P("dark_oak_slab", type="bottom", waterlogged="false")
                blocks[(x + dx, g + 1, z - 1)] = P("dark_oak_stairs", facing="north", half="bottom",
                                                   shape="straight", waterlogged="false")
            stats["shelters"] = stats.get("shelters", 0) + 1
        elif t.get("leisure") == "picnic_table":
            for dx in (0, 1):
                blocks[(x + dx, g + 1, z)] = P("spruce_slab", type="top", waterlogged="false")
                for dz in (-1, 1):
                    blocks[(x + dx, g + 1, z + dz)] = P("spruce_slab", type="bottom", waterlogged="false")
            stats["picnic tables"] = stats.get("picnic tables", 0) + 1
    print("leisure:", stats)
    return block_stamp(blocks)


# ---- car parks: white bay lines, a few parked cars ---------------------------------------------------

def car_parks(G, P):
    from PIL import Image, ImageDraw
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    rng = np.random.default_rng(91)
    blocks = {}
    n = 0
    from scipy import ndimage
    near_wall = ndimage.binary_dilation(G["building"] > 0, iterations=2)
    for a in osm["areas"]:
        if a["tags"].get("amenity") != "parking" or a["tags"].get("parking") in ("underground", "multi-storey"):
            continue
        if a["id"] == "w450242574":
            continue                                # The Heights forecourt: laid out by heights_school
        pts = np.array([xz(*p) for p in a["rings"][0]], float)
        img = Image.new("L", (Ww, Hh), 0)
        ImageDraw.Draw(img).polygon([tuple(p) for p in pts], fill=1)
        inside = np.asarray(img).astype(bool) & G["mask"] & (G["building"] == 0) & (G["surface"] == 8)
        if inside.sum() < 40:
            continue

        def paint(X, Z, blk):
            if 0 <= Z < Hh and 0 <= X < Ww and inside[Z, X]:
                blocks[(X, int(G["ground"][Z, X]) + (0 if blk == line_blk else 1), Z)] = blk
                return True
            return False

        def car(cx, cz, u, nv):
            """A car 2 wide (along u) x 3 long (along nv), nose into the bay."""
            g = int(G["ground"][int(round(cz)), int(round(cx))])
            col = P(CAR_COLOURS[rng.integers(len(CAR_COLOURS))])
            cells = [(int(round(cx + u[0] * a_ + nv[0] * b_)), int(round(cz + u[1] * a_ + nv[1] * b_)), b_)
                     for a_ in (-0.5, 0.5) for b_ in (-1, 0, 1)]
            if all(0 <= Z < Hh and 0 <= X < Ww and inside[Z, X] for X, Z, _ in cells) and not any(
                    abs(X - dx_) <= 2 and abs(Z - dz_) <= 2 for X, Z, _ in cells
                    for dx_, _, dz_ in near_doors(G, int(round(cz)), int(round(cx)))) and not any(
                    near_wall[Z, X] for X, Z, _ in cells):   # never across a door (shop doors come later)
                for X, Z, b_ in cells:
                    blocks[(X, g + 1, Z)] = col
                    if b_ <= 0:
                        blocks[(X, g + 2, Z)] = P("light_gray_stained_glass")

        line_blk = P("white_concrete")
        # bays come off the car park's mapped aisles: a 5 m line every 3 m either side, cars nose-in between
        aisles = []
        for l in osm["lines"]:
            if l["tags"].get("service") == "parking_aisle" or l["tags"].get("highway") == "service":
                q = np.array([xz(*p) for p in l["pts"]], float)
                inn = [(0 <= int(z) < Hh and 0 <= int(x) < Ww and inside[int(z), int(x)]) for x, z in q]
                if sum(inn) >= 1 and len(q) >= 2:
                    aisles += [(q[k], q[k + 1]) for k in range(len(q) - 1)]
        if aisles:
            for a0, a1 in aisles:
                L = np.hypot(*(a1 - a0))
                if L < 4:
                    continue
                ang = np.arctan2(*(a1 - a0)[::-1])
                snap = np.round(ang / (np.pi / 2)) * (np.pi / 2)
                if abs(ang - snap) < np.radians(20):              # nearly square to the grid: square it up
                    ang = snap
                u = np.array([np.cos(ang), np.sin(ang)])
                nv = np.array([-u[1], u[0]])
                for side in (1, -1):
                    nn = nv * side
                    for t in np.arange(1.5, L - 1, 3.0):
                        base = a0 + u * t
                        for r in np.arange(3.5, 8.5, 0.5):        # separator line (aisle is ~6 m wide)
                            X, Z = (int(round(v)) for v in base + nn * r)
                            paint(X, Z, line_blk)
                        if rng.random() < 0.35 and t + 1.5 < L - 1:
                            cxz = base + u * 1.5 + nn * 6
                            car(cxz[0], cxz[1], u, nn)
            n += 1
            continue
        # no aisles mapped: rows on the car park's long axis, snapped square to the grid when nearly square
        c = pts.mean(0)
        u_, s_, vt = np.linalg.svd(pts - c, full_matrices=False)
        ang = np.arctan2(vt[0][1], vt[0][0])
        snap = np.round(ang / (np.pi / 2)) * (np.pi / 2)
        if abs(ang - snap) < np.radians(20):
            ang = snap
        major = np.array([np.cos(ang), np.sin(ang)])
        minor = np.array([-major[1], major[0]])
        zs, xs = np.nonzero(inside)
        rel = np.stack([xs, zs], 1) - c
        along, across = rel @ major, rel @ minor
        row = np.mod(across, 16)
        bays = (row < 5) | (row >= 11)
        for (x, z), l in zip(zip(xs, zs), bays & (np.mod(along, 3) < 1)):
            if l:
                paint(int(x), int(z), line_blk)
        for f in np.arange(np.floor(along.min() / 3) * 3 + 1.5, along.max(), 3):
            for rc in (2.5, 13.5):
                for k in np.arange(np.floor(across.min() / 16) * 16, across.max(), 16):
                    if rng.random() < 0.35:
                        cxz = c + major * f + minor * (k + rc)
                        car(cxz[0], cxz[1], major, minor)
        n += 1
    print("car parks marked:", n)
    return block_stamp(blocks)


# ---- countryside: hedgerows round fields, undergrowth in woods -----------------------------------------

def countryside(G, P):
    from scipy import ndimage
    rng = np.random.default_rng(101)
    s = G["surface"]
    field = np.isin(s, (11,)) | ((s == 1) & (G["building"] == 0))
    farm = np.isin(s, (11,))
    # hedgerow on the boundary of farmland where it meets anything else (not water or roads)
    boundary = farm & ndimage.binary_dilation(~farm & ~np.isin(s, (2, 3, 4, 5)) & G["mask"])
    blocks = {}
    hedge = P("oak_leaves", persistent="true")
    for z, x in zip(*np.nonzero(boundary)):
        g = int(G["ground"][z, x])
        blocks[(int(x), g + 1, int(z))] = hedge
        blocks[(int(x), g + 2, int(z))] = hedge
    # woodland floor: ferns, bushes, fallen logs, bluebells-ish
    wood = (s == 15) & (G["building"] == 0)
    zs, xs = np.nonzero(wood)
    picks = rng.random(len(zs))
    for z, x, r in zip(zs, xs, picks):
        g = int(G["ground"][z, x])
        if r < 0.09 and any(abs(dx_ - x) <= 1 and abs(dz_ - z) <= 1 for dx_, _, dz_ in near_doors(G, z, x)):
            continue                                                  # nothing growing in front of a door
        if r < 0.04:
            blocks.setdefault((int(x), g + 1, int(z)), P("oak_leaves", persistent="true"))
        elif r < 0.08:
            blocks.setdefault((int(x), g + 1, int(z)), P("large_fern", half="lower"))
            blocks.setdefault((int(x), g + 2, int(z)), P("large_fern", half="upper"))
        elif r < 0.09:
            blocks.setdefault((int(x), g + 1, int(z)), P("blue_orchid"))
        elif r < 0.0915:
            for k in range(3):
                blocks.setdefault((int(x) + k, g + 1, int(z)), P("oak_log", axis="x"))
    print(f"hedgerows: {int(boundary.sum())} m, woodland floor blocks: {len(blocks) - 2 * int(boundary.sum())}")
    return block_stamp(blocks)


def allotments(G, P):
    """Allotments as they look: 5 m plots split by grass paths, a shed with a felt roof on about one plot in
    four, compost bins, water butts and runner-bean canes."""
    rng = np.random.default_rng(202)
    s, ground = G["surface"], G["ground"]
    allot = (s == 12) & (G["building"] == 0)   # surfaces.SURFACE "allotment"
    blocks = {}
    shed = P("spruce_planks")
    roof = P("spruce_slab", type="bottom")
    zs, xs = np.nonzero(allot)
    sheds = 0
    for z, x in zip(zs, xs):
        z, x = int(z), int(x)
        g = int(ground[z, x])
        if x % 6 == 0 or z % 12 == 0:            # grass paths between plots
            blocks[(x, g, z)] = P("grass_block")
            blocks[(x, g + 1, z)] = P("short_grass") if rng.random() < 0.3 else P("air")
            continue
        r = rng.random()
        if x % 6 == 1 and z % 12 == 1 and r < 0.25 and allot[z:z + 3, x:x + 3].all() \
                and np.ptp(ground[z:z + 2, x - 1:x + 2]) <= 1:
            f = int(ground[z + 1, x - 1])           # 2 x 2 shed, floor level with the path outside its door
            for dx in range(2):
                for dz in range(2):
                    gg = int(ground[z + dz, x + dx])
                    for y in range(min(gg, f) + 1, f + 3):
                        blocks[(x + dx, y, z + dz)] = shed
                    blocks[(x + dx, f + 3, z + dz)] = roof
            blocks[(x + 1, f, z + 1)] = shed               # the cell behind the door is the room
            blocks[(x + 1, f + 1, z + 1)] = P("air")
            blocks[(x + 1, f + 2, z + 1)] = P("air")
            blocks[(x, f, z + 1)] = shed
            blocks[(x, f + 1, z + 1)] = P("spruce_door", facing="west", half="lower", hinge="left", open="false")
            blocks[(x, f + 2, z + 1)] = P("spruce_door", facing="west", half="upper", hinge="left", open="false")
            G.setdefault("no_trunk", set()).update((x + a, z + c) for a in (0, 1) for c in (0, 1))
            sheds += 1
        elif r < 0.01:
            blocks.setdefault((x, g + 1, z), P("composter", level=5))
        elif r < 0.015:
            blocks.setdefault((x, g + 1, z), P("barrel", facing="up", open="false"))   # water butt
        elif r < 0.03 and z % 12 == 6:
            blocks[(x, g, z)] = P("coarse_dirt")    # bamboo won't stand on farmland
            for dy in (1, 2):                       # bean canes
                blocks[(x, g + dy, z)] = P("bamboo", age=0, leaves="small", stage=0)
    print(f"allotments: {int(allot.sum())} m2, {sheds} sheds")
    return block_stamp(blocks)


def crossings(G, P):
    """Road crossings from OSM nodes. Zebras: white stripes running with the traffic across the road, and a
    Belisha beacon (black-and-white pole, orange globe) on each kerb. Signal crossings and junction signals:
    a black traffic-light pole on each kerb."""
    osm = json.load(open("build/osm.json"))
    s, ground, mask = G["surface"], G["ground"], G["mask"]
    Hh, Ww = mask.shape
    road = np.isin(s, (3, 4))   # surfaces.SURFACE road, minor_road
    segs = []
    for l in osm["lines"]:
        if l["tags"].get("highway") in ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
                                        "residential", "service", "living_street"):
            p = [xz(*q) for q in l["pts"]]
            segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(p[:-1], p[1:])]
    S = np.array(segs, float)
    d = S[:, 2:] - S[:, :2]
    blocks = {}
    stripes = []
    zebras = signals = pelicans = dropped = 0
    rails = set()
    # a signal-controlled pedestrian crossing is mapped as the crossing itself plus a signal node on each
    # approach: that is one crossing with two poles, not three sets of lights
    ped = np.array([xz(*n_["pt"]) for n_ in osm["nodes"] if n_["tags"].get("highway") == "crossing"
                    and n_["tags"].get("crossing") == "traffic_signals"] or [(-999, -999)], float)
    for nd in osm["nodes"]:
        t = nd["tags"]
        hw = t.get("highway")
        if hw == "traffic_signals" and np.hypot(*(ped - xz(*nd["pt"])).T).min() < 25:
            dropped += 1
            continue
        zebra = hw == "crossing" and (t.get("crossing_ref") in ("zebra", "parallel") or t.get("crossing") in ("zebra", "marked", "uncontrolled"))
        signal = hw == "traffic_signals" or (hw == "crossing" and t.get("crossing") == "traffic_signals")
        if not (zebra or signal):
            continue
        x, z = xz(*nd["pt"])
        if not (0 <= z < Hh and 0 <= x < Ww) or not mask[z, x]:
            continue
        if not road[z, x]:                                   # mapped on the pavement edge: snap onto the road
            near = np.argwhere(road[max(0, z - 3):z + 4, max(0, x - 3):x + 4])
            if not len(near):
                continue
            j = int(np.argmin(((near - [min(z, 3), min(x, 3)]) ** 2).sum(1)))
            z, x = int(near[j][0] + max(0, z - 3)), int(near[j][1] + max(0, x - 3))
        tt = np.clip(((x - S[:, 0]) * d[:, 0] + (z - S[:, 1]) * d[:, 1]) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
        k = int(np.argmin(np.hypot(S[:, 0] + tt * d[:, 0] - x, S[:, 1] + tt * d[:, 1] - z)))
        # square to the block grid: the crossing runs along whichever axis is nearest across the road, so the
        # stripes are clean straight bars, not a scatter of blocks at the road's angle
        ux, uz = d[k] / max(np.hypot(*d[k]), 1e-9)          # along the road
        ax_ = (1, 0) if abs(ux) >= abs(uz) else (0, 1)       # along, snapped
        vx, vz = ax_[1], ax_[0]                              # across, snapped
        kerbs = []
        for sgn in (1, -1):                                  # walk out to each kerb
            for r in range(1, 16):
                cx, cz = x + vx * r * sgn, z + vz * r * sgn
                if not (0 <= cz < Hh and 0 <= cx < Ww) or not road[cz, cx]:
                    kerbs.append((cx, cz, r))
                    break
        if len(kerbs) < 2:
            continue
        if zebra:
            for c in range(-kerbs[1][2] + 1, kerbs[0][2]):   # kerb to kerb, alternating white and road
                if (c + kerbs[1][2]) % 2 == 0:
                    continue
                for a in (-1, 0, 1):                         # 3 wide along the road
                    cx, cz = x + vx * c + ax_[0] * a, z + vz * c + ax_[1] * a
                    if 0 <= cz < Hh and 0 <= cx < Ww and road[cz, cx]:
                        stripes.append((cx, int(ground[cz, cx]), cz))
            for cx, cz, r in kerbs:                          # red tactile paving where it meets the pavement
                for a in (-1, 0, 1):
                    tx_, tz_ = cx + ax_[0] * a, cz + ax_[1] * a
                    if 0 <= tz_ < Hh and 0 <= tx_ < Ww and s[tz_, tx_] in (5, 9) and not G["building"][tz_, tx_]:
                        blocks[(tx_, int(ground[tz_, tx_]), tz_)] = P("red_terracotta")
            zebras += 1
        elif hw == "crossing":
            # a pelican/puffin: two rows of studs across the road where people cross and red tactile paving;
            # away from junctions also a stop line 5 m back on each approach (on its own half of the road: we
            # drive on the left), zig-zags down both kerbs for 8 m and guard rails along the pavement edge.
            # The approach markings follow the road itself, station by station, so they stay on it round a
            # bend or on a road at an angle to the grid.
            at_junction = (np.hypot(*(ped - xz(*nd["pt"])).T) < 40).sum() > 1
            for c in range(-kerbs[1][2] + 1, kerbs[0][2]):
                for a in (-2, 2):
                    cx, cz = x + vx * c + ax_[0] * a, z + vz * c + ax_[1] * a
                    if c % 2 == 0 and 0 <= cz < Hh and 0 <= cx < Ww and road[cz, cx]:
                        stripes.append((cx, int(ground[cz, cx]), cz))
            for cx, cz, r in kerbs:
                for a in (-1, 0, 1):
                    tx_, tz_ = cx + ax_[0] * a, cz + ax_[1] * a
                    if 0 <= tz_ < Hh and 0 <= tx_ < Ww and s[tz_, tx_] in (5, 9) and not G["building"][tz_, tx_]:
                        blocks[(tx_, int(ground[tz_, tx_]), tz_)] = P("red_terracotta")
            tx, tz = (ux, uz) if ux * ax_[0] + uz * ax_[1] > 0 else (-ux, -uz)   # the road's own direction, along +A
            m_ = max(abs(tx), abs(tz))
            left = -1 if ax_ == (1, 0) else 1                 # which way across is the left of traffic heading +A

            def station(a):
                """The road centre a blocks along, and how far each kerb is from it: (px, pz, {side: r})."""
                px, pz = int(round(x + tx / m_ * a)), int(round(z + tz / m_ * a))
                if not (0 <= pz < Hh and 0 <= px < Ww) or not road[pz, px]:
                    return None
                out = {}
                for sgn in (1, -1):
                    for r in range(1, 16):
                        cx, cz = px + vx * r * sgn, pz + vz * r * sgn
                        if not (0 <= cz < Hh and 0 <= cx < Ww) or not road[cz, cx]:
                            out[sgn] = r
                            break
                return (px, pz, out) if len(out) == 2 else None
            for a in ([] if at_junction else list(range(-13, -3)) + list(range(4, 14))):
                st = station(a)
                if st is None:
                    continue
                px, pz, rr = st
                if abs(a) == 5:                               # stop line: the approaching lane's half
                    side = left if a < 0 else -left
                    for c in range(0, rr[side]):
                        cx, cz = px + vx * c * side, pz + vz * c * side
                        stripes.append((cx, int(ground[cz, cx]), cz))
                for sgn in (1, -1):
                    if abs(a) >= 6 and rr[sgn] >= 3:          # zig-zag: in and out along the kerb
                        cx, cz = px + vx * sgn * (rr[sgn] - 1 - a % 2), pz + vz * sgn * (rr[sgn] - 1 - a % 2)
                        stripes.append((cx, int(ground[cz, cx]), cz))
                    if abs(a) <= 9:                           # guard rail on the pavement edge
                        rx, rz = px + vx * sgn * rr[sgn], pz + vz * sgn * rr[sgn]
                        if 0 <= rz < Hh and 0 <= rx < Ww and s[rz, rx] in (5, 9) and not G["building"][rz, rx]:
                            rails.add((rx, int(ground[rz, rx]) + 1, rz))
            pelicans += 1
        else:
            signals += 1
        for cx, cz, r in kerbs:
            sx_, sz_ = cx, cz                                # the beacon stands just beside the crossing
            sx_, sz_ = sx_ + ax_[0] * 2, sz_ + ax_[1] * 2
            if not (0 <= sz_ < Hh and 0 <= sx_ < Ww) or G["building"][sz_, sx_] or G["water"][sz_, sx_] != -999 \
                    or road[sz_, sx_]:
                sx_, sz_ = cx, cz
            if not (0 <= sz_ < Hh and 0 <= sx_ < Ww) or G["building"][sz_, sx_] or G["water"][sz_, sx_] != -999:
                continue
            g = int(ground[sz_, sx_])
            if zebra:
                for dy in (1, 2, 3):
                    blocks[(sx_, g + dy, sz_)] = P("polished_blackstone_wall" if dy % 2 else "diorite_wall", up="true",
                                                   north="none", south="none", east="none", west="none")
                blocks[(sx_, g + 4, sz_)] = P("shroomlight")
            else:
                for dy in (1, 2):
                    blocks[(sx_, g + dy, sz_)] = P("polished_blackstone_wall", up="true", north="none", south="none",
                                                   east="none", west="none")
                blocks[(sx_, g + 3, sz_)] = P("black_concrete")
                blocks[(sx_, g + 4, sz_)] = P("black_concrete")
    for cell, blk in __import__("houses").connect(rails, "iron_bars", P, wall=False).items():
        blocks.setdefault(cell, blk)
    print(f"crossings: {zebras} zebras, {pelicans} signal crossings, {signals} junction signal pole pairs, "
          f"{dropped} approach signals folded into their crossing")
    base = block_stamp(blocks)
    white, wslab = P("white_concrete"), P("smooth_quartz_slab", type="bottom")
    road_slab = P("deepslate_tile_slab", type="bottom")
    by_chunk = {}
    for x, y, z in stripes:
        by_chunk.setdefault((x // 16, z // 16), []).append((x, y, z))

    def stamp(b, x0, z0, gg, w, sh, Y):
        base(b, x0, z0, gg, w, sh, Y)
        for x, y, z in by_chunk.get((x0 // 16, z0 // 16), ()):
            b[y + 64, z - z0, x - x0] = white
            if b[y + 65, z - z0, x - x0] == road_slab:       # a ramp step under the crossing: paint it too
                b[y + 65, z - z0, x - x0] = wslab
    return stamp


# ---- Caversham Lock island and View Island: lamps, benches, railings, a carved head ------------------------

LOCK_PATHS = (3880, 4180, 3940, 4200)   # x0, x1, z0, z1 round the lock, the weir and View Island


def island_paths(G, P):
    """The paths round the lock island, over the weir and through View Island, from the Commons photos: black
    Victorian lamp posts, blue benches facing the water, black railings where the path meets the water, and
    one of View Island's chainsaw-carved wooden heads in the trees."""
    osm = json.load(open("build/osm.json"))
    x0, x1, z0, z1 = LOCK_PATHS
    Hh, Ww = G["mask"].shape
    s, ground, water = G["surface"], G["ground"], G["water"]
    rng = np.random.default_rng(55)
    blocks = {}
    lamps = benches = rails = 0
    post = P("polished_blackstone_wall", up="true", north="none", south="none", east="none", west="none")
    for l in osm["lines"]:
        if l["tags"].get("highway") not in ("footway", "cycleway", "path") or l["tags"].get("bridge"):
            continue
        pts = np.array([xz(*q) for q in l["pts"]], float)
        if not ((pts[:, 0] > x0) & (pts[:, 0] < x1) & (pts[:, 1] > z0) & (pts[:, 1] < z1)).any():
            continue
        walked = 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            seg = np.hypot(*(b - a))
            if seg < 0.5:
                continue
            u = (b - a) / seg
            nrm = np.array([-u[1], u[0]])
            for t in np.arange(0, seg, 1.0):
                c = a + u * t
                walked += 1
                if not (x0 < c[0] < x1 and z0 < c[1] < z1):
                    continue
                X, Z = int(round(c[0])), int(round(c[1]))
                if not (0 <= Z < Hh and 0 <= X < Ww) or not G["mask"][Z, X] or water[Z, X] != -999:
                    continue
                # which side is the water? (look 6 m either way)
                wet = []
                for sg in (1, -1):
                    q = (c + nrm * sg * np.arange(2, 7)[:, None]).round().astype(int)
                    ok = (q[:, 1] >= 0) & (q[:, 1] < Hh) & (q[:, 0] >= 0) & (q[:, 0] < Ww)
                    wet.append(ok.all() and (water[q[:, 1], q[:, 0]] != -999).any())
                side = 1 if wet[0] else (-1 if wet[1] else 0)
                if int(walked) % 18 == 0:                       # lamp post on the landward side
                    lx, lz = (c - nrm * (side or 1) * 2).round().astype(int)
                    if 0 <= lz < Hh and 0 <= lx < Ww and water[lz, lx] == -999 and not G["building"][lz, lx]:
                        g = int(ground[lz, lx])
                        for dy in (1, 2, 3):
                            blocks[(int(lx), g + dy, int(lz))] = post
                        blocks[(int(lx), g + 4, int(lz))] = P("lantern", hanging="false")
                        lamps += 1
                if side and int(walked) % 40 == 9:              # bench facing the water
                    bx, bz = (c + nrm * side * 2).round().astype(int)
                    if 0 <= bz < Hh and 0 <= bx < Ww and water[bz, bx] == -999 and not G["building"][bz, bx]:
                        facing = {(1, 0): "west", (-1, 0): "east", (0, 1): "north", (0, -1): "south"}[
                            tuple(int(v) for v in np.sign(np.round(nrm * side)))] if abs(nrm[0]) < 0.3 or abs(nrm[1]) < 0.3 else None
                        if facing:
                            g = int(ground[bz, bx])
                            # stairs face away from where you sit: a seat facing the water has its back landward
                            back = {"west": "east", "east": "west", "north": "south", "south": "north"}[facing]
                            ax_ = (0, 1) if facing in ("east", "west") else (1, 0)
                            for k in (0, 1):
                                blocks[(int(bx) + ax_[0] * k, g + 1, int(bz) + ax_[1] * k)] = P(
                                    "warped_stairs", facing=back, half="bottom", shape="straight")
                            benches += 1
                if side:                                        # railing on the bank edge, past the verge
                    for r in range(2, 6):
                        q = (c + nrm * side * r).round().astype(int)
                        if not (0 <= q[1] < Hh and 0 <= q[0] < Ww):
                            break
                        if water[q[1], q[0]] != -999:
                            e = (c + nrm * side * (r - 1)).round().astype(int)
                            if water[e[1], e[0]] == -999 and not G["building"][e[1], e[0]] and s[e[1], e[0]] not in (3, 4, 5, 6, 9):
                                blocks.setdefault((int(e[0]), int(ground[e[1], e[0]]) + 1, int(e[1])), P(
                                    "iron_bars", north="true", south="true", east="true", west="true"))
                                rails += 1
                            break
    # a carved head in View Island's trees (as in the photos): weathered wood, eyes and a big nose
    vz = np.argwhere((s[3960:4100, 4000:4200] == 15) & (water[3960:4100, 4000:4200] == -999))
    if len(vz):
        hz, hx = vz[len(vz) // 2] + [3960, 4000]
        g = int(ground[hz, hx])
        for dx in (0, 1):
            for dz in (0, 1):
                for dy in (1, 2, 3):
                    blocks[(int(hx) + dx, g + dy, int(hz) + dz)] = P("stripped_spruce_wood", axis="y")
        blocks[(int(hx), g + 3, int(hz) - 1)] = P("spruce_button", face="wall", facing="north", powered="false")
        blocks[(int(hx) + 1, g + 3, int(hz) - 1)] = P("spruce_button", face="wall", facing="north", powered="false")
        blocks[(int(hx), g + 2, int(hz) - 1)] = P("stripped_spruce_log", axis="z")   # the nose
    print(f"lock island paths: {lamps} lamps, {benches} benches, {rails} railing blocks")
    return block_stamp(blocks)


# ---- Reading Winter Wonderland on Hills Meadow car park (7 Nov 2026 - 3 Jan 2027) -----------------------

WONDERLAND = "w28963401"   # Hills Meadow car park


def winter_wonderland(G, P):
    """Reading's Winter Wonderland on Hills Meadow car park, from the user's photos: the white observation wheel
    (white gondolas, red-and-white legs, a ring of coloured lights), an ice rink under an open-sided white tent,
    wooden chalets with lit eaves, a harlequin helter-skelter, the yellow Coaster, the jungle funhouse with its
    blue spiral slide, striped prize stalls, a Catch-a-Fish stall, the Apres Bar deck, candy canes, lit trees,
    red carpet down the avenue and the red oval entrance arch with nutcrackers. Snow underfoot, for magic."""
    from PIL import Image, ImageDraw
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    area = next(a for a in osm["areas"] if a["id"] == WONDERLAND)
    img = Image.new("L", (Ww, Hh), 0)
    ImageDraw.Draw(img).polygon([xz(*p) for p in area["rings"][0]], fill=1)
    site = np.asarray(img).astype(bool) & G["mask"] & (G["building"] == 0)
    used = np.zeros_like(site)
    ground = G["ground"]
    rng = np.random.default_rng(1225)
    blocks = {}
    ents = []

    def put(x, y, z, name, **kw):
        blocks[(int(x), int(y), int(z))] = P(name, **kw)

    zs, xs = np.nonzero(site)
    mid = np.array([xs.mean(), zs.mean()])
    _, _, vt = np.linalg.svd(np.stack([xs, zs], 1) - mid, full_matrices=False)
    major, minor = vt[0], vt[1]
    span = np.ptp(np.stack([xs, zs], 1) @ major)

    def at(f, off=0.0):
        """A point f of the way along the site's long axis (-0.5 .. 0.5), off metres across it."""
        return mid + major * f * span + minor * off

    def place(w, d, pad=2, target=None):
        """The free spot nearest target (default the middle) that fits a w x d footprint (+ pad all round)."""
        cx, cz = target if target is not None else mid
        best = None
        for z in range(zs.min(), zs.max() - d + 1, 2):
            for x in range(xs.min(), xs.max() - w + 1, 2):
                box = np.s_[z - pad:z + d + pad, x - pad:x + w + pad]
                if site[box].all() and not used[box].any():
                    dist = (z + d / 2 - cz) ** 2 + (x + w / 2 - cx) ** 2
                    if best is None or dist < best[0]:
                        best = (dist, x, z)
        if best is None:
            return None
        _, x, z = best
        used[z - pad:z + d + pad, x - pad:x + w + pad] = True
        return x, z

    g0 = int(np.median(ground[site]))
    zs, xs = np.nonzero(site)
    # the giant wheel: 32 m across, in an x-y plane, A-frame legs, coloured gondolas, lights on the rim
    wx, wz = place(36, 10, 3, at(0.32))
    hx, hz, hy, R = wx + 18, wz + 5, g0 + 22, 16
    colours = ["red", "blue", "yellow", "lime", "orange", "magenta", "light_blue", "white"]
    if os.environ.get("WHEEL_BLOCKS"):      # the wheel built of blocks, which can't turn (for a Bedrock conversion)
        for t in np.linspace(0, 2 * np.pi, 400, endpoint=False):
            put(round(hx + R * np.cos(t)), round(hy + R * np.sin(t)), hz, "white_concrete")
        for k in range(16):                                           # spokes
            t = 2 * np.pi * k / 16
            for r in np.arange(1, R, 0.5):
                put(round(hx + r * np.cos(t)), round(hy + r * np.sin(t)), hz, "iron_bars", north="true", south="true",
                    east="false", west="false")
        for t in np.linspace(0, 2 * np.pi, 400, endpoint=False):    # coloured light ring just inside the rim
            put(round(hx + (R - 1) * np.cos(t)), round(hy + (R - 1) * np.sin(t)), hz,
                ["lime", "light_blue", "cyan", "light_blue"][int(t * 4) % 4] + "_stained_glass")
        for k in range(32):                                           # lamps round the rim
            t = 2 * np.pi * k / 32 + 0.05
            put(round(hx + R * np.cos(t)), round(hy + R * np.sin(t)), hz, "sea_lantern")
        for k in range(20):                                           # white gondolas hang just below the rim
            t = 2 * np.pi * k / 20
            gx, gy = round(hx + (R + 1) * np.cos(t)), round(hy + (R + 1) * np.sin(t)) - 2
            for dz in (-1, 0, 1):
                put(gx, gy, hz + dz, "white_concrete")
                put(gx, gy + 1, hz + dz, "glass_pane", north="false", south="false", east="true", west="true")
                put(gx, gy + 2, hz + dz, "smooth_quartz_slab", type="bottom")
    else:
        # the wheel as display entities that a datapack turns (tools/wheel.py), with a platform to board from
        # and the lever that starts it
        import lock
        import wheel
        for e in wheel.entities((hx + 0.5, hy + 0.5, hz + 0.5)):
            lock.add_entity(G, dict(e, UUID=lock.uuid_ints()))
        for x in range(hx - 3, hx + 4):
            for z in (hz + 4, hz + 5):
                put(x, g0 + 1, z, "smooth_quartz")
                put(x, g0 + 2, z, "smooth_quartz")
        for side, facing in ((-1, "east"), (1, "west")):
            for z in (hz + 4, hz + 5):
                put(hx + side * 4, g0 + 1, z, "smooth_quartz")
                put(hx + side * 4, g0 + 2, z, "smooth_quartz_stairs", facing=facing, half="bottom", shape="straight")
                put(hx + side * 5, g0 + 1, z, "smooth_quartz_stairs", facing=facing, half="bottom", shape="straight")
        put(hx + 3, g0 + 3, hz + 5, "lever", face="floor", facing="north", powered="false")
        G["wheel_lever"] = (3, g0 + 3 - hy, 5)          # from the hub block, for the datapack
    for dz in (-4, 4):                                            # A-frame legs to the hub, red and white
        for side in (-1, 1):
            for r in np.arange(0, 1, 0.02):
                y = round(g0 + 1 + (hy - g0 - 1) * r)
                put(round(hx + side * 9 * (1 - r)), y, hz + round(dz * (1 - r)),
                    "red_concrete" if (y // 3) % 2 else "white_concrete")
    put(hx, hy, hz, "sea_lantern")
    for dz in (-1, 1):
        put(hx, hy, hz + dz, "light_blue_concrete")
    # the ice rink: a white marquee 30 x 20 with a real ice floor, rink boards, glazed sides
    rx, rz = place(30, 20, 3, at(0.0))
    for z in range(rz, rz + 20):
        for x in range(rx, rx + 30):
            for y in range(g0 + 1, int(ground[z, x]) + 1):       # level the floor where the car park rises
                put(x, y, z, "air")
            edge = x in (rx, rx + 29) or z in (rz, rz + 19)
            put(x, g0, z, "packed_ice" if not edge else "smooth_stone")
            if x in (rx + 1, rx + 28) or z in (rz + 1, rz + 18):
                if not edge:
                    put(x, g0, z, "blue_ice")                     # the rink's edge ice
            ridge = min(z - rz, rz + 19 - z)                      # pitched roof rising to the middle
            if edge and (x - rx) % 6 == 0 and (z - rz) % 19 == 0 or edge and x in (rx, rx + 29) and (z - rz) % 6 == 0:
                for y in range(g0 + 1, g0 + 6):                   # tent poles; the sides stay open
                    put(x, y, z, "white_concrete")
            put(x, g0 + 6 + min(ridge, 8) // 2, z, "white_wool")
            if edge:
                put(x, g0 + 5, z, "white_wool")                   # the valance round the eaves
        for x in (rx + 2, rx + 27):                               # rink boards
            put(x, g0 + 1, z, "spruce_fence")
    for x in range(rx + 2, rx + 28):
        for z in (rz + 2, rz + 17):
            put(x, g0 + 1, z, "spruce_fence")
    for x in range(rx + 3, rx + 27, 4):                           # lights under the roof
        put(x, g0 + 8, rz + 10, "sea_lantern")
    sign_at = (rx + 15, g0 + 4, rz + 20)
    put(rx + 15, g0 + 4, rz + 19, "white_concrete")
    put(*sign_at, "spruce_wall_sign", facing="south")
    ents.append(sign_at + (["ICE RINK", "", "skate on real", "ice"],))
    # a carousel: round platform, striped canopy
    cx_, cz_ = place(11, 11, 2, at(-0.3))
    ccx, ccz = cx_ + 5, cz_ + 5
    for dz in range(-5, 6):
        for dx in range(-5, 6):
            r = np.hypot(dx, dz)
            if r <= 5.4:
                put(ccx + dx, g0 + 1, ccz + dz, "smooth_quartz_slab", type="bottom")
                put(ccx + dx, g0 + 6 + (r < 3.5) + (r < 1.5), ccz + dz,
                    "red_wool" if (int(np.degrees(np.arctan2(dz, dx)) // 30)) % 2 else "white_wool")
                if 3.5 < r <= 4.5 and (dx + dz) % 3 == 0:
                    for y in range(g0 + 2, g0 + 6):
                        put(ccx + dx, y, ccz + dz, "end_rod", facing="up")      # brass poles
                    put(ccx + dx, g0 + 3, ccz + dz, colours[(dx * 3 + dz) % len(colours)] + "_concrete")
    for y in range(g0 + 2, g0 + 9):
        put(ccx, y, ccz, "gold_block")
    # market chalets: spruce huts with a serving hatch, snow on the roof, a lantern
    # a helter-skelter: a striped tower with a slide spiralling down it
    hsx, hsz = place(7, 7, 2, at(-0.15, 18))
    tx, tz = hsx + 3, hsz + 3
    tg = int(ground[tz, tx])
    for y in range(tg + 1, tg + 15):
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                put(tx + dx, y, tz + dz, "red_concrete" if (y // 2 + dx + dz) % 2 else "yellow_concrete")
    for k in range(56):                                           # the slide: slabs round the tower, 1 down per 4
        t = k * np.pi / 8
        put(round(tx + 2.4 * np.cos(t)), tg + 14 - k // 4, round(tz + 2.4 * np.sin(t)), "yellow_terracotta")
    for dz in range(-2, 3):
        for dx in range(-2, 3):
            put(tx + dx, tg + 15 + (abs(dx) < 2 and abs(dz) < 2), tz + dz, "gold_block" if abs(dx) == 2 or abs(dz) == 2 else "red_wool")
    put(tx, tg + 17, tz, "red_wool")
    put(tx, tg + 18, tz, "white_banner", rotation=0)
    chalets = 0
    lane = [(f, side * 9) for f in np.linspace(-0.42, 0.42, 16) for side in (-1, 1)]   # an avenue of chalets
    for k in range(32):
        spot = place(4, 3, 1, at(*lane[k]))
        if spot is None:
            break
        x, z = spot
        g0 = int(ground[z:z + 3, x:x + 4].max())                 # each chalet on its own patch of ground
        for dz in range(3):
            for dx in range(4):
                edge = dx in (0, 3) or dz in (0, 2)
                for y in (g0 + 1, g0 + 2):
                    if edge:
                        hatch = dz == 2 and dx in (1, 2) and y == g0 + 2
                        put(x + dx, y, z + dz, "air" if hatch else "spruce_planks")
                put(x + dx, g0 + 3, z + dz, "spruce_slab", type="bottom")
                put(x + dx, g0 + 4, z + dz, "snow", layers=2)
        put(x + 1, g0 + 1, z + 2, "spruce_slab", type="top")     # counter
        put(x + 2, g0 + 1, z + 2, "spruce_slab", type="top")
        for dx in range(4):                                       # fairy lights along the front eave
            put(x + dx, g0 + 2, z + 3, "end_rod", facing="south") if dx in (0, 3) else None
        put(x + 1, g0 + 3, z + 3, "lantern", hanging="false")
        chalets += 1
    # the Coaster: a yellow track on posts in an oval with a dip, little cars on it
    spot = place(26, 12, 2, at(0.2, -20))
    if spot:
        x0_, z0_ = spot
        cxo, czo = x0_ + 13, z0_ + 6
        for k in range(160):
            t = 2 * np.pi * k / 160
            X, Z = round(cxo + 12 * np.cos(t)), round(czo + 5 * np.sin(t))
            h = int(ground[Z, X]) + 3 + round(1.5 * np.sin(2 * t))
            put(X, h, Z, "yellow_concrete")
            if k % 8 == 0:
                for y in range(int(ground[Z, X]) + 1, h):
                    put(X, y, Z, "yellow_terracotta" if y % 2 else "white_concrete")
        for k in (0, 1, 2):
            t = 2 * np.pi * (k + 40) / 160
            X, Z = round(cxo + 12 * np.cos(t)), round(czo + 5 * np.sin(t))
            put(X, int(ground[Z, X]) + 4 + round(1.5 * np.sin(2 * t)), Z, "red_concrete")
        put(x0_, int(ground[z0_, x0_]) + 5, z0_ - 1, "yellow_wall_banner", facing="north")
    # the jungle funhouse: three storeys of balconies, lit arches, a blue slide spiralling down the side
    spot = place(12, 7, 2, at(-0.05, 22))
    if spot:
        x0_, z0_ = spot
        fg = int(ground[z0_:z0_ + 7, x0_:x0_ + 12].max())
        for dz in range(7):
            for dx in range(9):
                for y in range(fg + 1, fg + 12):
                    front = dz == 6
                    if dx in (0, 8) or dz in (0, 6) or (y - fg) % 4 == 0:
                        blk = "lime_terracotta" if not front else (
                            "yellow_concrete" if (y - fg) % 4 == 0 else "glowstone" if dx % 2 else "green_concrete")
                        put(x0_ + dx, y, z0_ + dz, blk)
                put(x0_ + dx, fg + 12, z0_ + dz, "orange_terracotta")
            for dx in range(9):
                for k in (1, 2, 3):                               # yellow balcony rails
                    put(x0_ + dx, fg + 4 * k - 3 + 1, z0_ + 7, "yellow_stained_glass_pane") if k > 1 else None
        for k in range(36):                                       # blue spiral slide down the east side
            t = k * np.pi / 6
            put(round(x0_ + 10 + 1.6 * np.cos(t)), fg + 11 - k * 10 // 36, round(z0_ + 3 + 1.6 * np.sin(t)),
                "light_blue_concrete")
        put(x0_ + 4, fg + 13, z0_ + 6, "lime_concrete")
        put(x0_ + 4, fg + 13, z0_ + 7, "spruce_wall_sign", facing="south")
        ents.append((x0_ + 4, fg + 13, z0_ + 7, ["", "JUNGLE", "WORLD", ""]))
    # prize stalls under red-and-yellow striped tents, and the round Catch-a-Fish stall
    for k in range(4):
        spot = place(5, 5, 1, at(-0.25 + 0.18 * k, -16 if k % 2 else 16))
        if spot is None:
            break
        x0_, z0_ = spot
        sg = int(ground[z0_ + 2, x0_ + 2])
        for dz in range(5):
            for dx in range(5):
                if dx in (0, 4) and dz in (0, 4):
                    for y in range(sg + 1, sg + 4):
                        put(x0_ + dx, y, z0_ + dz, "white_concrete")
                put(x0_ + dx, sg + 4 + (0 < dx < 4 and 0 < dz < 4) + (dx == 2 and dz == 2), z0_ + dz,
                    "red_wool" if dx % 2 else "yellow_wool")
                if dz in (1, 3) and 0 < dx < 4:
                    put(x0_ + dx, sg + 1, z0_ + dz, "spruce_slab", type="top")    # counters
                if dz == 2 and 0 < dx < 4:
                    put(x0_ + dx, sg + 1, z0_ + dz, colours[(dx + k) % len(colours)] + "_wool")   # prizes
    spot = place(7, 7, 1, at(-0.38, 10))
    if spot:
        cfx, cfz = spot[0] + 3, spot[1] + 3
        fg = int(ground[cfz, cfx])
        for dz in range(-3, 4):
            for dx in range(-3, 4):
                r = np.hypot(dx, dz)
                if r <= 3.4:
                    put(cfx + dx, fg + 1, cfz + dz, "light_blue_concrete" if r > 2.4 else "water", **({} if r > 2.4 else {"level": 0}))
                    put(cfx + dx, fg + 5 + (r < 2), cfz + dz, "yellow_wool" if (dx + dz) % 2 else "white_wool")
                    if 2.4 < r <= 3.4 and (dx * dz) % 3 == 0 and abs(dx) + abs(dz) > 2:
                        for y in range(fg + 2, fg + 5):
                            put(cfx + dx, y, cfz + dz, "end_rod", facing="up")
        put(cfx, fg + 2, cfz, "yellow_concrete")                 # a duck
        put(cfx + 1, fg + 2, cfz, "lily_pad")
    # the Apres Bar: a raised wooden deck behind a picket fence, with a lit roof and tables
    spot = place(9, 7, 1, at(0.42, 0))
    if spot:
        x0_, z0_ = spot
        bg = int(ground[z0_:z0_ + 7, x0_:x0_ + 9].max())
        for dz in range(7):
            for dx in range(9):
                put(x0_ + dx, bg + 1, z0_ + dz, "spruce_slab", type="bottom")
                edge = dx in (0, 8) or dz in (0, 6)
                if edge and not (dz == 6 and dx in (4,)):
                    put(x0_ + dx, bg + 2, z0_ + dz, "spruce_fence")
                if 1 < dx < 7 and 1 < dz < 5:
                    put(x0_ + dx, bg + 6, z0_ + dz, "spruce_planks")
                if dx in (2, 6) and dz in (2, 4):
                    for y in range(bg + 2, bg + 6):
                        put(x0_ + dx, y, z0_ + dz, "spruce_log", axis="y")
        for dx in range(2, 7):
            put(x0_ + dx, bg + 5, z0_ + 5, "end_rod", facing="south")
        for tx_ in (3, 5):
            put(x0_ + tx_, bg + 2, z0_ + 3, "spruce_fence")
            put(x0_ + tx_, bg + 3, z0_ + 3, "spruce_pressure_plate")
        put(x0_ + 4, bg + 6, z0_ + 6, "orange_concrete")
        put(x0_ + 4, bg + 6, z0_ + 7, "spruce_wall_sign", facing="south")
        ents.append((x0_ + 4, bg + 6, z0_ + 7, ["", "Apres Bar", "", ""]))
    # Christmas trees with lights and a star
    trees = 0
    for k in range(10):
        spot = place(5, 5, 1, at(rng.uniform(-0.45, 0.45), rng.uniform(-20, 20)))
        if spot is None:
            break
        x, z = spot[0] + 2, spot[1] + 2
        g0 = int(ground[z, x])
        for y in range(g0 + 1, g0 + 11):
            put(x, y, z, "spruce_log", axis="y")
        for y in range(g0 + 3, g0 + 11):
            r = (g0 + 11 - y) / 3.5
            for dz in range(-2, 3):
                for dx in range(-2, 3):
                    if (dx or dz) and np.hypot(dx, dz) <= r + 0.3:
                        lit = rng.random() < 0.15
                        put(x + dx, y, z + dz, ("glowstone" if rng.random() < 0.5 else "sea_lantern") if lit else
                            "spruce_leaves", **({} if lit else {"persistent": "true"}))
        put(x, g0 + 11, z, "spruce_leaves", persistent="true")
        put(x, g0 + 12, z, "gold_block")
        trees += 1
    # the fair fills only part of the car park (the rest stays parking): a fenced zone round the attractions,
    # cleared of parked cars, snow underfoot, and festoon lights on posts round its edge
    from scipy import ndimage
    zone = ndimage.binary_dilation(used, iterations=5) & site
    zone = ndimage.binary_fill_holes(ndimage.binary_closing(zone, iterations=6)) & site
    zs, xs = np.nonzero(zone)
    rel_ = np.stack([xs, zs], 1) - mid
    avenue = np.abs(rel_ @ minor) < 2.5                           # red carpet down the middle of the fair
    road_s = np.isin(G["surface"], (3, 4, 5))
    for z, x, av in zip(zs, xs, avenue):
        g = int(ground[z, x])
        if (int(x), g + 1, int(z)) in blocks:                    # an attraction stands here
            continue
        if road_s[z, x] and any(road_s[z + dz, x + dx] and ground[z + dz, x + dx] == g + 1
                                for dz, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            continue                                              # a road ramp slab stays (snow can't sit on it)
        put(x, g + 1, z, "red_carpet" if av else "snow", **({} if av else {"layers": 1}))
        blocks.setdefault((int(x), g + 2, int(z)), P("air"))     # car roofs from the car-park stamp
    for f in np.linspace(-0.4, 0.4, 9):                           # candy canes along the avenue
        for side in (-3.5, 3.5):
            X, Z = (int(round(v)) for v in at(f, side))
            if 0 <= Z < Hh and 0 <= X < Ww and zone[Z, X] and not used[Z, X]:
                g = int(ground[Z, X])
                for y in range(g + 1, g + 5):
                    put(X, y, Z, "red_concrete" if y % 2 else "white_concrete")
                hx_, hz_ = (int(round(v)) for v in at(f, side) + minor * np.sign(side))
                put(hx_, g + 5, hz_, "red_concrete")
                put(X, g + 5, Z, "white_concrete")
    for z, x in zip(*np.nonzero(zone)):                           # hidden lights so the fair glows at night
        if x % 6 == 0 and z % 6 == 0:
            blocks.setdefault((int(x), int(ground[z, x]) + 3, int(z)), P("light", level=14))
    rim = zone & ~ndimage.binary_erosion(zone)
    for i, (z, x) in enumerate(np.argwhere(rim)):
        if i % 6 == 0:
            g = int(ground[z, x])
            for y in (g + 1, g + 2, g + 3):
                put(x, y, z, "spruce_fence")
            put(x, g + 4, z, "lantern", hanging="false")
    # entrance arch on the side nearest Caversham Bridge road (the site's west corner)
    zs, xs = np.nonzero(zone)
    ez, ex = zs[np.argmin(xs)], xs.min() + 1
    g = int(ground[ez, ex])
    for dz in (-4, 4):                                            # posts: grey panels with a nutcracker on each
        for y in range(g + 1, g + 7):
            put(ex, y, ez + dz, "light_gray_concrete")
        put(ex - 1, g + 1, ez + dz, "white_concrete")             # nutcracker: white boots,
        put(ex - 1, g + 2, ez + dz, "blue_concrete")              # blue trousers,
        put(ex - 1, g + 3, ez + dz, "red_concrete")               # red tunic,
        put(ex - 1, g + 4, ez + dz, "white_terracotta")           # face,
        put(ex - 1, g + 5, ez + dz, "black_concrete")             # tall black hat
    for dz in range(-4, 5):                                       # the top beam, gold-edged
        put(ex, g + 7, ez + dz, "light_gray_concrete")
        put(ex, g + 8, ez + dz, "gold_block" if abs(dz) == 4 else "light_gray_concrete")
    for dz in range(-2, 3):                                       # the red oval sign over the middle
        for y in range(g + 7, g + 10 + (abs(dz) < 2)):
            put(ex - 1, y, ez + dz, "red_concrete")
    put(ex - 1, g + 11, ez, "sea_lantern")                        # the floodlight on top
    put(ex - 2, g + 8, ez, "spruce_wall_sign", facing="west")
    ents.append((ex - 2, g + 8, ez, ["WINTER", "WONDERLAND", "Reading", "7 Nov - 3 Jan"]))
    import lock
    for x, y, z, lines in ents:
        x, y, z = int(x), int(y), int(z)
        G["block_entities"].setdefault((x // 16, z // 16), []).append(lock.sign_entity(x, y, z, lines))
    print(f"winter wonderland: wheel at {hx},{hz}, rink at {rx},{rz}, entrance at {ex},{g},{ez}, {chalets} chalets, {trees} trees")
    return block_stamp(blocks)


# ---- thank-you signs at the two organisations whose data built the world -----------------------------------

DATA_SIGNS = {"w136162171": ["Environment Agency", "Kings Meadow House", "thanks for the", "LiDAR!"],
              "w77508260": ["Thames Water", "Clearwater Court", "thanks for", "the river!"]}


def data_signs(G, P):
    """A signpost outside each building, on the open ground nearest its road."""
    import lock
    from scipy import ndimage
    B = json.load(open("build/buildings.json"))
    idx = {b["id"]: i for i, b in enumerate(B) if b}
    blocks = {}
    for oid, lines in DATA_SIGNS.items():
        if oid not in idx:
            continue
        inside = G["building"] == idx[oid]
        zz, xx = np.nonzero(inside)
        z0, z1, x0, x1 = zz.min() - 25, zz.max() + 25, xx.min() - 25, xx.max() + 25
        sub = np.s_[z0:z1, x0:x1]
        road = np.isin(G["surface"][sub], (3, 4))
        d_b = ndimage.distance_transform_edt(~inside[sub])
        d_r = ndimage.distance_transform_edt(~road)
        ok = (d_b > 2) & (d_b < 4) & (G["building"][sub] == 0) & (G["water"][sub] == -999) & ~road
        if not ok.any():
            continue
        z, x = np.unravel_index(np.argmin(np.where(ok, d_r, 1e9)), d_r.shape)
        X, Z = int(x + x0), int(z + z0)
        # face the sign toward the road: the direction of the nearest road cell, as a 16-step rotation
        rz, rx = np.unravel_index(np.argmin(np.where(road, np.hypot(np.arange(road.shape[0])[:, None] - z,
                                                                       np.arange(road.shape[1])[None] - x), 1e9)),
                                  road.shape)
        rot = int(round(np.degrees(np.arctan2(-(rx - x), rz - z)) / 22.5)) % 16   # 0 = facing south (+z)
        g = int(G["ground"][Z, X])
        blocks[(X, g + 1, Z)] = P("oak_sign", rotation=rot)
        G["block_entities"].setdefault((X // 16, Z // 16), []).append(lock.sign_entity(X, g + 1, Z, lines))
        print(f"data sign: {lines[0]} at {X},{g + 1},{Z}")
    return block_stamp(blocks)


# ---- rowing boats out on the open water, ready to ride --------------------------------------------------

def river_boats(G, n=40):
    """Free-floating boats (ordinary Minecraft boats, so they work in Java and Bedrock) dotted along the Thames
    and on the lakes, away from the banks and at least 40 m apart."""
    import lock
    from scipy import ndimage
    w = G["water"]
    open_water = (w > -999) & G["mask"] & (ndimage.distance_transform_edt(w > -999) >= 6)
    open_water &= ~ndimage.binary_dilation(G["br_deck"] > -999, iterations=8)   # not under bridges
    zs, xs = np.nonzero(open_water)
    rng = np.random.default_rng(77)
    placed = []
    for i in rng.permutation(len(zs)):
        x, z = int(xs[i]), int(zs[i])
        if any((x - a) ** 2 + (z - b) ** 2 < 40 ** 2 for a, b in placed):
            continue
        b = lock.boat(x + 0.5, int(w[z, x]) + 0.9, z + 0.5, rot=float(rng.uniform(0, 360)))
        b["Type"] = ["oak", "spruce", "birch", "dark_oak", "mangrove"][len(placed) % 5]
        lock.add_entity(G, b)
        placed.append((x, z))
        if len(placed) >= n:
            break
    print(f"river boats: {len(placed)} free-floating")


# ---- moored narrowboats and Whittington's Tea Barge, block-built so you can walk aboard ------------------

NARROWBOAT_COLOURS = [("green_concrete", "red_concrete"), ("red_terracotta", "yellow_terracotta"),
                      ("blue_terracotta", "white_concrete"), ("cyan_terracotta", "black_concrete"),
                      ("red_concrete", "green_concrete"), ("light_blue_terracotta", "white_concrete")]
TEA_BARGE_X = (3880, 3940)   # Hills Meadow's bank (north bank, upstream of the weir), where Whittington's moors


def find_moorings(G, L, Wd, n, x_range=None, spacing=35, rng=None, bank_side=None, z_range=None):
    """Straight stretches of Thames bank a boat L long x Wd wide fits against, squared to the grid:
    [(x, z, ux, uz, vx, vz)], origin at the stern on the bank side, u along the boat, v away from the bank."""
    w = G["water"]
    river = (w == 35) | (w == 36)
    land = G["mask"] & (w == -999)
    clear = ~np.zeros_like(river)
    if "br_deck" in G:
        from scipy import ndimage
        clear = ~ndimage.binary_dilation(G["br_deck"] > -999, iterations=10)
    import lock
    lx0, lx1, lz0, lz1 = lock.SITE
    Hh, Ww = river.shape
    zs, xs = np.nonzero(river & np.roll(land, 1, 0) | river & np.roll(land, -1, 0) | river & np.roll(land, 1, 1) |
                        river & np.roll(land, -1, 1))
    order = (rng or np.random.default_rng(5)).permutation(len(zs))
    out = []
    for i in order:
        x, z = int(xs[i]), int(zs[i])
        if x_range and not (x_range[0] <= x <= x_range[1]):
            continue
        if z_range and not (z_range[0] <= z <= z_range[1]):
            continue
        if lx0 - 30 <= x <= lx1 + 30 and lz0 - 30 <= z <= lz1 + 30:
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < spacing ** 2 for a, b, *_ in out):
            continue
        for (ux, uz) in ((1, 0), (0, 1)):
            for side in (1, -1):
                vx, vz = uz * side, ux * side                    # away from the bank
                if bank_side and (vx, vz) != bank_side:
                    continue
                cells = [(x + ux * a + vx * b, z + uz * a + vz * b) for a in range(L) for b in range(Wd)]
                bank = [(x + ux * a - vx, z + uz * a - vz) for a in range(L)]
                if not all(0 <= cz < Hh and 0 <= cx < Ww and river[cz, cx] and clear[cz, cx] for cx, cz in cells):
                    continue
                if sum(0 <= cz < Hh and 0 <= cx < Ww and land[cz, cx] for cx, cz in bank) < 0.7 * L:
                    continue
                if len({int(w[cz, cx]) for cx, cz in cells}) != 1:
                    continue
                out.append((x, z, ux, uz, vx, vz))
                break
            else:
                continue
            break
        if len(out) >= n:
            break
    return out


def hull(P, blocks, G, site, L, Wd, hull_c, cabin_c, trim_c, cabin=(3, 3), side_door=None):
    """A barge at its mooring: hull floor at the water line, gunwales, a cabin with windows and a stern door,
    a pointed bow, a tiller on the stern deck. Returns (wl, cell(i, j) -> (x, z))."""
    x, z, ux, uz, vx, vz = site
    wl = int(G["water"][z, x])

    def cell(i, j):
        return x + ux * i + vx * j, z + uz * i + vz * j
    c0, c1 = cabin[0], L - cabin[1]
    for i in range(L):
        for j in range(Wd):
            X, Z = cell(i, j)
            if i == L - 1 and j in (0, Wd - 1):
                continue                                          # pointed bow
            edge = j in (0, Wd - 1) or i in (0, L - 1) or (i == L - 2 and j in (1, Wd - 2) and Wd > 3)
            blocks[(X, wl, Z)] = P(hull_c) if edge else P("spruce_planks")   # floorboards inside
            blocks[(X, wl - 1, Z)] = P("black_concrete")          # below the water line
            in_cabin = c0 <= i < c1
            if in_cabin:
                wall = edge or i in (c0, c1 - 1)
                for y in (wl + 1, wl + 2):
                    if wall:
                        door = (i == c0 and j == Wd // 2) or (side_door is not None and j == 0 and
                                                              i in (side_door, side_door + 1))
                        win = y == wl + 2 and (i - c0) % 3 == 1
                        blocks[(X, y, Z)] = P("air") if door else (
                            P("glass_pane", north="true", south="true", east="true", west="true") if win else P(cabin_c))
                    else:
                        blocks[(X, y, Z)] = P("air")
                blocks[(X, wl + 3, Z)] = P(trim_c) if edge else P("smooth_stone_slab", type="bottom")
            else:
                for y in (wl + 1, wl + 2):
                    blocks[(X, y, Z)] = P("air")
                if edge:
                    blocks[(X, wl + 1, Z)] = P(hull_c + "") if hull_c.endswith("concrete") else P(hull_c)
    sx, sz = cell(0, Wd // 2)
    blocks[(sx, wl + 1, sz)] = P("spruce_fence")                  # the tiller
    blocks[(sx, wl + 2, sz)] = P("spruce_fence")
    return wl, cell


def barges(G, P):
    rng = np.random.default_rng(31)
    blocks = {}
    # Whittington's Tea Barge (Hills Meadow): a 20 x 5 wide-beam, dark green hull, cream cabin, tables inside
    # Whittington's lies alongside Hills Meadow's bank (which runs on a slant there): moored at the straightest
    # 20 m of it, with a wooden pontoon deck over the water left between the barge and the bank
    L_tea = 20
    xa, xb = TEA_BARGE_X
    w = G["water"]

    def bank_z(X):
        Z = 4140
        while Z > 4100 and w[Z, X] > -999:
            Z -= 1
        return Z                                                  # last land row

    best = None
    for xs_ in range(xa, xb - L_tea):
        zb = [bank_z(X) for X in range(xs_, xs_ + L_tea)]
        z0 = max(zb) + 1
        gap = sum(z0 - 1 - b_ for b_ in zb)
        if best is None or gap < best[0]:
            best = (gap, xs_, z0, zb)
    _, x0_, z0_, zb = best
    tea = (x0_, z0_, 1, 0, 0, 1)                                  # stern at (x, z), along +x, away from the bank +z
    wl_ = int(w[z0_ + 2, x0_ + 5])
    for i, b_ in enumerate(zb):
        for Z in range(b_ + 1, z0_):
            blocks[(x0_ + i, wl_, Z)] = P("spruce_planks")       # the pontoon
            if Z == b_ + 1 and i % 4 == 0:
                blocks[(x0_ + i, wl_ - 1, Z)] = P("spruce_log", axis="y")
    if True:
        wl, cell = hull(P, blocks, G, tea, L_tea, 5, "dark_prismarine", "birch_planks", "dark_prismarine",
                        cabin=(3, 2), side_door=8)
        for i in range(3, L_tea - 2):                             # dark green roof, blue curtains by the windows
            for j in range(5):
                X, Z = cell(i, j)
                blocks[(X, wl + 3, Z)] = P("dark_prismarine")    # bottle green, as in the photos
            if (i - 3) % 3 == 1:
                for j in (1, 3):
                    X, Z = cell(i + 1, j)
                    blocks.setdefault((X, wl + 2, Z), P("blue_wool"))
        # white plastic tables and chairs on the bank, and the A-board
        for k, i in enumerate((2, 13, 17)):                       # on the pontoon or the bank beside the barge
            tX, tZ = cell(i, -2)
            if 0 <= tZ < G["mask"].shape[0]:
                g = wl if G["water"][tZ, tX] > -999 else int(G["ground"][tZ, tX])
                blocks[(tX, g + 1, tZ)] = P("birch_fence")
                blocks[(tX, g + 2, tZ)] = P("white_carpet")
                for d in (-1, 1):
                    cX, cZ = cell(i + d, -3)
                    cg = wl if G["water"][cZ, cX] > -999 else int(G["ground"][cZ, cX])
                    blocks[(cX, cg + 1, cZ)] = P(
                        "quartz_stairs", facing={(1, 0): "east", (-1, 0): "west", (0, 1): "south",
                                                 (0, -1): "north"}[(tea[2] * d, tea[3] * d)], half="bottom",
                        shape="straight")
        for i in range(5, 15, 3):                                 # tea tables with a chair either end
            X, Z = cell(i, 2)
            blocks[(X, wl + 1, Z)] = P("spruce_fence")
            blocks[(X, wl + 2, Z)] = P("white_carpet")
            for di, face in ((-1, None), (1, None)):
                cX, cZ = cell(i + di, 2)
                blocks[(cX, wl + 1, cZ)] = P("oak_stairs", facing={(1, 0): "east", (-1, 0): "west", (0, 1): "south",
                                                                     (0, -1): "north"}[(tea[2] * di, tea[3] * di)],
                                             half="bottom", shape="straight")
        for j in (1, 2, 3):                                       # the counter with cakes, at the bow end
            X, Z = cell(16, j)
            blocks[(X, wl + 1, Z)] = P("spruce_planks")
            blocks[(X, wl + 2, Z)] = P("cake", bites=0)
        for i in (6, 12):
            X, Z = cell(i, 2)
            blocks[(X, wl + 2, Z)] = blocks.get((X, wl + 2, Z), P("white_carpet"))
            lX, lZ = cell(i + 1, 1)
            blocks[(lX, wl + 2, lZ)] = P("lantern", hanging="true") if False else P("light", level=13)
        # a black rubbing strake round the hull at the water line, and dark window frames (spruce trapdoor shutters)
        for i in range(L_tea - 1):
            for j in (-1, 5):
                X, Z = cell(i, j)
                if G["water"][Z, X] > -999 and (X, wl, Z) not in blocks:
                    blocks[(X, wl, Z)] = P("dark_oak_slab", type="bottom")
        # gangplank from the bank to the side door
        for k in (1, 2):
            gX, gZ = cell(8, -k)
            gX2, gZ2 = cell(9, -k)
            for (a_, b_) in ((gX, gZ), (gX2, gZ2)):
                blocks[(a_, max(wl, int(G["ground"][b_, a_])) , b_)] = P("spruce_slab", type="top")
        sX, sZ = cell(12, -1)
        g = int(G["ground"][sZ, sX])
        blocks[(sX, max(g, wl) + 1, sZ)] = P("oak_sign", rotation={(0, 1): 0, (0, -1): 8, (1, 0): 12, (-1, 0): 4}[(-tea[4], -tea[5])])
        import lock
        G["block_entities"].setdefault((sX // 16, sZ // 16), []).append(
            lock.sign_entity(int(sX), int(max(g, wl) + 1), int(sZ), ["Whittington's", "Tea Barge", "afternoon tea", "come aboard"]))
        print(f"tea barge at {tea[0]},{tea[1]}")
    # narrowboats moored along the Thames
    boats = find_moorings(G, 17, 3, 25, rng=rng, spacing=45)
    boats = [b for b in boats if not tea or (b[0] - tea[0]) ** 2 + (b[1] - tea[1]) ** 2 > 40 ** 2]
    for k, site in enumerate(boats):
        cab, trim = NARROWBOAT_COLOURS[k % len(NARROWBOAT_COLOURS)]
        wl, cell = hull(P, blocks, G, site, 17, 3, "black_concrete", cab, trim, cabin=(3, 3))
        for i in (5, 9, 12):                                      # clutter on the roof: pots, a bike, logs
            X, Z = cell(i, 1)
            blocks[(X, wl + 4, Z)] = P(["flower_pot", "potted_red_tulip", "oak_log"][(i + k) % 3],
                                       **({"axis": "x"} if (i + k) % 3 == 2 else {}))
        X, Z = cell(7, 1)
        blocks[(X, wl + 1, Z)] = P("red_bed", facing="north", part="foot", occupied="false") if False else P("barrel", facing="up", open="false")
    print(f"barges: {len(boats)} narrowboats, tea barge {'yes' if tea else 'no'}")
    return block_stamp(blocks)


# ---- small helpers shared by the Christmas extras ----------------------------------------------------------

def area_mask(G, osm_id, turn=None):
    """The OSM area's cells; turn=(angle, centre) turns its outline first (as layers.square_houses does)."""
    from PIL import Image, ImageDraw
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    a = next(a for a in osm["areas"] if a["id"] == osm_id)
    ring = np.array(a["rings"][0], float)
    if turn:
        th, c = turn
        R = np.array([[np.cos(-th), -np.sin(-th)], [np.sin(-th), np.cos(-th)]])
        ring = (ring - c) @ R.T + c
    img = Image.new("L", (Ww, Hh), 0)
    ImageDraw.Draw(img).polygon([xz(*p) for p in ring], fill=1)
    return np.asarray(img).astype(bool) & G["mask"]


def ring_turn(osm_id):
    """The quarter-turn angle and centre layers.square_houses uses to square this building's outline."""
    osm = json.load(open("build/osm.json"))
    r = np.array(next(a for a in osm["areas"] if a["id"] == osm_id)["rings"][0], float)
    seg = np.diff(r, axis=0)
    L = np.hypot(seg[:, 0], seg[:, 1])
    ang = np.arctan2(seg[:, 1], seg[:, 0]) * 4
    return np.arctan2((L * np.sin(ang)).sum(), (L * np.cos(ang)).sum()) / 4, r.mean(0)


def open_spot(G, inside, w, d, target=None):
    """The w x d box of open ground (grass or paving, no building or water) inside `inside` nearest target."""
    ok = inside & (G["building"] == 0) & (G["water"] == -999) & np.isin(G["surface"], (1, 9, 13, 15))
    zs, xs = np.nonzero(inside)
    if not len(zs):
        return None
    tx, tz = target if target is not None else (xs.mean(), zs.mean())
    z0, z1, x0, x1 = zs.min(), zs.max() + 1, xs.min(), xs.max() + 1
    c = np.pad(ok[z0:z1, x0:x1].astype(np.int32), ((1, 0), (1, 0))).cumsum(0).cumsum(1)   # summed-area table
    full = (c[d:, w:] - c[:-d, w:] - c[d:, :-w] + c[:-d, :-w]) == w * d
    if not full.size or not full.any():
        return None
    bz, bx = np.nonzero(full)
    k = np.argmin((bx + x0 + w / 2 - tx) ** 2 + (bz + z0 + d / 2 - tz) ** 2)
    return int(bx[k] + x0), int(bz[k] + z0)


def sign_post(G, P, blocks, x, y, z, rot, lines):
    import lock
    blocks[(int(x), int(y), int(z))] = P("oak_sign", rotation=rot)
    G["block_entities"].setdefault((int(x) // 16, int(z) // 16), []).append(lock.sign_entity(int(x), int(y), int(z), lines))


def xmas_tree(P, blocks, x, g, z, h=6, rng=None):
    rng = rng or np.random.default_rng(1)
    for y in range(g + 1, g + h):
        blocks[(x, y, z)] = P("spruce_log", axis="y")
    for y in range(g + 2, g + h):
        r = (g + h - y) / 2.5
        for dz in range(-2, 3):
            for dx in range(-2, 3):
                if (dx or dz) and np.hypot(dx, dz) <= r + 0.3:
                    lit = rng.random() < 0.18
                    blocks[(x + dx, y, z + dz)] = (P(["glowstone", "sea_lantern", "redstone_block"][rng.integers(2)]) if lit
                                                   else P("spruce_leaves", persistent="true"))
    blocks[(x, g + h, z)] = P("spruce_leaves", persistent="true")
    blocks[(x, g + h + 1, z)] = P("gold_block")


# ---- the pop-up cinema at Caversham Court Gardens, lit at night -----------------------------------------

# ---- The Heights Primary School grounds (the kids' school: a showcase) ---------------------------

HEIGHTS = "w1314689827"           # the school grounds; the building is the w1062444336 landmark
HEIGHTS_PITCH = "w1314689826"     # its multi-use games area (artificial turf)
HEIGHTS_GATE = (1828, 2379)       # on the east fence, where the plaza from the car park zebra meets it
HEIGHTS_NORTH = 2375              # the fence's north side: the staff car park lies outside it


def heights_school(G, P):
    """The school site, from the aerial photo. A weldmesh fence round the grounds with a brick-pillared gate and
    a name sign on the plaza; a tarmac playground round the building with hopscotch, a four-square court and a
    painted snake; the fenced games court in green with white lines; a white canopy on the south side; a green
    roof with solar panels; the forecourt's marked parking bays, parked cars and zebra; lamp posts and lights."""
    import roads
    from scipy import ndimage
    from houses import connect
    blocks = {}
    gr = G["ground"]
    turn = ring_turn("w1062444336")                               # the building is squared: square its grounds too
    inside = area_mask(G, HEIGHTS, turn)
    inside[:HEIGHTS_NORTH] = False
    inside[:, HEIGHTS_GATE[0] + 1:] = False
    pitch = area_mask(G, HEIGHTS_PITCH, turn) & inside
    bld = inside & (G["building"] > 0)
    walk = np.isin(G["surface"], (3, 4, 5, 6, 9))

    def g(x, z):
        return int(gr[z, x])
    # boundary fence, 2 high, with gaps where paths cross and a 3-wide gate (on the boundary nearest OSM's gate)
    edge = inside & ~ndimage.binary_erosion(inside) & ~bld
    ez, ex = np.nonzero(edge)
    j = np.argmin((ex - HEIGHTS_GATE[0]) ** 2 + (ez - HEIGHTS_GATE[1]) ** 2)
    gx, gz = int(ex[j]), int(ez[j])
    fence = set()
    for z, x in zip(*np.nonzero(edge)):
        if walk[z, x] or (abs(x - gx) <= 2 and abs(z - gz) <= 2):
            continue
        for y in (g(x, z) + 1, g(x, z) + 2):
            fence.add((int(x), y, int(z)))
    blocks.update(connect(fence, "iron_bars", P, wall=False))
    # the gate: brick pillars with lanterns, the name on a sign facing the path
    near = (np.abs(ex - gx) <= 4) & (np.abs(ez - gz) <= 4)
    along_x = np.ptp(ex[near]) > np.ptp(ez[near])                     # an east-west fence: pillars along x
    for k in (-2, 2):
        px_, pz_ = (gx + k, gz) if along_x else (gx, gz + k)
        for y in range(g(px_, pz_) + 1, g(px_, pz_) + 4):
            blocks[(px_, y, pz_)] = P("bricks")
        blocks[(px_, g(px_, pz_) + 4, pz_)] = P("lantern", hanging="false")
    sx_, sz_ = (gx + 3, gz + 2) if along_x else (gx + 1, gz + 3)     # outside the gate, beside the path
    sign_post(G, P, blocks, sx_, g(sx_, sz_) + 1, sz_, 12,
              ["The Heights", "Primary School", "", "Welcome!"])
    # tarmac playground: open ground within 9 m of the building, inside the fence
    dist = ndimage.distance_transform_edt(~bld)
    yard = inside & ~bld & ~pitch & (dist <= 9) & ~ndimage.binary_dilation(edge) & (G["water"] == -999)
    for z, x in zip(*np.nonzero(yard)):
        blocks[(int(x), g(x, z), int(z))] = P("gray_concrete")
    G["surface"][yard | pitch] = 9                                    # (no grass tufts or flowers on them)
    tx0, tx1, tz0, tz1 = roads.HEIGHTS_TENNIS
    G["surface"][tz0:tz1 + 1, tx0:tx1 + 1] = 9
    # markings on the yard: hopscotch, a four-square court and a snake, where they fit
    ok = yard & ~ndimage.binary_dilation(walk & ~yard)
    spot = open_spot(G, ok, 3, 10)
    if spot:
        x0, z0 = spot
        cols = ["white_concrete", "yellow_concrete", "white_concrete", "yellow_concrete", "white_concrete"]
        for k in range(5):                                            # 1-2-1-2-1... squares down the middle
            z = z0 + 2 * k
            row = [x0 + 1] if k % 2 == 0 else [x0, x0 + 2]
            for x in row:
                blocks[(x, g(x, z), z)] = P(cols[k])
    spot = open_spot(G, ok, 7, 7)
    if spot:
        x0, z0 = spot
        for d_ in range(7):
            for x, z in ((x0 + d_, z0), (x0 + d_, z0 + 6), (x0, z0 + d_), (x0 + 6, z0 + d_),
                         (x0 + 3, z0 + d_), (x0 + d_, z0 + 3)):
                blocks[(x, g(x, z), z)] = P("white_concrete")
    spot = open_spot(G, ok, 12, 3)
    if spot:
        x0, z0 = spot
        snake = ["red_concrete", "orange_concrete", "yellow_concrete", "lime_concrete", "light_blue_concrete",
                 "blue_concrete", "purple_concrete", "magenta_concrete"]
        for k in range(12):
            z = z0 + (0, 1, 2, 1)[k % 4]
            blocks[(x0 + k, g(x0 + k, z), z)] = P(snake[k % len(snake)])
    # games court: green surface, white lines round it and across the middle, a 3-high mesh fence
    pe = pitch & ~ndimage.binary_erosion(pitch)
    pin = ndimage.binary_erosion(pitch)
    line = pin & ~ndimage.binary_erosion(pin)
    zs, xs = np.nonzero(pitch)
    mid_z = int(zs.mean())
    for z, x in zip(*np.nonzero(pin)):
        blocks[(int(x), g(x, z), int(z))] = P("white_concrete" if line[z, x] or z == mid_z else "green_concrete")
    cz_, cx_ = np.nonzero(pe)
    near = np.argmin(dist[cz_, cx_])                                  # the court gate: nearest the school
    gate_c = (int(cx_[near]), int(cz_[near]))
    cfence = set()
    for z, x in zip(cz_, cx_):
        if abs(x - gate_c[0]) <= 1 and abs(z - gate_c[1]) <= 1:
            continue
        for y in range(g(x, z) + 1, g(x, z) + 4):
            cfence.add((int(x), y, int(z)))
    blocks.update(connect(cfence, "iron_bars", P, wall=False))
    # lamp posts round the yard every ~12 m, wall lights round the building, lit rooms inside
    yz, yx = np.nonzero(yard & (dist >= 7))
    lamps = []
    for z, x in zip(yz, yx):
        if all(abs(x - a) + abs(z - c) >= 12 for a, c in lamps):
            lamps.append((int(x), int(z)))
            for y in range(g(x, z) + 1, g(x, z) + 4):
                blocks[(int(x), y, int(z))] = P("polished_blackstone_wall", up="true", north="none",
                                                south="none", east="none", west="none")
            blocks[(int(x), g(x, z) + 4, int(z))] = P("lantern", hanging="false")
    ring = ~bld & ndimage.binary_dilation(bld) & inside
    for z, x in zip(*np.nonzero(ring)):
        if (x + z) % 6 == 0:
            blocks.setdefault((int(x), g(x, z) + 3, int(z)), P("light", level=13))
    core = ndimage.binary_erosion(bld, iterations=2)
    fl = int(np.median(gr[bld]))
    for z, x in zip(*np.nonzero(core)):
        if x % 5 == 0 and z % 5 == 0:
            blocks.setdefault((int(x), fl + 2, int(z)), P("light", level=14))
            blocks.setdefault((int(x), fl + 5, int(z)), P("light", level=14))
    # a primary school, not an office: coloured panels between the upper windows, a glazed entrance with a
    # canopy, and the name over the door
    hb = int(np.median(G["h_base"][bld]))
    bedge = bld & ~ndimage.binary_erosion(bld)
    colours = ["lime_concrete", "yellow_concrete", "light_blue_concrete", "orange_concrete"]
    for z, x in zip(*np.nonzero(bedge)):
        if (x + z) % 3 == 0 and ((x + z) // 3) % 2 == 0:
            for y in range(hb + 5, hb + 8):
                blocks[(int(x), y, int(z))] = P(colours[((x + z) // 6) % len(colours)])
    door = min((d_ for d_ in G.get("doorsteps", []) if bld[max(0, d_[2] - 1):d_[2] + 2, max(0, d_[0] - 1):d_[0] + 2].any()),
               key=lambda d_: abs(d_[0] - gx) + abs(d_[2] - gz), default=None)
    if door:
        ox, _, oz = door
        wx, wz = next((ox + a, oz + c) for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1)) if bld[oz + c, ox + a])
        dx, dz = ox - wx, oz - wz                                    # outwards
        lx, lz = dz, dx                                              # along the wall
        facing = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[(dx, dz)]
        rot = {"east": 12, "west": 4, "south": 0, "north": 8}[facing]
        for k in (-2, -1, 1, 2):                                     # glazing either side of the door
            for y in range(hb + 1, hb + 4):
                blocks[(wx + lx * k, y, wz + lz * k)] = P("light_blue_stained_glass")
        for k in range(-3, 4):                                       # canopy on the front, fascia above it
            for o in (1, 2):
                blocks[(wx + lx * k + dx * o, hb + 4, wz + lz * k + dz * o)] = P("smooth_stone_slab", type="top")
            blocks[(wx + lx * k, hb + 5, wz + lz * k)] = P("white_concrete")
        for k, word in zip((-1, 0, 1), ("THE HEIGHTS", "PRIMARY", "SCHOOL")):
            sx_, sz_ = wx + lx * k + dx, wz + lz * k + dz
            blocks[(sx_, hb + 5, sz_)] = P("oak_wall_sign", facing=facing)
            G["block_entities"].setdefault((sx_ // 16, sz_ // 16), []).append(
                __import__("lock").sign_entity(int(sx_), hb + 5, int(sz_), ["", word]))
        for k in (-4, 4):                                            # lamp posts either side of the entrance
            for y in (hb + 1, hb + 2):
                blocks[(wx + lx * k + dx, y, wz + lz * k + dz)] = P("polished_blackstone_wall", up="true",
                                                                    north="none", south="none", east="none", west="none")
            blocks[(wx + lx * k + dx, hb + 3, wz + lz * k + dz)] = P("lantern", hanging="false")
    # roof, as the aerial shows it: a grey parapet round a sedum green roof, solar panels in rows on the west half
    top = G["h_roof"]
    deck = ndimage.binary_erosion(bld, iterations=2)
    zs, xs = np.nonzero(deck)
    xmid = (xs.min() + xs.max()) // 2
    for z, x in zip(zs, xs):
        y = int(top[z, x])
        if x < xmid - 2 and (z - zs.min()) % 3 != 2 and x > xs.min() and z > zs.min():
            blocks[(int(x), y + 1, int(z))] = P("daylight_detector", inverted="false", power=0)
        else:
            blocks[(int(x), y, int(z))] = P("moss_block")
    # the white canopy over the outdoor classroom on the south side, and a white shelter strip along the wall
    sz0 = int(np.nonzero(bld[:, xmid + 4])[0].max()) + 1             # first row south of the main block
    cx0 = xmid - 2
    quartz, qslab = P("quartz_block"), P("smooth_quartz_slab", type="top")
    for dx in range(12):
        for dz in range(12):
            x, z = cx0 + dx, sz0 + dz
            if bld[z, x]:
                continue
            ring = min(dx, 11 - dx, dz, 11 - dz)
            if ring == 0 and dx in (0, 11) and dz in (0, 11):
                for y in range(hb + 1, hb + 4):
                    blocks[(x, y, z)] = P("quartz_pillar", axis="y")
            blocks[(x, hb + 4 + min(ring, 4) // 2, z)] = qslab if ring % 2 == 0 else P("smooth_quartz_slab", type="bottom")
            blocks[(x, g(x, z), z)] = P("light_gray_concrete")
    for x in range(int(xs.min()), int(xs.max()) + 3):
        for z in (sz0, sz0 + 1):
            if not bld[z, x] and not (cx0 <= x < cx0 + 12):
                blocks.setdefault((x, hb + 4, z), qslab)
    # forecourt: bay lines every 3 with parked cars nose-in, the zebra, bollards along the plaza edge
    rng = np.random.default_rng(7)
    white = P("white_concrete")
    for bx0, bx1, bz0, bz1, nose in roads.HEIGHTS_BAYS:
        for x in range(bx0, bx1 + 1):
            if (x - bx0) % 3 == 0:
                for z in range(bz0, bz1 + 1):
                    blocks[(x, g(x, z), z)] = white
            elif (x - bx0) % 3 == 1 and x + 1 <= bx1 and rng.random() < 0.5:
                col = P(CAR_COLOURS[rng.integers(len(CAR_COLOURS))])
                zc = (bz0 + bz1) // 2
                for xx in (x, x + 1):
                    for k in (-1, 0, 1):
                        blocks[(xx, g(xx, zc + k) + 1, zc + k)] = col
                        if k != nose:                               # cabin over the back two thirds
                            blocks[(xx, g(xx, zc + k) + 2, zc + k)] = P("light_gray_stained_glass")
    # the tennis club: a red surround, four green courts two by two with white lines and nets, a mesh fence
    tx0, tx1, tz0, tz1 = roads.HEIGHTS_TENNIS
    tfence = set()
    for x in range(tx0, tx1 + 1):
        for z in range(tz0, tz1 + 1):
            blocks[(x, g(x, z), z)] = P("red_terracotta")
            if x in (tx0, tx1) or z in (tz0, tz1):
                if not (x == tx0 and abs(z - (tz0 + 3)) <= 1):          # gate towards the pavilion
                    tfence.update((x, y, z) for y in range(g(x, z) + 1, g(x, z) + 4))
    for cx in (tx0 + 4, tx0 + 23):
        for cz in (tz0 + 5, tz0 + 39):
            for dx in range(11):
                for dz in range(24):
                    line = dx in (0, 10) or dz in (0, 23, 6, 17) or (dx == 5 and 6 <= dz <= 17)
                    x, z = cx + dx, cz + dz
                    blocks[(x, g(x, z), z)] = white if line else P("green_concrete")
            for dx in range(-1, 12):                                    # the net
                x, z = cx + dx, cz + 12
                blocks[(x, g(x, z) + 1, z)] = P("white_stained_glass_pane", north="false", south="false",
                                                east="true", west="true")
    blocks.update(connect(tfence, "iron_bars", P, wall=False))
    zx0, zx1, zz0, zz1 = roads.HEIGHTS_ZEBRA
    for z in range(zz0, zz1 + 1):
        for x in range(zx0, zx1 + 1):
            if (z - zz0) % 2 == 0:
                blocks[(x, g(x, z), z)] = white
    for x, z in ((zx0 - 1, zz0 - 1), (zx1 + 1, zz0 - 1), (zx0 - 1, zz1 + 1), (zx1 + 1, zz1 + 1)):   # beacons
        for y in range(g(x, z) + 1, g(x, z) + 4):
            blocks[(x, y, z)] = P("black_concrete" if (y - g(x, z)) % 2 else "white_concrete")
        blocks[(x, g(x, z) + 4, z)] = P("ochre_froglight", axis="y")
    for x in range(1843, 1861, 3):                                    # bollards between the plaza and the aisle
        blocks[(x, g(x, 2368) + 1, 2368)] = P("polished_blackstone_wall", up="true", north="none", south="none",
                                              east="none", west="none")
    zs, xs = np.nonzero(yard | pitch)
    G.setdefault("no_trees", []).append((int(xs.min()), int(zs.min()), int(xs.max()), int(zs.max())))
    x0_, x1_, z0_, z1_ = roads.HEIGHTS_BOX
    G["no_trees"].append((x0_, z0_ + 5, x1_, z1_))
    print(f"Heights school: fence {len(fence)}, yard {int(yard.sum())} cells, lamps {len(lamps)}")
    return block_stamp(blocks)


# ---- play parks: every mapped playground, and one in each park that has none ---------------------

def play_kit(G, P, blocks, x0, z0, name, rng):
    """A 14 x 10 fenced play area at (x0, z0): swings, a slide off a little tower, a climbing frame, a
    roundabout, benches, safety matting, a lamp and a sign at the gate (gate in the middle of the south side)."""
    from houses import connect
    gr = G["ground"]
    g = int(np.median(gr[z0:z0 + 10, x0:x0 + 14]))
    for z in range(z0, z0 + 10):                                      # level floor: bark round the edge, mats
        for x in range(x0, x0 + 14):
            for y in range(g + 1, g + 7):
                blocks[(x, y, z)] = P("air")
            blocks[(x, g, z)] = P("grass_block")
            for y in range(int(gr[z, x]) + 1, g + 1):
                blocks[(x, y, z)] = P("dirt") if y < g else P("grass_block")
    for z, x in [(z, x) for z in range(z0 + 1, z0 + 5) for x in range(x0 + 1, x0 + 13)] + \
            [(z, x) for z in range(z0 + 6, z0 + 9) for x in range(x0 + 1, x0 + 7)]:
        blocks[(x, g, z)] = P("green_concrete" if (x + z) % 2 else "lime_concrete")   # rubber safety tiles
    fence = {(x, g + 1, z) for x in range(x0, x0 + 14) for z in (z0, z0 + 9)} | \
            {(x, g + 1, z) for z in range(z0, z0 + 10) for x in (x0, x0 + 13)}
    fence -= {(x0 + 6, g + 1, z0 + 9), (x0 + 7, g + 1, z0 + 9)}      # the gate
    blocks.update(connect(fence, "dark_oak_fence", P, wall=False))
    # swings: an A-frame of posts with a beam, two seats on chains
    for x in (x0 + 1, x0 + 5):
        for y in range(g + 1, g + 5):
            blocks[(x, y, z0 + 2)] = P("red_concrete")
    for x in range(x0 + 1, x0 + 6):
        blocks[(x, g + 5, z0 + 2)] = P("red_concrete")
    for x in (x0 + 2, x0 + 4):
        for y in (g + 3, g + 4):
            blocks[(x, y, z0 + 2)] = P("iron_chain", axis="y")
        blocks[(x, g + 2, z0 + 2)] = P("dark_oak_trapdoor", facing="north", half="top", open="false")
    # slide: steps up to a roofed tower, a chute down the far side
    tx = x0 + 8
    for x in (tx, tx + 1):
        for z in (z0 + 1, z0 + 2):
            for y in range(g + 1, g + 6):
                if y != g + 3 and (y >= g + 5 or (x, z) in ((tx, z0 + 1), (tx + 1, z0 + 2), (tx, z0 + 2), (tx + 1, z0 + 1))):
                    blocks[(x, y, z)] = P("yellow_concrete") if y == g + 5 else P("spruce_fence")
            blocks[(x, g + 3, z)] = P("spruce_slab", type="bottom")
            blocks[(x, g + 1, z)] = P("air")
            blocks[(x, g + 2, z)] = P("air")
    blocks[(tx, g + 1, z0 + 3)] = P("spruce_stairs", facing="north", half="bottom", shape="straight")
    blocks[(tx, g + 2, z0 + 3)] = P("air")
    blocks[(tx, g + 2, z0 + 2)] = P("spruce_stairs", facing="north", half="bottom", shape="straight")
    for k, (y, half) in enumerate(((g + 3, "bottom"), (g + 2, "top"), (g + 2, "bottom"), (g + 1, "top"))):
        blocks[(tx + 2 + k, y, z0 + 1)] = P("smooth_quartz_slab", type=half)
    # climbing frame: a scaffolding cube with a red top
    for x in range(x0 + 1, x0 + 4):
        for z in range(z0 + 6, z0 + 9):
            for y in range(g + 1, g + 4):
                blocks[(x, y, z)] = P("scaffolding", distance="0", bottom="false", waterlogged="false")
    # roundabout: a low red-and-yellow disc round a post
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            blocks[(x0 + 6 + dx, g + 1, z0 + 7 + dz)] = P("cut_red_sandstone_slab" if (dx + dz) % 2 else
                                                          "smooth_sandstone_slab", type="bottom")
    blocks[(x0 + 6, g + 2, z0 + 7)] = P("lightning_rod", facing="up")
    # benches for the grown-ups, a lamp post and the sign by the gate
    for x in (x0 + 10, x0 + 11):
        blocks[(x, g + 1, z0 + 8)] = P("spruce_stairs", facing="south", half="bottom", shape="straight")
    for y in range(g + 1, g + 4):
        blocks[(x0 + 12, y, z0 + 6)] = P("polished_blackstone_wall", up="true", north="none", south="none",
                                         east="none", west="none")
    blocks[(x0 + 12, g + 4, z0 + 6)] = P("lantern", hanging="false")
    blocks[(x0 + 9, g + 2, z0 + 6)] = P("light", level=12)
    sign_post(G, P, blocks, x0 + 5, g + 1, z0 + 10, 0, [name[:15] if name else "Play Area", "Play Area" if name else "",
                                                     "Under 12s", "Please shut the gate"])
    G.setdefault("no_trees", []).append((x0 - 1, z0 - 1, x0 + 15, z0 + 12))


def play_parks(G, P):
    osm = json.load(open("build/osm.json"))
    blocks = {}
    rng = np.random.default_rng(3)
    Hh, Ww = G["mask"].shape
    placed = []
    pgs = [a for a in osm["areas"] if a["tags"].get("leisure") == "playground"]
    parks = [a for a in osm["areas"] if a["tags"].get("leisure") in ("park", "recreation_ground")
             or a["tags"].get("landuse") == "recreation_ground"]
    parks = [a for a in parks if "tennis" not in a["tags"].get("name", "").lower()]
    from PIL import Image, ImageDraw

    def poly(a):
        img = Image.new("L", (Ww, Hh), 0)
        ImageDraw.Draw(img).polygon([xz(*p) for p in a["rings"][0]], fill=1)
        return np.asarray(img).astype(bool) & G["mask"]
    for a in pgs + parks:
        m = poly(a)
        if m.sum() < (60 if a in pgs else 3000):
            continue
        zs, xs = np.nonzero(m)
        cx, cz = xs.mean(), zs.mean()
        if a not in pgs and any(abs(cx - p[0]) < 120 and abs(cz - p[1]) < 120 for p in placed):
            continue                                                  # a park whose playground is already built
        if a in pgs:                                                  # let the kit spill a little past small ones
            from scipy import ndimage
            m = ndimage.binary_dilation(m, iterations=4) & G["mask"]
        spot = open_spot(G, m & ~np.isin(G["surface"], (3, 4, 5, 6, 9)), 14, 12, (cx, cz))
        if spot is None:
            continue
        play_kit(G, P, blocks, spot[0], spot[1], a["tags"].get("name") or "", rng)
        placed.append((cx, cz))
        print("play park:", a["tags"].get("name") or a["id"], spot)
    print("play parks:", len(placed))
    return block_stamp(blocks)


def cinema(G, P):
    """An outdoor cinema on the lawn (from the user's photo): a big black inflatable screen whose face glows
    (sea lanterns) so it's lit at night, black speaker stacks either side, rows of red-and-white deckchairs,
    red and blue beanbags at the front, festoon lights round the edge and a sign."""
    inside = area_mask(G, "w183189177")                           # Caversham Court Gardens
    spot = open_spot(G, inside, 22, 26)
    if spot is None:
        print("cinema: no room")
        return block_stamp({})
    x0, z0 = spot
    blocks = {}
    g = int(np.median(G["ground"][z0:z0 + 26, x0:x0 + 22]))
    # the screen across the south end, facing north (the audience looks south, towards the river)
    sz = z0 + 24
    for x in range(x0 + 2, x0 + 20):
        for y in range(g + 1, g + 12):
            face = x0 + 3 <= x <= x0 + 18 and g + 3 <= y <= g + 10
            blocks[(x, y, sz)] = P("sea_lantern") if face else P("black_concrete")
            blocks[(x, y, sz + 1)] = P("black_concrete")
    for x in range(x0 + 4, x0 + 18, 3):                           # hidden lights so the lawn glows in front
        blocks[(x, g + 2, sz - 3)] = P("light", level=12)
    for sx in (x0, x0 + 20):                                       # speaker stacks
        for y in range(g + 1, g + 5):
            for dx in (0, 1):
                blocks[(sx + dx, y, sz - 1)] = P("black_concrete") if y != g + 3 else P("gray_concrete")
    # beanbags at the front, then deckchairs, facing the screen (a stair's back is its "facing" side: north)
    for x in range(x0 + 3, x0 + 19):
        if x % 2:
            blocks[(x, g + 1, sz - 6)] = P("red_wool" if (x // 2) % 2 else "blue_wool")
            blocks[(x, g + 1, sz - 8)] = P("blue_wool" if (x // 2) % 2 else "red_wool")
    for r, z in enumerate(range(sz - 11, z0 + 1, -3)):
        for x in range(x0 + 3, x0 + 19):
            if (x - x0) % 8 == 6:                                  # aisles
                continue
            blocks[(x, g + 1, z)] = P("quartz_stairs" if (x + r) % 2 else "red_nether_brick_stairs",
                                      facing="north", half="bottom", shape="straight")
    # festoon lights on posts round the seating
    for k, (x, z) in enumerate([(x0, z) for z in range(z0, sz, 5)] + [(x0 + 21, z) for z in range(z0, sz, 5)]):
        gg = int(G["ground"][z, x])
        for y in (gg + 1, gg + 2, gg + 3):
            blocks[(x, y, z)] = P("spruce_fence")
        blocks[(x, gg + 4, z)] = P("lantern", hanging="false")
    sign_post(G, P, blocks, x0 + 11, int(G["ground"][z0, x0 + 11]) + 1, z0 - 1, 8,
              ["Caversham Court", "POP-UP CINEMA", "tonight: the", "Christmas film"])
    G.setdefault("no_trees", []).append((x0 - 2, z0 - 2, x0 + 24, sz + 3))
    print(f"cinema at {x0},{z0} (screen z {sz})")
    return block_stamp(blocks)


# ---- treasure at every school: a lit tree with a chest of presents under it -----------------------------

SCHOOLS = ["w54890383", "w54896165", "w77517876", "w137356791", "w144371895", "w153747650", "w182216368",
           "w388293024", "w390632900", "w391622941", "w392621052", "w703348397", "w1314689827"]


def school_treasure(G, P):
    import anvil
    blocks = {}
    rng = np.random.default_rng(12)
    n = 0
    for sid in SCHOOLS:
        try:
            inside = area_mask(G, sid)
        except StopIteration:
            continue
        spot = open_spot(G, inside, 7, 7)
        if spot is None:
            continue
        x, z = spot[0] + 3, spot[1] + 3
        g = int(G["ground"][z, x])
        xmas_tree(P, blocks, x, g, z, 6, rng)
        G.setdefault("no_trees", []).append((x - 4, z - 4, x + 4, z + 5))
        cx, cz = x, z + 3                                          # the chest, in front of the tree
        blocks[(cx, g + 1, cz)] = P("chest", facing="south", type="single", waterlogged="false")
        items = [("diamond", 1), ("cake", 1), ("cookie", 16), ("firework_rocket", 8), ("gold_ingot", 3),
                 ("glow_berries", 8)]
        G["block_entities"].setdefault((cx // 16, cz // 16), []).append(
            {"id": "minecraft:chest", "x": cx, "y": g + 1, "z": cz,
             "Items": [{"Slot": anvil.Byte(k * 2), "id": "minecraft:" + it, "count": c} for k, (it, c) in enumerate(items)]})
        sign_post(G, P, blocks, cx + 1, g + 1, cz, 0, ["You found the", "CAVCRAFT", "TREASURE!", "Merry Christmas"])
        n += 1
    print(f"school treasure: {n} schools")
    return block_stamp(blocks)


# ---- Christmas in Caversham centre: lights across the shopping streets, a town tree ----------------------

XMAS_STREETS = ("Church Street", "Prospect Street", "Bridge Street")


def centre_bollards(G, P):
    """Slim dark bollards along the kerb of the shopping streets, every 6 m or so, as Street View shows on Prospect Street
    and Bridge Street: never at a crossing, a bus stop or in front of a door."""
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    surf = G["surface"]
    keep_clear = [np.array(xz(*nd["pt"])) for nd in osm["nodes"]
                  if nd["tags"].get("highway") in ("crossing", "bus_stop", "traffic_signals")]
    from scipy.spatial import cKDTree
    clear = cKDTree(np.array(keep_clear)) if keep_clear else None
    doors = {(x_ + dx_, z_ + dz_) for s_ in G.get("shop_audit", []) for x_, z_, dx_, dz_ in s_["doors"]}
    post = P("nether_brick_fence", north="false", south="false", east="false", west="false", waterlogged="false")  # slim, near black
    blocks, placed = {}, []
    for l in osm["lines"]:
        if l["tags"].get("name") not in XMAS_STREETS or not l["tags"].get("highway"):
            continue
        pts = np.array([xz(*q) for q in l["pts"]], float)
        for a, b in zip(pts[:-1], pts[1:]):
            L = np.hypot(*(b - a))
            if L < 1:
                continue
            u = (b - a) / L
            nv = np.array([-u[1], u[0]])
            for t in np.arange(0, L, 1.0):
                c = a + u * t
                for sg in (1, -1):
                    for r in range(2, 12):                         # out from the middle to the first pavement cell
                        X, Z = (c + nv * sg * r).round().astype(int)
                        if not (0 <= Z < Hh and 0 <= X < Ww) or G["building"][Z, X]:
                            break
                        if surf[Z, X] in (5, 9):
                            if (G["mask"][Z, X] and not any(abs(X - px) + abs(Z - pz) < 6 for px, pz in placed[-40:])
                                    and (clear is None or clear.query((X, Z))[0] > 4)
                                    and not any(abs(X - dx) <= 2 and abs(Z - dz) <= 2 for dx, dz in doors)
                                    and not any(abs(X - dx) <= 2 and abs(Z - dz) <= 2
                                                for dx, _, dz in near_doors(G, Z, X))):
                                blocks[(int(X), int(G["ground"][Z, X]) + 1, int(Z))] = post
                                placed.append((X, Z))
                            break
                        if surf[Z, X] not in (3, 4):
                            break
    print("centre bollards:", len(placed))
    return block_stamp(blocks)


def xmas_centre(G, P):
    """Strings of coloured lights hung across the centre's streets every 12 m, from the building on one side to
    the building on the other at first-floor height, and a big lit tree with a star at the junction."""
    osm = json.load(open("build/osm.json"))
    Hh, Ww = G["mask"].shape
    bid, ground = G["building"], G["ground"]
    rng = np.random.default_rng(24)
    blocks = {}
    strings = 0
    ends = {}
    for l in osm["lines"]:
        name = l["tags"].get("name")
        if name not in XMAS_STREETS or not l["tags"].get("highway"):
            continue
        pts = np.array([xz(*q) for q in l["pts"]], float)
        ends.setdefault(name, []).append(pts)
        walked = 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            L = np.hypot(*(b - a))
            if L < 1:
                continue
            u = (b - a) / L
            nv = np.array([-u[1], u[0]])
            for t in np.arange(0, L, 1.0):
                walked += 1
                if int(walked) % 12:
                    continue
                c = a + u * t
                X, Z = int(round(c[0])), int(round(c[1]))
                if not (0 <= Z < Hh and 0 <= X < Ww) or not G["mask"][Z, X]:
                    continue
                hit = []
                for sg in (1, -1):                                 # the building face each side
                    for r in range(2, 16):
                        q = (c + nv * sg * r).round().astype(int)
                        if not (0 <= q[1] < Hh and 0 <= q[0] < Ww):
                            break
                        if bid[q[1], q[0]]:
                            hit.append(c + nv * sg * (r - 1))
                            break
                if len(hit) < 2:
                    continue
                y = int(ground[Z, X]) + 6
                p0, p1 = hit
                n = int(np.hypot(*(p1 - p0))) + 1
                axis = "x" if abs(nv[0]) >= abs(nv[1]) else "z"
                # a thin string (chain) with small bulbs hanging off it, warm white and blue in turn, not big
                # glowing blocks: the real strings are a line of little lights
                for k in range(n + 1):
                    q = (p0 + (p1 - p0) * k / n).round().astype(int)
                    sag = int(round(1.2 * np.sin(np.pi * k / n)))  # the string droops in the middle
                    blocks[(int(q[0]), y - sag, int(q[1]))] = P("iron_chain", axis=axis)
                    if 0 < k < n and k % 2 == 0:
                        blocks[(int(q[0]), y - sag - 1, int(q[1]))] = P(
                            "lantern" if (k // 2) % 2 else "soul_lantern", hanging="true")
                strings += 1
    # the town tree: open ground nearest where the streets meet
    tree = None
    if len(ends) >= 2:
        allp = [p for v in ends.values() for arr in v for p in arr]
        names = list(ends)
        best = None
        for pa in [p for arr in ends[names[0]] for p in arr]:
            for nb in names[1:]:
                for pb in [p for arr in ends[nb] for p in arr]:
                    d = np.hypot(*(pa - pb))
                    if best is None or d < best[0]:
                        best = (d, pa)
        jx, jz = best[1]
        ok = (bid == 0) & (G["water"] == -999) & np.isin(G["surface"], (1, 5, 9))
        zs, xs = np.nonzero(ok[int(jz) - 25:int(jz) + 25, int(jx) - 25:int(jx) + 25])
        good = [(x, z) for x, z in zip(xs, zs) if ok[int(jz) - 25 + z - 2:int(jz) - 25 + z + 3,
                                                      int(jx) - 25 + x - 2:int(jx) - 25 + x + 3].all()]
        if good:
            x, z = min(good, key=lambda v: (v[0] - 25) ** 2 + (v[1] - 25) ** 2)
            tree = (int(jx) - 25 + x, int(jz) - 25 + z)
            g = int(ground[tree[1], tree[0]])
            for y in range(g + 1, g + 11):
                blocks[(tree[0], y, tree[1])] = P("spruce_log", axis="y")
            for y in range(g + 3, g + 11):
                r = (g + 11 - y) / 3.2
                for dz in range(-3, 4):
                    for dx in range(-3, 4):
                        if (dx or dz) and np.hypot(dx, dz) <= r + 0.3:
                            lit = rng.random() < 0.2
                            blocks[(tree[0] + dx, y, tree[1] + dz)] = (
                                P(["glowstone", "sea_lantern", "redstone_block", "gold_block"][rng.integers(4)]) if lit
                                else P("spruce_leaves", persistent="true"))
            blocks[(tree[0], g + 11, tree[1])] = P("spruce_leaves", persistent="true")
            blocks[(tree[0], g + 12, tree[1])] = P("glowstone")       # the star
            blocks[(tree[0], g + 13, tree[1])] = P("end_rod", facing="up")
    print(f"christmas centre: {strings} strings of lights, town tree at {tree}")
    return block_stamp(blocks)


# ---- petrol stations: a canopy in the brand's colours, pump islands, a price sign -------------------------

# (brand on the sign, OSM canopy outline, upper fascia, lower fascia, pump, sign top)
STATIONS = [("BP", "w631955634", "green_concrete", "lime_concrete", "green_concrete", "yellow_concrete"),
            ("Shell", "w137471467", "yellow_concrete", "red_concrete", "yellow_concrete", "red_concrete"),
            ("Esso", "w140485428", "white_concrete", "light_blue_concrete", "light_blue_concrete", "red_concrete"),
            ("Esso", "w163753459", "white_concrete", "light_blue_concrete", "light_blue_concrete", "red_concrete")]


def petrol_stations(G, P):
    """The mapped canopies were never built (a roof with no walls isn't a house). Each is now a flat white roof
    6 m up with a two-colour fascia and lights under it; the strips between the mapped lanes are raised pump
    islands with a pump every 4 m and a column at each end; a price sign stands by the main road."""
    from scipy import ndimage
    blocks = {}
    surf, ground = G["surface"], G["ground"]
    for brand, cid, upper, lower, pump_c, cap in STATIONS:
        m = area_mask(G, cid)
        zs, xs = np.nonzero(m)
        if not len(zs):
            print("petrol station", cid, "outside the world")
            continue
        g = int(ground[m].max())
        rim = m & ~ndimage.binary_erosion(m)
        for z, x in zip(zs, xs):
            if rim[z, x]:
                blocks[(x, g + 6, z)] = P(lower)
                blocks[(x, g + 7, z)] = P(upper)
            else:
                blocks[(x, g + 7, z)] = P("sea_lantern") if x % 3 == 0 and z % 3 == 0 else P("white_concrete")
        # islands: what isn't lane under the canopy (kept 2 in from its edge)
        isl = ndimage.binary_erosion(m, iterations=2) & ~np.isin(surf, (3, 4, 5, 6)) & (G["building"] == 0)
        lab, n = ndimage.label(isl)
        pumps = 0
        for k in range(1, n + 1):
            cz, cx = np.nonzero(lab == k)
            if len(cz) < 6:
                continue
            pts = np.c_[cx, cz].astype(float)
            c = pts.mean(0)
            major, minor = np.linalg.svd(pts - c, full_matrices=False)[2][:2]
            t, o = (pts - c) @ major, (pts - c) @ minor
            for z, x in zip(cz, cx):                                  # the island's paving
                blocks[(x, int(ground[z, x]), z)] = P("smooth_stone")
                blocks[(x, int(ground[z, x]) + 1, z)] = P("air")     # no grass or flowers growing through it
            for off in (np.arange(o.min() + 3, o.max() - 2, 8) if np.ptp(o) > 7 else [0.0]):
                line = np.abs(o - off) < 0.71
                if line.sum() < 5:
                    continue
                lt = t[line]
                for s in np.arange(np.ceil(lt.min()), lt.max() + 0.01):
                    j = np.argmin(np.abs(t - s) + 9 * np.abs(o - off))
                    x, z = int(cx[j]), int(cz[j])
                    y = int(ground[z, x])
                    step = int(round(s - lt.min()))
                    if step in (0, int(np.ptp(lt))):                  # a column at each end
                        for yy in range(y + 1, g + 7):
                            blocks[(x, yy, z)] = P("white_concrete")
                    elif step % 4 == 2:
                        blocks[(x, y + 1, z)] = P("smooth_stone")
                        blocks[(x, y + 2, z)] = P(pump_c)
                        blocks[(x, y + 3, z)] = P("smooth_stone_slab", type="bottom")
                        side = ("north", "south") if abs(major[0]) > abs(major[1]) else ("west", "east")
                        for f in side:                                # a nozzle on each lane side
                            dx, dz = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[f]
                            blocks.setdefault((x + dx, y + 2, z + dz), P("lever", face="wall", facing=f, powered="false"))
                        pumps += 1
                    else:
                        blocks[(x, y + 1, z)] = P("smooth_stone_slab", type="bottom")
        # the price sign: on open ground near the canopy, as close to the main road as it gets
        z0, z1, x0, x1 = zs.min() - 14, zs.max() + 15, xs.min() - 14, xs.max() + 15
        sub = (slice(max(z0, 0), z1), slice(max(x0, 0), x1))
        main = surf[sub] == 3
        if main.any():
            d, (iz, ix) = ndimage.distance_transform_edt(~main, return_indices=True)
            ok = np.isin(surf[sub], (1, 9)) & (G["building"][sub] == 0) & (G["water"][sub] == -999) & (d >= 2)
            if ok.any():
                a, b_ = np.unravel_index(np.argmin(np.where(ok, d, 1e9)), d.shape)
                x, z = sub[1].start + b_, sub[0].start + a
                ddx, ddz = ix[a, b_] - b_, iz[a, b_] - a
                rot = (4 if ddx < 0 else 12) if abs(ddx) > abs(ddz) else (8 if ddz < 0 else 0)
                y = int(ground[z, x])
                for yy, name in zip(range(y + 1, y + 8), ("white_concrete", "white_concrete", upper, lower, upper,
                                                          lower, cap)):
                    blocks[(x, yy, z)] = P(name)
                fx, fz = (int(np.sign(ddx)), 0) if abs(ddx) > abs(ddz) else (0, int(np.sign(ddz)))
                face = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[(fx, fz)]
                blocks[(x + fx, y + 2, z + fz)] = P("oak_wall_sign", facing=face)
                import lock
                G["block_entities"].setdefault((int(x + fx) // 16, int(z + fz) // 16), []).append(lock.sign_entity(
                    int(x + fx), y + 2, int(z + fz), [brand, "Unleaded 135.9", "Diesel 142.9", "Open 24 hours"]))
        G.setdefault("no_trees", []).append((int(xs.min()) - 1, int(zs.min()) - 1, int(xs.max()) + 1, int(zs.max()) + 1))
        print(f"petrol station {brand} {cid}: canopy {m.sum()} m2 at y {g + 7}, {pumps} pumps")
    return block_stamp(blocks)


# ---- Emmer Green duck pond ---------------------------------------------------------------------------------

def duck_pond(G, P):
    """The village pond: a muddy, reedy margin, lilies near the edge, a little island with a duck house and a
    small tree, a post-and-rail fence on the road side, benches looking over the water, a sign, ducks
    (chickens: the game has no duck) and frogs."""
    from scipy import ndimage
    import houses
    import lock
    rng = np.random.default_rng(57)
    m = area_mask(G, "w29266590")
    w, ground, surf = G["water"], G["ground"], G["surface"]
    zs, xs = np.nonzero(m)
    z0, z1, x0, x1 = zs.min() - 12, zs.max() + 13, xs.min() - 12, xs.max() + 13
    sl = (slice(z0, z1), slice(x0, x1))
    water = w[sl] > -999
    wl = int(np.median(w[sl][water]))
    d_in = ndimage.distance_transform_edt(water)             # into the pond from its edge
    d_out = ndimage.distance_transform_edt(~water)           # out from the water
    d_road = ndimage.distance_transform_edt(~np.isin(surf[sl], (3, 4, 5, 6)))
    open_ = (G["building"][sl] == 0) & np.isin(surf[sl], (1,))
    near_w = d_out < 3.5
    rail = ~near_w & ndimage.binary_dilation(near_w, structure=np.ones((3, 3), bool))   # an unbroken line of cells
    blocks = {}
    fence = set()
    for a, c in np.argwhere(np.ones_like(water)):
        x, z, g = x0 + c, z0 + a, int(ground[z0 + a, x0 + c])
        r = rng.random()
        if water[a, c]:
            blocks[(x, g, z)] = P("mud") if r < 0.5 else P("clay") if r < 0.7 else P("gravel")
            if d_in[a, c] <= 4 and r < 0.3:
                blocks[(x, wl + 1, z)] = P("lily_pad")
            elif wl - g <= 2 and r > 0.6:
                blocks[(x, g + 1, z)] = P("seagrass")
        elif open_[a, c] and d_out[a, c] <= 2.5:             # the margin
            blocks[(x, g, z)] = P("mud") if r < 0.25 else P("coarse_dirt") if r < 0.45 else P("moss_block") \
                if r < 0.6 else P("grass_block", snowy="false")
            r2 = rng.random()
            if d_out[a, c] <= 1 and g == wl and r2 < 0.45:
                for yy in range(g + 1, g + 2 + int(rng.integers(1, 3))):
                    blocks[(x, yy, z)] = P("sugar_cane", age=0)
            elif r2 < 0.2:
                blocks[(x, g + 1, z)] = P("large_fern", half="lower")
                blocks[(x, g + 2, z)] = P("large_fern", half="upper")
            elif r2 < 0.32:
                blocks[(x, g + 1, z)] = P(("cornflower", "blue_orchid", "oxeye_daisy", "fern")[int(rng.integers(4))])
        elif open_[a, c] and rail[a, c] and d_road[a, c] < 14 and (x + z) % 11:
            fence.add((x, g + 1, z))                          # post and rail on the road side, with gaps
    blocks.update(houses.connect(fence, "oak_fence", P, wall=False))
    # the island, in the widest part of the pond
    a, c = np.unravel_index(np.argmax(d_in), d_in.shape)
    ix, iz = x0 + c, z0 + a
    for dz in range(-4, 5):
        for dx in range(-4, 5):
            rr = np.hypot(dx, dz) + rng.uniform(-0.4, 0.4)
            if rr > 3.6 or not water[a + dz, c + dx]:
                continue
            x, z = ix + dx, iz + dz
            for yy in range(int(ground[z, x]) + 1, wl + 1):
                blocks[(x, yy, z)] = P("dirt")
            if rr > 2.6:                                      # a reedy rim, level with the water
                blocks[(x, wl, z)] = P("mud")
                if rng.random() < 0.6:
                    blocks[(x, wl + 1, z)] = P("sugar_cane", age=0)
                    blocks[(x, wl + 2, z)] = P("sugar_cane", age=0)
                else:
                    blocks.pop((x, wl + 1, z), None)
            else:
                blocks[(x, wl + 1, z)] = P("grass_block", snowy="false") if rng.random() < 0.7 else P("moss_block")
                blocks.pop((x, wl + 2, z), None)
    # duck house: a little hut on legs with a ramp
    for dx in (0, 1):
        blocks[(ix + dx, wl + 2, iz)] = P("spruce_planks")
        blocks[(ix + dx, wl + 3, iz)] = P("spruce_slab", type="bottom")
    blocks[(ix, wl + 2, iz)] = P("spruce_trapdoor", facing="south", half="bottom", open="true")
    blocks[(ix + 1, wl + 2, iz + 1)] = P("spruce_stairs", facing="north", half="bottom", shape="straight")
    for yy in range(wl + 2, wl + 5):                           # a small tree behind it
        blocks[(ix - 1, yy, iz - 1)] = P("oak_log", axis="y")
    for dz in range(-2, 3):
        for dx in range(-2, 3):
            for dy in (0, 1, 2):
                if abs(dx) + abs(dz) + dy * 1.2 <= 3.2 and (dx, dz, dy) != (0, 0, 0):
                    blocks.setdefault((ix - 1 + dx, wl + 4 + dy, iz - 1 + dz), P("oak_leaves", persistent="true"))
    # benches on the road side, backs to the road, and a sign
    ring = np.argwhere(open_ & (d_out >= 4) & (d_out < 5))
    ring = ring[np.argsort(d_road[ring[:, 0], ring[:, 1]])]
    seats = []
    for a2, c2 in ring:
        if len(seats) == 4 or any(abs(a2 - s[0]) + abs(c2 - s[1]) < 9 for s in seats):
            continue
        seats.append((a2, c2))
        x, z, g = x0 + c2, z0 + a2, int(ground[z0 + a2, x0 + c2])
        ddx, ddz = c - c2, a - a2                              # towards the island
        back = ("west" if ddx > 0 else "east") if abs(ddx) > abs(ddz) else ("north" if ddz > 0 else "south")
        along = (0, 1) if back in ("west", "east") else (1, 0)
        for k in (-1, 0, 1) if len(seats) < 4 else ():
            xx, zz = x + along[0] * k, z + along[1] * k
            blocks[(xx, int(ground[zz, xx]) + 1, zz)] = P("spruce_stairs", facing=back, half="bottom", shape="straight")
        if len(seats) == 4:
            sign_post(G, P, blocks, x, g + 1, z, {"west": 12, "east": 4, "north": 0, "south": 8}[back],
                      ["Emmer Green", "Pond", "Please don't", "feed bread"])
    # ducks and frogs
    spots = np.argwhere(water & (d_in <= 3)) 
    n = {"chicken": 0, "frog": 0}
    for kind, count in (("chicken", 8), ("frog", 3)):
        for a2, c2 in spots[rng.choice(len(spots), count, replace=False)]:
            e = {"id": "minecraft:" + kind, "Pos": [x0 + c2 + 0.5, float(wl + 1), z0 + a2 + 0.5],
                 "Motion": [0.0, 0.0, 0.0], "Rotation": [anvil_float(rng.uniform(0, 360)), anvil_float(0)],
                 "UUID": lock.uuid_ints(), "OnGround": lock.anvil.Byte(0), "Air": lock.anvil.Short(300),
                 "FallDistance": anvil_float(0), "Fire": lock.anvil.Short(-1), "Health": anvil_float(4 if kind == "chicken" else 10),
                 "PersistenceRequired": lock.anvil.Byte(1), "Invulnerable": lock.anvil.Byte(1), "PortalCooldown": 0}
            if kind == "chicken":
                e["CustomName"] = "Duck"
            lock.add_entity(G, e)
            n[kind] += 1
    print(f"duck pond: island at {ix},{iz}, water level {wl}, {len(fence)} fence posts, {len(seats) - 1} benches, {n}")
    return block_stamp(blocks)
