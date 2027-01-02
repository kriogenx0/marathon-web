"""The Pfhor cyborg on tracks, modelled after its sprites (Shapes collection 31)."""
import numpy as np

import falls
import kit
from kit import A, Biped, Creature, Glow, Material, chain, fold, loft_y, sides, smooth, tube
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, bump, cone, cut, ellipsoid, place, torus, union

SKIN, SORE, STEEL, RUST, TRACK, BLADE, HOSE, LIGHT, LAMP, GORE, FIRE, SMOKE, FLASH, HAZE = range(14)

# ---- bones ----

ARM = unit([.125, -.99, -.03])
SHOULDER, UPPER, FORE = (152, 716, -46), 215, 112
WRIST_R = A(SHOULDER) * [-1, 1, 1] + ARM * [-1, 1, 1] * (UPPER + FORE)
WAY_R = ARM * [-1, 1, 1]
MUZZLE = WRIST_R + WAY_R * 122
SHOT = Glow("Shot", (0, 690, 400))
# The fires and clouds of its death: where, from which tick, how large. Each has two bones, see kit.swell().
BLASTS = [((196, 600, -20), 4, .72), ((-196, 570, -20), 8, .76), ((30, 520, 60), 11, .7), ((0, 640, 30), 13, 1.0), ((-70, 800, 0), 16, .85), ((60, 400, 0), 18, .7)]
CLOUDS = [((60, 700, -20), 16, .9), ((-70, 840, 10), 18, 1.0), ((20, 560, 0), 20, .85)]
PUFFS = len(BLASTS) + len(CLOUDS) + 1  # the last burns on its head
BODY = Biped(pelvis=(0, 430, 0), chest=(0, 480, 0), head=(0, 775, -6), hip=(40, 420, 0), thigh=100, shin=100,
             shoulder=SHOULDER, upper=UPPER, fore=FORE, fist=30, arm=ARM,
             more={"Base": (None, (0, 0, 0)), "Crust": ("Base", (0, 0, 0)), "Hoses": ("Base", (0, 0, 0)), "Shot": (None, tuple(SHOT.at)), "Shot2": (None, tuple(SHOT.at))}
             | {f"{half}{i}": (None, (0, 0, 0)) for i in range(PUFFS) for half in ("Puff", "Turn")} | kit.gore_bones((0, 620, 0)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
BACK = A([0, 0, -34.0])  # the arms' machinery sits behind them

# ---- shapes, for the creature's left; the right is mirrored ----


def torso():
    """Lean and stretched, the belly forward."""
    hull = loft_y([(398, 30, 30, 0), (430, 58, 46, 8), (480, 74, 56, 16), (540, 76, 60, 24), (590, 84, 62, 14), (650, 104, 64, -6), (700, 112, 60, -24), (742, 92, 48, -32), (775, 46, 36, -26)])
    chest = [ellipsoid((58, 40, 34), (x, 690, 26)) for x in (-50, 50)]
    delts = [tube([(x * 40, 742, -30), (x * 100, 742, -38), (x * 134, 728, -42)], [40, 38, 28]) for x in (-1, 1)]
    ribs = [tube([(x * 92, y + 16, -10), (x * 76, y - 6, 44), (x * 30, y - 2, 66)], [8, 9, 6]) for x in (-1, 1) for y in (628, 598, 568)]
    muscles = [ellipsoid((25, 26, 18), (x, y, z)) for x in (-26, 26) for y, z in ((456, 52), (506, 68), (556, 72))]
    blades = [ellipsoid((46, 62, 26), (x, 690, -74)) for x in (-58, 58)]
    spine = tube([(0, 420, -46), (0, 520, -46), (0, 620, -66), (0, 770, -72)], [9, 9, 10, 8])
    middle = tube([(0, 470, 78), (0, 560, 92), (0, 640, 64), (0, 730, 30)], [5, 5, 7, 7])
    return cut(union(hull, *chest, *delts, *ribs, *muscles, *blades, k=16), spine, middle, k=12)


def swirl(x):
    """A groove from the temple down the jaw into the neck."""
    return tube([(x * 60, 906, 10), (x * 52, 872, 52), (x * 38, 836, 44), (x * 47, 806, 14), (x * 34, 778, 24)], [7, 10, 9, 8, 6])


def head():
    """No face: a long smooth skull that hangs over the neck behind."""
    skull = union(ellipsoid((57, 50, 72), (0, 893, -8)), ellipsoid((44, 66, 34), (0, 852, 36)), k=28)
    neck = tube([(0, 740, -32), (0, 780, -10), (0, 822, 12), (0, 850, 16)], [46, 30, 30, 36])
    cords = [tube([(x * 58, 744, -20), (x * 34, 780, 16), (x * 30, 826, 42)], [14, 11, 9]) for x in (-1, 1)]
    hole = [ellipsoid((12, 15, 17), (x * 56, 890, 26)) for x in (-1, 1)]
    return cut(union(skull, neck, *cords, k=14), swirl(1), swirl(-1), *hole, k=9)


SORES = [((112, 742, -4), 17), ((82, 730, 14), 12), ((58, 716, 48), 19), ((74, 684, 56), 11), ((-96, 744, 0), 20), ((-62, 726, 30), 12), ((-128, 728, -8), 13), ((10, 548, 92), 13), ((-14, 520, 88), 9),
         ((-34, 470, 72), 12), ((18, 660, -98), 20), ((-14, 716, -96), 13), ((60, 600, -46), 12)]


def sores():
    """Raw patches in the skin."""
    skin, spots = torso(), union(*[ellipsoid((r, r * 1.2, r), at) for at, r in SORES], k=6)
    return both(lambda p: np.abs(skin(p)) - 2.2, lambda p: spots(p) + 7 * (noise(p * .1, 4) - .5))


def temples():
    skin = head()
    return both(lambda p: np.abs(skin(p)) - 2.2, union(*[ellipsoid((16, 19, 21), (x * 52, 892, 26)) for x in (-1, 1)]))


def upper_arm():
    ball = ellipsoid((35, 35, 37), S + ARM * 34 + BACK * .5)
    barrel = ellipsoid((45, 62, 50), S + ARM * 122 + BACK + [-8, 0, 0])
    pod = ellipsoid((25, 47, 42), S + ARM * 146 + BACK * 1.9 + [58, 0, 0])
    stub = tube([S + ARM * 100 + BACK, S + ARM * 84 + BACK * 2 + [36, 0, 0], S + ARM * 62 + BACK * 3.6 + [74, 0, 0]], [24, 20, 17])
    cap = place(torus(16, 6, axis=1), at=S + ARM * 62 + BACK * 3.6 + [74, 0, 0], rx=70, rz=-30)
    core = cone(S + ARM * 40, E, 24, 26)
    rings = [place(torus(r, 6, axis=1), at=S + ARM * d + BACK * .8, rz=7) for d, r in ((62, 34), (178, 34))]
    return union(ball, barrel, pod, stub, cap, core, *rings, k=6)


def forearm():
    """Knobs, pipes and the root of the blade."""
    joint = ellipsoid((42, 44, 44), E + ARM * 12 + BACK * .3)
    knobs = [ellipsoid((r, r, r), E + A(at)) for at, r in (((26, 22, 22), 19), ((-20, 16, 30), 17), ((8, -40, 34), 18), ((-26, -34, 6), 18), ((30, -34, -30), 20))]
    core = cone(E, W, 31, 25)
    cuff = place(torus(25, 9, axis=1), at=W - ARM * 12, rz=7)
    root = tube([E + [20, 6, 0], E + [58, 4, 4], E + [90, -46, 14]], [28, 26, 20])
    pipe = tube([E + [-10, 24, -30], E + [-34, -30, -34], W + [-14, 10, -22]], [9, 9, 9])
    return cut(union(joint, *knobs, core, cuff, root, pipe, k=5), place(torus(37, 5, axis=1), at=E - ARM * 14, rz=7), k=4)


BLADE_LINE = A([(56, 2, 4), (92, -48, 16), (102, -108, 38), (84, -172, 68), (34, -232, 104)], float)


def crescent(shift, radii):
    """Broad seen from the front, a line from the side."""
    line = E + BLADE_LINE + shift
    flat = tube(line * [1, 1, 0], radii)

    def f(p):
        z = np.interp(-p[:, 1], -line[:, 1], line[:, 2])
        return np.maximum(flat(p * [1, 1, 0]), np.abs(p[:, 2] - z) - 11 * smooth(16, -14, flat(p * [1, 1, 0])) - 1) * .8
    return f


def blade():
    return crescent(A([0, 0, 0]), [14, 24, 27, 19, 2])


def sheath():
    """Steel along the blade's outer edge."""
    line = E + BLADE_LINE[:4] + A([20, 4, 0])
    return tube(line, [20, 15, 11, 3])


def claw():
    """Three hooked fingers."""
    at = lambda x, d, z: W + ARM * d + [x, 0, z]
    palm = ellipsoid((28, 24, 32), at(0, 10, 0))
    fingers = [tube([at(x, 16, z), at(x * 2.2, 46, z * 1.5), at(x * 1.8, 82, z * 1.6), at(x * .4, 116, z * 1.1)], [13, 12, 9, 1.5]) for x, z in ((20, -14), (12, 26), (-22, 8))]
    return union(palm, *fingers, k=5)


def gun():
    """Built onto the right arm in place of a hand."""
    at = lambda d, x=0.0, z=0.0: WRIST_R + WAY_R * d + [x, 0, z]
    drum = cone(at(-22), at(26), 43, 39)
    vents = [cone(at(22, 24 * np.cos(a), 24 * np.sin(a)), at(72, 24 * np.cos(a), 24 * np.sin(a)), 8, 8) for a in np.arange(6) * np.pi / 3]
    barrel = cone(at(20), at(120), 19, 19)
    rims = [place(torus(r, 6, axis=1), at=at(d), rz=-7) for d, r in ((74, 24), (116, 18))]
    return cut(union(drum, *vents, barrel, *rims, k=3), cone(at(94), at(150), 13, 13), k=2)


SHELL = loft_y([(190, 128, 176, -70), (212, 156, 200, -70), (246, 158, 200, -70), (276, 128, 168, -66), (300, 84, 110, -40), (312, 50, 70, -25)], power=2.3)


def shell():
    """The carriage's cover, over the tracks and round the light behind."""
    edge = lambda p: p[:, 1] - 206 - 34 * np.exp(-((p[:, 2] + 46) / 90) ** 2) * smooth(70, 130, np.abs(p[:, 0])) - 14 * (noise(p * .02, 3) - .5)
    ridges = bump(SHELL, lambda p: 5 * np.sin(np.arctan2(p[:, 0], p[:, 2] + 70) * 9) * smooth(205, 250, p[:, 1]))
    sockets = [place(torus(17, 7, axis=1), at=at) for at in feet()]
    lamps = [ellipsoid((30, 28, 30), (x, 176, 104)) for x in (-86, 86)] + [ellipsoid((24, 24, 24), (x, 196, -238)) for x in (-74, 74)]
    face = [ellipsoid((62, 58, 40), (0, 166, 90)), *[tube([(x * 78, 200, 70), (x * 70, 130, 96), (x * 74, 78, 82)], [40, 36, 27]) for x in (-1, 1)]]
    lips = [tube([(x * 12, 282, -210), (x * 46, 222, -262), (x * 52, 145, -276), (x * 40, 70, -262), (x * 12, 50, -240)], [16, 19, 19, 17, 10]) for x in (-1, 1)]
    return union(cut(ridges, edge, k=6), union(*lamps, *face, k=16), *sockets, *lips, k=9)


def belly():
    """What hangs between the tracks, rusted."""
    hull = loft_y([(34, 74, 130, -70), (80, 100, 168, -70), (150, 112, 180, -70), (262, 122, 178, -70)], power=2.4)
    cheeks = [ellipsoid((40, 60, 52), (x, 84, 66)) for x in (-72, 72)]
    rear = [ellipsoid((50, 62, 44), (x, 112, -222)) for x in (-86, 86)]
    arch = ellipsoid((40, 84, 150), (0, 20, 80))
    return cut(union(hull, *cheeks, *rear, k=20), arch, ellipsoid((30, 118, 30), (0, 145, -290)), k=12)


def strip():
    return ellipsoid((37, 104, 34), (0, 152, -252))


def lamps():
    return union(*[ellipsoid((18, 17, 13), at) for at in ((-88, 180, 130), (88, 180, 130), (-76, 200, -256), (76, 200, -256))])


def track():
    """Rounded triangle seen from the side, leaning in at the top."""
    corners = A([(46, 82), (46, -176), (158, -46)])  # y, z

    def outline(p):
        q = np.stack([p[:, 1], p[:, 2]], 1)
        inside = np.full(len(p), -1e9)
        for i in range(3):
            a, b = corners[i], corners[(i + 1) % 3]
            along = b - a
            out = unit([along[1], -along[0]])
            if out @ (corners.mean(0) - a) > 0:
                out = -out
            inside = np.maximum(inside, (q - a) @ out)
        near = np.min([np.linalg.norm(q - (a + np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a)), axis=1)
                       for a, b in ((corners[i], corners[(i + 1) % 3]) for i in range(3))], axis=0)
        return np.where(inside < 0, -near, near) - 45

    middle = lambda p: p[:, 0] - (206 - .34 * p[:, 1])
    lugs = lambda p: 5 * np.clip(np.sin((p[:, 2] * .9 + np.where(p[:, 2] > -40, -1, 1) * p[:, 1] * .8) * .19) * 3, -1, 1)
    belt = lambda p: np.maximum(outline(p) - lugs(p), np.abs(middle(p)) - (66 - .14 * p[:, 1])) * .8
    hollow = lambda p: np.maximum(outline(p) + 20, np.abs(middle(p) - 64 + .14 * p[:, 1]) - 16)
    wheels = [lambda p, y=y, z=z, r=r: np.maximum(np.hypot(p[:, 1] - y, p[:, 2] - z) - r, np.abs(middle(p) - 34 + .1 * p[:, 1]) - 22) for y, z, r in
              ((52, 76, 34), (44, 14, 22), (44, -48, 22), (44, -110, 22), (52, -170, 34), (150, -46, 32))]
    return union(cut(belt, hollow, k=3), *wheels, k=3)


ANGLES = (4, 42, 84, 122, 162, 205, 240, 282, 322)


def feet():
    return [A([np.sin(a) * 112, 284 - 10 * abs(np.sin(a)), np.cos(a) * 104 - 30]) for a in np.radians(ANGLES)]


def hoses(broken=False):
    """They come out of the waist, swing out and go down into the carriage."""
    r = np.random.RandomState(7)
    out = []
    for a, low in zip(np.radians(ANGLES), feet()):
        s, c, wide = np.sin(a), np.cos(a), r.uniform(.78, 1.2)
        line = [low - [0, 14, 0], low + [s * 16, 44, c * 14], A([s * 146 * wide, r.uniform(365, 425), c * 118 * wide - 12]), A([s * 112, 466, c * 84]), A([s * 52, 486, c * 36 + 10])]
        if broken:
            line = [line[0], low + [s * 8, 40, c * 8], low + [s * r.uniform(-50, 80), r.uniform(50, 130), c * r.uniform(-50, 70)], low + [s * r.uniform(-10, 90), r.uniform(60, 190), c * r.uniform(-20, 80)]]
        out.append(tube(line, [11 if broken else 14] * len(line), 5))
    return bump(union(*out), lambda p: 1.8 * np.sin(p[:, 1] * .55))


def column():
    """The dark core inside them."""
    return union(cone((0, 290, -26), (0, 380, -4), 88, 70), cone((0, 380, -4), (0, 470, 8), 70, 58), k=10)


def crust():
    """What it spills over the carriage when it dies."""
    skin = union(SHELL, belly(), k=8)
    film = lambda p: (skin(p) + 9 - 19 * smooth(.49, .58, noise(p * .022, 5) + .0012 * (p[:, 1] - 170))) * .8
    shreds = [tube([(x, 296, z), (x * 1.1, 330, z), (x * 1.3, h, z * 1.2)], [20, 13, 4]) for x, z, h in ((30, 30, 380), (-46, 10, 360), (10, -70, 372), (60, -50, 350))]
    return union(film, hoses(True), ellipsoid((74, 34, 80), (0, 300, -30)), *shreds, k=8)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    puff = lambda i: ellipsoid((215, 230, 215), (0, 0, 0)) if i < PUFFS - 1 else ellipsoid((74, 92, 74), (0, 0, 0))
    ball = lambda a, b: (lambda p: ([a] * len(p), [b] * len(p), np.full(len(p), .5)))
    return [
        Part(torso(), SKIN, "Chest", voxel=4.8, keep=.24),
        Part(sores(), SORE, "Chest", voxel=2.6, keep=.12),
        Part(head(), SKIN, "Head", voxel=4, keep=.24),
        Part(temples(), SORE, "Head", voxel=2.6, keep=.12),
        *two(upper_arm(), STEEL, "UArm", voxel=4.4, keep=.2),
        *two(forearm(), STEEL, "LArm", voxel=4.2, keep=.2),
        *two(blade(), BLADE, "LArm", voxel=4, keep=.2),
        *two(sheath(), STEEL, "LArm", voxel=4, keep=.16),
        Part(claw(), STEEL, "HandL", voxel=3.8, keep=.22),
        Part(gun(), STEEL, "HandR", voxel=3.6, keep=.2),
        Part(shell(), STEEL, "Base", voxel=5.6, keep=.2),
        Part(belly(), RUST, "Base", voxel=6.4, keep=.16),
        Part(strip(), LIGHT, "Base", voxel=5, keep=.2),
        Part(lamps(), LAMP, "Base", voxel=3.6, keep=.2),
        *two(track(), TRACK, "Base", voxel=5.4, keep=.16),
        Part(hoses(), HOSE, fold("Hoses", "Pelvis", (0, 1, 0), 320, 460), voxel=4.4, keep=.17),
        Part(column(), TRACK, fold("Hoses", "Pelvis", (0, 1, 0), 320, 460), voxel=8, keep=.3),
        Part(crust(), GORE, "Crust", voxel=7.5, keep=.16, scene=False),
        *kit.gore((0, 620, 0), 1.1, GORE),
        *[Part(ellipsoid((r, r, r), SHOT.at), m, ball("Shot", "Shot2"), voxel=r / 7, keep=.5, scene=False) for r, m in ((40, FLASH), (100, HAZE))],
        *[Part(puff(i), SMOKE if len(BLASTS) <= i < PUFFS - 1 else FIRE, ball(f"Puff{i}", f"Turn{i}"), voxel=36 if i < PUFFS - 1 else 16, keep=.3, scene=False) for i in range(PUFFS)],
    ]


# ---- poses ----

EMPTY = [f"{half}{i}" for i in range(PUFFS) for half in ("Puff", "Turn")]


def spin(axis, degrees):
    """A turn about any axis."""
    x, y, z = axis
    a = np.radians(degrees)
    k = A([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def pose(flash=0.0, crust=False, gone=(), roll=0, **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 430, 0), "foot_l": (40, 180, 0), "foot_r": (-40, 180, 0), "elbow_l": (1, 0, -.1), "elbow_r": (-1, 0, -.1), **body})
    w["Base"] = (turn(), A([0, 0, 0], float))
    kit.carry(RIG, w, "Crust")
    kit.carry(RIG, w, "Hoses")
    kit.scatter(RIG, w)
    if not crust:
        kit.put_away(RIG, w, "Crust")
    if roll:  # the blade hangs under the gun when it aims
        about = w["LArmR"][0] @ WAY_R
        for name in ("LArmR", "HandR"):
            w[name] = (spin(about, roll) @ w[name][0], w[name][1])
    r, at = w["HandR"]
    if flash:
        tip = at + r @ (MUZZLE - J["HandR"])
        kit.swell(w, "Shot", "Shot2", tip + r @ WAY_R * 62, r @ WAY_R, flash)
    else:
        kit.put_away(RIG, w, "Shot", "Shot2")
    kit.put_away(RIG, w, *EMPTY, *gone)
    return w


ROLL = 15
REST = dict(hand_l=(206, 366, 0), hand_r=(-206, 366, 0))
AIM = dict(chest=turn(5, 0), hand_r=(-36, 676, 296), elbow_r=(.7, -.7, -.2), hand_l=(20, 560, 150), elbow_l=(1, -.6, 0), head=turn(2), roll=ROLL)


def roll():
    return [pose(**{**REST, "hips": turn(s * 2), "chest": turn(3 * s, 3 * s), "hand_l": (206, 366, 40 * s), "hand_r": (-206, 366, -40 * s)}) for s in (0, 1, -1)]


def fire(flash):
    kick = 18 * (flash > 0)
    return pose(**{**AIM, "hand_r": (-36, 676 + kick / 3, 296 - kick), "chest": turn(5 - kick / 4), "flash": flash})


TOP = ("Hoses", "Chest", "Pelvis", *(f"Gore{i}" for i in range(5)), "UArmL", "LArmL", "HandL", "UArmR", "LArmR", "HandR")
HEAD_LIES = turn(-62, -40, 50), A([-196, 56, 214.0])


def wreck():
    w = pose(crust=True, gone=TOP, **REST)
    w["Head"] = HEAD_LIES
    return w


def dying(ticks=30):
    """Shot open, it blows up piece by piece; its head flies off and comes down burning."""
    out = []
    end = wreck()
    start = pose(**REST)
    away = 14  # the tick at which its body is gone, behind the largest blast
    for t in range(ticks + 1):
        hit = smooth(0, 5, t)
        jerk = np.sin(t * 1.3) * smooth(0, 3, t)
        lost = [n for side, at in (("L", 6), ("R", 10)) if t >= at for n in ("UArm" + side, "LArm" + side, "Hand" + side)]
        lean = turn(-14 * hit - .9 * t + 3 * jerk, 9 * hit + 1.4 * t, 6 * jerk - .6 * t)
        w = pose(crust=t >= 9, gone=(TOP if t >= away else lost), chest=lean, hips=turn(-3 * hit), head=lean @ turn(-16 * hit - t, 10 * jerk),
                 hand_l=(230 + 60 * hit, 366 + 90 * hit, 30 * jerk), hand_r=(-230 - 60 * hit, 366 + 80 * hit, -30 * jerk))
        if t < away:
            loose = w["Head"]
        else:
            u = (t - away) / (ticks - 3 - away)
            u = min(u, 1)
            r0, p0 = loose
            r1, p1 = HEAD_LIES
            at = p0 + (p1 - p0) * [u, 0, u] + [0, 220 * u - (p0[1] - p1[1] + 220) * u * u, 0]
            if t > ticks - 3:
                at = at + [0, 14 * np.sin(np.pi * (t - ticks + 3) / 3), 0]
            w["Head"] = (turn(-250 * (1 - u), 60 * (1 - u)) @ r1, at)
        if t < away:
            kit.bleeding(RIG, w, J["Gore0"] - J["Chest"], t / ticks, end, (.02, .47))
        for i, (where, begins, size) in enumerate(BLASTS):
            age = t - begins
            burn = smooth(-1, 2.5, age) * smooth(14, 7, age)
            if burn > .06:
                kit.swell(w, f"Puff{i}", f"Turn{i}", A(where) + [0, 9 * age, 0], (.2 * (-1) ** i, 1, .15), size * burn)
        for i, (where, begins, size) in enumerate(CLOUDS, len(BLASTS)):
            age = t - begins
            drift = smooth(0, 5, age) * smooth(ticks, ticks - 6, t)
            if drift > .06:
                kit.swell(w, f"Puff{i}", f"Turn{i}", A(where) + [0, 22 * age, -4 * age], (.1 * (i % 3 - 1), 1, 0), size * drift)
        torch = smooth(away - 2, away + 2, t) * smooth(ticks, ticks - 5, t)
        if torch > .06:
            i = PUFFS - 1
            kit.swell(w, f"Puff{i}", f"Turn{i}", w["Head"][1] + w["Head"][0] @ A([0, 90, 0]) + [0, 40, 0], (.1, 1, 0), torch)
        out.append(w)
    out[0], out[-1] = start, end
    return out


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    whole = dying()
    twin = falls.mirrored(RIG, whole)
    ways = [twin, falls.flung(RIG, falls.spun(whole, 24), 1.2, 1, ("Head",), 150), falls.flung(RIG, falls.spun(twin, -28), 1.2, 4, ("Head",), 150)]
    return {3: ways, 5: falls.last_of(ways)}


def sequences():
    return {0: ("idle", [pose(**REST)]), 1: ("moving", roll()), 2: ("firing", [fire(0), fire(1.0)]), 3: ("dying", dying()),
            4: ("breathing fire", [fire(0), fire(0), fire(1.0), fire(.8)]), 5: ("dead", [wreck()])}


def skin(p, n, ao, edge):
    """Pale and stringy, black in the furrows."""
    strings = noise(p * [.10, .03, .10], 4) - .5
    v = .70 + .60 * strings + .40 * (noise(p * .03, 12) - .5) + .14 * n[:, 1]
    return np.clip(v + .3 * (edge - .5), 0, 1) * (.02 + .98 * smooth(.35, 1.0, ao) ** 1.6)


def raw(p, n, ao, edge):
    return .02 + .42 * noise(p * .13, 6)


def steel(p, n, ao, edge):
    """Polished, black in the joints."""
    v = .40 + .22 * n[:, 1] + .34 * (noise(p * .03, 9) - .5) + .14 * (noise(p * .2, 3) - .5)
    return np.clip(v + .55 * np.clip(edge - .45, 0, 1), 0, 1) * (.03 + .97 * smooth(.25, 1.0, ao) ** 1.6)


def rust(p, n, ao, edge):
    return steel(p, n, ao, edge) * (.75 + .5 * (noise(p * .025, 5) - .5)) * (.45 + .55 * smooth(20, 150, p[:, 1]))


def ringed(p, n, ao, edge):
    return (.36 + .26 * np.sin(p[:, 1] * .55) + .1 * (noise(p * .1, 3) - .5)) * (.1 + .9 * ao)


def billow(p, n, ao, edge):
    return .62 + .9 * (noise(p * .012, 6) - .5) + .5 * (noise(p * .04, 7) - .5)


EMBER = [(0, 0, 0), (200, 50, 0), (255, 130, 10), (255, 210, 90), (255, 250, 200)]
MATERIALS = [
    Material(2, skin, gloss=.28, relief=.6),
    Material(1, raw, gloss=.5, relief=.6),
    Material(4, steel, gloss=.55, relief=.4),
    Material((4, 3), rust, gloss=.4, relief=.6),
    Material((0, 5), kit.level(kit.metal, .0, .36), gloss=.25),
    Material(2, kit.level(kit.horn, .12, .8), gloss=.45, relief=.5),
    Material(4, ringed, gloss=.45, relief=.5),
    Material(7, kit.level(kit.eye, .25, .95), glow=.8, gloss=.8, relief=0),
    Material(4, kit.level(kit.bright, .85, 1.2), glow=.8, gloss=.8, relief=0),
    Material(9, kit.level(kit.wet, .05, .95), gloss=.7),
    Material([[(40, 0, 0), (190, 30, 0), (255, 130, 10), (255, 225, 110), (255, 255, 220)]] * 8, billow, glow=1, gloss=kit.CLOUD),
    Material([[(0, 0, 0), (60, 60, 64), (150, 150, 156)]] * 8, kit.level(billow, .45, .8), glow=1, gloss=kit.CLOUD),
    Material([EMBER] * 8, kit.level(kit.bright, .75, .95), glow=1, gloss=kit.GLASS, relief=0),
    Material([EMBER] * 8, kit.level(kit.bright, .08, .30), glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("cyborg", "The cyborg", 31, RIG, parts, sequences(), MATERIALS, others=others, stays="Its grenade (6), the flames (7) and the splash (8) stay sprites.", detail=1.0,
             flash=(SHOT, (2.8, 1.15, .16), 480)).main()
