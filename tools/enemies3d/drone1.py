"""The first game's defense drone (MADD), modelled after its sprites (its Shapes collection 22): a steel ball
that carries a teal hull with four short legs, a round deck with warning stripes and a turret on top.

A pixel is 6 units. The front leg points forwards, its gun is on its left.
"""
import numpy as np

import falls
import kit
from kit import A, Creature, Glow, Material, noise, put_away, rest, smooth, tube
from rig import Part, Skeleton, turn, unit
import sdf
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

TEAL, LEG, WORKS, BALL, GREY, RUST, STRIPES, BLACK, DOME, WHITE, RED, EGG, WRECK, HALO, CORE, FIRE, BLAST, SMOKE = range(18)
sdf.HASTE = 3  # it is made of plates and rods

# ---- bones ----

TOP = A([17, 288, -11])  # where the turret stands on the deck
GUN = A([178, 322, 0])
MOUTH = GUN + [0, 1, 232]
TANK, SENSOR = A([-45, 318, -161]), A([-155, 265, 0])
HIP, KNEE, TOE = (182, 150), (236, 226), (98, 308)  # of a leg: height, and how far out
LEGS = [0, 90, 180, 270]  # where they stand: front, left, back, right
SPREAD = 8  # degrees: seen from above, as in the game, the feet would hide the ball otherwise
SHOT = Glow("Shot", MOUTH)
# Fires while it dies: where, from which tick, for how long, how large. The game repeats this until it touches the ground.
SMALL = [((-70, 335, 120), 0, 6, .31), ((100, 330, 110), 3, 6, .36), ((-60, 285, 140), 6, 6, .36), ((60, 250, 150), 9, 6, .44), ((-95, 350, 60), 12, 6, .46)]
# Then it bursts: the same, in balls that grow until one hides it all. Smoke follows them.
LARGE = [((-50, 330, 60), -1, 6, .72), ((85, 300, 90), 1.5, 6.5, .82), ((0, 250, 20), 4.5, 40, 1.34)]


def out(quarter, y, far, across=0.0):
    a = np.radians(LEGS[quarter])
    return A([far * np.sin(a) + across * np.cos(a), y, far * np.cos(a) - across * np.sin(a)])


BONES = SHOT.bones() | {"Shot2": (None, tuple(MOUTH)), "Ball": (None, (0, 113, 0)), "Base": (None, (0, 180, 0)), "Turret": ("Base", tuple(TOP)), "Gun": ("Turret", tuple(GUN)),
                        "Sensor": ("Base", tuple(SENSOR)), "Wreck": (None, (0, 113, 0))}
for q_ in range(4):
    BONES |= {f"Leg{q_}": ("Base", tuple(out(q_, *HIP))), f"Shin{q_}": (f"Leg{q_}", tuple(out(q_, *KNEE)))}
PUFFS = len(SMALL) + 2 * len(LARGE)
BONES |= {f"{half}{i:02}": (None, (0, 0, 0)) for i in range(PUFFS) for half in ("Puff", "Turn")}
BONES |= {f"Bit{i}": (None, (0, 0, 0)) for i in range(6)}
RIG = Skeleton(BONES)


# ---- shapes ----

def spin(rows, at=(0, 0), corners=0, r=2.0):
    """A solid of revolution around an upright axis, through (height, radius) from the top down; or with flat sides, the
    first of them facing forwards and to its left."""
    rows = np.array(sorted(rows), float)

    def f(p):
        x, z = p[:, 0] - at[0], p[:, 2] - at[1]
        if corners:
            turns = 2 * np.pi * (np.arange(corners) + .5 * (corners == 4)) / corners
            far = np.max([x * np.sin(a) + z * np.cos(a) for a in turns], axis=0)
        else:
            far = np.hypot(x, z)
        wide = np.interp(p[:, 1], rows[:, 0], rows[:, 1])
        slope = np.gradient(rows[:, 1], rows[:, 0] + np.arange(len(rows)) * 1e-3)
        steep = 1 / np.sqrt(1 + np.minimum(np.abs(np.interp(p[:, 1], rows[:, 0], slope)), 2.5) ** 2)
        d, e = (far - wide) * steep + r, np.maximum(rows[0, 0] - p[:, 1], p[:, 1] - rows[-1, 0]) + r
        return (np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r).astype(np.float32)
    return f


def ring(f, count, at=(0, 0)):
    """A shape before the axis, repeated all around it."""
    step = 2 * np.pi / count

    def g(p):
        x, z = p[:, 0] - at[0], p[:, 2] - at[1]
        far, a = np.hypot(x, z), np.arctan2(x, z)
        a = a - step * np.round(a / step)
        return f(np.stack([far * np.sin(a), p[:, 1], far * np.cos(a)], 1).astype(np.float32))
    return g


def facing(f, degrees):
    """A shape that is laid out facing forwards, turned to face another way."""
    a = np.radians(degrees)

    def g(p):
        return f(np.stack([p[:, 0] * np.cos(a) - p[:, 2] * np.sin(a), p[:, 1], p[:, 0] * np.sin(a) + p[:, 2] * np.cos(a)], 1))
    return g


def corners(f):
    """The same thing on each of the four flat sides between the legs."""
    return union(*[facing(f, a) for a in (45, 135, 225, 315)])


HULL = [(232, 96), (222, 104), (206, 134), (190, 148), (172, 153), (152, 152), (136, 143), (124, 130)]
SIDE = 153


def hull():
    return spin(HULL, corners=8, r=5)


def plates():
    """Before each flat side of the hull: a pale plate with a square vent, and a sloping one above it."""
    front = cut(box((58, 23, 9), (-2, 161, SIDE), 4), box((11, 11, 20), (-38, 159, SIDE + 6), 1), box((13, 15, 20), (28, 160, SIDE + 10), 2), k=1)
    above = place(box((56, 15, 6), r=4), at=(4, 201, SIDE - 13), rx=-38)
    f = corners(union(front, above, box((10, 26, 7), (64, 166, SIDE - 3), 3)))
    f.haste = 2
    return f


def works():
    """What is dark on the hull: in the vents, below the plates, and the seat of the legs."""
    fins = [box((2.2, 13, 6), (x, 160, SIDE + 2), 1) for x in (18, 25, 32, 39)]
    seats = [facing(cyl(34, 128, 160, (0, 184), 5), a) for a in LEGS]
    return union(corners(union(*fins, box((60, 5, 8), (0, 184, SIDE - 1), 2), cone((-50, 136, 144), (50, 136, 144), 5, 5))), *seats, spin([(234, 78), (212, 80)]))


def skirt():
    """The rusty rims below the hull."""
    return union(spin([(131, 137), (120, 137)], r=3), spin([(117, 128), (106, 124)], r=3), spin([(124, 124), (100, 112)]))


def pistons():
    """The small rods that carry the deck."""
    f = union(ring(cyl(6, 212, 244, (0, 88), 1, axis=1), 22), ring(cyl(9, 218, 225, (0, 88), 2, axis=1), 22))
    return f


def collar():
    return union(spin([(247, 128), (234, 122)], r=3), corners(box((34, 5, 12), (0, 240, 128), 3)))


def deck():
    return spin([(266, 194), (263, 197), (249, 197), (246, 194)], r=2)


def mound():
    """The turret's foot: rusty plates in steps."""
    at = (6, -5)
    return union(spin([(292, 74), (283, 88), (276, 100), (264, 110)], at), ring(box((13, 6, 9), (0, 272, 101), 1), 10, at))


def neck():
    """The turret's black neck with a polished roller in it."""
    at = (TOP[0], TOP[2])
    body = spin([(368, 117), (362, 110), (345, 88), (330, 86), (328, 74), (302, 74), (300, 85), (286, 82)], at, r=2)
    body.haste = 2
    return body


def axle():
    """What carries the gun."""
    rings = [cyl(28, x - 3.5, x + 3.5, (GUN[1], 0), 1.5, axis=0) for x in (112, 124, 136)]
    return union(cyl(24, TOP[0] + 60, GUN[0] - 10, (GUN[1], 0), 4, axis=0), *rings)


def roller():
    at = (TOP[0], TOP[2])
    bolts = [facing(cone((TOP[0] + 50 * k, 337, 70), (TOP[0] + 50 * k, 337, 82), 7, 7), a) for k in (-1, 1) for a in (0, 180)]
    return union(spin([(325, 80), (322, 82), (307, 82), (304, 80)], at, r=2), *bolts)


def band():
    return spin([(389, 119), (366, 119)], (TOP[0], TOP[2]), r=1.5)


def cap():
    """The pale frame of the turret's roof, with a dark slot all around."""
    at = (TOP[0], TOP[2])
    plate_ = spin([(421, 101), (417, 105), (404, 109), (402, 119), (394, 123), (387, 122)], at, r=2)
    slot = cut(spin([(414.5, 130), (404.5, 130)], at, r=1), spin([(420, 96), (400, 100)], at, r=1))
    posts = ring(box((4, 9, 7), (0, 409, 102), 2), 8, at)
    return union(cut(plate_, slot, k=1), posts)


def dome():
    return cut(ellipsoid((57, 55, 57), (TOP[0], 419, TOP[2])), box((90, 40, 90), (TOP[0], 370, TOP[2]), 1))


def barrel():
    """The gun: a long black tube with ribs towards its mouth."""
    at = (GUN[0], GUN[1])
    ribs = [cut(cyl(40, z - 4, z + 4, at, 1), cyl(17, z - 9, z + 9, at, 1)) for z in (141, 157, 173)]
    return cut(cyl(22, -134, 205, at, 4), *ribs)


def sleeves():
    at = (GUN[0], GUN[1])
    return union(cyl(27, 16, 96, at, 4), cyl(26, -62, 6, at, 4))


def mouth():
    at = (GUN[0], GUN[1])
    return cut(cyl(8, 196, 224, at, 1.5), cyl(4.5, 206, 240, at, .5))


def fittings():
    """Bright rings and a rod along the gun."""
    g = GUN
    rings = [cyl(29, z - 4, z + 4, (g[0], g[1]), 1.5) for z in (-8, -26, -44)]
    return union(*rings, cone(g + [20, 9, -66], g + [20, 9, -128], 6, 6), cone(g + [0, 21, 100], g + [0, 21, 132], 3, 3))


def housing():
    """The white cover over the top and the outer side of the gun."""
    g = GUN
    whole = box((37, 34, 29), g + [0, 10, 45], 8)
    return cut(whole, box((60, 24, 60), g + [0, -20, 45], 2), k=2)


def tank():
    at = (TANK[0], TANK[2])
    return union(spin(kit.flow([(428, 5), (424, 14), (413, 22), (396, 27), (378, 27)], 14), at, r=2), cone(TANK + [22, 2, 24], TANK + [44, 2, 62], 9, 9))


def hose():
    x, y, z = TANK
    return tube([(x, y + 106, z), (x, y + 121, z), (x + 3, y + 125, z + 3), (x + 12, y + 126, z + 12)], [4.5, 4.5, 4.5, 4.5], 3)


def bottom():
    """The dark round end of the tank, and what holds it."""
    x, y, z = TANK
    return union(ellipsoid((25, 25, 25), (x, y, z)), cyl(20, 330, 356, (x, z), 2, axis=1), box((12, 7, 40), (x + 22, 372, z + 44), 3))


def tank_rim():
    return union(cut(ellipsoid((26.5, 26.5, 26.5), TANK), box((40, 40, 40), TANK + [0, 28, 0], 1), box((40, 40, 40), TANK + [0, -54, 0], 1)), cyl(23, 339, 346, (TANK[0], TANK[2]), 2, axis=1))


def egg():
    return spin(kit.flow([(359, 2), (354, 14), (343, 25), (328, 34), (314, 36), (302, 31), (294, 21), (289, 10)], 24), (SENSOR[0], SENSOR[2]), r=1)


def stand():
    return spin([(292, 9), (283, 9), (280, 19), (274, 25), (272, 31), (264, 31)], (SENSOR[0], SENSOR[2]), r=1.5)


def rays():
    """Thin rays around the flash."""
    r = np.random.RandomState(8)
    lines = []
    for i in range(11):
        way = unit(A([np.cos(i * 2.4), np.sin(i * 2.4), r.uniform(-.3, 1.0)]))
        far = r.uniform(70, 105)
        lines.append(tube([MOUTH + [0, 0, 10] + way * u * far for u in (.2, .6, 1)], [7, 4.5, 1.2], 3))
    return union(*lines, k=3)


# The front leg; the others are turned.
WAY = unit(A([0, TOE[0] - KNEE[0], TOE[1] - KNEE[1]]))  # down along the shin
LIFT = unit(np.cross(WAY, [1.0, 0, 0])) * -1  # away from its back
LONG = float(np.linalg.norm(A([0, TOE[0] - KNEE[0], TOE[1] - KNEE[1]])))
if LIFT[1] < 0:
    LIFT = -LIFT


def along(p):
    """Down the shin, across it (to the leg's left as it points outward), and out from its back."""
    q = p - A([0, KNEE[0], KNEE[1]], np.float32)
    return q @ WAY.astype(np.float32), q[:, 0], q @ LIFT.astype(np.float32)


def shin():
    """A roof-shaped guard that widens downwards, with a slot along its ridge."""
    def f(p):
        s, t, o = along(p)
        wide = np.interp(s, [-12, 0, 150], [18, 25, 49])
        roof = np.interp(s, [-12, 0, 40, 150], [15, 23, 37, 50])
        back = np.interp(s, [-12, 20, 150], [13, 27, 42])
        x = np.abs(t)
        faces = [x - wide, (o + .62 * x - roof) * .85, (-o - back + .30 * x) * .95, -s - 11, s - 152 + .10 * x + .12 * np.maximum(-o, 0)]
        d = np.max(faces, axis=0)
        slot = np.max([x - np.interp(s, [0, 120], [6, 4.5]), 6 - s, s - 128, np.interp(s, [0, 150], [13, 34]) - o], axis=0)
        seam = np.max([np.abs(s - 137) - 2, roof - 5 - o - .62 * x], axis=0)
        return np.maximum(np.maximum(d, -slot), -seam).astype(np.float32)
    return f


def knee():
    """The silver joint on top, and the ring that holds the foot."""
    at = A([0, KNEE[0], KNEE[1]])

    def ring_(p):
        s, t, o = along(p)
        x = np.abs(t)
        return np.max([x - 44, (o + .62 * x - 48) * .85, (-o - 39 + .30 * x) * .95, np.abs(s - 154) - 5], axis=0).astype(np.float32)
    return union(ellipsoid((15, 15, 15), at + LIFT * 12 - WAY * 5), cone(at + [-25, 0, 0] - LIFT * 2, at + [25, 0, 0] - LIFT * 2, 9, 9), ring_)


def toe():
    at = A([0, KNEE[0], KNEE[1]]) + WAY * 158 + LIFT * 3
    return cut(ellipsoid((38, 38, 38), at), lambda p: along(p)[0] - 156, k=1)


def thigh():
    """The arm between hull and joint: thick, with folds like an elbow guard."""
    rows = A([(116, 42, 146, 200), (143, 41, 147, 208), (178, 35, 160, 228), (208, 27, 184, 241), (224, 17, 206, 243)], float)

    def f(p):
        z = p[:, 2]
        w, low, high = (np.interp(z, rows[:, 0], rows[:, i]) for i in (1, 2, 3))
        mid, half = (low + high) / 2, (high - low) / 2
        d = ((np.abs(p[:, 0] / w) ** 4 + np.abs((p[:, 1] - mid) / half) ** 4) ** .25 - 1) * np.minimum(w, half) * .8
        folds = 3.0 * (np.abs((z + .55 * (p[:, 1] - 190)) % 17 - 8.5) < 2.2)
        return np.maximum(d + folds, np.maximum(rows[0, 0] - z, z - rows[-1, 0])).astype(np.float32)
    return f


# ---- the wreck ----

TILT = turn(0, 0, -7)


def hole(p):
    """Below 0 where the blast tore it open: above, in front and to its left, and in ragged patches."""
    q = (p - [70, 250, 70]) / [120, 100, 130]
    big = (np.linalg.norm(q, axis=1) - 1) * 80
    rags = (.60 - noise(p * .017 + 3.1, 8)) * 170
    return (np.minimum(big, rags) + 34 * (noise(p * .05, 9) - .5) + 14 * (noise(p * .14, 4) - .5)).astype(np.float32)


def edge_(p):
    """Above 0 where the deck is gone: a piece on its right side and a smaller one behind stay."""
    a = np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    apart = np.minimum(np.abs((a + 84 + 180) % 360 - 180) - 38, np.abs((a - 158 + 180) % 360 - 180) - 15) * 2.4
    return (np.maximum(apart, 84 - np.hypot(p[:, 0], p[:, 2])) + 74 * (noise(p * .03, 6) - .5) + 44 * (noise(p * .09, 2) - .5)).astype(np.float32)


SPIKES = [(-150, 268, 20), (-104, 282, 17), (-62, 262, 22), (-24, 296, 18), (14, 250, 16), (52, 300, 20), (92, 272, 19), (130, 288, 21), (168, 262, 16)]  # angle, height, half width


def crown_(p):
    """How far below the torn upper rim of the hull a point lies: tall tatters around the hole."""
    a = np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    top = np.max([h - 74 * np.abs((a - at + 180) % 360 - 180) / w for at, h, w in SPIKES], axis=0)
    return np.maximum(top, 206) - p[:, 1] + 16 * (noise(p * .07, 8) - .5)


def torn(f, inner):
    g = cut(f, inner) if inner else f
    d = both(g, lambda p: -hole(p) * .6)
    d.haste = 2.5
    return d


def ruin():
    """What is left of the hull and the deck, on the ball."""
    shell = spin([(h, r - 13) for h, r in HULL], corners=8, r=5)
    return union(torn(hull(), shell), torn(plates(), None), torn(skirt(), None))


def shard():
    """The pieces of the deck that stay."""
    def bent(p):
        far, a = np.hypot(p[:, 0], p[:, 2]), np.arctan2(p[:, 0], p[:, 2])
        return p + np.outer((far - 130) * (.22 + .30 * np.sin(3 * a + 1)), [0, 1, 0])
    f = both(lambda p: deck()(bent(p)) * .8, lambda p: edge_(p) * .5)
    f.haste = 3
    return f


def crown():
    """The upper rim of the hull, bent outwards and torn into tatters."""
    wall = lambda out: spin([(306, 150 + out), (262, 132 + out), (232, 116 + out), (196, 128 + out)], r=1)
    f = both(cut(bump(wall(4), lambda p: 12 * (noise(p * .035, 5) - .5)), bump(wall(-5), lambda p: 12 * (noise(p * .035, 5) - .5))), lambda p: -crown_(p) * .4)
    f.haste = 3
    return f


def guts():
    """Burnt works inside."""
    r = np.random.RandomState(6)
    rods = []
    for _ in range(16):
        a, far = r.uniform(0, 6.28), r.uniform(30, 95)
        at = A([np.sin(a) * far, r.uniform(160, 215), np.cos(a) * far])
        rods.append(cone(at, at + r.normal(size=3) * [34, 30, 34], 7, 4))
    core = bump(spin([(262, 40), (238, 46), (212, 66), (196, 104), (150, 118), (120, 108)]), lambda p: 16 * (noise(p * .04, 3) - .5))
    return union(core, *rods, spin([(292, 5), (270, 7), (262, 15), (258, 28)], (SENSOR[0], SENSOR[2])))


def bit(i):
    """A scrap of plate that is thrown out."""
    r = np.random.RandomState(20 + i)
    sheet = place(box((r.uniform(20, 36), 3, r.uniform(16, 28)), r=1.5), rx=r.uniform(-20, 20))
    return cut(bump(sheet, lambda p: 3 * (noise(p * .06, i) - .5)), ellipsoid((18, 20, 18), (30, 0, r.uniform(-16, 16))), ellipsoid((14, 20, 14), (-26, 0, r.uniform(-20, 20))))


SIZES = [s[3] for s in SMALL + LARGE] + [.95 * s[3] for s in LARGE]


def puff(i):
    """A ball of fire or smoke."""
    r, size = np.random.RandomState(40 + i), 190 * SIZES[i]
    lumps = [ellipsoid((size, size, size))] + [ellipsoid(r.uniform(.45, .75, 3) * size, unit(r.normal(size=3)) * .72 * size) for _ in range(7)]
    return union(*lumps, k=.3 * size)


def parts():
    leg = lambda f, m, bone, voxel, **kw: [Part(facing(f, a), m, f"{bone}{q}", voxel=voxel, **kw) for q, a in enumerate(LEGS)]
    made = [
        Part(ellipsoid((113, 113, 113), (0, 113, 0)), BALL, "Ball", voxel=7, keep=.55),
        Part(hull(), TEAL, "Base", voxel=6, keep=.2, hard=30),
        Part(plates(), TEAL, "Base", voxel=3.6, keep=.24, hard=30),
        Part(works(), WORKS, "Base", voxel=4, keep=.14, hard=35),
        Part(skirt(), RUST, "Base", voxel=4, keep=.14, hard=35),
        Part(pistons(), GREY, "Base", voxel=2.6, keep=.1),
        Part(collar(), TEAL, "Base", voxel=5, keep=.24, hard=35),
        Part(deck(), STRIPES, "Base", voxel=5, keep=.2, hard=30, fine=1.3),
        Part(mound(), RUST, "Base", voxel=4, keep=.15, hard=35),
        Part(stand(), GREY, "Sensor", voxel=2.8, keep=.3),
        Part(egg(), EGG, "Sensor", voxel=3, keep=.34, fine=1.4),
        Part(neck(), BLACK, "Turret", voxel=4, keep=.2, hard=35),
        Part(axle(), BLACK, "Turret", voxel=2.8, keep=.24, hard=35),
        Part(roller(), GREY, "Turret", voxel=3.2, keep=.26, hard=40),
        Part(band(), STRIPES, "Turret", voxel=4, keep=.24, hard=35, fine=1.4),
        Part(cap(), GREY, "Turret", voxel=3.4, keep=.26, hard=35),
        Part(dome(), DOME, "Turret", voxel=4, keep=.4),
        Part(tank(), GREY, "Turret", voxel=3, keep=.32),
        Part(spin([(381, 28), (353, 28)], (TANK[0], TANK[2]), r=1.5), STRIPES, "Turret", voxel=2.6, keep=.3, hard=40, fine=1.4),
        Part(hose(), WHITE, "Turret", voxel=2.2, keep=.4),
        Part(bottom(), BLACK, "Turret", voxel=3, keep=.3),
        Part(tank_rim(), TEAL, "Turret", voxel=2.4, keep=.3),
        Part(barrel(), BLACK, "Gun", voxel=2.8, keep=.24, hard=40),
        Part(sleeves(), BLACK, "Gun", voxel=3.2, keep=.2, hard=40),
        Part(mouth(), GREY, "Gun", voxel=1.6, keep=.3, hard=40),
        Part(fittings(), GREY, "Gun", voxel=2.4, keep=.16),
        Part(housing(), WHITE, "Gun", voxel=3, keep=.26, hard=35),
        *leg(thigh(), TEAL, "Leg", 4, keep=.085),
        *leg(shin(), LEG, "Shin", 3.4, keep=.2, hard=28, fine=1.2),
        *leg(knee(), GREY, "Shin", 3, keep=.3),
        *leg(toe(), RED, "Shin", 3.4, keep=.32),
        Part(ruin(), WRECK, "Wreck", voxel=5.5, keep=.125, scene=False),
        Part(shard(), WRECK, "Wreck", voxel=5.5, keep=.10, scene=False),
        Part(crown(), WRECK, "Wreck", voxel=5, keep=.12, scene=False),
        Part(guts(), WORKS, "Wreck", voxel=6, keep=.14, scene=False),
        *[Part(bit(i), TEAL if i % 2 else GREY, f"Bit{i}", voxel=3, keep=.24, scene=False) for i in range(6)],
        Part(rays(), HALO, kit.twins("Shot"), voxel=4.5, keep=.3, scene=False),
        Part(ellipsoid((50, 50, 50), MOUTH + [0, 0, 12]), HALO, kit.twins("Shot"), voxel=8, keep=.5, scene=False),
        Part(ellipsoid((27, 27, 27), MOUTH + [0, 0, 14]), CORE, kit.twins("Shot"), voxel=6, keep=.5, scene=False),
    ]
    twin = lambda i: lambda p: ([f"Puff{i:02}"] * len(p), [f"Turn{i:02}"] * len(p), np.full(len(p), .5))
    for i in range(PUFFS):
        made.append(Part(puff(i), FIRE if i < len(SMALL) else BLAST if i < len(SMALL) + len(LARGE) else SMOKE, twin(i), voxel=max(9, 22 * SIZES[i]), keep=.45 if i in (5, 6, 7) else .25, scene=False))
    return made


# ---- poses ----

EXTRAS = ["Wreck", *[f"Bit{i}" for i in range(6)], *[f"{half}{i:02}" for i in range(PUFFS) for half in ("Puff", "Turn")]]


def swing(quarter, degrees):
    """A leg's turn outward and up, around the axis across it."""
    return kit.about(out(quarter, 0, 0, -1), degrees)


def pose(lift=0.0, lean=turn(), shift=(0, 0, 0), flash=0.0, back=0.0, legs=(0, 0, 0, 0), shins=(0, 0, 0, 0), **more):
    """lift: how high it floats. lean: of all of it, around the middle of the ball. back: how far the gun recoils."""
    w = rest(RIG, Gun=(turn(), (0, 0, -back)), **{f"Leg{q}": swing(q, legs[q]) for q in range(4)}, **{f"Shin{q}": swing(q, shins[q] + SPREAD) for q in range(4)}, **more)
    middle = A([0, 113, 0], float)
    for n in ["Ball", *kit.family(RIG, "Base")]:
        r, at = w[n]
        w[n] = (lean @ r, middle + lean @ (at - middle) + [0, lift, 0] + A(shift, float))
    put_away(RIG, w, *EXTRAS)
    if flash:
        r, at = w["Gun"]
        kit.swell(w, "Shot", "Shot2", at + r @ (MOUTH - GUN), r @ A([0, 0, 1.0]), flash)
    else:
        put_away(RIG, w, "Shot", "Shot2")
    return w


def floating(ticks=16):
    """It bobs on its ball, and the legs follow a little late."""
    poses = []
    for t in range(ticks + 1):
        a = 2 * np.pi * t / ticks
        poses.append(pose(9 * (1 - np.cos(a)), legs=[1.6 * np.sin(a + .5 * q) for q in range(4)], shins=[1.4 * np.sin(a - 1 + .5 * q) for q in range(4)]))
    return poses


def firing(ticks, at, short):
    poses = []
    for t in range(ticks + 1):
        age = t - at
        flash = 0.0 if age < 0 else max(1 - .30 * abs(age - .5) / short, 0) * (age <= 2 * short + .5)
        kick = smooth(-1, .4, age) * smooth(5 * short, .6, age)
        poses.append(pose(lean=turn(-2.2 * kick, 1.6 * kick), shift=(0, 0, -6 * kick), flash=flash if flash > .1 else 0, back=26 * kick, legs=[2 * kick, 0, -2 * kick, 0]))
    return poses


def struck():
    """A blow throws it over to its right."""
    return [pose(lean=turn(0, 0, 8.5 * k), shift=(-10 * k, 4 * k, 0), legs=[0, 3 * k, 0, -5 * k], shins=[2 * k, -4 * k, 2 * k, 5 * k]) for k in (.55, 1, .9, .6)]


def wreck():
    """The ball with the torn hull; one leg folded beside it, one thrown off, the front one hangs, the last lies behind."""
    w = pose()
    put_away(RIG, w, "Base")
    w["Ball"] = (turn(20, 0, 30), A([0, 112, 0], float))
    w["Wreck"] = (TILT, A([-6, 100, 0], float))
    front = kit.about([1, 0, 0], 8)
    w["Shin0"] = (front, A([-6, 226, 190], float))
    w["Leg0"] = (front @ kit.about([1, 0, 0], -14), A([-6, 176, 108], float))
    # Its left leg stands on its foot, broken off.
    w["Shin1"], w["Leg1"] = (turn(0, 0, 14), A([215, 168, 24], float)), (turn(0, 0, -20), A([126, 141, 24], float))
    # Its right leg folded under: the joint outside, the foot towards the ball.
    w["Shin3"], w["Leg3"] = (turn(0, 0, 100), A([-263, 92, 30], float)), (turn(0, 0, 90), A([-207, 168, 30], float))
    # The one behind lies stretched out.
    w["Shin2"], w["Leg2"] = (kit.about([1, 0, 0], 57), A([40, 66, -250], float)), (kit.about([1, 0, 0], -20), A([40, 42, -160], float))
    for i in range(6):
        a = 1.0 + 1.13 * i
        w[f"Bit{i}"] = (turn(0, 70 * i, 5), A([np.sin(a) * (190 + 24 * (i % 3)), 5, np.cos(a) * (200 + 22 * (i % 2))], float))
    return w


def burst(w, start, now, over):
    """The legs and scraps fly from where they were to where they lie. now, over: ticks since the blast, and how long."""
    end, u = wreck(), min(now / over, 1.0)
    for q in range(4):
        for name, high in ((f"Leg{q}", 40), (f"Shin{q}", 60)):
            (r0, p0), (r1, p1) = start[name], end[name]
            r = kit.between({"a": r0}, {"a": r1}, u)["a"]
            far = 1.5 * u * (1 - u)
            w[name] = (r, p0 + (p1 - p0) * u + A([p1[0] - p0[0], 0, p1[2] - p0[2]]) * far * .4 + [0, high * 4 * u * (1 - u), 0])
    for i in range(6):
        r1, p1 = end[f"Bit{i}"]
        r = turn(300 * (1 - u), 200 * (1 - u) * (-1) ** i, 0) @ r1
        w[f"Bit{i}"] = (r, A([0, 250, 0]) * (1 - u) + p1 * u + [0, (170 + 30 * i) * 4 * u * (1 - u), 0])
    w["Ball"], w["Wreck"] = end["Ball"], end["Wreck"]


def fires(w, t, which, first=0, smoke=False, again=999):
    """Balls of fire that swell and shrink; and smoke that rises from them. again: ticks until they start anew."""
    for i, (where, start, long, _) in enumerate(which):
        age, spot = (t - start) % again if again < 999 else t - start, A(where, float)
        burn = smooth(-1.4, min(.28 * long, 2), age) * smooth(long + .3, .6 * long, age)
        if burn > .45:
            kit.swell(w, f"Puff{first + i:02}", f"Turn{first + i:02}", spot + [0, 6 * age, 0], (.2, 1, .1), burn)
        drift = smooth(1, 4, age)
        if smoke and drift > .45:
            j = first + len(which) + i
            kit.swell(w, f"Puff{j:02}", f"Turn{j:02}", spot + [24 * (i - 1), 30 + 20 * age, -10], (.2 * (i - 1), 1, 0), drift)


def dying(ticks=15):
    """Fires break out around the turret while it is thrown from side to side. The end meets the start."""
    poses = []
    jolts = A([(0, 0), (4, -3), (-7, 4), (6, 5), (-9, -4), (8, 3), (-6, 6), (9, -5), (-10, 5), (7, 6), (-8, -3), (6, 4), (-5, 3), (4, -2), (-2, 1), (0, 0)], float)
    for t in range(ticks + 1):
        roll, nod = jolts[t]
        tilt = np.sin(np.pi * t / ticks) ** 2
        w = pose(5 * np.sin(2 * np.pi * 3 * t / ticks), lean=turn(nod, 0, roll), shift=(1.6 * roll, 0, -nod), legs=[3 * np.sin(2 * np.pi * 5 * t / ticks + q) - 3 * np.sin(q) for q in range(4)],
                 shins=[.6 * abs(roll)] * 4, Turret=(turn(4 * tilt, 0, 10 * tilt), (0, -3 * tilt, 0)))
        fires(w, t, SMALL, again=ticks)
        poses.append(w)
    return poses


def exploding(ticks=12, gone=6):
    """It goes up in flames; when they thin out, its pieces come down."""
    poses = []
    for t in range(ticks + 1):
        shake = 8 * np.sin(2.6 * t)
        w = pose(lean=turn(.6 * shake, 0, shake), Turret=turn(3 * t, 0, 4 * t))
        fires(w, 15 + t, SMALL)
        if t > gone:
            start = dict(w)
            put_away(RIG, w, "Base")
            burst(w, start, t - gone, ticks - gone)
        fires(w, t, LARGE, len(SMALL), smoke=True)
        poses.append(w)
    return poses


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    pieces = ("Leg0", "Leg1", "Leg2", "Leg3", "Shin0", "Shin1", "Shin2", "Shin3", "Ball", *(f"Bit{i}" for i in range(6)))
    ways = [falls.spun(falls.flung(RIG, exploding(), 1.25, seed, pieces, 24), yaw) for seed, yaw in ((1, 75), (2, 160), (3, -95))]
    return {6: ways, 5: falls.last_of(ways, RIG, "Puff", "Turn")}


def sequences():
    return {0: ("idle and moving", floating()), 1: ("attack", firing(4, 2, 1)), 3: ("dying", dying()), 4: ("hit", struck()), 5: ("dead", [wreck()]),
            6: ("exploding", exploding()), 7: ("firing a grenade", firing(10, 5, 1.6))}


# ---- skin ----

SPRITE = kit.Collection(22, kit.MARATHON)
CLUTS = [SPRITE.ramps(i) for i in range(len(SPRITE.cluts))]


class Joined:
    """Several of the sprite's colour ramps as one."""

    def __init__(self, *which):
        self.ramps = [np.vstack([clut[r] for r in which]) for clut in CLUTS]
        sizes = [len(CLUTS[0][r]) for r in which]
        ends = np.cumsum([0] + sizes)
        self.inks = [(a / (ends[-1] - 1), (b - 1) / (ends[-1] - 1)) for a, b in zip(ends, ends[1:])]

    def __call__(self, ink, v):
        low, high = self.inks[ink]
        return low + (high - low) * np.clip(v, .01, .99)


PAINT = Joined(0, 3, 2)  # teal, yellow, red
RUSTED = Joined(1, 4)
SENSED = Joined(1, 2, 4)
BURNT = Joined(0, 1, 3, 5)


def steel(p, n, ao, edge, high=.62):
    """Painted armour: chipped and streaked, light where it faces up."""
    old = .20 * (noise(p * .02, 3) - .5) + .16 * (noise(p * [.09, .02, .09], 5) - .5)
    v = .16 + high * smooth(-.55, .95, .9 * n[:, 1] + .30 * np.hypot(n[:, 0], n[:, 2])) * (1 + old)
    return np.clip(v + .30 * np.clip(edge - .5, 0, 1), 0, 1) * (.08 + .92 * ao ** 1.5)


def base(p, n, ao, edge):
    """The hull: darker than its plates, black in the vents."""
    far = np.max([np.abs(p[:, 0] + p[:, 2]), np.abs(p[:, 0] - p[:, 2])], axis=0) * .7071
    plate_ = smooth(SIDE + 1, SIDE + 6, far) * (p[:, 1] < 188) + (p[:, 1] >= 232)
    v = steel(p, n, ao, edge, .60) - .04
    seams = smooth(1.6, .5, np.abs((p[:, 1] - 150) % 27 - 13)) * (far < SIDE + 1) * (p[:, 1] < 200)
    return v * (.24 + .76 * plate_) * (1 - .6 * seams)


GLYPHS = [(34, 9), (50, 3), (64, 8), (80, 5), (95, 9), (110, 4), (124, 8)]


def leg_paint(p, n, ao, edge):
    """Teal, with a warning patch low on one face, or red signs down it."""
    quarter = np.argmax([p[:, 2], p[:, 0], -p[:, 2], -p[:, 0]], axis=0)
    a = np.radians(A(LEGS, float)[quarter])
    q = np.stack([p[:, 0] * np.cos(a) - p[:, 2] * np.sin(a), p[:, 1], p[:, 0] * np.sin(a) + p[:, 2] * np.cos(a)], 1)
    s, t, o = along(q)
    lit = smooth(-.6, .95, n[:, 1] * .8 + .45 * np.hypot(n[:, 0], n[:, 2]))
    old = .22 * (noise(p * .025, 3) - .5) + .22 * (noise(p * .06, 6) - .5)
    v = .05 + .60 * lit * (1 + old) + .26 * np.clip(edge - .5, 0, 1)
    shade = (.08 + .92 * ao ** 1.5)
    slot = (np.abs(t) < 8) * (o < np.interp(s, [0, 150], [16, 40])) * (s > 4) * (s < 130)
    v = v * shade * (1 - .75 * slot)
    out_ = PAINT(0, v)
    face = (t < -7) & (o > -6)
    patch = face & (quarter % 2 == 0) & (s > 88) & (s < 124) & (t < -11) & (t > -40)
    stripe = ((t + .75 * (s - 88)) % 15) < 7.5
    out_ = np.where(patch, PAINT(1, np.where(stripe, .74, .03) * (.5 + .5 * shade)), out_)
    signs = np.zeros(len(p), bool)
    for i, (at, wide) in enumerate(GLYPHS):
        x, y = t + 20 + .06 * s, s - at
        ring_ = np.abs(np.hypot(x, y) - 4.2) < 1.7
        bar = (np.abs(x + (i % 3 - 1) * 4) < 1.7) & (np.abs(y) < 6)
        dash = (np.abs(y - (i % 2) * 4 + 2) < 1.6) & (np.abs(x) < wide * .8)
        signs |= [ring_ | bar, bar | dash, dash | ring_][i % 3] & (np.abs(y) < 6.5)
    return np.where(face & (quarter % 2 == 1) & signs, PAINT(2, .80 * (.5 + .5 * shade)), out_)


def rusty(p, n, ao, edge):
    """Grey metal with rust in patches."""
    v = (.20 + .34 * smooth(-.6, 1, n[:, 1] + .3) + .26 * (noise(p * .05, 2) - .5) + .4 * np.clip(edge - .45, 0, 1)) * (.10 + .90 * ao ** 1.4)
    rust = noise(p * .035, 7) + .5 * noise(p * .13, 8) - .25
    return np.where(rust > .66, RUSTED(1, v * .85), RUSTED(0, v * .8))


def striped(p, n, ao, edge):
    """Yellow and black: slanted on the turret and the tank, blocks around the deck, which is dark on top."""
    worn = 1 - .5 * smooth(.62, .78, noise(p * .05, 4)) - .25 * (noise(p * .2, 6) - .5)
    around = lambda x, z: np.degrees(np.arctan2(x, z))
    a, b, c = around(p[:, 0], p[:, 2]), around(p[:, 0] - TOP[0], p[:, 2] - TOP[2]), around(p[:, 0] - TANK[0], p[:, 2] - TANK[2])
    deck_, tank_ = p[:, 1] < 300, np.hypot(p[:, 0] - TANK[0], p[:, 2] - TANK[2]) < 36
    turns = np.where(deck_, (a + .5 * (p[:, 1] - 256)) / 22.5, np.where(tank_, (c + 2.8 * (p[:, 1] - 353)) / 60, (b + .85 * (p[:, 1] - 366)) / 27.7))
    share = np.where(deck_, .50, .47)
    v = np.where(turns % 1 < share, .95 * worn, .04)
    far = np.hypot(p[:, 0], p[:, 2])
    flat = deck_ & (np.abs(n[:, 1]) > .6)
    v = np.where(flat, np.where(far > 184, v * .8, .03 + .05 * noise(p * .06, 3)), v)
    return np.clip(v, 0, 1) * (.15 + .85 * ao ** 1.2)


def gunmetal(p, n, ao, edge):
    v = .10 + .16 * smooth(-.2, 1, n[:, 1]) + .08 * (noise(p * .05, 3) - .5) + .5 * np.clip(edge - .48, 0, 1)
    return np.clip(v, .01, 1) * (.1 + .9 * ao ** 1.4)


def pale(p, n, ao, edge):
    """Bright worn metal, black in its slots."""
    v = .36 + .40 * smooth(-.7, 1, n[:, 1]) + .14 * (noise(p * [.02, .3, .02], 3) - .5) + .14 * (noise(p * .06, 5) - .5) + .3 * np.clip(edge - .5, 0, 1)
    far = np.hypot(p[:, 0] - TOP[0], p[:, 2] - TOP[2])
    slot = (np.abs(p[:, 1] - 409.5) < 5.6) & (far < 104)
    v = v + .22 * (np.abs(p[:, 1] - 314.5) < 9) * (far < 84)
    return np.clip(v, 0, .97) * (.06 + .94 * ao ** 1.6) * (1 - .9 * slot)


def sphere(p, n, ao, edge):
    """Polished steel: black under the hull, bright below, where it mirrors the floor."""
    q = (p - A([0, 113, 0])) / 113
    v = .05 + .95 * smooth(-.10, -.66, q[:, 1] + .10 * (noise(p * .012, 8) - .5))
    return np.clip(v + .05 * (noise(p * .05, 9) - .5), 0, 1)


def eggshell(p, n, ao, edge):
    """Grey, with a red and rusty streak around it."""
    v = (.16 + .36 * smooth(-.8, 1, n[:, 1]) + .10 * (noise(p * .08, 2) - .5)) * (.2 + .8 * ao)
    a = np.arctan2(p[:, 0] - SENSOR[0], p[:, 2] - SENSOR[2])
    wave = p[:, 1] - 319 - 3.5 * np.sin(2 * a) - 5 * (noise(p * .12, 5) - .5)
    red, rust = np.abs(wave - 1) < 4.2, np.abs(wave + 1) < 7.2
    return np.where(red, SENSED(1, .66 * (.3 + .7 * ao)), np.where(rust, SENSED(2, .95 * (.3 + .7 * ao)), SENSED(0, v)))


def ruined(p, n, ao, edge):
    """Scorched plates that still glow where they were torn."""
    v = steel(p, n, ao, edge, .7) * (.30 + .70 * smooth(.40, .62, noise(p * .022, 12)))
    a = np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    v = np.where((p[:, 1] > 206) & (np.hypot(p[:, 0], p[:, 2]) > 155), BURNT(2, np.where(((a + .5 * (p[:, 1] - 256)) / 22.5 % 1 < .50) & (np.hypot(p[:, 0], p[:, 2]) > 178), .72, .06) * (.4 + .6 * noise(p * .04, 4))), np.where(p[:, 1] < 131, BURNT(1, v * .7), BURNT(0, v)))
    far = np.hypot(p[:, 0], p[:, 2])
    near = np.where((p[:, 1] > 206) & (far > 155), -edge_(p) * 2.2, np.where((p[:, 1] > 200) & (far < 152), crown_(p) * .45, hole(p))) + 5 * (noise(p * .09, 14) - .5)
    return np.where(near < 5, BURNT(3, .26 + .30 * smooth(5, -2, near)), v)


def billow(p, n, ao, edge):
    return .62 + .9 * (noise(p * .012, 6) - .5) + .5 * (noise(p * .04, 7) - .5)


HOT = [(40, 0, 0), (170, 16, 0), (254, 79, 1), (255, 160, 30), (254, 244, 149)]
MATERIALS = [
    Material(0, base, gloss=lambda v: .25 + .30 * v, relief=.3, grain=.6),
    Material(PAINT.ramps, leg_paint, gloss=.42, relief=.15, grain=.6, inks=PAINT.inks),
    Material(1, lambda *a: gunmetal(*a) * .8, gloss=.35, relief=.4),
    Material(1, sphere, glow=lambda v: .22 * smooth(.4, .9, v), gloss=.86, relief=0, grain=.12),
    Material(1, pale, gloss=lambda v: .45 + .25 * v, relief=.25, grain=.5),
    Material(RUSTED.ramps, rusty, gloss=.25, relief=.2, grain=.6, inks=RUSTED.inks),
    Material(3, striped, gloss=.40, relief=.12, grain=.5),
    Material(1, gunmetal, gloss=.55, relief=.3, grain=.4),
    Material(1, lambda p, n, ao, edge: .03 + .12 * smooth(.3, 1, n[:, 1]), gloss=.92, relief=0, grain=0),
    Material(1, kit.level(kit.plate, .52, 1.0), gloss=.45, relief=.2, grain=.4),
    Material(2, lambda p, n, ao, edge: (.58 + .30 * n[:, 1] + .10 * (noise(p * .05, 3) - .5)) * (.3 + .7 * ao), gloss=.55, relief=.1, grain=.4),
    Material(SENSED.ramps, eggshell, gloss=.6, relief=.1, grain=.3, inks=SENSED.inks),
    Material(BURNT.ramps, ruined, glow=lambda v: .95 * smooth(BURNT.inks[3][0] + .06, BURNT.inks[3][0] + .20, v), gloss=.3, relief=.25, grain=.6, inks=BURNT.inks),
    Material([[(224, 160, 0), (255, 192, 16)]] * 2, kit.level(kit.bright, .3, .8), glow=1, gloss=kit.GLASS, relief=0),
    Material([[(255, 222, 96), (255, 244, 170)]] * 2, kit.level(kit.bright, .5, 1), glow=1, gloss=kit.GLASS, relief=0),
    Material([HOT] * 2, billow, glow=kit.LASTING, gloss=kit.CLOUD),
    Material([HOT] * 2, billow, glow=1, gloss=kit.CLOUD),
    Material([[(0, 0, 0), (46, 44, 44), (120, 116, 114)]] * 2, kit.level(billow, .35, .75), glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("drone", "The first game's defense drone", 22, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="The sparks of a hit (2) stay sprites.", detail=.73,
             flash=(SHOT, (.85, .66, .10), 230)).main()
