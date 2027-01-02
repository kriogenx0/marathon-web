"""The first game's Pfhor trooper, modelled after its sprites (its Shapes collection 26).

It wears a hooded cloak of armour, with a glass bubble over its head through which its face
shows, and carries a gun as big as its chest, one arm inside it up to the elbow.
"""
import numpy as np

import fighter1
import hunter1
import falls
import kit
from fighter import ramp
from kit import A, Biped, Creature, Glow, Material, chain, fold, loft_y, noise, put_away, scatter, sides, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

SKIN, CLOAK, PLATE, GUN, DARK, HOSE, LENS, RED, FACE, HOOD, GORE, CORE, HALO, GLASS, TORN, EYE = range(16)

# ---- bones ----

ARM = unit([.60, -.80, .05])
GUN_AT = A([430.0, 400, 0])  # held, its y points ahead, its z up and its x to the creature's right
MOUTH = GUN_AT + [20, 128, 26]
WOUND = (0, 602, 48)
SHOT = Glow("Shot", MOUTH)
HEAD = (3, 742, 6)
BODY = Biped(pelvis=(0, 470, -25), chest=(0, 540, -25), head=HEAD, hip=(38, 466, -12), thigh=200, shin=226, shoulder=(98, 692, -28), upper=145, fore=130, fist=34, arm=ARM,
             prop=("Gun", tuple(GUN_AT)), palm=25,
             more=SHOT.bones() | {"Shot2": (None, tuple(MOUTH)), "Glass": ("Head", HEAD), "Crack": ("Head", HEAD)} | kit.gore_bones(WOUND))
BONES = dict(BODY.bones)
for s_ in "LR":
    BONES["Open" + s_] = ("LArm" + s_, BONES["Hand" + s_][1])
SHARDS = kit.Spray(10, .8, seed=15, far=.7)  # of the bubble
SHARDS.names = [f"Bit{i}" for i in range(10)]
BASE = Skeleton(BONES)
RIG = Skeleton(BONES | SHARDS.bones())
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 26, -K[1] + 26)
ELBOW = fold("UArmL", "LArmL", ARM, E @ ARM - 20, E @ ARM + 20)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 490, 550)


# ---- legs ----

def leg():
    """Lean and bare. A long thin spur grows down behind the knee, a short hook in front of it."""
    thigh = tube([H + [0, 6, 0], H + [3, -50, 4], H + [3, -116, 4], K + [0, 24, 2]], [35, 35, 27, 17])
    knee = ellipsoid((18, 25, 22), K + [0, 2, 6])
    shin = tube([K, K + [2, -54, -8], K + [1, -124, -5], F + [0, 8, 0]], [17, 23, 12, 9])
    cord = tube([K + [6, 0, 16], K + [7, -60, 12], F + [2, 30, 7]], [6, 7, 4], 4)
    hook = chain([K + [2, 8, 18], K + [3, -6, 31], K + [3, -26, 34]], [9, 6, 1.5], 6)
    spur = chain([K + [0, -14, -14], K + [2, -40, -42], K + [3, -82, -66], K + [3, -124, -82]], [14, 10, 7, 1.8], 7)
    return union(thigh, knee, shin, cord, hook, spur, k=9)


def leg_bones(p):
    first, second, share = LEG(p)
    share = np.array(share, float)
    share[(p[:, 2] < -26) & (p[:, 1] < K[1] + 8)] = 1  # the spur goes with the shin
    return first, second, share


def foot():
    """Two big toes that spread and end in knobs, on a high thin ankle."""
    toes = []
    for x in (-18, 20):
        line = [F + [x * .1, 0, 3], F + [x * .5, -13, 17], F + [x, -19, 32], F + [x * 1.14, -28, 43]]
        toes += [chain(line, [10, 11, 10, 7], 4), ellipsoid((12.5, 12, 12), F + [x * 1.04, -21, 34]), chain([F + [x * 1.1, -26, 41], F + [x * 1.14, -37, 51]], [7, 2], 3)]
    heel = chain([F, F + [0, -20, -14], F + [0, -34, -20]], [10, 8, 5], 5)
    return union(ellipsoid((11, 14, 13), F + [0, 2, 0]), *toes, heel, k=4)


def thigh_plate():
    """A leaf strapped to the front and the outside of the thigh."""
    at = H + [18, -104, 16]
    return cut(place(ellipsoid((24, 70, 28)), at=at, rx=3), ellipsoid((25, 120, 28), H + [3, -104, 2]), k=3)


# ---- arms ----

def arm():
    return union(tube([S, S + ARM * 60, E], [21, 19, 15]), ellipsoid((17, 17, 17), E), tube([E, W], [15, 12]), k=7)


def sleeve(short=False):
    """A smooth drop round the forearm, fat and round at the elbow, open at the wrist. short: leaves the elbow bare."""
    shell = tube([E - ARM * 14, E + ARM * 18, E + ARM * 66, W + ARM * 2], [26, 37, 31, 21])
    out = place(ellipsoid((9, 9, 30)), at=E - ARM * 6 + [24, 10, 0])
    ends = [lambda p: (p - A(E, np.float32)) @ A(ARM, np.float32) - 34] if short else []
    return cut(shell if short else union(shell, out, k=12), cone(W - ARM * 22, W + ARM * 30, 13, 18), *ends, k=2)


def fingers(lines, k=2.0):
    """Bony, with knuckles, drawn to claws."""
    out = []
    for line in lines:
        out.append(chain(line, list(np.linspace(8.4, 6.2, len(line) - 1)) + [2.6], 1))
        out += [ellipsoid((9.2 - i * .7,) * 3, at) for i, at in enumerate(line[1:-1])]
    return union(*out, k=k)


PALM = unit(np.cross(ARM, [0, 0, 1]))


def hand():
    """Closed round a bar: four thin fingers with gaps between them and a thumb."""
    bar = W + ARM * BODY.fist + PALM * BODY.palm
    around = lambda t, z, r=24: bar + (ARM * np.sin(t) - PALM * np.cos(t)) * r + [0, 0, z]
    four = [[around(t, z * (1 - .06 * i)) for i, t in enumerate((-.35, .6, 1.5, 2.4, 3.3))] for z in (-30, -10, 10, 30)]
    thumb = [around(-.9, 30), around(-1.5, 37), around(-2.2, 34), around(-3.0, 26)]
    palm = union(cone(W - ARM * 8, W + ARM * 12, 12, 14), place(ellipsoid((13, 13, 34)), at=W + ARM * 20 + PALM * 2), k=8)
    return union(palm, fingers(four), fingers([thumb]), k=3)


def open_hand():
    """Spread, the claws bent, as it dies."""
    out = []
    for i, z in enumerate((-34, -12, 12, 34)):
        long = (52, 62, 62, 52)[i]
        way = unit(ARM + [0, 0, z * .011])
        root = W + ARM * 28 + [0, 0, z * .7]
        out.append([root, root + way * long * .45 - PALM * 7, root + way * long * .8, root + way * long + PALM * 14, root + way * long * 1.08 + PALM * 30])
    root = W + ARM * 10 + [0, 0, 20]
    thumb = [root, root + ARM * 14 + [0, 0, 24] + PALM * 6, root + ARM * 32 + [0, 0, 36] + PALM * 14, root + ARM * 46 + [0, 0, 38] + PALM * 28]
    palm = union(cone(W - ARM * 8, W + ARM * 10, 12, 13), place(ellipsoid((14, 12, 28)), at=W + ARM * 20), k=8)
    return union(palm, fingers(out), fingers([thumb]), k=3)


# ---- the cloak ----

BUBBLE = loft_y([(694, 14, 20, 64), (712, 32, 42, 50), (736, 52, 62, 34), (764, 66, 76, 20), (790, 71, 82, 13), (816, 66, 77, 11), (842, 54, 63, 11), (864, 38, 44, 11), (879, 22, 25, 11), (889, 6, 7, 11)])


def bigger(f, by):
    return lambda p: f(p) - by


def cloak_form():
    """Body, hood and shoulders in one: narrow at the waist, broad above it, and drawn up to a hump behind the head."""
    trunk = loft_y([(494, 60, 70, -36), (536, 66, 77, -36), (584, 82, 92, -28), (628, 104, 120, -34), (680, 106, 124, -38), (734, 84, 110, -46), (780, 68, 86, -58), (814, 52, 56, -64), (836, 28, 32, -64), (848, 8, 10, -64)], power=2.15)
    out = [trunk]
    for k in (1, -1):
        out += [ellipsoid((45, 46, 74), (k * 100, 658, -30)), cone((k * 46, 770, -36), (k * 98, 684, -30), 30, 42), ellipsoid((36, 34, 44), (k * 64, 614, 28))]
    return union(*out, k=20)


FORM = cloak_form()
PORT, BLOW = A([46, 655, -148]), unit([.30, .05, -1])  # the left booster, and which way it blows


def port(k, grow=0.0):
    """The hollow of a booster: a drop, pointed at the top."""
    at = PORT * [k, 1, 1]
    return union(place(ellipsoid((17 + grow, 24 + grow, 34)), at=at + [0, -4, 0], ry=k * -17), place(ellipsoid((9 + grow, 22 + grow, 34)), at=at + [0, 16, 0], ry=k * -17), k=6)


def cloak():
    """Hard armour: the collar runs down in a V to the gem, thick rims fall from it over the shoulders,
    and in the back two boosters are sunk, each in a raised lip."""
    rims = []
    for k in (1, -1):
        rims += [chain([(k * 84, 756, 0), (k * 108, 706, 26), (k * 116, 662, 36), (k * 106, 626, 42)], [12, 17, 20, 13], 14)]
    lips = [both(bigger(port(k, 5), 0), lambda p: -(FORM(p) + 14), lambda p: FORM(p) - 6) for k in (1, -1)]
    under = [ellipsoid((40, 66, 58), (k * 118, 592, -26)) for k in (1, -1)]  # where the arms come out
    inside = bigger(BUBBLE, 4)
    throat = both(cone((0, 640, 116), (0, 712, 112), 5, 16), lambda p: 60 - p[:, 2])
    valley = [place(ellipsoid((13, 58, 30)), at=(k * 62, 760, -128), rz=k * 24, rx=18) for k in (1, -1)]
    pits = [ellipsoid((20, 24, 16), (k * 70, 594, 74)) for k in (1, -1)]
    folds = [tube([(k * 80, 752, 40), (k * 94, 700, 66), (k * 92, 650, 78), (k * 84, 618, 76)], [3, 5, 5, 3]) for k in (1, -1)]
    seam = both(lambda p: np.abs(p[:, 1] - 512) - 2.5, lambda p: -(FORM(p) + 5))
    # The collar lies close round the bubble, up behind and down in a V to the gem in front.
    collar = both(bigger(BUBBLE, 11), lambda p: -6 - p[:, 2], lambda p: p[:, 1] - 704 - .36 * np.abs(p[:, 0]) - .34 * (90 - p[:, 2]))
    body = union(cut(union(FORM, *rims, k=10), *valley, *folds, k=14), collar, k=20)
    return cut(union(body, *lips, k=4), inside, throat, *under, *pits, seam, port(1), port(-1), k=3)


def bulbs():
    """What glints in the top of each booster."""
    return union(*[ellipsoid((8, 11, 9), PORT * [k, 1, 1] + [0, 12, 6]) for k in (1, -1)])


def gem():
    return ellipsoid((23, 23, 21), (0, 668, 92))


def loincloth():
    """A belt, a pointed tongue in front and a thick round flap that hangs far down behind."""
    belt = both(ellipsoid((64, 62, 68), (0, 484, -28)), box((90, 23, 90), (0, 482, -28), r=5))
    front = loft_y([(364, 3, 5), (396, 14, 9), (440, 26, 13), (490, 42, 16)])
    back = loft_y([(334, 15, 18, -66), (345, 27, 29, -65), (386, 32, 34, -60), (436, 38, 38, -50), (486, 50, 40, -42)])
    fold_ = lambda p: 1.8 * np.sin(p[:, 0] * .16 + 1)
    return union(belt, place(bump(front, fold_), at=(4, 0, 24)), bump(back, fold_), k=8)


# ---- the head in its bubble ----

FACE_AT, SMALL = A([3, 268, 20]), .655  # the fighter's head, at this size and place
small = lambda f: place(f, at=FACE_AT, scale=SMALL)


def skull():
    return small(both(fighter1.skull(), lambda p: -58 - p[:, 2]))


def neck():
    return tube([(3, 806, 0), (3, 764, 8), (2, 738, 30), (2, 712, 48)], [20, 15, 15, 18])


def mask():
    """The breathing mask over its mouth."""
    return small(fighter1.mask())


def wall(thick):
    return lambda p: np.abs(BUBBLE(p) + 1.5 + thick) - thick


def lining():
    """The dark back of the bubble, behind the face."""
    return both(wall(2.2), lambda p: np.minimum(p[:, 2] + .35 * (p[:, 1] - 790) - 12, p[:, 1] - 738 + .3 * p[:, 2]))


def cracked():
    """What is left of the bubble once it has burst: its back, with a torn edge."""
    def edge(p):
        a = np.arctan2(p[:, 0], p[:, 1] - 780)
        teeth = 20 * np.abs(((a * 2.55) % 1) - .5) + 24 * np.abs(((a * 1.43 + .3) % 1) - .5)
        return p[:, 2] + .25 * (p[:, 1] - 790) - 6 - 1.6 * teeth
    return both(wall(2.6), edge)


def shard(i):
    r = np.random.RandomState(50 + i)
    a, b, c = r.uniform(12, 24), r.uniform(16, 34), r.uniform(-8, 8)
    tri = lambda p: np.maximum(np.maximum(-p[:, 1] - b * .5, p[:, 0] * .86 + p[:, 1] * .5 - a * .6), -p[:, 0] * .86 + p[:, 1] * .5 - a * .5 + c * .3)
    return both(lambda p: np.abs(np.linalg.norm(p - A([0, 0, -70], np.float32), axis=1) - 70) - 2.4, tri)


# ---- the gun: y ahead, z up, x to the creature's right ----

def gun_form():
    barrel = place(loft_y([(146, 40, 52, 4), (87, 46, 62, 1), (37, 50, 72, -2), (-10, 50, 80, -14), (-63, 46, 56, 2), (-104, 41, 44, 4), (-134, 28, 22, -2)], power=2.3), at=GUN_AT + [18, 0, 0])
    flank = place(ellipsoid((50, 116, 62)), at=GUN_AT + [-20, -16, -18])
    ridge = place(ellipsoid((36, 96, 34)), at=GUN_AT + [-14, 12, 42])
    keel = cone(GUN_AT + [6, 0, -60], GUN_AT + [6, -14, -92], 30, 12)
    return union(barrel, flank, ridge, keel, k=16)


GUN_FORM = gun_form()
LIP = unit([0, .898, .44])  # the mouth gapes ahead and up


def touch(at, way):
    """Where a line first meets the gun."""
    p, d = GUN_AT + A(at, float), unit(way)
    for _ in range(60):
        p = p + d * max(float(GUN_FORM(np.float32([p]))[0]), .2) * .8
    return p


LAMP = touch((-200, 66, -26), (1, 0, 0))
cavity = lambda grow=0: union(place(ellipsoid((33 + grow, 78, 41 + grow)), at=GUN_AT + [20, 118, 8]), place(ellipsoid((31 + grow,) * 3), at=GUN_AT + [20, 92, 26]), k=8)
SOCKET = [GUN_AT + [-8, -120, 74], GUN_AT + [-6, -74, 0]]  # the arm goes in here
BELLY = GUN_AT + [0, -66, -72]


def gun():
    """A blunt snout that gapes; one side bulges out. At the back it is open below, where its hoses show."""
    plane = lambda p: 0 - (p - A(GUN_AT + [0, 87, 63], np.float32)) @ A(LIP, np.float32)
    scoop = place(ellipsoid((30, 46, 18)), at=GUN_AT + [-46, -44, 50], ry=-24)
    lamp = ellipsoid((9, 14, 14), LAMP)
    seam = both(lambda p: np.abs(p[:, 1] - GUN_AT[1] - 32) - 1.8, lambda p: -(GUN_FORM(p) + 4), lambda p: GUN_AT[2] + 16 - p[:, 2])
    line = both(lambda p: np.abs(p[:, 2] - GUN_AT[2] + 6 + .10 * (p[:, 1] - GUN_AT[1])) - 1.6, lambda p: -(GUN_FORM(p) + 3), lambda p: p[:, 0] - GUN_AT[0])
    whole = cut(GUN_FORM, lambda p: plane(p), k=5)
    whole = cut(whole, cavity(), place(ellipsoid((74, 50, 40)), at=BELLY), cone(SOCKET[0], SOCKET[1], 36, 30), scoop, lamp, seam, line, k=3)
    # A bar sticks out for the other hand.
    grip = union(cone(GUN_AT + [44, -26, -24], GUN_AT + [122, 40, -24], 9, 8), ellipsoid((13, 13, 13), GUN_AT + [124, 42, -24]), k=3)
    return union(whole, grip, k=5)


def lens():
    return ellipsoid((29, 29, 29), GUN_AT + [20, 85, 25])


def innards():
    """The bright metal under the lens, and the works in the belly."""
    at = lambda *p: GUN_AT + A(p, float)
    ring = tube([at(-12, 96, 6), at(-2, 104, -16), at(20, 108, -25), at(42, 104, -16), at(52, 96, 6)], [4.5] * 5, 3)
    prongs = [chain([at(20 + x, 88, -26), at(20 + x * .8, 112, -30), at(20 + x * .7, 122, -22)], [5, 4.5, 2], 2) for x in (-22, 0, 22)]
    pipes = [tube([at(x, -20, -42 + z), at(x * 1.1, -50, -74 + z), at(x, -88, -60 + z), at(x * .8, -112, -30)], [6.5] * 4, 6) for x, z in ((-34, 0), (-12, -8), (12, -4), (36, 2))]
    rungs = [cone(at(-40, y, z), at(42, y, z), 5, 5) for y, z in ((-36, -62), (-66, -70), (-94, -56))]
    return union(ring, *prongs, *[bump(f, lambda p: 1.3 * np.sin(p[:, 1] * .8)) for f in pipes], *rungs, k=1.5)


def core():
    """The black inside of the gun."""
    return union(place(ellipsoid((40, 44, 30)), at=GUN_AT + [2, -58, -30]), place(ellipsoid((36, 60, 44)), at=GUN_AT + [20, 60, 4]), k=10)


def lamp():
    return ellipsoid((8, 11, 11), LAMP + [1, 0, 0])


def streaks():
    """Pale wisps that shoot out ahead of the flash."""
    r = np.random.RandomState(4)
    out = []
    for i in range(9):
        a, far = i * 2.4, r.uniform(80, 150)
        off = A([np.cos(a), 0, np.sin(a)]) * r.uniform(8, 34)
        out.append(tube([MOUTH + off * .5 + [0, 20, 0], MOUTH + off + [0, far * .6, 0], MOUTH + off * 1.3 + [0, far, 0]], [9, 6, 1.5], 3))
    return union(*out, k=4)


def body_parts():
    return [
        *sides(RIG, leg(), SKIN, leg_bones, voxel=4.6, keep=.30),
        *sides(RIG, foot(), SKIN, "Foot", voxel=3.4, keep=.24),
        *sides(RIG, thigh_plate(), PLATE, "Thigh", voxel=4.4, keep=.34),
        *sides(RIG, arm(), SKIN, ELBOW, voxel=4.4, keep=.3),
        sides(RIG, sleeve(True), CLOAK, "LArm", voxel=4, keep=.26)[0],
        sides(RIG, sleeve(), CLOAK, "LArm", voxel=4, keep=.26)[1],
        Part(cloak(), CLOAK, TRUNK, voxel=5, keep=.26),
        Part(bulbs(), PLATE, "Chest", voxel=3.4, keep=.4),
        Part(gem(), RED, "Chest", voxel=4, keep=.4),
        Part(loincloth(), PLATE, "Pelvis", voxel=4.6, keep=.26),
    ]


def parts():
    body = body_parts()
    lies = lying()
    heights = kit.Heights(RIG, lies, body)
    runs = {i: place(kit.trickles(heights, tops, 30 + i, runs=7, fat=8), at=A(WOUND) - lies[f"Gore{i}"][1]) for i, tops in ((2, TOPS[:1]), (3, TOPS[1:]))}
    return body + [
        *sides(RIG, hand(), SKIN, "Hand", voxel=2.6, keep=.22),
        *sides(RIG, open_hand(), SKIN, "Open", voxel=2.6, keep=.22),
        Part(neck(), FACE, "Head", voxel=4, keep=.24),
        Part(skull(), FACE, "Head", voxel=2.8, keep=.24),
        Part(small(fighter1.eyes()), EYE, "Head", voxel=2, keep=.35),
        Part(mask(), PLATE, "Head", voxel=2.6, keep=.22),
        Part(lining(), HOOD, "Glass", voxel=4, keep=.2),
        Part(cracked(), TORN, "Crack", voxel=3.4, keep=.2, scene=False),
        Part(gun(), GUN, "Gun", voxel=4, keep=.24),
        Part(core(), DARK, "Gun", voxel=6, keep=.2),
        Part(innards(), HOSE, "Gun", voxel=2.8, keep=.24),
        Part(lens(), LENS, "Gun", voxel=4, keep=.4),
        Part(lamp(), RED, "Gun", voxel=3, keep=.4),
        *[Part(runs.get(i) or place(hunter1.spatter(i), at=WOUND), GORE, f"Gore{i}", voxel=5.5 if i in runs else 7, keep=.24 if i in runs else .18, scene=False) for i in range(5)],
        Part(kit.splat(1.25), GORE, kit.twins("Splash"), scene=False),
        *[Part(shard(i), TORN, n, voxel=2.6, keep=.3, scene=False) for i, n in enumerate(SHARDS.names)],
        Part(hunter1.wide(fighter1.pool(), 1.05), GORE, kit.twins("Puddle"), voxel=7, keep=.14, scene=False),
        Part(streaks(), HALO, kit.twins("Shot"), voxel=5, keep=.24, scene=False),
        Part(ellipsoid((56, 56, 56), MOUTH + [0, 10, 0]), HALO, kit.twins("Shot"), voxel=9, keep=.5, scene=False),
        Part(ellipsoid((38, 38, 38), MOUTH + [0, 12, 0]), CORE, kit.twins("Shot"), voxel=7, keep=.5, scene=False),  # drawn over it
        Part(BUBBLE, GLASS, "Glass", voxel=9, keep=.95, scene=False),
    ]


# ---- moves ----

def pose(flash=0.0, gores=None, broken=False, opened="", **body):
    """broken: the bubble has burst. opened: which hands are open, of "LR"."""
    w = BODY.pose(RIG, **{"pelvis": (0, 303, 0), "grip_l": 0, "grip_r": 0, **body})
    for name, gone in (("Glass", broken), ("Crack", not broken), ("OpenL", "L" not in opened), ("OpenR", "R" not in opened), ("HandL", "L" in opened), ("HandR", "R" in opened)):
        if gone:
            w[name] = kit.AWAY
        elif name.startswith("Hand"):
            pass
        else:
            kit.carry(RIG, w, name)
    if flash:
        r, at = w["Gun"]
        kit.swell(w, "Shot", "Shot2", at + r @ (MOUTH - GUN_AT), r @ A([0, 1.0, 0]), flash)
    else:
        put_away(RIG, w, "Shot", "Shot2")
    scatter(RIG, w, gores)
    return w


INSIDE = (-4, 46, -14), (1, 0, 0)  # what the left hand holds, within the gun
BAR = (92, 14, -24), (-.76, -.65, 0)
HELD = dict(prop=(105, 380, 48), prop_way=(0, 0, 1), prop_side=(0, 1, 0), grip_l=0, grip_r=0, hold_l=((0, -.1, 1), (0, -1, 0), *INSIDE), hold_r=((.65, .15, .75), (0, -1, 0), *BAR),
            elbow_l=(.12, -.3, -.95), elbow_r=(-.25, -1, .25))
STAND = dict(HELD, pelvis=(0, 303, 0), foot_l=(120, 0, 45), foot_r=(-110, 0, -20), toes_l=turn(0, 10), toes_r=turn(0, -72), knee_l=(.35, 0, 1), knee_r=(-.62, 0, .8))


def lifted(up, forward=0.0, **more):
    """The gun and what holds it, raised with the body."""
    x, y, z = HELD["prop"]
    return dict(HELD, prop=(x, y + up, z + forward), **more)


def run():
    """Long strides, the free foot thrown high behind."""
    contact = dict(pelvis=(0, 440, 0), foot_l=(34, 0, 96), toes_l=turn(-6), foot_r=(-34, 232, -240), toes_r=turn(96), knee_l=(.12, 0, 1), knee_r=(-.12, 0, 1))
    passing = dict(pelvis=(0, 456, 0), foot_l=(30, 0, -40), toes_l=turn(6), foot_r=(-32, 196, -96), toes_r=turn(60), knee_l=(.12, 0, 1), knee_r=(-.14, 0, 1))
    out = []
    for i, legs in enumerate((contact, passing, kit.other_side(contact), kit.other_side(passing))):
        sway = (1, 0, -1, 0)[i]
        out.append(pose(**{**lifted(legs["pelvis"][1] - 303, 4), "hips": turn(3, 4 * sway), "chest": turn(3, -3 * sway), "head": turn(0, sway), **legs}))
    return out


def fire(flash, back):
    """The gun jumps back and shakes the body."""
    x, y, z = STAND["prop"]
    return pose(**{**STAND, "prop": (x, y + 5 * back, z - 20 * back), "prop_way": (0, .05 * back, 1), "chest": turn(-3 * back), "head": turn(2 * back), "flash": flash})


HIT = {**lifted(110, -30), "pelvis": (0, 413, -30), "hips": turn(-6, 8), "chest": turn(-14, 14), "head": turn(-10, 6), "foot_l": (40, 0, 40), "foot_r": (-34, 60, -110), "toes_r": turn(40),
       "prop": (120, 500, 12), "prop_way": (.35, .2, 1)}
TOPS = [(0, -120), (10, 60)]


def lying(yaw=0.0):
    """On its back in its blood, one knee up, an arm stretched out with the claws open; the gun lies beside it."""
    q = turn(yaw=yaw)
    t = lambda *v: q @ A(v, float)
    w = pose(gores="lie", broken=True, opened="LR", pelvis=t(0, 46, 60), hips=q @ turn(-90), chest=q @ turn(-94, 0, 4), head=q @ turn(-84, 30, 0),
             foot_l=t(80, 0, 250), toes_l=q @ turn(-8, 14), foot_r=t(-150, 14, 380), toes_r=q @ turn(-50, -40), knee_l=t(.25, 1, .1), knee_r=t(-1, .35, 0),
             prop=t(236, 58, -420), prop_way=t(.8, 0, .6), prop_side=t(-.55, .45, .75), hand_l=t(330, 34, -120), hand_r=t(-330, 24, -120), elbow_l=t(.3, .5, .4), elbow_r=t(-.2, .5, .5))
    put_away(RIG, w, "Gore0", "Gore1", "Gore4")
    for i, at in ((2, (0, 60, -90)), (3, (0, 60, 40))):
        w[f"Gore{i}"] = (q, t(*at))
    return hunter1.bled(w, q)


REEL = dict(gores="bleed", broken=True, pelvis=(0, 440, -40), hips=turn(-4), chest=turn(-16, 10), head=turn(-8), foot_l=(50, 60, 110), toes_l=turn(14), foot_r=(-50, 130, -60), toes_r=turn(40),
            prop=(170, 505, 60), prop_way=(.55, .05, .85), prop_side=(0, 1, 0), hold_l=((.5, 0, .85), (0, -1, 0), *INSIDE), hand_r=(-170, 520, 70), elbow_l=(.6, -.6, -.6), elbow_r=(-1, -.7, -.3), knee_l=(.2, 0, 1), knee_r=(-.3, 0, 1))


def dying():
    """The chest and the bubble burst; it is thrown off its feet and falls on its back with its legs in the air."""
    return [pose(**REEL),
            pose(gores="bleed", broken=True, opened="R", pelvis=(0, 300, -90), hips=turn(-52), chest=turn(-70, 4), head=turn(-96), foot_l=(70, 60, 60), toes_l=turn(6), foot_r=(-70, 40, 20), toes_r=turn(10),
                 prop=(230, 350, -40), prop_way=(.3, .95, .1), prop_side=(-.5, .1, -.9), hand_l=(220, 330, -130), hand_r=(-190, 330, -40), elbow_l=(.7, -.5, .2), elbow_r=(-.7, -.6, .1), knee_l=(.2, 1, .8), knee_r=(-.3, 1, .8)),
            pose(gores="bleed", broken=True, opened="LR", pelvis=(0, 96, 0), hips=turn(-80), chest=turn(-84), head=turn(-86, 12), foot_l=(90, 330, 250), toes_l=turn(-60), foot_r=(-90, 210, 330), toes_r=turn(-50),
                 prop=(286, 90, -40), prop_way=(.42, .25, 1), prop_side=(-.8, .55, .3), hand_l=(270, 130, -150), hand_r=(-220, 170, 20), elbow_l=(.4, .4, .4), elbow_r=(-.4, .3, .5), knee_l=(.1, 1, -.4), knee_r=(-.2, 1, -.3)),
            lying()]


def laid_open(poses):
    """The blood that lies on the body shows once it has hit the ground."""
    for w in poses[:-3]:
        put_away(RIG, w, "Gore2", "Gore3")
    return poses


def soft(keys):
    poses = SHARDS.run(RIG, laid_open(kit.play(BASE, pose(**STAND), keys, 4)), "Glass")
    for w in poses:  # the bubble bursts at once
        w["Glass"] = kit.AWAY
        kit.carry(RIG, w, "Crack")
    return poses


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    body = falls.Body(RIG, mesh, BODY, lambda **k: SHARDS.away([pose(**k)])[0], props=["Gun"], loose=["Bit"])
    ways = body.ways({**REEL, "opened": "LR"}, soft) + [falls.turned_over(RIG, soft, SHARDS.away(dying()))]
    return {5: ways, 6: falls.last_of(ways)}


def sequences():
    shots = [fire(f, b) for f, b in ((0, 0), (.5, .2), (1, 1), (.85, .7), (.3, .3))]
    lobs = [fire(f, b) for f, b in ((0, 0), (0, 0), (0, 0), (0, 0), (0, 0), (.6, .3), (1, 1), (.8, .8), (.3, .5), (0, .2))]
    out = {0: ("running", run()), 1: ("standing", [pose(**STAND)]), 2: ("firing", shots), 5: ("dying", soft(dying())), 6: ("dead", [lying()] * 4), 7: ("unused", 1),
           8: ("being hit", [pose(**HIT)]), 9: ("firing a grenade", lobs)}
    done = {}
    for k, (name, poses) in out.items():
        if not isinstance(poses, int):
            poses = poses if k == 5 else SHARDS.away(poses)
        done[k] = (name, poses)
    return done


# ---- skin ----

LIGHT = ramp("fff4c0", "fffce8")
PALE = ramp("e0a000", "ffc010")  # its edge fades by itself


def hide(p, n, ao, edge):
    """Pale skin over lean muscle, darker towards the body and at the feet."""
    v = .66 + .30 * (noise(p * [.10, .015, .10], 4) - .5) + .24 * (noise(p * .02, 1) - .5) + .10 * n[:, 1] + .12 * n[:, 2]
    v = v * (.72 + .28 * smooth(10, 110, p[:, 1])) * (1 - .30 * smooth(410, 470, p[:, 1]) * (np.abs(p[:, 0]) < 90))
    return np.clip(v + .2 * (edge - .5), 0, .95) * (.05 + .95 * smooth(.25, 1.0, ao) ** 1.5)


def carapace(p, n, ao, edge):
    """Smooth, dark lacquer, lighter where it turns up and along its rims, sooty in and under the boosters."""
    v = .37 + .16 * (noise(p * .016, 1) - .5) + .10 * (noise(p * .07, 2) - .5) - .06 * smooth(.62, .85, noise(p * .28, 6)) + .28 * n[:, 1] + .12 * n[:, 2]
    v = v + .55 * np.clip(edge - .46, 0, 1)
    hole = np.minimum(port(1)(p), port(-1)(p))
    soot = np.maximum(smooth(3, -2, hole), .5 * smooth(1, .4, np.hypot((np.abs(p[:, 0]) - 46) / 30, (p[:, 1] - 612) / 44)) * (p[:, 2] < -90))
    pit = smooth(4, -2, np.minimum(ellipsoid((20, 24, 16), (70, 594, 74))(p), ellipsoid((20, 24, 16), (-70, 594, 74))(p)))
    x, y = np.abs(p[:, 0]) - 74, p[:, 1] - 727  # a grille on each side of the breast
    grille = smooth(1.15, .8, np.maximum(np.abs(x) / 15, np.abs(y) / 21)) * (p[:, 2] > 0) * (.72 + .28 * (np.sin(x * .9 + y * .9) * np.sin(x * .9 - y * .9) < .1))
    return np.clip(v, 0, .92) * (.04 + .96 * ao ** 1.9) * (1 - .95 * np.maximum(soot, pit)) * (1 - .93 * grille)


def bright_plate(p, n, ao, edge):
    v = .76 + .20 * (noise(p * .02, 1) - .5) + .10 * (noise(p * .1, 2) - .5) + .14 * n[:, 1] + .08 * n[:, 0] * np.sign(p[:, 0])
    shade = smooth(-.2, .5, n[:, 2]) * (p[:, 2] < -14) * (p[:, 1] < 468) * (np.abs(p[:, 0]) < 56) * (p[:, 1] > 320)  # the flap's inside
    return np.clip(v + .4 * np.clip(edge - .5, 0, 1), 0, 1) * (.10 + .90 * ao ** 1.3) * (1 - .8 * shade)


def cast(p, n, ao, edge):
    """Worn grey metal, black in the mouth and the hollows."""
    v = .46 + .22 * (noise(p * .022, 1) - .5) + .12 * (noise(p * .3, 3) - .5) + .30 * n[:, 2] + .10 * n[:, 1]
    inner = smooth(3, -3, cavity(1)(p))
    q = p - GUN_AT
    louvres = (np.abs((q[:, 1] - 20) % 9 - 4.5) < 1.7) * (np.abs(q[:, 1] - 38) < 18) * (np.abs(q[:, 2] + 43 - .2 * q[:, 1]) < 14) * (q[:, 0] < -30)
    scoop = smooth(5, -4, place(ellipsoid((30, 46, 18)), at=GUN_AT + [-46, -44, 50], ry=-24)(p))
    return np.clip(v + .5 * np.clip(edge - .46, 0, 1), 0, .95) * (.05 + .95 * ao ** 1.6) * (1 - .93 * inner) * (1 - .7 * scoop) * (1 - .9 * louvres)


def bared(p, n, ao, edge):
    """The face: seen through smoky glass, so painted light, with dark hollows round the eyes."""
    q = (p - FACE_AT) / SMALL
    around = np.minimum(np.linalg.norm((np.stack([np.abs(q[:, 0]), q[:, 1], q[:, 2]], 1) - [18, 831, 48]) / [17, 14, 26], axis=1), np.linalg.norm((q - [0, 809, 50]) / [15, 11, 26], axis=1))
    v = .52 + .24 * (noise(p * .06, 1) - .5) + .08 * n[:, 1]
    return np.clip(v, 0, 1) * (.10 + .90 * smooth(.75, 1.45, around)) * (.25 + .75 * ao)


def dusk(p, n, ao, edge):
    """Smoky grey, darker inside."""
    return .72 + .06 * (noise(p * .03, 2) - .5) + .16 * n[:, 1] - .10 * n[:, 0]


def torn(p, n, ao, edge):
    """The same, pale along the break."""
    return np.clip(dusk(p, n, ao, edge) + 1.1 * np.clip(edge - .55, 0, 1), 0, .95)


def sheen(p, n, ao, edge):
    """The room mirrored in the bubble: a soft pale patch in front, on its right."""
    q = p - A([-20, 812, 60])
    return .68 + .32 * smooth(1.8, .6, np.hypot(q[:, 0] / 34, q[:, 1] / 46)) * smooth(-10, 30, p[:, 2])


MATERIALS = [
    Material(1, hide, gloss=.2, relief=.45, grain=.4),
    Material(3, carapace, gloss=lambda v: .38 + .30 * v, relief=.25, grain=.3),
    Material(3, bright_plate, gloss=lambda v: .38 + .25 * v, relief=.25, grain=.3),
    Material(0, cast, gloss=lambda v: .36 + .25 * v, relief=.3, grain=.5),
    Material(0, kit.level(kit.plate, 0, .10), gloss=.25),
    Material(0, kit.level(kit.metal, .05, .75), gloss=.5, relief=.3),
    Material(4, kit.level(kit.eye, .16, .70), glow=.05, gloss=.8, relief=0),
    Material(2, kit.level(kit.eye, 0, .55), glow=0, gloss=.9, relief=0),
    Material(1, bared, glow=.03, gloss=.2, relief=.3, grain=.3),
    Material(7, dusk, gloss=.3, relief=.1, grain=.1),
    Material([hunter1.YELLOW] * 4, kit.level(kit.wet, .3, .75), gloss=.6, relief=.3, grain=0),
    Material([LIGHT] * 4, kit.level(kit.bright, .5, 1), glow=1, gloss=kit.GLASS, relief=0),
    Material([PALE] * 4, kit.level(kit.bright, .3, .8), glow=1, gloss=kit.GLASS, relief=0),
    Material(7, sheen, gloss=kit.GLASS, relief=0),
    Material(7, torn, gloss=.5, relief=.1, grain=.1),
    Material(2, kit.level(kit.eye, .3, .8), glow=.35, gloss=.6, relief=0),
]

if __name__ == "__main__":
    Creature("trooper", "The first game's Pfhor trooper", 26, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="The grenade (3) and the blood splash (4) stay sprites.", detail=1.1, scale=.975,
             flash=(SHOT, (.95, .72, .12), 290)).main()
