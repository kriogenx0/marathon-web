"""The Pfhor fighter, modelled after its sprites (Shapes collection 9)."""
import numpy as np
from scipy.spatial.transform import Rotation

import kit
from kit import A, Biped, Creature, Glow, Material, chain, gem, loft_y, mirrored, noise, scatter, sides, slim, smooth, tear, tube
from rig import Part, Skeleton, aim, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

SKIN, ARMOUR, EYE, SHAFT, BLADE, CLAW, GORE, SPARK, HAZE, SMOKE, STAIN = range(11)

# ---- bones ----

THIGH, SHIN, UPPER_ARM, FOREARM, FIST = 228.0, 236.0, 136.0, 136.0, 42.0
ARM = unit([0.5, -0.86, 0.06])
STAFF_AT = A([430.0, 0, 0])
SPARK_AT = STAFF_AT + [0, 660, 0]
SHOCK = Glow("Shock", SPARK_AT)  # the charge round the blade
TRAIL = [f"Wisp{i}" for i in range(22)]  # what it leaves behind in the air
BODY = Biped(pelvis=(0, 520, 0), chest=(0, 575, -4), head=(0, 752, 6), hip=(35, 505, 0), thigh=THIGH, shin=SHIN,
             shoulder=(75, 712, -6), upper=UPPER_ARM, fore=FOREARM, fist=FIST, arm=ARM, prop=("Staff", STAFF_AT + [0, 400, 0]),
             more={name + twin: (None, tuple(SPARK_AT)) for name in ("Shock", *TRAIL) for twin in ("", "2")}
             | kit.gore_bones((0, 672, -22)))
RIG = Skeleton(BODY.bones)
J = RIG.joint


# ---- shapes, for the creature's left; the right is mirrored ----

def leg():
    """Long and lean; a small spur on the knee, a longer one that hooks down behind it."""
    h, k, a = J["ThighL"], J["ShinL"], J["FootL"]
    thigh = tube([h + [2, 6, 0], h + [8, -70, 8], h + [6, -150, 8], k + [0, 20, 2]], [30, 33, 26, 18])
    knee = ellipsoid((21, 27, 23), k + [0, 2, 8])
    shin = tube([k, k + [2, -62, -10], k + [1, -140, -6], a + [0, 6, 0]], [19, 24, 15, 13])
    front = chain([k + [4, 12, 18], k + [6, 22, 40], k + [8, 38, 54]], [11, 7, 2], 6)
    spur = chain([k + [0, -14, -14], k + [2, -26, -46], k + [3, -52, -66], k + [3, -80, -66]], [13, 10, 7, 2], 6)
    return union(thigh, knee, shin, front, spur, k=10)


def leg_bones(p):
    k = J["ShinL"][1]
    right = p[:, 0] < 0
    share = np.clip((k + 34 - p[:, 1]) / 68, 0, 1)
    side = np.where(right, "R", "L")
    share = share * share * (3 - 2 * share)
    share[(p[:, 2] < -30) & (p[:, 1] < k + 10)] = 1  # the spur
    return ["Thigh" + s for s in side], ["Shin" + s for s in side], share


def foot():
    a = J["FootL"]
    toes = [chain([a + [0, -6, 6], a + [x * .55, -22, 44], a + [x, -30, 84]], [17, 12, 8.5], 6) for x in (-26, 2, 30)]
    heel = chain([a + [0, -4, 0], a + [0, -28, -34]], [15, 8], 6)
    return union(ellipsoid((19, 18, 22), a), *toes, heel, k=9)


def claws():
    a = J["FootL"]
    return union(*[cone(a + [x, -30, 86], a + [x * 1.12, -37, 112], 7.5, 1.5) for x in (-26, 2, 30)])


def arm():
    s, e, w = J["UArmL"], J["LArmL"], J["HandL"]
    return union(cone(s, e, 23, 16), ellipsoid((20, 44, 21), s + ARM * 50 + [2, 0, 4]),
                 cone(e, e + ARM * 52, 17, 19), cone(e + ARM * 52, w, 18, 12), k=10)


def arm_bones(p):
    share = np.clip(((p - J["LArmL"]) * [np.sign(1), 1, 1] @ ARM + 22) / 44, 0, 1)
    return ["UArmL"] * len(p), ["LArmL"] * len(p), share * share * (3 - 2 * share)


TRUNK = .75  # the width of the trunk and what is worn on it
ACROSS = unit(np.cross(ARM, [0, 0, 1]))  # the knuckles' side of the closed fist


def hand():
    w = J["HandL"]
    grip = w + ARM * FIST
    out = [ellipsoid((19, 19, 32), w + ARM * 22 + ACROSS * 12), cone(w - ARM * 8, w + ARM * 14, 15, 16)]
    for i, z in enumerate((-22, -7.5, 7.5, 22)):
        ring = [grip + ARM * (21 * np.cos(t)) + ACROSS * (21 * np.sin(t)) + [0, 0, z] for t in (2.2, 1.1, 0.0, -1.2, -2.3)]
        out.append(chain(ring, [8.5, 8.5, 8, 7.5, 6], 2))
    thumb = chain([w + ARM * 14 + [0, 0, 26], grip - ARM * 8 - ACROSS * 27 + [0, 0, 24], grip + ARM * 20 - ACROSS * 25 + [0, 0, 14]], [12, 10, 8], 4)
    return union(*out, thumb, k=2.5)


def torso():
    ribs = union(ellipsoid((82, 88, 58), (0, 668, -4)), ellipsoid((40, 32, 30), (32, 716, 32)),
                 ellipsoid((40, 32, 30), (-32, 716, 32)), cone((-78, 712, -6), (78, 712, -6), 34, 34), k=18)
    waist = loft_y([(500, 60, 44), (540, 50, 38), (590, 44, 34), (630, 60, 44)])
    neck = union(cone((0, 715, -4), (0, 775, 8), 38, 26), cone((36, 720, 22), (10, 772, 26), 9, 7),
                 cone((-36, 720, 22), (-10, 772, 26), 9, 7), k=10)
    return union(slim(union(ribs, waist, ellipsoid((66, 42, 46), (0, 508, -2)), k=16), TRUNK), neck, k=16)


def torso_bones(p):
    y = p[:, 1]
    low, high = np.clip((y - 545) / 60, 0, 1), np.clip((y - 738) / 34, 0, 1)
    top = y > 700
    return (np.where(top, "Chest", "Pelvis").tolist(), np.where(top, "Head", "Chest").tolist(), np.where(top, high, low))


def skull():
    """A smooth cap over three eyes that sit close together, drawn out behind into a thin horn."""
    dome = union(ellipsoid((43, 40, 50), (0, 838, 2)), ellipsoid((34, 34, 40), (0, 836, -34)), ellipsoid((31, 38, 28), (0, 806, 22)), k=16)
    horn = tube([(0, 838, -56), (0, 828, -92), (0, 806, -122), (0, 792, -150), (0, 794, -172)], [22, 14, 9, 5.5, 1.5])
    brow = tube([(-36, 836, 34), (-22, 862, 42), (0, 871, 44), (22, 862, 42), (36, 836, 34)], [7, 8, 8, 8, 7])
    return cut(union(dome, horn, brow, k=11), ellipsoid((29, 25, 14), (0, 837, 55)), k=5)


EYES = [(0, 850, 45), (-15.5, 829, 46), (15.5, 829, 46)]


def eyes():
    return union(*[ellipsoid((13, 12, 11), at) for at in EYES])


def mask():
    """A long muzzle over the mouth, slotted down its front."""
    shell = tube([(0, 812, 38), (0, 786, 48), (0, 752, 48)], [33, 34, 25])
    keel = cone((0, 812, 68), (0, 750, 68), 10, 8)
    slots = [place(box((2.6, 26, 16), r=1.5), at=(x, 780, 82), rz=x * .3) for x in (-20, -8, 8, 20)]
    return cut(slim(union(shell, keel, k=8), .92), *slots, ellipsoid((60, 16, 44), (0, 834, 60)), k=3)


def tubes():
    """Breathing tubes: out of the mask, up in a loop beside the neck, down into the back."""
    line = tube([(26, 768, 46), (52, 772, 36), (76, 796, 14), (84, 800, -16), (74, 776, -46), (48, 736, -70)], [8.5] * 6, 6)
    left = bump(line, lambda p: 1.7 * np.sin((p[:, 2] - p[:, 0]) * .42))
    return union(left, mirrored(left))


def cuirass():
    """Smooth plates over chest and back, wide open at the collar, drawn to a point over the belly."""
    body = union(ellipsoid((112, 92, 80), (0, 676, -8)), ellipsoid((58, 60, 52), (0, 618, 6)), k=26)
    throat = ellipsoid((70, 58, 74), (0, 746, 66))
    hollow = union(ellipsoid((96, 80, 64), (0, 676, -10)), ellipsoid((50, 60, 42), (0, 616, 4)), k=20)
    shell = cut(body, hollow, throat, cone((0, 700, -4), (0, 830, 8), 52, 58), lambda p: p[:, 1] - 582 - .35 * np.abs(p[:, 0]), k=6)
    rim = tube([(-70, 770, 24), (-58, 720, 54), (-28, 692, 72), (0, 686, 76), (28, 692, 72), (58, 720, 54), (70, 770, 24)], [6, 7, 7, 7, 7, 7, 6])
    folds = [tube([(x * 92, 716, 26), (x * 54, 668, 66), (x * 8, 632, 62)], [4, 6, 4]) for x in (-1, 1)]
    pack = union(ellipsoid((46, 62, 28), (0, 690, -80)), torus_at((0, 692, -99), 32, 6), k=6)
    spine = union(*[ellipsoid((24 - i * 3, 12, 14), (0, 636 - i * 18, -72 + i * 3)) for i in range(3)])
    return slim(union(shell, rim, *folds, pack, spine, k=8), TRUNK)


def torus_at(c, radius, thick):
    f = torus(radius, thick, c)
    return lambda p: f((p - A(c, np.float32)) * A([1, .72, 1], np.float32) + A(c, np.float32))


def pauldron():
    """Slopes off the shoulder and ends in two torn points."""
    s = J["UArmL"]
    cap = cut(ellipsoid((50, 50, 56), s + [2, 0, 0]), ellipsoid((40, 44, 46), s + [-2, -12, 0]), place(box((120, 60, 120), r=2), at=s + [0, -84, 0], rz=-18), k=4)
    points = [tube([s + [20, 18, z], s + [46, -4, z * 1.15], s + [66, -26, z * 1.3]], [19, 15, 2]) for z in (-26, 18)]
    ridge = tube([s + [-30, 42, 30], s + [10, 50, 8], s + [38, 20, -8]], [9, 9, 6])
    return union(cap, *points, ridge, k=9)


def bracer():
    """A drop of armour, thickest at the elbow, where it ends in a blunt point."""
    e, w = J["LArmL"], J["HandL"]
    shell = tube([e - ARM * 34, e - ARM * 8, e + ARM * 34, w - ARM * 40, w - ARM * 4], [8, 29, 34, 25, 17])
    seam = [lambda p: np.abs((p - A(e, np.float32)) @ A(ARM, np.float32) - 96) - 2, lambda p: -(shell(p) + 3)]
    ridge = tube([e - ARM * 40 + ACROSS * 6, e + ARM * 10 + ACROSS * 33, w - ARM * 20 + ACROSS * 22], [5, 7, 4])
    return cut(union(shell, ridge, k=8), both(*seam), k=2)


def loincloth():
    """A narrow tongue in front, a broad one behind, round over the hips."""
    belt = both(ellipsoid((84, 74, 64), (0, 512, -4)), box((100, 25, 90), (0, 524, 0), r=6))
    front = loft_y([(316, 3, 4), (380, 15, 8), (450, 31, 12), (530, 60, 15)])
    back = loft_y([(306, 10, 8), (335, 27, 13), (430, 45, 18), (530, 66, 20)])
    hips = [ellipsoid((30, 44, 48), (x * 66, 496, -6)) for x in (-1, 1)]
    crease = lambda p: 2.4 * np.cos(p[:, 0] * .15)
    return slim(union(belt, place(bump(front, crease), at=(0, 0, 46)), place(back, at=(0, 0, -50)), *hips, k=11), TRUNK)


def thigh_plate():
    """A long leaf down the outside of the thigh."""
    h = J["ThighL"]
    return cut(ellipsoid((30, 88, 32), h + [20, -92, 9]), ellipsoid((34, 120, 42), h + [-3, -92, 9]), k=4)


def on_staff(s, x=0.0, z=0.0):
    return STAFF_AT + [x, s, z]


def shaft():
    wave = [on_staff(s, 5 * np.sin(s * .034), 4 * np.cos(s * .041)) for s in np.linspace(120, 590, 13)]
    tail = [on_staff(118), on_staff(84, 12), on_staff(44, -4), on_staff(0, 2)]
    blade = union(chain(tail, [12, 15, 11, 1.5], 8), place(ellipsoid((22, 52, 7)), at=on_staff(62)), k=9)
    return union(chain(wave, [10.5] * 13, 8), blade, *[ellipsoid((15, 9, 15), on_staff(s)) for s in (130, 520)], k=6)


def collar():
    """A knot of bright beads that holds the blade."""
    beads = [ellipsoid((15, 19, 15), on_staff(576 + 24 * (i % 2), 19 * np.cos(i * 1.05), 19 * np.sin(i * 1.05))) for i in range(6)]
    return union(*beads, ellipsoid((17, 20, 17), on_staff(560)), k=3)


def blade():
    """Leaves of crystal, folded round a long point."""
    leaves = [gem(on_staff(654 + 14 * (i % 2), 19 * np.cos(a), 15 * np.sin(a)), 70, 20, 15, -11 * np.cos(a)) for i, a in enumerate(np.arange(4) * np.pi / 2 + .5)]
    return union(gem(on_staff(692), 114, 30, 22), *leaves, k=2)


def needles():
    """The charge: a small knot of light that spits thin sparks to all sides."""
    r = np.random.RandomState(4)
    out = [bump(ellipsoid((33, 33, 33), SPARK_AT), lambda p: 9 * (noise(p * .09, 5) - .5))]
    for i, z in enumerate(np.linspace(-.97, .97, 64)):
        way = unit(A([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z], float) + r.uniform(-.25, .25, 3))
        far = 44 + 50 * r.uniform() ** 2
        bend = r.uniform(-11, 11, 3)
        out.append(tube([SPARK_AT, SPARK_AT + way * far * .6 + bend, SPARK_AT + way * far], [6, 3.4, 1.6], 1))
    return union(*out, k=2)


def wisp(seed):
    """A tuft of the trail: frayed strands side by side, no two tufts alike."""
    r = np.random.RandomState(20 + seed)
    out = []
    for i in range(5):
        x, z = r.uniform(-24, 24, 2) * (i > 0)
        y, half, lean = r.uniform(-34, 34) * (i > 0), r.uniform(26, 62), r.uniform(-16, 16, 2)
        fat = r.uniform(5, 11) + 7 * (i == 0)
        out.append(tube([SPARK_AT + [x - lean[0], y - half, z - lean[1]], SPARK_AT + [x, y, z], SPARK_AT + [x + lean[0], y + half, z + lean[1]]], [2, fat, 2], 3))
    return union(*out, k=4)


def parts():
    return [
        *sides(RIG, leg(), SKIN, leg_bones, voxel=5, keep=.30),
        *sides(RIG, foot(), SKIN, "Foot", voxel=4, keep=.24),
        *sides(RIG, claws(), SHAFT, "Foot", voxel=3.2, keep=.3),
        *sides(RIG, arm(), SKIN, arm_bones, voxel=5, keep=.32),
        *sides(RIG, hand(), SKIN, "Hand", voxel=3.6, keep=.2),
        Part(torso(), SKIN, torso_bones, voxel=6, keep=.36),
        Part(skull(), SKIN, "Head", voxel=3.6, keep=.22),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.35),
        Part(mask(), ARMOUR, "Head", voxel=2.8, keep=.16),
        Part(tubes(), ARMOUR, "Chest", voxel=3.6, keep=.36),
        Part(cuirass(), ARMOUR, "Chest", voxel=4.4, keep=.17),
        *sides(RIG, pauldron(), ARMOUR, "Chest", voxel=4, keep=.17),
        *sides(RIG, bracer(), ARMOUR, "LArm", voxel=4, keep=.24),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.22),
        *sides(RIG, thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.34),
        Part(shaft(), SHAFT, "Staff", voxel=4, keep=.28),
        Part(collar(), CLAW, "Staff", voxel=3.4, keep=.22),
        Part(blade(), BLADE, "Staff", voxel=3.4, keep=.16),
        *kit.gore((0, 672, -22), 1, GORE, pool=(kit.stains(1), STAIN)),
        Part(needles(), SPARK, kit.twins("Shock"), voxel=3, keep=.5, scene=False),
        Part(ellipsoid((68, 68, 68), SPARK_AT), HAZE, kit.twins("Shock"), voxel=9, keep=.5, scene=False),
        *[Part(wisp(i), SMOKE, kit.twins(name), voxel=4, keep=.16, scene=False) for i, name in enumerate(TRAIL)],
    ]


# ---- poses ----

def pose(shock=0.0, trail=(), gores=None, apart=(), **body):
    """Biped.pose with the staff as the prop, gore set free. shock: how strong the
    charge round its blade is; trail: where it hangs in the air, which way, and how thick."""
    w = BODY.pose(RIG, **{"pelvis": (0, 500, 0), "grip_l": -70, "grip_r": 70, **body})
    kit.put_away(RIG, w, *(name + twin for name in ("Shock", *TRAIL) for twin in ("", "2")))
    if shock:
        kit.swell(w, "Shock", "Shock2", tip(w), w["Staff"][0] @ A([0, 1, 0]), shock)
    for name, (at, way, size) in zip(TRAIL, trail):
        kit.swell(w, name, name + "2", at, way, size)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


def tip(world):
    r, at = world["Staff"]
    return at + r @ (SPARK_AT - J["Staff"])


GUARD = dict(pelvis=(0, 408, -20), hips=turn(4), chest=turn(10, -8), head=turn(-2, 0),
             foot_l=(102, 0, 26), foot_r=(-116, 0, -14), toes_l=turn(0, 28), toes_r=turn(0, -30),
             knee_l=(.54, 0, 1), knee_r=(-.58, 0, 1), elbow_l=(.55, -1, -.3), elbow_r=(-.55, -1, -.3),
             prop=(-46, 560, 150), prop_way=(-.41, .85, .27), grip_l=-72, grip_r=96)
RUN = dict(hips=turn(8), chest=turn(13), head=turn(-3), prop=(34, 580, 156), prop_way=(.61, .71, .33),
           grip_l=78, grip_r=-88, elbow_l=(.6, -1, -.2), elbow_r=(-.7, -.8, -.5))


def run():
    return [pose(**{**RUN, **legs}) for legs in kit.stride()]


RAISED = {**GUARD, "chest": turn(-8, -14), "prop": (-52, 752, 70), "prop_way": (.42, .72, -.55), "grip_l": -84, "grip_r": 70,
          "pelvis": (0, 424, -30), "elbow_l": (.8, .1, .6), "elbow_r": (-1, 0, .3)}
STRUCK = {**GUARD, "chest": turn(26, 22), "head": turn(4, 0), "prop": (30, 455, 196), "prop_way": (-.30, -.56, .77), "grip_l": -96, "grip_r": 34,
          "pelvis": (0, 396, 14), "foot_l": (150, 0, -30), "foot_r": (-168, 0, 60), "elbow_l": (1, 0, -.4), "elbow_r": (-1, .1, -.3)}


def between(a, b, u):
    """The arguments of a pose on the way from one to another."""
    out = {}
    for name in a:
        x, y = A(a[name], float), A(b[name], float)
        if x.shape == (3, 3):
            q = Rotation.from_matrix(x)
            out[name] = (q * Rotation.from_rotvec((q.inv() * Rotation.from_matrix(y)).as_rotvec() * u)).as_matrix()
        else:
            out[name] = x + (y - x) * u
    return out


def swing(t):
    """t in ticks: it charges the staff, lifts it and brings it down on the 12th."""
    if t < 9:
        return between(GUARD, RAISED, smooth(1, 8, t))
    return between(RAISED, STRUCK, smooth(9.5, 13, t))


def attack():
    out = []
    for t in range(17):
        # The wisps lie along the last ticks' way as two strands that wind about each
        # other, thinner the older they are.
        past = np.linspace(t, max(t - 5.5, 3), 24)
        path = np.array([tip(pose(**swing(at))) for at in past])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        on = lambda d: A([np.interp(d, run, path[:, k]) for k in range(3)])
        trail = []
        for i in range(len(TRAIL)):
            d = 40 + 46 * i
            if d < run[-1]:
                way = on(d + 25) - on(d - 25)
                side = np.cross(way, [.3, .2, 1])
                side /= np.linalg.norm(side) + 1e-6
                old = i / len(TRAIL)
                trail.append((on(d) + side * (22 + 14 * old) * np.sin(1.3 * i + np.pi * (i % 2)), way, .95 - .7 * old))
        out.append(pose(**swing(t), shock=float(smooth(.5, 3, t)), trail=trail))
    return out


HIT = dict(pelvis=(0, 505, -34), hips=turn(-6, 14), chest=turn(-20, 20), head=turn(-34, 10), foot_l=(28, 0, 20), foot_r=(-18, 26, -84),
           toes_r=turn(40), prop=(0, 610, 96), prop_way=(-.62, .74, .2), grip_l=-80, grip_r=88)
REEL = dict(gores="bleed", pelvis=(0, 478, -50), hips=turn(-14), chest=turn(-30, -12), head=turn(-44), foot_l=(34, 128, 96), toes_l=turn(-24),
            foot_r=(-36, 0, -26), prop=(-220, 620, 60), prop_way=(-.52, .8, .1), grip_r=-10,
            hand_l=(262, 650, 40), elbow_l=(.3, -1, -.3), elbow_r=(-.4, -1, -.3))


def lying(yaw=0.0, knees=1.0, arms=0):
    return pose(**kit.lying(yaw, knees, arms))


def dying_soft():
    return [
        pose(**REEL),
        pose(gores="bleed", pelvis=(0, 262, -110), hips=turn(-34), chest=turn(-40, -10), head=turn(-20, 12), foot_l=(104, 0, 90), foot_r=(-70, 0, 60),
             toes_l=turn(0, 20), prop=(-270, 330, 10), prop_way=(-.93, .2, .1), grip_r=-20, hand_l=(250, 330, -80),
             elbow_l=(.3, -1, -.3), elbow_r=(-.4, -1, -.3)),
        lying(knees=1.15),
    ]


def dying_hard():
    burst = dict(pelvis=(0, 470, -60), hips=turn(-10), chest=turn(-24, 6), head=turn(-30), foot_l=(90, 0, 40), foot_r=(-90, 0, -20),
                 prop=(-300, 560, 40), prop_way=(-.66, .7, .2), hand_l=(290, 640, 20), hand_r=(-270, 640, 20))
    out = [pose(**REEL)]
    for t, y, lean in ((.25, 440, -30), (.5, 330, -48), (.75, 190, -66)):
        gores, apart = kit.burst(t)
        out.append(pose(**{**burst, "pelvis": (0, y, -70), "hips": turn(lean), "chest": turn(lean - 14),
                           "prop": (-300 - 60 * t, 540 * (1 - t) + 30, 40), "prop_way": (-.9, .7 * (1 - 1.2 * t), .2),
                           "gores": gores, "apart": apart}))
    out.append(remains())
    return out


def remains(yaw=0.0):
    w = lying(yaw=yaw, knees=.3)
    kit.strew(RIG, w, yaw)
    return w


def sequences():
    corpses = [lying(knees=1.15)] * 6
    return {0: ("moving", run()), 1: ("dying (hard)", kit.play(RIG, pose(**GUARD), dying_hard(), 3)), 2: ("attacking", attack()),
            3: ("dying (soft)", kit.play(RIG, pose(**GUARD), dying_soft(), 6)), 4: ("being hit", [pose(**HIT)]), 5: ("dead (soft)", corpses),
            6: ("dead (hard)", [remains()] * 2), 7: ("stationary", [pose(**GUARD)]), 12: ("teleporting", 7)}


# ---- skin ----

def ramp(*hexes):
    return [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in hexes]


GREEN = ramp("020f08", "052c18", "084927", "0b6737", "1a9153", "2aba6f", "39e48b", "a8ffd2")
BLUE = ramp("000e0f", "00292e", "00515d", "006c7c", "00879b", "00b0c9", "a5f2ff", "ffffff")
MINT = ramp("020f08", "052c18", "0b6737", "137c45", "22a661", "39e48b", "b5ffd8", "ffffff")
VARIANTS = [
    (GREEN, BLUE),
    (ramp("0d0008", "290016", "430024", "5f0033", "7a0041", "94004f", "b0005e", "f07ab4"), BLUE),
    (ramp("130700", "391500", "5f2200", "843000", "aa3d00", "d04a00", "f65800", "ffc08c"), MINT),
    (ramp("010014", "03003b", "050062", "07009d", "0900c4", "0b00eb", "2a26ff", "a5a8ff"), MINT),
    (ramp("060606", "101010", "1a1a1a", "242424", "303030", "3e3e3e", "505050", "9a9a9a"), MINT),
]
BONE = ramp("14140f", "29271e", "514e3c", "7a765a", "a29d78", "cbc496", "e1ddc3", "f4f1e0")
RED = ramp("270000", "620000", "9d0000", "d80000", "ff1a10", "ff5a40", "ffc0b0", "ffffff")
WOOD = ramp("0a0606", "211113", "321c1f", "432322", "65393a", "815450", "a36f67", "cfa093")
YELLOW = ramp("282700", "4f4f00", "767500", "9d9d00", "c5c400", "eceb00", "ffff60", "ffffd0")
# Warm enough for the shader to burn it like fire, not smoke.
FLARE = ramp("000000", "6a6448", "b4aa80", "dcd2a4", "f6ecc4")
CHARGE = ramp("000000", "5a5a50", "a5a290", "dcd8b0", "fff8d8")


def hide(p, n, ao, edge):
    """Smooth, stretched over long muscles, dark where the light doesn't reach."""
    v = .43 + .46 * (noise(p * [.10, .015, .10], 4) - .5) + .28 * (noise(p * .02, 1) - .5) + .05 * n[:, 1] + .10 * n[:, 2]
    v = v * (.62 + .38 * smooth(60, 330, p[:, 1]) + .34 * smooth(735, 790, p[:, 1]))  # dusty towards the feet, a pale skull
    return np.clip(v + .2 * (edge - .5), 0, 1) * (.04 + .96 * smooth(.2, 1.0, ao) ** 1.4)


def shell(p, n, ao, edge):
    """Lacquer, light above and nearly black below, as the sprite is painted."""
    return np.clip(kit.lacquer(p, n, ao, edge) * (.74 + .42 * n[:, 1] + .16 * n[:, 2]), 0, .95)


def crackle(p, n, ao, edge):
    return .55 + 1.1 * (noise(p * .05, 6) - .5) + .5 * (noise(p * .12, 7) - .5)


MATERIALS = [
    Material([BONE] * 5, hide, gloss=.22, relief=.6, grain=.45),
    Material([v[0] for v in VARIANTS], shell, gloss=lambda v: .30 + .30 * v, relief=.5, grain=.6),
    Material([RED] * 5, kit.level(kit.eye, .3, .62), glow=.7, gloss=.55, relief=0),
    Material([WOOD] * 5, kit.level(kit.grain, 0, .6), gloss=.25),
    Material([v[1] for v in VARIANTS], kit.level(kit.crystal, 0, .72), glow=lambda v: .15 * v, gloss=.7),
    Material([v[0] for v in VARIANTS], kit.horn, gloss=lambda v: .30 + .30 * v),
    Material([YELLOW] * 5, kit.wet, gloss=.6),
    Material([CHARGE] * 5, kit.level(crackle, .2, .72), glow=.45, gloss=.1, relief=0),
    Material([FLARE] * 5, kit.level(crackle, .6, .95), glow=kit.LASTING, gloss=kit.CLOUD, relief=0),
    Material([FLARE] * 5, kit.level(crackle, .5, .9), glow=kit.LASTING, gloss=kit.CLOUD, relief=0),
    Material([YELLOW] * 5, kit.level(kit.wet, .12, .55), gloss=.5),
]

if __name__ == "__main__":
    Creature("fighter", "The Pfhor fighter", 9, RIG, parts, sequences(), MATERIALS, scale=.95,
             stays="The blood splash (8), the bolt (9) and its explosions (10, 11) stay sprites.", detail=1.4, flash=(SHOCK, (.5, .48, .32), 300)).main()
