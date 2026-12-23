"""The Pfhor enforcer, modelled after its sprites (Shapes collection 14)."""
import numpy as np

import kit
from kit import A, Biped, Burst, Creature, Material, carry, chain, loft_y, scatter, sides, tear
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

SKIN, CLOAK, GOWN, EYE, GUN, TRIM, MARK, GORE, FLASH = range(9)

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

HULL = loft_y([(8, 180, 106, -8), (60, 184, 108, -8), (150, 170, 100, -8), (320, 160, 95, -8), (560, 156, 92, -8), (690, 152, 88, -10), (770, 120, 76, -10)], power=2.3)


def folds(p):
    """The cloth hangs in soft pleats, deeper towards the hem."""
    turnaround = np.arctan2(p[:, 0], -p[:, 2] - 8)
    deep = 1.5 + 5.5 * np.clip((640 - p[:, 1]) / 600, 0, 1)
    return deep * np.sin(turnaround * 9 + 1.6 * np.sin(p[:, 1] * .012)) + 2.5 * np.sin(p[:, 1] * .035 + np.abs(p[:, 0]) * .05)


def cloak():
    """One half: hollow, open in front and below."""
    outer = bump(HULL, folds)
    inner = lambda p: outer(p) + 13
    front = lambda p: np.maximum(np.abs(p[:, 0]) - 104 - .05 * (700 - p[:, 1]), -(p[:, 2] - 4))
    half = lambda p: -p[:, 0] - 4
    below = lambda p: p[:, 1] - 18 - 7 * np.sin(p[:, 0] * .06)
    return cut(both(outer, half), inner, front, below, k=3)


def cloak_bones(p):
    return ["Chest"] * len(p), ["CloakL"] * len(p), kit.smooth(-690, -420, -p[:, 1])


def mark():
    """The red sign on the cloak's back."""
    skin = bump(HULL, lambda p: folds(p) + 3)
    legs = [place(box((9, 34, 90), r=3), at=(x, 604, -100), rz=z) for x, z in ((-56, 28), (-34, -24), (-12, 20), (12, -20), (34, 24), (56, -28))]
    return both(skin, union(*legs, place(box((78, 8, 90), r=3), at=(0, 624, -100))), lambda p: p[:, 2] + 40)


def gown():
    hull = loft_y([(6, 122, 78, 0), (60, 118, 74, 0), (240, 100, 64, 0), (480, 86, 58, 0), (600, 88, 60, 0), (700, 84, 58, 0)])
    pleats = lambda p: 5 * np.clip((560 - p[:, 1]) / 500, 0, 1) * np.sin(np.arctan2(p[:, 0], p[:, 2]) * 13)
    return bump(hull, pleats)


def collar():
    """The cowl: a dome behind the neck and a wavy brim over the shoulders."""
    def brim(p):
        around = np.arctan2(p[:, 0], p[:, 2])
        r = np.hypot(p[:, 0] / 1.32, p[:, 2] + 8)
        y = p[:, 1] - 722 - 5 * np.cos(around * 5) + np.clip(r - 92, 0, 60) * .35
        return np.maximum(np.abs(y) - 11, r - 136) * .7
    dome = ellipsoid((118, 92, 88), (0, 742, -14))
    open_ = union(ellipsoid((60, 90, 70), (0, 806, 40)), cone((0, 800, 20), (0, 700, 130), 46, 30), k=20)
    rim = place(torus(56, 9, axis=1), at=(0, 794, 8), rx=24)
    body = cut(both(dome, lambda p: 704 - p[:, 1]), open_, k=6)
    return union(body, both(brim, lambda p: 690 - p[:, 1]), cut(rim, box((44, 60, 60), (0, 794, 80)), k=4), k=12)


def chest():
    ribs = loft_y([(540, 62, 44, 4), (620, 80, 54, 4), (700, 92, 56, 0), (760, 50, 44, 4)])
    bands = [both(lambda p, y=y: np.abs(p[:, 1] - y + np.abs(p[:, 0]) * .8) - 4, lambda p: -(ribs(p) + 6)) for y in (590, 625, 660, 695)]
    return union(cut(ribs, *bands, k=3), cone((0, 730, 0), (0, 830, 20), 30, 26), k=10)


def head():
    skull = union(ellipsoid((31, 58, 36), (0, 888, 24)), ellipsoid((25, 34, 30), (0, 846, 40)), ellipsoid((21, 40, 26), (0, 932, 4)), k=14)
    jaws = [chain([(x, 836, 54), (x * 1.1, 812, 72), (x * .3, 798, 74)], [9, 7, 3], 5) for x in (-17, 17)]
    sockets = [ellipsoid((14, 17, 10), (0, 912, 56)), *[ellipsoid((9, 9, 8), at) for at in SMALL_EYES]]
    plume = chain([(0, 950, -2), (0, 984, -16), (0, 1012, -44), (0, 1026, -74)], [13, 8, 6, 9], 7)
    horns = [chain([(x, 930, -8), (x * 1.5, 948, -30)], [8, 2], 4) for x in (-18, 18)]
    neck = cone((0, 760, -4), (0, 850, 22), 27, 20)
    return union(cut(union(skull, *jaws, neck, k=8), *sockets, k=4), plume, *horns, k=7)


SMALL_EYES = [(-24, 878, 46), (24, 878, 46), (-20, 850, 58), (20, 850, 58)]


def eyes():
    return union(ellipsoid((13, 17, 12), (0, 912, 54)), *[ellipsoid((8.5, 8.5, 8), at) for at in SMALL_EYES])


def arm():
    return union(cone(S, E, 25, 17), ellipsoid((21, 40, 21), S + ARM * 46), cone(E, W, 18, 13), ellipsoid((21, 38, 21), E + ARM * 40), k=9)


ELBOW = kit.fold("UArmL", "LArmL", ARM, E @ ARM - 20, E @ ARM + 20)


def hand():
    across = unit(np.cross(ARM, [0, 0, 1]))
    grip = W + ARM * BODY.fist
    fingers = []
    for z in (-19, 0, 19):
        ring = [grip + ARM * (20 * np.cos(t)) + across * (20 * np.sin(t)) + [0, 0, z] for t in (2.2, 1.1, 0, -1.2, -2.2)]
        fingers.append(chain(ring, [9, 9, 8, 7, 4], 3))
    return union(ellipsoid((16, 16, 25), W + ARM * 14 + across * 10), cone(W - ARM * 8, W + ARM * 10, 13, 14), *fingers, k=4)


def leg():
    foot = union(ellipsoid((22, 20, 26), F), chain([F, F + [2, -22, 50], F + [2, -30, 84]], [19, 14, 6], 6), k=6)
    return union(cone(H, K, 30, 20), cone(K, F, 21, 13), ellipsoid((22, 56, 25), K + [0, -58, -10]), foot, k=12)


def leg_bones(p):
    below = p[:, 1] < F[1] + 24
    first = np.where(below, "ShinL", "ThighL").tolist()
    second = np.where(below, "FootL", "ShinL").tolist()
    return first, second, np.where(below, kit.smooth(-F[1] - 24, -F[1], -p[:, 1]), kit.smooth(-K[1] - 26, -K[1] + 26, -p[:, 1]))


def gun_body():
    g = GUN_AT
    tube = place(box((24, 236, 30), r=13), at=g + [0, 112, 0])
    flutes = [cone(g + [x, 40, z], g + [x, 350, z], 9, 9) for x, z in ((-22, 14), (22, 14), (-22, -14), (22, -14))]
    grip = union(ellipsoid((20, 40, 34), g + [0, 6, -36]), ellipsoid((18, 34, 28), g + [0, 96, -34]), k=14)
    rings = [torus(29, 6, g + [0, y, 0], axis=1) for y in (180, 236, 292)]
    return cut(union(tube, *flutes, grip, *rings, k=7), cone(g + [0, 310, 0], g + [0, 380, 0], 15, 16), k=2)


def gun_trim():
    g = GUN_AT
    rail = place(box((10, 232, 9), r=4), at=g + [0, 110, 33])
    studs = [ellipsoid((13, 9, 9), g + [0, y, 40]) for y in range(-90, 330, 52)]
    return union(rail, *studs, k=3)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(cloak(), CLOAK, cloak_bones, voxel=5.4, keep=.2),
        Part(mark(), MARK, lambda p: (["Chest"] * len(p), np.where(p[:, 0] > 0, "CloakL", "CloakR").tolist(), kit.smooth(-690, -420, -p[:, 1])),
             voxel=3.4, keep=.2),
        Part(gown(), GOWN, "Gown", voxel=5.4, keep=.26),
        Part(collar(), SKIN, "Chest", voxel=4.4, keep=.24),
        Part(chest(), SKIN, "Chest", voxel=5, keep=.26),
        Part(head(), SKIN, "Head", voxel=3.4, keep=.2),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.3),
        *two(arm(), SKIN, ELBOW, voxel=4.4, keep=.28),
        *two(hand(), SKIN, "Hand", voxel=3.4, keep=.2),
        *two(leg(), SKIN, leg_bones, voxel=5, keep=.24),
        Part(gun_body(), GUN, "Gun", voxel=4, keep=.4),
        Part(gun_trim(), TRIM, "Gun", voxel=3.4, keep=.2),
        *MUZZLE.parts(FLASH, 130, 17, voxel=3, keep=.25),
        *kit.gore((0, 640, -10), 1.4, GORE, spread=1.1),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), gown=(turn(), (0, 0, 0)), cloak_l=(turn(), (0, 0, 0)), cloak_r=(turn(), (0, 0, 0)), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 470, 0), "foot_l": (44, 0, 0), "foot_r": (-44, 0, 0), **body})
    for name, (r, move) in (("Gown", gown), ("CloakL", cloak_l), ("CloakR", cloak_r)):
        carry(RIG, w, name, turned=r, move=move)
    MUZZLE.place(RIG, w, flash, 12)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


HOLD = dict(prop=(20, 590, 128), prop_way=(.96, -.21, .16), prop_side=(0, 1, .15), grip_l=112, grip_r=-72,
            elbow_l=(.6, -1, -.2), elbow_r=(-.5, -1, -.4))
AIM = dict(prop=(-26, 692, 112), prop_way=(.02, 0, 1), prop_side=(0, 1, 0), grip_l=84, grip_r=-10,
           elbow_l=(.9, -.8, 0), elbow_r=(-1, -.7, -.1))


def glide():
    """It floats along; only the cloth moves."""
    frames = []
    for sway in (0, 1, 0, -1):
        wave = turn(2.5 + 1.5 * abs(sway), 0, 1.8 * sway)
        frames.append(pose(**{**HOLD, "pelvis": (0, 474 + 4 * abs(sway), 0), "chest": turn(2, 1.5 * sway), "gown": (turn(2, 0, 1.4 * sway), (0, 0, 0)),
                              "cloak_l": (wave, (0, 0, 0)), "cloak_r": (wave, (0, 0, 0))}))
    return frames


def fire():
    raised = {**HOLD, "prop": (-10, 676, 122), "prop_way": (.97, .02, .2)}
    kick = {**AIM, "prop": (-26, 700, 98), "chest": turn(-4), "flash": 1.0}
    return [pose(**raised), pose(**AIM), pose(**kick)]


REEL = dict(gores="bleed", hips=turn(-8, 0, 4), chest=turn(-22, -14), head=turn(-34, -10), pelvis=(0, 460, -30), foot_l=(60, 40, 60), foot_r=(-50, 0, -20),
            prop=(110, 560, 110), prop_way=(.7, -.6, .3), prop_side=(0, .7, .6), grip_l=60, hand_r=(-210, 640, 90),
            elbow_l=(.7, -1, -.2), elbow_r=(-.6, -1, -.3),
            cloak_l=(turn(16, 0, 14), (0, 0, 0)), cloak_r=(turn(16, 0, -14), (0, 0, 0)), gown=(turn(-6), (0, 0, 0)))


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
                "cloak_l": (turn(34, 0, 38), (0, 0, 0)), "cloak_r": (turn(24, 0, -34), (0, 0, 0)), "prop": (150, 520, 90), "prop_way": (.4, .8, .3)}),
        pose(**{**REEL, "pelvis": (0, 270, -90), "hips": turn(-40, 0, 6), "chest": turn(-52, -16), "foot_l": (90, 0, 150), "foot_r": (-70, 0, 110),
                "cloak_l": (turn(40, 0, 48), (0, 0, 0)), "cloak_r": (turn(36, 0, -44), (0, 0, 0)), "prop": (210, 420, 40), "prop_way": (.2, .9, -.3),
                "hand_r": (-240, 330, 60)}),
        lying(0, 1.2),
    ]


def dying_hard():
    out = [pose(**REEL)]
    for t, y, lean in ((.2, 455, -14), (.4, 440, -16), (.65, 330, -34), (.85, 150, -60)):
        gores, apart = kit.burst(t)
        # The gown and the cloak are blown off backwards.
        u = min(1, 1.5 * t)
        rags = {"gown": (turn(86 * u), (0, 560 * np.cos(np.radians(86 * u)) + 60 * u - y - 90, -60 * u)),
                "cloak_l": (turn(70 * u, 0, 30 * u), (60 * u, 690 * np.cos(np.radians(70 * u)) + 40 * u - y - 220, -60 * u)),
                "cloak_r": (turn(70 * u, 0, -30 * u), (-60 * u, 690 * np.cos(np.radians(70 * u)) + 40 * u - y - 220, -60 * u))}
        out.append(pose(**{**REEL, "pelvis": (0, y, -40), "hips": turn(lean), "chest": turn(lean - 8), "foot_l": (70, 0, 60), "foot_r": (-70, 0, 20),
                           "prop": (230 + 60 * t, 620 - 600 * t * t, 60), "prop_way": (.8, .4 - .5 * t, .3), "grip_l": None, "hand_l": (230, 560 - 420 * t, 50),
                           "hand_r": (-240, 600 - 460 * t, 40), "gores": gores, "apart": apart, **rags}))
    out.append(remains())
    return out


def remains(yaw=0.0):
    w = lying(yaw, 1.6)
    kit.strew(RIG, w, yaw)
    return w


def sequences():
    return {0: ("stationary", [pose(**HOLD)]), 1: ("moving", glide()), 2: ("firing", fire()), 3: ("dying (soft)", dying_soft()),
            4: ("dead (soft)", [lying(0, 1.2), lying(180, .9)]), 6: ("dying (hard)", dying_hard()), 7: ("dead (hard)", [remains(), remains(160)])}


def glitter(p, n, ao, edge):
    """The gown shimmers in flecks, lighter towards the hem."""
    flecks = noise(p * [.10, .035, .10], 11)
    low = np.clip((520 - p[:, 1]) / 520, 0, 1)
    return (.20 + .22 * low + 1.5 * np.clip(flecks - .50, 0, 1) * (.5 + .8 * low)) * (.25 + .75 * ao)


MATERIALS = [
    Material(0, kit.lacquer, gloss=lambda v: .3 + .4 * v),
    Material(1, kit.level(kit.cloth, 0, .58), gloss=.08),
    Material(1, glitter, glow=lambda v: .12 * v, gloss=.35),
    Material(4, kit.eye, glow=.8, gloss=.9),
    Material(3, kit.level(kit.metal, .05, .95), gloss=.5),
    Material(2, kit.level(kit.metal, .3, 1), gloss=.5),
    Material(4, kit.level(kit.cloth, .2, 1), glow=.2, gloss=.1),
    Material(2, kit.wet, gloss=.6),
    Material(6, kit.level(kit.bright, 0, .85), glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("enforcer", "The Pfhor enforcer", 14, RIG, parts, sequences(), MATERIALS, stays="The blood splash (5) stays a sprite.", detail=1.15).main()
