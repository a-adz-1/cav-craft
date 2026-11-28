"""The Winter Wonderland observation wheel as a wheel that turns.

Blocks can't rotate, so the rim, lights, spokes and gondolas are display entities (blocks drawn as movable
models) and a small datapack, "cavwheel", turns them while the lever at the boarding platform is on:

  - rim, light ring, lamps and spokes sit at the hub and are turned by their transformation, one keyframe a
    second (4.5 degrees), which the game smooths in between. The wheel looks the same every 90 degrees, so
    20 keyframes cover it and it then jumps back unseen;
  - the 20 gondolas stay upright and are carried round every tick; right-click one to sit in it (sneak to get
    out; anyone up in the air by the wheel floats down);
  - the turn's state is three scores on the hub marker, so a rebuilt wheel (a new marker) starts from rest.

Everything is relative to the hub marker, so the pack doesn't care where the wheel is or what the world's
dimension is called. Singleplayer: the pack is in the world's datapacks folder. On a server with several
worlds, datapacks load from the main world's folder only: copy it there.

    .venv/bin/python tools/wheel.py spike <world> x y z     # a test pack that summons the wheel at x y z itself
"""
import json
import math
import os
import shutil
import sys

import anvil

R = 16                      # rim radius, blocks
FRAMES, TICKS = 20, 20      # keyframes in a quarter turn, ticks each
STEP = 90 / FRAMES          # degrees a keyframe
REV = 4 * FRAMES * TICKS    # ticks a full turn
GONDOLAS = 20
HANG = (0.0, -2.6, 1.8)     # gondola floor centre from its point on the rim: below, and beside the wheel's plane
F = anvil.Float


def rotating_parts():
    """(block, start point (x, y) from the hub, angle of its long axis, (length, thickness, width in z))."""
    out = []
    seg = 360 / 32
    for j in range(32):
        a = math.radians(j * seg)
        along = j * seg + 90 + seg / 2                      # a chord from this rim point to the next
        for r, th, w, block in ((R, 1.0, 1.0, "white_concrete"),
                                (R - 1.1, 0.7, 0.8, ("lime", "light_blue", "cyan", "light_blue")[j % 4] + "_stained_glass")):
            out.append((block, (r * math.cos(a), r * math.sin(a)), along, (2 * r * math.sin(math.radians(seg / 2)), th, w)))
        a2 = math.radians(j * seg + seg / 2)                # a lamp on the rim, standing proud of it each side
        out.append(("sea_lantern", ((R - 0.3) * math.cos(a2), (R - 0.3) * math.sin(a2)), j * seg + seg / 2, (0.6, 0.6, 1.4)))
    for j in range(16):
        a = math.radians(j * 22.5)
        out.append(("light_gray_concrete", (0.8 * math.cos(a), 0.8 * math.sin(a)), j * 22.5, (R - 1.3, 0.2, 0.2)))
    return out


def transformation(part, theta):
    """The part turned theta degrees about the hub: the unit cube scaled, turned about z, then moved."""
    _, (px, py), along, (ln, th, w) = part
    t, a = math.radians(theta), math.radians(along + theta)
    x = px * math.cos(t) - py * math.sin(t) + th / 2 * math.sin(a)      # centred across its thickness
    y = px * math.sin(t) + py * math.cos(t) - th / 2 * math.cos(a)
    return {"translation": [F(round(x, 4)), F(round(y, 4)), F(-w / 2)],
            "left_rotation": [F(0), F(0), F(round(math.sin(a / 2), 5)), F(round(math.cos(a / 2), 5))],
            "scale": [F(ln), F(th), F(w)], "right_rotation": [F(0), F(0), F(0), F(1)]}


def display(pos, block, tr, tags, **extra):
    return dict({"id": "minecraft:block_display", "Pos": [float(v) for v in pos], "Tags": tags,
                 "block_state": {"Name": "minecraft:" + block}, "transformation": tr,
                 "view_range": F(6), "brightness": {"sky": 15, "block": 15}}, **extra)


def box(x, y, z, sx, sy, sz):
    return {"translation": [F(x), F(y), F(z)], "left_rotation": [F(0), F(0), F(0), F(1)],
            "scale": [F(sx), F(sy), F(sz)], "right_rotation": [F(0), F(0), F(0), F(1)]}


def gondola_pos(hub, k):
    a = 2 * math.pi * k / GONDOLAS
    return (hub[0] + R * math.cos(a) + HANG[0], hub[1] + R * math.sin(a) + HANG[1], hub[2] + HANG[2])


def entities(hub):
    """Every entity of the wheel at rest, hub = the centre of the hub block."""
    out = [{"id": "minecraft:marker", "Pos": [float(v) for v in hub], "Tags": ["cw_hub"]}]
    for i, part in enumerate(rotating_parts()):
        out.append(display(hub, part[0], transformation(part, 0), ["cw_p", f"cw_p{i}"]))
    for k in range(GONDOLAS):
        p, tags = gondola_pos(hub, k), ["cw_g", f"cw_g{k}"]
        for block, tr, more in (("white_concrete", box(-1, -0.25, -1.1, 2, 0.25, 2.2), ["cw_seat"]),        # floor
                                ("glass", box(-1, 0, -1.1, 2, 1.9, 2.2), []),                              # cabin
                                ("smooth_quartz", box(-1.1, 1.9, -1.2, 2.2, 0.25, 2.4), []),               # roof
                                ("light_gray_concrete", box(-0.1, 2.15, -0.1, 0.2, 0.55, 0.2), []),        # hanger
                                ("light_gray_concrete", box(-0.1, 2.5, -HANG[2], 0.2, 0.2, HANG[2]), [])):  # axle to the rim
            out.append(display(p, block, tr, tags + more, teleport_duration=1))
        out.append({"id": "minecraft:interaction", "Pos": [float(v) for v in p], "Tags": tags + ["cw_i"],
                    "width": F(2.2), "height": F(2.0), "response": anvil.Byte(1)})
    return out


def snbt(v):
    if isinstance(v, dict):
        return "{" + ",".join(f"{k}:{snbt(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(snbt(x) for x in v) + "]"
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, anvil.Byte):
        return f"{int(v)}b"
    if isinstance(v, anvil.Float):
        return f"{float(v):g}f"
    return f"{v:g}d" if isinstance(v, float) else str(int(v))


def write_pack(world, lever, spike=None):
    """The datapack, into <world>/datapacks/cavwheel. lever = the lever's block position from the hub block."""
    root = os.path.join(world, "datapacks", "cavwheel")
    shutil.rmtree(root, ignore_errors=True)
    fn = os.path.join(root, "data", "cavwheel", "function")
    os.makedirs(os.path.join(fn, "f"))
    os.makedirs(os.path.join(root, "data", "minecraft", "tags", "function"))

    def w(name, lines):
        with open(os.path.join(fn, name + ".mcfunction"), "w") as f:
            f.write("\n".join(lines) + "\n")

    json.dump({"pack": {"description": "Cavcraft: the Winter Wonderland wheel turns", "pack_format": 94,
                        "min_format": 94, "max_format": 94}}, open(os.path.join(root, "pack.mcmeta"), "w"))
    for tag, name in (("load", "load"), ("tick", "tick")):
        json.dump({"values": ["cavwheel:" + name]},
                  open(os.path.join(root, "data", "minecraft", "tags", "function", tag + ".json"), "w"))
    w("load", [f"scoreboard objectives add {o} dummy" for o in ("cw", "cw_t", "cw_f", "cw_a")])
    # one cheap selector a tick when the wheel isn't loaded (it is somebody else's server too)
    w("tick", (["execute unless score #spiked cw matches 1 run function cavwheel:spike"] if spike else []) +
      ["execute as @e[type=minecraft:marker,tag=cw_hub] at @s run function cavwheel:main"])
    lx, ly, lz = lever
    w("main", [
        "execute unless score @s cw_t matches -1.. run function cavwheel:init",
        # boarding: whoever right-clicked a gondola sits on its floor
        "execute as @e[type=minecraft:interaction,tag=cw_i,distance=..40] at @s on target run "
        "ride @s mount @e[type=minecraft:block_display,tag=cw_seat,distance=..1,limit=1,sort=nearest]",
        "execute as @e[type=minecraft:interaction,tag=cw_i,distance=..40] run data remove entity @s interaction",
        # getting out at the top is a long way down
        f"execute positioned ~-{R + 6} ~-{R - 2} ~-5 run effect give @a[dx={2 * R + 12},dy={2 * R + 6},dz=10] "
        "minecraft:slow_falling 2 0 true",
        # the lever is read between keyframes only, so the wheel always stops with rim and gondolas in step
        f"execute if score @s cw_t matches {TICKS - 1} unless block ~{lx} ~{ly} ~{lz} minecraft:lever[powered=true] "
        "unless score #force cw matches 1 run return 0",
        "scoreboard players add @s cw_t 1",
        f"execute if score @s cw_t matches {TICKS} run function cavwheel:advance",
        "execute if score @s cw_t matches 0 run function cavwheel:frame",
        "execute if score @s cw_t matches 0.. run scoreboard players add @s cw_a 1",
        f"execute if score @s cw_a matches {REV}.. run scoreboard players remove @s cw_a {REV}",
        "function cavwheel:gondolas",
    ])
    w("init", [f"scoreboard players set @s cw_t {TICKS - 1}", "scoreboard players set @s cw_f -1",
               "scoreboard players set @s cw_a 0"])
    w("advance", ["scoreboard players add @s cw_f 1", "scoreboard players set @s cw_t 0",
                  f"execute if score @s cw_f matches {FRAMES}.. run function cavwheel:wrap"])
    # a quarter turn done: snap back to the start (it looks the same) and carry on a tick later
    w("wrap", ["scoreboard players set @s cw_f 0", "scoreboard players set @s cw_t -1", "function cavwheel:f/reset"])
    w("frame", [f"execute if score @s cw_f matches {k} run function cavwheel:f/{k}" for k in range(FRAMES)])
    parts = rotating_parts()
    for name, theta, dur in [("reset", 0, 0)] + [(str(k), (k + 1) * STEP, TICKS) for k in range(FRAMES)]:
        lines = []
        for i, part in enumerate(parts):
            tr = transformation(part, theta)
            lines.append(f"data merge entity @e[type=minecraft:block_display,tag=cw_p{i},distance=..2,limit=1] " + snbt(
                {"start_interpolation": 0, "interpolation_duration": dur,
                 "transformation": {"translation": tr["translation"], "left_rotation": tr["left_rotation"]}}))
        w("f/" + name, lines)
    per = REV // GONDOLAS
    w("gondolas", [f'function cavwheel:g {{k:{k * per},tag:"cw_g{k}"}}' for k in range(GONDOLAS)])
    # where a gondola is on the circle, as a direction to look in from the hub: east and up to a quarter turn
    # either way (ga), or west likewise (gb)
    w("g", ["$scoreboard players set #x cw $(k)", "scoreboard players operation #x cw += @s cw_a",
            f"execute if score #x cw matches {REV}.. run scoreboard players remove #x cw {REV}",
            f"execute if score #x cw matches {REV * 3 // 4}.. run scoreboard players remove #x cw {REV}",
            '$data modify storage cavwheel:o tag set value "$(tag)"',
            f"execute if score #x cw matches ..{REV // 4 - 1} run function cavwheel:ga",
            f"execute if score #x cw matches {REV // 4}.. run function cavwheel:gb",
            "function cavwheel:g2 with storage cavwheel:o"])
    deg = 360 / REV
    w("ga", ["data modify storage cavwheel:o yaw set value -90",
             f"execute store result storage cavwheel:o pitch double {-deg} run scoreboard players get #x cw"])
    w("gb", [f"scoreboard players remove #x cw {REV // 2}", "data modify storage cavwheel:o yaw set value 90",
             f"execute store result storage cavwheel:o pitch double {deg} run scoreboard players get #x cw"])
    # by tag over the whole wheel, so a gondola left behind by a chunk unloading catches up
    w("g2", [f"$execute as @e[tag=$(tag),distance=..{2 * R + 8}] rotated $(yaw) $(pitch) positioned ^ ^ ^{R} "
             f"positioned ~{HANG[0]} ~{HANG[1]} ~{HANG[2]} run tp @s ~ ~ ~"])
    if spike:
        x, y, z = spike
        lines = [f"execute unless loaded {x} {y} {z} run return 0",
                 f"fill {x - R - 3} {y - R - 4} {z - 1} {x + R + 3} {y + R + 2} {z + 3} minecraft:air"]
        for n, e in enumerate(entities((x + 0.5, y + 0.5, z + 0.5))):
            e = dict(e)
            px, py, pz = e.pop("Pos")
            if "cw_seat" in e["Tags"] and "cw_g0" in e["Tags"]:
                e["Passengers"] = [{"id": "minecraft:armor_stand"}]
            lines.append(f"summon {e.pop('id')} {px:.3f} {py:.3f} {pz:.3f} " + snbt(e))
        w("spike", lines + ["scoreboard players set #force cw 1", "scoreboard players set #spiked cw 1"])
    n = sum(len(open(os.path.join(d, f)).readlines()) for d, _, fs in os.walk(fn) for f in fs)
    print(f"wheel datapack: {len(parts)} turning parts, {GONDOLAS} gondolas, {n} commands -> {root}")


if __name__ == "__main__":
    assert abs(transformation(rotating_parts()[0], 90)["translation"][1] - (R - 0.5 * math.cos(math.radians(185.625)))) < 0.01
    if sys.argv[1] == "spike":
        write_pack(sys.argv[2], (0, 0, 0), spike=tuple(int(v) for v in sys.argv[3:6]))
