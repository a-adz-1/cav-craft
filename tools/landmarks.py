"""Caversham's landmark buildings, built from their photos (tools/look.py <osm id> makes a reference sheet).

Each entry overrides the house builder for that OSM building: wall and roof materials, stone dressings
(quoins and string courses), window style, and extra parts: a tower (battlemented, spired or with a copper
cupola) standing where the LiDAR surface is highest, and colonnades. All plain Minecraft blocks.
"""
import numpy as np

# walls/roof use the names in houses.WALLS / houses.ROOFS
LANDMARKS = {
    # Emmer Green water tower: built by features.structures instead
    "w171331924": {"name": "water tower", "skip": True},
    # St Peter's, Church Road: knapped flint with stone dressings, old red clay tiles, square west tower with
    # string courses, belfry lancets and a battlemented parapet
    "w139149858": {"name": "St Peter's Church", "walls": "flint", "roof": "red_tile", "dress": "stone_bricks",
                   "windows": "lancet", "band": 5,
                   "tower": {"size": 5, "top": "battlement", "walls": "andesite", "dress": "stone_bricks"}},
    # Caversham Library, Church Street/Hemdean Road (1907): red brick and Bath-stone bands, big mullioned
    # windows, Dutch gables, clock tower with a green copper cupola
    "w140485466": {"name": "Caversham Library", "walls": "red_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "tall", "band": 4,
                   "tower": {"size": 4, "top": "cupola", "walls": "bricks", "dress": "smooth_sandstone",
                             "extra": -4}},
    # Caversham Baptist Church, Prospect Street: red brick with buff bands, tall lancets, gabled tower
    "w139051670": {"name": "Caversham Baptist Church", "walls": "red_brick", "roof": "slate",
                   "dress": "smooth_sandstone", "windows": "lancet", "band": 4,
                   "tower": {"size": 4, "top": "pyramid", "walls": "bricks", "dress": "smooth_sandstone"}},
    # Caversham Heights Methodist Church, Highmoor Road (street photos): red brick with stone bands, a tall
    # dark plain-tile roof, a square corner tower with a louvred belfry and a tiled spire
    "w139821746": {"name": "Caversham Heights Methodist Church", "walls": "red_brick", "roof": "dark_tile",
                   "dress": "smooth_sandstone", "windows": "lancet", "band": 5,
                   "tower": {"size": 5, "top": "spire", "walls": "bricks", "dress": "smooth_sandstone", "extra": -6}},
    # St Andrew's, Albert Road (1910; Commons photo): brown rubble stone with pale stone dressings, a big
    # traceried gable window, a small bellcote on the gable, grey roof
    "w141175173": {"name": "St Andrew's Church", "walls": "buff_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "lancet",
                   "tower": {"size": 2, "top": "pyramid", "walls": "mud_bricks", "dress": "smooth_sandstone", "extra": 1}},
    # St John the Baptist, Gosbrook Road (behind railings): red and grey brick
    "w138758862": {"name": "St John the Baptist", "walls": "red_brick", "roof": "slate", "dress": "stone_bricks",
                   "windows": "lancet"},
    # The Fox and Hounds, Gosbrook Road: red brick, brown tile, black-and-white Tudor gable, black pub fascia
    # with gold lettering over white-framed windows
    "w137356792": {"name": "The Fox and Hounds", "walls": "red_brick", "roof": "brown_tile", "dress": "bricks",
                   "windows": "house", "shopfront": "black_concrete", "tudor_gable": True},
    # The White Horse, Emmer Green: red brick, old tile, green signboard fascia
    "w160047093": {"name": "The White Horse", "walls": "red_brick", "roof": "red_tile", "dress": "bricks",
                   "windows": "house", "shopfront": "green_concrete"},
    # The Black Horse, Kidmore End Road
    "w171190554": {"name": "The Black Horse", "walls": "white_render", "roof": "red_tile", "dress": "bricks",
                   "windows": "house", "shopfront": "black_concrete"},
    # Reading Rowing Club: white-clad boathouse, shallow slate roof, boat bays to the river
    "w136161988": {"name": "Reading Rowing Club", "walls": "white_render", "roof": "slate", "dress": "white_concrete",
                   "windows": "house", "shopfront": "blue_concrete"},
    # Caversham Hall (civic): red brick
    "w138758857": {"name": "Caversham Hall", "walls": "red_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "tall", "band": 4},
    # Caversham Court riverside gazebo: brick-and-flint chequer below, red brick room above with leaded
    # windows, pyramid clay-tile roof with a weathervane
    "w139149993": {"name": "Caversham Court gazebo", "walls": "red_brick", "roof": "red_tile", "dress": "andesite",
                   "windows": "house", "roof_kind": "hip", "band": 2, "vane": True},
    # Reading Canoe Club boathouse on The Warren
    "w139149866": {"name": "Reading Canoe Club", "walls": "timber", "roof": "slate", "dress": None,
                   "windows": "house", "shopfront": "green_concrete"},
    # St Barnabas, Emmer Green (1924): red brick, dark plain-tile roof, big traceried west window, bellcote
    "w155061436": {"name": "St Barnabas Emmer Green", "walls": "red_brick", "roof": "dark_tile", "dress": "bricks",
                   "windows": "lancet",
                   "tower": {"size": 2, "top": "pyramid", "walls": "bricks", "dress": "bricks", "extra": 2}},
    # Our Lady and St Anne, South View Avenue: red brick with stone dressings, tall battlemented tower
    # with paired belfry lancets
    "w137356789": {"name": "Our Lady and St Anne", "walls": "red_brick", "roof": "dark_tile",
                   "dress": "smooth_sandstone", "windows": "lancet", "band": 6,
                   "tower": {"size": 4, "top": "battlement", "walls": "bricks", "dress": "smooth_sandstone",
                             "extra": 4}},
    # Caversham Methodist Church, Ardler Road: red brick, stone-capped buttresses, battlemented tower
    "w552926965": {"name": "Caversham Methodist Church", "walls": "red_brick", "roof": "dark_tile",
                   "dress": "smooth_sandstone", "windows": "lancet",
                   "tower": {"size": 3, "top": "battlement", "walls": "bricks", "dress": "bricks", "extra": 3}},
    # Fry's Island: Caversham Boat Services' white weatherboarded clubhouse with a black-and-white gable,
    # and the Island Bohemian Club
    "w32781426": {"name": "Caversham Boat Services", "walls": "white_render", "roof": "slate", "dress": "spruce_planks",
                  "windows": "house", "tudor_gable": True, "roof_kind": "gable"},
    "w32781427": {"name": "Island Bohemian Club", "walls": "white_render", "roof": "slate", "dress": None,
                  "windows": "house", "roof_kind": "gable"},
    # Caversham Wharf and Regents Riverside: yellow stock-brick riverside flats with slate roofs, turrets and
    # balconies
    "w556518929": {"name": "Caversham Wharf", "walls": "sandstone", "roof": "slate", "dress": "smooth_quartz",
                   "windows": "tall", "roof_kind": "hip", "band": 3},
    "w136161991": {"name": "Regents Riverside", "walls": "sandstone", "roof": "slate", "dress": "smooth_quartz",
                   "windows": "tall", "roof_kind": "hip", "band": 3},
    # Queen Anne's School (Historic England list entry 1155905, school and press photos, aerial): Waterhouse's
    # 1870s red brick house with stone quoins and dressings, steep coped gables, tall grouped chimneys and slate
    # roofs, the south front deep in ivy; a buttressed chapel; at the Peppard Road end a stone bay under a
    # balustrade between two domed brick turrets. Wings of the same red brick and slate round the quad behind.
    "w160826605": {"name": "Queen Anne's School", "walls": "red_brick", "roof": "slate", "roof_kind": "hip",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.4, "stacks": 14,
                   "gables": {"sides": ["south", "west", "east"], "width": 7},
                   # Bloomfield's chapel at the east end of the front (aerial view; photos): one tall storey,
                   # big pointed windows between buttresses, its own slate gable roof, no ivy
                   "parts": [{"at": [3776, 3078], "name": "Queen Anne's School (chapel)", "roof_kind": "gable",
                              "windows": "lancet", "ivy": 0, "stacks": 0, "church": True}],
                   "tower": {"size": 3, "top": "cupola", "walls": "bricks", "dress": "smooth_sandstone", "extra": -2}},
    # Grace Church (the old Emmer Green chapel), Peppard Road (Commons photos): a small white-rendered chapel
    # with lancets, a slate roof and a white battlemented tower at its west end
    "w163753722": {"name": "Grace Church Caversham", "walls": "white_render", "roof": "slate", "dress": "white_concrete",
                   "windows": "lancet",
                   "tower": {"size": 3, "top": "battlement", "walls": "white_concrete", "dress": "white_concrete"}},
    # New Testament Church of God, Church Street (Mapillary): the old cinema, cream render with a pedimented
    # parapet, flat roof
    "w140485594": {"name": "New Testament Church Of God", "walls": "cream_render", "roof": "flat",
                   "dress": "smooth_quartz", "windows": "house", "band": 4, "parapet": "sandstone_wall"},
    # Miller & Carter (The Grosvenor), Kidmore Road (Street View): a 1920s roadhouse whose centre block is
    # painted charcoal with white sash windows and a gold name board, red-brick wings either side, red-brown
    # clay plain-tile hipped roofs, brick stacks
    "w150801312": {"name": "Miller & Carter", "walls": "painted_grey",
                   "wings": {"walls": "red_brick", "centre": 0.35},
                   "roof": "clay_tile", "roof_kind": "hip", "eave": 7, "dress": "bricks", "stacks": 10,
                   "shopfront": "gray_concrete", "sign_only": True, "sign_colour": "yellow", "windows": "sash",
                   "gables": {"sides": ["east"], "width": 9, "depth": 5, "count": 1, "cope": "smooth_quartz",
                              "sign": ["Miller &", "Carter", "Steakhouse"]}},
    # Reading Crematorium, All Hallows Road (Commons photos; 1932): red brick with brick quoins, red clay
    # tiled roofs, a lead-covered dome with a lantern over the chapel
    "w80222820": {"name": "Reading Crematorium", "walls": "red_brick", "roof": "red_tile", "roof_kind": "hip",
                  "dress": "bricks", "windows": "tall", "band": 4,
                  "tower": {"size": 5, "top": "cupola", "walls": "bricks", "dress": "smooth_sandstone", "extra": -3}},
    # Caversham Grove, now Highdown School (Historic England list entry 1157071; hidden from the road): early
    # C18 house extended by Norman Shaw 1878-80 in Queen Anne style. Red brick, stucco string at first floor,
    # stone eaves cornice, sash windows, tiled hipped roof with gabled dormers; Shaw's wing ("Manor House") the same.
    "w153747654": {"name": "Caversham Grove (Highdown School)", "walls": "red_brick", "roof": "red_tile",
                   "roof_kind": "hip", "dress": "smooth_quartz", "windows": "tall", "band": 3, "stacks": 10,
                   "gables": {"sides": ["south", "east"], "width": 3, "depth": 2}},
    "w1252277450": {"name": "Highdown School (Manor House)", "walls": "red_brick", "roof": "red_tile",
                    "roof_kind": "hip", "dress": "smooth_quartz", "windows": "tall", "band": 3, "stacks": 10},
    "w160826967": {"name": "Queen Anne's School (west wing)", "walls": "red_brick", "roof": "slate", "roof_kind": "gable",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.2, "stacks": 14},
    "w160826802": {"name": "Queen Anne's School (north wing)", "walls": "red_brick", "roof": "slate", "roof_kind": "gable",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.2, "stacks": 14},
    "w160826927": {"name": "Queen Anne's School (quad wing)", "walls": "red_brick", "roof": "slate", "roof_kind": "gable",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.25, "stacks": 14},
    "w160826742": {"name": "Queen Anne's School (quad wing)", "walls": "red_brick", "roof": "slate", "roof_kind": "gable",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.2, "stacks": 14},
    "w160826707": {"name": "Queen Anne's School (north range)", "walls": "red_brick", "roof": "slate", "roof_kind": "gable",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.1, "stacks": 14},
    "w160826633": {"name": "Queen Anne's School (octagon)", "walls": "red_brick", "roof": "slate", "roof_kind": "hip",
                   "dress": "smooth_sandstone", "windows": "tall", "band": 4, "ivy": 0.15, "stacks": 14},
    # Travellers Rest, Henley Road: dark brown tile roof, black-and-white Tudor gables and dormers, brick
    # chimneys, red parasols
    "w161702612": {"name": "Travellers Rest", "walls": "red_brick", "roof": "brown_tile", "dress": "bricks",
                   "windows": "house", "tudor_gable": True, "shopfront": "red_concrete", "roof_kind": "hip"},
    # The Last Crumb (once the Prince of Wales), Prospect Street: now painted dark grey (Street View), slate
    "w156146312": {"name": "The Last Crumb", "walls": "painted_grey", "roof": "slate", "dress": "black_concrete",
                   "windows": "house", "shopfront": "gray_concrete", "roof_kind": "gable"},
    # 2-4 Church Street (listed; Spice Oven): white stucco front with a big dark fascia, clay tile roof with
    # dormers and chimneys (Street View); one straight ridge, as the ragged outline gave it lumpy hips
    "w665688891": {"name": "2-4 Church Street", "walls": "white_render", "roof": "clay_tile", "dress": None,
                   "windows": "house", "shopfront": "black_concrete", "roof_kind": "gable"},
    # 14A and 22 Church Street (Street View): a Victorian pair in brown-grey brick with stone dressings, slate
    # roof, a stone-coped gable each to the street, shops below
    "w140485601": {"name": "14A Church Street", "walls": "buff_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "house", "shopfront": "black_concrete", "roof_kind": "hip",
                   "gables": {"sides": ["south"], "width": 5, "depth": 3, "count": 1, "cope": "smooth_sandstone"}},
    "w697854207": {"name": "22 Church Street", "walls": "buff_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "house", "roof_kind": "hip",
                   "gables": {"sides": ["south"], "width": 7, "depth": 4, "count": 1, "cope": "smooth_sandstone"}},
    # Telephone Exchange, 15 Church Street (Street View): a three-storey red brick block with a row of dormers
    # in a brown tiled roof, tall sashes, white painted dressings; the older brick range beside it the same
    "w77508252": {"name": "Telephone Exchange", "walls": "red_brick", "roof": "brown_tile", "dress": "smooth_quartz",
                  "windows": "tall", "roof_kind": "hip", "eave": 9,
                  "gables": {"sides": ["north"], "width": 3, "depth": 2, "cope": "mud_bricks"}},
    # the old chapel, Gosbrook Road (Street View): red brick, slate, its tall gable to the street with a round
    # window, stone-dressed arched doorway; offices behind
    "w137356908": {"name": "Gosbrook Road chapel", "walls": "red_brick", "roof": "slate", "dress": "smooth_sandstone",
                   "windows": "lancet", "roof_kind": "hip", "eave": 7,
                   "gables": {"sides": ["north"], "width": 9, "depth": 3, "count": 1, "cope": "smooth_sandstone"}},
    # Red Cow, Star Road: low red brick cottage pub, tile roof, gabled porches
    "w137733621": {"name": "Red Cow", "walls": "red_brick", "roof": "dark_tile", "dress": "bricks",
                   "windows": "house", "shopfront": "red_concrete", "roof_kind": "gable"},
    # Old Grove House, Emmer Green (St Barnabas Road): Victorian flint-and-red-brick house, three steep
    # tiled gables, tall chimneys; flint garden wall with clipped yews along the road
    "w155061715": {"name": "Old Grove House", "walls": "flint", "roof": "red_tile", "dress": "bricks",
                   "windows": "house", "band": 3, "roof_kind": "gable", "yews": True},
    # BBC Written Archives Centre, Peppard Road: low white-rendered building, slate, brick chimneys
    "w77517874": {"name": "BBC Written Archives Centre", "walls": "white_render", "roof": "slate", "dress": None,
                  "windows": "house", "roof_kind": "hip"},
    # Caversham Park (the mansion, BBC Monitoring until 2018): pale Bath stone, Corinthian colonnade on the
    # south front, balustraded parapet, three tall storeys
    "w160047105": {"name": "Caversham Park", "walls": "sandstone", "roof": "flat", "dress": "smooth_quartz",
                   "windows": "tall", "storey": 4, "parapet": "sandstone_wall", "colonnade": "south",
                   "terrace": True},
    # Emmer Green shopping parade, Milestone Way: three-storey flat-roofed red-brown brick block, flats over a
    # row of shops under a long white canopy
    "w171946174": {"name": "Emmer Green parade", "walls": "red_brick", "roof": "flat", "dress": None,
                   "windows": "house", "shopfront": "white_concrete", "canopy": "smooth_quartz_slab"},
    # Coral, Kidmore End Road corner: red brick, dark tile mansard with dormers, blue fascia
    "w160047130": {"name": "Coral (Emmer Green)", "walls": "red_brick", "roof": "dark_tile", "dress": None,
                   "windows": "house", "shopfront": "blue_concrete", "roof_kind": "hip"},
    # Kings Meadow House, King's Meadow Road (Environment Agency, whose LiDAR shaped this world): five storeys of
    # red brick, flat roof, rows of arched windows, a tall glazed bay in the middle of the front
    "w136162171": {"name": "Environment Agency (Kings Meadow House)", "walls": "red_brick", "roof": "flat",
                   "dress": None, "windows": "tall", "band": 3, "glass_bay": "light_blue_stained_glass"},
    # The Heights Primary School (2021, on Mapledurham Playing Fields; built after the LiDAR survey): a modern
    # two-storey school, buff brick with tall window bands, flat roof, a glazed entrance; features.heights_school
    # dresses the grounds
    "w1062444336": {"name": "The Heights Primary School", "walls": "buff_brick", "roof": "flat", "dress": None,
                    "windows": "tall", "band": 4, "glass_bay": "light_blue_stained_glass"},
    # Reading Bridge House: the tall white concrete office tower beside it, ribbon windows
    "w77508239": {"name": "Reading Bridge House", "walls": "white_render", "roof": "flat", "dress": None,
                  "windows": "tall", "shopfront": "white_concrete"},
    # Clearwater Court, Vastern Road (Thames Water): pale stone, columns, blue glass, five storeys
    "w77508260": {"name": "Thames Water (Clearwater Court)", "walls": "sandstone", "roof": "flat",
                  "dress": "smooth_quartz", "windows": "tall", "band": 3},
    # 203-217a Peppard Road: Georgian red-brick cottage terrace, slate roof, tall chimneys
    "w163753434": {"name": "Peppard Road cottages", "walls": "red_brick", "roof": "slate", "dress": None,
                   "windows": "house", "roof_kind": "gable"},
}

TOWER_BLOCKS = {"andesite": "andesite", "bricks": "bricks"}


def is_landmark(osm_id):
    return osm_id in LANDMARKS


def tower(P, blocks, cells, fl, top_y, peak, spec, roof_full, roof_stair):
    """A square tower centred on the LiDAR peak (x, z) of size n up to top_y, with its crown."""
    px, pz = peak
    n = spec["size"]
    h0 = n // 2
    xs = range(px - h0, px - h0 + n)
    zs = range(pz - h0, pz - h0 + n)
    wall = P(spec["walls"])
    dress = P(spec["dress"])
    top = top_y + spec.get("extra", 0)
    for x in xs:
        for z in zs:
            ring = x in (xs[0], xs[-1]) or z in (zs[0], zs[-1])
            corner = x in (xs[0], xs[-1]) and z in (zs[0], zs[-1])
            for y in range(fl + 1, top + 1):
                if ring:
                    blk = dress if corner or (y - fl) % 6 == 0 else wall
                    mid = (x == xs[n // 2] or z == zs[n // 2]) and not corner
                    if mid and top - 4 <= y <= top - 2:
                        blk = P("air")                              # belfry openings
                    elif mid and (y - fl) % 6 in (2, 3) and y < top - 5:
                        blk = P("glass")
                    blocks[(x, y, z)] = blk
                else:
                    blocks[(x, y, z)] = P("air")
            if not ring:
                blocks[(x, top - 5, z)] = P("oak_planks")          # bell floor
    kind = spec["top"]
    if kind == "battlement":
        for x in xs:
            for z in zs:
                if x in (xs[0], xs[-1]) or z in (zs[0], zs[-1]):
                    blocks[(x, top + 1, z)] = dress
                    if (x + z) % 2 == 0:
                        blocks[(x, top + 2, z)] = dress
                else:
                    blocks[(x, top, z)] = P("stone_brick_slab")
        blocks[(px, top + 3, pz)] = P("lightning_rod")
    elif kind in ("spire", "pyramid"):
        steep = 2 if kind == "spire" else 1
        r = n / 2
        y = top + 1
        k = 0
        while r > 0.2:
            for x in xs:
                for z in zs:
                    if max(abs(x - (px - h0 + (n - 1) / 2)), abs(z - (pz - h0 + (n - 1) / 2))) <= r:
                        blocks[(x, y, z)] = roof_full
            y += 1
            k += 1
            if k % steep == 0:
                r -= 1
        blocks[(px, y, pz)] = P("lightning_rod")
    elif kind == "cupola":
        cu = P("oxidized_cut_copper")
        for x in xs:
            for z in zs:
                blocks[(x, top + 1, z)] = dress
        cx, cz = px, pz
        for dy, rr in ((2, 1), (3, 1), (4, 1), (5, 0)):
            for x in range(cx - rr, cx + rr + 1):
                for z in range(cz - rr, cz + rr + 1):
                    blocks[(x, top + dy, z)] = cu if (dy == 4 or rr == 0 or abs(x - cx) + abs(z - cz) == 2) else P("air")
        blocks[(cx, top + 2, cz)] = P("bell", attachment="floor", facing="north")
        blocks[(cx, top + 6, cz)] = P("lightning_rod")
        # clock faces just under the cupola
        for x, z in ((xs[0] - 1, pz), (xs[-1] + 1, pz), (px, zs[0] - 1), (px, zs[-1] + 1)):
            blocks[(x, top - 1, z)] = P("white_concrete")


def dressings(P, blocks, inside, edge, x0, z0, fl, topgrid, spec):
    """Quoins at every corner and string courses every `band` rows, in the dressing stone."""
    from scipy import ndimage
    dress = P(spec["dress"])
    corner = edge & (ndimage.convolve(inside.astype(int), np.ones((3, 3), int), mode="constant") <= 4)
    band = spec.get("band")
    zz, xx = np.nonzero(edge)
    for zl, xl in zip(zz, xx):
        for y in range(fl + 1, int(topgrid[zl, xl])):
            if corner[zl, xl] or (band and (y - fl) % band == 0):
                blocks[(x0 + xl, y, z0 + zl)] = dress


def gables(P, blocks, inside, edge, bid, x0, z0, topgrid, wall, roof, cope, spec, centres=None):
    """Gables standing up from the eaves along the straight stretches of the walls facing spec["sides"]: a
    triangle of wall `width` wide with a window, a coping, and a short ridge running back into the roof.
    spec["count"] caps the gables per wall (centred); centres collects (x, y, z, side) just outside each apex wall."""
    side_dirs = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
    w, depth = spec.get("width", 7), spec.get("depth", 4)
    half = w // 2
    H, W = inside.shape
    n = 0
    for side in spec["sides"]:
        dx, dz = side_dirs[side]
        runs = {}                                     # wall line -> positions along it
        for zl, xl in zip(*np.nonzero(edge)):
            if bid[z0 + zl + dz, x0 + xl + dx] == 0:
                runs.setdefault(zl if dz else xl, []).append(xl if dz else zl)
        for line, pos in runs.items():
            pos = sorted(pos)
            start = 0
            for k in range(1, len(pos) + 1):
                if k == len(pos) or pos[k] != pos[k - 1] + 1:
                    seg = pos[start:k]
                    start = k
                    count = min(len(seg) // (w + 2), spec.get("count", 99))
                    gap = (len(seg) - count * w) // (count + 1) if count else 0
                    for g in range(count):
                        first = seg[0] + gap * (g + 1) + w * g
                        for j in range(w):
                            zl, xl = (line, first + j) if dz else (first + j, line)
                            base, rise = int(topgrid[zl, xl]), half + 1 - abs(j - half)
                            for y in range(base, base + rise):
                                blocks[(x0 + xl, y, z0 + zl)] = wall
                            if j == half:
                                if centres is not None:
                                    centres.append((int(x0 + xl + dx), int(base + 1), int(z0 + zl + dz), side))
                                for y in range(base + 1 + (centres is not None), base + rise - 1):
                                    blocks[(x0 + xl, y, z0 + zl)] = P("gray_stained_glass")
                            blocks[(x0 + xl, base + rise, z0 + zl)] = cope
                            for d in range(1, depth + 1):
                                a, c = zl - dz * d, xl - dx * d
                                if 0 <= a < H and 0 <= c < W and inside[a, c] and topgrid[a, c] < base + rise:
                                    blocks[(x0 + c, base + rise, z0 + a)] = roof
                        n += 1
    return n


def colonnade(P, blocks, inside, x0, z0, fl, eave, side):
    """Columns standing 2 m out from the south (or other) front, with an entablature on top."""
    pillar = P("quartz_pillar", axis="y")
    beam = P("smooth_quartz")
    dz = {"south": 1, "north": -1}.get(side, 1)
    cols = np.nonzero(inside.any(axis=0))[0]
    for xl in cols:
        rows = np.nonzero(inside[:, xl])[0]
        zl = rows.max() if dz > 0 else rows.min()
        z = z0 + zl + 2 * dz
        x = x0 + xl
        for y in range(fl + 1, eave):
            if xl % 3 == 0:
                blocks[(x, y, z)] = pillar
        blocks[(x, eave, z)] = beam
        blocks[(x, eave, z - dz)] = beam
        blocks[(x, fl, z)] = P("smooth_quartz")
        blocks[(x, fl, z - dz)] = P("smooth_quartz")

# pubs that OSM has only as points: the building under the point takes this style
PUB_POINTS = {
    # The Griffin, Church Road (Mapillary): red brick ground floor, white upper storey with black-and-white
    # gables and bays, dark plain tiles, a dark grey fascia
    "The Griffin": {"walls": "red_brick", "upper": "white_render", "roof": "dark_tile", "dress": "bricks",
                    "windows": "house", "shopfront": "gray_concrete", "tudor_gable": True},
    # The Crown, Bridge Street (Mapillary): yellow brick ground floor, dark teal painted upper storey with
    # bays, red clay hipped roof
    "The Crown": {"walls": "buff_brick", "upper": "painted_teal", "roof": "red_tile", "dress": "smooth_sandstone",
                  "windows": "house", "shopfront": "cyan_terracotta", "roof_kind": "hip"},
    # The Clifton Arms, Gosbrook Road (Street View): white-painted ground floor with a bay, red brick upper
    # storey, black fascia with gold lettering
    "The Clifton Arms": {"walls": "white_render", "upper": "red_brick", "roof": "slate", "dress": "bricks",
                         "windows": "house", "shopfront": "black_concrete"},
    "The Moderation": {"walls": "white_render", "roof": "slate", "dress": "black_concrete", "windows": "house",
                       "shopfront": "black_concrete"},
}


def add_pub_points(layers, buildings):
    """Maps OSM pub points onto the building they stand in, so they get a landmark style."""
    import json
    from box import E0, N1
    osm = json.load(open("build/osm.json"))
    bid = layers["building"]
    n = 0
    for nd in osm["nodes"]:
        name = nd["tags"].get("name")
        if name in PUB_POINTS and nd["tags"].get("amenity") == "pub":
            x, z = int(nd["pt"][0] - E0), int(N1 - nd["pt"][1])
            near = bid[max(z - 6, 0):z + 7, max(x - 6, 0):x + 7]      # a point just off its outline: nearest building
            if near.any():
                zz, xx = np.nonzero(near)
                k = np.argmin((zz - min(z, 6)) ** 2 + (xx - min(x, 6)) ** 2)
                b = buildings[near[zz[k], xx[k]]]
                LANDMARKS[b["id"]] = dict({"roof_kind": "gable"}, **PUB_POINTS[name], name=name)
                n += 1
    print("pubs from OSM points:", n)
