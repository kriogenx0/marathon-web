"""The hulk of the first game, a drinniol, modelled after its sprites (Shapes collection 15).

A pixel is 10 units. Bent and heavy: pale hide with slabs of dark red muscle on the chest, back and shoulders, a
head that hangs in front with one green eye between two lobes, and claws of bone. Its blood is blue-green."""
import numpy as np

import fighter1
import hunter1
import falls
import kit
from fighter1 import ramp
from kit import A, Biped, Creature, Material, chain, fold, loft_y, noise, put_away, sides, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, bump, cone, cut, ellipsoid, place, union

HIDE, SLAB, EYE, CLAW, DARK, GORE = range(6)

# ---- bones ----

ANKLE, THIGH, SHIN = 66, 262, 224
HIP = ANKLE + THIGH + SHIN
UP = HIP - 455  # the body was measured with its hips at 455
ARM = unit([.78, -.62, .05])  # held away from the body, so that it doesn't darken the skin
WOUND = (0, 640 + UP, 150)
SKULL = A([0, 752 + UP, 292.0])
BIG = .90  # the head's size
TILT = -26
MOUTH = SKULL + turn(TILT) @ A([0, -150, 40.0])
DRIPS = [f"Drip{i:02}" for i in range(9)]
MORE = kit.gore_bones(WOUND) | {"Flap": ("Pelvis", (0, 440 + UP, 96)), "Pour": (None, tuple(MOUTH)), "Pour2": (None, tuple(MOUTH))}
BODY = Biped(pelvis=(0, HIP, -60), chest=(0, HIP + 90, -40), head=(0, 830 + UP, 120), hip=(108, HIP, -92), thigh=THIGH, shin=SHIN, shoulder=(292, 806 + UP, 6), upper=226, fore=206, fist=60, arm=ARM, more=MORE)
BASE = Skeleton(BODY.bones)
RIG = Skeleton(BODY.bones | {n: (None, tuple(MOUTH)) for n in DRIPS})
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]


def bend(one, two):
    """Two joints in one skin, as at knee and ankle. two: the fold further out, and from where along its axis it counts."""
    far, way, start = two

    def f(p):
        a, b, u = one(p)
        c, d, v = far(p)
        out = p @ A(way, float) > start
        return [y if o else x for x, y, o in zip(a, c, out)], [y if o else x for x, y, o in zip(b, d, out)], np.where(out, v, u)
    return f


LEG = bend(fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 55, -K[1] + 45), (fold("ShinL", "FootL", (0, -1, 0), -F[1] - 45, -F[1] + 25), (0, -1, 0), -K[1] + 70))
ARMS = bend(fold("UArmL", "LArmL", ARM, E @ ARM - 44, E @ ARM + 44), (fold("LArmL", "HandL", ARM, W @ ARM - 34, W @ ARM + 26), ARM, E @ ARM + 80))
CAP = lambda p: (["Chest"] * len(p), ["UArmL"] * len(p), np.full(len(p), .2))
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 490 + UP, 600 + UP)
LOIN = fold("Pelvis", "Flap", (0, -1, 0), -470 - UP, -360 - UP)


def up(x, y, z):
    return A([x, y + UP, z], float)


def sinew(f, high=4.0, seed=0, fine=1.0):
    """Muscle under the skin."""
    return bump(f, lambda p: high * 2 * (noise(p * [.026 * fine, .012 * fine, .026 * fine], seed) - .5) + high * .8 * (noise(p * .05 * fine, seed + 1) - .5))


# ---- shapes, for the creature's left; the right is mirrored ----

HULL = loft_y([(y + UP, x, z, at) for y, x, z, at in ((372, 74, 78, -70), (430, 122, 108, -62), (500, 156, 128, -48), (580, 196, 150, -16), (680, 234, 172, 8), (780, 262, 180, 10), (850, 256, 172, 6), (895, 206, 140, 6), (930, 112, 80, 6))], power=2.2)


def trunk():
    """The hide under the muscles, and the hump over the shoulders."""
    hump = union(ellipsoid((226, 130, 190), up(0, 842, 24)), ellipsoid((120, 86, 110), up(0, 838, 130)), k=40)
    return sinew(union(HULL, hump, k=26), 4, 3)


def neck():
    return bump(tube([up(0, 830, 60), up(0, 818, 170), up(0, 774, 262)], [104, 76, 58]), lambda p: 4 * np.sin(p[:, 2] * .12 - p[:, 1] * .05))


def breast():
    """A great slab on each side: broad at the shoulder, and down to the middle, where the two nearly meet."""
    out = [bump(place(ellipsoid((116, 154, 88), (0, 0, 0)), at=up(k * 140, 700, 128), rz=-34 * k, ry=14 * k), lambda p: 6 * smooth(620 + UP, 800 + UP, p[:, 1])) for k in (1, -1)]
    return bump(union(*out, k=2), lambda p: 4 * (noise(p * [.05, .015, .05], 8) - .5))


def round_(d, wide):
    """Rises from 0 at an edge to 1 at this distance from it, like the edge of a cushion."""
    return np.sqrt(np.clip(1 - (1 - np.clip(d / wide, 0, 1)) ** 2, 0, 1))


def fold_lines(p):
    """How far it is to the next fold of the belly: they hang in a V."""
    t = p[:, 1] - UP - .30 * np.abs(p[:, 0]) - .0009 * p[:, 0] ** 2
    return np.min([np.abs(t - line) for line in (396, 448, 512)], axis=0), t


def belly():
    """Folds of muscle under the slabs."""
    def out(p):
        d, t = fold_lines(p)
        return (10 + 14 * round_(d, 30)) * round_(p[:, 2] + 6, 50) * round_(t - 390, 30) * round_(632 + UP - p[:, 1], 70) - 5
    f = both(bump(HULL, out), lambda p: np.maximum(np.maximum(396 - fold_lines(p)[1], p[:, 1] - 640 - UP), -8 - p[:, 2]) * .8)
    f.haste = 4
    return f


def groove_lines(p):
    x, y = np.abs(p[:, 0]), p[:, 1] - UP + .00055 * p[:, 0] ** 2
    return np.min([x, np.abs(y - 552), np.abs(y - 748), np.abs(y - 463) + 3], axis=0), y


def quilt(p):
    """The muscles of the back: three rows with thin grooves between them, thick in the middle of each."""
    d, y = groove_lines(p)
    side = np.interp(y, [300, 356, 456, 475, 545, 560, 640, 740, 760, 860, 900], [-20, 8, 150, 182, 192, 216, 256, 268, 296, 306, 262]) - np.abs(p[:, 0])
    rows = np.min([np.abs(y - 552), np.abs(y - 748), np.abs(y - 463), np.abs(y - 905)], axis=0)
    side = side - 40 * (1 - round_(rows, 80))  # every slab ends in a lobe
    rim = round_(side, 60) * round_(908 - y - .0007 * p[:, 0] ** 2, 60) * round_(-p[:, 2] - 24 - .16 * np.abs(p[:, 0]), 60)
    return 38 * rim * (.55 + .45 * round_(d, 46)) - 9


def back():
    muscle = bump(HULL, quilt)
    f = bump(both(muscle, lambda p: np.maximum(p[:, 2] + 24 + .16 * np.abs(p[:, 0]), p[:, 1] - 906 - UP + .0012 * p[:, 0] ** 2)), lambda p: 3 * (noise(p * [.02, .05, .02], 12) - .5))
    f.haste = 4
    return f


def cap():
    """It slopes from the hump down over the arm."""
    return bump(place(ellipsoid((130, 92, 98), (0, 0, 0)), at=S + [-14, 0, 0], rz=-32), lambda p: 5 * (noise(p * [.05, .015, .05], 9) - .5))


def loin():
    """From the belly down between the legs, drawn out to a long strap."""
    ys = A([88, 106, 200, 300, 380, 430, 470, 492, 506]) + UP
    half = A([16, 38, 41, 46, 66, 100, 146, 178, 172])
    mid = A([98, 98, 96, 92, 86, 78, 62, 54, 48])

    def f(p):
        y = p[:, 1]
        w, z = np.interp(y, ys, half), np.interp(y, ys, mid)
        thick = 22 + 14 * smooth(330 + UP, 460 + UP, y)
        bow = 52 * (p[:, 0] / 150) ** 2
        e = np.sqrt(np.sqrt((p[:, 0] / w) ** 4 + ((p[:, 2] - z + bow) / thick) ** 4))
        return np.maximum((e - 1) * thick * .8, np.maximum(ys[0] - y, y - ys[-1]) * .8)
    f = bump(f, lambda p: 4 * np.exp(-(p[:, 0] / 6) ** 2) * (p[:, 1] < 420 + UP) - 3 * np.sin(np.abs(p[:, 0]) * .14) * smooth(400 + UP, 200 + UP, p[:, 1]))
    f.haste = 2
    return f


def leg():
    """A thick thigh slung back, a pinched knee, and a shin that widens like a bell down to two toes and a heel."""
    thigh = union(place(ellipsoid((99, 126, 100), (0, 0, 0)), at=H + [12, -64, -8], rx=-6), cone(H + [0, -20, 0], K, 90, 60), k=26)
    shin = union(cone(K, F + [0, 20, 0], 56, 96), ellipsoid((82, 74, 80), (K + F) / 2 + [2, 10, -6]), k=20)
    bell = union(cone(F + [0, 64, 0], F + [0, -14, 4], 86, 106), ellipsoid((116, 84, 128), F + [4, -24, 2]), k=26)
    toes = [ellipsoid((44, 44, 60), F + [4 + x, -26, 110]) for x in (-46, 46)]
    cleft = tube([F + [4, 30, 150], F + [4, -70, 160]], [16, 22])
    f = union(union(thigh, shin, k=14), cut(union(bell, *toes, ellipsoid((40, 38, 46), F + [0, -34, -112]), k=18), cleft, k=14), k=22)
    return sinew(both(f, lambda p: -p[:, 1] + 2), 7, 5)


def toe_claws():
    front = [chain([F + [4 + x, -12, 124], F + [4 + x * 1.10, -4, 168], F + [4 + x * 1.16, -28, 206], F + [4 + x * 1.18, -60, 224]], [34, 37, 26, 6], 5) for x in (-46, 46)]
    return both(union(*front, chain([F + [0, -30, -126], F + [0, -38, -166], F + [0, -60, -190]], [28, 21, 4], 4)), lambda p: -p[:, 1] + 1)


FINGERS = [(-37, 28), (39, 6)]


def arm():
    """Long and knotted, thickest in the forearm, with a hand that is little more than knuckles."""
    high = union(cone(S + ARM * 26 - [0, 16, 0], E, 62, 57), ellipsoid((62, 96, 64), S + ARM * 112 + [2, -6, 10]), k=30)
    low = union(cone(E, W, 58, 54), ellipsoid((66, 112, 66), E + ARM * 92 + [4, 0, 2]), k=30)
    palm = W + ARM * 44
    joints = [chain([palm + [x * .7, 0, z * .6], palm + ARM * 40 + [x * 1.05, 0, z]], [44, 38], 8) for x, z in FINGERS]
    thumb = chain([palm + [-20, 0, -14], palm + ARM * 30 + [-34, 0, -36]], [32, 26], 8)
    fist = union(cone(W - ARM * 10, palm, 47, 56), ellipsoid((68, 50, 58), palm + ARM * 6), *joints, thumb, k=9)
    return sinew(union(union(high, low, k=26), fist, k=16), 5, 7, 1.1)


def claws():
    palm = W + ARM * 44
    out = [chain([palm + ARM * 44 + [x * 1.1, 0, z], palm + ARM * 78 + [x * 1.2, 0, z + 10], palm + ARM * 116 + [x * 1.18, 0, z + 12], palm + ARM * 146 + [x * 1.06, 0, z + 4]], [29, 31, 23, 5], 6) for x, z in FINGERS]
    return union(*out, chain([palm + ARM * 36 + [-36, 0, -40], palm + ARM * 58 + [-39, 0, -45], palm + ARM * 84 + [-34, 0, -40]], [23, 19, 4], 5))


def skull(f):
    return place(f, at=SKULL, rx=TILT, scale=BIG)


def visor():
    """A drop of green glass: it hangs, with its long point at the top."""
    return tube([(0, 64, 37), (0, 42, 45), (0, 14, 49), (0, -16, 48), (0, -42, 41)], [2, 11, 22, 31, 30])


def cowl():
    """What the lobes sit on: dark, a pointed arch over the eye, and narrow at the chin."""
    f = loft_y([(-156, 14, 18, 6), (-122, 40, 36, 0), (-86, 57, 50, -8), (-46, 68, 57, -13), (0, 72, 57, -16), (50, 64, 54, -16), (100, 48, 42, -6), (138, 24, 22, 8), (158, 6, 8, 14)], power=2.0)
    return skull(bump(f, lambda p: 4 * (noise(p * .04, 14) - .5)))


def lobes():
    """Two petals, one on each side of the eye, that lean together over it and end in the round below it."""
    # up, how far out, half as wide, half as deep, how far forward
    rows = A([(138, 11, 5, 8, 26), (126, 18, 15, 26, 18), (90, 35, 24, 48, 9), (44, 49, 28, 59, 5), (0, 57, 27, 61, 2), (-30, 60, 25, 51, -3), (-52, 61, 17, 31, -8), (-62, 61, 5, 9, -8)], float)
    one = loft_y([(y, w, d, z) for y, _, w, d, z in rows])

    def f(p):
        q = p.copy()
        q[:, 0] = np.abs(p[:, 0]) - np.interp(p[:, 1], rows[::-1, 0], rows[::-1, 1])
        return np.maximum(one(q), 1.5 - np.abs(p[:, 0]))
    return skull(bump(f, lambda p: 3 * (noise(p * .03, 14) - .5)))


def jaws():
    """Blunt feelers round the mouth, close to the chin: a short one, a long one, and one in the middle."""
    pads = [((56, -86, 22), (12, 23, 16), 12), ((33, -127, 26), (17, 33, 20), 24)]
    out = [place(ellipsoid(size, (0, 0, 0)), at=(k * x, y, z), rz=-k * lean) for (x, y, z), size, lean in pads for k in (1, -1)]
    return skull(union(*out, ellipsoid((9, 27, 14), (0, -143, 30)), k=2))


# ---- blood ----

def pour():
    """It runs from the mouth to the floor and on below it: a thick strand with thinner ones around it."""
    r = np.random.RandomState(3)
    strands = []
    for x, z, fat in ((0, 4, 19), (-44, 10, 11), (38, -10, 14), (16, 34, 8), (-22, -30, 9), (64, 14, 6)):
        ys = np.arange(20, -900, -60)
        line = [(x * (1 - .12 * i) + r.uniform(-5, 5), y, z + r.uniform(-5, 5)) for i, y in enumerate(ys[:6])] + [(x * .8 + r.uniform(-7, 7), y, z * .9 + r.uniform(-6, 6)) for y in ys[6:]]
        strands.append(tube(line, [fat * r.uniform(.6, 1.4) for _ in line], 3))
    return place(union(*strands, k=7), at=MOUTH)


def level_pour(f):
    """swell() turns what it holds; this turns it back, with its length up."""
    m = kit.aim([0, 1, 0], [0, 0, 1], (0, 1, 0), [.3, .2, 1])
    return lambda p: f((p - A(MOUTH, np.float32)) @ A(m.T, np.float32) + A(MOUTH, np.float32))


def drip(i):
    r = np.random.RandomState(40 + i)
    fat = r.uniform(12, 24)
    return union(ellipsoid((fat, fat * 1.5, fat), MOUTH), chain([MOUTH, MOUTH + [r.uniform(-4, 4), fat * 2.4, 0], MOUTH + [0, fat * 4.6, 0]], [fat * .8, fat * .4, 1.5], 5))


# Where the blood runs over its back and down its front, each from where it wells up, with how wide it starts.
BEHIND = [([(6, 900), (-8, 820), (8, 740), (-6, 650), (8, 560), (0, 470), (10, 420)], 13), ([(0, 852), (70, 838), (128, 800), (150, 752)], 9), ([(-4, 836), (-60, 846), (-140, 812), (-196, 770)], 9),
          ([(6, 742), (80, 734), (150, 700), (214, 640)], 9), ([(-4, 730), (-70, 742), (-128, 716), (-150, 650), (-140, 600)], 9), ([(4, 600), (60, 566), (120, 556), (150, 500)], 8), ([(0, 590), (-70, 560), (-110, 500)], 8)]
BEFORE = [([(176, 790), (166, 720), (120, 640), (70, 588), (40, 540)], 9), ([(150, 640), (170, 580), (120, 540)], 7), ([(-190, 760), (-160, 690), (-128, 630), (-60, 580), (-30, 530), (-14, 470)], 9), ([(-130, 630), (-170, 590), (-150, 545)], 7)]


def rivulets(heights, world, lines, seed, deep):
    """Blood that finds its way over the chest: each line in the chest's own x and y, laid on the skin as the body lies in the room."""
    g = np.random.RandomState(seed)
    r, at = world["Chest"]
    out = []
    for line, fat in lines:
        line = A(line, float)
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        s = np.arange(0, far[-1], 11.0)
        way = np.stack([np.interp(s, far, line[:, k]) for k in (0, 1)], 1) + np.cumsum(g.uniform(-3.2, 3.2, (len(s), 2)), 0)
        room = [(r @ (up(x, y, deep) - J["Chest"]) + at)[[0, 2]] for x, y in way]
        on = [A([x, heights(A([x, z])) + 1, z]) for x, z in room]
        on = [q for i, q in enumerate(on) if i == 0 or abs(q[1] - on[i - 1][1]) < 40]
        out.append(tube(on, list(fat * np.linspace(1.15, .6, len(on)) * g.uniform(.75, 1.3, len(on))), 3))
        out += [ellipsoid((fat * 1.3,) * 3, on[-1]), ellipsoid((fat * 1.7, fat, fat * 1.7), on[0])]
        for i in range(4, len(on) - 3, 6):  # drops that ran off beside it
            k = on[i] + [g.uniform(-34, 34), 0, g.uniform(-34, 34)]
            out.append(ellipsoid((fat * .8,) * 3, [k[0], heights(k[[0, 2]]), k[2]]))
    return union(*out, k=3)


def onto(world, name, f):
    """Turns a shape in the room into one on a bone, as the bone lies in this pose."""
    r, at = world[name]
    return lambda p: f(((p - J[name]) @ r.T + at).astype(np.float32))


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    chest = [Part(trunk(), HIDE, TRUNK, voxel=8, keep=.2), Part(back(), SLAB, TRUNK, voxel=7, keep=.2), Part(breast(), SLAB, TRUNK, voxel=6.5, keep=.2), Part(belly(), SLAB, TRUNK, voxel=6, keep=.22)]
    down = pose(**DOWN)
    over = kit.Heights(RIG, down, chest)
    supine = pose(**{**STAND, "hips": turn(-90), "chest": turn(-90), "head": turn(-90)})
    before = kit.Heights(RIG, supine, chest)
    return chest + [
        Part(neck(), DARK, "Head", voxel=7, keep=.2),
        Part(loin(), SLAB, LOIN, voxel=5.5, keep=.24),
        *two(cap(), SLAB, CAP, voxel=6.5, keep=.2),
        *two(leg(), HIDE, LEG, voxel=7, keep=.2),
        *two(toe_claws(), CLAW, "Foot", voxel=4.6, keep=.22),
        *two(arm(), HIDE, ARMS, voxel=6, keep=.2),
        *two(claws(), CLAW, "Hand", voxel=4.4, keep=.24),
        Part(cowl(), DARK, "Head", voxel=5, keep=.22),
        Part(lobes(), HIDE, "Head", voxel=4.0, keep=.36),
        Part(skull(visor()), EYE, "Head", voxel=3.0, keep=.5),
        Part(jaws(), HIDE, "Head", voxel=3.4, keep=.5),
        Part(onto(down, "Chest", rivulets(over, down, BEHIND, 21, -205)), GORE, "Gore2", voxel=5, keep=.24, scene=False),
        Part(onto(supine, "Chest", rivulets(before, supine, BEFORE, 22, 150)), GORE, "Gore3", voxel=5, keep=.24, scene=False),
        Part(level_pour(pour()), GORE, kit.twins("Pour"), voxel=6.5, keep=.16, scene=False),
        *[Part(drip(i), GORE, n, voxel=6, keep=.2, scene=False) for i, n in enumerate(DRIPS)],
        Part(hunter1.wide(fighter1.pool(), 1.5), GORE, kit.twins("Puddle"), voxel=8, keep=.14, scene=False),
    ]


# ---- poses ----

STAND = dict(pelvis=(0, 455, -60), hips=turn(), chest=turn(), head=turn(), foot_l=(224, 0, 4), foot_r=(-224, 0, 4), toes_l=turn(0, 14), toes_r=turn(0, -14),
             knee_l=(.35, 0, 1), knee_r=(-.35, 0, 1), hand_l=(410, 356, 56), hand_r=(-410, 356, 56), elbow_l=(1, 0, -.35), elbow_r=(-1, 0, -.35), flap=turn())


def pose(flap=None, pour=0.0, runs=False, **body):
    """pour: how thick the blood runs from its mouth. runs: whether it runs over its back."""
    w = BODY.pose(RIG, **body)
    kit.scatter(RIG, w)
    for n in DRIPS:
        w[n] = kit.AWAY
    r, at = w["Pelvis"]
    w["Flap"] = (turn() if flap is None else flap, at + r @ (J["Flap"] - J["Pelvis"]))
    if pour:
        r, at = w["Head"]
        kit.swell(w, "Pour", "Pour2", at + r @ (MOUTH - J["Head"]), (0, 1, 0), pour)
    else:
        put_away(RIG, w, "Pour", "Pour2")
    if runs:
        r, at = w["Chest"]
        for n in ("Gore2", "Gore3"):
            w[n] = (r, at + r @ (J[n] - J["Chest"]))
    return w


def walk():
    """It rolls along with bent arms, and the strap swings between its legs."""
    contact = dict(foot_l=(206, 0, 118), toes_l=turn(-3, 8), foot_r=(-206, 34, -170), toes_r=turn(20, -8), pelvis=(-10, 440, -60))
    passing = dict(foot_l=(212, 0, -30), toes_l=turn(0, 10), foot_r=(-200, 96, -50), toes_r=turn(14, -10), pelvis=(22, 458, -60))
    legs = [contact, passing]
    keys = []
    for side in (1, -1):
        for i, a in enumerate(legs):
            swing = side * (1 if i == 0 else .15)
            if side < 0:
                a = {**{k.replace("_l", "_x").replace("_r", "_l").replace("_x", "_r"): (tuple(A(v) * [-1, 1, 1]) if np.ndim(v) == 1 else np.diag([-1, 1, 1]) @ v @ np.diag([-1, 1, 1])) for k, v in a.items()}}
            keys.append({**STAND, **a, "hips": turn(3, 7 * swing, 2 * side), "chest": turn(5, -9 * swing, -3 * side), "head": turn(2, -3 * swing), "flap": turn(-9 * swing * side, 0, -5 * side),
                         "hand_l": (408, 362 + 50 * abs(swing), 56 - 220 * swing), "hand_r": (-408, 362 + 50 * abs(swing), 56 + 220 * swing), "elbow_l": (1, 0, -.6), "elbow_r": (-1, 0, -.6)})
    return [pose(**kit.between(keys[i], keys[(i + 1) % 4], u)) for i in range(4) for u in (0, .33, .67)]


COCK = {**STAND, "chest": turn(2, 8), "head": turn(0, -6), "hand_r": (-570, 690, 330), "elbow_r": (-1, .4, -.4), "hand_l": (420, 352, 10)}
HIGH = {**COCK, "chest": turn(-4, 16, -4), "head": turn(4, -10), "hand_r": (-560, 960, 190), "elbow_r": (-1, -.7, .1), "hand_l": (450, 356, -20)}
BLOW = {**COCK, "pelvis": (0, 446, -40), "chest": turn(8, -14), "head": turn(-3, 8), "hand_r": (-225, 560, 400), "elbow_r": (-1, .1, .1), "hand_l": (446, 356, -50)}
PAST = {**BLOW, "pelvis": (0, 440, -40), "hips": turn(3, -6), "chest": turn(12, -24), "head": turn(-4, 14), "hand_r": (-90, 330, 330), "elbow_r": (-1, 0, .3), "hand_l": (414, 356, -120), "foot_l": (212, 0, 100), "foot_r": (-218, 24, -130), "toes_r": turn(16, -14)}


def strike():
    """The right arm goes out, up and comes down across: two poses for a tick."""
    out = []
    for a, b, share in ((STAND, COCK, (.45, .8, 1)), (COCK, HIGH, (.4, .75, .95, 1)), (HIGH, BLOW, (.3, .8, 1)), (BLOW, PAST, (.35, .7, .9, 1))):
        out += [pose(**kit.between(a, b, u)) for u in share]
    return out


REEL = {**STAND, "pelvis": (30, 415, -220), "hips": turn(14, -8, 10), "chest": turn(24, -16, 22), "head": turn(16, -12, 12), "foot_l": (400, 0, -170), "toes_l": turn(0, 34), "knee_l": (.7, 0, 1),
        "foot_r": (-90, 120, -370), "toes_r": turn(74, -4), "knee_r": (0, -.6, 1), "hand_r": (-440, 74, 200), "elbow_r": (-1, .2, -.4), "hand_l": (430, 600, 170), "elbow_l": (1, -.6, -.5), "flap": turn(-6, 0, -26)}
DOWN = {**STAND, "pelvis": (0, 330, -220), "hips": turn(20), "chest": turn(35), "head": turn(10), "foot_l": (190, 124, -372), "foot_r": (-190, 124, -372), "toes_l": turn(80), "toes_r": turn(80),
        "knee_l": (.2, -.6, 1), "knee_r": (-.2, -.6, 1), "hand_l": (420, 70, 210), "hand_r": (-420, 70, 210), "elbow_l": (1, .2, -.5), "elbow_r": (-1, .2, -.5), "flap": turn(4)}
FLAT = {**STAND, "pelvis": (0, 290, -190), "hips": turn(62, -6), "chest": turn(96, -10), "head": turn(20, 0, 78), "foot_l": (220, 124, -390), "foot_r": (-220, 124, -390), "toes_l": turn(84), "toes_r": turn(84),
        "knee_l": (.6, -.5, 1), "knee_r": (-.6, -.5, 1), "hand_l": (440, 50, 230), "hand_r": (-440, 50, 250), "elbow_l": (.7, 1, -.3), "elbow_r": (-.7, 1, -.3), "flap": turn(-50)}


def lying(yaw=0.0):
    """On its knees and its face, in the pool that ran out of its mouth."""
    w = pose(runs=True, **FLAT)
    q = turn(yaw=yaw)
    w = {n: (q @ r, q @ at) if kit.there((r, at)) else (r, at) for n, (r, at) in w.items()}
    w["Puddle"] = w["Puddle2"] = (q, q @ A([0, 0, 250.0]))
    return w


def fall():
    """It drops to one knee, then to both and its hands, and falls on its face."""
    return [pose(runs=True, **REEL), pose(runs=True, **DOWN), lying()]


def dying(keys, ticks=7):
    """All the while it retches blood."""
    poses = kit.play(BASE, pose(**STAND), keys, ticks, gush=(2, 3))
    last = len(poses) - 1
    out = []
    for i, w in enumerate(poses):
        w = dict(w)
        t = i / last
        r, at = w["Head"]
        mouth = at + r @ (MOUTH - J["Head"])
        thick = float(smooth(.08, .24, t) * (1 - smooth(.80, .93, t)))
        if thick > .05:
            kit.swell(w, "Pour", "Pour2", mouth, (0, 1, 0), .25 + .75 * thick)
        else:
            put_away(RIG, w, "Pour", "Pour2")
        if t < .06:
            put_away(RIG, w, "Gore2", "Gore3")
        for k, n in enumerate(DRIPS):
            u = (t * 3.2 + k / len(DRIPS)) % 1  # each falls again and again, faster and faster
            y = mouth[1] - 30 - 900 * u * u
            w[n] = (turn(0, 50 * k), A([mouth[0] + 34 * np.sin(k * 2.4), y, mouth[2] + 26 * np.cos(k * 2.4)])) if .1 < t < .92 and y > 14 else kit.AWAY
        out.append(w)
    return out


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    def bleeding(gores=None, **body):
        w = pose(runs=True, **{**body, "flap": body["hips"]})
        if gores == "lie":  # in the pool that ran out of its mouth
            r, at = w["Head"]
            w["Puddle"] = w["Puddle2"] = (turn(), (at + r @ (MOUTH - J["Head"])) * [1, 0, 1])
        return w

    body = falls.Body(RIG, mesh, BODY, bleeding, loose=[*DRIPS, "Pour"])
    ways = body.ways(REEL, lambda keys: dying(keys, 5)) + [falls.turned_over(RIG, dying, fall())]
    return {3: ways, 4: falls.last_of(ways)}


def sequences():
    stand = pose(**STAND)
    return {0: ("walking", walk()), 1: ("striking", strike()), 2: ("standing", [stand]), 3: ("dying", dying(fall())), 4: ("dead", [lying()] * 6)}


# ---- skin ----

PALE = ramp("0c0c0f", "24252c", "3c3e49", "616375", "8588a1", "a9adcd", "c1c6ea", "eef0ff")
RED = ramp("0c0008", "250017", "3e0026", "570036", "7c004d", "a10064", "c83a8e", "f6a8d8")
JADE = ramp("020f08", "063b1f", "0a582f", "1a9153", "2aba6f", "39e48b", "9cf8c8", "ffffff")
BONE = ramp("14140f", "3d3b2d", "66624b", "8e8969", "b7b087", "d2cca5", "e1ddc3", "ffffff")
BLUE = ramp("00363e", "00515d", "006c7c", "00879b", "00a2ba", "00b0c9", "5cd8ea", "e0fbff")


def hide(p, n, ao, edge):
    """Smooth and pale, darker in every fold and underneath. The arms are drawn as if held up: the body doesn't shade them for good."""
    ao = np.maximum(ao, .72 * smooth(300, 330, np.abs(p[:, 0])) * (p[:, 1] > 480 + UP))
    face = (np.abs(p[:, 0]) < 110) * (p[:, 1] < 960 + UP) * smooth(216, 246, p[:, 2])  # it moves about, too
    ao = ao + face * (.30 + .70 * smooth(.12, .75, ao) - ao)
    v = .60 + .10 * face + .08 * (noise(p * .02, 1) - .5) + .05 * (noise(p * .08, 2) - .5) + .18 * n[:, 1] + .08 * n[:, 2]
    crease = np.exp(-((noise(p * [.022, .011, .022], 4) - .5) / .07) ** 2) * smooth(.48, .62, noise(p * .012, 9)) * np.maximum(smooth(300, 340, np.abs(p[:, 0])), smooth(500 + UP, 450 + UP, p[:, 1]))
    # A fold on each side of the hump, above the neck.
    a, b = A([34, 176.0]), A([128, 104.0])
    q = np.stack([np.abs(p[:, 0]), p[:, 2]], 1)
    u = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    fold_ = np.exp(-(np.linalg.norm(q - a - u[:, None] * (b - a), axis=1) / (10 + 16 * u * (1 - u) * 4)) ** 2) * (p[:, 1] > 850 + UP)
    crease = np.maximum(crease, 1.7 * fold_)
    return np.clip(v * (1 - .22 * crease) + .5 * np.clip(edge - .5, 0, 1), 0, .9) * (.08 + .92 * ao ** 1.7)


def slab(p, n, ao, edge):
    """Wet muscle: fibres along it, black in the grooves."""
    v = .53 + .08 * (noise(p * .015, 3) - .5) + .09 * (noise(p * [.10, .018, .10], 6) - .5) + .16 * n[:, 1] + .10 * n[:, 2]
    behind, front = groove_lines(p)[0], fold_lines(p)[0]
    inner = np.abs(p[:, 0]) < 300
    line = np.where(inner & (p[:, 2] < -70) & (p[:, 1] < 905 + UP), behind, np.where(inner & (p[:, 2] > 0) & (p[:, 1] > 400 + UP) & (p[:, 1] < 570 + UP), front, 99))
    gap = np.where(inner & (p[:, 2] > 60) & (p[:, 1] > 560 + UP), np.abs(p[:, 0]), 99)
    v = v * (.12 + .88 * smooth(2, 12, line)) * (.08 + .92 * smooth(6, 34, gap))
    return np.clip(v + .4 * np.clip(edge - .5, 0, 1), 0, .85) * (.04 + .96 * ao ** 2)


MATERIALS = [
    Material([PALE] * 2, hide, gloss=.36, relief=.4, grain=.5),
    Material([RED] * 2, slab, gloss=lambda v: .30 + .18 * v, relief=.35, grain=.3),
    Material([JADE] * 2, kit.level(kit.eye, .22, .72), glow=.10, gloss=.85, relief=0),
    Material([BONE] * 2, kit.level(kit.horn, .12, .66), gloss=.5, relief=.3),
    Material([PALE] * 2, kit.level(hide, 0, .19), gloss=.3, relief=.4),
    Material([BLUE] * 2, kit.level(kit.wet, .10, .42), gloss=.6, relief=.3, grain=0),
]

if __name__ == "__main__":
    Creature("hulk", "The first game's hulk", 15, RIG, parts, sequences(), MATERIALS, others=others, first=True, scale=.95, stays="The blood splash (5) stays a sprite.", detail=1.0).main()
