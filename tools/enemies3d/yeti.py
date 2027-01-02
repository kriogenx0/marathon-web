"""The yeti, or hulk, modelled after its sprites (Shapes collection 11)."""
import numpy as np

import falls
import kit
from kit import A, Biped, Creature, Material, chain, fold, loft_y, scatter, sides, smooth, tear
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, cone, cut, ellipsoid, union

HIDE, FUR, MAW, TOOTH, EYE, SCAR, GORE, BROW = range(8)

# ---- bones ----

# It stands on its toes: the foot's bone starts at the heel, high above the ground.
HEEL = 140
HIP = HEEL + 255 + 290
ARM = unit([.20, -.97, .10])
BODY = Biped(pelvis=(0, HIP, -10), chest=(0, HIP + 120, -10), head=(0, HIP + 455, 0), hip=(70, HIP, 0), thigh=290, shin=255,
             shoulder=(134, HIP + 372, -14), upper=188, fore=172, fist=40, arm=ARM, more=kit.gore_bones((0, HIP + 270, 0)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 34, -K[1] + 34)
ELBOW = fold("UArmL", "LArmL", ARM, E @ ARM - 26, E @ ARM + 26)
SHOULDER = lambda p: (["Chest"] * len(p), ["UArmL"] * len(p), np.full(len(p), .3))  # fur that lifts only a little with the arm
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), HIP + 50, HIP + 170)

# ---- shapes, for the creature's left; the right is mirrored ----


def leg():
    return union(ellipsoid((66, 120, 78), H + [6, -56, -6]), cone(H + [4, -20, 2], K + [0, 20, 0], 66, 50), ellipsoid((50, 50, 46), K + [0, 4, 4]),
                 cone(K, F, 42, 26), ellipsoid((41, 74, 40), K + [0, -70, -12]), k=20)


def foot():
    ball = F + [2, -112, 46]
    toes = [chain([ball, F + [2 + x * .7, -120, 92], F + [2 + x, -126, 128]], [24, 21, 15], 8) for x in (-34, 36)]
    return union(ellipsoid((25, 28, 29), F + [0, 2, -4]), cone(F, ball, 23, 27), *toes, k=14)


def toe_claws():
    return union(*[chain([F + [2 + x, -126, 130], F + [2 + x * 1.1, -122, 158], F + [2 + x * 1.18, -138, 184]], [12, 9, 1.5], 3) for x in (-34, 36)])


def arm():
    return union(cone(S, E, 52, 38), ellipsoid((50, 88, 60), S + ARM * 74 + [2, 0, 0]), cone(E, W, 40, 27), ellipsoid((42, 64, 43), E + ARM * 50), k=18)


FINGERS = [(-42, 14), (6, 40), (40, -10)]


def hand():
    palm = W + ARM * 26
    return union(cone(W - ARM * 14, palm, 27, 34), ellipsoid((44, 28, 38), palm + ARM * 6),
                 *[chain([palm + [x * .45, 0, z * .45], palm + ARM * 26 + [x, 0, z], palm + ARM * 46 + [x * 1.12, 0, z * 1.2]], [21, 17, 13], 5) for x, z in FINGERS], k=11)


def claws():
    return union(*[chain([W + ARM * 72 + [x * 1.12, 0, z * 1.2], W + ARM * 96 + [x * 1.16, 0, z * 1.4], W + ARM * 122 + [x * 1.05, 0, z * 1.35]], [10, 8, 1.5], 3) for x, z in FINGERS])


MOUTH = ellipsoid((25, 128, 76), (0, HIP + 272, 112))


def up(x, y, z):
    return A([x, HIP + y, z], float)


def torso():
    hull = loft_y([(HIP + y, x, z, at) for y, x, z, at in
                   ((-60, 76, 62, -22), (0, 104, 82, -16), (70, 92, 70, -8), (130, 88, 68, 2), (220, 112, 94, 6), (310, 130, 110, 2), (380, 128, 108, -8), (425, 104, 100, -8), (465, 78, 88, 2))])
    seat = [ellipsoid((58, 62, 58), up(x, -14, -46)) for x in (-42, 42)]
    chest = [ellipsoid((62, 84, 46), up(x, 318, 62)) for x in (-62, 62)]
    lips = [chain([up(x * .2, 410, 104), up(x * .8, 372, 112), up(x, 290, 116), up(x * .85, 210, 100), up(x * .2, 140, 74)], [9, 12, 13, 12, 9], 8) for x in (-34, 34)]
    hump = union(ellipsoid((96, 96, 52), up(0, 350, -84)), cone(up(0, 372, -74), up(0, 462, -30), 76, 62), k=30)
    return cut(union(union(hull, *seat, *chest, hump, cone(up(-128, 374, -14), up(128, 374, -14), 50, 50), k=30), *lips, k=10), MOUTH, k=6)


def gullet():
    return both(ellipsoid((40, 138, 60), up(0, 272, 66)), lambda p: -MOUTH(p) - 3)


def fangs():
    """Few and crooked, in turn from the left and the right."""
    out = []
    for i, y in enumerate(np.linspace(168, 378, 8)):
        wide = 22 * np.sqrt(max(0, 1 - ((y - 272) / 128) ** 2)) + 7
        s = 1 if i % 2 else -1
        out.append(chain([up(s * wide, y, 104 - abs(y - 290) * .14), up(s * wide * .6, y - 3, 114 - abs(y - 290) * .16), up(s * 4, y - 12, 112 - abs(y - 290) * .16)], [10, 8, 3], 3))
    return union(*out, k=2)


def head():
    """No face to speak of: a dome that grows straight out of the neck."""
    dome = union(ellipsoid((72, 45, 90), up(0, 480, 6)), cone(up(0, 410, -6), up(0, 480, 4), 82, 74), k=24)
    muzzle = cone(up(0, 380, 40), up(0, 452, 44), 48, 52)
    return cut(union(dome, muzzle, k=20), *[ellipsoid((42, 15, 38), up(x, 471, 92)) for x in (-38, 38)], k=8)


def brow():
    """The pale visor over its eyes, low in the middle and drawn out to a point on each side."""
    side = [chain([up(0, 487, 98), up(x * .5, 495, 97), up(x * .85, 511, 74), up(x * 1.12, 528, 48)], [9, 11, 10, 3], 7) for x in (-80, 80)]
    return union(*side, ellipsoid((60, 26, 50), up(0, 514, 48)), k=12)


def eyes():
    return union(*[chain([up(x * .30, 463, 81), up(x * .8, 472, 70), up(x * 1.12, 482, 46)], [8, 8, 5], 3) for x in (-56, 56)])


def tuft(seed, count, at, half, way, length, thick=9):
    """Shaggy hair: locks that hang over each other."""
    r = np.random.RandomState(seed)
    out = [ellipsoid(A(half) * .95, at)]
    for _ in range(count):
        d = unit(r.normal(size=3))
        root = A(at) + d * half * .85
        out.append(cone(root, root + unit(d * .7 + A(way)) * length * r.uniform(.6, 1.2), thick, 1.5))
    return union(*out, k=4)


def shoulder_fur():
    return union(tuft(1, 150, S + [0, 8, -2], (78, 60, 90), (.35, -1.2, -.1), 56, 7), tuft(2, 60, S + [-40, -14, -88], (50, 58, 30), (0, -1, -.4), 60, 7), k=4)


def hip_fur():
    return tuft(3, 90, H + [54, -118, -16], (13, 116, 36), (.7, -1, -.6), 44, 6)


def shin_fur():
    """On the back of the foot, below the heel."""
    return tuft(5, 16, F + [0, -50, -4], (15, 38, 15), (0, -1, -.7), 28, 7)


def back_fur():
    return tuft(4, 26, up(4, 235, -88), (26, 40, 16), (0, -1, -.4), 34, 8)


def slashes(body, at, along, across, out, count, long=42, gap=19):
    """Claw marks, side by side, on the skin of a body. at is near the skin, out points away from it."""
    along, across, out = unit(along), unit(across), unit(out)

    def f(p):
        q = p - at
        a, b, c = q @ along, q @ across, q @ out
        k = np.clip(np.round(b / gap + (count - 1) / 2), 0, count - 1)
        b = b - (k - (count - 1) / 2) * gap
        a = a - 9 * (np.asarray(k) % 2)
        wide = 5.2 * np.sqrt(np.clip(1 - (a / long) ** 2, 0, 1))
        return np.maximum(np.maximum(np.abs(b) - wide, np.abs(a) - long), np.abs(c) - 60) * .8
    return both(f, lambda p: body(p) - 2.2, lambda p: -body(p) - 7)


def scars():
    body, thigh = torso(), leg()
    right = lambda p: thigh(p * [-1, 1, 1])
    front, back = (0, 0, 1), (0, 0, -1)
    return [
        Part(union(slashes(body, up(-80, 372, 96), (.6, -.8, 0), (.8, .6, 0), front, 4), slashes(body, up(80, 300, 100), (-.55, -.85, 0), (.85, -.55, 0), front, 3),
                   slashes(body, up(48, 348, -110), (.6, .8, 0), (.8, -.6, 0), back, 4), slashes(body, up(-72, 250, -90), (-.35, .94, 0), (.94, .35, 0), back, 2, 44),
                   slashes(body, up(-46, 120, -70), (.45, .9, 0), (.9, -.45, 0), back, 2, 46), slashes(body, up(66, 150, -60), (-.3, .95, 0), (.95, .3, 0), back, 1, 50)), SCAR, TRUNK, voxel=3.6, keep=.2),
        Part(slashes(thigh, H + [22, -110, 60], (1, .12, 0), (-.12, 1, 0), front, 3, 30, 17), SCAR, "ThighL", voxel=3.6, keep=.2),
        Part(slashes(right, H * [-1, 1, 1] + [26, -150, 56], (.8, .6, 0), (-.6, .8, 0), front, 3, 26, 17), SCAR, "ThighR", voxel=3.6, keep=.2)]


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(leg(), HIDE, LEG, voxel=6, keep=.16),
        *two(foot(), HIDE, "Foot", voxel=5, keep=.2),
        *two(toe_claws(), TOOTH, "Foot", voxel=3.6, keep=.2),
        *two(arm(), HIDE, ELBOW, voxel=5.4, keep=.18),
        *two(hand(), HIDE, "Hand", voxel=4.4, keep=.2),
        *two(claws(), TOOTH, "Hand", voxel=3.4, keep=.2),
        Part(torso(), HIDE, TRUNK, voxel=6, keep=.24),
        Part(gullet(), MAW, "Chest", voxel=6, keep=.3),
        Part(fangs(), TOOTH, "Chest", voxel=3.4, keep=.2),
        Part(head(), HIDE, fold("Chest", "Head", (0, 1, 0), HIP + 415, HIP + 465), voxel=5, keep=.24),
        Part(brow(), BROW, "Head", voxel=4.4, keep=.22),
        Part(eyes(), EYE, "Head", voxel=3, keep=.3),
        *two(shoulder_fur(), FUR, SHOULDER, voxel=4.4, keep=.13),
        *two(hip_fur(), FUR, "Thigh", voxel=4, keep=.16),
        *two(shin_fur(), FUR, "Foot", voxel=4.2, keep=.12),
        Part(back_fur(), FUR, "Chest", voxel=4.4, keep=.13),
        *scars(),
        *kit.gore((0, HIP + 270, 0), 1.35, GORE, spread=1.3),
    ]


# ---- skin ----

def hide(p, n, ao, edge):
    """Smooth and freckled, pale where light falls, nearly black underneath."""
    v = .40 + .14 * n[:, 1] + .10 * n[:, 2] + .16 * (noise(p * .013, 1) - .5) + .10 * (noise(p * .06, 2) - .5)
    v = v - .20 * smooth(.66, .80, noise(p * .24, 3)) + .16 * smooth(.76, .90, noise(p * .2, 9))
    belly = smooth(190, 60, p[:, 1] - HIP) * smooth(-150, -70, p[:, 1] - HIP) * smooth(-.2, .5, n[:, 2]) * (np.abs(p[:, 0]) < 110)
    return np.clip(v, .05, 1) * (1 - .75 * belly) * (.10 + .90 * ao ** 1.4)


def shag(p, n, ao, edge):
    return (.26 + .5 * (noise(p * [.2, .03, .2], 7) - .5) + .3 * np.clip(edge - .4, 0, 1)) * (.25 + .75 * ao)


# ---- poses ----

def pose(gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"elbow_l": (1, -.1, -.5), "elbow_r": (-1, -.1, -.5), **body})
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


CROUCH = dict(pelvis=(0, 398, -20), hips=turn(10), chest=turn(18), head=turn(14), foot_l=(98, 0, -30), foot_r=(-98, 0, 20), toes_l=turn(0, 12), toes_r=turn(0, -12),
              knee_l=(.30, 0, 1), knee_r=(-.30, 0, 1), hand_l=(192, 425, 175), hand_r=(-192, 425, 175), elbow_l=(.3, 0, -1), elbow_r=(-.3, 0, -1))
TALL = dict(pelvis=(0, 470, -20), hips=turn(4), chest=turn(12), head=turn(12), foot_l=(66, 40, -150), foot_r=(-70, 0, 0), toes_l=turn(30), toes_r=turn(4),
            hand_l=(205, 480, 90), hand_r=(-205, 480, 90), elbow_l=(.7, 0, -1), elbow_r=(-.7, 0, -1))
RAISED = {**CROUCH, "chest": turn(10, -16), "head": turn(10, -10), "hand_r": (-240, 830, 170), "elbow_r": (-.6, -1, 0), "hand_l": (190, 430, 150)}
ACROSS = {**TALL, "chest": turn(14, 22), "hand_r": (110, 690, 235), "elbow_r": (-1, .1, .5), "hand_l": (200, 480, 60)}


def run():
    frames = []
    for legs, swing in zip(kit.stride(1.5, 1.2), (1, .2, -1, -.2)):
        frames.append(pose(**{**legs, "pelvis": (0, legs["pelvis"][1] * .69, 0), "hips": turn(14, -6 * swing), "chest": turn(30, 6 * swing), "head": turn(20),
                              "hand_l": (185, 690 + 16 * swing, 290), "hand_r": (-185, 690 - 16 * swing, 290), "elbow_l": (.8, -1, -.4), "elbow_r": (-.8, -1, -.4)}))
    return frames[1:] + frames[:1]


REEL = dict(gores="bleed", pelvis=(0, 440, -50), hips=turn(-6), chest=turn(-22, 8), head=turn(-46), foot_l=(70, 0, 40), foot_r=(-60, 0, -40),
            hand_l=(260, 480, 40), hand_r=(-260, 500, 20))


def lying(yaw=0.0, knees=1.0, arms=0):
    """On its back, the knees fallen out to the sides."""
    legs = kit.lying(yaw, knees, arms, 1.0, 96)
    for name in ("prop", "prop_way", "grip_r"):
        del legs[name]
    flat = turn(yaw=yaw)
    return pose(**{**legs, "foot_l": flat @ A([60, 40, 330]), "foot_r": flat @ A([-80, 40, 260.0]), "toes_l": flat @ turn(-70, 20), "toes_r": flat @ turn(-70, -30),
                   "knee_l": flat @ A([1, .5, .2]), "knee_r": flat @ A([-1, .6, .2]), "hand_r": flat @ A([-320, 44, -140.0])})


def die():
    return [pose(**REEL),
            pose(**{**REEL, "pelvis": (0, 400, -70), "hips": turn(-14), "chest": turn(-34, -10), "head": turn(-64), "foot_l": (110, 0, 60), "foot_r": (-110, 0, 30),
                    "hand_l": (330, 560, -20), "hand_r": (-330, 540, 0)}),
            pose(**{**REEL, "pelvis": (0, 230, -110), "hips": turn(-40), "chest": turn(-58), "head": turn(-80), "foot_l": (130, 0, 150), "foot_r": (-120, 0, 130),
                    "hand_l": (330, 240, -190), "hand_r": (-330, 220, -160)}),
            lying(0, 1.1)]


def soft(keys):
    return kit.play(RIG, pose(**CROUCH), keys, 4)


def others(mesh):
    ways = falls.Body(RIG, mesh, BODY, pose).ways(REEL, soft) + [falls.turned_over(RIG, soft, die())]
    return {3: ways, 4: falls.last_of(ways)}


def sequences():
    attack = [pose(**RAISED), pose(**ACROSS)]
    return {0: ("stationary", [pose(**CROUCH)]), 1: ("running", run()), 2: ("throwing", attack), 3: ("dying", kit.play(RIG, pose(**CROUCH), die(), 4)),
            4: ("dead", [lying(0, 1.1)] * 2), 9: ("being hit", [pose(**{**TALL, "chest": turn(-10, 8), "head": turn(-16), "hand_l": (200, 620, 180), "hand_r": (-200, 620, 180)})]),
            12: ("flinching", [pose(**{**TALL, "chest": turn(-6, -14), "head": turn(-10)})]), 13: ("striking", attack)}


MATERIALS = [
    Material(3, hide, gloss=.42, relief=.35),
    Material(2, shag, gloss=.08),
    Material(1, kit.level(kit.wet, 0, .22), gloss=.6),
    Material(0, kit.level(kit.horn, .3, 1.1), gloss=.7, relief=.3),
    Material(1, kit.level(kit.wet, .2, .6), glow=.2, gloss=.6, relief=0),
    Material(1, kit.level(kit.wet, .15, .62), gloss=.5, relief=.3),
    Material([kit.BLOOD[c] for c in ("red", "green", "red")], kit.level(kit.wet, .1, .9), gloss=.6),
    Material(3, kit.level(hide, .3, 1.2), gloss=.45, relief=.3),
]

if __name__ == "__main__":
    Creature("yeti", "The yeti", 11, RIG, parts, sequences(), MATERIALS, others=others, scale=1.05, detail=1.5, stays="What it throws (5, 6, 7, 10, 11) stays a sprite.").main()
