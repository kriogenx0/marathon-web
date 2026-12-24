"""The S'pht'Kr's flying drone, or hummer, modelled after its sprites (Shapes collection 15)."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

import kit
from kit import A, Creature, Glow, Material, chain, loft_y, rest, sides, smooth, tube
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, box, cone, cut, cyl, ellipsoid, place, union

BONE, BLUE, EYE, JET, DARK, BOLT, GUTS, CHIN, PLASMA, TIP = range(10)

# ---- bones ----

GUN_AT = A([0, 6, 122.0])
SHOT = Glow("Shot", GUN_AT + [0, -2, 32])
PUFFS, PUFF_AT = 9, (0, 200, 0)  # each has two bones, see kit.swell()
RIG = Skeleton({"Body": (None, (0, 200, -60)), "Head": ("Body", (0, 300, -20)), "Eyes": ("Head", (0, 268, 190)), "Wing": ("Body", (0, 330, -120)),
                "Jet": ("Body", (0, 118, -90)), "Fire": ("Jet", (0, 122, -200)), "Jaw": ("Body", (0, -58, -40)), "Aerial": ("Wing", (0, 425, -50)),
                "Guts": (None, (0, 0, 0))} | SHOT.bones() | {"ShotTurn": (None, SHOT.at)}
               | {f"{half}{i}": (None, PUFF_AT) for i in range(PUFFS) for half in ("Puff", "Turn")})

# ---- shapes ----

EYES = [(0, 302, 190), (-29, 251, 190), (29, 251, 190)]


# The head's outline: height, half width, half depth, middle.
EGG = A([(138, 6, 8, 120), (150, 32, 38, 117), (172, 54, 62, 110), (205, 69, 88, 101), (260, 76, 112, 91), (320, 65, 114, 78), (372, 48, 92, 58), (404, 31, 64, 40), (424, 15, 32, 25), (430, 4, 9, 18)], float)


def egg(grown=0.0):
    """The head: pointed on top, widest at the eyes, round below."""
    y = np.linspace(EGG[0, 0], EGG[-1, 0], 26)
    rows = [(at, x + grown, z + grown, mid) for at, (x, z, mid) in zip(y, PchipInterpolator(EGG[:, 0], EGG[:, 1:])(y))]
    return loft_y([(at + np.sign(i - 12) * (grown if i in (0, 25) else 0), *row) for i, (at, *row) in enumerate(rows)])


def head():
    """A chin with a hollow under the eyes, and three sockets."""
    return cut(egg(), ellipsoid((70, 50, 40), (0, 178, 222)), *[ellipsoid((19, 19, 18), at) for at in EYES], k=7)


def eyes(size=18):
    return union(*[ellipsoid((size, size, size), at) for at in EYES])


def body():
    """Trunk and collar in one: two broad straps run from the shoulders down
    around the head and meet in the chest."""
    trunk = loft_y([(392, 70, 40, -80), (320, 76, 62, -72), (230, 92, 92, -42), (170, 98, 118, -6), (110, 91, 116, 34), (50, 86, 112, 16), (-6, 73, 98, 0), (-34, 46, 80, -16), (-56, 20, 50, -30)])
    straps = [tube([(x * .84, 366, -72), (x * .98, 326, -26), (x, 250, 34), (x * .94, 180, 82), (x * .66, 124, 118), (x * .26, 84, 126)], [26, 30, 31, 32, 31, 24]) for x in (-80, 80)]
    tail = union(chain([(0, -44, -40), (0, -38, -100), (0, 0, -140)], [30, 32, 38], 12), place(box((90, 40, 38), r=32), at=(0, 26, -148)), k=20)
    # The arms that carry the engine grow out of the straps and flare into the sides.
    arms = [tube([(x * .74, 196, 74), (x * .92, 160, 40), (x * 1.05, 134, 0), (x * 1.09, 124, -44), (x * 1.1, 122, -100)], [32, 36, 34, 30, 28]) for x in (-106, 106)]
    shell = union(trunk, *straps, k=34)
    shell = union(shell, *arms, k=46)
    shell = union(shell, tail, k=20)
    vents = [box((36, 46, 58), (x, 45, -14), r=22) for x in (-96, 96)]
    mouth = tube([(0, 78, 170), (0, 30, 140), (0, -24, 104), (0, -60, 40)], [18, 30, 32, 28])
    closed = keel()
    return cut(cut(shell, egg(5), k=4), *vents, mouth, lambda p: closed(p) - 3, k=5)


def grille():
    """Ribs in the hollow on each side."""
    bars = [cone((x, y, -66), (x, y, 40), 6.5, 6.5) for x in (-66, 66) for y in range(6, 88, 15)]
    return union(*bars, *[box((6, 46, 54), (x, 45, -14), r=3) for x in (-58, 58)], k=2)


def crossbar():
    """Carries the two blue balls. Its underside is a wedge seen from behind, with
    a round boss above that a nozzle sticks out of."""
    wedge = lambda p: (226 + .55 * np.abs(p[:, 0]) + .35 * np.maximum(p[:, 2] + 150, 0) - p[:, 1]) * .8
    bar = cut(place(box((112, 84, 80), r=16), at=(0, 322, -122)), lambda p: -wedge(p), k=12)
    boss = ellipsoid((44, 52, 26), (0, 352, -190))
    return cut(union(bar, boss, k=9), ellipsoid((19, 17, 30), (0, 398, -208)), k=5)


def nozzle():
    """The dark inside of the hole in the boss."""
    return ellipsoid((17, 13, 14), (0, 392, -186))


def orb():
    return both(ellipsoid((82, 80, 88), (113, 326, -122)), lambda p: 102 - p[:, 0])


def casing():
    outer = both(ellipsoid((153, 56, 420), (0, 122, -130)), lambda p: np.abs(p[:, 2] + 145) - 62)
    return cut(outer, both(ellipsoid((139, 45, 420), (0, 122, -130)), lambda p: p[:, 2] + 188), k=3)


def jet():
    return both(ellipsoid((140, 46, 400), (0, 122, -130)), lambda p: np.abs(p[:, 2] + 198) - 6 - 3 * noise(p * .09, 4))


def cold_jet():
    return both(ellipsoid((140, 46, 400), (0, 122, -130)), lambda p: np.abs(p[:, 2] + 184) - 5)


def keel():
    return tube([(0, -52, -60), (0, -46, 30), (0, -12, 104), (0, 34, 138), (0, 82, 148)], [26, 36, 42, 37, 16])


def jaw():
    """The keel folds down like a scoop to fire."""
    ridge = tube([(0, 88, 158), (0, 40, 172), (0, -20, 144)], [6, 7, 5])
    hollow = tube([(0, -26, 0), (0, -6, 84), (0, 36, 112), (0, 86, 124)], [16, 27, 28, 20])
    return cut(union(keel(), ridge, k=10), hollow, k=5)


def gun():
    return ellipsoid((20, 20, 20), GUN_AT)


def spot():
    return ellipsoid((13, 13, 13), GUN_AT + [0, 34, -8])


def mount():
    return union(cone(GUN_AT + [0, 0, -8], GUN_AT + [0, 0, -70], 25, 25), cone(GUN_AT + [0, 34, -12], GUN_AT + [0, 30, -60], 17, 17), k=6)


def aerial():
    return cone((0, 412, -40), (0, 491, -245), 4, 3)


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


def puff(i):
    """A ball of burning plasma with torn tips, longest along y."""
    r = np.random.RandomState(20 + i)
    out = [ellipsoid(r.uniform((70, 95, 70), (95, 130, 95)), (0, 0, 0))]
    for k, z in enumerate(np.linspace(-.9, .95, 13)):
        way = A([np.cos(k * 2.4) * np.sqrt(1 - z * z), z, np.sin(k * 2.4) * np.sqrt(1 - z * z)], float)
        out.append(kit.chain([way * 50, way * 105, way * r.uniform(130, 185)], [44, 28, 6], 6))
    return place(union(*out, k=24), at=PUFF_AT)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        Part(head(), CHIN, "Head", voxel=4.4, keep=.24),
        Part(eyes(), EYE, "Eyes", voxel=3.4, keep=.26),
        Part(eyes(12), DARK, "Head", voxel=4, keep=.3, scene=False),
        Part(body(), BONE, "Body", voxel=5, keep=.26),
        Part(grille(), DARK, "Body", voxel=4, keep=.2),
        Part(crossbar(), BONE, "Wing", voxel=5, keep=.26),
        Part(nozzle(), DARK, "Wing", voxel=4, keep=.2),
        *two(orb(), BLUE, "Wing", voxel=5, keep=.3),
        Part(casing(), BLUE, "Jet", voxel=5, keep=.26),
        Part(jet(), JET, "Fire", voxel=4.4, keep=.2),
        Part(cold_jet(), DARK, "Jet", voxel=5, keep=.1),
        Part(jaw(), BONE, "Jaw", voxel=4.2, keep=.26),
        Part(mount(), BONE, "Body", voxel=4, keep=.24),
        Part(gun(), TIP, "Body", voxel=3, keep=.3),
        Part(spot(), EYE, "Body", voxel=3, keep=.3),
        Part(aerial(), DARK, "Aerial", voxel=2.4, keep=.2),
        Part(guts(), GUTS, "Guts", voxel=5, keep=.2, scene=False),
        Part(shards(), BONE, "Guts", voxel=5, keep=.2, scene=False),
        Part(ellipsoid((44, 44, 44), SHOT.at), BOLT, lambda p: (["Shot"] * len(p), ["ShotTurn"] * len(p), np.full(len(p), .5)), voxel=4, keep=.3, scene=False),
        *[Part(puff(i), PLASMA, lambda p, i=i: ([f"Puff{i}"] * len(p), [f"Turn{i}"] * len(p), np.full(len(p), .5)), voxel=8, keep=.2, scene=False) for i in range(PUFFS)],
    ]


# ---- poses ----

def pose(gape=0.0, flash=0.0, guts=False, broken=False, **moves):
    w = rest(RIG, Jaw=turn(gape), **moves)
    if flash > 0:
        kit.swell(w, "Shot", "ShotTurn", SHOT.at, (0, 1, 0), flash)
    else:
        kit.put_away(RIG, w, "Shot", "ShotTurn")
    for i in range(PUFFS):
        kit.put_away(RIG, w, f"Puff{i}", f"Turn{i}")
    if broken:
        kit.put_away(RIG, w, "Eyes", "Fire")
    if not guts:
        kit.put_away(RIG, w, "Guts")
    return w


def firing():
    """The keel folds down, the gun flares as its bolt leaves, and the keel shuts.
    One pose for each of the 16 ticks; the engine lets the bolt go at the 12th."""
    out = []
    for t in range(17):
        gape = 40 * smooth(0, 7, t) * smooth(16, 13, t) + 5 * smooth(11, 12, t) * smooth(14, 12, t)
        flare = {11: .45, 12: 1.0, 13: .8}.get(t, 0)
        out.append(pose(gape, flare, Body=turn(-4 * smooth(11, 12, t) * smooth(16, 13, t))))
    return out


def between(a, b, t):
    """The turn part of the way from a to b."""
    return a @ Rotation.from_rotvec(Rotation.from_matrix(a.T @ b).as_rotvec() * t).as_matrix()


def tilt(nod, roll, **kw):
    """Hit: it hangs askew, and what it is made of works loose."""
    k = nod / 14
    return pose(broken=True, Body=turn(nod, 0, roll), Head=turn(14 * k, 10 * k, -8 * k), Jet=turn(-16 * k, 14 * k, 0), Aerial=turn(-30 * k, 40 * k), **kw)


def falling():
    """Shudders on its way down, for as long as the fall takes: the end meets the start."""
    return [tilt(11 + 5 * np.sin(a), 22 + 11 * np.sin(a + .5), gape=10 + 10 * np.sin(a + 1)) for a in np.linspace(-1.2, 2 * np.pi - 1.2, 13)]


def wreck(yaw=0.0):
    """The wings and the jet lie around what was inside."""
    q = turn(yaw=yaw)
    w = pose(guts=True, broken=True)
    kit.put_away(RIG, w, "Body")
    for name, r, at in (("Wing", turn(-34, 12, 14), (0, 96, -70)), ("Jet", turn(60, 40, 20), (70, 60, -170))):
        kit.drop(RIG, w, name, q @ r, q @ A(at, float))
    kit.put_away(RIG, w, "Aerial", "Head", "Fire", "Eyes")
    w["Guts"] = (q, q @ A([10, 0, 45], float))
    return w


def bursting(count=10):
    """It blows apart in green plasma. The shell flies off; the wings, the jet and
    what was inside come down where the wreck lies."""
    first, last = tilt(14, 30, gape=16), wreck()
    out = []
    for t in np.linspace(0, 1, count):
        w = {name: place for name, place in first.items()}
        up = 4 * t * (1 - t)
        for name, high, spin in (("Wing", 190, turn(-70, 50)), ("Jet", 110, turn(60, -60))):
            (r0, p0), (r1, p1) = first[name], last[name]
            r = between(r0, r1, t) @ between(np.eye(3), spin, up)
            kit.drop(RIG, w, name, r, p0 + (p1 - p0) * t + [0, high * up, 0])
        # The shell goes while the fire hides it.
        if t < .5:
            kit.tear(RIG, w, [("Head", A([-30, 330 * t - 260 * t * t, 420 * t]), turn(-120 * t, 60 * t)),
                              ("Jaw", A([60 * t, -40 * t, 380 * t]), turn(150 * t, 40 * t))])
        else:
            kit.put_away(RIG, w, "Head", "Jaw", "Aerial")
        if t > .4:
            w["Body"] = kit.AWAY
            drop = smooth(.4, 1, t)
            w["Guts"] = (turn(yaw=40 * (1 - drop)), A([10 * drop, 150 * (1 - drop) ** 1.5, 45 * drop]))
        kit.put_away(RIG, w, "Eyes", "Fire")
        for i in range(PUFFS):
            z = 1 - 2 * (i + .5) / PUFFS
            way = unit(A([np.cos(i * 2.4) * np.sqrt(1 - z * z), z * .8 + .15, np.sin(i * 2.4) * np.sqrt(1 - z * z)]))
            late = .03 * (i % 3)
            grown = smooth(-.12 + late, .38 + late, t) * smooth(1.0, .55 + late, t)
            if grown > .2:
                kit.swell(w, f"Puff{i}", f"Turn{i}", A([0, 190, 0]) + way * (50 + 230 * t ** .7), way, grown)
        out.append(w)
    return out


def sequences():
    return {0: ("moving", [pose()]), 1: ("firing", firing()),
            2: ("dying", falling()), 3: ("exploding", bursting()),
            4: ("dead", [wreck()] * 4)}


# ---- skin ----

def shell(p, n, ao, edge):
    """Cream lacquer, bright on top and dark towards the belly."""
    v = .43 + .34 * n[:, 1] + .13 * smooth(-60, 400, p[:, 1]) + .07 * (noise(p * .02, 1) - .5) + .05 * (noise(p * .3, 2) - .5)
    return np.clip(v + .12 * np.clip(edge - .45, 0, 1), .04, 1) * (.12 + .88 * ao ** 1.4)


def chin(p, n, ao, edge):
    """The head, nearly black in the hollow under the eyes."""
    return shell(p, n, ao, edge) * (1 - .75 * smooth(226, 200, p[:, 1]) * smooth(110, 140, p[:, 2]))


def ball(p, n, ao, edge):
    return (.42 + .26 * n[:, 1]) * (.4 + .6 * ao)


def plasma(p, n, ao, edge):
    return .74 + .9 * (noise(p * .035, 6) - .5) + .5 * (noise(p * .11, 7) - .5)


def fumes(p, n, ao, edge):
    """Bright inside, dark green out at the torn tips."""
    far = np.linalg.norm(p - A(PUFF_AT), axis=1)
    return plasma(p, n, ao, edge) * (.62 + .38 * smooth(165, 90, far))


MATERIALS = [
    Material(1, shell, gloss=.5, relief=.2),
    Material(2, ball, gloss=.88, relief=0),
    Material(3, lambda p, n, ao, edge: .62 + .3 * n[:, 1], glow=.3, gloss=.8, relief=0),
    Material(4, lambda p, n, ao, edge: .6 + .5 * (noise(p * .12, 2) - .5), glow=.9, gloss=.2, relief=0),
    Material(2, kit.level(kit.metal, 0, .32), gloss=.4),
    Material(4, kit.level(plasma, .7, .95), glow=1, gloss=kit.GLASS, relief=0),
    Material(5, kit.level(kit.wet, 0, .8), gloss=.6),
    Material(1, chin, gloss=.55, relief=.2),
    Material(4, fumes, glow=1, gloss=kit.GLASS, relief=0),
    Material(4, kit.level(kit.eye, .1, .7), gloss=.8, relief=0),
]

if __name__ == "__main__":
    Creature("hummer", "The flying drone", 15, RIG, parts, sequences(), MATERIALS, stays="Its bolt (5), the bolt's burst (6) and the sparks (7) stay sprites.", detail=1.2,
             flash=(SHOT, (.08, 1.1, .15), 40)).main()
