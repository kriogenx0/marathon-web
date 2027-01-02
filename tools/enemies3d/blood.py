"""Blood and sparks, in both plugins.

    blood.py [--look PICTURE]

The engine makes the shapes of blood itself: each drop flies, falls and splatters
on its own (GameWorld/blood.cpp). Here is its colour, a strip along the edge of the
skin from thick, dark blood to thin, light blood, and how much of it each creature sheds.

A splash in a liquid is made of the same drops: a crown of strands and a jet in
the middle (splash_up() there).

The mesh is the sparks that fly from a hit on armour. It takes the place of the
sprites that such a hit shows; the engine picks one of several ways for them to fly
each time (spill_blood in GameWorld/ephemera.cpp).
"""
import argparse
import os

import numpy as np
from PIL import Image

import kit
from kit import A, closed, noise
from rig import Mesh, Part, Skeleton, aim, bake, colour, unit, write_dim3
from sdf import cone, ellipsoid, place, union

KINDS = 4  # ways to fly
SPARK, FLASH = range(2)
GLINT = 14  # ticks
SPARKS = 16
SPREAD = 512  # how far from the middle the sparks lie at rest, so that the engine's numbers reach as far as they fly
SHEET, STRIP = .8, (.84, .96)  # how much of the skin the mesh has, and from where to where the blood is


def around(i, n, turned=0.0):
    z = (i + .5) / n * 2 - 1
    return A([np.cos(i * 2.4 + turned) * np.sqrt(1 - z * z), z, np.sin(i * 2.4 + turned) * np.sqrt(1 - z * z)])


AFAR = [around(i, SPARKS, 1.1) * SPREAD for i in range(SPARKS)]
BONES = {f"{end}{i}": (None, tuple(AFAR[i])) for i in range(SPARKS) for end in ("Lead", "Last")}
BONES |= {n: (None, (0, -800, 0)) for n in ("Flash", "Flash2")}
RIG = Skeleton(BONES)


# ---- shapes ----

def spark(i, thick=1.0):
    """A thin streak between its two ends: they draw it out, and let it shrink to a point."""
    r = np.random.RandomState(500 + i)
    fat = r.uniform(3.2, 6) * thick
    rows = 5
    a = np.arange(4) * np.pi / 2
    ring = np.stack([np.cos(a), np.zeros(4), np.sin(a)], 1)
    v, n, t = closed([ring * fat * f + [0, y, 0] for f, y in zip((.7, 1, .8, .5, .2), (3, 1, 0, -1, -2))], A([0, 5, 0.0]), A([0, -4, 0.0]))
    share = np.concatenate([[0], np.repeat(np.linspace(0, 1, rows), 4), [1]])
    return Part((v + AFAR[i], n, t), SPARK, lambda p: ([f"Lead{i}"] * len(p), [f"Last{i}"] * len(p), share), scene=False)


def flash():
    """What the shot strikes from the armour, for a moment: a ball of light with a ragged edge."""
    r = np.random.RandomState(3)
    out = []
    for i in range(13):
        z = 1 - 2 * (i + .5) / 13
        way = A([np.cos(i * 2.4) * np.sqrt(1 - z * z), z, np.sin(i * 2.4) * np.sqrt(1 - z * z)])
        out.append(cone(way * 8, way * r.uniform(46, 84), 15, 1.5))
    return place(union(ellipsoid((40, 36, 38)), *out, k=9), at=(0, -800, 0))


def parts(thick=1.0):
    return [
        *[spark(i, thick) for i in range(SPARKS)],
        Part(flash(), FLASH, kit.twins("Flash"), voxel=6, keep=.3),
    ]


# ---- flight ----

DRAG, FALL = 4.2, 1900.0  # of the air, per second; half of gravity


def flown(start, velocity, t):
    """Where something is after t seconds, and how it moves."""
    slow = np.exp(-DRAG * t)
    return start + velocity * (1 - slow) / DRAG - A([0, FALL * t * t, 0]), velocity * slow - A([0, 2 * FALL * t, 0])


def nothing():
    w = kit.rest(RIG)
    kit.put_away(RIG, w, *RIG.names)
    return w


def glint(seed, fast=1500, bright=1.0, ticks=GLINT):
    """A flash, and sparks that jump off it, most of them back to where the shot came from. fast: how they start; bright: the flash's size."""
    r = np.random.RandomState(seed)
    streaks = []
    for i in range(SPARKS):
        a, off = r.uniform(0, 2 * np.pi), np.sqrt(r.uniform())
        way = unit([np.cos(a) * off, np.sin(a) * off * .9 + .15, (-1 if r.uniform() < .8 else 1) * np.sqrt(max(1 - off * off, .03))])
        streaks.append((way, fast * r.lognormal(0, .45), r.uniform(.03, .06), r.uniform(.12, .42)))
    out = []
    for k in range(ticks + 1):
        w, now = nothing(), (k + .7) / 30
        for i, (way, speed, long, dies) in enumerate(streaks):
            if now > dies:
                continue
            head, going = flown(A([0, 0, 0.0]), way * speed, now)
            tail = flown(A([0, 0, 0.0]), way * speed, max(now - long * (1 - now / dies) - .004, 0))[0]
            w[f"Lead{i}"] = w[f"Last{i}"] = (aim([0, 1, 0], [0, 0, 1], going, [.3, .2, 1]), None)
            w[f"Lead{i}"], w[f"Last{i}"] = (w[f"Lead{i}"][0], head), (w[f"Last{i}"][0], tail)
        size = (.6, 1, .8, .45, .2)[k] if k < 5 else 0
        if size:
            kit.swell(w, "Flash", "Flash2", (0, 0, -14), (np.sin(seed), np.cos(seed), .2), size * bright)
        out.append(w)
    return out


def sequences():
    return [glint(80 + k) for k in range(KINDS)]


# ---- colours ----

def surface(p, n, material):
    if material == SPARK:
        return .55 + .4 * noise(p * .09, 4)
    return np.clip(1.25 - np.linalg.norm(p + [0, 800, 0], axis=1) / 80, 0, 1)


SPARKS_OF = {  # from the rim to the middle
    "rose": kit.ramp("542e2e", "a4645c", "cfa093", "f0e0d8", "ffffff"),
    "moss": kit.ramp("213321", "3f6040", "618961", "cfe0cf", "ffffff"),
    "blue": kit.ramp("0e253f", "1e518a", "4c86c8", "cfe0f4", "ffffff"),
    "ash": kit.ramp("2c2c2c", "5a5a5a", "969696", "dcdcdc", "ffffff"),
    "aqua": kit.ramp("00444d", "0088a0", "00b0c9", "c4f0f6", "ffffff"),
    "rust": kit.ramp("351705", "7a3c12", "c8734f", "f4dccc", "ffffff"),
    "gold": kit.ramp("4c506c", "7078b0", "a4adeb", "fef495", "fffbe0"),
    "flame": kit.ramp("7a3414", "c8734f", "fbaf8b", "fef495", "fffbe0"),
    "salmon": kit.ramp("6b4f4b", "a87460", "fbaf8b", "ffd8c4", "fff4ec"),
    "iron": kit.ramp("3c3c3c", "5a5a5a", "787878", "969696", "c0c0c0"),
}


class Hit:
    """What a creature shows when it's hit. sprites: the sequences of its collection that this takes the place of;
    colours: of its blood, for each of the collection's colour sets; sparks: theirs, if a hit strikes sparks instead of blood;
    stays: whether its blood stays where it lands."""

    def __init__(self, who, collection, sprites, size, colours=None, sparks=None, stays=True):
        self.who, self.collection, self.sprites, self.size, self.stays = who, collection, sprites, size, stays
        self.bleeds, self.sparks = bool(colours), sparks
        self.skins = list(zip(colours or [None] * len(sparks), sparks or [None] * len(colours)))


LATER = [
    Hit("the juggernaut", 2, (3,), 1.6, sparks=["gold", "flame"]),
    Hit("the player", 4, (10,), 1, ["red"]),
    Hit("the hunter", 5, (8,), 1.2, ["green", "sky", "sea", "sky"], ["rose", "moss", "blue", "ash"]),
    Hit("the trooper", 8, (8,), 1, ["yellow"] * 3),
    Hit("the fighter", 9, (8,), 1, ["yellow"] * 5),
    Hit("the defender", 10, (7,), 1, sparks=["aqua", "aqua", "blue"]),
    Hit("the yeti", 11, (5,), 1.25, ["red", "green", "red"]),
    Hit("the crew", 12, (7, 12), 1, ["red", "red", "red", "yellow", "grey"]),  # the fourth are the assimilated
    Hit("the crew in vacuum suits", 13, (7, 12), 1, ["red", "red", "red", "yellow"], ["rose", "rose", "rust", "rose"], stays=False),
    Hit("the enforcer", 14, (5,), 1.1, ["yellow"] * 4 + ["grey"], ["aqua", "rust", "ash", "ash", "ash"]),
    Hit("the hummer", 15, (7,), 1, sparks=["aqua"] * 5),
    Hit("the cyborg", 31, (8,), 1.1, ["purple"] * 4),
]
FIRST = [
    Hit("the player", 4, (10,), 1, ["red"]),
    Hit("the hunter", 5, (5,), 1.2, ["yellow"] * 2, ["salmon"] * 2),
    Hit("the fighter", 9, (8,), 1, ["yellow"] * 4),
    Hit("the crew", 12, (6,), 1, ["red", "red", "red", "red", "yellow"]),
    Hit("the enforcer", 14, (5,), 1, ["yellow"] * 2),
    Hit("the hulk", 15, (5,), 1.3, ["teal", "sea"]),
    Hit("the juggernaut", 21, (3,), 1.6, sparks=["iron"]),
    Hit("the defense drone", 22, (2,), .8, sparks=["iron"] * 2),
    Hit("the trooper", 26, (4,), 1, ["yellow"] * 4),
    Hit("the wasp", 27, (6,), .85, ["pink"] * 3),
    Hit("the cyborg leader", 29, (4,), 1.2, ["yellow"]),
]
STRANDS = 7, 22  # that leave the wound of a hit, and of the one that kills
RISE = 7, 15  # strands around a small splash in a liquid, and around a large one
LIQUIDS = [  # what splashes, in the later games; the first has none
    Hit("water", 22, (0, 1), 1, ["water"], stays=False),
    Hit("lava", 23, (0, 1), 1, ["lava"], stays=False),
    Hit("sewage", 24, (0, 1), 1, ["sewage"], stays=False),
    Hit("the Jjaro's liquid", 25, (0, 1), 1, ["sewage"], stays=False),
    Hit("the Pfhor's goo", 26, (0, 1), 1, ["goo"], stays=False),
]
DEEP = {  # a liquid's colours, from deep to thin
    "water": kit.ramp("0a4a5a", "1c7c98", "3fa0bf", "7cc4dc", "c4ecf6"),
    "sewage": kit.ramp("2a3500", "546a00", "7d9a06", "a9c62a", "dcec8c"),
    "goo": kit.ramp("30000a", "5c0418", "a00a30", "d03050", "f09aa8"),
    "lava": kit.ramp("4a0400", "a81c00", "f05000", "ff9414", "ffdc60"),
}
THROUGH = {"water": (12, 235, 0), "sewage": (10, 200, 190), "goo": (10, 200, 200), "lava": (200, 0, 255)}  # how it shines in the dark, glosses, and how cloudy it is


def sheet(blood, sparks, value, material):
    """A skin: the sparks, and the strip of blood below them."""
    light = SPARKS_OF[sparks or "ash"]
    skin = np.asarray(colour(value, material, [light] * 2)).copy()
    size = len(skin)
    if blood:
        ramp = np.asarray((kit.BLOOD | DEEP)[blood], float)
        across = np.stack([np.interp(np.linspace(0, 1, size), np.linspace(0, 1, len(ramp)), ramp[:, c]) for c in range(3)], -1)
        skin[round(size * STRIP[0]) - 4:] = np.round(across)
    return Image.fromarray(skin)


def write(plugin, hits, mesh, value, material):
    models = os.path.join(plugin, "models")
    write_dim3(os.path.join(models, "blood.dim3"), os.path.join(models, "blood-poses.dim3"), mesh, RIG, sequences())
    name = lambda blood, sparks: "-".join(["blood"] + [x for x in (blood, sparks) if x])
    for blood, sparks in sorted({skin for hit in hits for skin in hit.skins}, key=str):
        sheet(blood, sparks, value, material).save(os.path.join(models, name(blood, sparks) + ".jpg"), quality=90, subsampling=0)
    # Red: what shines in the dark. Green: gloss. Blue: how high the surface stands.
    shines = np.arange(len(value))[:, None] < SHEET * len(value)
    look = np.stack([np.where(shines, 235, 0), np.where(shines, 0, 224), np.full(shines.shape, 128)], -1).astype(np.uint8)
    # (The engine drops a surface picture that isn't as large as the skin.)
    Image.fromarray(np.repeat(look, len(value), 1)).save(os.path.join(models, "blood-surface.jpg"), quality=95, subsampling=0)
    for liquid in sorted({skin[0] for hit in hits for skin in hit.skins} & set(DEEP)):
        Image.fromarray(np.full((*value.shape[:2], 3), THROUGH[liquid], np.uint8)).save(os.path.join(models, f"blood-{liquid}-surface.jpg"), quality=95, subsampling=0)
    lines = ["<!--", "  What a hit shows instead of its sprites: blood, or sparks as a 3D model. And splashes in liquids.",
             "  Written by tools/enemies3d/blood.py; see the README there for how it works.", "-->", "<marathon>", "  <opengl>"]
    for hit in hits:
        lines += [f'    <model coll="{hit.collection}" type="dim3" file="models/blood.dim3" file1="models/blood-poses.dim3"',
                  f'           lit="true" scale="{hit.size:g}" side="0" force_sprite_depth="true">  <!-- of {hit.who} -->']
        lines += [f'      <seq_map seq="{q}" model_seq="0"/>' for q in hit.sprites]
        if hit.sparks:
            lines.append(f'      <sparks model_seq="0" kinds="{KINDS}" ticks="{GLINT}"/>')
        if hit.bleeds:
            few, many = RISE if hit in LIQUIDS else STRANDS
            lines.append(f'      <blood hit="{few}" kill="{many}"' + ('' if hit.stays else ' stays="false"') + '/>')
        lines += [f'      <skin clut="{i}" normal_image="models/{name(*skin)}.jpg" glow_image="models/blood-{skin[0] + "-" if skin[0] in DEEP else ""}surface.jpg"/>' for i, skin in enumerate(hit.skins)]
        lines.append("    </model>")
    lines += ["  </opengl>", "</marathon>"]
    with open(os.path.join(plugin, "blood.mml"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--look")
    options = options.parse_args()
    mesh = Mesh(parts())
    mesh.uv = np.asarray(mesh.uv) * SHEET
    print(len(mesh.t), "triangles", len(mesh.v), "vertices")
    value, material, _ = bake(mesh, 256, lambda p, n, m, ao, edge, height=False: surface(p, n, m))
    write(kit.PLUGIN, LATER + LIQUIDS, mesh, value, material)
    write(kit.PLUGIN_1, FIRST, mesh, value, material)
    if options.look:
        from rig import draw
        skin = sheet("red", "aqua", value, material)
        pictures = [draw(mesh, RIG, poses[f], skin, 20, height=280, width=280, scale=.5, up=0) for poses in sequences()[:2] for f in (0, 1, 2, 4, 6, 8)]
        page = Image.new("RGB", (6 * 280, 2 * 280 + 256))
        for i, picture in enumerate(pictures):
            page.paste(picture, (i % 6 * 280, i // 6 * 280))
        page.paste(skin, (0, 560))
        page.save(options.look)
