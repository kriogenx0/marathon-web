"""What a compiler shoots, the light it trails and its burst (Shapes collection 16)."""
import numpy as np

import kit
from kit import A, Creature, Material, rest, smooth
from rig import Part, Skeleton, noise, turn, unit
from sdf import cone, ellipsoid

CORE, HAZE, CAGE, SPIKE, ARC = range(5)

# It flies along z and spins about it. A quarter turn looks the same again, so its
# sequence can go round.
LONG = [unit(A([x, y, z], float)) for x, y, z in ((1, 1, 0), (-1, 1, 0), (-1, -1, 0), (1, -1, 0), (0, 0, 1), (0, 0, -1))]
SHORT = [unit(A([x, y, z], float)) for x, y, z in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (1, 1, 1.4), (-1, 1, 1.4), (-1, -1, 1.4), (1, -1, 1.4), (1, 1, -1.4), (-1, 1, -1.4), (-1, -1, -1.4), (1, -1, -1.4))]
RAYS = [(f"L{i}", way) for i, way in enumerate(LONG)] + [(f"S{i}", way) for i, way in enumerate(SHORT)]
SHELLS = {"NetA": 62, "NetB": 112, "NetC": 160}  # how far the burst has spread
RIG = Skeleton({name: (None, (0, 0, 0)) for name in ("Core", "Core2", "Haze", "Haze2", "Dust", "Dust2", "Cage", *SHELLS, *(name for name, _ in RAYS))})


def net(radius, cells, thin, seed, ragged=.55):
    """A ball of light with holes in it: what is left between cells."""
    at = np.arange(cells) + .5
    up = 1 - 2 * at / cells
    round_ = np.pi * (1 + 5 ** .5) * at + seed
    middles = np.stack([np.cos(round_) * np.sqrt(1 - up ** 2), up, np.sin(round_) * np.sqrt(1 - up ** 2)], 1)
    middles += np.random.RandomState(seed).normal(size=middles.shape) * .1

    def f(p):
        r = np.linalg.norm(p, axis=1)
        q = p / np.maximum(r, 1)[:, None]
        bar = thin * (.45 + 1.1 * noise(q * 3.1, seed + 9))  # lightning: jagged, now thick, now thin
        q = q + ragged * np.stack([noise(q * 6.5, seed + i) - .5 for i in range(3)], 1)
        d = np.sort(np.linalg.norm(q[:, None] - middles[None], axis=2), axis=1)
        return np.hypot((d[:, 1] - d[:, 0]) * .5 * radius, r - radius) - bar
    f.bounds = (A([-radius - 3 * thin] * 3), A([radius + 3 * thin] * 3))
    return f


def cage():
    """Loops of light round the core."""
    return net(64, 22, 3.6, 1, ragged=.12)


def parts():
    return [
        Part(ellipsoid((50, 50, 50)), CORE, kit.twins("Core"), voxel=5, keep=.4, scene=False),
        Part(ellipsoid((88, 88, 88)), HAZE, kit.twins("Haze"), voxel=9, keep=.4, scene=False),
        Part(ellipsoid((26, 26, 26)), CORE, kit.twins("Dust"), voxel=4, keep=.4, scene=False),
        Part(cage(), CAGE, "Cage", voxel=3, keep=.3),
        *[Part(cone(way * 20, way * (165 if name[0] == "L" else 108), 6 if name[0] == "L" else 4.5, 1), SPIKE, name, voxel=2.4, keep=.2) for name, way in RAYS],
        Part(net(62, 16, 4, 3), ARC, "NetA", voxel=4, keep=.25),
        Part(net(112, 24, 5, 4), ARC, "NetB", voxel=3.6, keep=.12),
        Part(net(160, 30, 5, 5), ARC, "NetC", voxel=4, keep=.1),
    ]


def pose(spin=0.0, core=0.0, haze=0.0, dust=0.0, cage=False, rays=0.0, net=None, star=0):
    """rays: how far the long spikes are out, and the short ones when they are not.
    star: how far the short ones have been thrown out."""
    w = rest(RIG)
    kit.put_away(RIG, w, *RIG.names)
    r = turn(roll=spin)
    for name, size in (("Core", core), ("Haze", haze), ("Dust", dust)):
        if size > .02:
            kit.swell(w, name, name + "2", (0, 0, 0), (0, 1, 0), size)
    if cage:
        w["Cage"] = (r, A([0, 0, 0], float))
        for name, way in RAYS:
            out = rays if name[0] == "L" else 1 - .7 * rays
            w[name] = (r, r @ way * -(95 if name[0] == "L" else 50) * (1 - out))
    if star:
        for name, way in RAYS:
            w[name] = (r, r @ way * (star if name[0] == "S" else -60))
    if net:
        w[net] = (turn(0, spin, spin), A([0, 0, 0], float))
    return w


def flying():
    """The long spikes shoot out twice while it turns a quarter."""
    return [pose(90 * t / 12, core=.9, haze=.9, cage=True, rays=.5 + .5 * np.cos(2 * np.pi * t / 6)) for t in range(13)]


def trailing():
    return [pose(7 * t, core=.95 * smooth(7, 2, t), haze=.9 * smooth(9, 1, t), dust=smooth(1, 4, t) * smooth(9.5, 6, t), cage=t < 2, rays=0) for t in range(10)]


def bursting():
    """A net of lightning in three steps, each wider."""
    return [pose(4 * t, core=.95 * (t < 4), haze=.95 * (t < 9), dust=.95 * (4 <= t < 8), star=(1 + 5 * t) * (t < 9), net="NetA" if t < 2 else "NetB" if t < 5 else "NetC" if t < 12 else None) for t in range(13)]


def flicker(p, n, ao, edge):
    return .82 + .5 * (noise(p * .06, 4) - .5)


WHITE = [[(0, 0, 0), (120, 120, 110), (225, 225, 215), (255, 255, 250)]] * 4
MATERIALS = [
    Material(WHITE, kit.level(kit.bright, .95, 1), glow=1, gloss=kit.GLASS, relief=0),
    Material(5, kit.level(flicker, .06, .22), glow=1, gloss=kit.GLASS, relief=0),
    Material(5, kit.level(flicker, .55, 1), glow=1, gloss=.3, relief=0),
    Material(5, kit.level(flicker, .7, 1), glow=1, gloss=.3, relief=0),
    Material(WHITE, kit.level(flicker, .55, 1), glow=1, gloss=.3, relief=0),
]

if __name__ == "__main__":
    Creature("bolt", "The compiler's bolt", 16, RIG, parts, {4: ("bolt", flying()), 5: ("its trail", trailing()), 6: ("its burst", bursting())}, MATERIALS,
             size=512, stays="The compiler itself (0 to 3 and 7) is compiler.mml.").main()
