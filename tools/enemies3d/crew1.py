"""The first game's crew: a man in a loose jumpsuit, unarmed (Shapes collection 12)."""
import numpy as np
from scipy.spatial.transform import Rotation

import falls
import kit
from kit import A, MARATHON, Collection, Creature, Material, chain, noise, smooth, tube
from human import Human
from people import Figure, Poses, leather
from rig import Part, turn
from sdf import both, box, bump, cut, cyl, ellipsoid, loft, place, union

CLOTH, LEATHER, SKIN, HAIR, EYE, PATCH, GORE, GUT, WOUND = range(9)

# What bursts hangs on bones of its own: the body's own bones stay, for what they carry.
BLEEDS = ("Soak", "Exit", "Exit2", "Cough", "Cough2", "Burst", "Burst2")
TORN = ("UArmL", "UArmR", *(f"Gore{i}" for i in range(5)))  # when he bursts
LOOSE = {"Breast": "Chest", "Hip": "Pelvis", "CapL": "UArmL", "CapR": "UArmR"}


class Man(Figure):
    """His hands are bare and empty."""
    CURL = {s: {1: (0, 14, 20), 2: (38, 52, 30), 3: (46, 60, 34), 4: (50, 64, 36), 5: (54, 66, 36)} for s in "LR"} | {"thumb" + s: (.75, .1, .65) for s in "LR"}

    FRAME = .78, .89, 4, .80

    def __init__(self):
        joint = Human(810, self.CURL, self.FRAME).joint
        super().__init__({n: (None, tuple(joint[own])) for n, own in LOOSE.items()} | {n: (None, (0, 0, 0)) for n in BLEEDS})


WHO = Man()
RIG = WHO.rig
LEG, ELBOW, WRIST = WHO.human.joint["ShinL"][0], WHO.E, (WHO.W - WHO.E) @ WHO.arm
BELT = 470
ARMPIT = WHO.human.joint["UArmL"][0] + 7, 600


def trunk(p):
    """The body, a little slimmer in the waist."""
    slim = 1 - .10 * np.exp(-((p[:, 1] - 478) / 52) ** 2) * (np.abs(p[:, 0]) < 108)
    return WHO.loose((p / np.stack([slim, 0 * slim + 1, slim], 1)).astype(np.float32)) * slim


# ---- clothes ----

def side(p):
    """The same place on his left."""
    return np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1).astype(np.float32)


def trouser():
    """A straight leg, wide over the shoe."""
    return kit.loft_y([(4, 33, 44, 5), (30, 31, 41, 4), (90, 27.5, 34, -4), (170, 28.5, 35, -8), (250, 30, 35, -3), (330, 33, 39, 8), (400, 36, 45, 12)], power=2.15)


TROUSER = trouser()


def cloth_shape(p):
    """The jumpsuit without its folds: full over the belt, straight in the legs, wide in the sleeves."""
    q = side(p)
    puff = 4 + 10 * np.exp(-((p[:, 1] - 528) / 26) ** 2) * smooth(118, 96, q[:, 0]) + 5 * np.exp(-((p[:, 1] - 610) / 42) ** 2) * smooth(100, 60, q[:, 0])
    puff += 7 * np.exp(-((p[:, 1] - 572) / 34) ** 2) * smooth(78, 40, q[:, 0]) * smooth(10, 40, p[:, 2])  # it hangs straight down from the chest
    reach = WHO.reach(p)
    puff += np.where(q[:, 0] > 104, 1 + 3 * np.exp(-((reach - 78) / 34) ** 2) - 4 * smooth(WRIST - 22, WRIST - 8, reach), 0)
    body = trunk(p) - puff
    legs = TROUSER(q - A([LEG, 0, 0], np.float32))
    legs = np.where(p[:, 1] < 430, legs, 40 + legs)
    k = 16.0
    h = np.clip(.5 + .5 * (body - legs) / k, 0, 1)
    both_ = body * (1 - h) + legs * h - k * h * (1 - h)
    gap = 3.2 * smooth(396, 330, p[:, 1]) + .8 - q[:, 0]  # one leg does not touch the other
    return np.where(p[:, 1] < 404, np.maximum(both_, gap), both_).astype(np.float32)


def creases(p):
    """Its folds: those of cloth on a moving body, and the slack of a suit cut too wide."""
    q = side(p)
    ridge = lambda phase: (1 - np.abs(np.sin(phase))) ** 1.5 - .45
    warp = 2.4 * noise(p * .019, 31) + 1.3 * noise(p * .047, 32)
    out = 1.35 * WHO.folds(p)
    # Hanging down the shins and gathered on the shoes.
    out += 2.6 * smooth(210, 150, p[:, 1]) * ridge(np.arctan2(p[:, 2], q[:, 0] - LEG) * 2.2 + p[:, 1] * .012 + warp) * (q[:, 0] < 110)
    out += 4.2 * np.exp(-((p[:, 1] - 44) / 26) ** 2) * ridge(p[:, 1] * .115 + .05 * p[:, 0] + warp) * (q[:, 0] < 110)
    # Bloused over the belt, and pulled together between the shoulder blades.
    out += 3.6 * np.exp(-((p[:, 1] - 520) / 30) ** 2) * ridge(np.arctan2(p[:, 0], p[:, 2] - 15) * 5 + p[:, 1] * .02 + warp) * (q[:, 0] < 112)
    out += 3.0 * smooth(6, -14, p[:, 2]) * np.exp(-((p[:, 1] - 600) / 52) ** 2) * ridge((p[:, 1] - .62 * q[:, 0]) * .062 + warp) * (q[:, 0] < 100)
    out += 2.4 * smooth(20, 40, p[:, 2]) * np.exp(-((p[:, 1] - 596) / 46) ** 2) * ridge(q[:, 0] * .05 - p[:, 1] * .022 + warp) * (q[:, 0] < 92)
    return out + 3.0 * (noise(p * [.022, .013, .022], 33) - .5) - 12 * armhole(p)


def armhole(p):
    """1 where the sleeve folds against the chest and the back: from the armpit up over the shoulder."""
    q = side(p)
    before = smooth(4, 26, p[:, 2])  # farther in on the chest, where the hanging arm pushes the cloth together
    way = q[:, 0] - (ARMPIT[0] - 20 * before - (.30 - .18 * before) * (q[:, 1] - ARMPIT[1]))
    return np.exp(-(way / (7 + .05 * np.clip(670 - q[:, 1], 0, 80))) ** 2) * smooth(ARMPIT[1] - 34, ARMPIT[1] - 6, q[:, 1]) * smooth(686, 628, q[:, 1])


def flap(p):
    """Where the front closes: from the collar down, a little to his left."""
    return p[:, 0] - 9 - .05 * (p[:, 1] - 480)


def seams(p):
    """Sewn lines: the yoke over the shoulder blades, the sleeves, down the legs, the edge of the flap."""
    q = side(p)
    line = lambda d, wide=1.7: np.exp(-(d / wide) ** 2)
    out = line(p[:, 1] - 604 - .5 * q[:, 0]) * (p[:, 2] < 2) * (q[:, 0] < 84)
    out += line(q[:, 0] - 98 + .12 * (650 - p[:, 1])) * (p[:, 1] > 590)
    out += line(p[:, 2] - 2) * (p[:, 1] < 440) * (q[:, 0] > LEG)
    out += line(flap(p) - 11, 1.5) * (p[:, 2] > 14) * (p[:, 1] > 486) * (p[:, 1] < 690)
    return -2.0 * out


def raised(p):
    """What is sewn on: the flap over the zip and the bands of the cuffs."""
    d = np.abs(flap(p)) - 11
    out = 2.4 * smooth(1.5, -1.5, d) * smooth(12, 22, p[:, 2]) * (p[:, 1] > 486)
    reach = np.where(np.abs(p[:, 0]) > 150, WHO.reach(p), 0)
    return out + 1.8 * smooth(WRIST - 25, WRIST - 22, reach)


SUIT = bump(cloth_shape, lambda p: creases(p) + seams(p) + raised(p))


def jumpsuit():
    wrist = lambda p: np.where(np.abs(p[:, 0]) > 150, WHO.reach(p) - WRIST + 5, -99)
    shape = SUIT
    hollow = lambda p: np.maximum(TROUSER(side(p) - A([LEG, 0, 0], np.float32)) + 5, p[:, 1] - 26)
    whole = union(both(shape, lambda p: p[:, 1] - 694), collar(), k=5)
    return cut(both(whole, lambda p: 11 + .10 * np.clip(p[:, 2], -30, 40) - p[:, 1], wrist), hollow)


def pockets():
    """On the outside of the thighs, with a flap."""
    region = lambda low, high, grow: both(lambda p: cloth_shape(p) - 4 - grow, lambda p: 4 - cloth_shape(p) - 8, lambda p: np.abs(p[:, 1] - (low + high) / 2) - (high - low) / 2, lambda p: np.abs(p[:, 2] - 8) - 27 - grow * .4,
                                          lambda p: LEG + 6 - np.abs(p[:, 0]))
    bag = bump(region(276, 344, 1), lambda p: 5 * np.exp(-((p[:, 1] - 308) / 20) ** 2 - ((p[:, 2] - 8) / 20) ** 2) + 2.2 * (noise(p * .07, 41) - .5))
    lid = region(334, 358, 3.4)
    return union(bag, lid, k=1.2)


def patch():
    """The badge on his left upper arm."""
    middle, along = WHO.human.joint["UArmL"] + WHO.arm * 58, WHO.arm
    out = unit_out()
    across = np.cross(along, out)
    def f(p):
        q = p - middle
        a, b = np.abs(q @ along), np.abs(q @ across)
        return np.maximum(np.maximum(np.maximum(a - 19, b - 17), .72 * (a + b) - 22), np.maximum(cloth_shape(p) - 5.5, -q @ out))
    return f


def unit_out():
    """Outwards from the arm, away from the body."""
    out = A([1, .2, .12]) - WHO.arm * (A([1, .2, .12]) @ WHO.arm)
    return out / np.linalg.norm(out)


def belt():
    """Broad webbing with a flat buckle."""
    shape = lambda p: np.maximum(trunk(p) - 9, np.abs(p[:, 0]) - 106)
    band = bump(both(shape, lambda p: np.abs(p[:, 1] - BELT) - 19), lambda p: -1.6 * np.exp(-((np.abs(p[:, 1] - BELT) - 14.5) / 1.3) ** 2))
    return band


def collar():
    """It stands up around the neck, open at the throat."""
    neck = lambda p: WHO.face(p) - 9 - 3 * smooth(704, 688, p[:, 1])
    top = lambda p: p[:, 1] - 716 + .26 * p[:, 2] + 16 * np.exp(-(flap(p) / 9) ** 2) * (p[:, 2] > 20)
    shape = both(neck, lambda p: 684 - p[:, 1], top, lambda p: np.hypot(p[:, 0], p[:, 2] - 3) - 43)
    return cut(shape, lambda p: np.maximum(WHO.face(p) - 2.6, 698 - p[:, 1]))


def shoes():
    """Black, round at the toe, with a welt and a heel."""
    foot = A([WHO.human.joint["FootL"][0] * 1.08, 19, 56], np.float32)
    leg = lambda p: np.maximum(WHO.loose(p) - 4.5, p[:, 1] - 66)
    shape = union(leg, lambda p: ellipsoid((29, 21, 40), (0, 0, 0))(side(p) - foot), k=10)
    flat = lambda p: shape(np.stack([p[:, 0], np.full(len(p), 17.0), p[:, 2]], 1)) - 2.8
    sole = both(flat, lambda p: np.abs(p[:, 1] - 5) - 7 + np.where(p[:, 2] < -4, 0, 4.0) * (p[:, 1] < 4))
    return union(both(shape, lambda p: 7 - p[:, 1]), sole, k=1.4)


# ---- the head and the hands ----

def grown(p):
    """1 where his hair grows: down to the nape behind the ears, sideburns before them."""
    line = np.interp(p[:, 2], (-20, -2, 5, 10, 26, 30, 37, 45, 56, 80), (714, 718, 734, 774, 777, 750, 752, 783, 796, 800))
    return smooth(-4, 4, p[:, 1] - line + 3 * (noise(p * .25, 23) - .5))


def hair():
    """Brushed back and full on top, short over the ears."""
    def f(p):
        d = WHO.face(p)
        close = np.abs(d) < 24
        out = d + 6.0
        if close.any():
            q = p[close]
            long = 4.2 + 7.5 * smooth(772, 806, q[:, 1]) + 2.5 * smooth(20, 60, q[:, 2]) * smooth(780, 800, q[:, 1]) + 3 * smooth(6, -14, q[:, 2])
            strands = 2.2 * (noise(q * [.34, .12, .10], 21) - .5) + 1.2 * np.sin(q[:, 0] * .55 + 5 * noise(q * .05, 22))
            out[close] = d[close] + 3 - (3 + long) * np.maximum(WHO.dark(q), grown(q)) + strands
        return out.astype(np.float32)
    return both(f, lambda p: 712 - p[:, 1], lambda p: p[:, 1] - 826)


def hand(s):
    k = 1 if s == "L" else -1
    return both(WHO.hands[s], lambda p: (WHO.W @ WHO.arm - 26) - (p[:, 0] * k * WHO.arm[0] + p[:, 1] * WHO.arm[1]))


# ---- what is inside ----

def soaked():
    """The shot goes through him: the cloth around both holes is soaked, with runs down to the belt."""
    def ragged(p):
        front = p[:, 2] > 15
        x, y = p[:, 0] - np.where(front, 6, -8), p[:, 1] - np.where(front, 606, 612)
        a = np.arctan2(y, x)
        size = np.where(front, 1.0, .74) * (1 + .16 * np.sin(5 * a + 1) + .12 * np.sin(9 * a) + .10 * np.sin(14 * a + 2))
        blot = np.hypot(x / 66, y / 58) - size
        runs = np.minimum.reduce([np.maximum(np.abs(x - at) / 66 - .085, (606 - long - p[:, 1]) / 66) for at, long in ((-38, 92), (-14, 128), (12, 104), (31, 132), (50, 78))])
        return 40 * np.minimum(blot, np.where(y < 0, runs, 9))
    return both(lambda p: SUIT(p) - 1.5, lambda p: -2.5 - SUIT(p), ragged, lambda p: np.abs(p[:, 0]) - 94, lambda p: 492 - p[:, 1])


def cough():
    """What he spits: strings and drops, up along y."""
    r = np.random.RandomState(5)
    out = [ellipsoid((13, 16, 13), (0, 4, 0))]
    for i in range(7):
        a, far = i * 2.4, r.uniform(70, 170)
        end = A([np.cos(a) * far * .34, far, np.sin(a) * far * .34])
        out.append(tube([end * 0, end * .5 + r.uniform(-8, 8, 3), end], [8, 5, 2.6], 4))
        if i % 2:
            out.append(ellipsoid((6, 9, 6), end * 1.12))
    return union(*out, k=6)


def stump(bone):
    """Raw flesh where he comes apart, inside the cloth until then."""
    if bone == "Pelvis":
        shape = ellipsoid((50, 15, 34), (0, BELT + 8, 12))
    elif bone == "Head":
        shape = ellipsoid((17, 8, 13), (0, 694, 7))
    else:
        k = 1 if bone[-1] == "L" else -1
        shape = ellipsoid((13, 22, 13), WHO.human.joint["UArm" + bone[-1]] + WHO.arm * [k, 1, 1] * 60)
    return bump(shape, lambda p: 4 * (noise(p * .11, 12) - .5))


def coil(seed, long=5, fat=18):
    """A loop of gut."""
    r = np.random.RandomState(seed)
    a = np.cumsum(r.uniform(.7, 1.25, long * 2))
    line = [(np.cos(t) * (78 + 30 * np.sin(1.7 * i)), np.sin(t) * (44 + 18 * np.cos(2.1 * i)), 26 * np.sin(1.3 * i + seed)) for i, t in enumerate(a)]
    return bump(tube(line, [fat * r.uniform(.8, 1.12) for _ in line], 5), lambda p: 1.8 * np.sin(p[:, 0] * .17) * np.sin(p[:, 2] * .19 + 1) + 1.5 * (noise(p * .1, seed) - .5))


# ---- the parts ----

FIRM = 1.25  # his arms hang down, apart from the chest


def own(names):
    """The body's bones, but for what bursts its copies."""
    to = {b: n for n, b in LOOSE.items()} if names == "torso" else {}
    hang = {"torso": WHO.human.hang(firm=FIRM), "legs": WHO.human.hang("Pelvis", "ThighL", "ThighR", "ShinL", "ShinR", "FootL", "FootR"), "arm": WHO.human.hang("UArmL", "LArmL", "HandL", "UArmR", "LArmR", "HandR", firm=FIRM)}[names]

    def bones(p):
        one, two, share = hang(p)
        return [to.get(n, n) for n in one], [to.get(n, n) for n in two], share
    return bones


def only(bone):
    """On one bone, and not dropped for lying inside what else hangs there."""
    return lambda p: ([bone] * len(p), [bone] * len(p), np.zeros(len(p)))


def split(p):
    """Where the suit comes apart: 0 the trunk, 1 the legs, 2 the arms from the middle of the upper arm."""
    reach = np.where(np.abs(p[:, 0]) > 104, WHO.reach(p), -999)
    return np.where(p[:, 1] < BELT, np.where(reach > -58, 2, 1), np.where(reach > -58, 2, 0))


def parts():
    return [
        Part(jumpsuit(), [CLOTH] * 3, [own("torso"), own("legs"), own("arm")], voxel=3.0, keep=.165, split=split),
        Part(pockets(), CLOTH, WHO.human.hang("ThighL", "ThighR"), voxel=2.8, keep=.24),
        Part(shoes(), LEATHER, own("legs"), voxel=2.8, keep=.24),
        Part(belt(), LEATHER, "Pelvis", voxel=2.8, keep=.18),
        Part(patch(), PATCH, "UArmL", voxel=2.0, keep=.3, fine=1.8),
        *[Part(hand(s), SKIN, own("arm"), voxel=1.5, keep=.2, fine=1.3) for s in "LR"],
        Part(both(WHO.head(), lambda p: np.where(p[:, 1] < 704, 704 - .9 * np.clip(p[:, 2] - 4, 0, 28) - p[:, 1], -9)), SKIN, "Head", voxel=1.5, keep=.2, fine=2.2),
        Part(WHO.eyes(), EYE, "Head", voxel=1.2, keep=.3, fine=3.5),
        Part(hair(), HAIR, "Head", voxel=2.0, keep=.25),
        Part(soaked(), WOUND, "Soak", voxel=3.0, keep=.25, scene=False),
        Part(kit.splat(1.15, rx=-90), GORE, kit.twins("Splash"), scene=False),
        Part(kit.splat(.85, 7, rx=-90, count=15), GORE, kit.twins("Exit"), scene=False),
        Part(kit.splat(1.7, 9, rx=-90), GORE, kit.twins("Burst"), scene=False),
        Part(cough(), GORE, kit.twins("Cough"), voxel=3.6, keep=.25, scene=False),
        *[Part(stump(b), GORE, only(b), voxel=4, keep=.25, scene=False) for b in ("Pelvis", "Head", "UArmL", "UArmR")],
        Part(kit.stains(1.45), GORE, kit.twins("Puddle"), voxel=7, keep=.12, scene=False),
        *kit.lumps((0, 590, 10), .85, GORE, count=3),
        *[Part(place(coil(3 + i), at=RIG.joint[f"Gore{3 + i}"]), GUT, f"Gore{3 + i}", voxel=5, keep=.24, scene=False) for i in range(2)],
    ]


# ---- moves ----

def pose(gores=None, **body):
    w = WHO.pose(held=False, **body)
    for n, bone in LOOSE.items():
        w[n] = w[bone]
    for s, k in (("L", 1), ("R", -1)):  # the palms face each other
        (r, at), way = w["Hand" + s], w["LArm" + s][0] @ (WHO.arm * [k, 1, 1])
        w["Hand" + s] = Rotation.from_rotvec(way * k * 1.35).as_matrix() @ r, at
    kit.put_away(RIG, w, "Ribs", "Gun", *BLEEDS)
    kit.scatter(RIG, w, gores)
    return w


STAND = dict(pelvis=(0, 432, -26), hips=turn(0, 3), chest=turn(1, -3), head=turn(2, 3), foot_l=(50, 0, -14), foot_r=(-48, 0, 8), toes_l=turn(0, 16), toes_r=turn(0, -14),
             knee_l=(.15, 0, 1), knee_r=(-.15, 0, 1), hand_l=(97, 374, 16), hand_r=(-99, 370, 22), elbow_l=(.10, -.1, -1), elbow_r=(-.10, -.1, -1))


def run():
    """Flat out, the fists pumping."""
    at = lambda *a: tuple(A(a, float))
    contact = dict(foot_l=at(18, 2, 176), toes_l=turn(-10), foot_r=at(-22, 206, -286), toes_r=turn(82), knee_l=(.06, 0, 1), knee_r=(-.08, 0, 1), pelvis=at(0, 384, 0),
                   hand_r=at(-50, 500, 196), hand_l=at(112, 402, -76), elbow_r=(-.32, -1, -.1), elbow_l=(.12, .1, -1))
    passing = dict(foot_l=at(16, 0, -20), toes_l=turn(4), foot_r=at(-22, 246, -140), toes_r=turn(76), knee_l=(.06, 0, 1), knee_r=(-.1, .2, 1), pelvis=at(0, 426, 0),
                   hand_r=at(-104, 432, 84), hand_l=at(108, 420, 66), elbow_r=(-.12, -.2, -1), elbow_l=(.12, -.2, -1))
    keys = []
    for legs, yaw in ((contact, 9), (passing, 2), (kit.other_side(contact), -9), (kit.other_side(passing), -2)):
        keys.append({**legs, "hips": turn(8, -.6 * yaw), "chest": turn(14, yaw), "head": turn(3, .2 * yaw)})
    return [pose(**kit.between(keys[i], keys[(i + 1) % 4], u)) for i in range(4) for u in (0, .33, .67)]


HURT = dict(gores="bleed", pelvis=(0, 384, -92), hips=turn(-2), chest=turn(-17, 5), head=turn(-48, 8), foot_l=(56, 0, 20), foot_r=(-54, 0, 84), toes_l=turn(0, 16), toes_r=turn(0, -10),
            knee_l=(.15, 0, 1), knee_r=(-.15, 0, 1), hand_l=(140, 786, 130), hand_r=(-134, 804, 118), elbow_l=(1, -.3, .3), elbow_r=(-1, -.3, .3))
THROWN = {**HURT, "pelvis": (0, 352, -150), "hips": turn(-42), "chest": turn(-54, 4), "head": turn(-72, 6), "foot_l": (56, 6, 20), "foot_r": (-46, 160, 190), "toes_l": turn(-12, 12), "toes_r": turn(-52, -8),
          "hand_l": (190, 680, -120), "hand_r": (-184, 700, -108), "elbow_l": (1, 0, .3), "elbow_r": (-1, 0, .3)}


def fallen(pose=pose):
    """On his back, the knees up."""
    return pose(**{**Poses.human_lying(0, .3), "gores": "lie", "pelvis": (0, 30, -36), "foot_l": (62, 4, 176), "foot_r": (-74, 4, 226), "toes_l": turn(0, 14), "toes_r": turn(0, -22), "knee_l": (.2, 1, .3), "knee_r": (-.42, 1, .2),
                   "hand_l": (262, 26, -250), "hand_r": (-236, 26, -190), "elbow_l": (.6, .3, .4), "elbow_r": (-.6, .3, .4)})


def dying_hard(pose=pose, rig=RIG):
    """He bursts from the inside: the arms fly off, the legs stand a moment longer and give way."""
    out = [pose(**HURT)]
    at = lambda *a: A(a, float)
    gores = [at(70, 640, 20), at(-90, 610, -40), at(10, 720, -120), at(56, 580, 60), at(-60, 540, 40)]
    w = pose(**{**HURT, "gores": gores, "pelvis": (0, 392, -70), "hips": turn(-6), "foot_l": (96, 0, 10), "foot_r": (-88, 0, 40)})
    kit.tear(rig, w, [("UArmL", at(80, 60, 20), turn(0, 0, -20)), ("UArmR", at(-80, 90, 10), turn(0, 0, 26))])
    kit.put_away(rig, w, *LOOSE, "Head")
    out.append(w)
    gores = [at(150, 470, 110), at(-190, 420, 60), at(30, 560, -190), at(86, 470, 90), at(-76, 420, 80)]
    w = pose(**{**HURT, "gores": gores, "pelvis": (0, 286, -100), "hips": turn(12), "foot_l": (84, 0, 10), "foot_r": (-76, 0, 40)})
    kit.tear(rig, w, [("UArmL", at(210, 0, 50), turn(40, 60, -80)), ("UArmR", at(-220, 60, 20), turn(-30, -50, 90))])
    kit.put_away(rig, w, *LOOSE, "Head")
    out.append(w)
    return out + [remains(pose, rig)]


def remains(pose=pose, rig=RIG):
    """The legs, folded where he stood, an arm on each side, and the rest between them."""
    at = lambda *a: A(a, float)
    w = pose(gores="lie", pelvis=(0, 36, -70), hips=turn(-68, 8), foot_l=(196, 40, 40), foot_r=(-176, 6, 92), toes_l=turn(0, 78, -40), toes_r=turn(-10, -58), knee_l=(.5, .16, 1), knee_r=(-.8, .75, .5),
             hand_l=(200, 30, 0), hand_r=(-200, 30, 0))
    for s, k in (("L", 1), ("R", -1)):
        kit.drop(rig, w, "UArm" + s, turn(0, 24 * k, k * 52), at(k * 170, 34, -60 if k > 0 else -120))
        for n in ("LArm" + s, "Hand" + s):
            kit.carry(rig, w, n)
    kit.put_away(rig, w, *LOOSE, "Head")
    for i, spot in enumerate(((96, 26, 40), (-104, 24, 6), (10, 34, 72), (46, 66, 8), (-40, 44, 66))):
        w[f"Gore{i}"] = (turn(0, 70 * i if i < 3 else 40 * i - 100) @ turn(90), at(*spot))
    return w


def bled(poses, hard=False):
    """What the shot tears open: the soaked cloth, the blood out of his back and his mouth, and, when he
    bursts, the cloud where his trunk was."""
    last = len(poses) - 1
    rise = lambda u: np.sin(np.pi * min(u * 1.2 + .15, 1)) ** .7
    mouth = A([0, 730.0, 70]) - RIG.joint["Head"]
    for i, w in enumerate(poses):
        t = i / last
        if i and kit.there(w["Breast"]):
            w["Soak"] = (w["Breast"][0], w["Breast"][1] - w["Breast"][0] @ RIG.joint["Breast"])
        r, at = w["Chest"]
        if 0 < t < .62 and kit.there(w["Breast"]):
            u = t / .62
            kit.swell(w, "Exit", "Exit2", at + r @ A([-8, 98, -42 - 40 * u]) + [0, -120 * u * u, 0], r @ A([0, .1, -1]), rise(u))
        if .06 < t < .7 and kit.there(w["Head"]):
            u = (t - .06) / .64
            r, at = w["Head"]
            kit.swell(w, "Cough", "Cough2", at + r @ mouth + [0, 50 * u - 90 * u * u, 0], r @ A([0, .1, 1]) + [0, .6, 0], rise(u))
        if hard and .22 < t < .97:
            u = (t - .22) / .75
            r, at = w["Pelvis"]
            kit.swell(w, "Burst", "Burst2", at + [0, 226 - 210 * u * u, 30 + 30 * u], A([0, .15, 1]), rise(u))
    return poses


def soft(keys):
    return bled(kit.play(RIG, pose(**STAND), keys, 4))


def others(mesh):
    """The crew's other deaths, and the body that each leaves."""
    ways = falls.Body(RIG, mesh, WHO.body, pose, loose=BLEEDS, on=LOOSE).ways(HURT, soft) + [falls.turned_over(RIG, soft, [pose(**HURT), pose(**THROWN), fallen()])]
    burst = falls.scattered(RIG, sequences()[3][1], TORN)
    return {1: ways, 2: falls.last_of(ways), 3: burst, 4: falls.last_of(burst)}


def sequences():
    still = pose(**STAND)
    down = soft([pose(**HURT), pose(**THROWN), fallen()])
    hard = bled(kit.play(RIG, still, dying_hard(), 3), hard=True)
    return {0: ("running", run()), 1: ("dying", down), 2: ("dead", [down[-1]] * 4), 3: ("dying (hard)", hard), 4: ("dead (hard)", [hard[-1]] * 2), 5: ("standing", [still]), 7: ("exploding", 3)}


# ---- surfaces ----

def hollows(p, n):
    """Darker in the depth of the folds and on what faces down, as the sprite shades it."""
    deep = creases(p) if len(p) else 0
    beside = np.clip(armhole(p), 0, 1) if len(p) else 0  # in the shade of the arm
    return (1 - .55 * smooth(.5, -3.5, deep)) * (1 - .30 * smooth(-.1, -.8, n[:, 1])) * (1 - .6 * beside)


def weave(p, n, ao, edge):
    """Strong cotton, paler where it is rubbed and where the folds stand up."""
    thread = np.sin((p[:, 1] + p[:, 0]) * 2.1) * np.sin((p[:, 1] - p[:, 0] + p[:, 2]) * 2.1)
    v = .74 + .16 * (noise(p * [.02, .012, .02], 1) - .5) + .012 * thread + .03 * (noise(p * .4, 3) - .5)
    stitch = np.exp(-((seams(p) + 1.2) / .5) ** 2) * (np.sin(p[:, 1] * 1.3 + p[:, 0]) > 0)
    return (v + .6 * np.clip(edge - .45, 0, 1) + .05 * stitch) * (.05 + .95 * smooth(.12, .98, ao) ** 2.1) * hollows(p, n)


def bearded(p, n, ao, edge):
    """The painted skin, with a moustache and a short beard round the mouth."""
    v = WHO.skin(p, n, ao, edge)
    x, y = np.abs(p[:, 0]), p[:, 1] - WHO.eye[1] - WHO.lips
    over = np.exp(-((y - 6.2 + .012 * x * x) / 3.4) ** 2) * smooth(21, 16, x)
    round_ = np.exp(-((np.hypot(x * .92, y + 6) - 19) / 4.6) ** 2) * (y < 5)
    chin = smooth(-9, -14, y) * smooth(-40, -30, y) * smooth(20, 13, x)
    full = np.clip(np.maximum(np.maximum(over, round_), chin), 0, 1) * (p[:, 2] > 40) * (p[:, 1] > 690)
    return v * (1 - full * (.62 + .5 * (noise(p * [1.5, .45, 1.5], 8) - .5)))


def emblem(p, n, ao, edge):
    """A pale ring and a disc on black."""
    middle, along = WHO.human.joint["UArmL"] + WHO.arm * 58, WHO.arm
    q = p - middle
    a, b = q @ along, q @ np.cross(along, unit_out())
    r = np.hypot(a, b)
    ring = smooth(1.2, .2, np.abs(r - 10.5) - 2) * (a < 4.5)
    disc = smooth(6.2, 5.0, np.hypot(a + 1.5, b))
    rim = smooth(17.5, 18.5, np.maximum(np.maximum(np.abs(a) - 1.5, np.abs(b) + .5), .72 * (np.abs(a) + np.abs(b)) - 3))
    return (.05 + .55 * np.clip(ring + disc, 0, 1) + .22 * rim + .05 * (noise(p * .5, 4) - .5)) * (.3 + .7 * ao)


def opened(p, n, ao, edge):
    """Soaked cloth, darker around the hole."""
    front = p[:, 2] > 15
    hole = np.hypot(p[:, 0] - np.where(front, 6, -8), p[:, 1] - np.where(front, 606, 612)) / np.where(front, 24, 17)
    return (.42 + .4 * (noise(p * .09, 2) - .5)) * (.18 + .82 * smooth(.7, 1.5, hole + .5 * (noise(p * .12, 5) - .5)))


def muted(ramp, less=.2, dim=.92):
    """The uniforms' colours are pure in the original's palette; as cloth they are a little greyer."""
    c = A(ramp, float)
    grey = (c @ A([.30, .55, .15]))[:, None]
    return [tuple(q) for q in (grey + (c - grey) * (1 - less)) * dim]


UNIFORMS = [muted(ramps[0]) for ramps in map(Collection(12, MARATHON).ramps, range(5))]
SKIN_TONES = [[(12, 6, 4), (46, 23, 14), (90, 48, 29), (130, 74, 46), (168, 104, 70), (206, 146, 108)]] * 5
HAIRS = [[(6, 4, 3), (26, 16, 12), (48, 30, 22), (84, 56, 42)]] * 5

MATERIALS = [
    Material(UNIFORMS, weave, gloss=.12, relief=.2, grain=.05),
    Material(3, kit.level(leather, .02, .62), gloss=.42, relief=.4, grain=.22),
    Material(SKIN_TONES, bearded, glow=kit.HUMAN, gloss=.25, relief=.15, grain=.05),
    Material(HAIRS, lambda p, n, ao, edge: (.22 + .5 * (noise(p * [.7, .2, .22], 6) - .3)) * (.4 + .6 * ao), gloss=.24, grain=.3),
    Material(3, WHO.iris, glow=kit.HUMAN, gloss=.95, relief=0),
    Material(UNIFORMS, emblem, gloss=.14, relief=.3, grain=.05),
    Material([kit.BLOOD["red"]] * 4 + [kit.BLOOD["yellow"]], kit.level(kit.wet, .1, .9), gloss=.72, relief=.4),
    Material(4, kit.level(kit.wet, .30, .92), gloss=.6, relief=.4),
    Material(5, opened, gloss=.72, relief=.4),
]

if __name__ == "__main__":
    Creature("crew1", "The first game's crew", 12, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="Its blood splash (6) stays a sprite.", detail=1.0, size=1024).main()
