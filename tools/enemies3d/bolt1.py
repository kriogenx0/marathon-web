"""What the first game's compiler shoots, the light it trails and its burst (its Shapes collection 16).

The sprites are stars of needles, twice as tall as wide. A pixel is 5 units."""
import numpy as np

import kit
from compiler1 import GREEN, YELLOW
from kit import A, Creature, Material, noise, rest, smooth
from rig import Part, Skeleton, turn, unit
from sdf import cone, ellipsoid

CORE, HAZE, NEEDLE, FAINT, LONG = range(5)

# It turns about its long needles. A quarter turn looks the same again, so its sequence can go round.
R = np.random.RandomState(4)
FIRST = [(18, 52, 92, NEEDLE), (52, 38, 88, FAINT), (74, 20, 74, NEEDLE), (8, 12, 96, NEEDLE), (38, 4, 78, FAINT), (63, -8, 82, FAINT), (25, -20, 86, NEEDLE), (80, -34, 74, FAINT), (45, -48, 84, NEEDLE), (12, -62, 80, FAINT), (60, 66, 98, FAINT)]
NEEDLES = {"Up": (A([0, 1.0, 0]), 150, LONG), "Down": (A([0, -1.0, 0]), 122, LONG)}
for i, (round_, up, long_, m) in enumerate(FIRST):
    for q in range(4):
        a, b = np.radians(round_ + 90 * q), np.radians(up)
        NEEDLES[f"N{i:02}{q}"] = (A([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)]), long_, m)
SPARKS = {f"S{i:02}": unit(R.normal(size=3) * (1, 1, 1)) for i in range(16)}  # what is left of the burst
RIG = Skeleton({name: (None, (0, 0, 0)) for name in ("Core", "Core2", "Haze", "Haze2", *NEEDLES, *SPARKS)})


def parts():
    return [
        Part(ellipsoid((24, 36, 24)), CORE, kit.twins("Core"), voxel=4, keep=.4, scene=False),
        Part(ellipsoid((44, 66, 44)), HAZE, kit.twins("Haze"), voxel=7, keep=.4, scene=False),
        *[Part(cone(way * 8, way * long_, 5.4 if long_ > 100 else 3.8, .8), m, name, voxel=2, keep=.16) for name, (way, long_, m) in NEEDLES.items()],
        *[Part(cone(way * 78, way * 114, 1.2, 3), NEEDLE if i % 2 else FAINT, name, voxel=1.8, keep=.3) for i, (name, way) in enumerate(SPARKS.items())],
    ]


def pose(spin=0.0, core=0.0, haze=0.0, out=None, away=None, sparks=None):
    """out: how far the needles reach, by name. away: how far they have flown off instead. sparks: the same for what is left."""
    w = rest(RIG)
    kit.put_away(RIG, w, *RIG.names)
    r = turn(0, spin)
    for name, size in (("Core", core), ("Haze", haze)):
        if size > .02:
            kit.swell(w, name, name + "2", (0, 0, 0), (0, 1, 0), size)
    for name, (way, long_, _) in NEEDLES.items():
        reach = out(name) if out else 1
        if out and reach > .05:
            w[name] = (r, r @ way * -long_ * (1 - reach))
        elif away is not None:
            w[name] = (r, r @ way * away)
    if sparks is not None:
        for name, way in SPARKS.items():
            w[name] = (np.eye(3), way * sparks)
    return w


def flying():
    """The needles flicker, each ring of them in its own time."""
    def reach(t):
        return lambda name: (.95 if name[0] in 'UD' else .88) + (.05 if name[0] in 'UD' else .12) * np.cos(2 * np.pi * t / 6 + (0 if name[0] == "U" else 2 if name[0] == "D" else int(name[1:3]) * 2.1))
    return [pose(turned, .9, .95, reach(t)) for t, turned in enumerate(np.linspace(0, 90, 13))]


def trailing():
    return [pose(9 * t, .8 * smooth(6.5, 1, t), .8 * smooth(6.5, 0, t), (lambda name, s=.62 * (1 - t / 5): s) if t < 5 else None) for t in range(7)]


def bursting():
    """The needles fly apart from the middle; sparks fly on."""
    return [pose(4 * t, .95 * smooth(3, 0, t), .95 * smooth(7, 0, t), away=22 + 11 * t if t < 6 else None, sparks=9 * (t - 5) if t > 4 else None) for t in range(13)]


def needle(low, high):
    """Brightest near the middle."""
    def f(p, n, ao, edge):
        return np.clip(high - (high - low) * smooth(15, 120, np.linalg.norm(p, axis=1)) + .15 * (noise(p * .06, 4) - .5), 0, 1)
    return f


MATERIALS = [
    Material([GREEN, YELLOW], kit.level(kit.bright, .62, .74), glow=1, gloss=kit.GLASS, relief=0),
    Material([GREEN, YELLOW], kit.level(kit.bright, .02, .22), glow=1, gloss=kit.GLASS, relief=0),
    Material([GREEN, YELLOW], needle(.26, .70), glow=1, gloss=.3, relief=0),
    Material([GREEN, YELLOW], needle(.05, .34), glow=1, gloss=.3, relief=0),
    Material([GREEN, YELLOW], needle(.52, .78), glow=1, gloss=.3, relief=0),
]

if __name__ == "__main__":
    Creature("bolt", "The first game's compiler bolt", 16, RIG, parts, {4: ("bolt", flying()), 5: ("its trail", trailing()), 6: ("its burst", bursting())}, MATERIALS, first=True,
             size=512, stays="The compiler itself (0 to 3 and 7) is compiler.mml.").main()
