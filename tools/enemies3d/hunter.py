"""The Pfhor hunter, modelled after its sprites (Shapes collection 5)."""
import numpy as np

import falls
import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, noise, scatter, sides, smooth, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, torus, union

ARMOUR, JOINT, SHIELD, SPOT, LENS, GLOVE, GORE, FLASH = range(8)

# ---- bones ----

ARM = unit([.25, -.96, .08])
GUN_AT = A([-104, 880, 34.0])
MUZZLE = Burst("Flash", 24, GUN_AT, fold=(0, 0, 1), forward=-.8)
BODY = Biped(pelvis=(0, 560, 0), chest=(0, 650, -6), head=(0, 850, 14), hip=(62, 530, 0), thigh=235, shin=235,
             shoulder=(146, 796, -20), upper=150, fore=140, fist=36, arm=ARM,
             more=MUZZLE.bones("Chest") | kit.gore_bones((0, 730, -20)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 30, -K[1] + 30)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 590, 670)


def bands(f, levels, axis=(0, 1, 0), swell=3.5, seam=7.0):
    """Makes a shape look put together from bands: each swells, with a seam between."""
    way, levels = A(axis, np.float32), A(sorted(levels), np.float32)

    def swollen(p):
        along = p @ way
        off = np.min(np.abs(along[:, None] - levels), axis=1)
        return swell * smooth(0, 26, off) - seam * np.exp(-(off / 4.5) ** 2)
    return bump(f, swollen)


# ---- shapes, for the creature's left; the right is mirrored ----

def thigh():
    return union(cone(H + [0, 6, 0], H + [6, -100, 6], 55, 53), cone(H + [6, -100, 6], K + [0, 30, 4], 52, 37), k=14)


def knee():
    return ellipsoid((37, 40, 36), K + [0, 8, -8])


def shin():
    """A guard that rises to a point over the knee, open behind it."""
    guard = union(cone(K + [0, 2, 6], K + [0, -100, 2], 45, 43), cone(K + [0, -100, 2], F + [0, 48, 0], 42, 30), k=20)
    peak = chain([K + [0, -40, 22], K + [0, 30, 32], K + [0, 78, 38]], [32, 24, 4], 12)
    back = ellipsoid((30, 40, 34), K + [0, 14, -44])
    return cut(union(guard, peak, k=10), back, k=5)


def boot():
    ankle = bands(cone(F + [0, 40, -2], F + [0, -26, -4], 37, 46), [F[1] + 40, F[1] + 8])
    foot = union(cone(F + [0, -30, -8], F + [2, -44, 48], 42, 36), cone(F + [2, -44, 48], F + [4, -52, 80], 36, 25), k=14)
    return cut(union(ankle, foot, k=6), box((90, 40, 200), (F[0], -40, F[2]), r=2), k=3)


def shoulder_plates():
    """Two lames under a cap that slopes down from the neck."""
    cap = union(ellipsoid((62, 54, 68), S + [2, 4, 0]), cone(S + ARM * 14, S + ARM * 74, 62, 57), k=14)
    return bands(cut(cap, lambda p: 84 - (p - A(S, np.float32)) @ A(ARM, np.float32), k=5), [S @ ARM + d for d in (12, 50)], ARM)


def upper_arm():
    return cone(S + ARM * 70, S + ARM * 116, 43, 45)


def elbow():
    return ellipsoid((35, 36, 36), E)


def forearm():
    return cut(union(cone(E + ARM * 34, W, 39, 25), ellipsoid((40, 46, 42), E + ARM * 58), k=12), ellipsoid((60, 18, 60), E + ARM * 2), k=4)


def fist():
    c = W + ARM * 32
    knuckles = [cone(c + [-12, -12, z], c + [15, -15, z], 10, 9) for z in (-20, -6, 8, 21)]
    return union(ellipsoid((21, 27, 29), c), *knuckles, cone(W - ARM * 6, W + ARM * 14, 22, 20), k=6)


OUT = unit(np.cross(ARM, [0, 0, 1])) * -1  # away from the body
OUT = OUT if OUT[0] > 0 else -OUT
MIDDLE = E + ARM * 92 + OUT * 64


def leaf(half, wide, thick, middle, bow=300.0):
    """A pointed, bowed blade along the forearm."""
    def f(p):
        q = p - A(middle, np.float32)
        u, v, w = q @ ARM, q[:, 2], q @ OUT
        edge = np.abs(v) - wide * np.clip(1 - np.abs(u / half) ** 1.7, -.3, 1)
        flat = np.abs(w + v * v / bow + u * u / 2100) - thick * np.clip(1.15 - (v / wide) ** 2, .25, 1) * np.clip(1.3 - np.abs(u / half), .3, 1)
        return np.maximum(edge * .75, flat * .8)
    return f


BLADE = leaf(272, 84, 12, MIDDLE)
SPOTS = [(24, 25), (82, 23), (134, 20), (178, 16), (214, 11)]


def shield():
    """Bolted to the forearm, longer below the hand than above the elbow."""
    stud = [cone(E + ARM * d, MIDDLE + ARM * (d - 92), 14, 12) for d in (60, 112)]
    at = lambda p: p - A(MIDDLE, np.float32)
    ribs = lambda p: -2.2 * np.exp(-((((at(p) @ A(ARM, np.float32)) + .55 * np.abs(at(p)[:, 2]) + 210) % 46 - 23) / 6) ** 2) * (np.abs(at(p) @ A(ARM, np.float32) + 120) < 85)
    wells = [place(ellipsoid((60, r + 5, r + 5)), at=MIDDLE + ARM * u) for u, r in SPOTS]
    dip = lambda p: -4.0 * np.exp(-np.minimum.reduce([np.abs(w(p)) for w in wells]) / 4)
    return union(bump(BLADE, lambda p: ribs(p) + dip(p)), *stud, k=4)


def spots():
    face = lambda p: -((p - A(MIDDLE, np.float32)) @ A(OUT, np.float32) + 34)
    return union(*[both(lambda p: BLADE(p) - 1.5, ellipsoid((60, r, r), MIDDLE + ARM * u), face) for u, r in SPOTS])


def ribcage():
    ribs = loft_y([(676, 92, 60, -8), (700, 106, 74, -10), (750, 118, 84, -16), (805, 116, 84, -22), (850, 84, 70, -24), (888, 46, 46, -10)], power=2.4)
    slope = [cone((k * 36, 868, -20), (k * 126, 816, -22), 38, 46) for k in (1, -1)]
    split = lambda p: -5.0 * np.exp(-(p[:, 0] / 5) ** 2) * (p[:, 1] > 742) * (p[:, 2] > 0)
    return bump(bands(union(ribs, *slope, k=18), (702, 746, 800)), split)


def core():
    """Raw red flesh between the plates of the waist."""
    return loft_y([(545, 78, 50, 0), (590, 80, 50, 0), (640, 84, 52, -2), (700, 88, 58, -8)])


def belly():
    """Two plates in front and two behind, with the flesh showing at the sides."""
    hull = loft_y([(560, 88, 66, 2), (600, 90, 70, 2), (646, 94, 82, 2), (690, 96, 72, -4)], power=2.1)
    hug = lambda half, low, high, front: both(hull, box((half, (high - low) / 2, 60), (0, (high + low) / 2, front * 66), r=10))
    return union(hug(66, 616, 682, 1), hug(62, 578, 610, 1), hug(66, 572, 684, -1), k=1)


def groin():
    """A wedge that points down between the thighs."""
    return loft_y([(424, 7, 16, 18), (470, 27, 36, 16), (530, 56, 54, 8), (582, 84, 60, 2)], power=2.4)


def tail():
    """The rounded flap that hangs behind."""
    return place(loft_y([(356, 22, 6), (376, 48, 9), (420, 66, 11), (500, 70, 13), (590, 56, 14)]), at=(0, 0, -66))


# The slits of the visor make a Y: from the temples to the nose and down to the chin.
VISOR = [([(k * 60, 905, 60), (k * 36, 892, 92), (0, 868, 112)], [7, 7, 6]) for k in (1, -1)] + [([(0, 870, 112), (0, 838, 116), (0, 800, 110)], [5, 4.5, 4])]


def helm():
    crown = ellipsoid((53, 58, 64), (0, 904, 40))
    face = loft_y([(796, 5, 8, 98), (826, 25, 26, 84), (866, 44, 44, 64), (906, 51, 52, 48)])
    brow = chain([(-50, 916, 62), (-28, 904, 94), (0, 884, 110), (28, 904, 94), (50, 916, 62)], [7, 9, 9, 9, 7], 6)
    horns = [chain([(x, y, 22), (x + (tx - x) * .55, y + (ty - y) * .5, 12), (tx, ty, 6)], [9, 6.5, 5], 4)
             for k in (1, -1) for x, y, tx, ty in ((k * 18, 948, k * 42, 1002), (k * 42, 930, k * 84, 984))]
    knobs = [ellipsoid((7.5, 7.5, 7.5), (k * x, y, 6)) for k in (1, -1) for x, y in ((42, 1002), (84, 984))]
    head = cut(union(crown, face, brow, k=10), *[chain(*v, 4) for v in VISOR], k=3)
    return union(head, *horns, *knobs, cone((0, 800, -6), (0, 880, 16), 42, 42), k=5)


def visor():
    """The black behind the slits."""
    return union(*[chain([A(q) - [0, 0, 11] for q in points], [9, 9, 8][:len(points)], 4) for points, _ in VISOR])


def cannon():
    """The mouth of the gun on the right shoulder."""
    tube = both(cyl(43, -60, 36, GUN_AT[:2], r=8))
    return union(cut(tube, cyl(33, 16, 80, GUN_AT[:2], r=2), k=2), torus(38, 8, GUN_AT + [0, 0, 2]), k=6)


def mantle():
    """The gun's housing: a smooth hump over the shoulder blades that comes down
    from both shoulders and narrows towards the left of the waist."""
    feed = chain([GUN_AT + [0, 0, -72], GUN_AT + [8, -14, -92], (-52, 822, -96), (0, 762, -88), (44, 704, -76), (60, 668, -58)], [40, 46, 44, 38, 30, 18], 30)
    yoke = chain([(-96, 842, -62), (-30, 852, -76), (44, 838, -70), (98, 806, -56)], [40, 40, 34, 20], 26)
    middle = ellipsoid((74, 66, 34), (2, 794, -84))
    folds = lambda p: 2.4 * np.sin((p[:, 0] - p[:, 1]) * 2 * np.pi / 110)
    return bump(union(feed, yoke, middle, k=34), folds)


def lens():
    """Rows of green lights."""
    dots = [(x * 11 + (y % 2) * 5.5, y * 9.5) for y in range(-2, 3) for x in range(-2, 3)]
    return union(*[ellipsoid((4.4, 4.4, 4.4), GUN_AT + [x, y, -13]) for x, y in dots if np.hypot(x, y) < 26])


def socket():
    return cyl(35, 6, 19, GUN_AT[:2], r=2)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(thigh(), ARMOUR, "Thigh", voxel=5, keep=.24),
        *two(knee(), JOINT, "Shin", voxel=5, keep=.4),
        *two(shin(), ARMOUR, "Shin", voxel=4.6, keep=.22),
        *two(boot(), ARMOUR, "Foot", voxel=4.6, keep=.24),
        *two(shoulder_plates(), ARMOUR, "UArm", voxel=3.4, keep=.2),
        *two(upper_arm(), ARMOUR, "UArm", voxel=5, keep=.26),
        *two(elbow(), JOINT, "LArm", voxel=5, keep=.4),
        *two(forearm(), ARMOUR, "LArm", voxel=5, keep=.24),
        *two(fist(), GLOVE, "Hand", voxel=4, keep=.18),
        *two(shield(), SHIELD, "LArm", voxel=4, keep=.2),
        *two(spots(), SPOT, "LArm", voxel=3.6, keep=.2),
        Part(ribcage(), ARMOUR, TRUNK, voxel=4.8, keep=.24),
        Part(core(), JOINT, TRUNK, voxel=5.5, keep=.24),
        Part(belly(), ARMOUR, TRUNK, voxel=4.4, keep=.22),
        Part(groin(), ARMOUR, "Pelvis", voxel=5, keep=.24),
        Part(tail(), SHIELD, "Pelvis", voxel=4.6, keep=.24),
        Part(helm(), ARMOUR, "Head", voxel=3.4, keep=.2),
        Part(visor(), GLOVE, "Head", voxel=4, keep=.2),
        Part(cannon(), ARMOUR, "Chest", voxel=3.4, keep=.35),
        Part(mantle(), ARMOUR, "Chest", voxel=5, keep=.24),
        Part(socket(), GLOVE, "Chest", voxel=4, keep=.1),
        Part(lens(), LENS, "Chest", voxel=2, keep=.3),
        *MUZZLE.parts(FLASH, 40, 8, voxel=3, keep=.3),
        *kit.gore((0, 730, -20), 1.25, GORE, spread=1.2),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 540, 0), **body})
    MUZZLE.place(RIG, w, flash, 8)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


STAND = dict(pelvis=(0, 540, -6), chest=turn(7), head=turn(6), foot_l=(182, 0, 4), foot_r=(-182, 0, -20), toes_l=turn(0, 34), toes_r=turn(0, -34),
             knee_l=(.45, 0, 1), knee_r=(-.45, 0, 1), hand_l=(212, 488, 50), hand_r=(-212, 488, 50),
             elbow_l=(1, 0, -.6), elbow_r=(-1, 0, -.6))


def leaps():
    """The legs of its run: long strides, the body low between them."""
    legs = kit.stride(1.06, 1.3)
    contact = dict(foot_l=(46, 24, 205), toes_l=turn(-22), foot_r=(-46, 150, -300), toes_r=turn(66),
                   knee_l=(.15, 0, 1), knee_r=(-.15, 0, 1), pelvis=(0, 520, 0))
    return [kit.other_side(contact), legs[3], contact, legs[1]]


def run():
    frames = []
    # Each arm swings against the leg of its side.
    for legs, swing in zip(leaps(), (-1, -.15, 1, .15)):
        lean = 14
        frames.append(pose(**{**legs, "hips": turn(8, -8 * swing), "chest": turn(lean, 14 * swing), "head": turn(4),
                              "hand_l": (186, 510 + 40 * abs(swing), 90 - 170 * swing), "hand_r": (-186, 510 + 40 * abs(swing), 90 + 170 * swing),
                              "elbow_l": (.45, -.3, -1), "elbow_r": (-.45, -.3, -1)}))
    return frames


def fire(flash):
    return pose(**{**STAND, "chest": turn(2 - 6 * flash, 4 * flash), "flash": flash})


HIT = dict(pelvis=(0, 530, -24), hips=turn(-4, 6), chest=turn(-14, 10), head=turn(-20), foot_l=(60, 0, 40), foot_r=(-70, 30, -80), toes_r=turn(36),
           hand_l=(226, 600, 130), hand_r=(-226, 600, 120), elbow_l=(1, -.2, -.6), elbow_r=(-1, -.2, -.6))
REEL = dict(gores="bleed", pelvis=(0, 500, -50), hips=turn(-12), chest=turn(-28, -10), head=turn(-40), foot_l=(60, 120, 100), toes_l=turn(-24), foot_r=(-50, 0, -30),
            hand_l=(300, 720, 40), hand_r=(-300, 700, 60), elbow_l=(.6, -.7, -.4), elbow_r=(-.6, -.7, -.4))


def lying(yaw=0.0, knees=1.0, arms=0):
    legs = kit.lying(yaw, knees, arms, 1.1, 84)
    q = turn(yaw=yaw)
    for name in ("prop", "prop_way", "grip_r"):
        del legs[name]
    return pose(**{**legs, "hand_r": q @ A([-330, 40, -140.0])})


def dying_soft():
    return [
        pose(**REEL),
        pose(gores="bleed", pelvis=(0, 290, -110), hips=turn(-34), chest=turn(-44, -8), head=turn(-20, 12), foot_l=(110, 0, 100), foot_r=(-90, 0, 70),
             hand_l=(300, 330, -120), hand_r=(-310, 300, -60), elbow_l=(.5, -.8, -.3), elbow_r=(-.5, -.8, -.3)),
        lying(0, 1.1, 0),
    ]


def dying_hard():
    out = [pose(**REEL)]
    for t, y, lean in ((.25, 470, -26), (.5, 340, -46), (.75, 190, -66)):
        gores, apart = kit.burst(t, 1.12)
        out.append(pose(**{**REEL, "pelvis": (0, y, -70), "hips": turn(lean), "chest": turn(lean - 14), "foot_l": (100, 0, 40),
                           "foot_r": (-100, 0, -20), "toes_l": turn(), "gores": gores, "apart": apart}))
    out.append(remains())
    return out


def remains(yaw=0.0):
    w = lying(yaw, .3)
    kit.strew(RIG, w, yaw, 1.2)
    return w


def soft(keys):
    return kit.play(RIG, pose(**STAND), keys, 4)


def others(mesh):
    ways = falls.Body(RIG, mesh, BODY, pose).ways(REEL, soft) + [falls.turned_over(RIG, soft, dying_soft())]
    burst = falls.scattered(RIG, sequences()[3][1])
    return {9: ways, 10: falls.last_of(ways), 3: burst, 6: falls.last_of(burst)}


def sequences():
    return {0: ("running", run()), 1: ("standing", [pose(**STAND)]), 2: ("firing", [fire(0), fire(0.0), fire(1.0)]),
            3: ("dying (hard)", kit.play(RIG, pose(**STAND), dying_hard(), 4)), 6: ("dead (hard)", [remains()] * 2), 7: ("being hit", [pose(**HIT)]),
            9: ("dying (soft)", kit.play(RIG, pose(**STAND), dying_soft(), 5)), 10: ("dead (soft)", [lying(0, 1.1, 0)] * 2)}


def polished(p, n, ao, edge):
    """Burnished plate, black in the seams."""
    v = .58 + .22 * (noise(p * .016, 1) - .5) + .10 * (noise(p * .07, 2) - .5) + .18 * np.clip(n[:, 1], -.6, 1)
    return (v + .5 * np.clip(edge - .45, 0, 1)) * (.02 + .98 * ao ** 2.2)


def leafy(p, n, ao, edge):
    """Rough and veined; the flap behind has dark chevrons."""
    flap = (np.abs(p[:, 0]) < 80) * (p[:, 2] < -40) * (p[:, 1] < 600)
    folds = smooth(.45, .95, np.sin((p[:, 1] + .8 * np.abs(p[:, 0])) * 2 * np.pi / 66))
    # The shields: black inside, darker towards the hand.
    blade = np.abs(p[:, 0]) > 150
    inside = smooth(.0, .5, -(n[:, 0] * np.sign(p[:, 0])))
    low = smooth(E[1] - 10, E[1] - 150, p[:, 1])
    return kit.plate(p, n, ao, edge) * (1 - .75 * flap * folds) * (1 - blade * np.maximum(.8 * inside, .5 * low))


MATERIALS = [
    Material(2, polished, gloss=lambda v: .45 + .40 * v, relief=.2),
    Material(1, kit.level(kit.flesh, 0, .52), gloss=.3),
    Material(3, kit.level(leafy, 0, .72), gloss=.45, relief=.5),
    Material(1, kit.level(kit.eye, .05, .34), gloss=.5, relief=0),
    Material(4, kit.level(kit.crystal, .2, 1), glow=.6, gloss=.9),
    Material(2, kit.level(kit.plate, 0, .12), gloss=.3),
    Material(3, kit.level(kit.wet, .2, 1), gloss=.6),
    Material(3, kit.bright, glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("hunter", "The Pfhor hunter", 5, RIG, parts, sequences(), MATERIALS, others=others,
             stays="The bolt (5), its explosion (4) and the sparks (8) stay sprites.", detail=1.25,
             flash=(MUZZLE, (1.0, 2.6, .1), 330)).main()
