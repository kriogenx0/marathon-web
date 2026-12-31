"""What the first game's juggernaut launches, and the bits that fly where a shot hits its armor (its Shapes collection 21).

The missile is 27 pixels long, and a pixel is 14 units. Its middle is at its tail, as in the sprites."""
import numpy as np

import kit
from juggernaut1 import BLUE, GREY
from kit import A, Creature, Material, noise, rest, smooth
from rig import Part, Skeleton, turn, unit
from sdf import box, cone, ellipsoid, place, torus, union

SKIN, DARK, FIRE, BIT = range(4)

R = np.random.RandomState(6)
BITS = {f"B{i:02}": (unit(R.normal(size=3)), R.uniform(.5, 1.0), R.uniform(1.1, 2.2)) for i in range(16)}  # way, speed, size
RIG = Skeleton({name: (None, (0, 0, z)) for name, z in (("Body", 0), ("Fire", -4), ("Fire2", -4))} | {name: (None, (0, 0, 0)) for name in BITS})


def rod(a, b, ra, rb):
    return cone((0, 0, a), (0, 0, b), ra, rb)


def body():
    """A fat warhead that narrows to a waist, and a thicker engine behind."""
    warhead = union(ellipsoid((47, 47, 96), (0, 0, 280)), rod(290, 180, 44, 27), k=14)
    ribs = [torus(43, 5, (0, 0, z)) for z in (236, 256)]
    return union(warhead, *ribs, k=5)


def engine():
    vents = [place(box((5, 22, 32), (0, 0, 0), 3), at=(np.sin(a) * 30, np.cos(a) * 30, 46), rz=-np.degrees(a)) for a in np.pi * (.25 + np.arange(4) / 2)]
    return union(rod(200, 70, 25, 25), rod(76, 8, 31, 35), torus(35, 8, (0, 0, 8)), *vents, k=5)


def parts():
    return [
        Part(body(), SKIN, "Body", voxel=3.6, keep=.3),
        Part(engine(), DARK, "Body", voxel=3.6, keep=.3),
        Part(ellipsoid((40, 40, 46), (0, 0, 0)), FIRE, kit.twins("Fire"), voxel=6, keep=.5, scene=False),
        *[Part(ellipsoid((size, size * .5, size * .8)), BIT, name, voxel=.5, keep=.3, scene=False) for name, (_, _, size) in BITS.items()],
    ]


def pose(spin=0.0, burn=1.0, bits=None):
    w = rest(RIG)
    kit.put_away(RIG, w, *RIG.names)
    if bits is None:
        w["Body"] = (turn(0, 0, spin), A([0, 0, 0.0]))
        kit.swell(w, "Fire", "Fire2", (0, 0, -10 - 14 * burn), (0, 0, -1), .72 + .3 * burn)
    else:
        for i, (name, (way, speed, _)) in enumerate(BITS.items()):
            w[name] = (turn(50 * bits + 40 * i, 70 * i, 30 * bits), way * speed * 15 * bits ** .7 + A([0, -.35 * bits ** 2, 0]))
    return w


def flying(ticks=10):
    """It rolls slowly, and its exhaust flickers. After a quarter turn it looks the same again."""
    return [pose(90 * t / ticks, .5 + .3 * np.sin(2 * np.pi * t / ticks) + .2 * np.sin(6 * np.pi * t / ticks + 1)) for t in range(ticks + 1)]


def skin(p, n, ao, edge):
    """Blue-gray in front, black at the tip and towards the waist."""
    light = smooth(-1, 1, .85 * n[:, 1] + .3 * np.abs(n[:, 0]))
    v = .12 + .75 * light + .12 * (noise(p * .05, 4) - .5) + .3 * np.clip(edge - .55, 0, 1)
    tip = smooth(338, 352, p[:, 2])
    return np.clip(v, 0, 1) * (.14 + .70 * smooth(215, 285, p[:, 2])) * (.2 + .8 * ao) * (1 - .8 * tip)


MATERIALS = [
    Material([BLUE], skin, gloss=.5, relief=.2, grain=.3),
    Material([GREY], kit.level(kit.horn, .02, .5), gloss=.5, relief=.2, grain=.3),
    Material([[(150, 0, 0), (255, 70, 0), (255, 150, 0), (255, 220, 60)]], lambda p, *a: .5 + .9 * (noise(p * .05, 6) - .5), glow=1, gloss=kit.CLOUD),
    Material([GREY], kit.level(kit.bright, .5, .95), gloss=.4, relief=0, grain=0),
]

if __name__ == "__main__":
    Creature("missile", "The first game's juggernaut's missile", 21, RIG, parts, {3: ("bits off its armor", [pose(bits=t) for t in range(1, 8)]), 4: ("missile", flying())}, MATERIALS, first=True,
             size=512, stays="The juggernaut itself (0 to 2, 5 and 6) is juggernaut.mml.").main()
