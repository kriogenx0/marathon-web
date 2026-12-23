"""The Pfhor fighter, modelled after its sprites (Shapes collection 9)."""
import numpy as np

import kit
from kit import A, Biped, Creature, Material, chain, gem, loft_y, mirrored, scatter, sides, slim, tear
from rig import Part, Skeleton, aim, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

SKIN, ARMOUR, EYE, SHAFT, BLADE, CLAW, GORE, SPARK = range(8)

# ---- bones ----

THIGH, SHIN, UPPER_ARM, FOREARM, FIST = 228.0, 236.0, 136.0, 136.0, 42.0
ARM = unit([0.5, -0.86, 0.06])
STAFF_AT = A([430.0, 0, 0])
# Sparks lie folded inside the blade and open when it strikes; gore hides in
# the chest until it bursts.
SPARKS = 9
SPARK_AT = STAFF_AT + [0, 672, 0]
BODY = Biped(pelvis=(0, 520, 0), chest=(0, 575, -4), head=(0, 752, 6), hip=(35, 505, 0), thigh=THIGH, shin=SHIN,
             shoulder=(75, 712, -6), upper=UPPER_ARM, fore=FOREARM, fist=FIST, arm=ARM, prop=("Staff", STAFF_AT + [0, 400, 0]),
             more={f"Spark{i}": ("Staff", tuple(SPARK_AT)) for i in range(SPARKS)}
             | kit.gore_bones((0, 672, -22)))
RIG = Skeleton(BODY.bones)
J = RIG.joint


# ---- shapes, for the creature's left; the right is mirrored ----

def leg():
    h, k, a = J["ThighL"], J["ShinL"], J["FootL"]
    thigh = union(cone(h + [2, 6, 0], h + [4, -80, 4], 33, 33), cone(h + [4, -80, 4], k + [0, 26, 2], 32, 21),
                  ellipsoid((25, 78, 30), h + [10, -86, 12]), k=16)
    knee = union(ellipsoid((25, 30, 26), k + [0, 4, 10]), k=6)
    shin = union(cone(k, a + [0, 30, 0], 23, 14), ellipsoid((23, 70, 27), k + [2, -70, -14]), k=14)
    spur = chain([k + [0, -16, -16], k + [2, -32, -52], k + [3, -20, -86]], [13, 9, 2.5], 6)
    return union(thigh, knee, shin, spur, cone(a + [0, 34, 0], a + [0, 0, 0], 14, 16), k=12)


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
    for i, z in enumerate((-27, -9, 9, 27)):
        ring = [grip + ARM * (21 * np.cos(t)) + ACROSS * (21 * np.sin(t)) + [0, 0, z] for t in (2.2, 1.1, 0.0, -1.2, -2.3)]
        out.append(chain(ring, [9.5, 9.5, 9, 8.5, 7], 3))
    thumb = chain([w + ARM * 14 + [0, 0, 26], grip - ARM * 8 - ACROSS * 27 + [0, 0, 24], grip + ARM * 20 - ACROSS * 25 + [0, 0, 14]], [12, 10, 8], 4)
    return union(*out, thumb, k=4)


def torso():
    ribs = union(ellipsoid((82, 88, 58), (0, 668, -4)), ellipsoid((40, 34, 24), (34, 690, 31)),
                 ellipsoid((40, 34, 24), (-34, 690, 31)), cone((-78, 712, -6), (78, 712, -6), 34, 34), k=18)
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
    dome = union(ellipsoid((38, 41, 46), (0, 822, 6)), ellipsoid((31, 34, 44), (0, 832, -26)),
                 ellipsoid((29, 36, 28), (0, 795, 26)), k=16)
    # The skull tapers into a horn that hooks down behind.
    horn = chain([(0, 838, -46), (0, 822, -84), (0, 792, -112), (0, 756, -128)], [23, 12, 7, 1.5], 9)
    brow = union(cone((-27, 838, 36), (0, 856, 40), 8, 9), cone((27, 838, 36), (0, 856, 40), 8, 9), k=6)
    crest = cone((0, 862, 20), (0, 852, -44), 6, 7)
    sockets = [ellipsoid((12.5, 11.5, 10), at) for at in EYES]
    return cut(union(dome, horn, brow, crest, k=11), *sockets, k=4)


EYES = [(0, 849, 45), (-18, 825, 46), (18, 825, 46)]


def eyes():
    return union(*[ellipsoid((12, 10.5, 9.5), at) for at in EYES])


def mask():
    shell = union(ellipsoid((37, 44, 38), (0, 784, 34)), ellipsoid((17, 46, 22), (0, 780, 58)), k=10)
    slots = [place(box((2.8, 24, 14), r=1.5), at=(x, 780, 76), rz=x * .5) for x in (-15, -6, 6, 15)]
    return cut(shell, *slots, ellipsoid((60, 17, 44), (0, 830, 46)), k=3)


def tubes():
    path = [(28, 772, 44), (52, 762, 38), (68, 768, 4), (60, 762, -36), (40, 740, -58)]
    rings = lambda f: bump(f, lambda p: 1.8 * np.sin(np.hypot(p[:, 2], p[:, 0] - 20) * .55))
    left = rings(chain(path, [8] * 5, 6))
    return union(left, mirrored(left))


def cuirass():
    """Chest and back plates, open at the throat and above the bare waist."""
    body = ellipsoid((104, 104, 80), (0, 676, -10))
    low = box((160, 130, 160), (0, 742, 0), r=6)
    throat = place(ellipsoid((44, 66, 90), (0, 0, 0)), at=(0, 756, 76), rx=-12)
    shell = cut(both(body, low), ellipsoid((92, 100, 68), (0, 672, -8)), throat, cone((0, 700, -4), (0, 830, 8), 48, 54), k=5)
    keel = union(cone((0, 690, 72), (0, 628, 58), 7, 6), cone((44, 716, 60), (8, 640, 66), 6, 6),
                 cone((-44, 716, 60), (-8, 640, 66), 6, 6), k=6)
    pack = union(ellipsoid((44, 58, 26), (0, 690, -82)), torus_at((0, 690, -96), 33, 6), k=5)
    spine = union(*[ellipsoid((20, 11, 12), (0, y, -76)) for y in (636, 618, 600)])
    return slim(union(shell, keel, pack, spine, k=7), TRUNK)


def torus_at(c, radius, thick):
    f = torus(radius, thick, c)
    return lambda p: f((p - A(c, np.float32)) * A([1, .72, 1], np.float32) + A(c, np.float32))


def pauldron():
    s = J["UArmL"]
    cap = cut(ellipsoid((44, 52, 54), s + [2, -4, 0]), ellipsoid((36, 44, 45), s + [-1, -12, 0]),
              place(box((120, 60, 120), r=2), at=s + [0, -88, 0], rz=-14), k=4)
    lip = chain([s + [32, 24, -30], s + [51, 0, -4], s + [32, 16, 33]], [7, 5, 6], 8)
    ridge = chain([s + [-16, 49, -18], s + [16, 50, 0], s + [34, 27, 4]], [7, 8, 5], 8)
    return union(cap, lip, ridge, k=8)


def bracer():
    e, w = J["LArmL"], J["HandL"]
    shell = cone(e - ARM * 10, w - ARM * 8, 32, 23)
    ends = both(shell, lambda p: np.abs((p - A(e + ARM * 58, np.float32)) @ A(ARM, np.float32)) - 66)
    fin = chain([e - ARM * 16 + ACROSS * 24, e + ARM * 30 + ACROSS * 35, w - ARM * 20 + ACROSS * 22], [8, 9, 5], 8)
    grooves = [lambda p, d=d: np.abs((p - A(e, np.float32)) @ A(ARM, np.float32) - d) - 2.2 for d in (26, 88)]
    shallow = [both(g, lambda p: -(shell(p) + 4)) for g in grooves]
    return cut(union(ends, fin, k=8), *shallow, k=2)


def loincloth():
    belt = both(ellipsoid((82, 70, 62), (0, 520, -4)), box((100, 21, 90), (0, 528, 0), r=5))
    front = loft_y([(338, 9, 7), (380, 30, 9), (450, 50, 12), (530, 60, 15)])
    back = loft_y([(300, 16, 9), (345, 42, 13), (430, 62, 17), (530, 66, 18)])
    hips = union(ellipsoid((26, 46, 44), (70, 496, -4)), ellipsoid((26, 46, 44), (-70, 496, -4)))
    front = bump(place(front, at=(0, 0, 46)), lambda p: 3 * np.cos(p[:, 0] * .11))
    ribs = lambda p: 0.9 * np.sin(p[:, 1] * .16)
    return slim(union(belt, front, place(bump(back, ribs), at=(0, 0, -52)), hips, k=9), TRUNK)


def thigh_plate():
    h = J["ThighL"]
    return cut(ellipsoid((27, 84, 31), h + [23, -96, 9]), ellipsoid((34, 110, 40), h + [1, -92, 9]), k=4)


def on_staff(s, x=0.0, z=0.0):
    return STAFF_AT + [x, s, z]


def shaft():
    wave = [on_staff(s, 5 * np.sin(s * .034), 4 * np.cos(s * .041)) for s in np.linspace(120, 590, 13)]
    tail = [on_staff(118), on_staff(84, 12), on_staff(44, -4), on_staff(0, 2)]
    blade = union(chain(tail, [12, 15, 11, 1.5], 8), place(ellipsoid((22, 52, 7)), at=on_staff(62)), k=9)
    return union(chain(wave, [10.5] * 13, 8), blade, *[ellipsoid((15, 9, 15), on_staff(s)) for s in (130, 520)], k=6)


def collar():
    ribs = [chain([on_staff(556, 11 * np.cos(t), 11 * np.sin(t)), on_staff(588, 25 * np.cos(t), 25 * np.sin(t)),
                   on_staff(632, 27 * np.cos(t), 27 * np.sin(t))], [9, 10, 3], 6) for t in np.arange(4) * np.pi / 2 + .4]
    return union(*ribs, ellipsoid((22, 16, 22), on_staff(566)), k=5)


def blade():
    return union(gem(on_staff(672), 108, 34, 22), gem(on_staff(645, 23, 5), 74, 19, 16, -11),
                 gem(on_staff(652, -23, -5), 82, 19, 16, 11), gem(on_staff(640, 0, 17), 62, 15, 17), k=2)


def spark(i):
    # Folded along the blade; opens towards SPARK_WAYS[i].
    return place(cone((0, 4, 0), (0, 52 + 7 * (i % 3), 0), 6.5, 1.0), at=SPARK_AT + [0, -20, 0])


SPARK_WAYS = [unit([np.cos(i * 2.4) * np.sqrt(1 - z * z), z, np.sin(i * 2.4) * np.sqrt(1 - z * z)])
              for i, z in enumerate(np.linspace(-.85, .85, SPARKS))]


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
        *[Part(spark(i), SPARK, f"Spark{i}", voxel=3, keep=.25, scene=False) for i in range(SPARKS)],
        *kit.gore((0, 672, -22), 1, GORE),
    ]


# ---- poses ----

def pose(sparks=0.0, gores=None, apart=(), **body):
    """Biped.pose with the staff as the prop, the sparks opened, gore set free."""
    w = BODY.pose(RIG, **{"pelvis": (0, 500, 0), "grip_l": -70, "grip_r": 70, **body})
    staff_r, at = w["Staff"]
    middle = at + staff_r @ (SPARK_AT - J["Staff"])
    for i, d in enumerate(SPARK_WAYS):
        out = unit(unit([0, 1, 0]) * (1 - sparks) + d * sparks)
        w[f"Spark{i}"] = (staff_r @ aim([0, 1, 0], [0, 0, 1], out, [.3, .1, 1]), middle + staff_r @ (out * 46 * sparks))
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


GUARD = dict(pelvis=(0, 408, -20), hips=turn(4), chest=turn(10, -8), head=turn(-2, 0),
             foot_l=(102, 0, 26), foot_r=(-116, 0, -14), toes_l=turn(0, 28), toes_r=turn(0, -30),
             knee_l=(.54, 0, 1), knee_r=(-.58, 0, 1), elbow_l=(.55, -1, -.3), elbow_r=(-.55, -1, -.3),
             prop=(-46, 560, 150), prop_way=(-.41, .85, .27), grip_l=-72, grip_r=96)
RUN = dict(hips=turn(8), chest=turn(13), head=turn(-3), prop=(34, 580, 156), prop_way=(.61, .71, .33),
           grip_l=78, grip_r=-88, elbow_l=(.6, -1, -.2), elbow_r=(-.7, -.8, -.5))


def run():
    return [pose(**{**RUN, **legs}) for legs in kit.stride()]


def attack():
    return [
        pose(**GUARD),
        pose(**{**GUARD, "sparks": 1.0}),
        pose(**{**GUARD, "chest": turn(-6, -14), "prop": (-60, 742, 118), "prop_way": (.40, .84, -.10),
                "grip_l": -84, "grip_r": 70, "sparks": 1.0, "pelvis": (0, 424, -30),
                "elbow_l": (.8, .1, .6), "elbow_r": (-1, 0, .3)}),
        pose(**{**GUARD, "chest": turn(26, 22), "head": turn(4, 0), "prop": (30, 455, 196), "prop_way": (-.30, -.56, .77),
                "grip_l": -96, "grip_r": 34, "sparks": 1.15, "pelvis": (0, 396, 14),
                "foot_l": (150, 0, -30), "foot_r": (-168, 0, 60), "elbow_l": (1, 0, -.4), "elbow_r": (-1, .1, -.3)}),
    ]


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
    corpses = [lying(0, 1.0, 0), lying(75, .4, 1), lying(150, 1.1, 2), lying(215, .2, 0), lying(280, .8, 1), lying(330, 0, 2)]
    return {0: ("moving", run()), 1: ("dying (hard)", dying_hard()), 2: ("attacking", attack()),
            3: ("dying (soft)", dying_soft()), 4: ("being hit", [pose(**HIT)]), 5: ("dead (soft)", corpses),
            6: ("dead (hard)", [remains(), remains(140)]), 7: ("stationary", [pose(**GUARD)]), 12: ("teleporting", 7)}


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
WHITE = ramp("d8e8ff", "f4fbff", "fffbe8", "ffffff")


MATERIALS = [
    Material([BONE] * 5, kit.flesh, gloss=.12),
    Material([v[0] for v in VARIANTS], kit.plate, gloss=lambda v: .30 + .30 * v),
    Material([RED] * 5, kit.eye, glow=.8, gloss=.9),
    Material([WOOD] * 5, kit.grain, gloss=.25),
    Material([v[1] for v in VARIANTS], kit.crystal, glow=lambda v: .30 * v, gloss=.85),
    Material([v[0] for v in VARIANTS], kit.horn, gloss=lambda v: .30 + .30 * v),
    Material([YELLOW] * 5, kit.wet, gloss=.6),
    Material([WHITE] * 5, kit.bright, glow=1.0, gloss=.12),
]

if __name__ == "__main__":
    Creature("fighter", "The Pfhor fighter", 9, RIG, parts, sequences(), MATERIALS, scale=.95,
             stays="The blood splash (8), the bolt (9) and its explosions (10, 11) stay sprites.", detail=1.4).main()
