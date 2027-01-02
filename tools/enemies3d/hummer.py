"""The S'pht'Kr's flying drone, or hummer, modelled after its sprites (Shapes collection 15)."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation

import falls
import kit
from kit import A, Creature, Glow, Material, chain, loft_y, rest, sides, smooth, tube
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, box, cone, cut, cyl, ellipsoid, place, torus, union

BONE, BLUE, EYE, JET, DARK, BOLT, GUTS, CHIN, PLASMA, TIP, RING, SMOKE = range(12)

# ---- bones ----

GUN_AT = A([0, 6, 122.0])
SHOT = Glow("Shot", GUN_AT + [0, -2, 32])
PUFFS, PUFF_AT = 15, (0, 200, 0)  # each has two bones, see kit.swell()
FIRE = 11  # of them burn, the others smoke
RIG = Skeleton({"Body": (None, (0, 200, -60)), "Head": ("Body", (0, 300, -20)), "Eyes": ("Head", (0, 268, 190)), "Wing": ("Body", (0, 330, -120)),
                "Jet": ("Body", (0, 118, -90)), "Fire": ("Jet", (0, 122, -200)), "Jaw": ("Body", (0, -58, -40)), "Aerial": ("Wing", (0, 425, -50)),
                "Guts": (None, (0, 0, 0))} | SHOT.bones() | {"Shot2": (None, SHOT.at)}
               | {f"{half}{i}": (None, PUFF_AT) for i in range(PUFFS) for half in ("Puff", "Turn")})

# ---- shapes ----

EYES = [(0, 302, 190), (-29, 251, 190), (29, 251, 190)]


# The head's outline: height, half width, half depth, middle.
EGG = A([(138, 6, 8, 120), (150, 32, 38, 117), (172, 54, 62, 110), (205, 69, 88, 101), (260, 76, 112, 91), (320, 65, 114, 78), (372, 48, 92, 58), (404, 31, 64, 40), (424, 15, 32, 25), (430, 4, 9, 18)], float)


def egg():
    """The head: pointed on top, widest at the eyes, round below."""
    y = np.linspace(EGG[0, 0], EGG[-1, 0], 26)
    rows = [(at, x, z, mid) for at, (x, z, mid) in zip(y, PchipInterpolator(EGG[:, 0], EGG[:, 1:])(y))]
    return loft_y(rows)


def head():
    """A chin with a hollow under the eyes."""
    return cut(egg(), ellipsoid((70, 50, 40), (0, 178, 222)), k=7)


def shell():
    """Head, trunk and crossbar are one shell with soft seams."""
    sockets = [ellipsoid((19, 19, 18), at) for at in EYES]
    whole = cut(union(*pieces(), k=20), *hollows(), k=5)
    return cut(whole, *sockets, k=7)


def pieces():
    return head(), body(), crossbar()


def torn(p):
    """Death tears the shell where these meet."""
    return np.argmin([f(p) for f in pieces()], axis=0)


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
    return union(shell, tail, k=20)


def hollows():
    """What is cut from the shell: the sides, the vents and the mouth of the keel."""
    vents = [box((58, 48, 58), (x, 45, -14), r=20) for x in (-98, 98)]
    vents += [ellipsoid((40, 25, 27), (x, 27, -150)) for x in (-98, 98)]
    mouth = tube([(0, 78, 170), (0, 30, 140), (0, -24, 104), (0, -60, 40)], [18, 30, 32, 28])
    closed = keel()
    return [*vents, mouth, lambda p: closed(p) - 3]


def grille():
    """The dark inside of the hollows."""
    return union(*[cone((x, 0, -14), (x, 90, -14), 37, 37) for x in (-49, 49)])


def rings():
    """A heat sink in the hollow on each side: blue rings on top of each other."""
    return union(*[place(torus(40, 5.2, axis=1), at=(x, y, -14)) for x in (-49, 49) for y in np.arange(4, 90, 13.5)])


def crossbar():
    """Carries the two blue balls. Its underside is a wedge seen from behind, with
    a round boss above that a nozzle sticks out of."""
    wedge = lambda p: (226 + .55 * np.abs(p[:, 0]) + .35 * np.maximum(p[:, 2] + 150, 0) - p[:, 1]) * .8
    bar = cut(place(box((112, 84, 80), r=16), at=(0, 322, -122)), lambda p: -wedge(p), k=12)
    # A latch on top of the boss hooks over a hole.
    boss = ellipsoid((42, 50, 26), (0, 350, -188))
    seat = union(bar, boss, k=9)
    latch = chain([(0, 398, -176), (0, 401, -198), (0, 393, -209)], [13, 12, 7], 6)
    return union(cut(seat, ellipsoid((19, 13, 30), (0, 379, -212)), k=3), latch, k=4)


def nozzle():
    """The dark inside of the hole in the boss."""
    return ellipsoid((19, 16, 12), (0, 381, -196))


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
    """A billow of burning plasma or smoke, longest along y."""
    r = np.random.RandomState(20 + i)
    out = [ellipsoid((95, 115, 95))] + [ellipsoid(r.uniform((50, 55, 50), (75, 80, 75)), unit(r.normal(size=3)) * (62, 80, 62)) for _ in range(5)]
    whole = union(*out, k=30)
    grown = 1.9 if i == 0 else 1.25
    return place(lambda p: whole(p / grown) * grown, at=PUFF_AT)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        Part(shell(), [CHIN, BONE, BONE], ["Head", "Body", "Wing"], voxel=4.6, keep=.25, split=torn),
        Part(eyes(), EYE, "Eyes", voxel=3.4, keep=.26),
        Part(eyes(12), DARK, "Head", voxel=4, keep=.3, scene=False),
        Part(grille(), DARK, "Body", voxel=5, keep=.15),
        Part(rings(), RING, "Body", voxel=3, keep=.16),
        Part(union(*[ellipsoid((14, 22, 24), (x, 27, -150)) for x in (-62, 62)]), DARK, "Body", voxel=4, keep=.2),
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
        Part(ellipsoid((44, 44, 44), SHOT.at), BOLT, lambda p: (["Shot"] * len(p), ["Shot2"] * len(p), np.full(len(p), .5)), voxel=4, keep=.3, scene=False),
        *[Part(puff(i), PLASMA if i < FIRE else SMOKE, lambda p, i=i: ([f"Puff{i}"] * len(p), [f"Turn{i}"] * len(p), np.full(len(p), .5)), voxel=11, keep=.25, scene=False) for i in range(PUFFS)],
    ]


# ---- poses ----

def pose(gape=0.0, flash=0.0, guts=False, broken=False, **moves):
    w = rest(RIG, Jaw=turn(gape), **moves)
    if flash > 0:
        kit.swell(w, "Shot", "Shot2", SHOT.at, (0, 1, 0), flash)
    else:
        kit.put_away(RIG, w, "Shot", "Shot2")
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
        for i in range(FIRE):
            if i == 0:  # the heart of it
                kit.swell(w, "Puff0", "Turn0", (0, 210, 0), (0, 1, 0), smooth(-.1, .3, t))
                continue
            z = 1 - 2 * (i - .5) / (FIRE - 1)
            way = unit(A([np.cos(i * 2.4) * np.sqrt(1 - z * z), z * .8 + .15, np.sin(i * 2.4) * np.sqrt(1 - z * z)]))
            grown = smooth(-.25, .45, t - .03 * (i % 3))
            kit.swell(w, f"Puff{i}", f"Turn{i}", A([0, 190, 0]) + way * (50 + 170 * t ** .6), way, grown)
        for i in range(FIRE, PUFFS):
            way = A([np.cos(i * 1.6), 0, np.sin(i * 1.6)])
            grown = smooth(.2, .9, t)
            if grown > .15:
                kit.swell(w, f"Puff{i}", f"Turn{i}", A([0, 160 + 260 * t, 0]) + way * (60 + 130 * t), (0, 1, 0), grown)
        out.append(w)
    return out


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    down, apart = falling(), bursting()
    down2, apart2 = falls.mirrored(RIG, down), falls.mirrored(RIG, apart)
    pieces = ("Wing", "Jet", "Head", "Jaw")
    ways = [apart2, falls.spun(falls.flung(RIG, apart, 1.3, 1, pieces), 130), falls.spun(falls.flung(RIG, apart2, 1.3, 2, pieces), -100)]
    return {2: [down2, down, down2], 3: ways, 4: falls.last_of(ways, RIG, "Puff", "Turn")}


def sequences():
    return {0: ("moving", [pose()]), 1: ("firing", firing()),
            2: ("dying", falling()), 3: ("exploding", bursting()),
            4: ("dead", [wreck()] * 4)}


# ---- skin ----

def lacquer(p, n, ao, edge):
    """Cream lacquer, bright on top and dark towards the belly."""
    v = .43 + .34 * n[:, 1] + .13 * smooth(-60, 400, p[:, 1]) + .07 * (noise(p * .02, 1) - .5) + .05 * (noise(p * .3, 2) - .5)
    return np.clip(v + .12 * np.clip(edge - .45, 0, 1), .04, 1) * (.12 + .88 * ao ** 1.4)


def chin(p, n, ao, edge):
    """The head, nearly black in the hollow under the eyes."""
    return lacquer(p, n, ao, edge) * (1 - .75 * smooth(226, 200, p[:, 1]) * smooth(110, 140, p[:, 2]) * smooth(4, 26, body()(p)))


def ball(p, n, ao, edge):
    return (.42 + .26 * n[:, 1]) * (.4 + .6 * ao)


def plasma(p, n, ao, edge):
    return .74 + .9 * (noise(p * .035, 6) - .5) + .5 * (noise(p * .11, 7) - .5)


MATERIALS = [
    Material(1, lacquer, gloss=.5, relief=.2),
    Material(2, ball, gloss=.88, relief=0),
    Material(3, lambda p, n, ao, edge: .62 + .3 * n[:, 1], glow=.3, gloss=.8, relief=0),
    Material(4, lambda p, n, ao, edge: .6 + .5 * (noise(p * .12, 2) - .5), glow=.9, gloss=.2, relief=0),
    Material(2, kit.level(kit.metal, 0, .32), gloss=.4),
    Material(4, kit.level(plasma, .7, .95), glow=1, gloss=kit.GLASS, relief=0),
    Material(5, kit.level(kit.wet, 0, .8), gloss=.6),
    Material(1, chin, gloss=.55, relief=.2),
    Material(4, kit.level(plasma, .55, 1), glow=1, gloss=kit.CLOUD),
    Material(4, kit.level(kit.eye, .1, .7), gloss=.8, relief=0),
    Material(2, lambda p, n, ao, edge: .16 + .5 * smooth(66, 92, np.abs(p[:, 0])) + .12 * n[:, 1], gloss=.75, relief=0),
    Material([[(0, 0, 0), (70, 74, 70), (170, 176, 170)]] * 8, kit.level(plasma, .5, .8), glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("hummer", "The flying drone", 15, RIG, parts, sequences(), MATERIALS, others=others, stays="Its bolt (5), the bolt's burst (6) and the sparks (7) stay sprites.", detail=1.2,
             flash=(SHOT, (.08, 1.1, .15), 40)).main()
