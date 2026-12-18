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
T["pizzeria"] = ("tables", ["bricks", "dark_oak_slab"], ["pumpkin_pie", "pumpkin_pie", "bread", "potion",
                                                        "mushroom_stew", "beetroot_soup", "cooked_beef",
                                                        "honey_bottle", "wheat"], ["cake", "lantern", "candle"],
                 ["smoker", "smoker", "barrel"])
T["books"] = ("retail", ["bookshelf"], ["book", "writable_book", "enchanted_book", "book", "map", "paper"],
              [], ["lectern", "chiseled_bookshelf", "cartography_table"])
T["general"] = T["gift"]
CATS = {"supermarket": "food", "convenience": "food", "kiosk": "food", "greengrocer": "food", "deli": "food",
        "frozen_food": "frozen", "bakery": "bakery", "butcher": "butcher", "alcohol": "alcohol",
        "doityourself": "tools", "hardware": "tools", "tool_hire": "tools", "repair": "tools",
        "pharmacy": "pharmacy", "chemist": "pharmacy", "e-cigarette": "alcohol",
        "clothes": "clothes", "charity": "clothes", "shoe_repair": "clothes", "dry_cleaning": "laundry",
        "laundry": "laundry", "gift": "gift", "jewelry": "jewelry", "music": "music", "hifi": "electronics",
        "computer": "electronics", "bicycle": "sports", "sports": "sports", "car_repair": "garage", "car": "garage",
        "boat": "boat", "carpet": "carpet", "furniture": "home", "houseware": "home", "kitchen": "home",
        "fireplace": "fireplace", "art": "art", "books": "books", "frame": "art", "vacant": "vacant",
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


WAITROSE_OPEN = [(x, z) for x in (3382, 3383) for z in (3428, 3438, 3439, 3440, 3441)] + [(3383, 3442)]
# shop fronts that are plain wall, not glazed: (x0, z0, x1, z1, panel block or None)
PLAIN = [(3375, 3420, 3423, 3445, "green_terracotta"), (3360, 3440, 3412, 3492, None)]


def plain_front(x, z):
    """None if the cell's shop window stays; else the panel block for this cell, or "" for bare wall."""
    for bx0, bz0, bx1, bz1, panel in PLAIN:
        if bx0 <= x <= bx1 and bz0 <= z <= bz1:
            return panel if panel and (x + z) % 6 in (1, 2, 3) else ""
    return None


# shops whose real doors are known: (name, map point, {doors: where they are, plain: no shop window})
SPECIAL = [
    # The Edit, 57 Church Street (estimated unit, see EXTRA): its door on the Church Street front, not round the side
    ("The Edit", (3436, 3431), {"force_doors": [(3433, 3429, "north")], "r": 10, "extent": (3430, 3428, 3440, 3443)}),
    # Alto Lounge, 30-32A Church Street (Henley Standard, Nov 2026; the user's photo after the Dec 2026 refit):
    # mustard-yellow window frames and fascia across both units; the wall between them is opened (houses.JOINS)
    ("Alto Lounge", (3296, 3386), {"front": "yellow_terracotta", "fascia": "yellow_concrete", "r": 20}),
    # Fourbears Books, Prospect Street (the user's photo): white fascia, dark blue-grey shopfront, a library inside
    # It isn't on the map: placed by its number, 23, two doors up from no. 21 in the long row (an estimate).
    ("Fourbears Books", (3534, 3321), {"front": "cyan_terracotta", "fascia": "white_concrete",
                                       "extent": (3520, 3319, 3560, 3323)}),
    # Papa Gee, Prospect Street (the user's photo): bright red shopfront, black fascia, pizzeria and ristorante
    ("Papa Gee", (3476, 3369), {"cat": "pizzeria", "front": "red_concrete", "fascia": "black_concrete",
                                "sign": "Papa Gee Pizzeria & Ristorante"}),
    # Waitrose, Church Street (the user, and their photo of the street face): brown brick to the road with green
    # picture panels (PLAIN below) and the main entrance at its west end by the alley; the exit is onto that
    # narrow alley down the west side, which is the way through from the car park to the street. The map's
    # outline is built as wings: the street-face block is its own wing with a one-block skin wing round it, so
    # the entrance and the way through to the main floor are cut by hand ("open").
    ("Waitrose", (3395, 3433), {"r": 3, "force_doors": [(3382, 3429, "north"), (3383, 3429, "north")],
                                "sign_out": 2, "labels": ["Entrance"], "open": WAITROSE_OPEN, "lintel": [(3382, 3428), (3383, 3428)],
                                "clear": [(3382, 3437)]}),
    ("Waitrose", (3386, 3453), {"doors": [(3370, 3462, "Exit")], "plain": True, "open": WAITROSE_OPEN,
                                "clear": [(3382, 3442)],
                                # the whole block east of the alley, bar the funeral director's corner
                                "claim": [(3378, 3400, 3401, 3500), (3402, 3441, 3430, 3500)]}),
]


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


def fit(G, P, blocks, inside, edge, bidcrop, x0, z0, fl, units, d_road, h, stats, top, blocked, seen=None):
    """Fit out the ground floor (fl + 1 and fl + 2 are the room) for `units`: [(x, z, tags)], world coords.
    seen: the fascia colour recorded from Street View, which beats the brand's usual one in a one-shop building
    (in a parade it is one shop's colour, not every unit's)."""
    Hh, Ww = inside.shape
    rng = np.random.default_rng(h % (2 ** 32))
    inner = inside & ~edge & ~blocked                       # blocked: a passage through the building
    if inner.sum() < 6:
        return
    zz, xx = np.mgrid[0:Hh, 0:Ww]
    near = np.argmin([(xx + x0 - ux) ** 2 + (zz + z0 - uz) ** 2 for ux, uz, _ in units], axis=0)
    for k, (ux, uz, tags) in enumerate(units):               # floor a known shop really has: (x0, z0, x1, z1)
        for n_, (sx, sz), v in SPECIAL:
            if n_ == tags.get("name") and abs(sx - ux) + abs(sz - uz) < v.get("r", 80) and v is next(
                    v2 for n2, (sx2, sz2), v2 in SPECIAL if n2 == n_ and abs(sx2 - ux) + abs(sz2 - uz) < v2.get("r", 80)):
                for bx0, bz0, bx1, bz1 in v.get("claim", []):
                    near[(xx + x0 >= bx0) & (xx + x0 <= bx1) & (zz + z0 >= bz0) & (zz + z0 <= bz1)] = k
                if "extent" in v:                             # one unit of a row whose other shops aren't mapped
                    bx0, bz0, bx1, bz1 = v["extent"]
                    near[(near == k) & ~((xx + x0 >= bx0) & (xx + x0 <= bx1) & (zz + z0 >= bz0) & (zz + z0 <= bz1))] = -1
    # partition walls where two units meet
    part = np.zeros_like(inner)
    part[:, :-1] |= inner[:, :-1] & inner[:, 1:] & (near[:, :-1] != near[:, 1:])
    part[:-1, :] |= inner[:-1, :] & inner[1:, :] & (near[:-1, :] != near[1:, :])
    for a, c in np.argwhere(part):
        blocks[(x0 + c, fl + 1, z0 + a)] = blocks[(x0 + c, fl + 2, z0 + a)] = P("white_terracotta")
    glazed = (P("glass"), P("dark_oak_planks"))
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
        special = next((v for n_, (sx, sz), v in SPECIAL if n_ == tags.get("name")
                        and abs(sx - ux) + abs(sz - uz) < v.get("r", 80)), {})
        cat = special.get("cat") or category(tags)
        layout, bases, items, tops, floor_things = T[cat]
        colour = special.get("fascia") or (seen if len(units) == 1 else None) or brand_colour(tags)
        if special.get("front"):                                    # the shopfront's frame in its own colour
            for a, c in np.argwhere(edge & (near == k)):
                for y in (fl + 1, fl + 2):
                    if blocks.get((x0 + c, y, z0 + a)) == P("dark_oak_planks"):
                        blocks[(x0 + c, y, z0 + a)] = P(special["front"])
            glazed = glazed + (P(special["front"]),)
        # --- the doorways: a straight bit of this unit's outside wall with level ground outside. One on the
        # glazed front nearest the road, or one at each place a known shop really has them (SPECIAL).

        def cand(a, c, slack=0):
            """(facing, dx, dz) if the wall cell can be a doorway. slack 1 also takes a corner of a zigzag wall
            (streets at an angle to the grid) and a one-block step at the door."""
            if not at(edge, a, c) or blocked[a, c]:
                return None
            outs = [(n_, d) for n_, d in DIRS.items() if not at(inside, a + d[1], c + d[0])]
            if len(outs) != 1 and not (slack and outs):
                return None
            for name, (dx, dz) in outs:
                X, Z = x0 + c + dx, z0 + a + dz
                if at(u, a - dz, c - dx) and 0 <= a + dz < Hh and 0 <= c + dx < Ww and not bidcrop[a + dz, c + dx] \
                        and G["water"][Z, X] == -999 and -1 - slack <= int(G["ground"][Z, X]) - fl <= slack:
                    return name, dx, dz
            return None
        doors = [(z_ - z0, x_ - x0, f_) + DIRS[f_] for x_, z_, f_ in special.get("force_doors", [])]
        for target in special.get("doors", [] if doors else [None]):
            best = None
            for slack in (0, 1):
                for a, c in np.argwhere(edge):
                    v = cand(a, c, slack)
                    if v is None or any(abs(a - d[0]) + abs(c - d[1]) < 6 for d in doors):
                        continue
                    front = blocks.get((x0 + c, fl + 1, z0 + a)) in glazed
                    score = ((x0 + c - target[0]) ** 2 + (z0 + a - target[1]) ** 2,) if target else \
                        (slack, not front, round(float(d_road[a, c])), (x0 + c - ux) ** 2 + (z0 + a - uz) ** 2)
                    if best is None or score < best[0]:
                        best = (score, a, c) + v
            if best:
                doors.append(best[1:])
        if not doors:
            stats["shop_no_door"] = stats.get("shop_no_door", 0) + 1
            G.setdefault("shop_audit", []).append({"name": tags.get("name"), "cat": cat, "at": [int(ux), int(uz)],
                                                   "doors": []})
            continue
        if special.get("plain"):                                    # a plain wall, not a shop window
            for a, c in np.argwhere(edge & (near == k)):
                if blocks.get((x0 + c, fl + 1, z0 + a)) in glazed:
                    for y in (fl + 1, fl + 2, fl + 3):
                        blocks.pop((x0 + c, y, z0 + a), None)
                    if special.get("panels") and (x0 + c + z0 + a) % 6 in (1, 2, 3):   # picture panels in the brick
                        blocks[(x0 + c, fl + 1, z0 + a)] = blocks[(x0 + c, fl + 2, z0 + a)] = P(special["panels"])
        # shop windows only on the walls with a door in them: the sides and back are plain wall
        faces = {d[2] for d in doors}
        for a, c in np.argwhere(edge & (near == k)):
            if blocks.get((x0 + c, fl + 1, z0 + a)) in glazed and not any(
                    n_ in faces for n_, d in DIRS.items() if not at(inside, a + d[1], c + d[0])):
                for y in (fl + 1, fl + 2, fl + 3):
                    blocks.pop((x0 + c, y, z0 + a), None)
        door_cells, audit_doors = set(), []
        wood = "birch_door" if u.sum() > 150 else "dark_oak_door"
        for da, dc, dname, dx, dz in doors:
            leaves = [(da, dc, "left")]
            a2, c2 = da + dx, dc - dz                               # the cell to the right, seen from inside
            if u.sum() > 150 and cand(a2, c2) == (dname, dx, dz):   # big shops: double doors
                leaves.append((a2, c2, "right"))
            for a, c, hinge in leaves:
                door_cells.add((a, c))
                for y, half in ((fl + 1, "lower"), (fl + 2, "upper")):   # real doors, left open
                    blocks[(x0 + c, y, z0 + a)] = P(wood, facing=dname, half=half, hinge=hinge, open="true",
                                                    powered="false")
                    blocks[(x0 + c + dx, y, z0 + a + dz)] = air     # nothing in the way just outside
                blocks[(x0 + c, fl + 3, z0 + a)] = P(colour or "black_concrete")
            audit_doors.append([int(x0 + dc), int(z0 + da), int(dx), int(dz)])
            if tags.get("name"):
                words, lines, cur = (special.get("sign") or tags["name"]).split(), [], ""
                for w_ in words:
                    if cur and len(cur) + len(w_) + 1 > 15:
                        lines.append(cur)
                        cur = w_
                    else:
                        cur = (cur + " " + w_).strip()
                label = (special.get("labels") or [t_[2] for t_ in special.get("doors", []) if len(t_) > 2])[
                    len(audit_doors) - 1:][:1]
                so = special.get("sign_out", 1)
                if (da, dc) != doors[0][:2] and "force_doors" in special:
                    continue                                        # one sign over a hand-placed pair
                SX, SZ = int(x0 + dc + dx * so), int(z0 + da + dz * so)
                if so > 1:
                    G.setdefault("shop_open", {})[(SX, int(fl) + 3, SZ)] = ("dark_oak_wall_sign", dname)
                blocks[(SX, fl + 3, SZ)] = P("dark_oak_wall_sign", facing=dname)
                G.setdefault("sign_texts", []).append((SX, int(fl) + 3, SZ, (lines + [cur])[:3 if label else 4] + label))
        da, dc, dname, dx, dz = doors[0]
        entry = (da - dz, dc - dx)
        if colour:                                                  # the brand's colour on this unit's fascia
            for a, c in np.argwhere(edge & (near == k)):
                if blocks.get((x0 + c, fl + 1, z0 + a)) in glazed or (a, c) in door_cells:
                    blocks[(x0 + c, fl + 3, z0 + a)] = P(colour)
        # --- the room: clear it, then stands, counter, tables
        dist = np.hypot(zz - entry[0], xx - entry[1])
        keep = np.zeros_like(u)                                     # clear floor inside each door
        for a, c, _, ddx, ddz in doors:
            keep |= np.hypot(zz - (a - ddz), xx - (c - ddx)) < 2.5
        for x_, z_ in special.get("clear", []):                     # and at a way through to the next wing
            keep |= np.hypot(zz - (z_ - z0), xx - (x_ - x0)) < 2.5
        for x_, z_ in special.get("open", []):                      # cut through walls, whichever wing they are
            G.setdefault("shop_open", {})[(x_, int(fl) + 1, z_)] = G["shop_open"][(x_, int(fl) + 2, z_)] = "air"
            if (x_, z_) in special.get("lintel", []):
                G["shop_open"][(x_, int(fl) + 3, z_)] = colour or "black_concrete"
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
        if not bases or u.sum() <= 12:                         # a tiny unit: keep its floor clear
            stands = np.zeros_like(u)
        # chairs, and tables between them
        furn = {}
        if layout != "retail":
            core = u & ~stands & ~ndimage.binary_dilation(~u, structure=np.ones((3, 3), bool)) & ~keep
            for a, c in np.argwhere(core):
                if (x0 + c) % 3 == 0 and (z0 + a) % 3 == 0 and at(core, a, c - 1) and at(core, a, c + 1):
                    if layout == "tables":
                        furn[(a, c)] = "table"
                        furn[(a, c - 1)], furn[(a, c + 1)] = "west", "east"
                    else:
                        furn[(a, c)] = "seat"
        # every bit of floor must be reachable from a door: take out whatever stands in the way
        solid = stands.copy()
        for a, c in furn:
            solid[a, c] = True
        seeds = [(a - ddz, c - ddx) for a, c, _, ddx, ddz in doors] + \
                [(z_ - z0, x_ - x0) for x_, z_ in special.get("clear", []) if at(u, z_ - z0, x_ - x0)]
        for _ in range(400):
            lab, _n = ndimage.label(u & ~solid)
            ok = np.isin(lab, [lab[a, c] for a, c in seeds if lab[a, c]])
            cut = u & ~solid & ~ok
            if not cut.any() or not ok.any():
                break
            prev, todo, hit = {}, [tuple(v) for v in np.argwhere(ok)], None
            seen_ = set(todo)
            while todo and hit is None:                             # breadth-first out from the reachable floor
                nxt = []
                for a, c in todo:
                    for d in DIRS.values():
                        n2 = (a + d[1], c + d[0])
                        if at(u, *n2) and n2 not in seen_:
                            seen_.add(n2)
                            prev[n2] = (a, c)
                            if cut[n2]:
                                hit = n2
                                break
                            nxt.append(n2)
                    if hit:
                        break
                todo = nxt
            if hit is None:
                break
            while hit in prev:                                      # clear the way back
                solid[hit] = stands[hit] = False
                furn.pop(hit, None)
                hit = prev[hit]
        walk = u & ~solid
        counter = set()
        if layout == "retail" and bases:                            # the till: two stands nearest the door
            near_door = sorted((float(dist[a, c]), a, c) for a, c in np.argwhere(ring))[:2]
            counter = {(a, c) for _, a, c in near_door}
        placed = 0
        for a, c in np.argwhere(stands):
            X, Z = x0 + c, z0 + a
            face = next((n_ for n_, d in DIRS.items() if at(walk, a + d[1], c + d[0])), None)
            if face is None:                                        # boxed in by other stands: a plain plinth
                blocks[(X, fl + 1, Z)] = base_block(P, bases[0])
                blocks[(X, fl + 2, Z)] = air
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
                    P("grindstone", face="floor", facing=face) if name == "grindstone" else \
                    P("lectern", facing=face, has_book="true", powered="false") if name == "lectern" else P(name)
                blocks[(X, fl + 2, Z)] = air
                if name == "smoker" and cat == "pizzeria":           # the pizza oven: lit, in a brick chimney
                    blocks[(X, fl + 1, Z)] = P("smoker", facing=face, lit="true")
                    blocks[(X, fl + 2, Z)] = P("bricks")
                continue
            blocks[(X, fl + 1, Z)] = base_block(P, bases[(a + c) % len(bases)] if cat == "carpet"
                                                else bases[int(aisle[a, c]) % len(bases)])
            blocks[(X, fl + 2, Z)] = air
            if cat == "books" and not aisle[a, c]:                 # books to the ceiling round the walls
                blocks[(X, fl + 2, Z)] = P("bookshelf")
                if top[a, c] > fl + 4 and blocks.get((X, fl + 3, Z)) is None and u.sum() > 150:
                    blocks[(X, fl + 3, Z)] = P("bookshelf")
                continue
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
        for (a, c), what in furn.items():
            X, Z = x0 + c, z0 + a
            if what == "table":
                blocks[(X, fl + 1, Z)] = P("spruce_fence", north="false", south="false", east="false", west="false")     # a table leg
                cloths = ("red_carpet", "white_carpet", "green_carpet")   # a pizzeria's tricolour tablecloths
                blocks[(X, fl + 2, Z)] = P(cloths[(X // 3 + Z // 3) % 3]) if cat == "pizzeria" else \
                    P("spruce_pressure_plate")
            elif what == "seat":
                blocks[(X, fl + 1, Z)] = P("quartz_stairs", facing="north", half="bottom", shape="straight")
            else:
                blocks[(X, fl + 1, Z)] = P("oak_stairs", facing=what, half="bottom", shape="straight")
        if cat == "vacant":
            for a, c in np.argwhere(ring)[::7]:
                blocks[(x0 + c, fl + 3 if top[a, c] > fl + 3 else fl + 2, z0 + a)] = P("cobweb")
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
        G.setdefault("shop_audit", []).append({
            "name": tags.get("name"), "cat": cat, "at": [int(ux), int(uz)], "fl": int(fl), "doors": audit_doors,
            "cells": [[int(x0 + c), int(z0 + a)] for a, c in np.argwhere(u)]})
        stats.setdefault("shop_kinds", {})
        stats["shop_kinds"][cat] = stats["shop_kinds"].get(cat, 0) + 1


# shops the map doesn't have: (x, z, tags)
EXTRA = [(3534, 3321, {"shop": "books", "name": "Fourbears Books"}),
         (3395, 3433, {"shop": "supermarket", "name": "Waitrose"}),   # the street-face wing of the store
         # Alto Lounge took over no. 30 Church Street (the old Thames Hospice shop) next door; reopened 16 Dec 2026
         (3290, 3388, {"amenity": "restaurant", "name": "Alto Lounge", "brand": "Lounges"}),
         # The Edit, womenswear, moved from 2A Prospect Street to 57 Church Street in 2026 (its own site). The map
         # has no unit for 57: estimated as the east half of the 20 m frontage Cadeaux had to itself (odd numbers
         # rise eastward here: Waitrose is 51, the office at 59 is just east)
         (3436, 3431, {"shop": "clothes", "name": "The Edit", "addr:housenumber": "57", "addr:street": "Church Street"})]
# map points for businesses no longer in that ground-floor unit
GONE = {"Asian Rose Massage"}   # its point is in no. 30, now Alto Lounge's
# shops that have changed hands since the map was drawn: old name, or (number, street word), -> what is there now
NOW = {
    # Slowtime Mondays, menswear, opened Oct 2026 in The Edit's old unit (Henley Standard, rdg.today)
    ("2a", "prospect"): {"shop": "clothes", "name": "Slowtime Mondays", "addr:housenumber": "2A",
                         "addr:street": "Prospect Street"},
    # Berkshire Vapers closed Nov 2025; Casa 35, a Mediterranean deli, takes the unit (B Radio, Nov 2026)
    "Berkshire Vapers": {"shop": "deli", "name": "Casa 35"},
}


def addr_key(t):
    """(house number, first word of the street): "Church Rd" and "Church Road" match"""
    n, st = t.get("addr:housenumber"), t.get("addr:street")
    return (n.lower(), st.split()[0].lower()) if n and st else None


def units_by_building(osm, bid, buildings, E0, N1):
    """{building index: [(x, z, tags)]} from shop points (snapped to the nearest building within 6 m) and from
    buildings that are themselves tagged as a shop."""
    Hh, Ww = bid.shape
    iz, ix = ndimage.distance_transform_edt(bid == 0, return_indices=True)[1]
    out = {}
    addr = {}
    for i, b in enumerate(buildings):
        if i and b and not b.get("part") and addr_key(b["tags"]):
            addr.setdefault(addr_key(b["tags"]), []).append(i)
    for nd in osm["nodes"] + [{"tags": t_, "pt": (x_ + E0, N1 - z_)} for x_, z_, t_ in EXTRA]:
        t = nd["tags"]
        t = NOW.get(t.get("name")) or NOW.get(addr_key(t)) or t
        if not (t.get("shop") or t.get("amenity") in SHOP_AMENITIES) or t.get("name") in GONE:
            continue
        x, z = int(nd["pt"][0] - E0), int(N1 - nd["pt"][1])
        if not (0 <= z < Hh and 0 <= x < Ww):
            continue
        bz, bx = iz[z, x], ix[z, x]
        own = addr.get(addr_key(t))
        if own:            # the building with the shop's own number and street, if it's close by
            near = bid[max(0, z - 15):z + 16, max(0, x - 15):x + 16]
            hit = [i for i in own if (near == i).any()]
            if hit:
                out.setdefault(hit[0], []).append((x, z, t))
                continue
        if bid[bz, bx] and abs(bz - z) + abs(bx - x) <= 6:
            out.setdefault(int(bid[bz, bx]), []).append((x, z, t))
    tagged = [i for i, b in enumerate(buildings) if i and b and not b.get("part") and
              (b["tags"].get("shop") or b["tags"].get("amenity") in SHOP_AMENITIES)]
    for i, (cz, cx) in zip(tagged, ndimage.center_of_mass(bid > 0, bid, tagged) if tagged else []):
        t = NOW.get(buildings[i]["tags"].get("name")) or buildings[i]["tags"]
        if cz == cz and not any(u[2].get("name") == t.get("name") for u in out.get(i, [])):
            out.setdefault(i, []).append((int(cx), int(cz), t))
    return out
