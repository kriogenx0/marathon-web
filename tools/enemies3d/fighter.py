"""The Pfhor fighter, modelled after its sprites (Shapes collection 9).

usage: fighter.py OUT_DIR [--look PICTURE]

Writes fighter.dim3 and one skin for each colour variant. See README.md.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
from PIL import Image

from rig import Mesh, Part, Skeleton, aim, bake, colour, draw, noise, turn, unit, write_dim3
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, loft, place, torus, union

SKIN, ARMOUR, EYE, SHAFT, BLADE, CLAW, GORE, SPARK = range(8)
A = np.array

# ---- bones ----

THIGH, SHIN, UPPER_ARM, FOREARM, FIST = 228.0, 236.0, 136.0, 136.0, 42.0
ARM = unit([0.5, -0.86, 0.06])
STAFF_AT, STAFF_LENGTH = A([430.0, 0, 0]), 775.0

BONES = {
    "Pelvis": (None, (0, 520, 0)),
    "Chest": ("Pelvis", (0, 575, -4)),
    "Head": ("Chest", (0, 752, 6)),
    "Staff": (None, tuple(STAFF_AT + [0, 400, 0])),
}
for s, k in (("L", 1), ("R", -1)):
    flip = A([k, 1, 1])
    hip = A([35, 505, 0]) * flip
    shoulder = A([75, 712, -6]) * flip
    elbow = shoulder + ARM * flip * UPPER_ARM
    wrist = elbow + ARM * flip * FOREARM
    BONES |= {
        "Thigh" + s: ("Pelvis", tuple(hip)),
        "Shin" + s: ("Thigh" + s, tuple(hip - [0, THIGH, 0])),
        "Foot" + s: ("Shin" + s, tuple(hip - [0, THIGH + SHIN, 0])),
        "UArm" + s: ("Chest", tuple(shoulder)),
        "LArm" + s: ("UArm" + s, tuple(elbow)),
        "Hand" + s: ("LArm" + s, tuple(wrist)),
    }
# Sparks lie folded inside the blade and open when it strikes; gore hides in
# the chest until it bursts.
SPARKS, GORES = 9, 5
SPARK_AT = STAFF_AT + [0, 672, 0]
for i in range(SPARKS):
    BONES[f"Spark{i}"] = ("Staff", tuple(SPARK_AT))
for i in range(GORES):
    BONES[f"Gore{i}"] = (None, (0, 672, -22))
RIG = Skeleton(BONES)
J = RIG.joint


# ---- shapes, for the creature's left; the right is mirrored ----

def slim(f, share):
    """The shape made narrower from side to side."""
    return lambda p: f(p / A([share, 1, 1], np.float32)) * share


def mirrored(f):
    return lambda p: f(p * A([-1, 1, 1], np.float32))


def chain(points, radii, k=8.0):
    return union(*[cone(points[i], points[i + 1], radii[i], radii[i + 1]) for i in range(len(points) - 1)], k=k)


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


def loft_y(sections):
    s = [(-y, w, -d, d) for y, w, d in reversed(sections)]
    s.sort()
    f = loft(s, r=0)
    return lambda p: f(np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1))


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


def gem(at, half, wide, deep, tilt=0.0):
    """A faceted, leaf-shaped crystal."""
    def f(p):
        q = np.abs(p)
        k = q[:, 0] / wide + q[:, 2] / deep
        lean = np.where(p[:, 1] < 0, .55, 1.0)
        return (k + q[:, 1] / (half * lean) - 1) * min(wide, deep) * .62
    return place(f, at=at, rz=tilt)


def blade():
    return union(gem(on_staff(672), 108, 34, 22), gem(on_staff(645, 23, 5), 74, 19, 16, -11),
                 gem(on_staff(652, -23, -5), 82, 19, 16, 11), gem(on_staff(640, 0, 17), 62, 15, 17), k=2)


def spark(i):
    # Folded along the blade; opens towards SPARK_WAYS[i].
    return place(cone((0, 4, 0), (0, 52 + 7 * (i % 3), 0), 6.5, 1.0), at=SPARK_AT + [0, -20, 0])


SPARK_WAYS = [unit([np.cos(i * 2.4) * np.sqrt(1 - z * z), z, np.sin(i * 2.4) * np.sqrt(1 - z * z)])
              for i, z in enumerate(np.linspace(-.85, .85, SPARKS))]


def gore(i):
    c = A([0.0, 672, -22]) + A([(24, 6, 4), (-24, -8, 0), (0, 18, -6), (12, -22, 2), (-12, 14, 6)][i])
    r = np.random.RandomState(i)
    lumps = [ellipsoid(r.uniform(9, 18, 3), c + r.uniform(-12, 12, 3)) for _ in range(4)]
    return union(*lumps, k=8)


def both_sides(f, material, bone, **kw):
    """The same shape for the left and the right."""
    def right(p):
        first, second, share = bone(p * [-1, 1, 1])
        swap = lambda names: [n[:-1] + "R" for n in names]
        return swap(first), swap(second), share
    if callable(bone):
        return [Part(f, material, bone, **kw), Part(mirrored(f), material, right, **kw)]
    names = (bone, bone) if bone in BONES else (bone + "L", bone + "R")
    return [Part(f, material, names[0], **kw), Part(mirrored(f), material, names[1], **kw)]


def parts():
    return [
        *both_sides(leg(), SKIN, leg_bones, voxel=5, keep=.30),
        *both_sides(foot(), SKIN, "Foot", voxel=4, keep=.24),
        *both_sides(claws(), SHAFT, "Foot", voxel=3.2, keep=.3),
        *both_sides(arm(), SKIN, arm_bones, voxel=5, keep=.32),
        *both_sides(hand(), SKIN, "Hand", voxel=3.6, keep=.2),
        Part(torso(), SKIN, torso_bones, voxel=6, keep=.36),
        Part(skull(), SKIN, "Head", voxel=3.6, keep=.22),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.35),
        Part(mask(), ARMOUR, "Head", voxel=2.8, keep=.16),
        Part(tubes(), ARMOUR, "Chest", voxel=3.6, keep=.36),
        Part(cuirass(), ARMOUR, "Chest", voxel=4.4, keep=.17),
        *both_sides(pauldron(), ARMOUR, "Chest", voxel=4, keep=.17),
        *both_sides(bracer(), ARMOUR, "LArm", voxel=4, keep=.24),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.22),
        *both_sides(thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.34),
        Part(shaft(), SHAFT, "Staff", voxel=4, keep=.28),
        Part(collar(), CLAW, "Staff", voxel=3.4, keep=.22),
        Part(blade(), BLADE, "Staff", voxel=3.4, keep=.16),
        *[Part(spark(i), SPARK, f"Spark{i}", voxel=3, keep=.25, scene=False) for i in range(SPARKS)],
        *[Part(gore(i), GORE, f"Gore{i}", voxel=5, keep=.4, scene=False) for i in range(GORES)],
    ]


# ---- poses ----

def pose(pelvis=(0, 500, 0), hips=turn(), chest=None, head=None, foot_l=(80, 0, 0), foot_r=(-80, 0, 0),
         toes_l=turn(), toes_r=turn(), knee_l=(.25, 0, 1), knee_r=(-.25, 0, 1), staff=(0, 600, 120),
         staff_way=(0, 1, 0), grip_l=-70, grip_r=70, hand_l=None, hand_r=None, elbow_l=(1, -.5, -.3),
         elbow_r=(-1, -.5, -.3), sparks=0.0, gores=None, apart=None):
    """World transforms of the bones. Feet are given by where the sole's middle
    rests; hands by how far along the staff they hold it, or a free position."""
    w = {}
    chest = hips if chest is None else chest
    head = chest if head is None else head
    at = np.asarray(pelvis, float)
    w["Pelvis"] = (hips, at)
    w["Chest"] = (chest, at + hips @ (J["Chest"] - J["Pelvis"]))
    w["Head"] = (head, w["Chest"][1] + chest @ (J["Head"] - J["Chest"]))
    way = unit(staff_way)
    staff_r = aim([0, 1, 0], [0, 0, 1], way, [0, .3, 1])
    w["Staff"] = (staff_r, np.asarray(staff, float))

    for s, k, foot_at, toes, knee in (("L", 1, foot_l, toes_l, knee_l), ("R", -1, foot_r, toes_r, knee_r)):
        hip = at + hips @ (J["Thigh" + s] - J["Pelvis"])
        ankle = np.asarray(foot_at, float) + toes @ [0, J["FootL"][1], 0]
        bend, end = RIG.bend(hip, ankle, THIGH, SHIN, knee)
        side = toes @ A([1.0, 0, 0])
        w["Thigh" + s] = (aim([0, -1, 0], [0, 0, 1], bend - hip, knee), hip)
        w["Shin" + s] = (aim([0, -1, 0], [0, 0, 1], end - bend, knee), bend)
        w["Foot" + s] = (toes, end)

    for s, k, grip, free, elbow in (("L", 1, grip_l, hand_l, elbow_l), ("R", -1, grip_r, hand_r, elbow_r)):
        rest = ARM * [k, 1, 1]
        shoulder = w["Chest"][1] + chest @ (J["UArm" + s] - J["Chest"])
        target = np.asarray(free, float) if free is not None else w["Staff"][1] + way * grip
        # The wrist is a fist short of what the hand holds.
        wrist = target - unit(target - shoulder) * FIST
        for _ in range(6):
            bend, end = RIG.bend(shoulder, wrist, UPPER_ARM, FOREARM, elbow)
            d = unit(end - bend)
            if free is None:
                d = unit(d - way * (d @ way))
            wrist = target - d * FIST
        bend, end = RIG.bend(shoulder, wrist, UPPER_ARM, FOREARM, elbow)
        out = A([k, 0, 0.0])
        w["UArm" + s] = (aim(rest, out, bend - shoulder, elbow), shoulder)
        w["LArm" + s] = (aim(rest, out, end - bend, elbow), bend)
        if free is None:
            turns = [aim(rest, [0, 0, 1], d, way * sign) for sign in (1, -1)]
            w["Hand" + s] = (max(turns, key=lambda r: np.trace(w["LArm" + s][0].T @ r)), end)
        else:
            w["Hand" + s] = (w["LArm" + s][0], end)

    middle = w["Staff"][1] + staff_r @ (SPARK_AT - J["Staff"])
    for i, d in enumerate(SPARK_WAYS):
        out = unit(unit([0, 1, 0]) * (1 - sparks) + d * sparks)
        w[f"Spark{i}"] = (staff_r @ aim([0, 1, 0], [0, 0, 1], out, [.3, .1, 1]), middle + staff_r @ (out * 46 * sparks))
    for i in range(GORES):
        w[f"Gore{i}"] = ((chest, w["Chest"][1] + chest @ (J[f"Gore{i}"] - J["Chest"])) if gores is None
                         else (turn(40 * i, 70 * i), np.asarray(gores[i], float)))
    # Torn off: (bone, move, extra turn), children follow.
    for name, move, extra in apart or []:
        family = [name]
        for n in RIG.names:
            if RIG.parent[n] in family:
                family.append(n)
        pivot = w[name][1].copy()
        for n in family:
            r, p = w[n]
            w[n] = (extra @ r, pivot + extra @ (p - pivot) + move)
    return w


GUARD = dict(pelvis=(0, 408, -20), hips=turn(4), chest=turn(10, -8), head=turn(-2, 0),
             foot_l=(102, 0, 26), foot_r=(-116, 0, -14), toes_l=turn(0, 28), toes_r=turn(0, -30),
             knee_l=(.54, 0, 1), knee_r=(-.58, 0, 1), elbow_l=(.55, -1, -.3), elbow_r=(-.55, -1, -.3),
             staff=(-46, 560, 150), staff_way=(-.41, .85, .27), grip_l=-72, grip_r=96)
RUN = dict(hips=turn(8), chest=turn(13), head=turn(-3), staff=(34, 580, 156), staff_way=(.61, .71, .33),
           grip_l=78, grip_r=-88, elbow_l=(.6, -1, -.2), elbow_r=(-.7, -.8, -.5))


def run():
    contact = dict(foot_l=(26, 0, 96), toes_l=turn(-8), foot_r=(-34, 172, -238), toes_r=turn(78),
                   knee_l=(.1, 0, 1), knee_r=(-.1, 0, 1), pelvis=(0, 470, 0))
    passing = dict(foot_l=(26, 0, -66), toes_l=turn(8), foot_r=(-30, 168, -92), toes_r=turn(48),
                   knee_l=(.1, 0, 1), knee_r=(-.12, 0, 1), pelvis=(0, 494, 0))

    def other(p):
        swap = {"_l": "_r", "_r": "_l"}
        q = {}
        for name, value in p.items():
            value = value if np.ndim(value) == 2 or name == "pelvis" else tuple(A(value) * [-1, 1, 1])
            q[name[:-2] + swap[name[-2:]] if name[-2:] in swap else name] = value
        return q
    return [pose(**{**RUN, **p}) for p in (contact, passing, other(contact), other(passing))]


def attack():
    return [
        pose(**GUARD),
        pose(**{**GUARD, "sparks": 1.0}),
        pose(**{**GUARD, "chest": turn(-6, -14), "staff": (-60, 742, 118), "staff_way": (.40, .84, -.10),
                "grip_l": -84, "grip_r": 70, "sparks": 1.0, "pelvis": (0, 424, -30),
                "elbow_l": (.8, .1, .6), "elbow_r": (-1, 0, .3)}),
        pose(**{**GUARD, "chest": turn(26, 22), "head": turn(4, 0), "staff": (30, 455, 196), "staff_way": (-.30, -.56, .77),
                "grip_l": -96, "grip_r": 34, "sparks": 1.15, "pelvis": (0, 396, 14),
                "foot_l": (150, 0, -30), "foot_r": (-168, 0, 60), "elbow_l": (1, 0, -.4), "elbow_r": (-1, .1, -.3)}),
    ]


HIT = dict(pelvis=(0, 505, -34), hips=turn(-6, 14), chest=turn(-20, 20), head=turn(-34, 10), foot_l=(28, 0, 20), foot_r=(-18, 26, -84),
           toes_r=turn(40), staff=(0, 610, 96), staff_way=(-.62, .74, .2), grip_l=-80, grip_r=88)
REEL = dict(pelvis=(0, 478, -50), hips=turn(-14), chest=turn(-30, -12), head=turn(-44), foot_l=(34, 128, 96), toes_l=turn(-24),
            foot_r=(-36, 0, -26), staff=(-220, 620, 60), staff_way=(-.52, .8, .1), grip_r=-10,
            hand_l=(262, 650, 40), elbow_l=(.3, -1, -.3), elbow_r=(-.4, -1, -.3))


def lying(yaw=0.0, knees=1.0, arms=0):
    """On its back, head away from where it faced."""
    flat = turn(yaw=yaw) @ turn(-86)
    t = lambda x, y, z: turn(yaw=yaw) @ A([x, y, z], float)
    p = pose(pelvis=t(0, 62, 40), hips=flat, chest=turn(yaw=yaw) @ turn(-92), head=turn(yaw=yaw + 38) @ turn(-88),
             foot_l=t(70, 14, 330 + 60 * (1 - knees)), foot_r=t(-96, 8, 300 + 170 * (1 - knees)),
             toes_l=turn(yaw=yaw + 18) @ turn(-30), toes_r=turn(yaw=yaw - 40) @ turn(-60),
             knee_l=t(.25, 1, 0), knee_r=t(-.9, .55 * knees, 0) + [0, .2, 0],
             staff=t(-290, 24, -120), staff_way=t(-.35, .02, -1), grip_r=-60,
             hand_l=[t(290, 24, -60), t(210, 24, -330), t(60, 130, -40)][arms % 3], elbow_l=t(.4, .4, .4), elbow_r=t(-.3, .4, .5))
    return p


def dying_soft():
    return [
        pose(**REEL),
        pose(pelvis=(0, 262, -110), hips=turn(-34), chest=turn(-40, -10), head=turn(-20, 12), foot_l=(104, 0, 90), foot_r=(-70, 0, 60),
             toes_l=turn(0, 20), staff=(-270, 330, 10), staff_way=(-.93, .2, .1), grip_r=-20, hand_l=(250, 330, -80),
             elbow_l=(.3, -1, -.3), elbow_r=(-.4, -1, -.3)),
        lying(knees=1.15),
    ]


def scattered(t):
    """The body coming apart: t from 0 (whole) to 1 (on the ground)."""
    up = 1 - t
    g = [A(d, float) for d in ((150, 60, 60), (-130, 90, 20), (20, 170, -60), (60, -40, 120), (-90, 30, -130))]
    gores = [A([0, 560 * up + 26, -60]) + d * (.5 + 1.1 * t) * [1, max(up, 0), 1] for d in g]
    apart = [("Head", A([70 * t, 150 * t * (1 - 3.6 * t) - 40 * t, 60 * t]), turn(-110 * t, 60 * t, 40 * t)),
             ("LArmL", A([120 * t, 120 * t - 520 * t * t, 60 * t]), turn(40 * t, 90 * t, -60 * t)),
             ("UArmR", A([-90 * t, 130 * t - 560 * t * t, 30 * t]), turn(-60 * t, 10, 70 * t)),
             ("ShinL", A([50 * t, 100 * t - 170 * t * t, 90 * t]), turn(70 * t, 20 * t)),
             ("ThighR", A([-50 * t, 0, -20 * t]), turn(0, -30 * t, -20 * t))]
    return dict(gores=gores, apart=apart)


def dying_hard():
    burst = dict(pelvis=(0, 470, -60), hips=turn(-10), chest=turn(-24, 6), head=turn(-30), foot_l=(90, 0, 40), foot_r=(-90, 0, -20),
                 staff=(-300, 560, 40), staff_way=(-.66, .7, .2), hand_l=(290, 640, 20), hand_r=(-270, 640, 20))
    out = [pose(**REEL)]
    for t, y, lean in ((.25, 440, -30), (.5, 330, -48), (.75, 190, -66)):
        out.append(pose(**{**burst, "pelvis": (0, y, -70), "hips": turn(lean), "chest": turn(lean - 14),
                           "staff": (-300 - 60 * t, 540 * (1 - t) + 30, 40), "staff_way": (-.9, .7 * (1 - 1.2 * t), .2),
                           **scattered(t)}))
    out.append(remains())
    return out


def remains(yaw=0.0):
    """What is left on the ground, piece by piece."""
    w = lying(yaw=yaw, knees=.3)
    q = turn(yaw=yaw)
    put = {"Head": (q @ turn(-70, 40, 30), (120, 34, 70)), "LArmL": (q @ turn(80, 30, 60), (230, 26, -40)),
           "UArmR": (q @ turn(80, -60, 0), (-210, 28, -150)), "ShinL": (q @ turn(-88, 60), (170, 26, 190)),
           "ThighR": (q @ turn(-88, -50), (-80, 38, 60))}
    for name, (r, at) in put.items():
        family = [name]
        for n in RIG.names:
            if RIG.parent[n] in family:
                family.append(n)
        r0, p0 = w[name]
        extra, to = r @ r0.T, q @ A(at, float)
        for n in family:
            a, p = w[n]
            w[n] = (extra @ a, to + extra @ (p - p0))
    for i, at in enumerate(((60, 14, -60), (-70, 12, 10), (10, 16, 110), (150, 10, 40), (-150, 10, -50))):
        w[f"Gore{i}"] = (turn(90 * i, 50 * i), q @ A(at, float))
    return w


def sequences():
    """In the order of the sprite's sequences; fighter.mml says which is which."""
    guard = pose(**GUARD)
    corpses = [lying(0, 1.0, 0), lying(75, .4, 1), lying(150, 1.1, 2), lying(215, .2, 0), lying(280, .8, 1), lying(330, 0, 2)]
    return [run(), dying_hard(), attack(), dying_soft(), [pose(**HIT)], corpses, [remains(), remains(140)], [guard]]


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


def paint(p, n, material, ao, edge):
    big, mid, fine = noise(p * .018, 1), noise(p * .06, 2), noise(p * .22, 3)
    if material == SKIN:
        # Stringy muscle along the limbs, mottled.
        fibre = noise(p * [.17, .018, .17], 4)
        veins = np.abs(noise(p * [.05, .03, .05], 5) - .5) * 2
        v = .68 + .42 * (fibre - .5) + .28 * (big - .5) + .20 * (fine - .5) - .22 * np.clip(.2 - veins, 0, 1) / .2
        return (v + .16 * (edge - .5)) * (.08 + .92 * ao ** 1.5)
    if material == ARMOUR:
        scuff = np.clip((noise(p * [.3, .05, .3], 6) - .74) * 5, 0, 1)
        pits = np.clip(noise(p * .11, 8) - .66, 0, 1) * 1.1
        v = .60 + .34 * (big - .5) + .26 * (mid - .5) + .14 * (fine - .5) + .14 * scuff - pits
        return (v + .55 * np.clip(edge - .45, 0, 1)) * (.08 + .92 * ao ** 1.6)
    if material == EYE:
        return .55 + .3 * n[:, 1] + .2 * n[:, 2]
    if material == SHAFT:
        grain = noise(p * [.2, .03, .2], 7)
        return (.42 + .4 * (grain - .5) + .2 * (fine - .5) + .1 * edge) * (.3 + .7 * ao)
    if material == BLADE:
        facet = .5 + .5 * np.sin(n @ A([7.0, 5.0, 9.0]) + p[:, 1] * .03)
        return .34 + .34 * facet + .16 * (mid - .5) + .30 * np.clip(edge - .55, 0, 1)
    if material == CLAW:
        return (.74 + .2 * (mid - .5) + .2 * np.clip(edge - .4, 0, 1)) * (.35 + .65 * ao)
    if material == GORE:
        return .6 + .5 * (mid - .5) + .3 * (fine - .5)
    return np.full(len(p), .9)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    mesh = Mesh(parts())
    print(f"{len(mesh.t)} triangles, {len(mesh.v)} vertices")
    seqs = sequences()
    size = write_dim3(os.path.join(out, "fighter.dim3"), os.path.join(out, "fighter-poses.dim3"), mesh, RIG, seqs)
    print(f"{size // 1024} KB")
    value, material = bake(mesh, SIZE, paint)
    skins = []
    for i, (armour, crystal) in enumerate(VARIANTS):
        ramps = [BONE, armour, RED, WOOD, crystal, armour, YELLOW, WHITE]
        skins.append(colour(value, material, ramps))
        skins[-1].save(os.path.join(out, f"fighter{i}.jpg"), quality=90, subsampling=0)
    # Red: what shines in the dark (the eyes, the sparks, a little of the blade). Green: gloss.
    is_ = [material == k for k in range(8)]
    glow = np.select([is_[EYE], is_[SPARK], is_[BLADE]], [.8, 1.0, .30 * value], 0)
    gloss = np.select([is_[EYE], is_[BLADE], is_[ARMOUR] | is_[CLAW], is_[GORE], is_[SHAFT]],
                      [.9, .85, .30 + .30 * value, .6, .25], .12)
    surface = np.stack([glow, gloss, np.zeros_like(glow)], -1) * 255
    Image.fromarray(surface.astype(np.uint8)).resize((SIZE // 2, SIZE // 2)).save(
        os.path.join(out, "fighter-surface.jpg"), quality=88, subsampling=0)
    if "--look" in sys.argv:
        look(sys.argv[sys.argv.index("--look") + 1], mesh, seqs, skins)


SIZE = 1024


def look(path, mesh, seqs, skins):
    mesh.parts = None  # shapes can't go to the workers
    guard = seqs[7][0]
    tiles = [(guard, y, skins[0]) for y in (0, -45, -90, 180)]
    tiles += [(w, y, skins[0]) for y in (0, -90) for w in seqs[0]] + [(w, y, skins[0]) for y in (0, -90) for w in seqs[2]]
    tiles += [(w, -20, skins[0]) for s in (3, 4, 1, 6) for w in seqs[s]] + [(seqs[5][0], 0, skins[1]), (seqs[5][1], 0, skins[2])]
    with ProcessPoolExecutor(mp_context=get_context("fork")) as pool:
        pics = list(pool.map(_draw, [(mesh, w, sk, y) for w, y, sk in tiles]))
    sheet = Image.new("RGB", (300 * 4, 300 * ((len(pics) + 3) // 4)))
    for i, im in enumerate(pics):
        sheet.paste(im, (i % 4 * 300, i // 4 * 300))
    sheet.save(path)


def _draw(a):
    mesh, w, skin, yaw = a
    return draw(mesh, RIG, w, skin, yaw)


if __name__ == "__main__":
    main()
