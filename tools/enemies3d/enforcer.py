"""The Pfhor enforcer, modelled after its sprites (Shapes collection 14)."""
import numpy as np

import falls
import kit
from kit import A, Biped, Burst, Creature, Material, carry, chain, loft_y, scatter, sides, tear
from rig import Part, Skeleton, aim, noise, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

SKIN, CLOAK, GOWN, EYE, GUN, TRIM, MARK, GORE, FLASH, PATCH = range(10)

# ---- bones ----

ARM = unit([.36, -.92, .12])
GUN_AT = A([480.0, 400, 0])
MUZZLE = Burst("Flash", 9, GUN_AT + [0, 340, 0], forward=-.2)
BODY = Biped(pelvis=(0, 470, 0), chest=(0, 560, 0), head=(0, 800, 14), hip=(42, 452, 0), thigh=205, shin=205,
             shoulder=(104, 690, -6), upper=138, fore=132, fist=32, arm=ARM, prop=("Gun", GUN_AT),
             more=MUZZLE.bones("Gun") | {"Gown": ("Pelvis", (0, 560, 0)), "CloakL": ("Chest", (110, 690, -30)),
                                         "CloakR": ("Chest", (-110, 690, -30))}
             | kit.gore_bones((0, 640, -10)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]


# ---- shapes, for the creature's left; the right is mirrored ----

HULL = loft_y([(8, 164, 108, -10), (60, 170, 112, -10), (210, 164, 102, -10), (270, 148, 88, -10), (560, 143, 84, -10), (690, 143, 82, -10), (770, 110, 70, -12)], power=2.3)


def folds(p):
    """The cloth hangs in soft folds: chevrons that sag down the back, and lines
    that sweep from the shoulders to the front, straighter towards the hem."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    back = kit.smooth(-20, -80, z)
    drift = 5 * (noise(p * [.007, .005, 0], 4) - .5)
    sag = np.sin(.040 * (y - .85 * np.hypot(x, 30)) + drift) * np.clip(1.9 * noise(p * [.012, .009, 0], 7) - .25, 0, 1)
    sweep = np.sin(z * .10 + .034 * (1 - .75 * kit.smooth(560, 300, y)) * y)
    return (4.5 * back * sag + 4 * (1 - back) * sweep) * (.8 + .5 * kit.smooth(400, 100, y))


def cloak():
    """One half: hollow, open in front and below. Above, the front edges meet
    under the collar like a drawn curtain."""
    outer = bump(HULL, folds)
    inner = lambda p: outer(p) + 17
    front = lambda p: np.maximum(np.abs(p[:, 0]) - 118 * np.clip((712 - p[:, 1]) / 190, 0, 1) ** .6, -(p[:, 2] - 2)) * .7
    half = lambda p: -p[:, 0] - 4
    below = lambda p: p[:, 1] - 18 - 7 * np.sin(p[:, 0] * .06)
    return cut(both(outer, half), inner, front, below, lambda p: 716 - p[:, 1], k=3)


def cloak_bones(p):
    return ["Chest"] * len(p), ["CloakL"] * len(p), kit.smooth(-690, -420, -p[:, 1])


def mark_bones(p):
    return ["Chest"] * len(p), np.where(p[:, 0] > 0, "CloakL", "CloakR").tolist(), kit.smooth(-690, -420, -p[:, 1])


BACK = lambda p: p[:, 2] + 40


def onto(high):
    """A thin layer that lies on the cloak."""
    return lambda p: np.maximum(bump(HULL, lambda q: folds(q) + high)(p), -9 - bump(HULL, folds)(p))


def patch():
    """The grey blot under the sign, with a drop beside it."""
    ragged = lambda p: (np.hypot(p[:, 0], (p[:, 1] - 540) * .95) - 80 - 7 * np.sin(np.arctan2(p[:, 1] - 540, p[:, 0]) * 7) - 4 * np.sin(p[:, 0] * .13)) * .7
    drop = lambda p: np.hypot(p[:, 0] + 84, p[:, 1] - 452) - 13
    return both(onto(4), lambda p: np.minimum(ragged(p), drop(p)), lambda p: -sign_shape(p), BACK)


# The sign, traced from the sprite's back view (sequence 1, view 4): outlines in
# pixels from its middle, x to the right as seen from behind, y down.
SIGN = [
    [(-12, -5), (-9, -5), (-8.4, -3), (-6.4, -4), (-5, -5), (-2, -5), (-1.4, -6), (-1, -4.6), (-2, -3), (-3, -1), (-4, 1.6), (-5, 5), (-14, 5), (-12, 2.6), (-10.7, 0), (-12, -1.2), (-12.6, -3)],
    [(0, -5), (2, -4.8), (3.4, -3), (5, -3), (5.1, 2), (5, 6), (4, 6), (3.8, 3), (3, 2), (2, 0), (1, -2)],
    [(5, -5), (6, -5), (6.6, -4), (9, -4), (9.6, -3), (12, -3), (12, -1.5), (11, -1), (10.8, .8), (10, 1.2), (9.2, 2), (8.8, 4), (8, 5), (6, 5), (7, 3), (7.2, 1), (8, .4), (7.3, -1.2), (6, -2), (5, -3.8)],
    [(12, 0), (13, 0), (14, 3), (14, 5), (9.3, 5), (10, 3.2), (11, 2), (12, 1.8)],
]
PIXEL = 8.0
SIGN_AT = 546.0


def outline(points):
    """The distance to a flat shape on the back, given by its corners."""
    points = A(points) * [-PIXEL, -PIXEL] + [0, SIGN_AT]

    def f(p):
        q = p[:, :2]
        near, inside = np.full(len(q), 1e9), np.zeros(len(q), bool)
        for a, b in zip(points, np.roll(points, -1, 0)):
            d = b - a
            t = np.clip((q - a) @ d / (d @ d), 0, 1)
            near = np.minimum(near, np.linalg.norm(q - a - t[:, None] * d, axis=1))
            if a[1] != b[1]:
                inside ^= ((a[1] > q[:, 1]) != (b[1] > q[:, 1])) & (q[:, 0] < a[0] + (q[:, 1] - a[1]) * d[0] / d[1])
        return np.where(inside, -near, near)
    return f


SHAPES = [outline(points) for points in SIGN]


def sign_shape(p):
    return np.min([f(p) for f in SHAPES], axis=0)


def mark():
    return both(onto(7), lambda p: sign_shape(p) - 1, BACK)


def gown():
    hull = loft_y([(4, 90, 82, 18), (60, 88, 80, 15), (240, 78, 72, 8), (420, 73, 69, 3), (560, 74, 64, 0), (700, 76, 58, 0)])
    pleats = lambda p: 5 * np.clip((560 - p[:, 1]) / 500, 0, 1) * np.sin(np.arctan2(p[:, 0], p[:, 2]) * 11)
    return bump(hull, pleats)


def collar():
    """The cowl: a dome behind the neck, open in front, over two round shoulder
    pads that sag towards each other, each with a smaller one below."""
    dome = ellipsoid((92, 94, 66), (0, 742, -26))
    pads = [ellipsoid((60, 33, 82), (k * 112, 728, -12)) for k in (1, -1)]
    yoke = [chain([(-116, 734, z * .55), (-56, 722, z), (0, 712, z * 1.05), (56, 722, z), (116, 734, z * .55)], [24, 21, 19, 21, 24], 20) for z in (66, -86)]
    low = [ellipsoid((44, 19, 72), (k * 112, 688, -12)) for k in (1, -1)]
    hollow = union(ellipsoid((66, 78, 66), (0, 806, 30)), ellipsoid((44, 40, 40), (0, 748, 52)), k=14)
    rim = place(torus(64, 8, axis=1), at=(0, 786, 0), rx=42)
    body = cut(union(dome, *pads, *yoke, k=20), hollow, k=6)
    under = lambda p: 676 - p[:, 1]
    return both(union(body, both(rim, lambda p: p[:, 2] - 40), *low, k=6), under)


def chest():
    ribs = loft_y([(540, 62, 44, 4), (620, 80, 54, 4), (700, 92, 56, 0), (760, 50, 44, 4)])
    bands = [both(lambda p, y=y: np.abs(p[:, 1] - y + np.abs(p[:, 0]) * .8) - 4, lambda p: -(ribs(p) + 6)) for y in (590, 625, 660, 695)]
    return union(cut(ribs, *bands, k=3), cone((0, 730, 0), (0, 830, 20), 30, 26), k=10)


def plate():
    """The pointed plate on the belly, split down the middle."""
    wings = [chain([(k * 50, 524, 44), (k * 31, 496, 58), (k * 8, 456, 70)], [15, 20, 9], 10) for k in (1, -1)]
    return cut(union(*wings, k=6), box((2.5, 60, 30), (0, 500, 84)), k=3)


def head():
    skull = union(ellipsoid((30, 52, 41), (0, 876, 20)), ellipsoid((27, 38, 34), (0, 836, 28)), k=16)
    brow = chain([(-20, 872, 48), (0, 868, 60), (20, 872, 48)], [6, 8, 6], 6)
    # A mouth with lips, and a chin below it.
    upper = chain([(-19, 804, 34), (-10, 811, 50), (0, 809, 56), (10, 811, 50), (19, 804, 34)], [5, 8, 8.5, 8, 5], 5)
    lower = chain([(-17, 795, 34), (-9, 788, 48), (0, 786, 53), (9, 788, 48), (17, 795, 34)], [5, 7, 8, 7, 5], 5)
    jaw = union(ellipsoid((23, 24, 28), (0, 800, 24)), ellipsoid((14, 11, 12), (0, 772, 38)), k=12)
    gap = chain([(-19, 799, 40), (0, 798, 56), (19, 799, 40)], [2.2, 4.2, 2.2], 3)
    sockets = [ellipsoid((17, 21, 10), (0, 897, 60)), *[ellipsoid((9.5, 9.5, 9.5), at) for at in SMALL_EYES]]
    feeler = chain([(0, 912, 10), (0, 944, -4), (0, 972, -28), (0, 1000, -62), (0, 1016, -92), (0, 1018, -112)], [11, 6.5, 5, 4.5, 4, 4], 6)
    horns = [chain([(x, 902, z), (x * 1.3, 920, z - 6), (x * 1.4, 933, z - 8)], [8, 5, 2], 4) for x in (-19, 19) for z in (20, -8)]
    neck = cone((0, 745, -4), (0, 830, 14), 27, 21)
    face = union(union(skull, brow, jaw, neck, k=10), upper, lower, k=4)
    return union(cut(face, gap, *sockets, k=3), feeler, *horns, k=6)


# Three on each side of the face: two below the big one's sides, one by the mouth.
SMALL_EYES = [(k * x, y, z) for k in (1, -1) for x, y, z in ((26, 859, 46), (31, 853, 15), (23, 829, 50))]


def eyes():
    return union(ellipsoid((15, 19, 13), (0, 897, 57)), *[ellipsoid((8.5, 8.5, 8.5), at) for at in SMALL_EYES])


def arm():
    return union(cone(S, E, 25, 17), ellipsoid((21, 40, 21), S + ARM * 46), cone(E, W, 18, 13), ellipsoid((21, 38, 21), E + ARM * 40), k=9)


ELBOW = kit.fold("UArmL", "LArmL", ARM, E @ ARM - 20, E @ ARM + 20)


def hand(round_, tips):
    """Three fingers and a thumb around something of that radius; tips is how far
    round the fingers reach, up to 0 for all the way."""
    across = unit(np.cross(ARM, [0, 0, 1]))
    grip = W + ARM * BODY.fist
    at = lambda t, z: grip + ARM * (round_ * np.cos(t)) + across * (round_ * np.sin(t)) + [0, 0, z]
    fingers = [chain([at(t, z) for t in np.linspace(2.6, tips, 5)], [10, 10, 9, 8, 6], 4) for z in (-21, 0, 21)]
    thumb = chain([at(t, 6) for t in (-2.7, -2.1, -1.5)], [10, 9, 6], 4)
    return union(ellipsoid((18, 15, 29), W + ARM * 4), cone(W - ARM * 10, W + ARM * 4, 13, 15), *fingers, thumb, k=5)


def leg():
    foot = union(ellipsoid((22, 20, 26), F), chain([F, F + [2, -22, 50], F + [2, -30, 84]], [19, 14, 6], 6), k=6)
    return union(cone(H, K, 30, 20), cone(K, F, 21, 13), ellipsoid((22, 56, 25), K + [0, -58, -10]), foot, k=12)


def leg_bones(p):
    below = p[:, 1] < F[1] + 24
    first = np.where(below, "ShinL", "ThighL").tolist()
    second = np.where(below, "FootL", "ShinL").tolist()
    return first, second, np.where(below, kit.smooth(-F[1] - 24, -F[1], -p[:, 1]), kit.smooth(-K[1] - 26, -K[1] + 26, -p[:, 1]))


GRIP = A([0, -6, -56], float)  # the middle of the pistol grip, from the gun's middle


def gun_body():
    """A fluted club, thicker towards the mouth, with a grip and a trigger, and a
    round drum magazine in front of them."""
    g = GUN_AT
    flutes = lambda p: 1.7 * np.sin(np.arctan2(p[:, 0] - g[0], p[:, 2] - g[2]) * 6) + 1.6 * np.sin(p[:, 1] * .09 + p[:, 0] * .05)
    club = bump(loft_y([(-122, 21, 23), (-60, 24, 26), (100, 25, 28), (230, 30, 33), (320, 35, 36), (346, 33, 34)], power=2.6), flutes_at(flutes, g))
    club = place(club, at=g)
    c = g + [0, 72, -56]
    # Ribs around its rim, a raised boss on both faces.
    rim = lambda p: 1.8 * np.cos(np.arctan2(p[:, 0] - c[0], p[:, 2] - c[2]) * 14)
    disc = lambda p: np.maximum(np.hypot(p[:, 0] - c[0], p[:, 2] - c[2]) - 43, np.abs(p[:, 1] - c[1]) - 21)
    boss = lambda p: np.maximum(np.hypot(p[:, 0] - c[0], p[:, 2] - c[2]) - 20, np.abs(p[:, 1] - c[1]) - 26)
    drum = union(bump(disc, rim), boss, k=4)
    grip = cone(g + GRIP + [0, 7, 34], g + GRIP + [0, -8, -36], 15, 13)
    trigger = cone(g + [0, 22, -24], g + [0, 26, -46], 5, 4)
    return cut(union(union(club, grip, k=8), drum, trigger, k=3), cone(g + [0, 300, 0], g + [0, 390, 0], 13, 16), k=3)


def flutes_at(f, g):
    return lambda p: f(p + A(g, np.float32))


def gun_trim():
    """A yellow rail on top of the rear half, studs before it, and a rail below the
    front half. Apart, because simplifying them together loses the small ones."""
    g = GUN_AT
    return [place(box((9, 134, 8), r=3), at=g + [0, 20, 33]), place(box((9, 92, 8), r=3), at=g + [0, 226, -41]),
            *[ellipsoid((8, 12, 9), g + [0, y, 40]) for y in range(174, 330, 38)]]


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(cloak(), CLOAK, cloak_bones, voxel=5.4, keep=.2, scene=False),
        Part(patch(), PATCH, mark_bones, voxel=3.6, keep=.3),
        Part(mark(), MARK, mark_bones, voxel=2.8, keep=.35),
        Part(plate(), SKIN, "Chest", voxel=3.6, keep=.25),
        Part(gown(), GOWN, "Gown", voxel=5.4, keep=.26, scene=False),
        Part(collar(), SKIN, "Chest", voxel=4.4, keep=.24),
        Part(chest(), SKIN, "Chest", voxel=5, keep=.26),
        Part(head(), SKIN, "Head", voxel=3.4, keep=.2),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.3),
        *two(arm(), SKIN, ELBOW, voxel=4.4, keep=.28),
        two(hand(36, 1.3), SKIN, "Hand", voxel=3.4, keep=.2)[0],
        two(hand(24, .2), SKIN, "Hand", voxel=3.4, keep=.2)[1],
        *two(leg(), SKIN, leg_bones, voxel=5, keep=.24),
        Part(gun_body(), GUN, "Gun", voxel=4, keep=.4),
        *[Part(shape, TRIM, "Gun", voxel=3.4, keep=.3) for shape in gun_trim()],
        *MUZZLE.parts(FLASH, 30, 18, voxel=3.4, keep=.3),
        *kit.gore((0, 640, -10), 1.4, GORE, spread=1.1),
    ]


# ---- poses ----

def pull(w, elbow):
    """The right hand closes around the pistol grip, a finger at the trigger."""
    turned, at = w["Gun"]
    forward, up = turned @ [0, 1, 0], turned @ [0, 0, 1]
    shoulder = w["UArmR"][1]
    wrist = at + turned @ GRIP - forward * BODY.fist
    bend, end = RIG.bend(shoulder, wrist, BODY.upper, BODY.fore, elbow)
    hang = ARM * [-1, 1, 1]
    w["UArmR"] = (aim(hang, [-1, 0, 0], bend - shoulder, elbow), shoulder)
    w["LArmR"] = (aim(hang, [-1, 0, 0], end - bend, elbow), bend)
    w["HandR"] = (aim(hang, [0, 0, 1], forward, up), end)


def pose(flash=0.0, gores=None, apart=(), gown=(turn(), (0, 0, 0)), cloak_l=(turn(), (0, 0, 0)), cloak_r=(turn(), (0, 0, 0)), trigger=False, **body):
    if trigger:
        body["hand_r"] = body["prop"]  # until pull() below
    w = BODY.pose(RIG, **{"pelvis": (0, 470, 0), "foot_l": (40, 0, -34), "foot_r": (-40, 0, -34), **body})
    if trigger:
        pull(w, body["elbow_r"])
    for name, (r, move) in (("Gown", gown), ("CloakL", cloak_l), ("CloakR", cloak_r)):
        carry(RIG, w, name, turned=r, move=move)
    MUZZLE.place(RIG, w, flash, 8)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


HOLD = dict(prop=(20, 590, 128), prop_way=(.97, -.21, .10), prop_side=(0, 1, .15), grip_l=146, trigger=True,
            hold_l=((-.15, .9, .5), (0, 0, 1)), elbow_l=(-.5, -1, -.3), elbow_r=(-.6, -.7, -.6))
AIM = dict(prop=(-26, 692, 112), prop_way=(.02, 0, 1), prop_side=(0, 1, 0), grip_l=116, trigger=True,
           hold_l=((-.25, 1, .1), (-1, 0, 0)), elbow_l=(.1, -1, 0), elbow_r=(-.6, -1, -.3))


def glide():
    """It floats along; only the cloth moves."""
    frames = []
    for sway in (0, 1, 0, -1):
        wave = turn(2.5 + 1.5 * abs(sway), 0, 1.8 * sway)
        frames.append(pose(**{**HOLD, "pelvis": (0, 474 + 4 * abs(sway), 0), "chest": turn(2, 1.5 * sway), "gown": (turn(2, 0, 1.4 * sway), (0, 0, 0)),
                              "cloak_l": (wave, (0, 0, 0)), "cloak_r": (wave, (0, 0, 0))}))
    return frames


STILL = (turn(4), (0, 0, 0))  # the cloak hangs straight while the chest leans back


def fire():
    raised = {**HOLD, "prop": (-10, 676, 122), "prop_way": (.97, .02, .2)}
    kick = {**AIM, "prop": (-26, 700, 98), "chest": turn(-4), "cloak_l": STILL, "cloak_r": STILL, "flash": 1.0}
    return [pose(**raised), pose(**AIM), pose(**kick)]


REEL = dict(gores="bleed", hips=turn(-8, 0, 4), chest=turn(-22, -14), head=turn(-34, -10), pelvis=(0, 460, -30), foot_l=(60, 40, 60), foot_r=(-50, 0, -20),
            prop=(110, 560, 110), prop_way=(.7, -.6, .3), prop_side=(0, .7, .6), grip_l=60, trigger=False, hand_r=(-210, 640, 90),
            elbow_l=(.7, -1, -.2), elbow_r=(-.6, -1, -.3),
            cloak_l=(turn(20, 0, 5), (0, 0, 0)), cloak_r=(turn(20, 0, -5), (0, 0, 0)), gown=(turn(-6), (0, 0, 0)))


def lying(yaw=0.0, spread=1.0):
    q = turn(yaw=yaw)
    t = lambda x, y, z: q @ A([x, y, z], float)
    flat = q @ turn(-88)
    # On its back the cloak spreads out to both sides, the gown sinks in.
    return pose(gores="lie", pelvis=t(0, 58, 60), hips=flat, chest=q @ turn(-93), head=q @ turn(-70, 34), foot_l=t(70, 20, 440), foot_r=t(-60, 20, 430),
                toes_l=q @ turn(-60, 20), toes_r=q @ turn(-60, -20), knee_l=t(.3, 1, 0), knee_r=t(-.3, 1, 0),
                prop=t(250, 34, -160), prop_way=t(.75, .02, .6), prop_side=(0, 1, 0), hand_l=t(230, 34, -60), hand_r=t(-260, 30, -90),
                elbow_l=t(.4, .4, .4), elbow_r=t(-.4, .4, .4), gown=(turn(4), (0, 0, -8)),
                cloak_l=(turn(-6, 0, 24 * spread), (0, 0, 20)), cloak_r=(turn(-6, 0, -20 * spread), (0, 0, 20)))


def dying_soft():
    return [
        pose(**REEL),
        pose(**{**REEL, "pelvis": (0, 390, -60), "hips": turn(-16, 0, 6), "chest": turn(-30, -20), "foot_r": (-70, 0, 40),
                "cloak_l": (turn(34, 0, 9), (0, 0, 0)), "cloak_r": (turn(30, 0, -9), (0, 0, 0)), "prop": (150, 520, 90), "prop_way": (.4, .8, .3)}),
        pose(**{**REEL, "pelvis": (0, 270, -90), "hips": turn(-40, 0, 6), "chest": turn(-52, -16), "foot_l": (90, 0, 150), "foot_r": (-70, 0, 110),
                "cloak_l": (turn(52, 0, 12), (0, 0, 0)), "cloak_r": (turn(48, 0, -12), (0, 0, 0)), "prop": (210, 420, 40), "prop_way": (.2, .9, -.3),
                "hand_r": (-240, 330, 60)}),
        lying(0, 1.2),
    ]


def dying_hard():
    out = [pose(**REEL)]
    for t, y, lean in ((.2, 455, -14), (.4, 440, -16), (.65, 330, -34), (.85, 215, -60)):
        gores, apart = kit.burst(t)
        w = pose(**{**REEL, "pelvis": (0, y, -40), "hips": turn(lean), "chest": turn(lean - 8), "foot_l": (70, 0, 60), "foot_r": (-70, 0, 20),
                    "prop": (230 + 60 * t, 620 - 600 * t * t, 60), "prop_way": (.8, .4 - .5 * t, .3), "grip_l": None, "hand_l": (230, 560 - 420 * t, 50),
                    "hand_r": (-240, 600 - 460 * t, 40), "gores": gores, "apart": apart})
        out.append(blown(w) if t > .3 else w)
    out.append(remains())
    return out


def blown(w):
    """Nothing is left of the clothes and the trunk; the limbs stay."""
    return w | {name: kit.AWAY for name in ("Chest", "CloakL", "CloakR", "Gown", "Gun")}


def remains(yaw=0.0):
    w = lying(yaw, 1.6)
    kit.strew(RIG, w, yaw)
    return blown(w)


def soft(keys):
    return kit.play(RIG, pose(**HOLD), keys, 4)


def others(mesh):
    body = falls.Body(RIG, mesh, BODY, pose, props=["Gun"])
    ways = body.ways(REEL, soft, cloak_l=(turn(-4, 0, 6), (0, 0, 0)), cloak_r=(turn(-4, 0, -6), (0, 0, 0)), gown=(turn(), (0, 0, 0))) + [falls.turned_over(RIG, soft, dying_soft())]
    burst = falls.scattered(RIG, sequences()[6][1])
    return {3: ways, 4: falls.last_of(ways), 6: burst, 7: falls.last_of(burst)}


def sequences():
    return {0: ("stationary", [pose(**HOLD)]), 1: ("moving", glide()), 2: ("firing", fire()), 3: ("dying (soft)", kit.play(RIG, pose(**HOLD), dying_soft(), 4)),
            4: ("dead (soft)", [lying(0, 1.2)] * 2), 6: ("dying (hard)", kit.play(RIG, pose(**HOLD), dying_hard(), 4, gush=(.12, .9))), 7: ("dead (hard)", [remains()] * 2)}


def glitter(p, n, ao, edge):
    """The gown shimmers in upright flecks, bright in the middle of the hem and
    lost in the shadow of the cloak above."""
    flecks = noise(p * [.12, .050, .12], 11) + .45 * (noise(p * [.22, .10, .22], 5) - .5)
    low = kit.smooth(520, 180, p[:, 1])
    middle = 1 - .5 * kit.smooth(25, 85, np.abs(p[:, 0]))
    return (.05 + .30 * low + 2.9 * np.clip(flecks - .47, 0, 1) * low) * middle * (.35 + .65 * ao)


def drape(p, n, ao, edge):
    """Heavy cloth: light on its folds, black inside."""
    out = n[:, 0] * p[:, 0] / 150 ** 2 + n[:, 2] * (p[:, 2] + 10) / 90 ** 2
    inside = kit.smooth(0, -.002, out)
    weave = .07 * (noise(p * [.25, .08, .25], 3) - .5) + .16 * (noise(p * .012, 1) - .5)
    return (.36 + .034 * folds(p) + weave) * (.25 + .75 * ao) * (1 - .97 * inside)


def blot(p, n, ao, edge):
    return .20 + .12 * kit.smooth(60, 10, np.hypot(p[:, 0], p[:, 1] - 520)) + .06 * (noise(p * .08, 2) - .5)


def sign(p, n, ao, edge):
    """Red, darker in the lower left."""
    q = np.stack([p[:, 0] / -PIXEL + 9, (SIGN_AT - p[:, 1]) / PIXEL - 2.5], 1)
    return .72 - .42 * np.exp(-(q[:, 0] / 3.5) ** 2 - (q[:, 1] / 3.5) ** 2) + .12 * (noise(p * .05, 6) - .5)


MATERIALS = [
    Material(0, kit.lacquer, gloss=lambda v: .3 + .4 * v),
    Material(1, drape, gloss=.08, relief=.5),
    Material(1, glitter, glow=lambda v: .12 * v, gloss=.35),
    Material(4, kit.eye, glow=.8, gloss=.9),
    Material(3, kit.level(kit.metal, .05, .95), gloss=.5),
    Material(2, kit.level(kit.metal, .3, 1), gloss=.5),
    Material(4, sign, glow=.2, gloss=.1),
    Material(2, kit.wet, gloss=.6),
    Material(6, kit.level(kit.bright, 0, .62), glow=.6, gloss=.1),
    Material(5, blot, gloss=.05, relief=.3),
]

if __name__ == "__main__":
    Creature("enforcer", "The Pfhor enforcer", 14, RIG, parts, sequences(), MATERIALS, others=others, stays="The blood splash (5) stays a sprite.", detail=1.15,
             flash=(MUZZLE, (1.5, 1.0, .2), 340)).main()
