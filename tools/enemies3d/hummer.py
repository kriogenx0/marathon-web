"""The S'pht'Kr's flying drone, or hummer, modelled after its sprites (Shapes collection 15)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, loft_y, rest, sides
from rig import Part, Skeleton, noise, turn
from sdf import both, box, cone, cut, cyl, ellipsoid, place, torus, union

BONE, BLUE, EYE, JET, DARK, BOLT, GUTS = range(7)

# ---- bones ----

GUN_AT = A([0, 22, 150.0])
MUZZLE = Burst("Flash", 14, GUN_AT, fold=(0, 0, 1), forward=-.5)
RIG = Skeleton({"Body": (None, (0, 200, -60)), "Head": ("Body", (0, 300, -20)), "Wing": ("Body", (0, 330, -120)), "Jet": ("Body", (0, 118, -90)),
                "Jaw": ("Body", (0, -30, -110)), "Aerial": ("Wing", (0, 415, -40)), "Guts": (None, (0, 0, 0)), "Cloud": (None, (0, 200, 0))}
               | MUZZLE.bones("Body"))

# ---- shapes ----


def head():
    dome = union(ellipsoid((74, 118, 158), (0, 300, 52)), ellipsoid((56, 80, 70), (0, 262, 150)), k=40)
    beak = ellipsoid((50, 60, 70), (0, 186, 128))
    seam = both(lambda p: np.abs(p[:, 1] - 214 + .25 * (p[:, 2] - 100)) - 4, lambda p: 60 - p[:, 2])
    sockets = [ellipsoid((21, 21, 20), at) for at in EYES]
    return cut(union(dome, beak, k=24), seam, *sockets, k=5)


EYES = [(0, 304, 216), (-29, 256, 212), (29, 256, 212)]


def eyes():
    return union(*[ellipsoid((18.5, 18.5, 18), at) for at in EYES])


def straps():
    """The collar that runs from the shoulders down around the head."""
    return union(*[chain([(x * .82, 398, -70), (x, 330, 0), (x * 1.02, 230, 60), (x * .92, 140, 104), (x * .5, 76, 130)], [22, 26, 26, 26, 20], 14) for x in (-82, 82)],
                 ellipsoid((60, 60, 60), (0, 330, -90)), k=16)


def trunk():
    hull = loft_y([(-54, 40, 70, -40), (-10, 72, 120, -30), (60, 80, 126, -10), (130, 82, 112, 10), (220, 80, 90, -20), (300, 74, 60, -60)])
    vents = [box((30, 62, 56), (x, 26, -34), r=6) for x in (-92, 92)]
    tail = place(box((82, 34, 40), r=16), at=(0, 22, -158))
    throat = ellipsoid((30, 52, 80), (0, 20, 130))
    return cut(union(hull, tail, k=22), *vents, throat, k=8)


def grille():
    bars = [cone((x, y, -84), (x, y, 14), 7, 7) for x in (-72, 72) for y in range(-24, 86, 16)]
    return union(*bars, *[box((8, 58, 52), (x, 26, -34), r=3) for x in (-62, 62)], k=2)


def crossbar():
    bar = union(place(box((112, 66, 54), r=26), at=(0, 334, -124)), ellipsoid((60, 70, 40), (0, 334, -170)), k=20)
    cups = [cyl(82, -8, 8, r=5) for _ in (0, 1)]
    ends = [place(c, at=(x, 334, -120), ry=90) for c, x in zip(cups, (-114, 114))]
    nub = cone((0, 360, -190), (0, 372, -216), 24, 14)
    chevron = [cone((s * 96, 330, -186), (0, 262, -200), 10, 10) for s in (-1, 1)]
    return union(bar, *ends, nub, *chevron, k=10)


def orb():
    return both(ellipsoid((92, 92, 92), (112, 334, -120)), lambda p: 116 - p[:, 0])


def strut():
    return union(cone((78, 120, 20), (122, 118, -90), 26, 24), ellipsoid((28, 28, 32), (118, 122, -60)), k=10)


def casing():
    outer = both(ellipsoid((156, 58, 400), (0, 118, -130)), lambda p: np.abs(p[:, 2] + 148) - 66)
    return cut(outer, both(ellipsoid((140, 44, 400), (0, 118, -130)), lambda p: p[:, 2] + 196), k=3)


def jet():
    return both(ellipsoid((141, 45, 400), (0, 118, -130)), lambda p: np.abs(p[:, 2] + 200) - 7 - 3 * noise(p * .09, 4))


def jaw():
    line = [(0, -44, -130), (0, -58, -40), (0, -36, 60), (0, 24, 128), (0, 92, 160)]
    keel = chain(line, [28, 34, 34, 30, 14], 16)
    return cut(keel, ellipsoid((20, 26, 60), (0, 26, 100)), k=8)


def barrel():
    return union(ellipsoid((13, 13, 26), GUN_AT + [0, 0, -14]), ellipsoid((10, 10, 14), GUN_AT + [0, 22, -30]), k=3)


def aerial():
    beads = [ellipsoid((5, 5, 5), A([0, 415, -40]) + A([0, 76, -205]) * t) for t in np.linspace(.1, 1, 12)]
    return union(cone((0, 410, -30), (0, 491, -245), 3, 2.4), *beads)


def guts():
    r = np.random.RandomState(4)
    out = [ellipsoid((110, 84, 96), (0, 70, 0))]
    for i in range(16):
        a = r.uniform(0, 6.28)
        d = A([np.cos(a), 0, np.sin(a)])
        out.append(chain([d * 30 + [0, r.uniform(60, 110), 0], d * 80 + [0, r.uniform(40, 110), 0], d * r.uniform(110, 170) + [0, 8, 0]], [16, 13, 6], 5))
    return union(*out, k=7)


def shards():
    r = np.random.RandomState(9)
    out = []
    for i in range(9):
        a = i * .72
        plate = cut(ellipsoid((r.uniform(40, 80), 26, r.uniform(30, 60))), ellipsoid((90, 26, 80), (0, -14, 0)), k=2)
        out.append(place(plate, at=(np.cos(a) * r.uniform(70, 170), r.uniform(20, 70), np.sin(a) * r.uniform(70, 170)), rx=r.uniform(-60, 60), ry=r.uniform(0, 180), rz=r.uniform(-60, 60)))
    return union(*out)


def cloud():
    r = np.random.RandomState(2)
    burst = kit.splash(1.35)
    puffs = [ellipsoid(r.uniform(60, 125, 3), r.uniform(-125, 125, 3)) for _ in range(9)]
    return lambda p, f=union(burst, *puffs, k=30): f(p - A([0, 200, 0], np.float32))


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        Part(head(), BONE, "Head", voxel=4.6, keep=.22),
        Part(eyes(), EYE, "Head", voxel=3, keep=.24),
        Part(straps(), BONE, "Body", voxel=5, keep=.24),
        Part(trunk(), BONE, "Body", voxel=5, keep=.24),
        Part(grille(), DARK, "Body", voxel=4, keep=.2),
        Part(crossbar(), BONE, "Wing", voxel=5, keep=.24),
        *two(orb(), BLUE, "Wing", voxel=5, keep=.24),
        *two(strut(), BONE, "Jet", voxel=5, keep=.3),
        Part(casing(), BLUE, "Jet", voxel=5, keep=.24),
        Part(jet(), JET, "Jet", voxel=4.4, keep=.2),
        Part(jaw(), BONE, "Jaw", voxel=4.4, keep=.24),
        Part(barrel(), JET, "Body", voxel=3, keep=.3),
        Part(aerial(), DARK, "Aerial", voxel=2.4, keep=.2),
        *MUZZLE.parts(BOLT, 90, 16, voxel=3.4, keep=.25),
        Part(guts(), GUTS, "Guts", voxel=5, keep=.2, scene=False),
        Part(shards(), BONE, "Guts", voxel=5, keep=.2, scene=False),
        Part(cloud(), BOLT, "Cloud", voxel=8, keep=.2, scene=False),
    ]


# ---- poses ----

def pose(gape=0.0, flash=0.0, cloud=None, guts=False, **moves):
    w = rest(RIG, Jaw=turn(gape), **moves)
    MUZZLE.place(RIG, w, flash, 0)
    if cloud is None:
        kit.put_away(RIG, w, "Cloud")
    else:
        w["Cloud"] = (turn(*cloud), RIG.joint["Cloud"])
    if not guts:
        kit.put_away(RIG, w, "Guts")
    return w


def wreck(yaw=0.0):
    """The wings and the jet lie around what was inside."""
    q = turn(yaw=yaw)
    w = pose(guts=True)
    kit.put_away(RIG, w, "Body")
    for name, r, at in (("Wing", turn(-20, 24, 16), (-20, 104, -60)), ("Jet", turn(50, 40, 20), (60, 70, 130))):
        kit.drop(RIG, w, name, q @ r, q @ A(at, float))
    kit.put_away(RIG, w, "Aerial", "Head")
    w["Guts"] = (q, A([0, 0, 0], float))
    return w


def sequences():
    tilt = lambda a, b, **kw: pose(Body=turn(a, 0, b), Head=turn(14, 10, -8), Jet=turn(-16, 14, 0), Aerial=turn(-30, 40), **kw)
    return {0: ("moving", [pose()]), 1: ("firing", [pose(30), pose(32), pose(32), pose(36, 1.0, Body=turn(-4))]),
            2: ("dying", [tilt(8, 16), tilt(14, 30, gape=16)]), 3: ("exploding", [tilt(18, 40, cloud=(0, 0)), tilt(24, 50, gape=30, cloud=(50, 90)), tilt(30, 64, gape=40, cloud=(20, 200))]),
            4: ("dead", [wreck(0), wreck(70), wreck(160), wreck(250)])}


MATERIALS = [
    Material(1, kit.level(kit.lacquer, .04, 1.05), gloss=lambda v: .3 + .3 * v),
    Material(2, kit.level(kit.lacquer, .05, .95), gloss=.9),
    Material(3, kit.eye, glow=.6, gloss=.9),
    Material(4, lambda p, n, ao, edge: .45 + .7 * noise(p * .12, 2) * ao, glow=.9, gloss=.2),
    Material(2, kit.level(kit.metal, 0, .45), gloss=.4),
    Material(4, kit.level(kit.bright, 0, .8), glow=1.0, gloss=.1),
    Material(5, kit.level(kit.wet, 0, .8), gloss=.6),
]

if __name__ == "__main__":
    Creature("hummer", "The flying drone", 15, RIG, parts, sequences(), MATERIALS, stays="Its bolt (5), the bolt's burst (6) and the sparks (7) stay sprites.", detail=1.2).main()
