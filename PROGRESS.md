# Progress

## Decisions (defaults picked 2026-11-16, user away)
- Target Java world format 1.21.1 (DataVersion 3955): any newer Java opens and upgrades it; Chunker converts it.
- 1 block = 1 m, x = east, z = south. Origin: BNG easting/northing offset chosen in build (see tools/config).
- Y = metres above Ordnance Datum, no offset (Thames ≈ y 34–36, Emmer Green ≈ y 100). Bedrock floor at y −64.
- Buildings: walls + flat/pitched roofs from DSM, no interiors.
- Single-player world.

## Plan
1. [x] Setup: venv, folders
2. [x] Boundary polygon (OSM Caversham + south bank strip + Caversham Lakes)
3. [x] OSM data for the box (Overpass)
4. [x] EA DTM/DSM/VOM mosaic over the box
5. [x] Ground + surface blocks + water → Anvil region writer, top-down render check
6. [x] Buildings from footprints + LiDAR heights
7. [x] Trees from VOM
8. [x] Bridges, roads, paths detail
9. [x] Caversham Lakes beach (as in the owner's reference photo)
9b. [x] Block-built swans on the Thames (no mods)
10. [x] Working Caversham Lock (command blocks)
11. [x] Spawn, credits sign, level.dat polish
12. [ ] (later, user's call) Bedrock conversion via Chunker

## Log
- 2026-11-16 Setup: venv (.venv: numpy tifffile imagecodecs pyproj shapely pillow osmium scipy), CLAUDE.md, this file.
- 2026-11-16 OSM: Overpass was overloaded, so Geofabrik Berkshire + Oxfordshire extracts in .downloads/osm;
  tools/osm_extract.py → build/osm.json (BNG metres). No "Caversham" boundary in OSM: the red line is Reading
  borough north of the Thames.
- 2026-11-16 LiDAR: tools/lidar_mosaic.py mosaics splitwater's EA tiles (SU6570/6575/7070/7075 + sonning 1 km tiles)
  over box E 468000–475000, N 172800–178200 (tools/box.py) → build/lidar.npz, no gaps.
- 2026-11-16 Layers: tools/layers.py → build/layers.npz (mask, surface class, ground y, water y, building ids).
  Mask = Reading borough north of the Thames (Thames + Henley Road as barriers) + Caversham Lakes (east of the
  borough, south of Henley Road, north of N 175400) + the Thames along it + 30 m of south bank.
  Preview: docs/preview-layers.png (tools/preview.py). Water levels: Thames 36 above Caversham weir, 34–35 below.
  Caversham Lakes beach: Wikipedia puts the venue at 51.467,-0.936 = BNG 474006,174762.
- User asks (mid-build): lock operated by a button; swans → no swan mob in vanilla, so block-built swans on the
  river (no mods); lock must work in Bedrock → stateless commands (fill water/air/plain blocks) + repeaters only.
- 2026-11-16 World writer: tools/anvil.py (NBT, 1.18+ chunk sections, region files, level.dat; void flat
  generator so nothing generates outside Caversham), self-check tools/test_anvil.py. tools/build_world.py builds
  terrain (stone/dirt/surface by OSM class, plants, crops), water (glass where it meets the world edge),
  buildings (walls + windows from footprints, roofs shaped by the DSM, materials by building type). Whole world
  builds in ~10 s on 24 cores → world/Cavcraft (~190 MB, 46.8k chunks). tools/render_world.py reads the .mca files
  back and draws them from above.
- 2026-11-16 Trees: features.find_trees — one per VOM canopy peak (25.8k), real height + crown radius, oak/birch/
  spruce/dark oak, leaves persistent so they never decay.
- Not yet verified in real Minecraft (needs the game run; user's Prism instance is 1.21.11 NeoForge).
- 2026-11-16 Bridges: features.bridge_setup — OSM bridge ways get decks at the DSM height (30th percentile across
  the deck, median-smoothed along it), stone brick walls / iron railings, headroom cleared. Caversham, Reading and
  Christchurch bridges + island footbridges.
- 2026-11-16 Water levels: water cut at OSM weirs + lock gates (Caversham Weir carried on to the north bank to
  close the side channel). Thames 36.46 m above the weir → y 36, 35.35 m below → y 35 (build/levels.json).
- 2026-11-16 Lock (tools/lock.py): chamber straightened east–west at the OSM lock, x 4043–4076, z 4164–4169,
  starts full with the upper gate open. Two button lines on the south wall at x 4045, z 4172 ("Down to Reading
  Bridge") and z 4176 ("Up to Caversham Bridge"): button → repeaters → 3 relays → command blocks (shut gate,
  drain/fill top layer, open far gate) ~1.6 s apart. Commands are plain `fill` with no block states so Bedrock
  can run them. Oak boat in the chamber (entities/ region file).
- 2026-11-16 Swans: 14 block-built swans (white wool, orange beak) on open Thames water, some with a cygnet.
- 2026-11-16 Beach: user says it's on the river side of the lakes → the island lake between the rowing lake and
  the Thames (x≈6069 z≈3535). Sand down into shallow water, loungers, parasols, 4 huts, buoy rope.
- 2026-11-16 VERIFIED IN REAL MINECRAFT: tools/mc_view.py copies the world into the user's Prism instance
  (1.21.11 NeoForge) as saves/Cavcraft-test, places a spectator camera via level.dat Player, launches, screenshots
  the game monitor, quits. World loads and upgrades from 1.21.1 cleanly (only a harmless "DragonFight missing"
  log line). Spawn moved onto grass by Caversham Bridge (was in the river).
- 2026-11-16 Lock tested: LOCK_TEST=down build puts a redstone block + scheduled tick on the Down line; in game
  the repeaters fire, upper gate shuts with planks, lower gate opens. (Button presses themselves not tested —
  no way to send input to the game from here.)
- 2026-11-16 Trees: crowns were flat-topped and merged into sheets; now rounded with a patchy outer shell.
- 2026-11-16 Street detail: dashed white centre lines on primary/secondary/tertiary roads, 3068 lamp posts
  (dark oak fence + lantern) every 30 m beside lit roads, credits sign by the spawn. No trees on the beach.
- 2026-11-16 Delivered: world/Cavcraft, build/Cavcraft.zip (32 MB), installed in the user's Prism instance
  "1.21.11 Paper" as saves/Cavcraft. README.md says how to play/rebuild. Screenshots from the real game in
  docs/screenshots/ (caversham-bridge, lakes-beach, street, overview).

## Status for the morning
Done: plan items 1–11. Verified in real Minecraft 1.21.11: loads clean, terrain/water/buildings/trees/bridges/
beach/swans render, lock fires (via the test trigger).
Not verified: pressing the lock buttons by hand (input can't be sent to the game from here); the "Up" line
(same build as "Down"); lamps at night; anything in Bedrock (not converted yet, by request).

## Ideas next
- Bedrock: convert with Chunker when the user is happy; check command blocks survive, cheats on.
- Buildings: interiors/floors, doors, front gardens; churches (St Peter's) and landmarks by hand.
- Animals in fields (sheep/cows as entities); ducks impossible without mods, swans are block-built.
- (done) Hedges, walls, fences from OSM barrier lines (16.9k blocks).
- 2026-11-16 Barriers: OSM hedges (2-high leaves), walls (cobblestone wall), fences (oak fence), gapped at roads, water, houses. Reinstalled + rezipped.
- 2026-11-16 User: "have you walked through the whole of cav getting all the buildings like splitwater did for
  Henley… as realistic as blocks can get", then "using all those tools, website APIs etc", "do it till the
  tokens run out". Plan: survey (catalogue + Mapillary + Commons) → per-street styles → better house builder →
  hand-built landmarks.
- 2026-11-16 tools/survey.py catalogue → docs/buildings.csv: 9,634 buildings on 457 streets (street from
  addr:street or nearest named road). Fixed duplicate buildings (closed ways were read twice).
- 2026-11-16 tools/houses.py replaces the old building code: roof fitted per building to the DSM (flat /
  hipped / gabled by best fit; 3401 hip, 4509 gable, 1713 flat), measured eave + ridge, stairs-block slopes,
  gable walls up to the ridge, tinted-glass windows per storey, floors every 3 blocks, a front door on the side
  nearest the street, a chimney on pitched houses, optional Tudor beams; materials from
  docs/street_styles.json (survey) or defaults by kind. mc_view now captures the game window only.
- 2026-11-17 Mapillary: indexed all 24,293 street photos in the area (.downloads/ref/mapillary_index.json);
  survey.py sheets picks up to 6 photos per street that look at its houses → contact sheets; 99 of 457 streets
  have usable photos (the rest, mostly closes in Emmer Green and Caversham Park Village, have no coverage).
  tools/batch_sheets.py packs them 6 streets per image; all 17 batches looked at by eye.
- 2026-11-17 Style families (docs/style_families.json): victorian_terrace, victorian_villa, cottage,
  interwar_semi, interwar_detached, postwar_council, estate_6070, modern, town — walls, upper-storey render or
  tile-hanging, roof material, Tudor gables, brick quoins. docs/street_survey.csv: 104 streets classified (93 from
  photos, 11 from local knowledge, marked). tools/styles.py → docs/street_styles.json; unphotographed streets take
  their nearest surveyed street's family.
- 2026-11-17 Houses: semis/terraces share one roof across party walls (no more pyramid halves); eaves measured
  2 m inside the walls, min 5.6 m for two-storey houses (bungalows lower); upper-floor windows; brick front walls
  (Victorian) and privet hedges (interwar) on the pavement edge, open lawns for 1960s estates; walls and fences
  now connect (were lone posts). Roofs: 5379 hipped, 2593 gabled, 1651 flat.
- 2026-11-17 Landmarks (tools/landmarks.py, photos via tools/look.py <osm id>): St Peter's (flint, red clay tile,
  battlemented tower with belfry openings, stone quoins), Caversham Library (red brick + Bath-stone bands, clock
  tower with green copper cupola and bell), Caversham Baptist Church (red brick, buff bands, pyramid-capped
  tower), Caversham Heights Methodist (red brick, spired corner tower), St John the Baptist, Caversham Park
  mansion (pale stone, colonnade, balustrade). Churches get lancet windows, civic buildings tall mullioned ones.
  Landmark roofs are gabled with the ridge taken below the tower's height. Reinstalled + rezipped.
- Next: more landmarks (Caversham Court gazebo, Reading Rowing Club, Fox and Hounds, Prospect pub, schools,
  Heights water tower), Caversham Park front, shopfronts on Church Street / Prospect Street / Bridge Street.
- 2026-11-17 User: "Don't stop until the credits run out… don't ask me again" (saved to memory).
- 2026-11-17 Shopfronts: shops, pubs, cafés and town-family buildings near main roads get a glazed ground floor
  (panes + dark oak mullions) and a coloured fascia on the road side (100 buildings). Pubs from photos: Fox and
  Hounds (brick, Tudor gable, black fascia), White Horse (green fascia), Black Horse; Reading Rowing Club (white
  boathouse); Caversham Hall. Fixed: buildings were kept only if their first corner was inside the world, which
  dropped Reading Rowing Club; now by centre.
- 2026-11-17 Caversham Park: colonnade now runs the full height of the front. Emmer Green water tower
  (white concrete drum on a grey shaft, height from LiDAR) replaces its house-style stand-in; Caversham war
  memorial (stone cross on a stepped base) by Caversham Bridge. Reinstalled + rezipped.
- 2026-11-17 Caversham Court riverside gazebo (brick + flint bands, pyramid tile roof, vane) and Reading Canoe Club boathouse. Landmarks keep a pitched roof even when the LiDAR pitch is shallow; no chimneys on landmarks.
- 2026-11-17 Roof stairs: each faces up its own slope, and only on straight runs of roof edge; diagonal (off-grid) houses get full blocks on the zigzag instead of a comb of stairs.
- 2026-11-17 Churches from Commons photos (tools/look_title.py): St Barnabas Emmer Green (bellcote), Our Lady and St Anne (tall battlemented tower, stone dressings), Caversham Methodist Ardler Road (battlemented tower).
- 2026-11-17 Fry's Island: Caversham Boat Services' white clubhouse with Tudor gable, Island Bohemian Club; Caversham Wharf and Regents Riverside as pale-stone hipped flats; 70 moored boats (six woods) along the Thames banks, clear of bridges and the lock (checked in game).
- 2026-11-17 Schools get their own style (brick, tall mullioned windows); the domed Victorian house on the
  Peppard Road school site (copper cupola, white bays). Garden fences (spruce) between neighbouring plots
  where the nearest house changes, ≤25 m from houses, away from the road (278k blocks). Pavements: 2 m either
  side of every street over grass; front walls/hedges now sit at the back of the pavement.
- 2026-11-17 Street furniture from OSM points: 46 post boxes, 123 bus stops (shelters where tagged), 166 benches,
  157 bins, bollards, gates, phone boxes, cycle racks, info boards, recycling. Bay windows (3 wide, 1 out,
  two storeys, tiled cap) beside the front door on ~1,000 Victorian and 1930s houses. mc_view waits for the
  previous game to close.
- 2026-11-17 Night check (mc_view takes a daytime arg): lamps every 25 m alternating sides now light the streets. Tried lit house windows (light blocks + stained glass): not visible at block scale, dropped.
- 2026-11-17 Waterside: seagrass in the shallows, lily pads on lakes and ponds, long grass along banks; Redgrave Pinsent Rowing Lake gets 7 buoy lines (13.5 m lanes, buoys every 10 m, orange outer lines); white touchlines + halfway line on 24 football/rugby pitches.
- 2026-11-17 Street checks (Church Street, Emmer Green): garden fences now back gardens only (fronts open, as on the 1960s estates); paved front paths from 9,254 front doors to the pavement, with a gap in the front wall or hedge.
- 2026-11-17 Road bridges get concrete arches: over each run of water one arch per ≤45 m, springing at the waterline and rising to 2 below the deck (Caversham Bridge, Reading Bridge, island bridges); footbridges stay light decks.
- 2026-11-17 Lock: white balance beams with black ends at all four gate corners. LOCK_TEST=downup test build
  (Down fires at 2 s, Up at 16 s), checked from above: Down ran (upper gate shut, chamber at the lower level,
  lower gate open), then Up ran (lower gate shut, chamber full, upper gate open). BOTH directions verified.
  Front-wall/fence blocks from the house builder were landing inside the lock pool; now cleared from the site.
- 2026-11-17 Lock keeper's hut from Commons photos (dark timber, white windows, hipped mud-brick-tile roof, brick plinth) beside the upper gate; black bollards every 6 m along both lock walls.
- 2026-11-17 New family riverside_villa for The Warren (from Commons river photos): white render, Tudor gables, slate/tile, bays, hedges.
- 2026-11-17 Commons street survey: 57 more streets matched to Geograph photo titles, all looked at (build/cs_*.jpg) and classified; docs/street_survey.csv now covers 160 streets.
- 2026-11-17 grey_terrace family (Star Road and the Lower Caversham streets nearest it): tuff-brick walls, red brick quoins and a red band at every floor, slate, bays, brick front walls.
- 2026-11-17 Pubs from photos: Travellers Rest (Tudor gables, hipped tile), Prince of Wales (white, black plinth), Red Cow (low red brick); OSM point-only pubs mapped onto the building under them: The Griffin (brick + green fascia), The Crown, The Clifton Arms.
- 2026-11-17 Chimneys on attached houses sit on the party wall, so terraces get a stack between each pair of houses, like the real thing.
- 2026-11-17 OSM walls 2 high (garden walls like Caversham Court's), retaining walls 1 high; checked Caversham Court from the river.
- 2026-11-17 House interiors: oak staircase along an inside wall up through a stairwell to the first floor; crafting table + furnace (kitchen) downstairs, bed + bookshelf upstairs. Checked inside one house in game.
- 2026-11-17 Animals: cows and sheep (persistent, so they never despawn) in OSM meadows, ~1.5 per hectare, up to 6 per field; 21 placed (Mapledurham fields west, Emmer Green, Caversham Park). Checked a sheep loads in game.
- 2026-11-17 Old Grove House, Emmer Green (flint + red brick bands, steep tiled gables) with its flint road wall and row of clipped yew drums (from Geograph photos); BBC Written Archives Centre (low white render, hipped slate).
- 2026-11-17 Street trees: 1,705 LiDAR canopy peaks over roads/pavements had trunks in the road; trunks now move to the nearest verge or garden (crowns still overhang, as real ones do).
- 2026-11-17 Driveways: a 3-wide gravel drive beside each front path; 3,333 block-built parked cars (concrete body in common car colours, grey glass cabin) on about half the drives.
- 2026-11-17 Roads and pavements levelled across their width (9 m mean of road heights), so hills step along a road, not across it. Load check: spawn ready <1 s, no lag warnings, world 185 MB.
- 2026-11-17 Road ramps: a half slab (blackstone on tarmac, andesite on pavements) on the low side of every one-block step along a road, so hills are smooth to walk.
- 2026-11-17 Christchurch Bridge: 39 m white mast (white concrete, end rod tip) at the Reading end, 8 chain stay cables fanning to anchor points along the bent deck. Mast end chosen from Commons photos (the Caversham end runs down onto the Meadows).
- 2026-11-17 Churchyards and cemeteries (incl. Caversham/Henley Road cemetery): rows of headstones (stone walls) and ledger slabs, 9.4k; Thames & Kennet Marina: 40 moored boats round the basin.
- 2026-11-17 Gardens: flower beds (tulips, cornflowers, alliums, lilac...) and azalea shrubs in the 2 m along house fronts; 440 timber sheds at the far end of back gardens.
- 2026-11-17 Street name signs: 960 signs on posts at the ends of named roads (≥60 m apart), facing the road, long names over two lines; checked one reads correctly in game.
- 2026-11-17 Caversham Weir built along its OSM line: concrete wall to the upper water level, slab walkway, iron-bar railing, a sluice frame with gate every 5 m.
- 2026-11-17 Smooth-stone sills under and lintels over every window on brick-walled buildings.
- 2026-11-17 Leisure: 9 playgrounds (bark, red swing frame with chain swings, slide with ladder), nets on 18 tennis courts, 10 outdoor swimming pools (quartz edge, light-blue tank).
- 2026-11-17 Flat roofs: stone parapet round every flat-roofed building, a plant room on big ones; apartment blocks (≥8 m) get balconies (slab + glass rail) on the street side every storey.
- 2026-11-17 49 surface car parks: white bay lines (5 m bays, 6 m aisles, along the car park's long axis) and cars in ~12% of bays.
- 2026-11-17 Regression: full clean rebuild from the OSM extracts and EA tiles (osm_extract → lidar_mosaic → layers → survey catalogue → styles → build_world) in 2 min, anvil self-check ok, lock Down+Up test re-run on the final world: both directions work.
- 2026-11-17 Countryside: hedgerows round farmland edges; woodland floor (bushes, large ferns, blue flowers, fallen logs) through all OSM woods.
- 2026-11-17 Porches: stone hood over Victorian doors, tiled lean-to porch on 1930s/postwar houses, timber canopy on 1960s+ estates.

## Status (end of 2026-11-17 session)
Java world complete and installed (Prism "1.21.11 Paper" → saves/Cavcraft; build/Cavcraft.zip 42 MB).
Every building surveyed into docs/buildings.csv; 159 streets classified from Mapillary + Commons photos;
~35 landmarks from photos; lock verified both ways. Not done: Bedrock conversion (user's call), interiors beyond
stairs/furniture, shop signs with real names.
Next ideas: real shop names on fascias (OSM shop names → signs), more landmarks (Highdown School, Emmer Green
shops parade), Christchurch Meadows paddling pool, allotment sheds, Caversham Park mansion's south terrace.
- 2026-11-17 Shop names: 51 shopfronts get a wall sign on the fascia with the real name from OSM (outline tag or the shop point inside it): Tesco Express, Alto Lounge, Stir Fry Caversham, Clay's Hyderabadi Kitchen, Age UK... Build now drops any block entity whose block a later stamp overwrote (the game logged 8 'Invalid block entity' errors before; now 0).

### 2026-11-17: odd roofs fixed
- Cause: the first-return DSM includes trees over roofs, so some garages and small houses got 14-22 m spiky roofs; there was also no pitch limit.
- fit_roof now caps the ridge at 45 deg from the eaves and at 13 m for houses. Garages, sheds and service buildings stay single-storey (eave 2.5 m, ridge at most 4.5 m). Houses with no LiDAR roof (built after the survey) get a plain two-storey gable.
- Measured over all 9,626 buildings: roofs steeper than ~55 deg went from 75 to 7; houses sunk to a 3 m box went from 151 to 32 (those left are big non-house buildings).
- Checked with a new oblique render (render_world.py `out.npz` + a projection) because the screen was locked and the game couldn't open a window: Warren-side roofs that had tree spikes are now plain stepped hips.
- mc_view.py: it looked for the game by searching for text that also appears in shell command lines, so it could wait forever. It now matches only the java process, and closes the game if it never joins.

### 2026-11-17: Emmer Green centre
- From Mapillary/Commons photos: the Milestone Way shopping parade (three-storey flat-roofed brick, shops under a long white canopy: new `canopy` landmark option), the Coral corner shop (red brick, dark tile, blue fascia) and the 203-217a Peppard Road Georgian cottage terrace (red brick, slate).
- Highdown School: the only photo is an interior one, so it keeps the general school style. The Christchurch Meadows pool is already built by leisure().

### 2026-11-17: allotments
- features.allotments(): the 5.6 ha of allotments are now 5 m plots split by grass paths, with 177 two-by-two spruce sheds with doors onto the paths, compost bins, water butts and bean canes. Checked in an oblique render of the Henley Road allotments.
- Caversham Park: a 6 m paved stone terrace at floor level along the south front, with a sandstone balustrade and steps down to the lawn in the middle (new `terrace` landmark option). No photos exist in Mapillary or Commons, so it's built from the outline.
- Roofs: a gable (one straight ridge) is now allowed only when the roof region is at least 75% of its oriented bounding rectangle. 727 gables had been laid across L- and T-shaped outlines, leaving half-roofs hanging off the wings; they now get hips that follow each wing (gables 2738 -> 2066, hips 5310 -> 5910).

### 2026-11-17: garages
- Garages and lock-ups no longer get house windows. A garage gets a 2-wide white up-and-over door on the wall nearest the road; a block of lock-ups (`garages`) gets a row of doors with a brick pier between each. Read back from the region files: the Harley Road lock-ups (w137356891) have 9 door cells along the road side.

### 2026-11-17: shared roofs on semis and terraces
- houses.shared_roofs(): every house is fitted first. Attached houses whose floors are within 1 m are grouped (terraces stepping down a hill keep their steps), and each group gets its median eave and ridge height and its commonest roof kind, so a pair of semis no longer comes out a block or two apart. 3,594 houses in 1,162 groups.
- Read back from the world files over 1 km x 1.5 km of central Caversham: level attached pairs whose roof tops differ by 2+ blocks went from 15 to 3, and by 1 block from 84 to 34 (most of what's left is chimneys).

### 2026-11-17: road crossings
- features.crossings(): from OSM crossing and signal nodes inside the world, with nodes mapped on the pavement edge snapped onto the road. 9 zebras (crossing_ref=zebra or crossing=uncontrolled/marked) get white stripes painted per road block, running with the traffic across the full road width, and a Belisha beacon (alternating black and white wall posts, shroomlight globe) on each kerb. 50 signal crossings and junction signals get a black traffic-light pole on each kerb. Most OSM crossings in the box are south of the river in Reading, so outside the world.

### 2026-11-17: playtesting while the PC is locked
- mc_view.py now runs the game inside a headless gamescope, the same way as Splitwater's and Fortress United's tools/headless-run.sh. A normal window stops drawing while the session is locked; gamescope's doesn't. It takes the screenshot with `gamescopectl screenshot` (display name read from the game's own environment), then closes the whole gamescope process group. If the user's own Prism is open, it falls back to a normal window and spectacle, because Prism allows only one copy.
- Verified in-game with the screen locked:
  - Roofs by the river: no spikes, and the garage is single-storey.
  - The Emmer Green parade looks like its photo, with the white canopy over the shops.
  - The lock works both ways. A LOCK_TEST=down build drains the chamber with the upper gate shut and the lower gate open. A downup build refills it with the lower gate shut and the upper gate open.

### 2026-11-17: the weir, the island paths, Winter Wonderland, Thames Water and the EA (user's requests)
- **Caversham Weir** (features.weirs, from Commons photos): concrete sluice bays between stone-brick piers every 5 m, a 4-wide raised footbridge with iron railings both sides, tall white gate frames with a top beam on the upstream side, the white control hut on the frames over the middle, and white water below (a band of bubble columns over soul sand, which churns at the surface).
- **Lock island, weir and View Island paths** (features.island_paths): 97 black Victorian lamp posts, 9 benches facing the water, 417 railing blocks along the water's edge, and one of View Island's chainsaw-carved wooden heads in the trees.
- **Reading Winter Wonderland** on Hills Meadow car park (features.winter_wonderland; it runs 7 Nov 2026 to 3 Jan 2027). Built from the user's photos:
  - The white observation wheel, 32 m across, with 20 white gondolas, a coloured light ring and red-and-white legs.
  - An ice rink of packed and blue ice under an open-sided white tent.
  - 32 chalets with lit eaves, the harlequin helter-skelter, the yellow Coaster, the jungle funhouse with its blue spiral slide, striped prize stalls, a Catch-a-Fish pool, the Apres Bar deck, candy canes and lit Christmas trees.
  - Red carpet down the avenue, and the red oval entrance arch with a nutcracker on each post.
  - Snow underfoot "for magic" (the user's call). The fair is fenced; the rest of the car park keeps its bays and cars.
- **South bank extension** (layers.py: mask x 3690-3945, z 4150-4312): Thames Water's Clearwater Court, the Environment Agency's Kings Meadow House and Reading Bridge House as landmarks from Mapillary photos, King's Meadow Road from the lock to them, and a thank-you signpost outside each (features.data_signs).
- Checked in-game (headless): the weir from downstream and from its deck (bubbles churning), Winter Wonderland from above and through the arch, the EA building, and Clearwater Court from the river.

### 2026-11-17: car parks, war memorial, river boats, furnished houses
- Car parks: bays now come off each mapped parking aisle: a 5 m line every 3 m either side, with 2 x 3 cars nose-in in about a third of the bays. Aisles within 20 deg of the block grid are squared up, so the lines run straight. Car parks with no mapped aisles use the old rows, also squared up. From above, the Emmer Green car park now shows clean rows of bays round its loop aisle.
- War memorial (Christchurch Meadows), rebuilt from the Commons photos: a 2 x 2 pale-stone column with a carved band near the top, on a two-step plinth on an octagonal flagstone base, with poppy wreaths (red carpet, since poppies won't stand on stone). The old version was a white quartz cross.
- 40 free-floating rowing boats on the Thames and the lakes, away from the banks and bridges. These are ordinary boat entities, so they're rideable in Java and survive conversion to Bedrock. Vanilla can't make boats move by themselves.
- Houses you can live in (houses.furnish):
  - Downstairs: a kitchen run along a wall (smoker, sink cauldron, worktop, barrel cupboard) and a dining table with two chairs.
  - Upstairs: a whole double bed, head and foot, with its head against a wall, and a bookshelf.
  - A lantern hangs from each ceiling, and the hall inside the front door is always kept clear.
  - Windows are grey stained glass instead of tinted glass: it still reads dark from outside but lets daylight in.
  - Counted around Gosbrook Road: 83 doors, 70 beds, 64 kitchens, 44 tables. Checked in-game from inside a house.

### 2026-11-17: churches at night, barges, Whittington's Tea Barge
- Churches (lancet windows): stained glass in blue, red, yellow, purple and light blue, and an open nave with no upper floors. Inside are oak pews either side of a central aisle facing the east-end altar, which has lit candles. Hidden light blocks inside make the windows glow at night, and hidden floodlights stand 2 m off the walls at ground level and at +6, +11 and +16 to reach towers and gables. Checked at night: St Peter's is floodlit with glowing windows.
- 25 block-built narrowboats moored along straight stretches of the Thames bank. Each has a black hull, a painted cabin with windows and a stern door (walk-in, wooden floor), a tiller, and pots and logs on the roof. Light blocks are used rather than lanterns so they work in Bedrock too.
- Whittington's Tea Barge, from the user's photos: moored on Hills Meadow's bank upstream of the weir, next to Winter Wonderland. The bank is slanted there, so it gets a straight paved quay. It's a 22 x 5 wide-beam with a dark green hull and roof, a cream cabin, blue curtains, a gangplank to a side door, tea tables and chairs inside, and a counter with cakes. White tables and chairs stand on the quay, with a "Whittington's Tea Barge" sign. Checked in-game, inside and out.
- Whittington's, after the user's feedback ("quite extreme", the big paved quay): there's no quay now. It moors at the straightest 20 m of Hills Meadow's bank, and only the water left between it and the bank is decked over as a wooden pontoon on posts. The hull and roof are darker green; tables and chairs stand on the pontoon and bank beside it.

### 2026-11-17: GitHub, gift card, cinema, school treasure
- Public repo https://github.com/a-adz-1/cav-craft. Before the first push, the beach photo the user had shared (someone else's photo) was stripped from history; the local branch `backup-before-public` keeps the original. The README opens with download-and-play steps for families. Release v0.1 carries Cavcraft.zip.
- Gift card (tools/card.py):
  - Front: a credit-card-size original grass-block "CAV CRAFT" logo and a creeper-green QR code with a creeper face, at error correction H. It's checked with zbarimg to decode to the GitHub URL.
  - Back: an 11-item achievement checklist.
  - docs/card/cavcraft-cards-a4.pdf has 10 cards a side with cut marks, the back page mirrored for long-edge duplex.
- Pop-up cinema at Caversham Court Gardens (from the user's photo): a black inflatable screen with a sea-lantern face that glows at night, speaker stacks, striped deckchairs, red and blue beanbags, festoon lanterns and a sign. Trees are kept off it. Checked at night.
- School treasure: at 13 school grounds, a small lit Christmas tree with a chest under it (diamond, cake, cookies, fireworks, gold, glow berries) and a "You found the CAVCRAFT TREASURE!" sign.
- Christmas in Caversham centre (features.xmas_centre): 32 strings of glowing lights (froglights, shroomlight and sea lanterns on chains, drooping in the middle) hung across Church Street, Prospect Street and Bridge Street every 12 m, from building to building at first-floor height. A big lit town tree with a star stands at the junction. Checked at night.
- Whittington's: bottle green (dark prismarine) hull and roof, as in the photos (green concrete renders olive); dark waterline strake.
- Winter Wonderland at night: hidden light blocks every 6 m across the fair, so the snow, chalets and rides glow. Checked at night from above, and it looks great.
- Environment Agency: a tall glazed bay (light blue glass framed in red brick, mullions every storey) up the middle of the road-facing wall (new `glass_bay` landmark option).

### 2026-11-17: on the family Multiverse server
- The server is Paper 1.21.11 at 10.0.0.36 with Multiverse-Core 5.6.1. Cavcraft was downloaded there from the v0.1 release into /home/minecraft/server/Cavcraft and loaded with `mv import Cavcraft normal`. The server read the flat void settings from level.dat (FLAT, no structures).
- Read-only: gamemode adventure (no breaking or placing; buttons, doors, boats and chests still work), peaceful, no PvP, no hunger. The spawn_monsters, spawn_phantoms, spawn_patrols and spawn_wandering_traders game rules are off; spawn_mobs, mob_griefing and weather were already off from level.dat. 1.21.11 uses the new snake_case game rule names.
- Multiverse-Inventories leaves ungrouped worlds separate (default-ungrouped-worlds: false), the same as rivercraft, so inventories don't carry over.
- The server log after import is clean.

### 2026-11-17: smooth bridges (user: "the cav bridge will need smoothing out")
- Bridge decks used to step straight up off the road, and the road ramps used blackstone slabs, which look like rubble.
- Each road bridge's deck now eases to the street at both ends, at most 1 block per 4 m. It's anchored to the first dry street cell beyond each end; before, Caversham Bridge sagged onto Fry's Island because its mapped ends are over water.
- Where the deck is only 1 above the road, the road is raised instead. Every remaining 1-block step on or next to a deck gets a half-slab ramp, placed last so the headroom clearing doesn't wipe it, including in chunks that only border a deck.
- Road ramps everywhere now use polished deepslate slabs: smooth and dark like the tarmac.
- Checked by walking every road bridge's centre line in the written world: Caversham Bridge is smooth end to end. Reading Bridge has one 1-block step at the zebra on its north end and a 2-block step where it meets a footbridge deck.
- Builds now run at nice 10 with 4 cores left free, after the PC hung while the user played. mc_view refuses to start while the user's own Prism or Minecraft is open: it would close their game.
- Server copy swapped to the smoothed build: `mv unload Cavcraft --no-save`, region/ and entities/ replaced from the release, and the server's own level.dat kept (adventure, peaceful, game rules), then `mv load Cavcraft`. Log clean; temp files removed.

### 2026-11-17: road review (user: "never drop down by more than 1 block at a time, as smooth as possible like a real road")
- New tools/road_check.py reads the built world and finds the walking height of every road and pavement cell, with slabs as half blocks. Cells with something standing on them (buildings, cars, lamps, bridge structure) are skipped. It reports every neighbouring pair by step size and exits 1 if any step is over the limit (ROAD_LIMIT, default 1).
- What it found:
  - 128 places with a 1.5-block jump. The road ramp slabs were worked out per chunk with wrap-around, so steps across chunk borders got no slab. The fix is build_world.ramp_cells, computed once for the whole world, with a self-check.
  - Full 1-block steps where a road climbed on two cells in a row. tools/grade.py now limits every road to half a block per metre: the midpoint of the upper and lower envelopes, then rounded, which guarantees no two full steps in a row. layers.py grades the roads (2,705 cells moved, max 0.9 m), and features grades them again after bridges raise some road, before anything is placed on it.
  - Winter Wonderland's snow had replaced ramp slabs there; snow now stays off them.
  - Reading Bridge: a footbridge mapped beside the road deck sat 2 above it. Road bridges are now built first, and a pavement bridge beside a road takes the nearest road cell's deck height.
- Result: across 2.1 M neighbouring road/pavement pairs, every step is 0 or half a block (0 drops over 1, 0 full-block steps). Both road bridges are smooth end to end. Caversham Bridge's separately mapped pavements meet the bank with at most a 1-block step.
- Server copy swapped to the graded-roads build (same method: unload --no-save, replace region/ and entities/, keep the server's level.dat, load). Still adventure mode; log clean.
- 2026-11-17 Bridge "forts": the parapet wall ran right round each deck, including across the road where the street runs off it (Reading Bridge north end, both ends of Northbrook Road), so the ends looked like battlements. Now there's no parapet where the deck meets a street. 0 walls standing in streets, road_check still 0 drops over 1. Server: adjrobinson given LuckPerms mv.bypass.gamemode.Cavcraft so creative (flying) survives Multiverse's world gamemode.
- 2026-11-17 Server copy swapped to the no-fort bridges build (same method). Log clean. 206 Kidmore Road (semi w151096536, 206 is the half towards 202/204) front path: /execute in minecraft:cavcraft run minecraft:tp @s 2547.5 74 1943.5 -125 0 (minecraft:tp, as Essentials' /tp rejects @s).
- 2026-11-17 Footpaths (user, from Kidmore Road: "there's a footpath along here, we need to do better with foot paths"). Houses set more than 14 m back from the road (a wide verge or slip road in front, like the 200s on Kidmore Road) had no front path, drive or garden boundary: front_paths gave up past 20 m. Now a 2 m pavement runs along such rows 8 m out from the doors, joining each house to its neighbours (819 doors), and the usual front paths, drives and hedges follow it. OSM footways, cycleways and pedestrian ways with no surface tag are now paved (they were dirt paths). road_check still 0 drops over 1.
- 2026-11-17 Houses review (user: "no diagonal houses, rebuild them, make them look like real houses, add footpaths, add house numbers"; "a lot of the doors close and you can still get in"):
  - Square houses: layers.square_houses turns each attached group of house-type buildings (a terrace, a pair of semis, a house and its garage: outlines sharing corners) about its centre to the nearest right angle, so walls are flat, not stair-stepped. 17,851 outlines in 11,467 groups (whole extract). Groups over 1,500 m² (flats, schools, shop blocks) keep their angle. Squared houses are drawn after the rest, into free cells only.
  - Sealed doors: a front door only goes in a straight wall cell (one outside face, wall either side, a room behind), because on a stair-stepped corner you could walk round a closed door. 27 doors checked on Kidmore Road: none has a gap beside it.
  - No flowers or shrubs within 2 blocks of a doorstep.
  - House numbers: buildings.json keeps addr: tags, and address points inside a building pass their number to it (5,377 numbered). A dark oak plaque with the number hangs on the wall beside each front door (5,262 placed). Houses with no number in OSM have none.
- 2026-11-17 Realism pass, part 1 (the school first):
  - **The Heights Primary School** (landmark w1062444336). It was built after the LiDAR survey, so it came out as a 1 m wall round an empty floor. Now:
    - a two-storey flat-roofed school squared to the grid: buff brick, tall window bands, a stone band between floors, coloured panels upstairs
    - a glazed entrance with a canopy, "THE HEIGHTS / PRIMARY / SCHOOL" over the door, lamp posts either side
    - grounds (features.heights_school), turned with the building: a weldmesh fence with a brick-pillared gate and name sign, a tarmac yard with hopscotch, a four-square court and a painted snake, the games court in green with white lines and a 3-high fence, lamp posts, lights round and inside the building
  - **School drive** from Upper Woodcote Road (w37000897) is a 6 m road with pavements both sides (layers.SCHOOL_ROADS).
  - **New buildings with no LiDAR height** (fit_roof): any building now gets two storeys with a flat roof.
  - **Squaring**: buildings were counted twice (area and closed line), which doubled group sizes; fixed. Schools, shops, churches and pavilions are squared too, never into a road or pavement. 20,755 outlines.
  - **Play parks** (features.play_parks): a fenced play area at every mapped playground and in every park with none. 23 built, including Albert Road Recreation Ground. Each has swings, a slide tower, a climbing frame, a roundabout, safety tiles, benches, a lamp and a sign.
  - **Zebra crossings** squared to the grid: 3-wide stripes kerb to kerb, white slabs over ramp steps, red tactile paving at each end.
  - **Chains**: the block is iron_chain in 1.21.11, so the earlier chains were missing. Fixed.
  - **New tool, tools/eye_view.py**: player's-eye pictures from the region files, for checking while the game is busy.
  - **Server**: the kids can fly in adventure mode (essentials.fly) and Cavcraft allow-flight is true. Their spawn points are outside 206 Kidmore Road.
- 2026-11-17 Realism pass, part 2 (finishing the review list):
  - **Town-centre blocks squared**: groups over 1,500 m² now turn to the grid too when their walls all agree on one angle (16 more blocks in the map, up to 20,000 m²). Terraces that bend round a corner keep their angle, because turning them as one would push the ends into the road.
  - **More house numbers**: unnumbered houses on the same side of the same street as numbered ones carry the numbering on, filling gaps (12, ?, ?, 18) and running past either end of a numbered run in the same step (odds/evens, or 1-by-1). That added 326 houses, about 5,700 numbered in all. Streets where OSM has fewer than two numbers on a side stay blank, because there's nothing to count from.
  - **Pavements follow OSM sidewalk tags**: sidewalk=no/none/separate, sidewalk=left/right and sidewalk:left/right/both are all read. A side with no pavement, or with its own mapped footway, gets none (OSM marks about 570 roads with no pavement on one or both sides, and about 400 with a separately mapped footway).
  - **House styles**: every street already has a style from the photo survey (159 classified from Mapillary and Commons, the rest from the nearest photographed street of the same era), so no new photos were needed.
  - Checked: road_check 0 drops over 1; eye_view on Hemdean Road shows pavements, low brick front walls and houses matching the Mapillary sheet; the big Church Street block has straight walls. eye_view now finds plural textures (bricks, tiles).

## Status: review list done (2026-11-17)
All of the user's review items are done: school and drive, square houses and town blocks, sealed doors, footpaths and pavements (with sidewalk tags), house numbers (where OSM can give them), play parks, zebra crossings. Only the Bedrock conversion is still open, and that's the user's call.
- 2026-11-18 Release v0.1 zip updated and server copy swapped to the realism pass 2 build (same method: unload --no-save, replace region/ and entities/, keep the server's level.dat, load). Nobody was online. Log clean, still peaceful.
- 2026-11-18 Caversham Heights pass, part 1 (user: "focus on cav heights, make the roads smooth, make any road markings make sense, review the heights school and church images"; "the road up to the school needs editing too"):
  - **Smooth roads** (tools/roads.py, layers): every road's mapped centre line is rounded at its bends (Chaikin) and drawn 4x finer, keeping cells at least half covered, so edges are even at any angle and widths don't wobble. Footpaths never paint across a road. Road heights are smoothed along the road (Gaussian, 4 m), so each one-block step is one clean line across the road. road_check still 0 drops over 1.
  - **Turning circles**: OSM turning_circle nodes become a round head 15 across at the end of the close (turning_loop: 20 across with a grass island).
  - **Road markings** (features.streets): the centre line stops 7 m short of junctions between main roads, crossings, signals, mini-roundabouts and the road's own ends. Every side road gets a dashed give-way line where it meets a road at least as big (569). Mini-roundabouts get a white dot.
  - **The Heights Primary School site**, laid out from an Esri aerial photo (new tools/aerial.py) and squared to the grid like the school:
    - the drive runs into a forecourt aisle with the staff car park to the west and the pavilion car park to the east, marked bays and parked cars, and a zebra with beacons from the drive's pavement to a paved plaza at the school gate
    - a 4 m path runs south from the plaza between the school fence and the field, replacing OSM's thin diagonal path; the field path runs along the south fence
    - the fence now leaves the car park outside; the gate is on the east side at the plaza
    - roof: grey parapet, sedum green roof, rows of solar panels on the west half; a white canopy on the south side
    - the tennis club: red surround, four green courts two by two with lines and nets, a mesh fence
  - **Squared houses read the right LiDAR**: a house turned to the grid used to read heights from under its turned outline, which is partly garden. Each cell now reads from where that part of the house really stands (buildings.json "turn"), so roof heights, bungalows and towers come out right.
  - **Attached houses share one look**: both halves of a pair of semis and every house in a terrace get the same walls and roof. Mock-Tudor houses get a white upper floor under the beams.
  - **Churches**: Caversham Heights Methodist (from street photos): red brick with stone bands, dark tile roof, a 5 m corner tower with a spire. St Andrew's, Albert Road (new landmark, from a Commons photo): brown stone, pale dressings, slate roof, lancets, a bellcote.
  - New tools: tools/aerial.py (aerial photo of a box), tools/top_view.py (the built world from above in true colours). eye_view textures now live in .downloads/tex.
- 2026-11-19 Caversham Heights pass, part 2: house styles street by street from Street View.
  - 85 Heights streets looked at on Google Street View (2 to 5 points per street, both sides). For each one the survey records the share of each wall finish, upper floors that differ (render over brick), mock-Tudor, roof colours, bungalows, detached/semi/terrace, era, front boundary, verges and the road itself. It's in docs/heights_survey.json: 10 high confidence, 39 medium, 34 low (hedges hide the houses), 2 none.
  - tools/styles.py turns each street's measured shares into its style (12 slots in proportion), keeps the era family for bays and details, and takes the surveyed front boundary (hedge, low wall or open-plan lawn). 109 streets are now measured; closes nobody looked at take the nearest measured street.
  - Bungalows come from the real LiDAR heights, and agree with Street View: Kelvedon Way 100% low vs 95% seen, Gurney Close 81% vs 85%, Haldane Road 79% vs 80%, Kidmore Road 6% vs 5%.
  - Streets the survey saw a centre line on get one, as well as the main roads.
  - road_check 0 drops over 1.
- 2026-11-19 Pushed, release v0.1 zip updated and server copy swapped to the Caversham Heights build (same method). Nobody was online. Log clean.
- 2026-11-19 Street View survey of the rest of Caversham, section by section (user: "do the main caversham center review, do the rest of cav section by section", "keep the photos"):
  - The town is split into sections (town centre, Lower Caversham, Hemdean/St Anne's, Emmer Green, Caversham Park; the Heights again, this time keeping photos), each a folder in .downloads/ref/sv/ with views.tsv (street, view, Street View URL), img/ (every screenshot, 935 so far), result.json and notes.md; README.md and BRIEF.txt explain the layout and how the helpers worked. The text files are copied to docs/street_view/ so they're in git; the photos stay in .downloads (git ignores it).
  - Done: the town centre, Lower Caversham, Hemdean/St Anne's, Caversham Park c in full; parts of Emmer Green, Caversham Park and the Heights redo. Then Google Maps went blank in the app's browser pane (net::ERR_BLOCKED_BY_CLIENT) for every helper. docs/street_view/RERUN.md lists the 162 streets still to do; their entries say "not surveyed".
  - tools/styles.py reads every section's result.json as well as docs/heights_survey.json, keeps the more confident reading where a street was surveyed twice, ignores material names it doesn't know, keeps the "town" type (shopfronts) on streets that are mostly shops, and gives shopping streets the fascia colours the survey saw (Prospect Street: dark green, black, red).
  - 318 streets now have their own Street View reading. road_check 0 drops over 1.
- 2026-11-19 Heights survey redone with photos (user: "keep the photos"): all 85 Caversham Heights streets again, in 0_heights_a/b/c, 413 screenshots kept. Google Maps loads in the browser pane again. 1,306 photos kept in all; 320 streets have their own Street View reading. Still to do: 82 streets in Emmer Green and Caversham Park (docs/street_view/RERUN.md). road_check 0 drops over 1.
- 2026-11-19 Rerun of the last 82 streets (Emmer Green, Caversham Park) stopped: Google Maps went blank in the browser pane again (net::ERR_BLOCKED_BY_CLIENT on its scripts), no new photos. Each section's notes.md says so; docs/street_view/RERUN.md still lists the 82. Nothing to merge, world unchanged.
- 2026-11-19 Pushed, and release v0.1 now has the world with the Heights redo (Street View styles from 320 streets). Server not swapped yet.
- 2026-11-19 Street View screenshots kept local on purpose (user): .gitignore now blocks images anywhere under docs/street_view and any sv/*/img folder; CLAUDE.md says never commit, upload or publish them.
- 2026-11-19 docs/area.png (a Google Maps screenshot of the outline) taken out of git, kept in .downloads/ref/google/; BRIEF.md points there. No Google images left in the working tree.
- 2026-11-19 History purged (user OK): docs/area.png (Google Maps screenshot) and docs/caversham-lakes-beach.webp removed from every commit with filter-branch, main and tag v0.1 force-pushed. Both images kept in .downloads/ref/; the old history is backed up in .downloads/cavcraft-backup.git. A fresh clone of GitHub has neither file. GitHub still answers old commit 05b05ef by its hash until its own cleanup; only GitHub Support can remove it sooner.
- 2026-11-19 Street View survey finished: the last 82 streets (Emmer Green, Caversham Park) done now that Google Maps loads again. 458 streets: 399 surveyed, 59 (no coverage: private roads, closes) take their nearest surveyed neighbour's style. Photos stay local in .downloads/ref/sv/*/img; text results in docs/street_view/. World rebuilt; road_check 0 drops over 1.
- 2026-11-25 Pushed; release v0.1 has the world with the finished Street View survey; server swapped to it (region/entities replaced, server level.dat kept, loads cleanly).
- 2026-11-25 Houses you can live in (user: glass everywhere, glass stopping you going upstairs, doors you can walk round, numbers missing):
  - Windows only in outside walls (one side open to the garden): none in party walls, walls between a house and its extension, or stepped corners; 2 wide with 3 of wall between. Glass down a third (audit box Kidmore Rd: 15,541 -> 10,161 blocks, glass inside buildings 1,691 -> 0). Brick between the storeys stays brick, so windows don't run into one strip.
  - Stairs: a free cell at the foot, 3 steps and a free landing on the first floor, all kept clear (the hall behind the front door used to wipe the first step; furniture could block the landing). 6,555 of 6,615 two-storey houses have a full staircase.
  - Garden sheds are 3x3 with a room inside and the door into it (they were solid 3x2 lumps with a door onto planks).
  - House numbers on every house: rows with one or no known numbers are counted along the street (odds/evens, opposite to the other side); 3,333 guessed (direction along the street assumed, so a guessed number can be a few off; 10 that would repeat a real number get a letter, 12a), 8,899 plaques in all. White glowing text on the dark oak plaque, beside the door on the free side, or over the door if both sides are taken.
  - Survey: 76 streets were rated low; 6_low_a/b/c (docs/street_view) have fresh viewpoints for 69 of them and LOW_BRIEF.txt. Not run yet: Google Maps is blank in the browser pane again.
  - road_check 0 drops over 1.

### 2026-11-25 — House fixes live
Pushed 643d1ae, uploaded the rebuilt world to release v0.1 (43 MB), and swapped it onto the server (unload, new region/entities, poi removed, load; log clean). Google Maps works in the pane again, so the second-look survey of the 69 unclear streets (6_low_a/b/c) is running.
- 2026-11-25 Second look at the 69 unclear streets (6_low_a/b/c, new viewpoints along each street): 20 now medium, 20 still low, 29 none (no Street View there, or every view landed on the next street). styles.py keeps the more confident reading, so 20 streets now have a better one. Photos stay in .downloads; text results in docs/street_view/6_low_*.
- 2026-11-25 Parks and pitches (features.leisure), for every mapped one, not just Clayfield Copse:
  - Tennis: 17 courts now have green surfaces with white doubles/singles/service/centre lines, a red surround, a net across the middle, and a mesh fence around each group of courts with a gate on the south side. No grass tufts on them. Caversham Park Tennis Club (Clayfield Copse) has its six courts in two rows of three.
  - Football: goals (posts and crossbar, 7 wide) at both ends. Basketball: hoops on posts. Pitches mostly covered by a bigger one are skipped (hidden_pitches, 3 of them).
  - Pitch axes now come from the outline's tightest rectangle (rect_axes). The old SVD tilted them because the closing corner counted twice, so halfway lines and nets ran crooked.
  - Skate parks: concrete with a quarter pipe at each end and a box with a rail.
  - From the map's points: 17 sculptures (wooden carvings or stone, a sign with the name, e.g. Clayfield Copse's Squirrel and Spider's Web), 4 shelters, 7 picnic tables.
  - Tennis clubs no longer get a play park dropped in the middle.
  - road_check: 0 drops over 1.
- 2026-11-25 Parks build pushed (0c4778a), uploaded to release v0.1 and swapped onto the server; log clean.
- 2026-11-25 Park pass (looked at Christchurch Meadows, Caversham Court Gardens, Balmore Walk, View Island, Mapledurham Playing Fields, Clayfield Copse from above; read up on Caversham Court and Christchurch Meadows):
  - Big tennis outlines now hold as many courts as fit (a court with run-off is about 34 x 17): Christchurch Meadows 2, the Peppard Road club 8, the Walled Garden site 4; 29 courts in all, up from 17. Before, a big outline got one court in a sea of red.
  - Statues mapped as memorials get built too: Caversham Court's two Griffins at the top of the steps (19 sculptures/statues in all).
  - Checked and left alone: park trees come from the LiDAR canopy, so they're real; Caversham Court's walls, hedges and 1663 gazebo, Christchurch Meadows' paddling pool, play area and war memorial, and View Island's paths were already built. The magenta in the top views is only the preview's missing colour for allotment crops and berry bushes.
  - road_check: 0 drops over 1.
- 2026-11-25 Landmarks pass: checked which notable places in OSM weren't styled yet (pubs, schools, wells, memorials).
  - The Griffin and The Crown restyled from Mapillary photos (tools/look.py). They were already styled from OSM points by landmarks.PUB_POINTS, which overrides LANDMARKS, so the new looks went there. Griffin: red brick, white upper storey with black-and-white gables, grey fascia, dark tiles. Crown: yellow brick, dark teal painted upper storey (new wall finish painted_teal = cyan terracotta), teal fascia, red clay hipped roof (PUB_POINTS can now set roof_kind).
  - Landmarks can now set a different upper-storey finish ("upper").
  - St Anne's Holy Well, Priest Hill: a flint well-head round water, with a name sign. The King's Spy Oak (a real LiDAR tree) gets a name sign. Name signs now go on the first side clear of buildings (before, one replaced a house window).
  - Not done yet: Queen Anne's School (no single building in the list), The Clifton Arms (no clear photo), Highdown School (still the general school style).
  - road_check: 0 drops over 1.
- 2026-11-25 Landmarks build pushed (55af56b), uploaded to release v0.1 and swapped onto the server; log clean.
- 2026-11-25 More landmarks:
  - Queen Anne's School main building (w160826605, Mapillary): red brick, white bands and trim, tall windows, a domed turret with a cupola.
  - The Clifton Arms, Gosbrook Road (Street View, screenshot kept local): white-painted ground floor, red brick upper storey, black fascia, slate. Its OSM point sits just off its outline, so add_pub_points now takes the nearest building within 6 m (3 pubs styled now, was 2).
  - Highdown School still uses the general school look: its buildings are inside the grounds, out of sight from the road.
  - road_check: 0 drops over 1.
- 2026-11-25 Queen Anne's School, and going inside big buildings (user: "You should be able to go into the school right?", "get lots of photos of queen annes, it's massive like hogwarts"):
  - Sources: the Historic England list entry (1155905: Waterhouse's 1870s red brick house, stone quoins and dressings, coped gables, grouped chimneys, slate roofs, Bloomfield's chapel), the school's and press photos (kept in .downloads/ref/qas/, not committed), and the Google aerial view (looked at only, nothing saved).
  - Fixed a duplicate LANDMARKS key: the last pass had overwritten the school's slate roof with red tile. Now: red brick, sandstone dressings, slate hipped roofs (each wing gets its own ridge), about 40% ivy (vines in clumps up the outside walls), and chimney stacks along the ridges at least 14 blocks apart. Six more campus buildings round the quad are styled to match, including the octagon.
  - Big buildings (not houses, churches or garages; 40+ m2) now have an inside you can explore. Each storey gets one flight of stairs per 600 m2, each in its own place. Rooms are about 7x7 with a doorway in each wall and a lantern, and schools get rows of desks. There is also a door in the middle of each straight side where the ground outside is level, as well as the front door. The build has 597 flights and 1561 side doors.
  - road_check: 0 drops over 1. The roof-kind counts in the build stats move between identical runs, so something in the roof fit isn't deterministic. This was already the case and isn't looked into yet.
- 2026-11-25 More landmarks and parks (user: "keep going"):
  - Highdown School: Caversham Grove (w153747654) and Norman Shaw's wing (w1252277450) are styled from the Historic England listing (1157071), since neither can be seen from the road. Red brick, white stucco string course, red tile hipped roofs and chimney stacks.
  - The Moderation pub (213 Caversham Road) is south of the river, outside the built area, so there's nothing to style.
  - Benches within 20 blocks of water now face the nearest water instead of all facing north, so the Promenade, Hills Meadow and Christchurch Meadows benches look out over the Thames.
  - road_check: 0 drops over 1.
- 2026-11-27 House numbers, survey details and gables (user: "fix all those houses / landmarks, and put all the house numbers on each house", "make it the correct number plaque or house name", "have you gone through the surveys and rebuilt houses to look more like the surveys?"):
  - **Real numbers from open data**: new tools/addresses.py reads HM Land Registry Price Paid Data for RG4 and RG1 (every sale since 1995: number or name, street, postcode) and each postcode's centre from postcodes.io, into build/addresses.json (607 of our streets matched). layers.py now gives houses with no OSM address the number their place between the two nearest fixes on the street gives (a fix is a postcode centre with its middle number, odd and even apart, or a house OSM has a number for), moved to the nearest number on record that is free. Which side is odd comes from the row's own numbers or from fixes not across the road. 3,009 houses are numbered this way; 422 are still counted along the street (no records for the street); 16 houses on house-name streets take a name on record nearby.
  - Accuracy, measured with NUM_TEST (hides known OSM numbers, then compares): hiding every third number, 74% come back exact and 92% within 6; hiding whole streets, only 4% exact and 46% within 6 (median 7 off, about three doors). So the 5,374 OSM numbers are right, numbers filled in between them are mostly right, and streets OSM has no numbers for are the right range and side but often a few doors out. A run-by-run method (each postcode's numbers dealt out in order) tested no better and was dropped.
  - Every home now gets a number and a plaque: houses under 25 m2, houses over 40 m from a named road and houses whose addr:street isn't the nearest road are numbered too; a house with no road within 15 blocks faces the nearest road however far; a house too crooked for a sealed door still gets a door on open ground (11 of them). Doors are never put in a party wall now. Plaques show the house name (over up to three lines) and the number. 9,165 plaques; the 60 numbered buildings without one are shopfronts in the centre, which carry a fascia.
  - **Survey details that were being lost**: fenced fronts (33 streets) were built as brick walls and are now spruce fences; "mixed" fronts (40 streets) now vary house by house (hedge, wall, fence, open) instead of falling back to a guess by era; white weatherboard or cladding on the upper storey (26 streets) was dropped as an unknown finish and is now birch planks. Not used, on purpose: the bungalow share and tree notes (heights and trees come from the LiDAR), building form (from OSM) and the free-text road notes.
  - Roof kinds no longer change between identical builds: a tie in an attached group's roof kind was broken by set order, which Python randomises per run. Ties now go hip, gable, flat.
  - Landmarks: new "gables" option (coped gables with a window standing up from the eaves along straight walls, a short ridge running back). Queen Anne's has 7-wide gables on its south, west and east fronts; Caversham Grove has small gabled dormers.
  - road_check: 0 drops over 1.
- 2026-11-27 Pushed 6ddced4 (five commits), uploaded the rebuilt world to release v0.1 (43 MB) and swapped it onto the server (unload, new region/entities, poi removed, load). Nobody was in Cavcraft; the log shows no Cavcraft errors.
- 2026-11-28 Checking pass and "do it all until it's amazing" (plaques, big buildings, landmarks, numbers):
  - **Plaques checked against the data**: every sign in the built world was read back from the region files and compared with build/buildings.json: 9,150 of the homes' plaques carried exactly their number or name. Found and fixed: 20 plaques whose number list ran off the sign ("42 & 43 & ... & 50" is now "42-50"); shops and houses with a shop front carried no number (the number is now the last line of the fascia sign, or a sign of its own). Numbered homes without any sign: 60 -> 15 (slivers of a few cells, and four on Church Road with no free wall).
  - **Big buildings follow the LiDAR instead of being one block** (layers.split_big): an outline of 600 m2 or more is often one polygon round several wings and a yard. Open ground inside one (40 m2+) is now a paved courtyard (20 opened), and wings whose heights differ by 4 m or more become buildings of their own with their own eaves and roof (22 wings split off 15 buildings: Caversham Park's centre and wings, Queen Anne's, the Waitrose block, the telephone exchange...). Wings of one building get a doorway through the wall between them where their floors are level.
  - **Queen Anne's School**: was one slab at a single height. Now five ranges round two real courtyards (split at 3 m for this one building), with the gables and ivy on the tall ranges only, and Bloomfield's chapel at the east end as its own wing: gable slate roof, pointed windows, pews and an altar inside (placed from the aerial view, looked at only).
  - **Landmarks from photos** (the named buildings not yet styled, largest first, where a photo shows them): Grace Church, Emmer Green (white render, slate, white battlemented tower); the New Testament Church of God, Church Street (the old cinema: cream render, parapet); Miller & Carter / The Grosvenor (red brick, white upper storey, dark tiled hips, stacks); Reading Crematorium (red brick, red tile, a domed tower). Not done: Sherriff's Boathouse, the Weller Centre, the Milestone Centre and Mapledurham Pavilion have no usable photo.
  - **House numbers from each house's own postcode**: new open data, OS Open UPRN (where every address is) joined to the ONS UPRN Directory (its postcode), cut to our box by `tools/addresses.py points` (56,753 address points). Each house now knows exactly which postcode it is in, so a postcode's houses along one side of the road take that postcode's run of Land Registry numbers in order, instead of a number interpolated between postcode centres. Also fixed: the old pass took any street with both odd and even numbers for one numbered 1, 2, 3 in a row, which is nearly every street. Odd/even or in-a-row is now decided from one-sided runs (a postcode or row all of one parity), and a dead-end close with nothing to go on is taken as in-a-row. With nothing else to go on, odd numbers go on the left going out of town.
  - Accuracy (NUM_TEST=street, hiding every number on a third of the streets OSM has numbers for): exact 4% -> 23%, within one door 18% -> 40%, within three doors 46% -> 57%. Hiding every third number: 74% -> 76% exact. So streets with no OSM numbers are still often a door or two out; reading the numbers off Street View was tested and dropped (the saved views are 480x360, numbers can't be read).
  - **Survey fields cross-checked, nothing changed**: the surveyed bungalow share against LiDAR heights street by street: 3 of 66 streets disagree by more than 0.4 (Gayhurst Court, Southview Park, Fraser Avenue: the survey says no bungalows, the LiDAR says low roofs). The LiDAR is the measurement, so heights stay as they are.
  - Final build: 1,742 houses numbered from their own postcode, 1,282 by interpolation, 398 still counted along the street. Signs read back again: 9,185 homes carry their number or name, no line too long for a sign. 562 big-building stair flights, 1,612 side doors, 47 doorways between wings. road_check: 0 drops over 1. Looked at in the game (mc_view): four sample streets, Queen Anne's, the crematorium, Grace Church, Caversham Park and two plaques. Not pushed or swapped onto the server yet.
  - Follow-up the same night: courtyard carving also cut into buildings newer than the LiDAR (the Waitrose block, a block of flats under construction), so it is now limited to buildings checked against the aerial view (Queen Anne's only; 2 courtyards). Elsewhere low ground stays building and becomes a low wing (47 wings split off in all, 65 doorways between wings). Colonnades, terraces and shop names go on the main wing only. Later numbering passes now count "12;14" plaques as taken: streets with the same number twice 294 -> 202 (of 10,330). CREDITS.md now credits Land Registry, OS Open UPRN, ONS and Royal Mail data. Read back and seen in the game: the chapel has pews, candles and stained-glass lancets under a slate roof; a name-and-number plaque beside a door behind a spruce fence. Final: 9,181 homes' signs match, road_check 0 drops over 1. Not seen close up: Caversham Park after the split (the shot was inside a tree), a weatherboard front, a doorway between wings.
  - Released: commits pushed, Cavcraft.zip (43 MB) uploaded to v0.1 and swapped onto the server (nobody was in the world; it reloaded cleanly).
  - **Details from a reference build** (a Planet Minecraft pair of 1930s semis, studied from its screenshots; neither schematic could be downloaded and no blocks were copied): on interwar streets the survey marked mock-Tudor, the two-storey bay is white with a brick band between the floors and carries a half-timbered gable whose roof runs back into the main roof (148 houses); other interwar bays take the rendered or tile-hung upper material of their house; front garden walls get brick gate piers with stone caps beside each gap. Seen in the game: one gabled bay. Signs read back: 9,180 match. road_check 0 drops.
  - Released the gables build (pushed, uploaded, swapped onto the server). Then **centre lines moved to the middle of the road as built**: the mapped centre was often a block or two off the built road (Henley Road two blocks out along its length); each dash now sits at the measured mid-point between the kerbs, smoothed along the road, one shift per dash. Line cells within half a block of mid-road: 69% -> 82% (the rest are beside junctions and lay-bys, or on even-width roads). Gate piers limited to posts in line with a gap (they had made walls look like battlements). Seen: Henley Road from above, Piggotts Road in the game. road_check 0 drops.
  - **The Winter Wonderland wheel turns** (tools/wheel.py): rim, light ring, lamps, spokes and the 20 gondolas are display entities; a datapack (world/Cavcraft/datapacks/cavwheel, written by the build) turns them while the lever on the new boarding platform is on, one turn in 80 s. Right-click a gondola to sit in it. State lives on the hub marker, so a rebuilt wheel starts from rest. Tested headless with the lever forced on: pack loads with no errors on 1.21.11, the wheel turns, an armour stand seated in a gondola is carried round. Not tested: flipping the real lever, a player riding, the Paper server. WHEEL_BLOCKS=1 builds the old block wheel (for a Bedrock conversion). **Server**: datapacks load from the main world only, so copy Cavcraft/datapacks/cavwheel to ~/server/world/datapacks/ and run "minecraft:reload" (needs its own OK).
  - Released the turning wheel (pushed 36b62e1, uploaded, swapped onto the server); cavwheel datapack copied to the server's world/datapacks and reloaded: pack enabled, four cw objectives present, no log errors. Carriages checked side-on mid-turn in the game: all floors down. Still untested: the real lever and a player riding, on Paper as a non-op.
  - README places table: added Albert Road Park (/tp 2470 72 2370) and Mapledurham Playing Fields (/tp 1900 71 2580); both checked from above, heights from the ground layer.
  - README: removed the Rebuild command list from the bottom (the steps are in PROGRESS.md and CLAUDE.md).
  - **Shops you can walk into, fitted out for what they sell** (tools/shops.py): every building with a mapped shop, café, pub, bank etc. (154 units) gets an open doorway on its street side with its name over it, hidden lights and a themed layout; a building with several shops (parades, the precinct with Waitrose) is split between them by nearest map point with partition walls. Goods are real items shown as item_display entities (about 3,200; they can't be taken): tools in every tier in hardware shops, bread and cakes in bakeries, food in supermarkets, discs in the music shop, and so on for ~30 kinds. Brand colours on fascias (Tesco, Waitrose, Budgens, Londis, Boots, Costa...). Big shop floors lose the storey above for a taller ceiling. Shop buildings no longer get house furniture or stairs, so their upper floors can't be reached.
  - **Petrol stations** (features.petrol_stations): the four mapped canopies were never built (building=roof is skipped). Now a white roof 6 m up with a two-colour fascia (BP green/lime, Shell yellow/red, the two Esso/Tesco Express sites white/light blue), lights under it, raised pump islands between the mapped lanes with pumps and columns, and a price sign by the main road. Stations outside the red line (the Tesco-branded ones, other BPs) are not in the world.
  - **Emmer Green pond** (features.duck_pond): muddy reedy margin, lilies, a central island with a duck house and tree, post-and-rail fence on the road side, benches, a sign, 8 "ducks" (named chickens) and 3 frogs.
  - Checked in the game (stations, Waitrose, Budgens, a hardware shop, the pond); road_check 0 drops. Not released: world/ is ahead of the server.
  - Released the shops, petrol stations and pond build (pushed 0e5cbbe, uploaded, swapped onto the server; datapack unchanged). No errors in the server log after the load.
  - **Shops reviewed all over** (user feedback after walking round). tools/shop_check.py now walks every shop in the *built* world (door present and open, clear both sides, every floor cell reachable): 157 checked, 156 fine, 0 that can't be entered (one 9-cell massage room is nearly all furniture). Fixes that got it there: shop windows were unjoined glass panes (invisible posts that block you) and are now glass blocks, and only on the wall with the door; every shop has a real door left open (double on big shops); stands that sealed off corners are removed until all floor connects; doors can sit on zigzag walls of streets at an angle (Church Street); street furniture mapped inside a wall or in a doorway is moved out.
  - **Waitrose** (user's photos, kept local): the map's outline is built as wings, so the street-face block was a separate empty building. Now brown brick to Church Street with green picture panels, double entrance doors at the alley end cut through to the shop floor, the exit onto the alley; the mapped building_passage (the alley to the car park) is cut through, 2 wide, as are the three other mapped passages.
  - **Papa Gee**: red shopfront, black fascia, pizzeria inside (lit ovens in brick, tricolour tablecloths, pizza = pumpkin pie). **Fourbears Books**: not on the map; placed as no. 23 Prospect Street by house-number estimate (could be a door out), books to the ceiling, lecterns.
  - **Signal crossings**: a pedestrian crossing is mapped as the crossing plus a signal node on each approach, which built six poles and no markings. Now one crossing: two poles, two rows of studs, red tactile paving and, away from junctions, half-width stop lines on the correct lane, zig-zags along both kerbs and guard rails, all following the road's own line. All 30 zebra and signal crossings reviewed from above. road_check 0 drops.
  - Not seen in the game this round (the user's launcher was open, so no mc_view): Waitrose front, Papa Gee, Fourbears, the crossings' rails and poles.
  - Released the shop review build (pushed 5daf346, uploaded, swapped onto the server; datapack unchanged). No errors in the server log after the load.
- 2026-12-02: **Glass check**. New `tools/glass_check.py world/Cavcraft` reads the built world and lists panes and iron bars whose arms don't match their neighbours (post / dangling / gap; lone poles are only counted). First run: 3,119 real faults. Causes and fixes:
  - Footbridge railings (bridge_stamp) were bare bars, so every railing was a row of sticks: now armed towards the next railing cell.
  - Flat-block balconies (houses.py) used plus-shaped panes sticking out into the air: now a sheet along the wall, bent at corners.
  - Riverside rails, weir rails, the Winter Wonderland yellow balcony rails (the same bare-pane mistake as the old shopfronts, 18 blocks), goal nets: one `join_panes` pass over every feature stamp joins same-block neighbours and trims arms that point at nothing.
  - After: 27 faults, all on the Caversham Weir footbridge where the bridge railing and the weir railing run side by side (a doubled rail; needs a look in the game). road_check 0 drops; shop_check unchanged (156 of 157 fine).
  - Not seen in the game (launcher open); eye_view can't show arms.
- 2026-12-02: **Street references, what is left**. 399 of 458 street names already had a photo survey; 21 streets (277 buildings) have no Street View at all. Six of those are Emmer Green Drive, the Bovis estate being built on the old Reading Golf Club (The Fairway, James Braid Drive, Jono View, Michael King Way, Putting Green, Saunders Drive): they were inheriting bungalows and interwar render from neighbours, now `modern` red brick in docs/street_survey.csv (source: developer's site and the estate glimpsed from Kidmore End Road). The other 15 (Highdown Avenue, Greystoke Road, Deans Farm...) still follow their nearest street. Rebuilt; glass 27 (weir only), roads 0 drops, shops unchanged.
- 2026-12-02: **Walls, fences and the weir footbridge**. glass_check now also covers walls and fences (a post only counts if the builder gave it no arms at all; headstones and table legs are written out as deliberate posts). Found about 2,200 wall and fence pieces drawn as separate posts: landmark parapets (Caversham Park mansion, the library), road-bridge parapets, lamp-post arms, the ice rink barrier. All joined (houses.connect for parapets, an arm table in bridge_stamp, bare walls/fences in join_panes). The 27 leftover bar faults were the Caversham Weir footbridge: the generic footbridge deck and two 2 m spurs were stamped over the weir's own walkway, and a walk test showed the crossing was blocked. Those four ways are now skipped (WEIR_WALK); the walkway is two wide with rails both sides and the walk test crosses end to end. Emmer Green Drive rows: only The Fairway and James Braid Drive are confirmed by the developer's pages; the other four are inferred from position and names. Not seen in the game.
  - Released the glass, wall, fence and weir build (pushed ce09907, uploaded, swapped onto the server with nobody online; datapack unchanged). No errors in the server log after the load.
- 2026-12-11: README places table: added Clearwater Court (Thames Water), `/tp 3735 50 4235` on the forecourt south of the ring (already built as a landmark). Not pushed.
- 2026-12-13 Show-and-tell printables (user: a book, a poster and a flyer with a QR code; school, Winter Wonderland, lock, centre, Albert Road Park, St Anne's Well).
  - **St Anne's Well** (n5764226378, Priest Hill) is now its own build from Street View: a square stone well-head with a pale inscription stone facing the road, red brick above, a domed iron grille over the dry shaft, a drinking bowl and a bench. The bus stop named "St Anne's Well" no longer gets a well-head of its own.
  - **The Heights Primary School** compared with the aerial photo again: layout, roof, canopy, games court, car parks and tennis courts agree; nothing changed. Not seen in the game this round.
  - **tools/showtell.py** makes docs/showtell/book.pdf (A4 landscape, 9 pages, "This is ..." plus one fact per landmark), poster.pdf and flyer.pdf (A4; the flyer's 21-place checklist is read from the README). The QR on each finished page is decoded as a self-check. README places: the school and the well added.
  - Checks after the rebuild: road_check 0 drops; shop_check 157/156/1/0 as before; glass_check 49 faults in 25 places as before.
  - Still to do: the PDFs so far use from-above stand-in pictures because the user's Minecraft was open (no mc_view). Real photos, then commit the PDFs. The new well is not in the release or on the server yet.
  - Show-and-tell words (user): "free" removed from the book, poster and flyer; two pages added to the book on how it was made ("AI is a clever computer helper. Our AI helper is called Claude." and "A plane measured our hills and houses. Claude used that to build Caversham."), the second with a colour picture of the LiDAR heights. Book is now 11 pages. Pictures still stand-ins.
- 2026-12-13 Street-level realism pass (user: "make it realistic and don't make mistakes"; ideas taken from Arnis, Apache-2.0, read not copied; BuildTheEarth builds are not reusable, reference only):
  - **Kerbs**: the row of pavement touching the road stands half a block proud (andesite slab, smooth stone slab on town-centre paving); not beside buildings (shop doors on narrow pavements stay walk-in), dropped where drives cross (as Arnis does) and where crossings already sit.
  - **Doorsteps**: new tools/door_check.py walks every door in the built world. Before: 1,314 of 11,585 doors couldn't be walked through both ways (ground outside above the floor, or two or more below). houses.doorstep now builds stone-brick steps (up to two) outside every door, up or down to the ground. Sheds: allotment sheds were solid (now a room behind the door); back-garden sheds no longer go where a fence or a slope is across the door. After: 95 of 11,344, all one-offs (a lamp post, a parked car, a neighbour's conservatory outside a door).
  - **Trees**: no leaves within 4 m over roads, 3 m over pavements and paths, 2 m anywhere (doorways, sheds), or under a building's roof (crowns used to grow into rooms); crowns can still overhang roofs.
  - **St Anne's Well** redone from the user's photos: a round brick drum (wall corners) two courses high with a pale plaque above the drinking bowl, a domed iron cage, a round brick step to walk round, a close-board fence behind, a bench and the big tree beside it; stood a few blocks west on level ground. README teleport /tp 3168 56 3161.
  - Checks: road_check 0 drops; shop_check 157/156/1/0; glass_check 49 faults in 25 places (unchanged); door_check 95 (from 1,314). Looked at in the game: the well, Star Road, a Church Street pavement.
  - Show-and-tell book, poster and flyer now use in-game photos (docs/showtell/).
  - Book: the school page now says "It has a big playground and a games court." (user: no need to mention solar panels).

### Realism pass 2: eaves, sills, straight kerbs, clear doorways
- Roofs: the eave row carries on one block past the wall, a step lower (not over a neighbour, so party walls stay flush).
- Upper-floor windows get a proud stone-slab sill; never on the ground floor, so none sits in front of a door.
- Kerbs only where a kerb cell has a kerb neighbour: diagonal streets lose their stray single slabs.
- Plaques: a house mapped only by name (the Lock House) now gets its name plaque; 9,129 homes plaqued.
- Doorsteps are stamped last, so school yards and paths no longer bury them; no porch hood over steps that climb
  out of a sunk doorway; parked cars and street lamps keep clear of doorsteps.
- Book: "Our clever helper" now shows Highmoor Road instead of repeating the town picture.
- Checks: road 0 drops; shops 157/156/1/0; glass 49 (unchanged); doors 11,348 with 40 one-way (was 95):
  the rest are garden fences, water-side doors and odd one-offs.

### St Anne's Well: on its verge, with a clear lawn
- The well had crept into the road (its base reached a road cell). Now centred on the grass verge in front of the
  house (one back, four west of the mapped point): the front of the round base just meets the pavement.
- A clear lawn round it: neighbours' garden walls and hedges cleared (features' air beats the houses' stamp), with a
  brick pier where a wall is cut short; no kerb slabs on the pavement in front (new `G["no_kerb"]` boxes).
- The fence skips buildings and doorways. Book photo retaken. Checks: road 0, shops 157/156/1/0, glass 49, doors 40.
- 2026-12-13 Released the realism pass 2 and well build: pushed a0ae111, Cavcraft.zip (45 MB) uploaded to v0.1, swapped onto the server (nobody in Cavcraft; no log errors).

### Joined-up fences and walls, last plaques (2026-12-13)
- Mapped fences and walls are drawn 4-connected (a diagonal step gets its corner) and scraps under 3 blocks between
  gaps are dropped; they skip car parks as well as roads and paving.
- They're stamped after the allotments, so crop beds no longer cut the cobblestone walls into pieces.
- Skate parks mapped with a fence (Clayfield Copse) get one joined all round the rim instead of the ramps cutting it up.
- Catch-all plaques: homes too small or odd for a front door get a number/name sign on the outside wall nearest a
  road. Numbered homes without a plaque: 21 -> 2.
- Checks: road 0 drops; shops 157/156/1/0; glass 49 -> 18 faults; doors 38 one-way of 11,347.
- 2026-12-13 Released the joined-up fences and plaques build: pushed 84246d1, Cavcraft.zip (45 MB) uploaded to v0.1, swapped onto the server (both players were in finnland; no log errors).

### Doors and loose ends nearly all fixed, Caversham Heights house by house (2026-12-13)
- Doors: 38 that couldn't be walked through both ways -> 1 (of 11,359). The cell in front of every door is cleared
  of garden walls, fences, railings, hedges and crops as the last thing in each chunk (build_world.open_doors);
  bay windows no longer go up in front of a neighbour's door, nor doors behind a neighbour's bay; halls behind
  side doors stay clear; doors onto the river get a plank landing; allotment sheds sit level with the path and
  no tree grows through one. The one left (3345,40,3377) faces a small structure next door.
- Fences, walls and panes: a bent or T-shaped piece with an arm pointing at nothing has that arm trimmed (not
  joined) as the last step in each chunk (build_world.trim_arms). glass_check 18 -> 1 (a one-block fence gap);
  some stubs became lone posts, which the check doesn't count (the church's front wall is three posts).
- 18 and 20 Gosbrook Road were missing: squaring their terrace to the grid swung them into the road, so every
  cell was refused. A squared building that loses over half its cells now keeps its real angle (77 buildings).
  Every numbered home now has a plaque.
- Roofs from the air: new tools/roof_colours.py reads each Caversham Heights home's roof colour from the Esri
  aerial photo (sunlit pitch, ~1 m inside the outline, the street's outlines nudged to fit the photo) and sorts it
  into slate / grey / brown / red / dark tile. Checked by eye on Albert Road and Kelvedon Way. 2,507 Heights homes
  use it; a pair of semis or a terrace takes its majority, so halves still match. In docs/house_looks.json.
- Walls from Street View, house by house: new tools/house_views.py aims a view from the road at each home. Albert
  Road done: 71 of 85 homes recorded (walls, upper storey, mock-Tudor, stone or brick corner dressings); 13 hidden
  by hedges or blurred by their owners were left on the street mix. Screenshots stay in .downloads.
- shop_check takes a doorstep stair up the hill as a way in. Checks: road 0 drops; shops 158/157/1/0;
  doors 1 blocked; glass 1.
- Roofs retuned against Street View: 49 Albert Road roofs labelled by eye; the aerial reading now gets clay vs
  grey right for 40 of 48 (was 35 of 47; weathered dark clay read as grey). A roof seen on Street View
  ("roof_seen") beats the aerial one, which roof_colours.py may rewrite. Rerunning layers moved 3 guessed house
  numbers next to the restored Gosbrook Road houses (no OSM number for any of them).
- Book: "Our clever helper" retaken on Highmoor Road with the new roofs; PDFs rebuilt.

### Caversham Heights house by house: Highmoor Road and Kidmore Road (2026-12-13)
- tools/house_seen.py: aims a Street View thumbnail from the nearest panorama at each home (thumbs) and merges what
  is seen into docs/house_looks.json (merge). Notes and images stay in .downloads/ref/sv/houses.
- Highmoor Road 47 of 59 homes, Kidmore Road 125 of 178 (hedges, trees, vans, scaffolding and one owner-blurred
  pair skipped). New in the mix: grey brick with cream dressings (Kidmore Road's Victorian villas), tile-hung
  upper storeys, cream-rendered mock-Tudor.
- houses.py: a half of a semi or terrace that couldn't be seen takes its seen partner's look; a seen mock-Tudor
  upper keeps its own colour; seen corner dressings beat the street's random ones.

### Caversham Heights house by house: the Woodcote Road side (2026-12-13)
- Street View, home by home: Woodcote Road 70, Upper Woodcote Road 48, Woodcote Way 67, The Warren 11 (mostly
  hidden in trees), St Peter's Avenue 34. Views from a panorama more than 45 m away are skipped (some OSM
  homes snap to the wrong stretch of road). 473 homes now carry a seen look; the build counts 524 walls from
  sight plus 52 hidden halves that take their partner's.
- house_seen.py merge reads the street's .tsv; repeated house numbers (St Peter's Avenue spans three roads)
  are told apart as "number/last five digits of the OSM id".
- Checks: road 0 drops; shops 158/157/1/0; doors 1 blocked; glass 1 (all as before).

### Caversham Heights house by house: seven more streets (2026-12-13)
- Street View, home by home: Chazey Road 41, Conisboro Avenue 47, Upper Warren Avenue 21 (big houses deep in
  trees), Matlock Road 57 (red brick with cream dressings, buff-brick villas, mock-Tudor), Buxton Avenue 49
  (white-rendered mock-Tudor semis), Sheridan Avenue 37 (post-war brick and pebbledash), Oakley Road 41.
  Owner-blurred homes skipped. 766 homes carry a seen look; the build counts 851 walls from sight and 86
  hidden halves taking their partner's.
- Checks: road 0 drops; shops 158/157/1/0; doors 1 blocked; glass 1 (unchanged).

### Caversham Heights house by house: Peppard Road and the streets off it (2026-12-13)
- Street View, home by home: Peppard Road 101 (mock-Tudor semis, rendered 1930s detached, 1950s council
  pairs), Surley Row 52 (tile-hung 1960s terraces, Victorian cottages), Kingsway 60 (1960s red and buff-brick
  terraces), Rosehill Park 57 (1960s buff-brick detached and bungalows), Kidmore End Road 45 (Victorian red-brick
  terraces at the south end), Harlech Avenue 40, Grove Road 23 (pebbledash semis), Evesham Road 21. Build counts
  1306 walls from sight and 144 hidden halves taking their partner's.
- Also merged, in from the next build: Morlais 32, Knights Way 30, Stuart Close 21.
- house_seen.py merge now splits labels from the right, so labels such as "185 & 187" keep their spaces.
- Owner-blurred homes skipped (Kingsway 9 and 11, Kidmore End Road 35/37/39, Grove Road 41, Peppard Road 382 and 384/386).
- Checks: road 0 drops; shops 158/157/1/0; doors 1 blocked; glass 1 (unchanged).

### Caversham Heights house by house: west of Kidmore Road and the Peppard Road estates (2026-12-13)
- Street View, home by home: Morlais 32, Knights Way 30 (council semis, cream render over brick), Stuart Close 27,
  Tymawr 31 (1990s red and buff brick), Eric Avenue 28 (mixed 1930s-2000s detached), The Ridings 27, Hunters
  Chase 25. Highdown Avenue has almost no Street View coverage, so it was skipped. Eric Avenue 24 and 26 are owner-blurred and skipped.
  1365 homes now carry a seen look; the build counts 1519 walls from sight and 157 hidden halves.
- Checks: road 0 drops; shops 158/157/1/0; doors 1 blocked; glass 1 (unchanged).

### Miller & Carter, Kidmore Road, made to match Street View (2026-12-13)
- Street View shows a 1920s roadhouse: charcoal-painted centre block with white sash windows and a gold name board,
  red-brick wings either side, red-brown clay-tile hipped roofs, two full storeys.
- Landmark now: polished-deepslate centre with brick wings, measured along the whole building's long axis
  so the LiDAR-split wings agree. Granite clay-tile roof (new `clay_tile`) so the roof no longer blends into the walls.
  Eaves forced to 7 m (the LiDAR read 5.6 under the overhang). No glazed shopfront, just the name sign in yellow.
- Checks unchanged: road 0 drops; shops 158/157/1/0; doors 1 blocked; glass 1.
- Follow-up: one central front gable (charcoal, white quartz coping, 9 wide) carries the yellow "Miller & Carter
  Steakhouse" board instead of the fascia sign (`gables` takes `count` and `cope`, and returns the apex spot). New window
  style `sash` puts a white head and sill on each window. White sides as well read as pillars, so they were dropped.
  The checks are unchanged.

### Caversham Heights and Emmer Green house by house: seven more streets (2026-12-13)
- Street View, home by home: Aberaman 23 (1990s red and buff brick), Winterberry Way 24, Shepherds Lane 32
  (interwar, many mock-Tudor), Osterley Drive 23 and Netley Close 20 (1960s terraces, white upper band),
  Blaenant 22 (2000s buff brick and cream render), Chaucer Close 8.
- New wall `black_weatherboard` (dark oak planks) for the boarded upper floors on Winterberry Way.
- Skipped: The Fairway and James Braid Drive (a new Bovis estate; Street View only shows the sales board).
  Also skipped: owner-blurred homes on Netley Close (14, 23) and Chaucer Close 12-24, where every view shows the same gable end.
- 1517 homes now carry a seen look; the build counts 1696 walls from sight and 182 hidden halves.
  The checks are unchanged.

### Emmer Green and the Heights house by house: four more streets (2026-12-13)
- Street View, home by home: Galsworthy Drive 65 (1960s link-detached and terraces, many with white upper
  panels), Buckingham Drive 25 (council semis and flats; green tile-hung upper floors), Scott Close 15
  (tile-hung 1960s terraces, 1980s brick terraces), Uplands Road 26 (Edwardian red brick with bays, some boarded and rendered).
- New wall `green_tile_hung` (green terracotta) for the Buckingham Drive council houses.
- Skipped: Scott Close 8-10 and 47-53, where every view shows the same gable end.
- 1648 homes now carry a seen look; the build counts 1843 walls from sight and 198 hidden halves.
  The checks are unchanged.

### Caversham Heights house by house: ten more streets (2026-12-13)
- Street View, home by home: Hemdean Road 113 (Victorian terraces with buff-brick dressings, 1930s semis
  with cream and white upper floors, Tudor gables at 215-229), Chiltern Road 59 (1930s semis with white upper floors),
  Tredegar Road 42, Woods Road 29 (one flint front at 33), Picton Way 23, Highdown Hill Road 24,
  Priest Hill 23, Balmore Park 27, Harrogate Road 25 (Reading silver-grey brick with red dressings), Richmond Road 16.
- Balmore Drive and Grosvenor Road are private roads with no Street View, so they stay as built.
  Blurred homes (Woods Road 11-17) are skipped on purpose.
- Corner dressings now accept `buff` (sandstone), the same as `cream`.
- 2029 homes now carry a seen look; the build counts 2260 walls from sight and 234 hidden halves.
  The checks are unchanged.

### 2026-12-14 — Gosbrook Road, Henley Road and Mayfield Drive house by house
- Street View, house by house: Gosbrook Road 169 homes (Victorian red-brick and buff-quoined grey-brick terraces, rendered cottages, flint-faced pairs), Henley Road 110 (1930s brick-and-render semis, tudor gables, big Edwardian red-brick villas), Mayfield Drive 136 (brick ground floor, white or cream render above, brown tile).
- Blurred homes left alone. docs/house_looks.json now has 2444 Street View homes.
- Build: walls_seen 2721, walls_from_partner 280, no Traceback. Road 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### 2026-12-14 — Queen's Road, King's Road, Ian Mikardo Way, South View Avenue and Clonmel Close house by house
- Street View, house by house: Queen's Road 109 homes and King's Road 108 (Victorian terraces, red brick with buff quoins and diaper work, painted fronts, two flint-faced and four gault-brick houses), Ian Mikardo Way 79 (modern estate, red brick or red-and-buff banded), South View Avenue 62 (Victorian villas, 1930s rendered semis, a brick-and-pebbledash terrace), Clonmel Close 50 (modern orange and red brick).
- Blurred homes left alone. docs/house_looks.json now has 2852 Street View homes.
- Build: walls_seen 3191, walls_from_partner 342, no Traceback. Road 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Amersham Road, Managua Close, Albert Road, Elliotts Way, Heron Island, Rotherfield Way, Patrick Road, Crawshay Drive house by house
- Street View, one home at a time: Amersham 58, Managua 44, Albert 59, Elliotts 25, Heron Island 41, Rotherfield 31, Patrick 41, Crawshay 45 (344).
- Albert Road's Edwardian villas got their buff quoins, tudor gables and rendered upper floors; Heron Island's townhouses split red/buff as on the ground; Patrick Road's terraces have cream dressings.
- 3,138 homes now from Street View. Build clean: walls_seen 3539, walls_from_partner 404; road drops 0, shops 157/158, doors 1 one-way, glass 1 fault (all unchanged).

### Ruskin, Alston Walk, Rothwell Walk, Nire Road, The Horse Close, Honey Meadow Close, Meadow Way, George Street, Berrylands Road house by house
- Street View, one home at a time: Ruskin 40, Alston 34, Rothwell 35, Nire 33, Horse Close 27, Honey Meadow 29, Meadow Way 24, George Street 23, Berrylands 23 (268).
- George Street's terraces are Reading silver-grey brick with red dressings; Meadow Way's new blocks have timber-clad upper floors. St. Peter's Avenue skipped for now (no road line to view from).
- 3,406 homes now from Street View. Build clean: walls_seen 3833, walls_from_partner 430; road drops 0, shops 157/158, doors 1 one-way, glass 1 fault (all unchanged).

### Grove Hill, Woburn Close, Star Road, Mead Close, Valentine Crescent, Cedarwood Crescent, Washington Road, Donkin Hill, Church Road, The Willows, Dickens Close, Briant's Avenue house by house
- Street View, one home at a time (228): Grove Hill 13, Woburn 21, Star Road 17, Mead 24, Valentine 21, Cedarwood 22, Washington 20, Donkin Hill 22, Church Road 18, Willows 17, Dickens 20, Briant's 13.
- Washington Road's Victorian terraces carry their buff diamond diaper as buff dressings; Valentine Crescent's 1930s semis got rendered upper floors and one mock-tudor pair; Church Road's shop parade is red brick and slate.
- The Fairway and James Braid Drive are new builds Street View hasn't reached yet: left as they were.
- 3,634 homes now from Street View. Build clean: walls_seen 4082, walls_from_partner 451; road drops 0, shops 157/158, doors 1 one-way, glass 1 fault (all unchanged).

### Rhine Close, Mill Road, Lower Henley Road, Coldicutt Street, Wolsey Road, Kingfisher Place, Ilkley Road, Hadleigh Rise, Darell Road, Ardler Road, Wrenfield Drive, St Barnabas Road, Send Road, Rhigos, Glyncastle house by house
- Street View, one home at a time (196): Rhine 20, Mill Road 15, Lower Henley 29, Coldicutt 16, Wolsey 16, Kingfisher 2, Ilkley 13, Hadleigh 17, Darell 1, Ardler 16, Wrenfield 10, St Barnabas 10, Send 10, Rhigos 6, Glyncastle 15.
- Ilkley Road is mostly mock-tudor; Lower Henley Road's council semis are red brick and red tile, some with rendered upper floors; Coldicutt Street keeps its buff dressings.
- Thin coverage: Kingfisher Place's views mostly failed to load, Darell Road is a private road, St Barnabas Road is mostly hedges; Bridge Street is shopfronts only (left to the shop pass).
- 3,830 homes now from Street View. Build clean; road drops 0, shops 157/158, doors 1 one-way, glass 1 fault (all unchanged).

### Framlingham Drive to Martin Cooper Close (18 streets) house by house
- Street View, one home at a time (214): Framlingham 15, Brill 17, The Ridgeway 15, Queensborough 12, Pendennis 15, Nelson Road 12, Luscombe 20, Bellingham Walk 7, Orwell 14, Glenrhondda 11, Eliot 11, Charles Evans Way 2, Ammanford 8, Treforgan 10, Tower Close 19, St John's Road 11, Rossendale 12, Martin Cooper 3.
- Mostly 1960s–90s estates: buff and brown brick with tile-hung or boarded upper floors (Brill, The Ridgeway, Tower Close, Bellingham Walk), Nelson Road's rendered semis with red quoins, Luscombe Close's mock-tudor pair.
- Thin: Charles Evans Way and Martin Cooper Close are mostly behind hedges; Bellingham Walk is seen over garages.
- 4,044 homes now from Street View. Build clean; road drops 0, shops 157/158, doors 1 one-way, glass 1 fault (all unchanged).

### Batch 18: sixteen more streets house by house (Hafod to Gorselands)
- Recorded from Street View: Hafod, The Grange, Mill Green, Midsummer Meadow, Launceston Avenue, Goodrich Close, Courtenay Drive, Copperfields (flint panels on 1 and 19), Badgers Rise, Sheepwalk, Prospect Street, Newlands Avenue, Cwmcarn, Norman Road, Marshland Square, Gorselands: 152 homes.
- Skipped: Derby Road, Putting Green, Greystoke Road and Ellesmere Close (views never loaded); Southview Park (no views); St Peter's Hill (no road line).
- Homes styled from Street View: 4,196. Build 46,967 chunks, no Traceback; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Batch 19: eighteen more streets house by house (Brackstone Close to Marsack Street)
- Recorded from Street View: Brackstone Close, Cromwell Road, Elmleigh Court, Westfield Road, Cawsam Gardens, Pembroke Place, Fishers Cottages, Marchwood Avenue, Douglas Road, Briar Close, Southdown Road, Kildare Gardens, Church Street (timber-framed cottages), Grass Hill (mostly hidden), Tylorstown, The Rise, Lowfield Road, Marsack Street: 188 homes.
- Skipped: Lady Jane Court, Eagle Way, Fox Crescent, Sheldon Rise, Michael King Way (views never loaded); blurred homes left as they were.
- Homes styled from Street View: 4,384. Build 46,967 chunks, no Traceback; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Batch 20: twenty-eight more streets house by house (Symeon Place to Piggotts Road)
- Recorded from Street View: Symeon Place, Mapledene, Balliol Road, The Mount, Blaenavon, Mardy, Raglan Gardens, Fallowfield Close, Onslow Gardens, Gifford Close, Champion Road, Anglefield Road (council semis, orange tile), Dovedale Close, Bramblings, Oak Grove, Banbury Gardens, Hawthorne Road, Brooklyn Drive, Talbot Close, Montague Street, High Meadow, Blossom Road, Cardinal Close, Valley Close, Buckingham Gate, Grove Mews, Piggotts Road: 206 homes.
- Skipped: Saunders Drive and Jono View (views never loaded), Chiltern Heights and Barnes Road (trees only), Promenade Road and Tamesis Place (no views).
- Homes styled from Street View: 4,590. Build 46,967 chunks, no Traceback; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Batch 21: thirty more streets house by house (Paddock Road to Fairfax Close)
- Recorded from Street View: Paddock Road (flint cottage at 8), Eccles Close, South Street, Rectory Road, Woodberry Close, Grove Cottages, Springfield Mews, Micklands Road, Lowfield Green, Langford Close, Winchendon Place, Russet Glade, Gayhurst Close, Caleta Close, Hardy Close, North Street, Oxford Street, Chelford Way, Old Barn Close, Surley Place, All Hallows Road, Copse Avenue, St Lukes Way, Montfort Gate, The Crest, Flambards, Peel Close, Alder Road, Hampden Road, Barclose Avenue, Fairfax Close: 186 homes.
- Skipped (views never loaded): Longhurst Close, The Causeway, Moss Close, Woodrow Court, Grove Hill Close, Auburn Court, Hare Warren Court.
- Homes styled from Street View: 4,776. Build 46,967 chunks, no Traceback; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Batch 22: the last twenty-six streets house by house (Rufus Isaacs Road to Chalgrove Way)
- Recorded from Street View: Rufus Isaacs Road (mock-Tudor gables), Short Street, Buckside, Hewett Avenue, Priory Avenue, Burcombe Way, Spinney Close, St Benets Way, Bluebell Gardens, Queensway (white-boarded terraces), Hilltop Road, Donegal Close, King's Meadow Road, Woodford Close (1960s timber-clad), St Stephens Close, Crendon Court, Kelvedon Way, Milestone Way, Wetherby Close, Cherry Close, Chalgrove Way, Emmer Green Court, Marlow Court, Lynmouth Road: 222 homes.
- Skipped: Monkley Court and Claydon Court (no views), Michaels Chase (views never loaded), School Lane (hidden). Earlier skips stand (blurred, hidden or no views). Every addressed street in buildings.csv now has a Street View note or a recorded reason for skipping it.
- Homes styled from Street View: 4,998. Build 46,967 chunks, no Traceback; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault (all unchanged).

### Inferred looks for homes Street View can't show (2026-12-14)
- New tools/house_infer.py: every listed home without a Street View look (blurred, behind hedges, views that never loaded, private roads like Balmore Drive and Grosvenor Road, Highdown Avenue) takes the look most of its four nearest seen homes share. It looks on the same street first, otherwise at seen homes within 120 m. A home keeps its own aerial roof colour. Marked `seen: inferred`; Street View looks untouched, and a rerun gives the same result.
- 1,663 homes inferred from their own street, 213 from homes close by; 64 had no seen home within 120 m and stay as built. The Emmer Green Drive estate keeps the developer's look.
- Rebuilt (46,967 chunks, 130 s); roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault: all as before. Not checked in the game; inferred homes are guesses.
- Then, at the user's suggestion, an average of the homes around each one: every feature (walls, upper floor, Tudor boarding, quoins, roof) now goes with what most of the four nearest seen homes have, a tie going to the nearest, instead of copying one whole look. 240 inferred homes changed; Street View looks untouched. Rebuilt; checks as before.

### High street shop by shop from Street View (2026-12-14)
- house_views.py can now list a street's other buildings (`house_views.py "<Street>" shops` -> `<Street>_shops.tsv`); seen.txt lines take an optional `fascia=<colour>_concrete`, kept in docs/house_looks.json, and houses.py uses that shop's own fascia colour instead of a random pick from the street's.
- Recorded 50 buildings on Church Street, Prospect Street, Bridge Street and the shops at the bottom of Church Road: the Walmsley block (red brick, green), the Lebanese Village, the white-painted Bridge Street row with black and grey fascias, The Last Crumb (painted grey), The Griffin (grey and white render), the Church Road cottages (white, purple and pink shopfronts), Alto Lounge (yellow). Church Street 2 had no view near enough, Church Road 26 is behind trees (both inferred). Brand colours from shops.py still win where a brand is known.
- Rebuilt; roads 0 drops, shops 157/158 fine, doors 1 one-way, glass 1 fault: as before. Some Prospect Street views landed a door along; their fascias follow the OSM shop names. Not walked in the game.

### High street walk and fixes (2026-12-14)
Walked Church Street, Prospect Street, Bridge Street and lower Church Road in game pictures (eye level and face-on, 21 spots) against Street View. Plan, in order: real faults first, then the frontages, then street furniture.
- **Buildings swung off their plots**: squaring a group to the grid turns it about the group's centre, which threw a long block (the shops by Prospect Street's dental practice, which share corners with the North Street terraces) onto empty ground and left grass where the shops stand. layers.py now keeps a turned building only if at least a quarter of it still sits on its own outline; 82 buildings across the map were off their plots and are back.
- **Shops keep the street's line**: retail and commercial buildings are no longer squared (a 45 degree turn left them facing the street corner-on, and some lost their shopfronts). Waitrose stays squared (its doors are placed by hand). The shop check now finds 167 shops, up from 159, all enterable.
- **Recorded fascias always get a shopfront** (buildings mapped as `yes` or flats with a fascia seen on Street View).
- **Windows on walls at an angle**: a diagonal wall is a staircase of cells open on two sides, which got no windows, so Prospect Street had long blank faces. Every third step now gets a window.
- **Sash windows over shops**: white heads and sills; the stone shelf-like sills are left off there.
- **Road half-steps**: deepslate tile slabs, the closest grey to the concrete tarmac (a trial of polished deepslate for the whole road looked like big tiles at eye level and was undone). The step's shaded side still shows a little.
- **Christmas strings**: thin chains with small hanging lanterns (warm white and blue) instead of big glowing blocks.
- **Street furniture**: slim near-black bollards along the shopping streets' kerbs every 6 m or so (238), clear of crossings, bus stops and doors; main roads everywhere get tall grey lamp columns instead of wooden posts.
- **Doorways**: cars in car parks and on drives keep a block or two off walls (one sat across the Milestone Centre's door); woodland plants keep out of doorways (a fern blocked River Spice).
- Checks: roads 0 drops, shops 167/167 fine, doors 1 one-way, glass 2 faults (was 1: see below). Still to do: pavement edges zigzag on diagonal streets; the half-step shading; the rest of the world's tour (only the high street walked).
- Follow-up the same day:
  - Squaring is now all or nothing per attached group (shapely overlap test before placing): if turning would swing any house of a terrace off its own outline, the whole group keeps its real angle. Groups whose homes disagree: 12, down from 25 before today (the first version of the overlap rule had made it 44).
  - The Last Crumb (landmark, was the white Prince of Wales from an old photo) is painted dark grey with a grey fascia, as on Street View now.
  - Shop sash windows have their own style code, so landmarks with sash windows (Miller & Carter) keep their proud sills.
  - Looked at after the changes: the library, St Peter's, Miller & Carter, the Fourbears Books / Papa Gee frontage: unchanged apart from windows on their angled walls.
  - Fascia check (blocks at fascia height in each shop's own outline): 41 of 43 recorded colours are on their shops. Tesco Express keeps the brand's white (shops.py) over the recorded blue; Bridge Street 3's grey isn't found (not chased).
  - Glass: 3 faults, all mapped countryside fences whose neighbouring cell was taken by a sign or a tuft of grass (1185,40,3127 was there before; 4000,80,1748 and 4256,37,3967 are new). Not fixed.
  - Checks: roads 0 drops, shops 167/167 fine, doors 1 one-way. Of the 25 walk spots, one (the Prospect Street junction) didn't render this time. The tour of the rest of the world is still not done.

### Tour of the rest of Caversham (2026-12-14)
- Shot 16 random homes across Caversham Heights, Emmer Green, Lower Caversham and the riverside at eye level, plus 2 wide views. Most streets hold up; the one fault seen on many streets was front garden walls on diagonal streets breaking into lone brick posts.
- Fix: "beside the pavement" uses a 3x3 neighbourhood, so a wall along a diagonal street is a joined staircase, not cells touching corner to corner (Minecraft walls don't join diagonally). Lone posts 75,627 -> 66,771.
- Front fences and the fences between gardens are now joined as one set, so they link where they meet (the wall fix had made 31 new fence gaps there).
- Over shops: one tall white sash every third cell (window style 5 has its own spacing), instead of house-style pairs.
- Saw-tooth pavement edges on diagonal streets: the layer is an even 2-wide staircase, so this is just how a diagonal looks in Minecraft; left alone.
- Checks: roads 0 drops, shops 167/167 fine, doors 1 one-way, glass 2 faults (was 3: 1185,40,3127 is gone; 4000,80,1748 and 4256,37,3967 remain, both countryside fences by a sign or grass tuft).

### High street shapes against Street View (2026-12-14)
- Rendered Minecraft from the exact spots and headings of 6 local Street View shots of Prospect Street and Church Street (Street View stays local). Several frames don't match: Prospect Street 1_161 is a 4-storey brick block with dormers (Minecraft: a low white building); Church Street 0_009 a gabled Victorian building (Minecraft: low render and brick with a purple fascia); Church Street 0_129 a mansard block and an arched-window brick building (Minecraft: a plain wall); Prospect Street 1_281 white render under pitched tile (Minecraft: red brick with dark bands). The real street is pitched tiled roofs with chimneys throughout. Minecraft shots are wider (110 degrees, the game's own setting) than Street View's 90, so compare the centre 40%.
- Small shops (retail, commercial, under 400 cells) now join the shared-roof groups like terraces, so a row of shops has one eave and ridge height instead of steps from LiDAR noise. Street views changed by under 4% of pixels; the step over the purple-fascia shop on Church Street is gone.
- Not fixed: big irregular buildings (e.g. w140485405 at the Church Street / Bridge Street corner, 759 cells) still get a lumpy hipped roof that follows every wing.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 2 faults (unchanged).
- Houses alone set a mixed row's roof (a shop in a terrace follows the houses), so adding shops to the groups can't shift any house's roof.
- Roof log (CAV_ROOFLOG=file when building) for the 61 high street buildings: 14 flat, 29 slate only by default (no roof colour recorded), and no shop had chimneys (the chimney rule skipped anything not a house).
- Small shops (retail/commercial, under 400 cells) now get chimneys, and a small shop the LiDAR shows rising 2.5 m or more is gabled, not flat (a flat back extension had outvoted the pitched front): Bridge Street 7-15, 5 buildings.
- The Street View pairs can't settle shapes building by building: Street View snaps to the nearest panorama, so cameras placed from the URL's coordinates land 10-20 m off (several Minecraft shots are against a wall where Street View looks across the junction).
- Still open: the lumpy hipped roof on the big corner building w140485405; slate-by-default on 29 high street buildings; Tesco and Bridge Street 3 fascias.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 2 faults (unchanged).

### Church Street corner and bending rows (2026-12-14)
- The lumpy corner roof was not Priory Court (w140485405, a tidy hipped U) but the row of cottages round the Church Street / Church Road corner, led by 2-4 Church Street (w665688891, listed Grade II, Spice Oven).
- Cause: the row is attached all the way round the bend, so it was squared to the grid as one group at the mean of its wall angles (11 degrees), which lines none of them up; walls zigzagged and roofs broke up. square_houses now splits a group whose walls disagree (agree < 0.9) into straight runs (attached neighbours within 8 degrees of each other) and squares each run on its own angle. 53 small groups (under 1500 m2) were like this; no bent group over 1500 m2 got squared by the split. Checked numerically: every building in a bent group keeps at least 0.77 of its outline area in cells (median 1.08), and groups whose homes disagree on squaring went from 15 to 14 (the rest are shops, which never square). 2-4 Church Street itself bends (walls at 11 angles), so it only turns 10 degrees with its run: its front steps in neat blocks now, but its roof is still uneven. The three small Church Road units beside it (1, 3, 5a) split off from the big row and now fit flat felt roofs from their own LiDAR, where the whole row used to share one hipped roof.
- 2-4 Church Street gets a landmark entry from the listing and Street View: white stucco, black fascia, brown tile roof, gabled.
- A fascia colour recorded from Street View (docs/house_looks.json) now beats the brand colour in a one-shop building: Tesco w140485518 is blue as seen, not brand white. In a parade the recorded colour is one shop's, so branded units there (Oxfam, Coral, Co-op Funeralcare) keep their own. Bridge Street 3 is The Crown, whose named look (teal, from Mapillary) wins over the grey seen on Street View, on purpose.
- Shop points go in the building with their own number and street when one is within 15 m ("Church Rd" matches "Church Road"): only Le Masseur Personnel moved (back from 1 to 3 Church Road, where it was before the squaring change). Regression: squaring its run made 3 Church Road (about 27 m2) 3 blocks wide instead of 4, so the shop check now says "almost no floor" for it; not fixed.
- Checks: roads 0 drops, shops 166/167 (that salon, a regression from this change), doors 1 one-way, glass 1 fault (4000,80,1748; 4256,37,3967 is gone), fascias 42 of 43 (The Crown, by design).
- Not done this round: roof colours for the 29 high street buildings that are slate only by default.

### Corner roof and the salon (2026-12-14)
- 2-4 Church Street is split into its two real wings (layers.split_big's hand-drawn wing boxes now work on any size of building): the squarish block on Church Road and the angled wing along Church Street, each with its own straight gable. Its roof is clay tile, as recorded on Street View (docs/house_looks.json), not the brown tile I first gave it.
- Splitting it also let the cream cottages east of it on Church Street take their own Street View roof (clay tile); a bigger group had outvoted them to brown.
- Tiny shop units (12 floor cells or fewer) get no stands or counters, so the salon at 3 Church Road has its floor back. The salon regression is fixed.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### High street roof colours (2026-12-14)
- tools/roof_colours.py now reads shops (retail, commercial) as well as homes; rerun on Bridge Street, Prospect Street and Church Street it gave 46 buildings a roof colour from the aerial photo (only the colour class and mean colour are kept). Of those, 19 were slate only by default before; the rest already had a Street View roof, which still wins. Bridge Street: grey tile 37%, slate 32%, brown tile 21%; Prospect Street: slate 40%, grey tile 33%.
- The classifier was tuned on Albert Road houses, not checked on shop roofs.
- Leftovers looked at and left: the glass fault is one diagonal oak fence post in the countryside (4000,80,1748); the one-way door (3345,40,3377) is a door of a tiny building that opens onto its neighbour's brick wall.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Big buildings' roofs capped at 5 m (2026-12-14)
- Chasing the Prospect Street / Church Street junction mismatch (Street View: a 4-storey brick block with dormers and an archway): the LiDAR has 13 m over w162472511 (retail, layer 1, 659 cells) but it was built as 2-storey walls under an 8 m hipped roof. Its eaves read low from the open ground and archway inside the outline.
- Rule: a big non-landmark building's roof rises at most 5 m; the walls go up to meet it. 54 buildings had roofs over 5 m, 20 of them big (flats, offices, shops): those now get 3-4 storeys of walls. Landmarks (churches, schools) keep theirs.
- Not settled: which building is the white balconied block the game shows on the left of that view; the Street View spot is 10-20 m off, so I didn't change any looks from it.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### The other Street View mismatches (2026-12-14)
- Church Street 0_009 (looking north from the Church Street / Church Road junction): a Victorian pair, 14A and 22 Church Street, in brown-grey brick with stone-dressed gables to the street and shops below. Both now landmarks: buff brick, sandstone dressings and gable copings, slate roof, one gable each to Church Street. 22 had been recorded red brick; the photo shows the same brick as 14A.
- Church Street 0_129 (looking south-east): the Telephone Exchange, 15 Church Street. Landmark: red brick, tall windows, white dressings, a row of small gabled dormers along the street side of a brown tiled roof, eaves at 9 m (landmarks skip the 5 m roof cap).
- Prospect Street 1_281 (looking west up Prospect Street): the parade on the right (w140485412, 9 shops) is white render near the camera and brick further on; one look per building can't show both, so it stays red brick. Not fixed.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Heights tour against Street View: hedges, undergrowth, roof pitch, parade fronts (2026-12-14)
- Toured 12 random Heights Street View spots (Kidmore Rd, Darell Rd, Orwell Cl, Blaenavon, Buxton Ave, Tredegar Rd,
  Chazey Rd, Midsummer Meadow, Upper Warren Ave, Blagrave Farm Lane, Symeon Pl, Graveney Dr) with the game's view
  of the same spot (pairs kept local).
- Real Heights streets are mostly green: tall privet/conifer/laurel hedges, often behind the low front wall, and
  thick shrubs under roadside trees. The game had low two-block oak hedges and bare lawn under every tree.
  - Front hedges on leafy streets (villas, cottages, interwar, or surveyed "hedge") are now one of four leaf kinds per
    house and 2 or 3 blocks tall; half of the walled villa fronts get a hedge just inside the wall.
  - Broadleaf trees on grass within 6 m of a road or pavement get patchy undergrowth (azalea/oak/dark oak leaves,
    1-2 blocks) under their crown. Parks and back gardens stay mown.
- Houses looked squat: when the walls were raised to fit two Minecraft storeys the roof stayed at the LiDAR ridge,
  so the pitch flattened (Buxton Avenue ridges 7.2 m over 5.6 m eaves). The ridge now rises with the eaves, up to
  2 m, for ordinary houses: roofs over 3.5 m tall went from 1025 to 3906 of 8366.
- Prospect Street parade (w140485412): new `part_walls` look (nearest listed point wins); the east shops are white
  render, the west ones red brick, as on Street View.
- Tried polished blackstone for the road half-steps: purple-black next to the grey concrete, so the deepslate tile
  slabs stay.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way (known), glass 1 (known).
- Not checked in pictures: the taller roofs and the parade fronts (the user's Minecraft opened mid-shoot).

### Centre tour: terrace rows keep their roof pitch too (2026-12-14)
- Toured 12 centre Street View spots (Prospect St, Short St, Wolsey Rd, Waller Ct, Rufus Isaacs Rd, South St,
  Elliotts Way, Cromwell Rd, Tamesis Pl, Rectory Rd, St Stephens Cl, Cardinal Cl); pairs kept local.
- Victorian terraces still looked low-roofed: the ridge lift skipped buildings over 400 cells, which is most single
  OSM terrace rows. House kinds up to 1500 cells (not "yes" or "residential", which are often flats or sheds) now
  get it too: Rectory Road 1-17 ridge 8.1 -> 10.1 m over 5.6 m eaves.
- Checks unchanged: roads 0, shops 167/167, doors 1 (known), glass 1 (known).
- Capped-roof photo tour and the other areas' tours wait: the user's Minecraft is open, so no game shots.

### Capped-roof tour and the outer areas: semis no longer read as bungalows (2026-12-14)
- Photo tour of the 18 big non-landmark buildings whose roofs were capped at 5 m: all even pitched roofs, no lumps
  (2 views blocked by trees). Nothing to change.
- Toured 10 Street View spots each in Lower Caversham, Hemdean/St Anne's, Emmer Green, Caversham Park and the low
  area (pairs kept local). The clear systematic fault: 1930s-70s two-storey semis built as bungalows (Onslow
  Gardens). Their fitted ridge was 6.5-7 m, just under the 7 m two-storey cutoff, so the walls stayed 2.5 m.
  The cutoff is now 6.3 m (bungalow ridges stop near 6 m): low-eave houses 2508 -> 1201 of 8366; Onslow Gardens
  reshot as two-storey semis.
- Checks: roads 0, shops 167/167, doors 1 (known), glass 1 (known).

### No more full-block jumps on roads and pavements (2026-12-14)
- Asked for: half steps wherever a road rises, so you never jump. Measured with `ROAD_LIMIT=0.5 road_check.py`:
  327,587 half-steps already, but 1857 full-block jumps between neighbouring road/pavement cells.
- Almost all had one cause: where a pavement sits a block above the road (or above the next pavement cell), the
  lower cell gets its half-step up, but the pavement also got its kerb slab on top, so the climb was a full block
  again. Kerb slabs are now left off pavement cells that already have a half-step below them.
- Jumps: 1857 -> 2 (one spot at 3173,3165, where something placed later clears the half-step). Pictured a hill at
  4432,697: the road climbs in half-steps with the kerbs intact.
- Checks: roads 0 drops over 1, shops 167/167, doors 1 (known), glass 1 (known).

### Attached rows with mixed fits no longer get bungalow eaves (2026-12-14)
- Checked the 1201 houses still with eaves under 5 m against the LiDAR inside their real OSM outlines: 245 read
  6.5 m+ (two storeys). Most were in attached groups: a shared roof takes the group's median eave and median ridge
  separately, so a group where some halves read as bungalows got a 2.5 m eave under a 7 m+ ridge.
- A shared roof whose ridge is 6.3 m+ above the group's floor now has its eaves at 5.6 m or more.
- Low-eave houses 1201 -> 981; of the 245 two-storey ones, 35 still have eaves under 4 m (borderline ridges).
- Checks: roads 0, shops 167/167, doors 1 (known), glass 1 (known).

### Second street-level round: Gosbrook Road chapel, trees off shed doorsteps (2026-12-15)
- 56 more random Street View spots, 8 in each area (pairs kept local). Houses, hedges and roads broadly match now;
  no new pattern across areas. Checked the Prospect Street parade in a picture: white fronts east, brick west.
- The old red-brick chapel on Gosbrook Road (w137356908, untagged) was white render from an inferred look: now a
  landmark with red brick, slate, sandstone dressings, arched windows and a coped gable to the street. (Its eave
  setting doesn't apply: the outline includes the offices behind, which read single-storey.)
- A birch trunk grew on a shed doorstep at 3041,1230 (door_check). Sheds now record their doorstep and no tree
  trunk is planted within a metre of one.
- Kelmscott Close's grass in the road is the real island in its turning head: left.
- Checks: roads 0, shops 167/167, doors 1 (known), glass 1 (known).

### Aerial look and the last road jump (2026-12-15)
- Ten aerial views over the areas. Layout, roofs and roads read right. Gardens looked bare from above, so measured
  the trees against the LiDAR: real canopy covers 19.6% of open land, the modelled crowns 18.4%, overlapping 69% of
  it. Close enough; no change.
- The last road jump (3173,3165): a doorstep's step up cleared the headroom above it, taking the pavement's
  half-step with it. Half-steps a stamp cleared to air are now put back after the stamps.
  `ROAD_LIMIT=0.5 road_check.py`: 0 full-block jumps anywhere on roads or pavements.
- Checks: roads 0, shops 167/167, doors 1 (known), glass 1 (known).

### Two-storey houses on hills, no bungalows under tall roofs (2026-12-15)
- shared_roofs: a row joined a step at a time down a hill (floors more than 1 m apart) now shares its heights above each house's own floor, not one level roof line; the top houses had been left with bungalow walls (e.g. a 12-house row of semis rising 5 m).
- fit_roof: lifting a low reading to 2.5 m bungalow walls no longer raises the ridge too; only an added storey does. 118 bungalows had 5-6 m tall roofs on 3-block walls; now 1.
- Roof log gains "shared" and floor columns. Houses with two-storey LiDAR but walls under 4 m: 35 -> 28, mostly ridges near 6.2 m (chalet bungalows, left). Checks: roads 0 drops / 0 full-block jumps, shops 167/167, doors 1 one-way, glass 1 fault, as before.

### Roofs no longer the same block as their walls (2026-12-15)
- Red tile roofs were bricks (same as red brick walls), brown tile mud bricks (same as buff brick), clay tile granite (same as orange brick): the roof vanished into the walls. Where the roof block would equal the wall block it now swaps to the nearest other tile (red <-> clay, brown -> dark). 617 roofs changed: 220 red tile on red brick -> clay (granite), 397 brown tile on buff brick -> dark tile.
- The dark wood beside some upper windows is the mock-Tudor beams (white render + dark oak), left as is.
- Checks as before: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Back gardens: patios and planted borders (2026-12-15)
- garden_life: a polished andesite patio on the grass within 2 m of each house's back wall (85k blocks), and flower/shrub borders along the fences between back gardens (210k border cells, ~30% flowers, ~15% azalea shrubs; no lilacs so nothing tops a fence). Borders are placed after the sheds and skip shed doorsteps (a first try left 12 shed doors blocked by a shrub).
- The lanes' ragged look was checked: diagonal service roads are the right width (6-7 cells per row for 4 m), the zig-zag is the block grid; left.
- Checks as before: roads 0 drops / 0 full-block jumps, shops 167/167, doors 1 one-way, glass 1 fault.

### Sheds that fit, in big gardens only (2026-12-15)
- garden_life: a house's shed went at its garden's single furthest cell, which nearly always crossed into the next plot, so only 132 were built. Now it takes the furthest spot where the whole 3x3 and its doorstep are the same garden's level grass, and only in back gardens with 150 m2+ of lawn (so a small terrace garden isn't swallowed by one): 1372 sheds.
- Sheds go into keep_clear (no tree trunk inside or on the doorstep) and a new G["shed_xz"], which OSM barrier fences skip (their lines are approximate; a fence ran across some shed doors).
- Checks as before: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Back-garden fences join up (2026-12-15)
- garden_fences: boundaries running diagonally only met at corners, so the fence was a dotted line of lone posts. Each diagonal step now gets one filler block (on level grass, not on anything else), and a post still standing alone is dropped. Lone fence/pane poles across the world: 68k -> 37.6k.
- Checked the new patios, borders and sheds at ground level from inside four back gardens: patio strip, flowers along fences, sheds at the far end.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way; glass 3 faults (was 1): two garden fence arms point at a cell later covered by tall grass (2 of 212k fence blocks), left.

### House interiors: rooms, a lounge, a second bedroom, bungalows furnished (2026-12-15)
- Looked at how others do it: Arnis (OSM -> Minecraft, --interior) splits each storey into rooms with walls and doorways and furnishes each by use (beds, kitchen of furnace/crafting table/cauldron/barrel, bookshelves, ladders, a light within 3 blocks of most floor); vanilla furniture guides use stairs for sofas, carpets for rugs, cauldrons for sinks, barrels for cupboards. Storeys stay 3 blocks (2.4-3 m real; the LiDAR eaves depend on it).
- houses.rooms(): houses of 30+ interior cells get a plastered (white terracotta) wall across the middle of the long side on each floor, with a doorway, kept off the stairs and the hall inside the front door. Front room: lounge() (3-seat sofa against a wall, 2x3 rug, bookcase with a plant, ceiling light; upstairs a second single bed, a two-high wardrobe, a light). Back room: furnish()'s kitchen-diner and main bedroom. 7074 houses have two rooms.
- Bungalows (walls under 5 m) were left empty: now furnished on the ground floor (984), bed and all.
- Furnishing now waits until the front door is placed, so the hall inside it and the cell past it stay clear.
- Checks as before: roads 0 drops, shops 167/167, doors 1 one-way, glass 3 faults. Photographed a terrace, a detached house and a bungalow from inside (rooms, doorway, sofa/rug, bookcase, dining table, lights); upstairs not photographed.
- Looked upstairs (terrace and detached, 2026-12-15): bedrooms were bare and dark, as the upstairs light needed walls of 7 m+ (nearly all are 5.6 -> ey = fl + 6). Now every upstairs gets a ceiling light, and each bed a bedside cupboard (barrel) with a lit candle beside its head and a rug past its foot. Narrow terraces stay one room per floor (the stairs fill the middle). Checks as before.

### Bigger houses get four rooms a floor (2026-12-15)
- Looked inside semis (fine: kitchen, dining table, light, dividing wall, rug upstairs) and small terraces (2-3 blocks wide inside: rightly one room).
- Big detached houses had two huge, bare rooms a floor. rooms() now splits a half of 50+ m2 once more (2262 houses): downstairs a kitchen-diner, a lounge, a sitting room and a stair hall; upstairs up to four bedrooms. With no hall in a half, the lounge-type room takes the stairs so the kitchen run fits.
- extras(): rooms past 25 m2 get one more piece per 15 m2 against the walls, spaced apart (armchair, potted plant, bookcase, cupboard; bedrooms a desk and chest).
- CAV_ROOMLOG=file logs each house's interior size, whether it split and a camera spot in the middle.
- Checks as before: roads 0 drops, shops 167/167, doors 1 one-way, glass 3 faults.

### Fences by the water (2026-12-15)
- The two new glass faults were garden fences on a chunk edge whose arm pointed at waterside tall grass: the waterside stamp wrote grass over fence cells after the house builder, and trim_arms can't see across a chunk edge. Waterside grass now skips cells the house builder already filled.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault (the old countryside post at 4000,80,1748).

### Front garden walls (2026-12-15)
- Street-level look at six random streets: front walls were broken by pseudo-random "gate" gaps every ~11 cells, each with a pair of brick piers, on top of the real gaps the front paths and drives already make. Random gaps gone (walls, hedges and front fences); gate piers now only beside a real path or drive, and never on a cell the house builder kept (a pier had blocked the Corner Store's side door).
- On diagonal streets the wall only touched at corners, so each block stood as a lone post. fill_diagonals() (the back-fence fix, now shared) fills one cell per diagonal step for front walls too.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault; lone poles 37969 -> 36831.

### Stepped walls and fences on slopes (2026-12-15)
- Where a front wall or garden fence climbs a block from one cell to the next, the two pieces didn't join (walls only join at the same height). step_up() gives the lower piece a second block level with its higher neighbour, like a stepped garden wall. Garden fence blocks 213k -> 247k; lone poles 36831 -> 36449.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Windows on narrow house fronts (2026-12-15)
- Views from the road at six random spots: a row of houses with their gable ends to the street showed fronts with doors and number plaques but no windows. Windows follow one grid for the whole map (2 cells in every 5), so a 5-7 cell front can fall between them.
- A front door with no window of its own house within 2-4 cells either side now gets one 2 cells to each side (where the wall is an outside wall, not a party wall or corner), on every storey.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Driveways (2026-12-15)
- Raised street views: drives were coarse dirt (the farm-track block) and slanting ones were ragged, H-shaped strips where the rounding skipped cells. Drives keep the track surface (dropped kerbs, gate piers, cars still find them) but a new drive layer gives each house gravel, tarmac (grey concrete) or buff block paving (mud bricks), and a hole with drive on both sides is filled.
- Checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

### Holes in low roofs (2026-12-15)
- Raised views showed pale squares and holes in some low hipped roofs: the upstairs of a two-storey house whose roof comes down to the first floor. Upstairs furniture (the dividing wall, cupboards, candles) took the place of roof tiles where the slope met it, and the stairwell was cleared to 5 blocks above the floor, through the roof.
- Furniture a house's rooms() adds at or above the roof line over its cell is dropped (a bed's other half with it): 278 blocks. The stairwell and landing are cleared only up to just under the roof.
- Builds ran slow (about 18 minutes) while the machine was busy; checks: roads 0 drops, shops 167/167, doors 1 one-way, glass 1 fault.

- Front paths that slant to the road now pave the corner block at each step, so they join edge to edge instead of
  reading as a dotted line of single blocks across the lawn. Checks: roads 0 drops, shops 167/167, doors 1 known,
  glass 1 known.

- Lone one-block bumps and pits in open ground (grass, fields, woods, cemeteries; LiDAR noise) are levelled to
  their neighbours before anything is built: 3035 bumps and 2511 pits, so ridges no longer have single-block
  notches and lawns no longer have single raised blocks. Checks: roads 0 drops, shops 167/167, doors 1 known,
  glass 1 known.

- Tried and dropped: smoothing the hip distance field on big outlines (over 400 cells) to calm the wavy roof bands on
  Priory Court (w140485405). In the game the bands were no smoother and the corners rounded off; undone and rebuilt.
  Random interiors, parks and public buildings were looked at too; nothing else needed fixing this round.

- Hipped roofs measure each cell's distance to the eaves on the grid (chessboard) instead of in a straight line.
  Straight-line distance bends into circles round an inside corner, so where a wing met the main range (Priory
  Court's U, every L-shaped house) the roof stepped in wavy bands; now the valley is a clean diagonal and the bands
  run straight. Grid-aligned rectangles are unchanged.
  Checks: roads 0 drops, shops 167/167, doors 1 known, glass 1 known.
- Roof change checked in the game: Priory Court's join is straight steps; 6 L-shaped houses look the same as before; in
  the town centre (where shops sit at an angle, not squared) 9 roofs changed and the two looked at closely have
  straighter bands and a neater valley, no roof changed kind. A slanting street of squared houses (1800-1880,
  2040-2110) has no change at all.

- Spawn moved (user's choice) from a river wall under Caversham Bridge to the shopping centre: 3 m inside St Martins
  Precinct from Church Street (3322, 40, 3414), facing south down the precinct between the shopfronts; level.dat
  now carries a SpawnAngle (write_level_dat angle=). The credits sign follows the spawn. Only the downloadable world
  is affected; the server's players keep their own spawn points. Checks: roads 0 drops, shops 167/167, doors 1
  known, glass 1 known.

- Pedestrian precincts (OSM highway=pedestrian areas: St Martins Precinct by the new spawn, and a riverside plaza)
  had no mapped furniture and read as an empty yard. features.precincts() puts, every 8 m on paving 3 m+ from any
  wall (so never in a shop door), in turn a bench pair back to back, a moss planter with a flowering azalea and a
  dark oak lamp post: 17 pieces. Checks: roads 0 drops, shops 167/167, doors 1 known, glass 1 known.

- Alto Lounge (32-32A Church Street) has taken over no. 30 next door, the old Thames Hospice shop (Henley Standard,
  Nov 2026: licence for 30-32A, new signage approved Nov 2025, reopened 16 Dec 2026 after a refit). No. 30
  (w968604071) is now an Alto Lounge unit (shops.EXTRA) with tables, and its OSM point for Asian Rose Massage is
  dropped (shops.GONE). Both units have mustard-yellow window frames and fascia (shops.SPECIAL, from the user's photo
  of the new frontage). New houses.JOINS: separate buildings that are one business inside get a 3-wide doorway
  through the wall between them where their floors are level; Alto's two rooms now join up. Not done: the pavement
  tables behind barriers, the green tiles under the windows. Checks: roads 0 drops, shops 167/167, doors 1 known,
  glass 1 known.

- Alto Lounge's pavement seating (features.alto_terrace, from the user's photo): two bistro tables (dark oak fence
  with a birch pressure plate) with a birch-stair chair each side, one block out from the windows, and a run of
  black glass-pane screens along the kerb side with a gap opposite the door. Checked by block slice; not seen in a
  picture yet (the user's game was open). Checks: roads 0 drops, shops 167/167, doors 1 known, glass 1 known
  (lone poles +2: the two table legs).

- Shops that changed hands since the map was drawn (shops.NOW, by old name or by number and street; also used for
  the fascia name in houses.py, and shops.GONE is honoured there too): 2A Prospect Street is Slowtime Mondays,
  menswear, opened Oct 2026 in The Edit's old unit (Henley Standard); Berkshire Vapers (closed Nov 2025) is
  Casa 35, a Mediterranean deli (B Radio, Nov 2026). Not done: The Edit moved to 57 Church Street, but the map
  has no unit for 57 (the building is no. 59 with Cadeaux in it), so it isn't placed. Shop list confirms both
  names; not looked at closely in a picture. Checks: roads 0 drops, shops 167/167, doors 1 known, glass 1 known.

- Checked, nothing changed (2026-12-17):
  - Lone poles (35,997): almost all meant. Spruce fence under a pressure plate = indoor table legs (8.1k); dark oak
    fence columns = lamp posts (8.2k); cobblestone/stone brick/andesite walls standing alone on grass east of
    x 4500 = cemetery headstones; brick wall singles = gate piers.
  - Vacant units in Caversham: 15 Bridge Street is still advertised to let (LoopNet); no news found for the Hemdean
    Road ones or the Church Street one at 3331,3430, so they stay vacant.
  - The two standing faults: the one-way door (3345,40,3377) is a tiny outbuilding off Church Road whose door
    faces a neighbour's brick wall; the glass fault (4000,80,1748) is a field fence end with an arm pointing at air.
    Both left.
  - eye_view (offline) raised views of the Emmer Green, Henley Road, Caversham Park Village, Fox and Hounds and
    Bridge Street parades while the user's game was open: nothing clearly broken, but too coarse to judge
    shopfronts; to look at again in game.

- The Edit, womenswear, has moved to 57 Church Street (its own site, theeditshop.co.uk). The map has no unit for
  57: the building (w162472511, tagged 59) had Cadeaux alone across its 20 m Church Street frontage, and odd numbers
  rise eastward here (Waitrose 51, the office at 59 just east), so The Edit is estimated as the east half
  (shops.EXTRA at 3436,3431), kept to the Church Street block ("extent") with its door forced on that front at
  3433,3429. Cadeaux keeps the west half. First try fitted it out in the back wing, unreachable from the door
  (shop check caught it). Checked by block slice and shop check; no in-game picture.
- In-game pictures are blocked: gamescope fails "vkCreateDevice failed (VkResult: -3)" and the kernel log shows
  NVRM "can't alloc VA space for mapping" (out of BAR1 space). An app of the user's (opensquelch's WebKit view)
  holds 4.3 GB of video memory. Needs a reboot or that app restarted; not touched. The parade tour waits for it.
- Checks: roads 0 drops, shops 168/168, doors 1 known, glass 1 known.

- 2026-12-18: In-game parade tour (GPU mapping space freed): Church Street (The Edit, behind the Christmas tree), Emmer Green parade and corner, Henley Road Co-op, Caversham Park, Prospect Street. One fault: a "#" grid of garden fences on the Kidmore End Road / Grove Road verge, from houses across the road. Garden fences now drop a cell whose straight line to its nearest house crosses a road. Garden fence blocks 247k -> 238k; corner shot clean. Checks: roads 0, shops 168/168, doors 1 one-way (known), glass 1 (known).
- 2026-12-18: In-game tour, second batch (8 shopfronts: Seven Oaks, Co-op Henley Road, Launderama, Art Jam Studio, Pathaan's, Spill, Warings, V & I Hardware). No faults found. Pathaan's parade looks blank upstairs only because its front is diagonal to the grid; its grey-glass windows are there every third block.
- 2026-12-19: In-game tour, third batch (landmarks: St Peter's, Caversham Library precinct, Caversham Baptist Church, St John the Baptist, Caversham Bridge, Christchurch Bridge, Caversham Court Gardens, Caversham Park, Caversham Primary). No build faults. Noted: the black slab in Caversham Court Gardens is the pop-up cinema screen's back; the grey wall south of Christchurch Bridge is the world's edge along the south bank (Reading not built); one dark rounded object in the library precinct isn't a built block (likely a spawned mob).
- 2026-12-19: In-game tour, fourth batch: eye-level views along 8 random residential streets (St Barnabas Road, Grass Hill, Managua Close, Highmoor Road, Thetford Mews, Wolsey Road, Queensway, Woodlands Grove). No faults. The Grass Hill trunk at the road's corner (2318,3222) is a LiDAR street tree on a one-cell verge; its crown keeps the 4 m headroom over the road.
- 2026-12-22: In-game tour, fifth batch: raised views over 8 random homes (Emmer Green, Caversham Heights, Lower Caversham, Caversham Park Village). No faults. The fence runs on the open grass near 4632,3430 are back-garden boundaries on land mapped only as residential, so left.
- 2026-12-22: Floating-block scan (blocks with air on all six sides, whole world). Found ~155 lone top roof tiles (deepslate tiles, red nether bricks, mud bricks, planks, granite) whose four neighbours sit a block lower, leaving a hole into the attic. houses.py now fills one block under such a tile. After rebuild: none left; remaining floaters are meant (272 indoor stair flights, 87 hanging chains, a diagonal goal crossbar, fair and play kit bits, tree-crown edge leaves). Checks unchanged: roads 0, shops 168/168, doors 1 (known), glass 1 (known).
