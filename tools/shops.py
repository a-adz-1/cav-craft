"""Shops you can walk into, fitted out for what they sell.

houses.prepare calls fit() for every building with a mapped shop, café, pub, bank... in it. A building with
several (a parade, the precinct) is split between them, each cell going to the nearest shop's map point, with
a partition wall between. Every unit gets an open doorway on its street side with its name over it, its
brand's colour on the fascia, hidden lights, and one of three layouts:

  retail   display stands round the walls and in aisles, a counter with a till by the door
  tables   a counter along the back, tables and chairs (cafés, restaurants, pubs)
  service  a counter along the back, chairs (hairdressers, banks, the post office)

A stand is a base block with the goods on top: real items (item_display entities: they can't be picked up)
or blocks such as cakes. A hardware shop has tools in every tier, a bakery bread and cakes, and so on.
"""
import numpy as np
from scipy import ndimage

import anvil
import lock

F = anvil.Float
DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}   # (dx, dz)
YAW = {"south": 0, "west": 90, "north": 180, "east": -90}
SHOP_AMENITIES = ("cafe", "restaurant", "fast_food", "pub", "bar", "bank", "pharmacy", "post_office", "dentist")

TIERS = ("wooden", "stone", "iron", "golden", "diamond", "netherite")
TOOLS = [f"{t}_{k}" for k in ("pickaxe", "axe", "shovel", "hoe") for t in TIERS] + \
        ["shears", "bucket", "flint_and_steel", "brush", "lead", "spyglass", "lantern", "chain", "ladder"]
FOOD = ["bread", "apple", "carrot", "potato", "beetroot", "melon_slice", "sweet_berries", "cookie", "pumpkin_pie",
        "egg", "milk_bucket", "honey_bottle", "mushroom_stew", "dried_kelp", "sugar", "cooked_chicken", "cooked_beef",
        "cooked_salmon", "baked_potato", "golden_carrot", "cocoa_beans", "glow_berries", "cake", "wheat"]
MEAT = ["beef", "porkchop", "chicken", "mutton", "rabbit", "cooked_beef", "cooked_porkchop", "cooked_mutton"]
DRINK = ["glass_bottle", "honey_bottle", "potion", "experience_bottle", "milk_bucket"]
DISCS = ["music_disc_" + d for d in ("13", "cat", "blocks", "chirp", "far", "mall", "mellohi", "stal", "strad",
                                     "ward", "wait", "pigstep")]
CLOTHES = ["leather_helmet", "leather_chestplate", "leather_leggings", "leather_boots", "chainmail_chestplate",
           "turtle_helmet", "book", "clock", "flower_pot", "painting"]
SALON = ["shears", "glass_bottle", "honey_bottle", "pink_dye", "brush", "feather"]

# category -> (layout, stand bases, goods as items, goods as blocks on the stand, things standing on the floor)
T = {
    "food": ("retail", ["spruce_slab", "smooth_quartz_slab"], FOOD, ["cake"], ["barrel", "composter"]),
    "frozen": ("retail", ["packed_ice", "smooth_quartz_slab"], ["cod", "salmon", "beef", "chicken", "snowball",
                                                                "sweet_berries", "pumpkin_pie"], [], ["blue_ice"]),
    "bakery": ("retail", ["spruce_slab", "birch_slab"], ["bread", "cookie", "pumpkin_pie", "cake", "wheat", "sugar",
                                                         "egg", "honey_bottle"], ["cake"], ["smoker", "hay_block"]),
    "butcher": ("retail", ["smooth_quartz_slab", "polished_diorite_slab"], MEAT, [], ["smoker", "barrel"]),
    "alcohol": ("retail", ["dark_oak_slab", "spruce_slab"], DRINK, [], ["barrel"]),
    "tools": ("retail", ["smooth_stone_slab", "spruce_slab"], TOOLS, ["lantern"],
              ["anvil", "grindstone", "stonecutter", "smithing_table", "crafting_table"]),
    "pharmacy": ("retail", ["smooth_quartz_slab"], ["potion", "glass_bottle", "honey_bottle", "glistering_melon_slice",
                                                    "golden_apple", "paper", "sugar", "experience_bottle"],
                 [], ["brewing_stand"]),
    "clothes": ("retail", ["birch_slab", "white_wool"], CLOTHES, [], ["loom"]),
    "gift": ("retail", ["birch_slab", "spruce_slab"], ["painting", "clock", "compass", "firework_rocket", "name_tag",
                                                       "amethyst_shard", "candle", "poppy", "allium", "cookie",
                                                       "nautilus_shell", "book", "music_disc_cat"],
             ["flower_pot", "candle"], ["bookshelf"]),
    "jewelry": ("retail", ["black_concrete", "smooth_quartz_slab"], ["diamond", "emerald", "gold_ingot", "gold_nugget",
                                                                    "amethyst_shard", "lapis_lazuli", "clock",
                                                                    "quartz"], [], []),
    "music": ("retail", ["dark_oak_slab"], DISCS + ["goat_horn"], [], ["jukebox", "note_block"]),
    "electronics": ("retail", ["smooth_stone_slab"], ["redstone", "repeater", "comparator", "redstone_torch",
                                                      "observer", "daylight_detector", "redstone_lamp", "clock",
                                                      "compass"] + DISCS[:3], [], ["note_block", "jukebox"]),
    "sports": ("retail", ["birch_slab"], ["saddle", "leather_boots", "bow", "arrow", "fishing_rod", "snowball",
                                          "shield", "minecart", "elytra", "lead"], [], ["target"]),
    "garage": ("retail", ["smooth_stone_slab"], ["minecart", "iron_ingot", "redstone", "bucket", "shears", "chain",
                                                 "iron_pickaxe", "flint_and_steel"], ["lantern"],
               ["anvil", "grindstone", "blast_furnace", "cauldron"]),
    "boat": ("retail", ["spruce_slab"], ["oak_boat", "spruce_boat", "birch_boat", "oak_chest_boat", "fishing_rod",
                                         "lead", "compass", "map", "bucket"], ["lantern"], ["barrel"]),
    "carpet": ("retail", ["red_wool", "blue_wool", "light_gray_wool", "green_wool", "brown_wool"],
               ["red_carpet", "blue_carpet", "white_carpet", "green_carpet", "yellow_carpet", "gray_carpet"],
               ["red_carpet", "cyan_carpet", "orange_carpet"], ["loom"]),
    "home": ("retail", ["spruce_slab", "birch_slab"], ["red_bed", "flower_pot", "lantern", "painting", "bowl",
                                                      "bucket", "clock", "item_frame", "candle", "armor_stand"],
             ["flower_pot", "lantern", "candle"], ["crafting_table", "barrel", "loom", "bookshelf", "smoker"]),
    "fireplace": ("retail", ["bricks", "stone_bricks"], ["coal", "charcoal", "flint_and_steel", "oak_log"],
                  ["campfire"], ["bricks"]),
    "art": ("retail", ["birch_slab"], ["painting", "item_frame", "glow_item_frame", "brush", "red_dye", "blue_dye",
                                       "yellow_dye", "green_dye", "paper"], [], ["loom"]),
    "laundry": ("retail", ["white_wool"], ["leather_chestplate", "leather_leggings", "water_bucket", "white_wool"],
                [], ["dispenser", "cauldron"]),
    "vacant": ("retail", [], [], [], []),
    "cafe": ("tables", ["spruce_slab"], ["cookie", "bread", "milk_bucket", "honey_bottle", "pumpkin_pie"], ["cake"],
             ["brewing_stand"]),
    "restaurant": ("tables", ["dark_oak_slab"], ["cooked_beef", "cooked_chicken", "cooked_salmon", "mushroom_stew",
                                                 "bread", "honey_bottle", "rabbit_stew"], ["cake"], ["smoker"]),
    "fast_food": ("tables", ["smooth_quartz_slab"], ["cooked_cod", "baked_potato", "cooked_chicken", "bread",
                                                    "cookie", "milk_bucket"], [], ["smoker", "blast_furnace"]),
    "pub": ("tables", ["barrel", "dark_oak_slab"], DRINK + ["cooked_beef", "bread"], [], ["barrel"]),
    "salon": ("service", ["smooth_quartz_slab"], SALON, [], ["cauldron"]),
    "tattoo": ("service", ["black_concrete"], ["ink_sac", "feather", "paper", "glass_bottle", "red_dye"], [], []),
    "post": ("service", ["spruce_slab"], ["paper", "writable_book", "map", "book", "feather", "bundle", "name_tag"],
             [], ["barrel", "chest"]),
    "bank": ("service", ["polished_andesite"], ["gold_ingot", "emerald", "gold_nugget", "paper"], [],
             ["gold_block"]),
    "bookmaker": ("service", ["dark_oak_slab"], ["paper", "emerald", "saddle", "clock"], [], []),
    "funeral": ("service", ["dark_oak_slab"], ["lily_of_the_valley", "white_tulip", "poppy", "candle", "book"],
                ["candle"], []),
    "health": ("service", ["smooth_quartz_slab"], ["spyglass", "glass_bottle", "paper", "milk_bucket", "bone"], [],
               ["cauldron"]),
}
T["general"] = T["gift"]
CATS = {"supermarket": "food", "convenience": "food", "kiosk": "food", "greengrocer": "food", "deli": "food",
        "frozen_food": "frozen", "bakery": "bakery", "butcher": "butcher", "alcohol": "alcohol",
        "doityourself": "tools", "hardware": "tools", "tool_hire": "tools", "repair": "tools",
        "pharmacy": "pharmacy", "chemist": "pharmacy", "e-cigarette": "alcohol",
        "clothes": "clothes", "charity": "clothes", "shoe_repair": "clothes", "dry_cleaning": "laundry",
        "laundry": "laundry", "gift": "gift", "jewelry": "jewelry", "music": "music", "hifi": "electronics",
        "computer": "electronics", "bicycle": "sports", "sports": "sports", "car_repair": "garage", "car": "garage",
        "boat": "boat", "carpet": "carpet", "furniture": "home", "houseware": "home", "kitchen": "home",
        "fireplace": "fireplace", "art": "art", "frame": "art", "vacant": "vacant",
        "cafe": "cafe", "restaurant": "restaurant", "fast_food": "fast_food", "pub": "pub", "bar": "pub",
        "hairdresser": "salon", "beauty": "salon", "massage": "salon", "tattoo": "tattoo",
        "post_office": "post", "bank": "bank", "bookmaker": "bookmaker", "funeral_directors": "funeral",
        "dentist": "health", "optician": "health"}
# fascia colour by brand (first match in the name)
BRANDS = [("tesco", "white_concrete"), ("waitrose", "green_concrete"), ("budgens", "green_concrete"),
          ("londis", "green_concrete"), ("co-op", "cyan_concrete"), ("boots", "blue_concrete"),
          ("costa", "red_terracotta"), ("superdrug", "pink_concrete"), ("greggs", "blue_concrete"),
          ("sainsbury", "orange_concrete"), ("iceland", "red_concrete"), ("post office", "red_concrete"),
          ("domino", "blue_concrete"), ("subway", "lime_concrete"), ("coral", "blue_concrete"),
          ("oxfam", "lime_concrete"), ("age uk", "purple_concrete"), ("bkry", "black_concrete")]


def category(tags):
    key = (tags.get("shop") or tags.get("amenity") or "").split(";")[0]
    return CATS.get(key, "general")


def brand_colour(tags):
    name = (tags.get("brand") or tags.get("name") or "").lower()
    return next((c for k, c in BRANDS if k in name), None)


def item_display(G, x, y, z, item, yaw):
    stack = {"id": "minecraft:" + item, "count": 1}
    if item == "potion":
        stack["components"] = {"minecraft:potion_contents": {"potion": "minecraft:healing"}}
    lock.add_entity(G, {
        "id": "minecraft:item_display", "Pos": [x + 0.5, y + 0.3, z + 0.5], "Rotation": [F(yaw), F(0)],
        "item": stack, "item_display": "fixed", "view_range": F(0.5), "UUID": lock.uuid_ints(),
        "transformation": {"translation": [F(0), F(0), F(0)], "left_rotation": [F(0), F(0), F(0), F(1)],
                           "scale": [F(0.6), F(0.6), F(0.6)], "right_rotation": [F(0), F(0), F(0), F(1)]}})


def base_block(P, name):
    return P(name, type="top") if name.endswith("_slab") else P("barrel", facing="up", open="false") \
        if name == "barrel" else P(name)


def fit(G, P, blocks, inside, edge, bidcrop, x0, z0, fl, units, d_road, h, stats, top):
    """Fit out the ground floor (fl + 1 and fl + 2 are the room) for `units`: [(x, z, tags)], world coords."""
    Hh, Ww = inside.shape
    rng = np.random.default_rng(h % (2 ** 32))
    inner = inside & ~edge
    if inner.sum() < 6:
        return
    zz, xx = np.mgrid[0:Hh, 0:Ww]
    near = np.argmin([(xx + x0 - ux) ** 2 + (zz + z0 - uz) ** 2 for ux, uz, _ in units], axis=0)
    # partition walls where two units meet
    part = np.zeros_like(inner)
    part[:, :-1] |= inner[:, :-1] & inner[:, 1:] & (near[:, :-1] != near[:, 1:])
    part[:-1, :] |= inner[:-1, :] & inner[1:, :] & (near[:-1, :] != near[1:, :])
    for a, c in np.argwhere(part):
        blocks[(x0 + c, fl + 1, z0 + a)] = blocks[(x0 + c, fl + 2, z0 + a)] = P("white_terracotta")
    glazed = (P("glass_pane"), P("dark_oak_planks"))
    air = P("air")

    def at(m, a, c):
        return 0 <= a < Hh and 0 <= c < Ww and m[a, c]

    for k, (ux, uz, tags) in enumerate(units):
        u = inner & ~part & (near == k)
        # the biggest connected piece only (a sliver cut off by a partition is left empty)
        lab, n = ndimage.label(u)
        if not n:
            continue
        u = lab == 1 + int(np.argmax(ndimage.sum(u, lab, range(1, n + 1))))
        if u.sum() < 4:
            continue
        cat = category(tags)
        layout, bases, items, tops, floor_things = T[cat]
        colour = brand_colour(tags)
        # --- the doorway: a straight bit of this unit's outside wall, level ground outside, nearest the road
        best = None
        for a, c in np.argwhere(edge & (near == k)):
            outs = [(n_, d) for n_, d in DIRS.items() if not at(inside, a + d[1], c + d[0])]
            if len(outs) != 1:
                continue
            name, (dx, dz) = outs[0]
            X, Z = x0 + c + dx, z0 + a + dz
            if not at(u, a - dz, c - dx) or not (0 <= a + dz < Hh and 0 <= c + dx < Ww) or bidcrop[a + dz, c + dx] \
                    or G["water"][Z, X] > -999 or not -1 <= int(G["ground"][Z, X]) - fl <= 0:
                continue
            front = blocks.get((x0 + c, fl + 1, z0 + a)) in glazed
            score = (not front, round(float(d_road[a, c])), (x0 + c - ux) ** 2 + (z0 + a - uz) ** 2)
            if best is None or score < best[0]:
                best = (score, a, c, name, dx, dz)
        if best is None:
            stats["shop_no_door"] = stats.get("shop_no_door", 0) + 1
            continue
        _, da, dc, dname, dx, dz = best
        for y in (fl + 1, fl + 2):
            blocks[(x0 + dc, y, z0 + da)] = air
            blocks[(x0 + dc + dx, y, z0 + da + dz)] = air          # nothing in the way just outside
        entry = (da - dz, dc - dx)
        if tags.get("name"):
            words, lines, cur = tags["name"].split(), [], ""
            for w_ in words:
                if cur and len(cur) + len(w_) + 1 > 15:
                    lines.append(cur)
                    cur = w_
                else:
                    cur = (cur + " " + w_).strip()
            SX, SZ = int(x0 + dc + dx), int(z0 + da + dz)
            blocks[(SX, fl + 3, SZ)] = P("dark_oak_wall_sign", facing=dname)
            G.setdefault("sign_texts", []).append((SX, int(fl) + 3, SZ, (lines + [cur])[:4]))
        if colour:                                                  # the brand's colour on this unit's fascia
            for a, c in np.argwhere(edge & (near == k)):
                if blocks.get((x0 + c, fl + 1, z0 + a)) in glazed or (a, c) == (da, dc):
                    blocks[(x0 + c, fl + 3, z0 + a)] = P(colour)
        # --- the room: clear it, then stands, counter, tables
        dist = np.hypot(zz - entry[0], xx - entry[1])
        keep = dist < 2.5                                           # clear floor inside the door
        ring = u & ndimage.binary_dilation(~u, structure=np.ones((3, 3), bool)) & ~keep
        for a, c in np.argwhere(ring):                              # nothing against the shop window
            if any(at(edge, a + d[1], c + d[0]) and blocks.get((x0 + c + d[0], fl + 1, z0 + a + d[1])) in glazed
                   for d in DIRS.values()):
                ring[a, c] = False
        free = u & ~ring
        aisle = np.zeros_like(u)
        if layout == "retail":
            core = u & ~ndimage.binary_dilation(~u, structure=np.ones((3, 3), bool), iterations=2) & ~keep
            long_x = np.ptp(np.nonzero(u)[1]) > np.ptp(np.nonzero(u)[0])
            p_, q_ = ((zz + z0), (xx + x0)) if long_x else ((xx + x0), (zz + z0))
            aisle = core & (p_ % 3 == 0) & (q_ % 7 != 0)
            stands = ring | aisle
        else:
            far = dist >= 0.6 * dist[u].max()
            stands = ring & far                                     # the bar / counter along the back
        if not bases:
            stands = np.zeros_like(u)
        walk = u & ~stands
        counter = set()
        if layout == "retail" and bases:                            # the till: two stands nearest the door
            cand = sorted((float(dist[a, c]), a, c) for a, c in np.argwhere(ring))[:2]
            counter = {(a, c) for _, a, c in cand}
        placed = 0
        for a, c in np.argwhere(stands):
            X, Z = x0 + c, z0 + a
            face = next((n_ for n_, d in DIRS.items() if at(walk, a + d[1], c + d[0])), None)
            if face is None:
                continue
            if (a, c) in counter:
                blocks[(X, fl + 1, Z)] = P("polished_andesite")
                blocks[(X, fl + 2, Z)] = P("heavy_weighted_pressure_plate", power=0) if placed % 2 == 0 else air
                placed += 1
                continue
            r = rng.random()
            if floor_things and r < 0.08:
                name = floor_things[rng.integers(len(floor_things))]
                blocks[(X, fl + 1, Z)] = P("barrel", facing="up", open="false") if name == "barrel" else \
                    P(name, facing=face) if name in ("smoker", "blast_furnace", "dispenser", "anvil", "loom",
                                                     "stonecutter") else \
                    P("grindstone", face="floor", facing=face) if name == "grindstone" else P(name)
                blocks[(X, fl + 2, Z)] = air
                continue
            blocks[(X, fl + 1, Z)] = base_block(P, bases[(a + c) % len(bases)] if cat == "carpet"
                                                else bases[int(aisle[a, c]) % len(bases)])
            blocks[(X, fl + 2, Z)] = air
            if tops and r < 0.22:
                name = tops[rng.integers(len(tops))]
                blocks[(X, fl + 2, Z)] = P("cake", bites=0) if name == "cake" else \
                    P("campfire", lit="true", facing=face, signal_fire="false", waterlogged="false") \
                    if name == "campfire" else P("lantern", hanging="false", waterlogged="false") \
                    if name == "lantern" else P("candle", candles=3, lit="true", waterlogged="false") \
                    if name == "candle" else P(name)
            elif items and r < 0.9:
                item_display(G, X, fl + 2, Z, items[rng.integers(len(items))], YAW[face])
                stats["shop_items"] = stats.get("shop_items", 0) + 1
        if layout != "retail":                                      # chairs, and tables between them
            core = walk & ~ndimage.binary_dilation(~u, structure=np.ones((3, 3), bool)) & ~keep
            for a, c in np.argwhere(core):
                X, Z = x0 + c, z0 + a
                if X % 3 == 0 and Z % 3 == 0 and at(core, a, c - 1) and at(core, a, c + 1):
                    if layout == "tables":
                        blocks[(X, fl + 1, Z)] = P("spruce_fence")
                        blocks[(X, fl + 2, Z)] = P("spruce_pressure_plate")
                        for dc_, f_ in ((-1, "west"), (1, "east")):
                            blocks[(X + dc_, fl + 1, Z)] = P("oak_stairs", facing=f_, half="bottom", shape="straight")
                    else:
                        blocks[(X, fl + 1, Z)] = P("quartz_stairs", facing="north", half="bottom", shape="straight")
                    walk[a, c] = False
        if cat == "vacant":
            for a, c in np.argwhere(ring)[::7]:
                blocks[(x0 + c, fl + 2, z0 + a)] = P("cobweb")
        for a, c in np.argwhere(walk):                              # hidden lights
            if (x0 + c) % 4 == 0 and (z0 + a) % 4 == 0:
                blocks.setdefault((x0 + c, fl + 2, z0 + a), P("light", level=14, waterlogged="false"))
        if u.sum() > 150:                                           # a big shop floor: open to the storey above
            for a, c in np.argwhere(part):                          # and its partitions go up with it
                for y in range(fl + 3, min(fl + 6, int(top[a, c]))):
                    blocks[(x0 + c, y, z0 + a)] = P("white_terracotta")
            for a, c in np.argwhere(u | ((ring | aisle) & (near == k))):
                if top[a, c] >= fl + 4:
                    blocks[(x0 + c, fl + 3, z0 + a)] = air
                    if top[a, c] >= fl + 5 and (x0 + c) % 4 == 0 and (z0 + a) % 4 == 0:
                        blocks[(x0 + c, fl + 4, z0 + a)] = P("light", level=14, waterlogged="false")
        stats["shop_units"] = stats.get("shop_units", 0) + 1
        stats.setdefault("shop_kinds", {})
        stats["shop_kinds"][cat] = stats["shop_kinds"].get(cat, 0) + 1


def units_by_building(osm, bid, buildings, E0, N1):
    """{building index: [(x, z, tags)]} from shop points (snapped to the nearest building within 6 m) and from
    buildings that are themselves tagged as a shop."""
    Hh, Ww = bid.shape
    iz, ix = ndimage.distance_transform_edt(bid == 0, return_indices=True)[1]
    out = {}
    for nd in osm["nodes"]:
        t = nd["tags"]
        if not (t.get("shop") or t.get("amenity") in SHOP_AMENITIES):
            continue
        x, z = int(nd["pt"][0] - E0), int(N1 - nd["pt"][1])
        if not (0 <= z < Hh and 0 <= x < Ww):
            continue
        bz, bx = iz[z, x], ix[z, x]
        if bid[bz, bx] and abs(bz - z) + abs(bx - x) <= 6:
            out.setdefault(int(bid[bz, bx]), []).append((x, z, t))
    tagged = [i for i, b in enumerate(buildings) if i and b and not b.get("part") and
              (b["tags"].get("shop") or b["tags"].get("amenity") in SHOP_AMENITIES)]
    for i, (cz, cx) in zip(tagged, ndimage.center_of_mass(bid > 0, bid, tagged) if tagged else []):
        t = buildings[i]["tags"]
        if cz == cz and not any(u[2].get("name") == t.get("name") for u in out.get(i, [])):
            out.setdefault(i, []).append((int(cx), int(cz), t))
    return out
