"""The first game's Pfhor hunter, modelled after its sprites (its Shapes collection 5).

Stouter than the later hunter: brown shell in broad smooth pieces, green bellows at the
joints, pointed shells on the forearms and a gun with a red eye on the right shoulder.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import fighter1
import falls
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
BODY = Biped(pelvis=(0, 530, 0), chest=(0, 580, -6), head=(0, 790, 28), hip=(69, 496, 0), thigh=212, shin=214,
             shoulder=(135, 742, -14), upper=166, fore=150, fist=30, arm=ARM,
             more=SHOT.bones() | {"Shot2": (None, tuple(SHOT.at))} | kit.gore_bones(WOUND))
BASE = Skeleton(BODY.bones)
RIG = Skeleton(BODY.bones | {f"Arc{i}": (None, (0, 0, 0)) for i in range(ARCS)})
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


def outline(*points, round=5):
    """How far outside a rounded shape with these corners a point of the plane is; the corners go round against the clock."""
    q = np.array(points, np.float32)
    way = np.roll(q, -1, 0) - q
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    off = np.stack([way[:, 1], -way[:, 0]], 1)

    def f(u, v):
        d = np.stack([(u - a[0]) * n[0] + (v - a[1]) * n[1] for a, n in zip(q, off)])
        return round * np.log(np.exp(np.clip(d / round, -60, 12)).sum(0))
    return f


def forged(form, edge, thick=8, lip=5, keel=None):
    """A plate of a suit of armour, laid over a form. edge: how far outside its outline a point is; along it runs a rolled rim. keel: a ridge."""
    def f(p):
        e = edge(p)
        out = form(p) - thick - lip * np.exp(-((e + 6.5) / 5.5) ** 2) + .3 * lip * np.exp(-((e + 18) / 6) ** 2)
        if keel is not None:
            out = out - keel(p)
        return np.maximum(out, e).astype(np.float32)
    return f


# ---- shapes, for the creature's left; the right is mirrored ----

THIGH = plate([(520, 78, -2, 40, 40), (490, 76, 0, 50, 50), (440, 72, 3, 59, 54), (396, 70, 6, 61, 54), (346, 71, 8, 54, 51), (304, 71, 9, 43, 43), (270, 71, 8, 34, 35)], 1.7)
CUISSE = outline((82, 506), (6, 400), (13, 352), (30, 300), (112, 300), (128, 344), (136, 404), (124, 478), (106, 508))


def flank():
    """Bare flesh: hips, buttocks and the root of the thighs, under all the plates."""
    hips = union(ellipsoid((82, 60, 50), (0, 508, -4)), *[ellipsoid((44, 48, 38), (k * 38, 470, -20)) for k in (1, -1)], *[ellipsoid((50, 74, 44), (k * 64, 440, 4)) for k in (1, -1)],
                 ellipsoid((24, 46, 36), (0, 432, 2)), k=16)
    cleft = lambda p: -7 * np.exp(-(p[:, 0] / 6) ** 2) * smooth(-20, -40, p[:, 2]) * (p[:, 1] < 500)
    fold = lambda p: -4 * np.exp(-((p[:, 1] - 500 + 1.15 * np.abs(p[:, 0])) / 5) ** 2) - 3 * np.exp(-((p[:, 1] - 526 + 1.15 * np.abs(p[:, 0])) / 5) ** 2)
    return bump(hips, lambda p: cleft(p) + fold(p) + 2.5 * (noise(p * .04, 7) - .5))


def leg():
    """The flesh of the thigh, seen at the knee and where the plates part."""
    return tube([(74, 470, 0), (70, 400, 4), (70, 330, 6), K + [0, 6, -12]], [44, 44, 38, 27])


def thigh():
    """The cuisse: round the whole thigh, its upper edge along the groin, a ridge down the front."""
    ridge = lambda p: 7 * np.exp(-np.abs(p[:, 0] - 70) / 9) * (p[:, 2] > 0) * smooth(296, 330, p[:, 1])
    seam = lambda p: -6 * np.exp(-((p[:, 2] + 12) / 4) ** 2)
    return forged(THIGH, lambda p: CUISSE(p[:, 0], p[:, 1] + 10 * (p[:, 2] < -12)), thick=3, keel=lambda p: ridge(p) + seam(p))


def thigh_guard():
    """A second plate that wraps round the outside, its edge raised over the first."""
    side = outline((-34, 476), (-46, 420), (-30, 352), (6, 326), (34, 362), (46, 424), (34, 480), (0, 496), round=8)
    return forged(THIGH, lambda p: np.maximum(np.maximum(side(p[:, 2], p[:, 1]), 84 - p[:, 0]), CUISSE(p[:, 0] - 9, p[:, 1])), thick=9, lip=4)


def knee():
    """Bare folds of skin behind the knee, and the calf."""
    x, y, z = K
    back = tube([K + [0, 14, -14], K + [0, -14, -12], K + [0, -48, -12], K + [0, -110, -16], K + [0, -168, -4]], [27, 27, 32, 30, 19])
    return bump(back, lambda p: 4 * (np.abs(np.sin((p[:, 1] - y) * np.pi / 21)) - .5) * smooth(y - 60, y - 20, p[:, 1]))


def poleyn():
    """The knee cop: a ridged cap with a wing on the outside."""
    x, y, z = K
    cap = plate([(y + 44, x, z + 10, 24, 30), (y + 22, x, z + 14, 38, 46), (y, x, z + 18, 44, 55), (y - 22, x, z + 16, 38, 48), (y - 44, x, z + 12, 24, 32)], 1.45)
    face = outline((-44, y + 4), (-28, y - 24), (0, y - 40), (28, y - 24), (48, y + 4), (28, y + 27), (0, y + 36), (-28, y + 27))
    return forged(cap, lambda p: np.maximum(face(p[:, 0] - x, p[:, 1]), z - 4 - p[:, 2]), thick=2, lip=4)


def shin():
    """The greave: a great leaf-shaped plate, flared and pointed under the knee, with a sharp ridge down the front; open behind, over the calf."""
    x, y, _ = K
    form = plate([(y + 24, x + 2, 22, 34, 34), (y + 4, x + 2, 18, 45, 42), (y - 36, x + 3, 10, 54, 49), (y - 80, x + 3, 4, 51, 46), (y - 130, x + 1, 0, 39, 38), (y - 172, x, 0, 29, 31), (y - 186, x, 0, 26, 29)], 1.35)
    behind = ellipsoid((34, 92, 40), K + [0, -78, -48])
    top = lambda p: p[:, 1] - (y - 10 + .12 * (p[:, 2] - 20))
    return forged(form, lambda p: np.maximum(np.maximum(-behind(p), top(p)), y - 180 - p[:, 1]), thick=1, lip=4)


def calf():
    """The spur that sweeps back from the bare calf."""
    return chain([K + [0, -92, -30], K + [0, -112, -62], K + [0, -140, -94], K + [0, -168, -116]], [15, 11, 7, 2], 6)


def cuff():
    """A bright bell-shaped guard over the ankle."""
    x, y, z = F
    cup = plate([(y + 54, x, z + 4, 18, 20), (y + 40, x, z + 6, 31, 32), (y + 6, x, z + 9, 39, 42), (y - 26, x, z + 13, 43, 50)], 1.8)
    return cut(cup, box((90, 40, 90), F + [0, -70, 0], r=2), cone(F + [0, -60, 66], F + [0, 0, 60], 26, 8), k=3)


def foot():
    low = union(tube([F + [0, -20, -8], F + [0, -40, 26], F + [2, -54, 84]], [38, 36, 19]), ellipsoid((36, 24, 40), F + [2, -52, 40]), ellipsoid((30, 26, 26), F + [0, -48, -26]), k=12)
    lame = lambda p: -4 * np.exp(-((np.sin((p[:, 2] - F[2] + .3 * p[:, 1]) * np.pi / 25)) / .28) ** 2) * smooth(F[2] + 6, F[2] + 22, p[:, 2]) * smooth(4, 10, p[:, 1])
    return cut(bump(low, lame), box((90, 40, 200), (F[0], -40, F[2]), r=2), k=3)


def tasset():
    """The belly plate: broad under the breast, running down to a point that lies on the flesh between the thighs; a shorter one behind, and narrow bands round the waist."""
    front = plate([(384, 0, 8, 16, 36), (430, 0, 8, 40, 46), (470, 0, 9, 60, 54), (520, 0, 9, 80, 60), (572, 0, 8, 90, 62)], 1.7)
    back = plate([(404, 0, -8, 40, 50), (446, 0, -8, 58, 57), (490, 0, -6, 78, 58), (560, 0, -2, 86, 53)], 1.9)
    fore = outline((-84, 566), (-70, 518), (-38, 456), (0, 394), (38, 456), (70, 518), (84, 566))
    aft = outline((-78, 562), (-68, 510), (-36, 452), (0, 414), (36, 452), (68, 510), (78, 562))
    ridge = lambda p: 5 * np.exp(-np.abs(p[:, 0]) / 8)
    return union(forged(front, lambda p: np.maximum(fore(p[:, 0], p[:, 1]), 6 - p[:, 2]), thick=5, keel=ridge),
                 forged(back, lambda p: np.maximum(aft(p[:, 0], p[:, 1]), p[:, 2] + 8), thick=5))


def shoulder():
    """The pauldron: a cap that slopes off the neck, over two broad lames, each with a rolled edge."""
    out = []
    for high, low, grow in ((-90, 34, 8), (16, 58, 3), (40, 80, -2)):
        form = union(cone(S + [-34, 24, -2], S + [-6, 2, 0], 32, 44), cone(S + ARM * 6, S + ARM * 84, 43, 53), k=14)
        along = lambda p: (p - A(S, np.float32)) @ A(ARM, np.float32)
        ridge = lambda p: 5 * np.exp(-np.abs(p[:, 2] + 10) / 9) * smooth(-60, 0, along(p))
        out.append(forged(form, lambda p, high=high, low=low: np.maximum(high - along(p) - 14, along(p) - low), thick=grow, lip=4, keel=ridge))
    return union(*out)


def beside_gun(f):
    """The right pauldron makes room for the gun, or its cap would swing into the mouth with the arm."""
    return lambda p: np.maximum(f(p), np.linalg.norm((p - A(S)) * [0, 1, 1] + np.maximum(110 - p[:, :1], 0) * [2.2, 0, 0], axis=1) - 44 - 1.2 * np.maximum(p[:, 0] - 116, 0)).astype(np.float32)


def arm():
    """A bare arm: biceps, triceps, the knob of the elbow and a strong forearm, the skin in soft folds over the sinews."""
    ahead = A([0, 0, 1.0])
    f = union(tube([S + ARM * 50, E, W], [27, 24, 18]), ellipsoid((30, 54, 25), S + ARM * 108 + ahead * 13), ellipsoid((29, 58, 25), S + ARM * 100 - ahead * 15), ellipsoid((23, 20, 24), E - ahead * 6),
              ellipsoid((31, 58, 32), E + ARM * 50), k=12)
    along = lambda p: (p - A(S, np.float32)) @ A(ARM, np.float32)
    folds = lambda p: -4.5 * np.exp(-((np.sin((along(p) + 9 * np.sin(p[:, 2] * .05) + 7 * (noise(p * .03, 4) - .5)) * np.pi / 27)) / .3) ** 2)
    sinews = lambda p: 1.2 * np.sin(np.arctan2(p[:, 2] + 14, p[:, 0] - S[0] - ARM[0] * along(p)) * 7 + 2 * noise(p * .02, 5))
    return bump(f, lambda p: folds(p) + sinews(p))


def fist():
    """A bare fist round the grip inside the shell."""
    c = W + ARM * 20
    return union(ellipsoid((21, 27, 27), c), *[tube([c + [12, -4, z], c + [6, -25, z], c + [-14, -22, z]], [9, 9, 7], 3) for z in (-20, -7, 6, 19)], tube([c + [-8, 4, 24], c + [-16, -16, 22]], [9, 7], 3), k=4)


MIDDLE = E + ARM * 128 + OUT * 14
HALF = 224


KEEL = OUT
EDGE = np.cross(KEEL, ARM)


def on_leaf(p):
    q = p - A(MIDDLE, np.float32)
    return q @ A(ARM, np.float32), q @ A(EDGE, np.float32), q @ A(KEEL, np.float32)


def leaf_shape(p, inside=0):
    """A long shell round the forearm, pointed at both ends, a sharp keel outside. inside: how much smaller, for the room in it."""
    u, v, w = on_leaf(p)
    t = np.clip(1 - np.abs(u / HALF) ** 1.75, 0, 1)
    wide, high = np.maximum(82 * t + 1 - inside, 1), np.maximum(np.where(w > 0, 56, 50) * t + 1 - inside, 1)
    power = np.where(w > 0, 1.6, 2.0)
    return np.maximum((((np.abs(v) / wide) ** power + (np.abs(w) / high) ** power + 1e-6) ** (1 / power) - 1) * np.minimum(wide, high) * .8, np.abs(u) - HALF + 4 * inside)


def leaf():
    """The vambrace: three plates that overlap towards the hand, open on the inside only, where the arm goes in."""
    mouth = lambda u, v, w: (np.sqrt((v / 38) ** 2 + ((w + 62) / 60) ** 2 + ((u + 40) / 160) ** 2) - 1) * 36
    hollow = lambda p: np.minimum(leaf_shape(p, 12), mouth(*on_leaf(p)))

    def lames(p):
        u, v, w = on_leaf(p)
        out = 0
        for s in (u + 74 - .22 * np.abs(v), u + 20 - .3 * np.abs(v)):
            out = out - 5 * np.exp(-(s / 5) ** 2) + 6 * np.exp(-np.clip(s - 8, 0, None) / 18) * smooth(0, 9, s)
        rim = np.abs(np.sqrt(((u - 78) / 42) ** 2 + (v / 27) ** 2) - 1) * 27
        lip = mouth(u, v, w)
        return (out + 5 * np.exp(-(rim / 6) ** 2)) * (w > 0) + 4 * np.exp(-((lip - 6) / 5) ** 2) * (w < -10)
    slot = ellipsoid((30, 15, 40), (0, 0, 0))
    turned = lambda p: slot(np.stack([on_leaf(p)[0] - 78, on_leaf(p)[1], on_leaf(p)[2] - 54], 1))
    return cut(bump(leaf_shape, lames), hollow, turned, k=3)


def slot():
    """The red light in it."""
    return lambda p: (lambda u, v, w: (np.sqrt(((u - 78) / 27) ** 2 + (v / 13) ** 2 + ((w - 34) / 11) ** 2) - 1) * 11)(*on_leaf(p))


def trunk():
    """What lies under the breastplates: bands round the waist, and dark above."""
    hull = loft_y([(506, 76, 46, 0), (530, 80, 50, 0), (560, 80, 50, 1), (610, 82, 50, -6), (670, 90, 50, -14), (724, 102, 52, -19), (768, 92, 52, -21), (806, 58, 46, -16)], power=2.4)
    lame = lambda p: 5 * (1 - ((p[:, 1] - 520) / 22) % 1) * smooth(618, 606, p[:, 1]) - 4
    return bump(hull, lame)


def studs():
    """A row of pale studs on the collar, in a V over the breast."""
    return union(*[ellipsoid((5.5, 5.5, 5.5), (k * x, y, z)) for k in (1, -1) for x, y, z in ((9, 764, 48), (24, 776, 50), (38, 792, 46), (50, 808, 38))])


def cuirass():
    """Two great ridged breastplates that meet in the middle and end in a slanting edge above the belly; behind, two broad plates along the spine."""
    breast = union(*[plate([(540, k * 34, 30, 34, 20), (580, k * 44, 36, 46, 38), (630, k * 53, 36, 56, 52), (690, k * 60, 30, 63, 55), (740, k * 60, 20, 58, 46), (790, k * 46, 8, 38, 28)], 1.9) for k in (1, -1)])
    back = union(ellipsoid((92, 130, 50), (0, 690, -46)), ellipsoid((74, 44, 48), (0, 796, -38)), loft_y([(552, 78, 54, -4), (620, 82, 54, -10), (660, 88, 54, -14)], power=2.3), k=16)
    front = outline((2, 756), (2, 572), (30, 565), (68, 580), (98, 624), (120, 694), (114, 752), (74, 786), (26, 780), round=9)
    wing = outline((4, 772), (4, 612), (60, 606), (90, 630), (110, 700), (96, 770), (50, 806))
    out = [forged(breast, lambda p, k=k: np.maximum(front(k * p[:, 0], p[:, 1]), 4 - p[:, 2]), thick=5, lip=3.5) for k in (1, -1)]
    out += [forged(back, lambda p, k=k: np.maximum(wing(k * p[:, 0], p[:, 1]), p[:, 2] + 6), thick=5, lip=4) for k in (1, -1)]
    return union(*out)


def collar():
    """Dark folds round the neck, open in front."""
    neck = ringed(tube([(0, 742, -6), (0, 780, 8), (0, 812, 26)], [58, 50, 40]), unit([0, .8, .6]), 0, 20, 8)
    return union(neck, *[ellipsoid((17, 46, 22), (k * 54, 780, 28)) for k in (1, -1)], k=6)


AHEAD = -34  # how far the helmet is set back


def head():
    """A helmet: a smooth dome with a low comb, a ridged face plate over a blunt jaw, and a rolled edge at the neck."""
    dome = union(ellipsoid((38, 46, 50), (0, 858, 98)), ellipsoid((34, 36, 42), (0, 842, 72)), k=14)
    jaw = plate([(782, 0, 112, 9, 14), (800, 0, 111, 20, 26), (826, 0, 104, 31, 38), (850, 0, 100, 36, 44)], 1.5)
    cheeks = [ellipsoid((10, 26, 26), (k * 30, 820, 92)) for k in (1, -1)]

    def worked(p):
        x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
        comb = 4 * np.exp(-x / 5) * smooth(846, 866, y)
        brow = 3 * np.exp(-((y - 846 - .35 * x) / 4) ** 2) * (z > 86) - 4 * np.exp(-((y - 838 - .35 * x) / 3.4) ** 2) * (z > 90)
        slit = -4 * np.exp(-((x - 13 - .1 * (y - 800)) / 2.6) ** 2) * (y < 828) * (z > 108)
        hem = 4 * np.exp(-((y - 806 - .5 * (z - 70)) / 5) ** 2) * (z < 92)
        return comb + brow + slit + hem
    f = cut(bump(union(dome, jaw, *cheeks, k=6), worked), *[ellipsoid((8, 7, 12), at) for at in EYES], k=2)
    return place(f, at=(0, 0, AHEAD))


EYES = [(0, 852, 146), (-12, 834, 140), (12, 834, 140)]


def eyes():
    return union(*[ellipsoid((6.4, 5.8, 6), A(at) + [0, 0, AHEAD - 5]) for at in EYES])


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
        *two(thigh(), SHELL, "Thigh", voxel=4.4, keep=.18),
        *two(thigh_guard(), SHELL, "Thigh", voxel=4, keep=.16),
        *two(leg(), BELLOWS, "Thigh", voxel=5, keep=.1),
        *two(knee(), BELLOWS, "Shin", voxel=4.6, keep=.2),
        *two(poleyn(), SHELL, "Shin", voxel=3.4, keep=.2),
        *two(shin(), SHELL, "Shin", voxel=4.6, keep=.24),
        *two(calf(), CUFF, "Shin", voxel=4.4, keep=.24),
        *two(cuff(), CUFF, "Foot", voxel=4, keep=.22),
        *two(foot(), SHELL, "Foot", voxel=4.6, keep=.22),
        Part(flank(), BELLOWS, "Pelvis", voxel=4.8, keep=.18),
        Part(shoulder(), SHELL, "UArmL", voxel=4, keep=.2),
        Part(kit.mirrored(beside_gun(shoulder())), SHELL, "UArmR", voxel=4, keep=.2),
        *two(arm(), BELLOWS, arm_bones, voxel=4.2, keep=.3),
        *two(fist(), BELLOWS, "Hand", voxel=3.2, keep=.2),
        *two(leaf(), SHELL, "LArm", voxel=3.8, keep=.19),
        *two(slot(), EYE, "LArm", voxel=3.4, keep=.4),
        Part(trunk(), SHELL, TRUNK, voxel=5, keep=.16),
        Part(cuirass(), SHELL, "Chest", voxel=4, keep=.18),
        Part(studs(), CUFF, "Chest", voxel=2.6, keep=.2),
        Part(tasset(), SHELL, "Pelvis", voxel=4, keep=.18),
        Part(collar(), DARK, "Chest", voxel=5, keep=.24),
        Part(head(), SHELL, "Head", voxel=3.2, keep=.24),
        Part(eyes(), EYE, "Head", voxel=2.2, keep=.4),
        Part(gun(), SHELL, "Chest", voxel=4, keep=.24),
        Part(hose(), SHELL, "Chest", voxel=4, keep=.3),
        Part(pit(), DARK, "Chest", voxel=4, keep=.1),
        Part(lens(), EYE, "Chest", voxel=2.8, keep=.4),
        *[Part(place(clot(i) if i in LOW else spatter(i), at=WOUND), GORE, f"Gore{i}", voxel=7, keep=.2, scene=False) for i in range(5)],
        *[Part(place(fighter1.guts(i), at=A(WOUND) - (0, 672, -22)), GORE, f"Gore{i}", voxel=6, keep=.2, scene=False) for i in (2, 3)],
        Part(kit.splat(1.6, rx=-90), GORE, kit.twins("Splash"), scene=False),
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
             knee_l=(.12, 0, 1), knee_r=(-.12, 0, 1), hand_l=(200, 408, 34), hand_r=(-203, 408, 28), elbow_l=(1, 0, -.25), elbow_r=(-1, 0, -.25))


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
    w["Pelvis"] = (q @ back, q @ A([0, 98, 60.0]))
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
                        ("Head", turn(-20, 30, 15), (10, 40, 210)), ("UArmL", shell_up(1, (.5, 0, .87)), (170, 56, -150)), ("UArmR", shell_up(-1, (-.3, 0, .95)), (-230, 56, -110)),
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


def soft(keys):
    return shocked(kit.play(BASE, pose(**STAND), keys, 5), 1)


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    ways = falls.Body(RIG, mesh, BODY, lambda **k: shocked([pose(**k)], 1)[0], loose=["Arc"]).ways(REEL, soft) + [falls.turned_over(RIG, soft, shocked(dying_soft(), 1))]
    burst = falls.scattered(RIG, sequences()[2][1], ("Head", "UArmL", "UArmR", "ShinL", "ThighR", "Gore2", "Gore3"))
    return {1: ways, 8: falls.last_of(ways), 2: burst, 9: falls.last_of(burst)}


def sequences():
    stand = pose(**STAND)
    out = {0: ("running", run()), 1: ("dying (soft)", soft(dying_soft())), 2: ("dying (hard)", kit.play(BASE, stand, dying_hard(), 4)),
            3: ("standing", [stand]), 4: ("firing", [fire(f, b) for f, b in ((.5, 0), (.8, .1), (.95, .3), (1, 1), (1, .9), (.7, .6), (.3, .3), (0, .1))]),
            8: ("dead (soft)", [lying()] * 4), 9: ("dead (hard)", [remains()] * 2)}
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
    """Polished metal: pale where it faces up and forward, with rubbed bright rims and ridges, and black in the seams."""
    v = .54 + .10 * (noise(p * .012, 1) - .5) + .05 * (noise(p * A([.05, .012, .05], np.float32), 2) - .5) + .22 * n[:, 1] + .12 * n[:, 2]
    return np.clip(v + .9 * np.clip(edge - .5, 0, 1), 0, 1) * (.03 + .97 * ao ** 1.9)


def folded(p, n, ao, edge):
    """Bare skin: olive from the front and green from behind, as the light falls on it."""
    v = np.clip(.64 + .34 * (noise(p * .035, 5) - .5) + .12 * (noise(p * .13, 6) - .5) + .16 * n[:, 1] + .5 * (edge - .5), 0, 1) * (.10 + .90 * ao ** 1.5)
    return .49 * v + .51 * (n[:, 2] + .7 * (noise(p * .045, 8) - .5) > -.15)


def cupped(p, n, ao, edge):
    v = .62 + .25 * (noise(p * .03, 6) - .5) + .24 * n[:, 1] + .14 * n[:, 2] + .4 * np.clip(edge - .5, 0, 1)
    return np.clip(v, 0, 1) * (.06 + .94 * ao ** 1.5)


def sizzling(p, n, ao, edge):
    """White-hot in places along the line, peach between."""
    return np.clip(.1 + 1.5 * (noise(p * .02, 12) - .25), 0, 1)


MATERIALS = [
    Material([BROWN, MOSS], armour, gloss=lambda v: .58 + .30 * v, grain=.3, even=True),
    Material([np.vstack([GREEN, OLIVE]), np.vstack([GOLD, OLIVE])], folded, gloss=.34, relief=.5, grain=.35),
    Material([GREEN, GOLD], cupped, gloss=.45, relief=.4, grain=.5),
    Material([RED] * 2, kit.level(kit.eye, .25, .62), glow=.35, gloss=.8, relief=0),
    Material([BROWN, MOSS], kit.level(kit.plate, 0, .2), gloss=.3),
    Material([YELLOW] * 2, kit.level(kit.wet, .3, .75), gloss=.6, relief=.3, grain=0),
    Material([GUT] * 2, kit.level(kit.wet, .12, .62), gloss=.5, relief=.3, grain=.2),
    Material([FIRE] * 2, kit.level(kit.bright, .3, .7), glow=1, gloss=kit.GLASS, relief=0),
    Material([VOLT] * 2, sizzling, glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("hunter", "The first game's Pfhor hunter", 5, RIG, parts, sequences(), MATERIALS, others=others, first=True,
             stays="The spark (5), the bolt (6) and its explosion (7) stay sprites.", detail=1.0, flash=(SHOT, (.06, .8, .08), 180)).main()
