"""Blood, in both plugins: what flies from a hit, what bursts out of whoever dies, and what stays on the floor.
And the sparks that fly from a hit on armour.

    blood.py [--look PICTURE]

One mesh for all, in the colours of each kind of creature. It takes the place of
the sprites of blood that a hit shows; the engine picks one of several ways for it
to fly each time (spill_blood in GameWorld/ephemera.cpp).

Blood leaves a wound in thin streams, against the way the shot flew. The drops of a
stream hang between three bones, its head, middle and tail. The head is fastest, so
they are drawn apart: what starts as a strand or a web ends as drops that fall.
"""
import argparse
import os

import numpy as np
from PIL import Image

import kit
from kit import A, bead, closed, joined, noise, smooth
from rig import Mesh, Part, Skeleton, aim, bake, colour, turn, unit, write_dim3
from sdf import cone, ellipsoid, place, union

STREAMS, KINDS, STAINS = 22, 4, 4
DROP, POOL, CORE, SPARK, FLASH = range(5)
HIT, KILL, GLINT = 21, 33, 14  # ticks
SPARKS = 16
SPREAD = 640  # how far from the middle the streams lie at rest, so that the engine's numbers reach as far as they fly


def around(i, n, turned=0.0):
    z = (i + .5) / n * 2 - 1
    return A([np.cos(i * 2.4 + turned) * np.sqrt(1 - z * z), z, np.sin(i * 2.4 + turned) * np.sqrt(1 - z * z)])


HOME = [around(i, STREAMS) * SPREAD for i in range(STREAMS)]
BONES = {f"{end}{i}": (None, tuple(HOME[i])) for i in range(STREAMS) for end in ("Head", "Mid", "Tail")}
AFAR = [around(i, SPARKS, 1.1) * SPREAD * .8 for i in range(SPARKS)]
BONES |= {f"{end}{i}": (None, tuple(AFAR[i])) for i in range(SPARKS) for end in ("Lead", "Last")}
BONES |= {n: (None, (0, 800, 0)) for n in ("Core", "Core2")} | {n: (None, (0, -800, 0)) for n in ("Flash", "Flash2")} | {f"Stain{i}": (None, (0, 0, 0)) for i in range(STAINS)}
RIG = Skeleton(BONES)


fan = lambda i: i % 5 in (1, 3)


# ---- shapes ----

def stream(i):
    """The drops of a stream. A strand: in a row from its head past its middle to its tail, with threads
    between them. A fan: all over the three lines between those, so that it opens into a torn web."""
    r = np.random.RandomState(300 + i)
    size = r.lognormal(0, .28)
    ends = (f"Head{i}", f"Mid{i}", f"Tail{i}")
    pieces, one, two, shares = [], [], [], []

    def add(fat, long, pair, share, loose):
        v, n, t = bead(r, fat, long)
        pieces.append((v + HOME[i] + A([r.normal(), 0, r.normal()]) * loose, n, t))
        one.extend([ends[pair[0]]] * len(v))
        two.extend([ends[pair[1]]] * len(v))
        shares.append(np.full(len(v), share))
    if fan(i):
        for k in range(17):
            fat = size * (r.uniform(5, 8.5) if k < 4 else r.uniform(1.6, 4.4))
            add(fat, fat * r.uniform(1.2, 2.2), ((0, 1), (1, 2), (0, 2))[k % 3], r.uniform(), 5)
    else:
        for k in range(13):
            u = np.clip((k + r.uniform(-.4, .4)) / 12, 0, 1) * 2
            fat = size * r.uniform(2.2, 4.6) * (1 - .22 * u) * (2 if k in (1, 4, 8) else 1)
            add(fat, fat * r.uniform(1.5, 3), (0, 1) if u < 1 else (1, 2), u % 1, fat * .4)
        for k in range(6):
            u = (k + .5) / 3
            add(size * r.uniform(1.3, 2.1), r.uniform(18, 34), (0, 1) if u < 1 else (1, 2), u % 1, 1)
    shares = np.concatenate(shares)
    return Part(joined(pieces), DROP, lambda p: (one, two, shares), scene=False)


def spark(i):
    """A thin streak between its two ends: they draw it out, and let it shrink to a point."""
    r = np.random.RandomState(500 + i)
    fat = r.uniform(3.2, 6)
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


def blotch(r, at, size, way=None, stretch=1.0, spikes=0, high=5.0):
    """Blood that lies on the floor: round, or drawn out the way it came down, with a torn edge."""
    n = 8 if size < 11 else 12 if size < 26 else 44 if size > 46 else 22
    a = np.arange(n) * 2 * np.pi / n
    edge = 1 + sum(r.uniform(.03, .13) * np.cos(k * a + r.uniform(0, 6.3)) for k in (2, 3, 4, 5))
    for _ in range(spikes):
        k, out = r.randint(n), r.uniform(.25, .7)
        edge[k] += out
        edge[k - 1] += out * .3
    along = unit(way) if way is not None else A([1, 0, 0])
    across = A([-along[2], 0, along[0]])
    x = np.cos(a) * edge * stretch
    x, z = x * size, np.sin(a) * edge * size
    rings = ((.74, high * .8), (1, -1.5)) if size < 26 else ((.5, high), (.88, high * .7), (1, -1.5))
    rows = [A(at) + along * x[:, None] * k + across * z[:, None] * k + [0, y, 0] for k, y in rings]
    v, n_, t = closed(rows, A(at) + [0, high, 0], A(at) + [0, -4, 0])
    return v[:-1], n_[:-1], t[:-n]  # nobody sees it from below


def stain(i):
    """Spatter around the body: a few large blotches, and drops that landed ever farther out, drawn out the way they flew."""
    r = np.random.RandomState(40 + i)
    out = []
    for _ in range(3):
        a, far = r.uniform(0, 6.3), r.uniform(20, 150)
        out.append(blotch(r, A([np.cos(a) * far, 0, np.sin(a) * far]), r.uniform(40, 88), spikes=7))
    lean = r.uniform(0, 6.3)  # most of it flew to one side
    for k in range(46):
        a = lean + r.normal() * 1.1 if k % 3 else r.uniform(0, 6.3)
        far = 90 + 390 * r.uniform() ** .8
        way = A([np.cos(a), 0, np.sin(a)])
        size = r.uniform(3.5, 11) * (2.2 if r.uniform() < .2 else 1)
        stretch = 1 + far / 480 * r.uniform(.3, 1.8)
        out.append(blotch(r, way * far, size, way, stretch, spikes=int(r.uniform() < .4), high=min(4.5, size * .4)))
        if size > 12:  # it burst where it landed
            for _ in range(3):
                off = unit(way + A([r.normal(), 0, r.normal()]) * .5)
                out.append(blotch(r, way * far + off * size * r.uniform(1.9, 3.2), size * r.uniform(.14, .3), off, 1.9, high=2.5))
    return Part(joined(out), POOL, f"Stain{i}", scene=False)


def parts():
    return [
        Part(place(ellipsoid((26, 24, 18)), at=(0, 800, 0)), CORE, kit.twins("Core"), voxel=5, keep=.3),
        *[stain(i) for i in range(STAINS)], *[stream(i) for i in range(STREAMS)], *[spark(i) for i in range(SPARKS)],
        Part(flash(), FLASH, kit.twins("Flash"), voxel=6, keep=.3, scene=False),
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


def flight(seed, ticks, count, speed, wide, wound, lasts):
    """count streams burst from a wound that is `wound` wide. The shot flew forwards (z), so most of them leave
    backwards and up, up to `wide` (0 to 1) to the sides, and a few behind it. lasts: seconds in which they leave."""
    r = np.random.RandomState(seed)
    streams = []
    for i in r.permutation(STREAMS)[:count]:
        away = -1 if r.uniform() < .78 else 1
        a, off = r.uniform(0, 2 * np.pi), np.sqrt(r.uniform()) * wide
        way = unit([np.cos(a) * off, np.sin(a) * off * .85 + .22, away * np.sqrt(max(1 - off * off, .02))])
        fast = speed * r.lognormal(0, .38)
        begin = lasts * r.uniform() ** 1.6
        loose = .42 if fan(i) else .09
        slower = r.uniform(.35, .75)
        streams.append((i, A([r.normal(), r.normal(), 0]) * wound * .4, way * fast,
                        unit(way + r.normal(size=3) * loose) * fast * (slower + r.uniform(.3, .6) * (1 - slower)),
                        unit(way + r.normal(size=3) * loose) * fast * slower, begin, begin + (.01 if fan(i) else r.uniform(.02, .07))))
    out = []
    steps = int(np.ceil(ticks / 1.5))
    for k in range(steps + 1):
        w, now = nothing(), (k * ticks / steps + .8) / 30
        for i, start, first, second, last, begin, end in streams:
            if now <= begin:
                continue
            head, going = flown(start, first, now - begin)
            tail = flown(start, last, now - end)[0] if now > end else start
            middle = (begin + end) / 2
            mid = flown(start, second, now - middle)[0] if now > middle else start
            along = head - tail
            r_ = aim([0, 1, 0], [0, 0, 1], along if np.linalg.norm(along) > 12 else going, [.3, .2, 1])
            w[f"Head{i}"], w[f"Mid{i}"], w[f"Tail{i}"] = (r_, head), (r_, mid), (r_, tail)
        size = smooth(.13, .02, now) * wound / 40
        if size > .08:
            kit.swell(w, "Core", "Core2", (0, 0, 0), (0, 0, 1), min(size, 1))
        out.append(w)
    return out


def lying(i):
    under = nothing()
    under[f"Stain{i}"] = (np.eye(3), A([0, -7.0, 0]))
    there = nothing()
    there[f"Stain{i}"] = (np.eye(3), A([0, 0, 0.0]))
    return [under, there, under]


def glint(seed):
    """A flash, and sparks that jump off it, most of them back to where the shot came from."""
    r = np.random.RandomState(seed)
    streaks = []
    for i in range(SPARKS):
        a, off = r.uniform(0, 2 * np.pi), np.sqrt(r.uniform())
        way = unit([np.cos(a) * off, np.sin(a) * off * .9 + .15, (-1 if r.uniform() < .8 else 1) * np.sqrt(max(1 - off * off, .03))])
        streaks.append((way, 1500 * r.lognormal(0, .45), r.uniform(.03, .06), r.uniform(.12, .42)))
    out = []
    for k in range(GLINT + 1):
        w, now = nothing(), (k + .7) / 30
        for i, (way, fast, long, dies) in enumerate(streaks):
            if now > dies:
                continue
            head, going = flown(A([0, 0, 0.0]), way * fast, now)
            tail = flown(A([0, 0, 0.0]), way * fast, max(now - long * (1 - now / dies) - .004, 0))[0]
            w[f"Lead{i}"] = w[f"Last{i}"] = (aim([0, 1, 0], [0, 0, 1], going, [.3, .2, 1]), None)
            w[f"Lead{i}"], w[f"Last{i}"] = (w[f"Lead{i}"][0], head), (w[f"Last{i}"][0], tail)
        size = (.6, 1, .8, .45, .2)[k] if k < 5 else 0
        if size:
            kit.swell(w, "Flash", "Flash2", (0, 0, -14), (np.sin(seed), np.cos(seed), .2), size)
        out.append(w)
    return out


def sequences():
    hits = [flight(10 + k, HIT, 12, 900, .85, 20, .03) for k in range(KINDS)]
    kills = [flight(50 + k, KILL, STREAMS, 1750, .95, 46, .10) for k in range(KINDS)]
    return hits + kills + [lying(i) for i in range(STAINS)] + [glint(80 + k) for k in range(KINDS)]


# ---- colours ----

def surface(p, n, material):
    if material == DROP:
        return .74 + .2 * (noise(p * .05, 5) - .5)
    if material == SPARK:
        return .55 + .4 * noise(p * .09, 4)
    if material == FLASH:
        return np.clip(1.25 - np.linalg.norm(p + [0, 800, 0], axis=1) / 80, 0, 1)
    if material == CORE:
        return .5 + .3 * (noise(p * .06, 6) - .5)
    return .5 + .26 * (noise(p * .02, 7) - .5) - .16 * smooth(120, 20, np.linalg.norm(p, axis=1))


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
    dies: what death brings, "burst" and "stain" or less."""

    def __init__(self, who, collection, sprites, size, colours=None, sparks=None, dies=("burst", "stain")):
        self.who, self.collection, self.sprites, self.size, self.dies = who, collection, sprites, size, dies if colours else ()
        self.sparks, self.skins = sparks, list(zip(colours or ["red"] * len(sparks), sparks or [None] * len(colours)))


LATER = [
    Hit("the juggernaut", 2, (3,), 1.6, sparks=["gold", "flame"]),
    Hit("the player", 4, (10,), 1, ["red"]),
    Hit("the hunter", 5, (8,), 1.2, ["green", "sky", "sea", "sky"], ["rose", "moss", "blue", "ash"]),
    Hit("the trooper", 8, (8,), 1, ["yellow"] * 3),
    Hit("the fighter", 9, (8,), 1, ["yellow"] * 5),
    Hit("the defender", 10, (7,), 1, sparks=["aqua", "aqua", "blue"]),
    Hit("the yeti", 11, (5,), 1.25, ["red", "green", "red"]),
    Hit("the crew", 12, (7, 12), 1, ["red", "red", "red", "yellow", "grey"]),  # the fourth are the assimilated
    Hit("the crew in vacuum suits", 13, (7, 12), 1, ["red", "red", "red", "yellow"], ["rose", "rose", "rust", "rose"], ("burst",)),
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
    Hit("the wasp", 27, (6,), .85, ["violet"] * 3),
    Hit("the cyborg leader", 29, (4,), 1.2, ["yellow"]),
]
GLINTS = 2 * KINDS + STAINS  # the first sequence of sparks
STAY = 40 * 30  # ticks that stains stay


def write(plugin, hits, mesh, value, material):
    models = os.path.join(plugin, "models")
    write_dim3(os.path.join(models, "blood.dim3"), os.path.join(models, "blood-poses.dim3"), mesh, RIG, sequences())
    name = lambda blood, sparks: f"blood-{blood}" + (f"-{sparks}" if sparks else "")
    for blood, sparks in sorted({skin for hit in hits for skin in hit.skins}, key=str):
        light = SPARKS_OF[sparks or "ash"]
        colour(value, material, [kit.BLOOD[blood]] * 3 + [light] * 2).save(os.path.join(models, name(blood, sparks) + ".jpg"), quality=86)
    # Red: what shines in the dark. Green: gloss. Blue: how high the surface stands.
    shines = material >= SPARK
    look = np.stack([np.where(shines, 235, 0), np.where(shines, 0, 224), np.full(value.shape, 128)], -1).astype(np.uint8)
    Image.fromarray(look).save(os.path.join(models, "blood-surface.jpg"), quality=88, subsampling=0)
    lines = ["<!--", "  Blood and sparks as a 3D model, in place of the sprites that a hit shows.",
             "  Written by tools/enemies3d/blood.py; see the README there for how it works.", "-->", "<marathon>", "  <opengl>"]
    for hit in hits:
        lines += [f'    <model coll="{hit.collection}" type="dim3" file="models/blood.dim3" file1="models/blood-poses.dim3"',
                  f'           lit="true" scale="{hit.size:g}" side="0" force_sprite_depth="true" skin_span="{mesh.span():.0f}">  <!-- of {hit.who} -->']
        first = GLINTS if hit.sparks else 0
        lines += [f'      <seq_map seq="{q}" model_seq="{first}"/>' for q in hit.sprites]
        lines.append(f'      <splash model_seq="{first}" kinds="{KINDS}" ticks="{GLINT if hit.sparks else HIT}"/>')
        if "burst" in hit.dies:
            lines.append(f'      <burst model_seq="{KINDS}" kinds="{KINDS}" ticks="{KILL}"/>')
        if "stain" in hit.dies:
            lines.append(f'      <stain model_seq="{2 * KINDS}" kinds="{STAINS}" ticks="{STAY}"/>')
        lines += [f'      <skin clut="{i}" normal_image="models/{name(*skin)}.jpg" glow_image="models/blood-surface.jpg"/>' for i, skin in enumerate(hit.skins)]
        lines.append("    </model>")
    lines += ["  </opengl>", "</marathon>"]
    with open(os.path.join(plugin, "blood.mml"), "w") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--look")
    options = options.parse_args()
    mesh = Mesh(parts())
    print(len(mesh.t), "triangles", len(mesh.v), "vertices")
    value, material, _ = bake(mesh, 512, lambda p, n, m, ao, edge, height=False: surface(p, n, m))
    write(kit.PLUGIN, LATER, mesh, value, material)
    write(kit.PLUGIN_1, FIRST, mesh, value, material)
    if options.look:
        from rig import draw
        skin = colour(value, material, [kit.BLOOD["red"]] * 3 + [SPARKS_OF["aqua"]] * 2)
        rows = []
        every = sequences()
        for q in (0, 1, KINDS, KINDS + 1):
            rows.append([(every[q][f], 0) for f in (0, 1, 2, 3, 5, 7, 10)])
        rows.append([(every[2 * KINDS + i][1], 0) for i in range(STAINS)] + [(every[KINDS][f], 90) for f in (1, 3, 6)])
        rows.append([(every[GLINTS + (f > 6)][f % 7], 20) for f in (0, 1, 2, 4, 6, 8, 10)])
        sheet = Image.new("RGB", (7 * 280, len(rows) * 280))
        mesh.parts = None
        for y, row in enumerate(rows):
            for x, (world, yaw) in enumerate(row):
                if y == 4 and x < STAINS:  # from above
                    world = {k: (turn(60) @ r, turn(60) @ np.asarray(at) if abs(at[0]) < 1e5 else at) for k, (r, at) in world.items()}
                picture = draw(mesh, RIG, world, skin, yaw, height=280, width=280, scale=.5 if y < 2 or y == 5 else .27, up=0)
                sheet.paste(picture, (x * 280, y * 280))
        sheet.save(options.look)
