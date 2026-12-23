"""The yeti, or hulk, modelled after its sprites (Shapes collection 11)."""
import numpy as np

import kit
from kit import A, Biped, Creature, Material, chain, fold, loft_y, scatter, sides, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, cone, cut, ellipsoid, place, union

HIDE, FUR, MAW, TOOTH, EYE, SCAR, GORE = range(7)

# ---- bones ----

ARM = unit([.34, -.94, .06])
BODY = Biped(pelvis=(0, 450, -40), chest=(0, 540, -40), head=(0, 800, 20), hip=(84, 440, -40), thigh=235, shin=205,
             shoulder=(146, 742, -20), upper=172, fore=150, fist=40, arm=ARM, more=kit.gore_bones((0, 640, -20)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 34, -K[1] + 34)
ELBOW = fold("UArmL", "LArmL", ARM, E @ ARM - 26, E @ ARM + 26)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 470, 580)

# ---- shapes, for the creature's left; the right is mirrored ----


def leg():
    calf = K + [0, -60, -14]
    return union(cone(H + [4, 6, 0], K + [4, 40, 4], 78, 52), ellipsoid((66, 96, 76), H + [8, -70, 2]), ellipsoid((52, 50, 50), K + [2, 4, 10]),
                 cone(K, F, 46, 28), ellipsoid((42, 66, 44), calf), k=18)


def foot():
    heel = ellipsoid((34, 34, 36), F + [0, 0, -4])
    sole = chain([F + [0, -8, 0], F + [2, -14, 70], F + [4, -18, 130]], [30, 30, 34], 12)
    toes = [chain([F + [4 + x * .6, -16, 120], F + [4 + x, -16, 176]], [21, 17], 6) for x in (-38, 0, 38)]
    return union(heel, sole, *toes, k=12)


def toe_claws():
    return union(*[chain([F + [4 + x, -14, 178], F + [4 + x, -12, 204], F + [4 + x * 1.1, -30, 228]], [11, 8, 1.5], 3) for x in (-38, 0, 38)])


def arm():
    return union(cone(S, E, 58, 40), ellipsoid((56, 74, 56), S + ARM * 64), cone(E, W, 42, 28), ellipsoid((46, 62, 46), E + ARM * 46), k=16)


def fingers(tips=False):
    out = []
    for i, z in enumerate((-30, 0, 30, 14)):
        root = W + ARM * 30 + [0, 0, z * .8]
        side = A([-10, 0, 0]) if i < 3 else A([-30, 6, 16])
        knuckle, end = root + ARM * 40 + side * .4 + [0, 0, z * .3], root + ARM * 72 + side * 1.6 + [0, 0, z * .4]
        if tips:
            out.append(chain([end - ARM * 6, end + ARM * 22 + side * .2, end + ARM * 40 + side * .5], [9, 7, 1.5], 3))
        else:
            out.append(chain([root, knuckle, end], [17, 14, 11], 5))
    return union(*out, k=4) if tips else union(ellipsoid((30, 38, 42), W + ARM * 22), cone(W - ARM * 10, W + ARM * 10, 27, 28), *out, k=9)


MOUTH = ellipsoid((30, 142, 74), (0, 622, 92))


def torso():
    hull = loft_y([(400, 96, 74, -44), (470, 118, 88, -44), (540, 104, 84, -30), (640, 138, 106, -20), (730, 160, 112, -24), (800, 116, 100, -14), (850, 76, 80, 4)])
    seat = union(ellipsoid((92, 74, 78), (0, 420, -72)))
    chest = [ellipsoid((70, 86, 50), (x, 680, 58)) for x in (-66, 66)]
    lips = [chain([(x * .3, 768, 74), (x, 700, 100), (x * 1.1, 620, 100), (x * .8, 540, 80), (x * .2, 484, 58)], [15] * 5, 10) for x in (-40, 40)]
    spine = ellipsoid((60, 170, 40), (0, 690, -116))
    return cut(union(hull, seat, *chest, *lips, spine, cone((-140, 744, -20), (140, 744, -20), 62, 62), k=28), MOUTH, k=8)


def gullet():
    return both(ellipsoid((50, 160, 60), (0, 622, 52)), lambda p: -MOUTH(p) - 3)


def fangs():
    out = []
    for i, y in enumerate(np.linspace(520, 728, 9)):
        wide = 30 * np.sqrt(max(0, 1 - ((y - 622) / 142) ** 2)) + 5
        out += [cone((s * wide, y + 6 * (i % 2), 104 - abs(y - 640) * .16), (s * 5, y - 6, 104 - abs(y - 640) * .16), 10, 2) for s in (-1, 1)]
    return union(*out, k=2)


def head():
    skull = union(ellipsoid((72, 78, 92), (0, 850, 40)), ellipsoid((60, 50, 58), (0, 818, 90)), k=26)
    brow = [chain([(x * .1, 888, 138), (x * .6, 902, 124), (x * .94, 916, 92), (x * .98, 918, 66)], [17, 17, 13, 6], 9) for x in (-88, 88)]
    sockets = [ellipsoid((32, 15, 26), (x, 872, 124)) for x in (-40, 40)]
    jaw = chain([(-40, 806, 116), (0, 796, 136), (40, 806, 116)], [16, 18, 16], 10)
    return union(cut(union(skull, jaw, cone((0, 770, -10), (0, 850, 20), 74, 66), k=22), *sockets, k=5), *brow, k=9)


def eyes():
    return union(*[place(ellipsoid((25, 11, 16)), at=(x, 872, 120), rz=x * .3) for x in (-40, 40)])


def tuft(seed, count, at, half, way, length):
    """Shaggy hair: locks that hang over each other."""
    r = np.random.RandomState(seed)
    out = [ellipsoid(A(half) * .92, at)]
    for _ in range(count):
        d = unit(r.normal(size=3))
        root = A(at) + d * half * .85
        end = root + (unit(d * .8 + A(way)) * length * r.uniform(.7, 1.2))
        out.append(cone(root, end, 15, 1.5))
    return union(*out, k=5)


def shoulder_fur():
    return tuft(1, 60, (150, 756, -26), (76, 58, 80), (.25, -1.1, -.1), 74)


def back_fur():
    return union(tuft(2, 40, (56, 730, -104), (76, 60, 36), (.1, -1, -.6), 76), tuft(4, 26, (24, 650, -120), (30, 60, 30), (0, -1, -.5), 64), k=6)


def hip_fur():
    return tuft(3, 44, tuple(H + [58, -90, -32]), (22, 92, 46), (.5, -1, -.5), 46)


def scars():
    lines = [((70 + 14 * i, 760 - 26 * i, 104 - 5 * i), (104 + 12 * i, 716 - 26 * i, 82 - 5 * i)) for i in range(3)]
    grown = torso()
    return both(union(*[place(ellipsoid((40, 6, 60)), at=(A(a) + A(b)) / 2, rz=-50) for a, b in lines]),
                lambda p: grown(p) - 2.5, lambda p: -grown(p) - 9)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(leg(), HIDE, LEG, voxel=6, keep=.2),
        *two(foot(), HIDE, "Foot", voxel=5, keep=.2),
        *two(toe_claws(), TOOTH, "Foot", voxel=3.6, keep=.2),
        *two(arm(), HIDE, ELBOW, voxel=5.4, keep=.2),
        *two(fingers(), HIDE, "Hand", voxel=4.4, keep=.2),
        *two(fingers(True), TOOTH, "Hand", voxel=3.4, keep=.2),
        Part(torso(), HIDE, TRUNK, voxel=6, keep=.24),
        Part(gullet(), MAW, "Chest", voxel=6, keep=.3),
        Part(fangs(), TOOTH, "Chest", voxel=3.4, keep=.2),
        Part(head(), HIDE, "Head", voxel=4.6, keep=.22),
        Part(eyes(), EYE, "Head", voxel=3, keep=.3),
        *two(shoulder_fur(), FUR, "UArm", voxel=4.6, keep=.16),
        *two(back_fur(), FUR, "Chest", voxel=4.6, keep=.16),
        *two(hip_fur(), FUR, "Thigh", voxel=4.6, keep=.16),
        *two(scars(), SCAR, "Chest", voxel=3.4, keep=.2),
        *kit.gore((0, 640, -20), 1.35, GORE, spread=1.3),
    ]


# ---- poses ----

def pose(gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"elbow_l": (1, -.1, -.5), "elbow_r": (-1, -.1, -.5), **body})
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


# It stands on its toes, heels high.
CROUCH = dict(pelvis=(0, 398, -66), hips=turn(14), chest=turn(16), head=turn(4), foot_l=(104, 92, -74), foot_r=(-104, 92, -74), toes_l=turn(30, 8), toes_r=turn(30, -8),
              knee_l=(.42, 0, 1), knee_r=(-.42, 0, 1), hand_l=(212, 424, 100), hand_r=(-212, 424, 100), elbow_l=(.45, 0, -1), elbow_r=(-.45, 0, -1))
TALL = dict(pelvis=(0, 440, -40), hips=turn(4), chest=turn(8), head=turn(2), foot_l=(76, 44, -60), foot_r=(-66, 60, -110), toes_l=turn(14), toes_r=turn(20),
            hand_l=(200, 430, 50), hand_r=(-200, 430, 50), elbow_l=(.45, 0, -1), elbow_r=(-.45, 0, -1))
RAISED = {**CROUCH, "chest": turn(4, -16), "hand_r": (-250, 850, 70), "elbow_r": (-1, -.6, -.2), "hand_l": (220, 440, 130)}
ACROSS = {**TALL, "chest": turn(14, 26), "hand_r": (130, 640, 210), "elbow_r": (-1, .1, .5), "hand_l": (210, 430, 20)}


def run():
    frames = []
    for legs, swing in zip(kit.stride(1.3, 1.35), (1, .2, -1, -.2)):
        frames.append(pose(**{**legs, "pelvis": (0, legs["pelvis"][1] * .8, 0), "hips": turn(8, -6 * swing), "chest": turn(16, 8 * swing), "head": turn(2),
                              "hand_l": (200, 660 + 20 * swing, 200), "hand_r": (-200, 660 - 20 * swing, 200), "elbow_l": (.8, -1, -.4), "elbow_r": (-.8, -1, -.4)}))
    return frames[1:] + frames[:1]


REEL = dict(gores="bleed", pelvis=(0, 440, -50), hips=turn(-6), chest=turn(-22, 8), head=turn(-46), foot_l=(70, 0, 40), foot_r=(-60, 0, -40),
            hand_l=(260, 480, 40), hand_r=(-260, 500, 20))


def lying(yaw=0.0, knees=1.0, arms=0):
    legs = kit.lying(yaw, knees, arms, 1.0, 96)
    for name in ("prop", "prop_way", "grip_r"):
        del legs[name]
    return pose(**{**legs, "hand_r": turn(yaw=yaw) @ A([-320, 44, -140.0])})


def die():
    return [pose(**REEL),
            pose(**{**REEL, "pelvis": (0, 400, -70), "hips": turn(-14), "chest": turn(-34, -10), "head": turn(-64), "foot_l": (110, 0, 60), "foot_r": (-110, 0, 30),
                    "hand_l": (330, 560, -20), "hand_r": (-330, 540, 0)}),
            pose(**{**REEL, "pelvis": (0, 230, -110), "hips": turn(-40), "chest": turn(-58), "head": turn(-80), "foot_l": (130, 0, 150), "foot_r": (-120, 0, 130),
                    "hand_l": (330, 240, -190), "hand_r": (-330, 220, -160)}),
            lying(0, 1.1)]


def sequences():
    attack = [pose(**RAISED), pose(**ACROSS)]
    return {0: ("stationary", [pose(**CROUCH)]), 1: ("running", run()), 2: ("throwing", attack), 3: ("dying", die()),
            4: ("dead", [lying(0, 1.1), lying(180, .8, 1)]), 9: ("being hit", [pose(**{**TALL, "chest": turn(-10, 8), "head": turn(-16), "hand_l": (200, 620, 180), "hand_r": (-200, 620, 180)})]),
            12: ("flinching", [pose(**{**TALL, "chest": turn(-6, -14), "head": turn(-10)})]), 13: ("striking", attack)}


MATERIALS = [
    Material(3, kit.level(kit.flesh, 0, .84), gloss=.3),
    Material(2, kit.level(kit.grain, .05, .95), gloss=.08),
    Material(1, kit.level(kit.wet, 0, .32), gloss=.6),
    Material(0, kit.level(kit.horn, .3, 1.15), gloss=.7),
    Material(1, kit.eye, glow=.5, gloss=.9),
    Material(1, kit.level(kit.wet, .1, .9), gloss=.6),
    Material(1, kit.level(kit.wet, .1, .95), gloss=.6),
]

if __name__ == "__main__":
    Creature("yeti", "The yeti", 11, RIG, parts, sequences(), MATERIALS, scale=1.05, stays="What it throws (5, 6, 7, 10, 11) stays a sprite.", detail=1.25).main()
