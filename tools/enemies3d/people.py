"""What the human characters share: a body in proportion, its clothes, a face,
hands in gloves, a pistol, and the poses that the crew and the player have in common.

Sizes follow the crew's sprites (Shapes collection 12): 810 units tall.
"""
import numpy as np

import kit
from kit import A, Biped, chain, fold, loft_y, noise, scatter, sides, smooth, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

ARM = unit([.36, -.93, .04])
HEAD = A([0, 742.0, 8])
GUN_AT = A([330.0, 420, 0])  # out of the way of the body in the rest pose


class Person:
    """The bones and the joints' names for the shapes below."""

    def __init__(self, more=None, prop="Gun"):
        self.body = Biped(pelvis=(0, 440, -4), chest=(0, 520, -8), head=(0, 676, -4), hip=(37, 428, -2), thigh=184, shin=196,
                          shoulder=(70, 634, -10), upper=122, fore=108, fist=34, arm=ARM, prop=(prop, tuple(GUN_AT)),
                          more=(more or {}) | {"Ribs": (None, (0, 0, 0))} | kit.gore_bones((0, 590, 10)))
        self.rig = Skeleton(self.body.bones)
        j = self.rig.joint
        self.H, self.K, self.F = j["ThighL"], j["ShinL"], j["FootL"]
        self.S, self.E, self.W = j["UArmL"], j["LArmL"], j["HandL"]
        self.leg_bones = fold("ThighL", "ShinL", (0, -1, 0), -self.K[1] - 34, -self.K[1] + 34)
        self.arm_bones = fold("UArmL", "LArmL", ARM, self.E @ ARM - 26, self.E @ ARM + 26)
        self.trunk_bones = fold("Pelvis", "Chest", (0, 1, 0), 468, 536)

    # ---- clothes, for the left side; the right is mirrored ----

    def trousers(self):
        """A leg down into the boot, creased behind the knee and at the crotch."""
        h, k, f = self.H, self.K, self.F
        thigh = union(cone(h + [4, 6, 0], h + [2, -100, 6], 47, 38), cone(h + [2, -100, 6], k + [0, 6, 6], 38, 29),
                      ellipsoid((36, 46, 38), h + [2, 2, -20]), k=18)
        shin = union(cone(k + [0, 10, 6], k + [0, -80, -6], 29, 27), k=8)
        return bump(union(thigh, shin, k=14), creases(k[1], 34, 2.2, tilt=.5))

    def boot(self):
        """Up to the knee, laced with straps outside, with a proper heel and sole."""
        k, f = self.K, self.F
        shaft = union(loft_y([(k[1] + 12, 31, 32, 6), (k[1] - 16, 31, 33, 2), (k[1] - 70, 31, 35, -8), (k[1] - 130, 25, 27, -5),
                              (f[1] + 8, 25, 28, 0)]), k=6)
        shaft = place(shaft, at=(k[0], 0, 0))
        front = ellipsoid((19, 40, 11), k + [0, 14, 30])  # knee guard
        foot = union(ellipsoid((25, 26, 36), f + [0, -14, 6]), ellipsoid((28, 21, 37), f + [3, -26, 48]),
                     ellipsoid((23, 24, 24), f + [0, -20, -18]), k=16)
        sole = union(ellipsoid((30, 60, 52), f + [2, -34, 34]), ellipsoid((25, 60, 32), f + [0, -34, -14]), k=14)
        sole = both(sole, lambda p: np.abs(p[:, 1] - 6) - 7)
        straps = [both(lambda p, y=y: np.abs(p[:, 1] - y) - 3.5, lambda p: shaft(p) - 1.6) for y in np.linspace(k[1] - 28, f[1] + 34, 5)]
        buckles = [box((4, 5, 8), (k[0] + 34 - 1.6 * i, y, -3), r=2) for i, y in enumerate(np.linspace(k[1] - 28, f[1] + 34, 5))]
        above = lambda p: 0 - p[:, 1]
        return both(union(union(shaft, foot, front, k=9), *straps, *buckles, sole, k=2.5), above)

    def sleeve(self):
        s, e, w = self.S, self.E, self.W
        upper = union(ellipsoid((31, 35, 35), s + [0, -4, 0]), cone(s, s + ARM * 70, 30, 27), cone(s + ARM * 70, e, 27, 22), k=14)
        fore = union(cone(e, e + ARM * 40, 21, 18), cone(e + ARM * 40, w, 18, 13), k=12)
        return bump(union(upper, fore, k=12), creases(e[1], 28, 2.0, tilt=-.3))

    def gauntlet(self):
        """The long cuff of the glove."""
        e, w = self.E, self.W
        along = lambda p: (p - A(e, np.float32)) @ A(ARM, np.float32)
        shell = cone(e + ARM * 12, w + ARM * 4, 27, 19)
        ribs = [both(lambda p, d=d: np.abs(along(p) - d) - 2.2, lambda p: shell(p) - 2.5) for d in (34, 50, 66, 82)]
        return union(both(shell, lambda p: np.abs(along(p) - 62) - 46), *ribs, k=2)

    def hand(self):
        """Closed around something as thick as a grip, along z."""
        w = self.W
        across = unit(np.cross(ARM, [0, 0, 1]))
        grip = w + ARM * self.body.fist
        palm = union(ellipsoid((15, 21, 24), w + ARM * 16 + across * 9), cone(w - ARM * 6, w + ARM * 10, 15, 16), k=8)
        fingers = []
        for i, z in enumerate((-20, -7, 6, 19)):
            size = (6.4, 7.2, 7.4, 6.8)[i]
            ring = [grip + ARM * (14.5 * np.cos(t)) + across * (14.5 * np.sin(t)) + [0, 0, z] for t in (2.0, 1.0, -.1, -1.2, -2.2)]
            fingers.append(chain(ring, [size + 1, size + .8, size, size - .4, size - 1], 2.5))
        thumb = chain([w + ARM * 8 + [0, 0, 18], grip - ARM * 6 - across * 18 + [0, 0, 20], grip + ARM * 14 - across * 18 + [0, 0, 10]],
                      [9, 7.6, 6], 3)
        return union(union(palm, k=1), *fingers, thumb, k=2.6)

    def torso(self, wide=1.0):
        """A close-fitting top: chest, shoulder blades, waist."""
        core = loft_y([(452, 61, 46, -4), (486, 57, 43, -2), (524, 58, 43, 0), (566, 67, 48, 0), (606, 74, 51, -2), (636, 72, 46, -8),
                       (660, 54, 38, -10), (676, 32, 32, -8), (690, 27, 28, -6)], power=2.35)
        chest = [ellipsoid((37, 30, 20), (x, 612, 34)) for x in (-32, 32)]
        blades = [ellipsoid((30, 40, 16), (x, 612, -42)) for x in (-36, 36)]
        hips = ellipsoid((62, 40, 50), (0, 452, -8))
        spine = chain([(0, 640, -66), (0, 560, -58), (0, 500, -56)], [7, 8, 7], 6)
        joints = [ellipsoid((34, 34, 35), (x * self.S[0] * .94, self.S[1] - 4, self.S[2])) for x in (-1, 1)]
        body = cut(union(core, *chest, *blades, *joints, hips, k=16), spine, k=10)
        return kit.slim(bump(body, creases(520, 60, 1.8, tilt=.35)), wide)

    def collar(self):
        ring = loft_y([(664, 41, 41, -8), (690, 34, 35, -4), (706, 33, 34, -2)])
        return cut(both(ring, lambda p: np.abs(p[:, 1] - 686) - 19), loft_y([(690, 26, 27, -4), (720, 28, 29, -2)]), k=2)

    def belt(self):
        """A webbing belt with a buckle and pouches."""
        band = both(loft_y([(446, 66, 54, -6), (470, 63, 50, -5), (492, 61, 47, -4)], power=2.4), lambda p: np.abs(p[:, 1] - 472) - 17)
        pouches = [place(box((w * .64, 26, 13), r=5), at=(np.sin(a) * 62, 464, np.cos(a) * 50 - 5), ry=np.degrees(a))
                   for a, w in ((.75, 30), (-.75, 30), (1.5, 36), (-1.5, 36), (2.5, 30), (-2.5, 30))]
        flaps = [place(box((w * .64 + 1.5, 9, 14.5), r=3), at=(np.sin(a) * 62, 478, np.cos(a) * 50 - 5), ry=np.degrees(a))
                 for a, w in ((.75, 30), (-.75, 30), (1.5, 36), (-1.5, 36), (2.5, 30), (-2.5, 30))]
        buckle = box((14, 11, 5), (0, 472, 46), r=3)
        return union(band, *pouches, *flaps, buckle, k=2)

    # ---- the head ----

    def neck(self):
        return cone((0, 660, -8), (0, 716, 0), 26, 25)


def creases(middle, reach, deep, tilt=0.0):
    """Cloth bunched around a joint at a height."""
    def f(p):
        near = np.exp(-((p[:, 1] - middle) / reach) ** 2)
        wave = np.sin((p[:, 1] + tilt * p[:, 0] + .5 * p[:, 2]) * .30 + 4 * noise(p * .02, 11))
        return .8 * deep * near * wave + .8 * (noise(p * [.025, .012, .025], 12) - .5)
    return f


def skull():
    """The bare head: cranium, cheekbones, jaw, brow, nose, lips and ears, with
    sockets for the eyes. Faces z."""
    at = HEAD
    cranium = ellipsoid((41, 48, 50), at + [0, 14, -6])
    face = loft_y([(at[1] - 57, 13, 13, 24), (at[1] - 47, 23, 24, 18), (at[1] - 28, 32, 33, 13), (at[1] - 4, 37, 38, 9),
                   (at[1] + 22, 37, 40, 6)], power=2.3)
    cheeks = [ellipsoid((13, 11, 12), at + [x * 24, -9, 33]) for x in (-1, 1)]
    brow = chain([at + [-29, 12, 35], at + [-12, 13, 44], at + [12, 13, 44], at + [29, 12, 35]], [6, 7, 7, 6], 5)
    nose = union(cone(at + [0, 6, 45], at + [0, -13, 56], 5, 7.5), *[ellipsoid((5.5, 5, 6.5), at + [x * 6, -16, 49]) for x in (-1, 1)], k=5)
    lips = union(ellipsoid((14, 3.8, 7), at + [0, -28.5, 43]), ellipsoid((12.5, 4.6, 7), at + [0, -35, 42]), k=1.5)
    chin = ellipsoid((13, 10, 11), at + [0, -49, 34])
    ears = [cut(place(ellipsoid((5, 16, 10)), at=at + [x * 41, -2, -4], ry=x * 18), ellipsoid((4, 9, 5), at + [x * 46, -1, -1]), k=3) for x in (-1, 1)]
    sockets = [ellipsoid((11, 7.5, 9), at + [x * 16, 3, 45]) for x in (-1, 1)]
    head = cut(union(cranium, face, *cheeks, chin, k=13), *sockets, k=5)
    lids = [cut(ellipsoid((9.6, 8.6, 9), at + [x * 16, 3, 37]), ellipsoid((8.6, 3.9, 14), at + [x * 16, 2.4, 45]), k=1) for x in (-1, 1)]
    return union(union(head, brow, nose, k=6), lips, *ears, *lids, k=3)


def eyeballs():
    return union(*[ellipsoid((8, 8, 8), HEAD + [x * 16, 3, 37]) for x in (-1, 1)])


def hair():
    """Cropped short: a cap over the cranium, open at the face and the ears."""
    at = HEAD
    # Flat on top, square at the temples.
    shape = loft_y([(at[1] - 30, 30, 30, -18), (at[1] - 4, 41, 47, -9), (at[1] + 30, 43, 51, -7), (at[1] + 54, 39, 45, -7),
                         (at[1] + 66, 30, 35, -8)], power=2.5)
    cap = bump(shape, lambda p: 1.6 * (noise(p * .35, 21) - .5))
    line = lambda p: np.minimum(at[1] + 25 - p[:, 1] - 2, (p[:, 2] - at[2] - 2) * .8 + (at[1] - 6 - p[:, 1]) * 0)
    front = lambda p: both(lambda q: at[1] + 29 - .10 * np.abs(q[:, 0]) - q[:, 1] - 0.0 * q[:, 2])(p)
    # In front of the ears it starts at the forehead, behind them at the nape.
    low = lambda p: np.where(p[:, 2] > at[2] + 4, front(p), at[1] - 22 + .5 * np.clip(p[:, 2] - at[2] + 34, 0, 30) - p[:, 1])
    burns = [box((5, 15, 7), at + [x * 38, 8, 7], r=3) for x in (-1, 1)]
    return union(both(cap, low), *burns, k=3)


# ---- a pistol, upright in the grip: the barrel along +y, the grip along z ----

def pistol():
    """The .44 as the crew carry it, a slender revolver; the hand holds it at GUN_AT."""
    g = GUN_AT
    along = lambda r, low, high, z: cyl(r, g[1] + low, g[1] + high, center=(g[0], g[2] + z), r=1.2, axis=1)
    drum = cut(along(14, 6, 38, 19), *[cyl(3, g[1] + 12, g[1] + 40, center=(g[0] + 14.5 * np.cos(a), g[2] + 19 + 14.5 * np.sin(a)), r=1, axis=1)
                                       for a in np.arange(6) * np.pi / 3 + .5], k=1)
    frame = union(box((6, 24, 5), g + [0, 20, 34], r=1.5), box((5, 6, 14), g + [0, 2, 18], r=2), box((5, 22, 3.5), g + [0, 20, 6], r=1.5), k=2)
    barrel = union(along(8.6, 38, 114, 25), along(5, 38, 100, 12), box((2.6, 36, 4), g + [0, 76, 34], r=1), k=2)
    grip = place(box((7, 11, 26), r=4), at=g + [0, -6, -8], rx=14)
    guard = cut(box((3, 14, 9), g + [0, 20, -4], r=5), box((6, 10, 5.5), g + [0, 20, -3], r=4))
    sight = box((1.6, 4, 4), g + [0, 107, 39], r=.8)
    hammer = chain([g + [0, -2, 26], g + [0, -12, 34]], [4, 3], 2)
    return cut(union(drum, frame, barrel, grip, guard, sight, hammer, k=1.2), along(4.6, 104, 124, 25), k=.6)


# ---- surfaces ----

def skin(p, n, ao, edge):
    """Pores and a little unevenness; lips and lids come out of the shape."""
    v = .62 + .16 * (noise(p * .05, 1) - .5) + .10 * (noise(p * .55, 2) - .5) + .05 * (noise(p * 1.1, 3) - .5)
    q = p - HEAD
    lips = np.exp(-((q[:, 1] + 31.5) / 5) ** 2 - (q[:, 0] / 12) ** 2) * (q[:, 2] > 36)
    beard = np.clip((-14 - q[:, 1]) / 14, 0, 1) * (q[:, 2] > -10)
    brows = np.exp(-((q[:, 1] - 15 + .012 * q[:, 0] ** 2 * .5) / 3.2) ** 2) * smooth(4, 8, np.abs(q[:, 0])) * smooth(30, 25, np.abs(q[:, 0])) * (q[:, 2] > 30)
    v = v - .10 * lips - .07 * beard * (.6 + .8 * noise(p * .8, 5)) - .42 * brows
    return v * (.25 + .75 * ao ** 1.2)


def hairs(p, n, ao, edge):
    return .02 + .07 * noise(p * [.7, .25, .7], 6) + .03 * noise(p * .2, 7)


def eyes(p, n, ao, edge):
    """White, with an iris and a pupil looking ahead."""
    q = p - HEAD
    r = np.hypot(np.abs(q[:, 0]) - 16, q[:, 1] - 2.6)
    v = np.where(r < 1.9, .02, np.where(r < 3.9, .20, .86))
    return np.where(q[:, 2] > 40, v, .7)


def twill(p, n, ao, edge):
    """Dense cloth: a fine weave, worn a little lighter on the folds."""
    weave = np.sin((p[:, 1] + p[:, 0] + p[:, 2]) * 1.9) * .5 + .5
    broad = noise(p * [.02, .012, .02], 1)
    folds = noise(p * [.06, .03, .06], 2)
    v = .55 + .22 * (broad - .5) + .22 * (folds - .5) + .07 * (weave - .5) + .10 * (noise(p * .4, 3) - .5)
    return (v + .30 * np.clip(edge - .5, 0, 1)) * (.16 + .84 * ao ** 1.3)


def leather(p, n, ao, edge):
    """Grained, creased and rubbed pale at the edges."""
    cells = np.abs(noise(p * .28, 4) - .5) * 2
    creased = np.clip(.12 - np.abs(noise(p * [.05, .11, .05], 5) - .5), 0, 1) * 1.6
    v = .13 + .08 * (noise(p * .03, 1) - .5) + .08 * (cells - .5) - creased * .4
    return (v + .34 * np.clip(edge - .42, 0, 1)) * (.2 + .8 * ao ** 1.3)


# ---- poses ----

class Poses:
    """The poses that sprites of people have in common, for a function
    pose(gores=, apart=, flash=, **what Biped.pose takes)."""

    # The pistol held up beside the head in both hands.
    READY = dict(pelvis=(0, 432, 0), hips=turn(0, -6), chest=turn(2, -10), head=turn(0, 4), foot_l=(94, 0, 0), foot_r=(-90, 0, 8),
                 toes_l=turn(0, 26), toes_r=turn(0, -22), knee_l=(.3, 0, 1), knee_r=(-.3, 0, 1),
                 prop=(-66, 690, 106), prop_way=(-.32, .84, .42), prop_side=(.1, -.45, .9), grip_l=-14, grip_r=6,
                 elbow_l=(.34, -1, .1), elbow_r=(-.38, -1, .05))
    AIM = {**READY, "chest": turn(3, -4), "head": turn(2, 0), "prop": (-8, 706, 238), "prop_way": (0, .02, 1),
           "prop_side": (0, 1, 0), "grip_l": -10, "grip_r": 4, "elbow_l": (.6, -1, 0), "elbow_r": (-.6, -1, 0)}
    HIT = {**READY, "pelvis": (0, 426, -18), "hips": turn(-3, 6), "chest": turn(-12, 14), "head": turn(-10, 24), "foot_l": (72, 0, 40),
           "foot_r": (-66, 0, -46), "toes_r": turn(6, -18), "prop": (26, 616, 112), "prop_way": (.30, .9, .2)}

    @staticmethod
    def stride():
        at = lambda *a: tuple(A(a, float))
        contact = dict(foot_l=at(20, 0, 122), toes_l=turn(-10), foot_r=at(-24, 62, -196), toes_r=turn(52),
                       knee_l=(.08, 0, 1), knee_r=(-.08, 0, 1), pelvis=at(0, 418, 0))
        passing = dict(foot_l=at(18, 0, -14), toes_l=turn(4), foot_r=at(-24, 132, -132), toes_r=turn(62),
                       knee_l=(.08, 0, 1), knee_r=(-.1, 0, 1), pelvis=at(0, 436, 0))
        return [passing, contact, kit.other_side(passing), kit.other_side(contact)]

    REEL = dict(gores="bleed", pelvis=(0, 422, -30), hips=turn(-10, 8), chest=turn(-24, 10), head=turn(-46, 14), foot_l=(70, 62, 66),
                foot_r=(-50, 14, -24), toes_l=turn(-22, 10), knee_l=(.3, 0, 1), knee_r=(-.3, 0, 1), prop=(-250, 560, 100),
                prop_way=(-.5, .6, .5), hand_l=(214, 640, 70), hand_r=(-196, 566, 70), elbow_l=(.4, -1, -.3), elbow_r=(-.4, -1, -.3))

    @staticmethod
    def lying(yaw=0.0, knees=1.0, arms=0):
        """On the back, the knees drawn up as in the sprites."""
        return {**kit.lying(yaw, knees, arms, .84, 58), "prop_side": (0, 1, 0)}


def falling(pose, drop):
    """Six frames of falling on the back. drop: what happens to what was held."""
    r = Poses.REEL
    steps = [
        {}, dict(pelvis=(0, 404, -52), hips=turn(-14, 4), chest=turn(-30, 4), head=turn(-50, 6), hand_l=(236, 600, 30), hand_r=(-222, 560, 20),
                 foot_l=(80, 8, 82), foot_r=(-56, 0, 10)),
        dict(pelvis=(0, 356, -78), hips=turn(-22), chest=turn(-38), head=turn(-46), hand_l=(236, 500, -10), hand_r=(-230, 460, -10),
             foot_l=(88, 0, 96), foot_r=(-70, 0, 50)),
        dict(pelvis=(0, 278, -96), hips=turn(-36), chest=turn(-50), head=turn(-52), hand_l=(244, 350, -50), hand_r=(-240, 330, -60),
             foot_l=(98, 0, 110), foot_r=(-84, 0, 84)),
        dict(pelvis=(0, 178, -100), hips=turn(-56), chest=turn(-66), head=turn(-66), hand_l=(248, 190, -120), hand_r=(-246, 180, -130),
             foot_l=(104, 0, 130), foot_r=(-92, 0, 110)),
    ]
    out = [pose(**{**r, **s, "prop": drop[i][0], "prop_way": drop[i][1]}) for i, s in enumerate(steps)]
    return out + [pose(**Poses.lying(0, 1.05, 0))]


KEPT = ("ThighL", "ShinL", "FootL", "UArmR", "LArmR", "HandR")  # whole limbs: skin that spans a gap would stretch


def ribs():
    """A piece of a ribcage, for the bone Ribs."""
    spine = chain([(-54, 14, -10), (0, 20, -16), (54, 12, -8)], [9, 10, 8], 5)
    bows = [chain([(x, 18, -14), (x + 3, 46, 6), (x + 2, 48, 34), (x - 2, 28, 54)], [5, 5, 4.4, 3], 4) for x in (-44, -26, -8, 10, 28, 46)]
    return union(spine, *bows, k=4)


SPRAYS = ((100, 26, .0), (150, 30, .0), (180, 34, .4))  # how far it reaches, how many streaks, where they begin


def spray(step):
    """Blood bursting out of the chest towards +z, in three stages: streaks that
    bend over and fall, and in the end come apart in drops."""
    reach, count, start = SPRAYS[step]
    rng = np.random.default_rng(7)
    shapes = [ellipsoid((40, 44, 20), (0, -6, 0))] if step < 2 else []
    for i in range(count):
        z = 1 - 1.15 * (i + .5) / count
        turned = i * 2.4 + rng.uniform(-.3, .3)
        way = A([np.cos(turned) * np.sqrt(1 - z * z), np.sin(turned) * np.sqrt(1 - z * z) + .15, z * .8])
        far, thick = reach * rng.uniform(.65, 1.25), rng.uniform(6, 10.5)
        at = lambda s: way * far * s + A([0, -.42, 0]) * far * s * s
        steps = np.linspace(start, 1, 5)
        if step == 2 and i % 2:
            shapes += [ellipsoid((thick, thick * 1.5, thick), at(s)) for s in steps[1::2]]
        else:
            shapes.append(chain([at(s) for s in steps], [thick * r for r in (1.1, .8, .75, 1.0, .7)], 2))
    return union(*shapes, k=3)


def ruin(rig, world, yaw=0.0, whole=False):
    """After an explosion little of a body is left: a leg, an arm, ribs."""
    if not whole:
        for name in rig.names:
            if name not in KEPT and not name.startswith(("Gore", "Splash", "Puddle", "Gun")):
                world[name] = kit.AWAY
    world["Ribs"] = (turn(yaw=yaw + 25), turn(yaw=yaw) @ A([112, 0, 24], float))


def bursting(rig, pose, remains, frames=5):
    """Hit so hard that nothing holds together."""
    r = Poses.REEL
    out = [pose(**r)]
    for t in np.linspace(.2, .8, frames - 2):
        gores, apart = kit.burst(t, .86)
        w = pose(**{**r, "pelvis": (0, 422 * (1 - t) + 46, -60), "hips": turn(-24 - 50 * t), "chest": turn(-34 - 48 * t),
                           "prop": (-260 - 60 * t, 480 * (1 - t) + 20, 40), "prop_way": (-.9, .5 * (1 - t), .2),
                           "gores": gores, "apart": apart})
        if t > .35:
            ruin(rig, w)
            w["Ribs"] = (turn(200 * t, 90 * t), w["Ribs"][1] + [0, 330 * (1 - t), 0])
        out.append(w)
    return out + [remains]
