"""The first game's Pfhor hunter, modelled after its sprites (its Shapes collection 5).

Stouter than the later hunter: brown shell in broad smooth pieces, green bellows at the
joints, pointed shells on the forearms and a gun with a red eye on the right shoulder.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import fighter1
import kit
from fighter import ramp
from kit import A, Biped, Creature, Glow, Material, chain, fold, loft_y, noise, put_away, scatter, sides, smooth, tear, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, torus, union

SHELL, BELLOWS, CUFF, EYE, DARK, GORE, GUTS, FLASH, ARC = range(9)
ARCS = 7

# ---- bones ----

ARM = unit([.24, -.965, .06])
OUT = unit(np.cross([0, 0, 1], ARM))  # away from the body
GUN_AT = A([-95, 792, 56.0])
WOUND = (0, 650, -20)
SHOT = Glow("Shot", GUN_AT + [0, 0, 34])
BODY = Biped(pelvis=(0, 530, 0), chest=(0, 580, -6), head=(0, 790, 62), hip=(69, 496, 0), thigh=212, shin=214,
             shoulder=(135, 742, -14), upper=166, fore=150, fist=30, arm=ARM,
             more=SHOT.bones() | {"Shot2": (None, tuple(SHOT.at))} | kit.gore_bones(WOUND))
SPRAY = kit.Spray(18, 1.25, seed=9)
BASE = Skeleton(BODY.bones)
RIG = Skeleton(BODY.bones | SPRAY.bones() | {f"Arc{i}": (None, (0, 0, 0)) for i in range(ARCS)})
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 520, 590)


def ringed(f, way, start, every, deep):
    """A bellows: rounded rings with tight folds between."""
    way = A(way, np.float32)
    return bump(f, lambda p: deep * (np.abs(np.sin((p @ way - start) * np.pi / every)) - .6))


def larger(f, size):
    return lambda p: f(p / np.float32(size)) * size


def wide(f, size):
    return lambda p: f(p / np.float32([size, 1, size]))


def plate(rows, power=1.5):
    """A piece of armour along y with a ridge down its front. rows: (y, x, z, half width, half depth); below power 2 the ridges are sharp."""
    rows = np.array(sorted(rows), float)
    along = PchipInterpolator(rows[:, 0], rows[:, 1:])
    low, high = rows[0, 0], rows[-1, 0]

    def f(p):
        x, z, wide, deep = along(np.clip(p[:, 1], low, high)).T
        d = (((np.abs(p[:, 0] - x) / wide) ** power + (np.abs(p[:, 2] - z) / deep) ** power + 1e-9) ** (1 / power) - 1) * np.minimum(wide, deep) * .85
        return np.maximum(d, np.maximum(low - p[:, 1], p[:, 1] - high)).astype(np.float32)
    return f


# ---- shapes, for the creature's left; the right is mirrored ----

def thigh():
    """A long ridged plate. It comes out of the waist: its outer corner stands as high as the belt, its inner edge follows the groin."""
    x, y, _ = H
    return plate([(y + 24, x + 26, -2, 22, 34), (y + 4, x + 20, 0, 40, 47), (y - 40, x + 9, 3, 53, 55), (y - 100, x + 5, 6, 58, 56), (y - 150, x + 3, 8, 52, 53), (y - 192, x + 2, 9, 42, 45), (y - 214, x + 2, 8, 31, 36), (y - 228, x + 2, 4, 14, 20)], 1.32)


def thigh_guard():
    """A second plate that wraps round the outside, its edge raised over the first."""
    x, y, _ = H
    out = plate([(y + 30, x + 34, -8, 20, 32), (y, x + 27, -6, 38, 48), (y - 60, x + 18, -4, 52, 58), (y - 120, x + 12, 0, 54, 57), (y - 176, x + 8, 2, 40, 46), (y - 200, x + 6, 4, 22, 30)], 1.32)
    return both(out, lambda p: (x + 26 - .10 * (y - p[:, 1])) - p[:, 0], lambda p: p[:, 2] - 34 - .1 * (y - p[:, 1]))


def knee():
    return ringed(tube([K + [0, 6, -16], K + [0, -14, -14], K + [0, -48, -12]], [20, 27, 29]), (0, 1, 0), 0, 19, 7)


def shin():
    """A great leaf-shaped guard with a ridge down the front, pointed over the knee; behind it lies green."""
    x, y, _ = K
    guard = plate([(y + 40, x + 2, 26, 5, 8), (y + 26, x + 2, 24, 26, 24), (y + 4, x + 2, 18, 43, 40), (y - 36, x + 3, 10, 53, 48), (y - 80, x + 3, 4, 51, 46), (y - 130, x + 1, 0, 39, 38), (y - 172, x, 0, 28, 30), (y - 186, x, 0, 24, 27)], 1.3)
    return cut(guard, ellipsoid((27, 82, 34), K + [0, -72, -46]), k=3)


def calf():
    """What shows behind the guard, and the spur that sweeps down from it."""
    inner = ellipsoid((24, 70, 32), K + [0, -76, -22])
    spur = chain([K + [0, -104, -34], K + [0, -118, -62], K + [0, -142, -94], K + [0, -168, -116]], [13, 11, 7, 2], 6)
    return union(inner, spur, k=8)


def cuff():
    """A bright bell-shaped guard over the ankle."""
    x, y, z = F
    cup = plate([(y + 54, x, z + 4, 18, 20), (y + 40, x, z + 6, 31, 32), (y + 6, x, z + 9, 39, 42), (y - 26, x, z + 13, 43, 50)], 1.8)
    return cut(cup, box((90, 40, 90), F + [0, -70, 0], r=2), cone(F + [0, -60, 66], F + [0, 0, 60], 26, 8), k=3)


def foot():
    low = union(tube([F + [0, -20, -8], F + [0, -40, 26], F + [2, -54, 84]], [38, 36, 19]), ellipsoid((36, 24, 40), F + [2, -52, 40]), ellipsoid((30, 26, 26), F + [0, -48, -26]), k=12)
    return cut(low, box((90, 40, 200), (F[0], -40, F[2]), r=2), k=3)


def groin():
    """Ribbed olive cloth under the plates, tucked up between the legs."""
    body = plate([(404, 0, 0, 12, 14), (424, 0, 0, 25, 28), (462, 0, 0, 43, 40), (506, 0, 0, 62, 46), (560, 0, -2, 72, 50)], 2.4)
    return bump(body, lambda p: 4 * (np.abs(np.sin((p[:, 1] - .55 * np.abs(p[:, 0])) * np.pi / 19)) - .6))


def shoulder():
    """A cap that slopes off the neck, over two broad lames."""
    cap = union(cone(S + [-34, 24, -2], S + [-6, 2, 0], 36, 48), cone(S + ARM * 6, S + ARM * 74, 47, 59), k=14)
    over = both(cap, lambda p: (p - A(S, np.float32)) @ A(ARM, np.float32) - 78)
    seams = [28, 54]

    def lames(p):
        u = (p - A(S, np.float32)) @ A(ARM, np.float32)
        return sum(-6 * np.exp(-((u - s) / 4) ** 2) + 4 * smooth(s, s - 3, u) * smooth(s - 24, s, u) for s in seams)
    return bump(over, lames)


def arm():
    return ringed(tube([S + ARM * 60, E, E + ARM * 60, W], [38, 35, 33, 26]), ARM, S @ ARM, 26, 7)


def fist():
    c = W + ARM * 26
    return union(ellipsoid((23, 28, 30), c), *[cone(c + [-12, -13, z], c + [16, -16, z], 10, 9) for z in (-20, -6, 8, 21)], k=6)


MIDDLE = E + ARM * 118 + OUT * 40
HALF = 224


KEEL = unit(OUT * np.cos(.62) + A([0, 0, np.sin(.62)]) - ARM * ARM[2] * np.sin(.62))  # out and a little forward
EDGE = np.cross(KEEL, ARM)


def on_leaf(p):
    q = p - A(MIDDLE, np.float32)
    return q @ A(ARM, np.float32), q @ A(EDGE, np.float32), q @ A(KEEL, np.float32)


def leaf_shape(p):
    """A long shell round the forearm, pointed at both ends, its keel outside."""
    u, v, w = on_leaf(p)
    t = np.clip(1 - np.abs(u / HALF) ** 1.75, 0, 1)
    wide, high = 82 * t + 1, 52 * t + 1
    return np.maximum((np.sqrt((v / wide) ** 2 + (w / high) ** 2 + 1e-6) - 1) * np.minimum(wide, high) * .8, np.abs(u) - HALF)


def leaf():
    hollow = lambda p: (lambda u, v, w: (np.sqrt((v / 74) ** 2 + ((w + 24) / 52) ** 2 + (u / (HALF - 14)) ** 2) - 1) * 44)(*on_leaf(p))

    def folds(p):
        u, v, w = on_leaf(p)
        lines = np.minimum(np.abs(u + 74 - .22 * np.abs(v)), np.abs(u + 20 - .3 * np.abs(v)))
        rim = np.abs(np.sqrt(((u - 78) / 42) ** 2 + (v / 27) ** 2) - 1) * 27
        return (-6 * np.exp(-(lines / 5) ** 2) + 5 * np.exp(-((lines - 11) / 7) ** 2) + 5 * np.exp(-(rim / 7) ** 2)) * (w > 0)
    slot = ellipsoid((30, 15, 40), (0, 0, 0))
    turned = lambda p: slot(np.stack([on_leaf(p)[0] - 78, on_leaf(p)[1], on_leaf(p)[2] - 50], 1))
    return cut(bump(leaf_shape, folds), hollow, turned, k=4)


def slot():
    """The red light in it."""
    return lambda p: (lambda u, v, w: (np.sqrt(((u - 78) / 27) ** 2 + (v / 13) ** 2 + ((w - 34) / 11) ** 2) - 1) * 11)(*on_leaf(p))


def trunk():
    """Broad at the shoulders: two smooth ridged breastplates over a narrower waist with ribs at the sides."""
    hull = loft_y([(506, 72, 48, 0), (530, 77, 52, 0), (560, 76, 52, 1), (610, 80, 52, -6), (670, 98, 55, -14), (724, 112, 58, -19), (768, 104, 58, -21), (806, 66, 52, -16)], power=2.4)
    ribs = lambda p: -5 * np.exp(-((np.abs(np.sin((p[:, 1] - 512 + .2 * p[:, 2]) * np.pi / 28)) / .22) ** 2)) * smooth(40, 58, np.abs(p[:, 0])) * smooth(606, 590, p[:, 1])
    back = union(ellipsoid((88, 124, 48), (0, 690, -48)), ellipsoid((70, 40, 46), (0, 800, -40)), k=20)
    breast = [plate([(556, k * 34, 38, 20, 14), (590, k * 42, 42, 36, 30), (640, k * 50, 45, 47, 38), (700, k * 55, 41, 50, 37), (742, k * 52, 34, 40, 28), (772, k * 46, 28, 20, 14)], 1.75) for k in (1, -1)]
    # The breastplates end in a slanting edge above the belly, and part in the middle.
    under = lambda p: 574 + .34 * np.abs(p[:, 0]) - p[:, 1]
    chest = both(union(*breast), under)
    middle = lambda p: -7 * np.exp(-(p[:, 0] / 4) ** 2) * (p[:, 1] > 570) * (p[:, 2] > 0)
    seam = lambda p: -8 * np.exp(-((p[:, 0] + 26 - 22 * np.cos((p[:, 1] - 690) / 60)) / 6) ** 2) * (p[:, 2] < -50) * (p[:, 1] > 600)
    across = lambda p: -8 * np.exp(-((p[:, 1] - 604 + .12 * np.abs(p[:, 0])) / 6) ** 2) * (p[:, 2] < -20)
    return bump(union(union(hull, back, k=5), chest), lambda p: middle(p) + seam(p) + across(p) + ribs(p))


def wedge():
    """The belly plate: broad under the breast, running down to a point that tucks in between the thighs; a shorter one behind."""
    front = plate([(392, 0, 6, 6, 20), (422, 0, 8, 21, 34), (470, 0, 10, 40, 50), (520, 0, 10, 60, 60), (572, 0, 8, 72, 63)], 1.8)
    back = plate([(412, 0, -6, 8, 24), (446, 0, -8, 30, 42), (490, 0, -10, 54, 53), (552, 0, -10, 76, 60)], 1.8)
    return union(both(front, lambda p: 4 - p[:, 2]), both(back, lambda p: p[:, 2] + 6))


def collar():
    """Dark folds round the neck, open in front."""
    neck = ringed(tube([(0, 742, 0), (0, 780, 30), (0, 812, 58)], [56, 48, 38]), unit([0, .8, .6]), 0, 20, 8)
    return union(neck, *[ellipsoid((17, 46, 22), (k * 54, 778, 46)) for k in (1, -1)], k=6)


def head():
    """A smooth dome over a blunt jaw, set far forward."""
    dome = union(ellipsoid((38, 46, 50), (0, 858, 98)), ellipsoid((34, 36, 42), (0, 842, 72)), k=14)
    jaw = loft_y([(784, 13, 14, 110), (800, 20, 20, 110), (826, 29, 32, 104), (850, 33, 38, 100)], power=2.3)
    cheeks = [ellipsoid((10, 26, 26), (k * 30, 820, 94)) for k in (1, -1)]
    brow = lambda p: -4 * np.exp(-((p[:, 1] - 840 - .3 * np.abs(p[:, 0])) / 4) ** 2) * (p[:, 2] > 90)
    return cut(bump(union(dome, jaw, *cheeks, k=7), brow), *[ellipsoid((8, 7, 12), at) for at in EYES], k=2)


EYES = [(0, 852, 146), (-12, 834, 140), (12, 834, 140)]


def eyes():
    return union(*[ellipsoid((6.4, 5.8, 6), A(at) - [0, 0, 5]) for at in EYES])


def gun():
    """A round pod on the right shoulder, its mouth in a thick ring."""
    pod = union(ellipsoid((54, 56, 68), GUN_AT + [0, 38, -90]), cyl(47, -40, 44, GUN_AT[:2], r=12), ellipsoid((38, 34, 46), GUN_AT + [14, 82, -82]), k=16)
    ring = torus(41, 13, GUN_AT + [0, 0, -4])
    knobs = [ellipsoid((13, 13, 18), GUN_AT + [47 * np.cos(a), 47 * np.sin(a), -18]) for a in (.5, 1.6, 2.8)]
    return cut(union(pod, ring, *knobs, k=6), cyl(31, 24, 90, GUN_AT[:2], r=3), k=3)


def hose():
    """Feeds the gun: down over the right breast."""
    return ringed(tube([GUN_AT + [2, -34, 4], (-84, 734, 84), (-70, 694, 90), (-55, 664, 86)], [15, 14, 13, 9]), (0, 1, 0), 0, 26, 1.2)


def lens():
    return ellipsoid((21, 24, 12), GUN_AT - [0, 0, 28])


def pit():
    return cyl(32, 18, 24, GUN_AT[:2], r=1)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(thigh(), SHELL, "Thigh", voxel=5, keep=.22),
        *two(thigh_guard(), SHELL, "Thigh", voxel=4, keep=.18),
        *two(knee(), BELLOWS, "Shin", voxel=4.6, keep=.3),
        *two(shin(), SHELL, "Shin", voxel=4.6, keep=.24),
        *two(calf(), CUFF, "Shin", voxel=4.4, keep=.24),
        *two(cuff(), CUFF, "Foot", voxel=4, keep=.22),
        *two(foot(), SHELL, "Foot", voxel=4.6, keep=.22),
        Part(groin(), BELLOWS, "Pelvis", voxel=4.6, keep=.22),
        *two(shoulder(), SHELL, "UArm", voxel=4, keep=.2),
        *two(arm(), BELLOWS, arm_bones, voxel=4.2, keep=.3),
        *two(fist(), DARK, "Hand", voxel=4, keep=.18),
        *two(leaf(), SHELL, "LArm", voxel=4, keep=.2),
        *two(slot(), EYE, "LArm", voxel=3.4, keep=.4),
        Part(trunk(), SHELL, TRUNK, voxel=4.8, keep=.24),
        Part(wedge(), SHELL, "Pelvis", voxel=4.8, keep=.24),
        Part(collar(), DARK, "Chest", voxel=5, keep=.24),
        Part(head(), SHELL, "Head", voxel=3.2, keep=.24),
        Part(eyes(), EYE, "Head", voxel=2.2, keep=.4),
        Part(gun(), SHELL, "Chest", voxel=4, keep=.24),
        Part(hose(), SHELL, "Chest", voxel=4, keep=.3),
        Part(pit(), DARK, "Chest", voxel=4, keep=.1),
        Part(lens(), EYE, "Chest", voxel=2.8, keep=.4),
        *[Part(place(clot(i) if i in LOW else spatter(i), at=WOUND), GORE, f"Gore{i}", voxel=7, keep=.2, scene=False) for i in range(5)],
        *[Part(place(fighter1.guts(i), at=A(WOUND) - (0, 672, -22)), GORE, f"Gore{i}", voxel=6, keep=.2, scene=False) for i in (2, 3)],
        Part(place(kit.splat(1.6), rx=-90), GORE, kit.twins("Splash"), voxel=7, keep=.2, scene=False),
        *SPRAY.parts(GORE),
        Part(wide(fighter1.pool(), 1.45), GORE, kit.twins("Puddle"), voxel=7, keep=.14, scene=False),
        *[Part(lightning(i, 9), ARC, f"Arc{i}", voxel=5.5, keep=.3, scene=False) for i in range(ARCS)],
        Part(ellipsoid((72, 72, 72), SHOT.at), FLASH, kit.twins("Shot"), voxel=9, keep=.5, scene=False),
    ]


def spatter(seed):
    """Blood in the middle of a burst: a torn clot, with thin ragged tongues to every side and drops at their ends."""
    r = np.random.RandomState(60 + seed)
    out = [ellipsoid(r.uniform(22, 50, 3), r.uniform(-60, 60, 3)) for _ in range(6)]
    for i, z in enumerate(np.linspace(-.92, .92, 15)):
        way = np.array([np.cos(i * 2.4 + seed) * np.sqrt(1 - z * z), np.sin(i * 2.4 + seed) * np.sqrt(1 - z * z), z])
        far = r.uniform(130, 290)
        bend = r.uniform(-34, 34, 3)
        out.append(tube([way * 20, way * far * .5 + bend, way * far], [26, 11, 5], 5))
        fork = way * far * .5 + bend + unit(way + r.uniform(-.8, .8, 3)) * r.uniform(60, 120)
        out += [tube([way * far * .5 + bend, fork], [9, 4], 4), ellipsoid((r.uniform(8, 15),) * 3, way * far * 1.03)]
    return bump(union(*out, k=11), lambda p: 6 * (noise(p * .05, 3) - .5))


LOW = (2, 3)  # the clots that stay with a body: flat on both sides


def clot(seed):
    """What lies on a body in the end: a torn sheet of blood that runs down over it."""
    f = spatter(seed)
    return lambda p: f(p * np.float32([1, 2.6, 1])) / 2.6


def bolt(seed):
    """One flash of the shock: a thin jagged loop that leaps far out of the body and back, with a fork."""
    r = np.random.RandomState(80 + seed)
    a = seed * 2 * np.pi / ARCS + .5
    way = unit([np.cos(a), .55 + .45 * np.sin(1.9 * a), .45 * np.sin(a)])
    side = unit(np.cross(way, [-.35 * np.sin(a), .2, 1]))
    far, wide = r.uniform(380, 520), r.uniform(75, 130)
    line = []
    for i, t in enumerate(np.linspace(0, 1, 21)):
        out = far * np.sin(np.pi * t) ** .8 * (1 + .16 * np.sin(5 * t * np.pi + seed))
        line.append(way * (40 + out) + side * wide * (np.cos(np.pi * t) * (.5 + .7 * np.sin(np.pi * t)) + .35 * np.sin(13 * t + seed)) + r.uniform(-24, 24, 3))
    fork = [line[7 + seed % 5]]
    for _ in range(4):
        fork.append(fork[-1] + unit(way + r.uniform(-1.3, 1.3, 3)) * r.uniform(34, 60))
    return line, fork


def lightning(seed, thick):
    line, fork = bolt(seed)
    return union(*[cone(a, b, thick, thick) for a, b in zip(line, line[1:])], *[cone(a, b, thick * .8, thick * .6) for a, b in zip(fork, fork[1:])])


def shocked(poses, first=.06):
    """Electricity crackles round the burst until it lies still: every other tick it leaps somewhere else."""
    r = np.random.RandomState(3)
    out, lit = [], None
    for k, w in enumerate(poses):
        w = dict(w)
        now = k / max(1, len(poses) - 1)
        put_away(RIG, w, *[f"Arc{i}" for i in range(ARCS)])
        if first < now < 1:
            if k % 2 or lit is None:
                lit = {int(i): turn(r.uniform(-10, 10), r.uniform(-40, 40), r.uniform(-16, 16)) for i in r.permutation(ARCS)[:5 if now < .7 else 3]}
            mid = A([0, max(150, 620 - 560 * now), -40.0])
            for i, q in lit.items():
                w[f"Arc{i}"] = (q, mid)
        out.append(w)
    return out


def arm_bones(p):
    side = np.where(p[:, 0] < 0, "R", "L")
    share = smooth(E @ ARM - 30, E @ ARM + 30, (p * np.stack([np.sign(p[:, 0]), np.ones(len(p)), np.ones(len(p))], 1)) @ ARM)
    return ["UArm" + s for s in side], ["LArm" + s for s in side], share


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **body)
    if flash:
        r, at = w["Chest"]
        kit.swell(w, "Shot", "Shot2", at + r @ (A(SHOT.at) - J["Chest"]), (0, 0, 1), flash)
    else:
        put_away(RIG, w, "Shot", "Shot2")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


STAND = dict(pelvis=(0, 516, -16), chest=turn(10), head=turn(6), foot_l=(66, 0, -62), foot_r=(-66, 0, -62), toes_l=turn(0, 8), toes_r=turn(0, -8),
             knee_l=(.12, 0, 1), knee_r=(-.12, 0, 1), hand_l=(180, 408, 40), hand_r=(-183, 408, 32), elbow_l=(1, 0, -.25), elbow_r=(-1, 0, -.25))


def run():
    """A heavy jog: one knee high in front, the other leg thrust back; the shells swing level."""
    contact = dict(foot_l=(46, 10, 190), toes_l=turn(-14), foot_r=(-46, 120, -330), toes_r=turn(62), knee_l=(.12, 0, 1), knee_r=(-.12, 0, 1), pelvis=(0, 440, 0))
    passing = dict(foot_l=(50, 0, -70), toes_l=turn(6), foot_r=(-52, 176, -120), toes_r=turn(40), knee_l=(.12, 0, 1), knee_r=(-.14, 0, 1), pelvis=(0, 512, 0))
    legs = [kit.other_side(passing), contact, passing, kit.other_side(contact)]
    fine = []
    for i, (now, after) in enumerate(zip(legs, legs[1:] + legs[:1])):
        for u in (0, .5):
            step = {k: tuple(A(now[k]) * (1 - u) + A(after[k]) * u) if np.ndim(now[k]) == 1 else blended(now[k], after[k], u) for k in now}
            swing = np.sin((i + u) * np.pi / 2)  # an arm swings against the leg of its side
            fine.append(pose(**{**step, "hips": turn(6, 7 * swing), "chest": turn(17, -9 * swing), "head": turn(6),
                                "hand_l": reach(1, -swing), "hand_r": reach(-1, swing), "elbow_l": (.35, -.6, -1), "elbow_r": (-.35, -.6, -1)}))
    return fine


def reach(side, u):
    """The hand of a swinging arm: in front (u 1) the shell lies level at the waist, behind (u -1) the arm hangs."""
    return (side * (196 - 14 * u), 456 + 54 * u, 60 + 100 * u)


def blended(a, b, u):
    m = a * (1 - u) + b * u
    x, _, y = np.linalg.svd(m)
    return x @ y


def fire(flash, back):
    return pose(**{**STAND, "chest": turn(9 - 8 * back, 5 * back), "pelvis": (0, 516, -10 - 12 * back), "foot_l": (84, 0, 40), "flash": flash})


REEL = dict(gores="bleed", pelvis=(0, 470, -50), hips=turn(-12), chest=turn(-26, -10), head=turn(-36), foot_l=(70, 110, 90), toes_l=turn(-20), foot_r=(-66, 20, -30),
            toes_r=turn(30), hand_l=(320, 700, 60), hand_r=(-320, 660, 70), elbow_l=(.6, -.7, -.4), elbow_r=(-.6, -.7, -.4))


def laid(axis, top, along, up=(0, 1, 0)):
    """The turn that lays a part down: its axis goes along, and its side top faces up as far as it can."""
    def frame(a, b):
        a = unit(A(a, float))
        b = A(b, float)
        b = unit(b - a * (a @ b))
        return np.stack([a, b, np.cross(a, b)])
    return frame(along, up).T @ frame(axis, top)


def shell_up(side, along):
    """An arm on the floor, with the ridge of its shell up."""
    return laid(ARM * [side, 1, 1], KEEL * [side, 1, 1], along)


def lying(yaw=0.0):
    """On its back in its blood, one knee up, the arms flung out and the shells flat on the floor."""
    q = turn(yaw=yaw)
    w = pose(**STAND)
    back = laid((0, 1, 0), (0, 0, 1), (0, 0, -1))
    turns = dict(Pelvis=back, Chest=back, Head=laid((0, 1, 0), (0, 0, 1), (.3, .1, -1), (.5, 1, 0)),
                 ThighL=laid((0, -1, 0), (0, 0, 1), (.35, .42, .8)), ShinL=laid((0, -1, 0), (0, 0, 1), (.2, -.62, .7)),
                 ThighR=laid((0, -1, 0), (-1, 0, 0), (-.5, -.12, .85), (-.4, 1, 0)), ShinR=laid((0, -1, 0), (-1, 0, 0), (-.1, 0, 1)),
                 UArmL=shell_up(1, (.8, -.2, .6)), LArmL=shell_up(1, (.1, 0, 1)), UArmR=shell_up(-1, (-.9, -.2, .2)), LArmR=shell_up(-1, (-.35, 0, .94)))
    turns |= {"FootL": turns["ShinL"], "FootR": turns["ShinR"], "HandL": turns["LArmL"], "HandR": turns["LArmR"]}
    w["Pelvis"] = (q @ back, q @ A([0, 88, 60.0]))
    for name in kit.family(RIG, "Pelvis")[1:]:
        if name in turns:
            kit.carry(RIG, w, name)
            w[name] = (q @ turns[name], w[name][1])
    for i, at in enumerate(((0, 40, 0), (0, 40, 0), (30, 118, -60), (-70, 84, 90), (0, 40, 0))):
        w[f"Gore{i}"] = (turn(0, 70 * i), q @ A(at, float))
    return bled(w, q)


def bled(w, q):
    """The pool under a body, with the flat clots on it; the wild ones have fallen into it."""
    put_away(RIG, w, "Gore0", "Gore1", "Gore4")
    w["Puddle"] = w["Puddle2"] = (q, np.zeros(3))
    return w


def dying_soft():
    return [pose(**REEL),
            pose(gores="bleed", pelvis=(0, 270, -90), hips=turn(-36), chest=turn(-46, -8), head=turn(-20, 12), foot_l=(110, 0, 90), foot_r=(-96, 0, 60),
                 hand_l=(310, 330, -110), hand_r=(-310, 300, -60), elbow_l=(.5, -.8, -.3), elbow_r=(-.5, -.8, -.3)),
            lying()]


def dying_hard():
    """It bursts; the shells and the head fly off, and the legs stand a moment before they fold."""
    out = [pose(**REEL)]
    for t, y, lean in ((.25, 480, -6), (.5, 440, -10), (.75, 300, -24)):
        up = 1 - t * t
        gores = [A([x * (.8 + .5 * t), 60 + (h - 60) * up, z * (.8 + .5 * t) - 30]) for x, h, z in ((190, 790, 50), (-200, 830, 40), (0, 640, 60), (110, 420, 130), (-140, 500, -130))]
        gores.append(A([0, 620 * up + 30, -40 - 40 * t]))
        apart = [("Chest", A([-60 * t, 150 * t * up, -70 * t]), turn(-30 * t, 40 * t, 25 * t)),
                 ("Head", A([90 * t, 330 * t * up, 80 * t]), turn(-110 * t, 60 * t, 40 * t)),
                 ("UArmL", A([230 * t, 180 * t - 230 * t * t, 60 * t]), turn(40 * t, 90 * t, -60 * t)),
                 ("UArmR", A([-220 * t, 210 * t - 270 * t * t, 30 * t]), turn(-60 * t, 10, 70 * t))]
        out.append(pose(pelvis=(0, y, -40), hips=turn(lean), chest=turn(lean - 12), head=turn(-30), foot_l=(100, 0, 40), foot_r=(-100, 0, -20),
                        hand_l=(300, 620 * up + 40, 20), hand_r=(-300, 620 * up + 40, 20), gores=gores, apart=apart))
    return out + [remains()]


def remains(yaw=0.0):
    """Torn apart in a wide pool."""
    w = lying(yaw)
    q = turn(yaw=yaw)
    down = (0, -1, 0)
    for name, r, at in (("Pelvis", laid((0, 1, 0), (0, 0, -1), (.6, 0, -.8)), (60, 78, 90)), ("Chest", laid((0, 1, 0), (0, 0, -1), (-.8, -.1, -.5)), (-60, 92, -60)),
                        ("Head", turn(-20, 30, 15), (10, 40, 210)), ("UArmL", shell_up(1, (.5, 0, .87)), (170, 40, -150)), ("UArmR", shell_up(-1, (-.3, 0, .95)), (-230, 40, -110)),
                        ("ThighL", laid(down, (1, 0, 0), (.8, -.05, .5)), (110, 62, 40)), ("ThighR", laid(down, (-1, 0, 0), (-.3, 0, .95)), (-40, 62, 90))):
        w[name] = (q @ r, q @ A(at, float))
        for n in kit.family(RIG, name)[1:]:
            kit.carry(RIG, w, n)
    for name, r in (("ShinL", laid(down, (1, 0, 0), (-.2, 0, 1))), ("ShinR", laid(down, (-1, 0, 0), (-.95, 0, -.3)))):  # the knees are bent
        w[name] = (q @ r, w[name][1])
        kit.carry(RIG, w, name.replace("Shin", "Foot"))
    for i, at in enumerate(((0, 40, 0), (0, 40, 0), (30, 62, 70), (-60, 110, -70), (0, 40, 0))):
        w[f"Gore{i}"] = (turn(0, 70 * i), q @ A(at, float))
    return bled(w, q)


def sequences():
    stand = pose(**STAND)
    out = {0: ("running", run()), 1: ("dying (soft)", kit.play(BASE, stand, dying_soft(), 5)), 2: ("dying (hard)", kit.play(BASE, stand, dying_hard(), 4)),
            3: ("standing", [stand]), 4: ("firing", [fire(f, b) for f, b in ((.5, 0), (.8, .1), (.95, .3), (1, 1), (1, .9), (.7, .6), (.3, .3), (0, .1))]),
            8: ("dead (soft)", [lying()] * 4), 9: ("dead (hard)", [remains()] * 2)}
    out = {k: (name, SPRAY.run(RIG, poses) if k in (1, 2) else SPRAY.away(poses)) for k, (name, poses) in out.items()}
    return {k: (name, shocked(poses) if k == 2 else shocked(poses, 1)) for k, (name, poses) in out.items()}


# ---- skin ----

BROWN = ramp("0c0707", "241817", "3f2c2a", "5c4440", "795d56", "96786d", "b39a8b", "dccabb")
GREEN = ramp("04100a", "0d2a1a", "1c4a30", "366c49", "55895f", "79a77f", "a8c8a4", "e4f0da")
OLIVE = ramp("0a0a00", "262400", "4a4602", "6a6508", "88821c", "a8a24a", "ccc98c", "f0eed0")
# The second rank: a green shell, and gold where the first is green.
MOSS = ramp("070a07", "141e14", "213321", "2e472e", "456745", "587e58", "7da47d", "b4d0b4")
GOLD = ramp("0e0802", "291906", "452a0a", "6e4410", "975d16", "b8762a", "d8a060", "f4dcb4")
RED = ramp("1c0000", "560000", "8c0000", "c40408", "f01c1c", "ff5a50", "ffb4a8", "ffffff")
YELLOW = ramp("4a4200", "7c7000", "a89a00", "cfc008", "ecdc18", "fff030", "fff88a", "ffffe0")
GUT = fighter1.GUT
VOLT = ramp("ffa858", "ffc88c", "ffe8c4", "ffffff")
FIRE = ramp("003c08", "00960c", "00dc14", "50ff50", "d8ffd0")


def armour(p, n, ao, edge):
    """Smooth hard shell: pale where it faces up and forward, nearly black in the seams."""
    v = .60 + .18 * (noise(p * .012, 1) - .5) + .05 * (noise(p * .07, 2) - .5) + .18 * n[:, 1] + .10 * n[:, 2]
    return np.clip(v + .75 * np.clip(edge - .5, 0, 1), 0, 1) * (.03 + .97 * ao ** 2.0)


def folded(p, n, ao, edge):
    """Olive from the front and green from behind, as the light falls on it."""
    v = np.clip(.70 + .30 * (noise(p * .05, 5) - .5) + .22 * n[:, 1] + .6 * (edge - .5), 0, 1) * (.08 + .92 * ao ** 1.6)
    return .49 * v + .51 * (n[:, 2] > -.1)


def cupped(p, n, ao, edge):
    v = .62 + .25 * (noise(p * .03, 6) - .5) + .24 * n[:, 1] + .14 * n[:, 2] + .4 * np.clip(edge - .5, 0, 1)
    return np.clip(v, 0, 1) * (.06 + .94 * ao ** 1.5)


def sizzling(p, n, ao, edge):
    """White-hot in places along the line, peach between."""
    return np.clip(.1 + 1.5 * (noise(p * .02, 12) - .25), 0, 1)


MATERIALS = [
    Material([BROWN, MOSS], armour, gloss=lambda v: .40 + .26 * v, relief=.12, grain=.25),
    Material([np.vstack([GREEN, OLIVE]), np.vstack([GOLD, OLIVE])], folded, gloss=.3, relief=.4, grain=0),
    Material([GREEN, GOLD], cupped, gloss=.45, relief=.4, grain=.5),
    Material([RED] * 2, kit.level(kit.eye, .25, .62), glow=.35, gloss=.8, relief=0),
    Material([BROWN, MOSS], kit.level(kit.plate, 0, .2), gloss=.3),
    Material([YELLOW] * 2, kit.level(kit.wet, .3, .75), gloss=.6, relief=.3, grain=0),
    Material([GUT] * 2, kit.level(kit.wet, .12, .62), gloss=.5, relief=.3, grain=.2),
    Material([FIRE] * 2, kit.level(kit.bright, .3, .7), glow=1, gloss=kit.GLASS, relief=0),
    Material([VOLT] * 2, sizzling, glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("hunter", "The first game's Pfhor hunter", 5, RIG, parts, sequences(), MATERIALS, first=True,
             stays="The spark (5), the bolt (6) and its explosion (7) stay sprites.", detail=1.0, flash=(SHOT, (.12, 1.3, .14), 340)).main()
