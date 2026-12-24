"""The smoke that rockets trail and that a dying hummer falls in (Shapes collection 4)."""
import numpy as np

import kit
from kit import A, Creature, Material, noise, rest, smooth
from rig import Part, Skeleton, unit
from sdf import ellipsoid, union

SMOKE, FIRE = range(2)
RIG = Skeleton({name: (None, (0, 0, 0)) for name in ("Puff", "PuffTurn", "Fire", "FireTurn")})


def billow(size, lumps, seed):
    r = np.random.RandomState(seed)
    out = [ellipsoid((size * .72,) * 3)]
    out += [ellipsoid((size * r.uniform(.4, .55),) * 3, unit(r.normal(size=3)) * size * .5) for _ in range(lumps)]
    return union(*out, k=size * .2)


def halves(name):
    """Half on each of two bones, so that kit.swell() can size it."""
    return lambda p: ([name] * len(p), [name + "Turn"] * len(p), np.full(len(p), .5))


def parts():
    return [
        Part(billow(290, 9, 3), SMOKE, halves("Puff"), voxel=14, keep=.3),
        Part(billow(150, 6, 5), FIRE, halves("Fire"), voxel=9, keep=.3),
    ]


def trail():
    """A lick of fire that turns to smoke at once. One pose for each of the 8 ticks."""
    out = []
    for t in range(9):
        w = rest(RIG)
        kit.swell(w, "Puff", "PuffTurn", A([0, 6 * t, 0], float), (0, 1, 0), .5 + .5 * smooth(0, 3, t))
        if t < 3:
            kit.swell(w, "Fire", "FireTurn", A([0, 0, 0], float), (0, 1, 0), 1 - .3 * t)
        else:
            kit.put_away(RIG, w, "Fire", "FireTurn")
        out.append(w)
    return out


def streaks(p, n, ao, edge):
    return .62 + .5 * (noise(p * .02, 6) - .5)


MATERIALS = [
    Material(0, streaks, glow=1, gloss=kit.CLOUD),
    Material(1, kit.level(streaks, .5, .9), glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("smoke", "Smoke", 4, RIG, parts, {2: ("trail of a rocket", trail())}, MATERIALS, size=256,
             stays="The rockets (0, 3), their explosion (1) and the grenade's trail (4) stay sprites.").main()
