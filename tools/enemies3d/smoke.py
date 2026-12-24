"""The smoke that rockets and grenades trail and that a dying hummer falls in (Shapes collection 4)."""
import numpy as np

import kit
from kit import A, Creature, Material, noise, rest, smooth
from rig import Part, Skeleton, unit
from sdf import ellipsoid, union

SMOKE, FIRE, POP, CLOUDY = range(4)
RIG = Skeleton({name: (None, (0, 0, 0)) for name in ("Puff", "Puff2", "Fire", "Fire2", "Pop", "Pop2", "Spark", "Spark2", "Big", "Big2", "Small", "Small2")})


def billow(size, lumps, seed):
    r = np.random.RandomState(seed)
    out = [ellipsoid((size * .72,) * 3)]
    out += [ellipsoid((size * r.uniform(.4, .55),) * 3, unit(r.normal(size=3)) * size * .5) for _ in range(lumps)]
    return union(*out, k=size * .2)


def halves(name):
    """Half on each of two bones, so that kit.swell() can size it."""
    return lambda p: ([name] * len(p), [name + "2"] * len(p), np.full(len(p), .5))


def parts():
    return [
        Part(billow(290, 9, 3), SMOKE, halves("Puff"), voxel=14, keep=.3),
        Part(billow(150, 6, 5), FIRE, halves("Fire"), voxel=9, keep=.3),
        Part(billow(320, 7, 8), POP, halves("Pop"), voxel=14, keep=.3),
        Part(billow(240, 6, 9), POP, halves("Spark"), voxel=10, keep=.3),
        Part(billow(500, 11, 12), CLOUDY, halves("Big"), voxel=22, keep=.3),
        Part(billow(330, 8, 15), CLOUDY, halves("Small"), voxel=16, keep=.3),
    ]


def nothing():
    w = rest(RIG)
    kit.put_away(RIG, w, *RIG.names)
    return w


LINGER = 48  # ticks


def left_behind():
    """A dying hummer pops here and there; each time, smoke wells up from the spot,
    leans and thins out. The facing is random, so every one is elsewhere. The engine
    lets the whole grow from .3 to 1 (Scale in RenderPlaceObjs.cpp), so what should
    stay the same size and place is undone here."""
    out = []
    for t in np.linspace(0, LINGER, 25):
        w, grown = nothing(), 1 - .7 * (1 - t / LINGER) ** 2
        for name, at, begin in (("Pop", (75, 200, 80), 0), ("Spark", (-95, 110, -40), 4)):
            size = smooth(begin - 2, begin + 2.5, t) * smooth(begin + 11, begin + 5, t)
            if size > .05:
                kit.swell(w, name, name + "2", A(at, float) / grown, (0, 1, 0), size * .55 / grown)
        for name, at, begin, lean, up in (("Big", (40, 190, 50), 8, (120, 60), 330), ("Small", (-70, 130, -40), 12, (-150, -90), 210)):
            age = max(t - begin, 0) / (LINGER - begin)
            if age > 0:
                kit.swell(w, name, name + "2", (A(at, float) + A([lean[0], 0, lean[1]], float) * age + [0, up * age ** .8, 0]) / grown,
                          (0, 1, 0), smooth(-3, 7, t - begin))
        out.append(w)
    return out


def trail(ticks=8, size=1.0):
    """A lick of fire that turns to smoke at once. One pose for each tick."""
    out = []
    for t in range(ticks + 1):
        w = nothing()
        kit.swell(w, "Puff", "Puff2", A([0, 6 * t, 0], float), (0, 1, 0), size * (.5 + .5 * smooth(0, 3, t)))
        if t < 3:
            kit.swell(w, "Fire", "Fire2", A([0, 0, 0], float), (0, 1, 0), size * (1 - .3 * t))
        out.append(w)
    return out


def streaks(p, n, ao, edge):
    return .62 + .5 * (noise(p * .02, 6) - .5)


MATERIALS = [
    Material(0, streaks, glow=1, gloss=kit.CLOUD),
    Material(1, kit.level(streaks, .5, .9), glow=1, gloss=kit.CLOUD),
    Material([[(0, 0, 0), (0, 96, 8), (60, 255, 60)]], kit.level(streaks, .6, 1), glow=1, gloss=kit.CLOUD),
    Material([[(0, 0, 0), (62, 64, 62), (150, 154, 150)]], streaks, glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("smoke", "Smoke", 4, RIG, parts, {2: ("trail of a rocket", trail()), 4: ("trail of a grenade", trail(6, .45))}, MATERIALS, size=512, linger=(LINGER, left_behind()),
             stays="The rockets (0, 3) and their explosion (1) stay sprites.").main()
