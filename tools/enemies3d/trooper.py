"""The Pfhor trooper, modelled after its sprites (Shapes collection 8)."""
import numpy as np

import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, scatter, sides, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

SKIN, ARMOUR, EYE, GUN, VISOR, GEM, GORE, FLASH, DARK = range(9)

# ---- bones ----

ARM = unit([.42, -.9, .06])
GUN_AT = A([430.0, 400, 0])
MUZZLE = Burst("Flash", 9, GUN_AT + [0, 250, 0], forward=-.2)
BODY = Biped(pelvis=(0, 450, -20), chest=(0, 520, -25), head=(0, 740, 0), hip=(48, 432, -20), thigh=192, shin=200,
             shoulder=(112, 672, -20), upper=138, fore=128, fist=36, arm=ARM, prop=("Gun", GUN_AT),
             more=MUZZLE.bones("Gun") | kit.gore_bones((0, 640, -40)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 28, -K[1] + 28)
ELBOW = fold("UArmL", "LArmL", ARM, E @ ARM - 20, E @ ARM + 20)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 455, 510)


# ---- shapes, for the creature's left; the right is mirrored ----

def leg():
    thigh = union(cone(H + [0, 10, 0], H + [2, -90, 6], 36, 31), cone(H + [2, -90, 6], K + [0, 14, 4], 30, 19), k=14)
    knee = ellipsoid((22, 26, 24), K + [0, 4, 8])
    # Horns curl back from the knee.
    spur = chain([K + [8, 2, -12], K + [18, -18, -44], K + [16, -62, -58]], [10, 7, 2], 5)
    toe = chain([K + [0, 10, 22], K + [2, 14, 44], K + [4, 2, 62]], [10, 7, 2], 5)
    return union(thigh, knee, spur, toe, cone(K, F + [0, 20, 0], 17, 13), k=9)


def greave():
    shell = union(cone(K + [0, -26, 0], F + [0, 34, 0], 29, 21), ellipsoid((29, 60, 31), K + [1, -70, -8]), k=10)
    rings = [lambda p, y=y: np.abs(p[:, 1] - y) - 2.2 for y in np.linspace(K[1] - 60, F[1] + 48, 5)]
    shallow = [both(r, lambda p: -(shell(p) + 4)) for r in rings]
    return cut(both(shell, box((60, 74, 60), (K[0], K[1] - 98, K[2]), r=8)), *shallow, k=3)


def thigh_plate():
    return cut(ellipsoid((24, 66, 30), H + [20, -64, -2]), ellipsoid((29, 90, 38), H + [1, -60, 0]), k=4)


def foot():
    toes = [chain([F + [0, -8, 4], F + [x * .6, -20, 40], F + [x, -29, 74], F + [x * 1.05, -34, 92]], [16, 12, 9, 3], 5)
            for x in (-28, 0, 30)]
    return union(ellipsoid((17, 17, 21), F), *toes, chain([F, F + [0, -27, -36]], [14, 6], 5), k=8)


def arm():
    return union(cone(S, E, 24, 17), ellipsoid((21, 42, 22), S + ARM * 50 + [0, 0, 3]), cone(E, W, 17, 13), k=9)


def gauntlet():
    shell = cone(E - ARM * 4, W - ARM * 6, 28, 23)
    grooves = [lambda p, d=d: np.abs((p - A(E, np.float32)) @ A(ARM, np.float32) - d) - 2 for d in (30, 60, 90)]
    return cut(both(shell, lambda p: np.abs((p - A(E + ARM * 58, np.float32)) @ A(ARM, np.float32)) - 60),
               *[both(g, lambda p: -(shell(p) + 3.5)) for g in grooves], k=2)


def hand():
    across = unit(np.cross(ARM, [0, 0, 1]))
    grip = W + ARM * BODY.fist
    fingers = []
    for z in (-24, -8, 8, 24):
        ring = [grip + ARM * (19 * np.cos(t)) + across * (19 * np.sin(t)) + [0, 0, z] for t in (2.2, 1.1, 0, -1.2, -2.2)]
        fingers.append(chain(ring, [9, 9, 8, 7.5, 6], 3))
    thumb = chain([W + ARM * 12 + [0, 0, 22], grip - ARM * 8 - across * 24 + [0, 0, 22], grip + ARM * 18 - across * 22 + [0, 0, 12]], [11, 9, 7], 4)
    return union(ellipsoid((17, 17, 28), W + ARM * 18 + across * 10), cone(W - ARM * 8, W + ARM * 12, 13, 14), *fingers, thumb, k=4)


HULL = union(loft_y([(446, 90, 70, -38), (480, 104, 92, -44), (560, 112, 112, -52), (640, 116, 112, -52), (700, 112, 103, -44),
                     (760, 96, 92, -30), (815, 80, 74, -14), (862, 58, 50, 2), (892, 16, 16, 10)], power=2.4),
             ellipsoid((62, 78, 74), (76, 690, -50)), ellipsoid((62, 78, 74), (-76, 690, -50)), k=22)


def shell():
    """The hunched shell: armour from the crown to the waist, open at the face."""
    face = place(ellipsoid((74, 92, 80)), at=(0, 778, 66), rx=-8)
    collar = chain([(-84, 706, 52), (-46, 684, 74), (0, 652, 82), (46, 684, 74), (84, 706, 52)], [10, 11, 13, 11, 10], 8)
    plates = [both(lambda p, y=y: np.abs(p[:, 1] - y) - 3,
                   lambda p: np.where(np.abs(p[:, 0]) > 60, -(HULL(p) + 5), 9.0)) for y in (480, 512, 544, 576)]
    hollow = [ellipsoid((25, 24, 24), (x, 556, -160)) for x in (-46, 46)]
    ridge = union(*[chain([(x * .7, 850, -40), (x * 3.4, 740, -128), (x * 3.2, 640, -166), (x * 2.7, 590, -166), (x * 1.2, 520, -150)],
                         [9, 15, 15, 14, 9], 9) for x in (-17, 17)])
    return cut(union(HULL, collar, ridge, k=12), face, *plates, *hollow, k=5)


def face():
    return union(ellipsoid((60, 78, 52), (0, 772, 18)), ellipsoid((20, 40, 24), (0, 736, 56)), k=14)


def visor():
    """The glass dome over the brow."""
    dome = ellipsoid((71, 92, 70), (0, 790, 20))
    return cut(both(dome, lambda p: (775 - p[:, 1]) + .9 * np.maximum(56 - np.abs(p[:, 0]), 0) - .55 * np.abs(p[:, 0]) + .35 * p[:, 2]),
               ellipsoid((63, 84, 62), (0, 786, 18)), k=3)


def eyes():
    return union(*[ellipsoid((11, 8, 8), (x, y, 66)) for x, y in ((-22, 788), (22, 788), (0, 800))])


def pauldron():
    cap = cut(ellipsoid((48, 52, 56), S + [6, 4, 0]), ellipsoid((37, 44, 46), S + [0, -14, 0]),
              place(box((120, 60, 120), r=2), at=S + [0, -84, 0], rz=-14), k=4)
    spikes = [chain([S + [38, y, z], S + [62, y + 2, z + 4], S + [82, y - 6, z]], [10, 7, 1.5], 5) for y, z in ((6, 14), (-12, -16))]
    return union(cap, *spikes, k=6)


def orb_socket():
    return union(ellipsoid((27, 27, 25), (90, 722, 46)), k=4)


def orb():
    return ellipsoid((18, 18, 16), (93, 724, 62))


def jewels():
    drop = ellipsoid((13, 19, 12), (0, 626, 80))
    slit = both(ellipsoid((17, 50, 40), (0, 716, -138)), lambda p: p[:, 2] + 110)
    return union(drop, slit)


def loincloth():
    front = place(loft_y([(275, 4, 5), (335, 24, 9), (400, 48, 12), (468, 66, 14)]), at=(0, 0, 34))
    back = place(loft_y([(300, 22, 8), (335, 32, 12), (400, 38, 15), (468, 56, 18)]), at=(0, 0, -76))
    return union(front, back, both(ellipsoid((82, 60, 72), (0, 452, -26)), box((100, 22, 100), (0, 458, -26), r=6)), k=8)


def gun_metal():
    g = GUN_AT
    barrel = cone(g + [0, 20, 4], g + [0, 262, 4], 29, 20)
    bell = both(cone(g + [0, 236, 4], g + [0, 285, 4], 21, 25), lambda p: p[:, 1] - (g[1] + 276))
    body = union(ellipsoid((37, 120, 62), g + [0, 30, -34]), ellipsoid((33, 72, 50), g + [0, 104, -46]), k=20)
    stock = chain([g + [0, -70, -14], g + [0, -128, -6], g + [0, -150, -46]], [24, 19, 17], 10)
    fin = chain([g + [0, 10, -80], g + [0, 60, -108], g + [0, 96, -86]], [9, 11, 6], 8)
    top = chain([g + [0, -60, 22], g + [0, 40, 38], g + [0, 150, 26]], [12, 13, 8], 8)
    lumpy = lambda p: 2.4 * np.sin(p[:, 1] * .09 + p[:, 2] * .05)
    bore = cone(g + [0, 225, 4], g + [0, 300, 4], 13, 14)
    return cut(union(bump(union(body, stock, k=14), lumpy), barrel, bell, fin, top, k=9), bore, k=2)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(leg(), SKIN, LEG, voxel=4.6, keep=.32),
        *two(greave(), ARMOUR, "Shin", voxel=4, keep=.25),
        *two(thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.3),
        *two(foot(), SKIN, "Foot", voxel=4, keep=.24),
        *two(arm(), SKIN, ELBOW, voxel=4.6, keep=.3),
        *two(gauntlet(), ARMOUR, "LArm", voxel=4, keep=.2),
        *two(hand(), SKIN, "Hand", voxel=3.6, keep=.2),
        *two(pauldron(), ARMOUR, "Chest", voxel=4, keep=.2),
        *two(orb_socket(), ARMOUR, "Chest", voxel=4, keep=.3),
        *two(orb(), VISOR, "Chest", voxel=3.4, keep=.3),
        Part(shell(), ARMOUR, TRUNK, voxel=5, keep=.24),
        Part(face(), DARK, "Chest", voxel=4.6, keep=.25),
        Part(visor(), VISOR, "Chest", voxel=3.6, keep=.2),
        Part(eyes(), EYE, "Chest", voxel=2.8, keep=.35),
        Part(jewels(), GEM, "Chest", voxel=3.6, keep=.3),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.24),
        Part(gun_metal(), GUN, "Gun", voxel=4, keep=.24),
        *MUZZLE.parts(FLASH, 130, 15, voxel=3, keep=.25),
        *kit.gore((0, 640, -40), 1, GORE),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 440, -10), **body})
    MUZZLE.place(RIG, w, flash, 12)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


# The gun held out from the right side, the left hand reaching across to it.
AIM = dict(pelvis=(0, 418, -14), hips=turn(3, -6), chest=turn(4, -10), foot_l=(92, 0, -44), foot_r=(-96, 0, 46),
           toes_l=turn(0, 24), toes_r=turn(0, -14), knee_l=(.4, 0, 1), knee_r=(-.4, 0, 1),
           prop=(-84, 596, 172), prop_way=(0, .03, 1), prop_side=(0, 1, 0), grip_l=48, grip_r=-44,
           elbow_l=(.7, -.6, .1), elbow_r=(-1, -.7, -.3))
RUN = dict(hips=turn(6), chest=turn(9), prop=(-8, 588, 138), prop_way=(1, .02, .10), prop_side=(0, 1, .2), grip_l=150, grip_r=-128,
           elbow_l=(.6, -1, -.4), elbow_r=(-.6, -1, -.4))


def run():
    return [pose(**{**RUN, **legs}) for legs in kit.stride(.87)]


def fire(flash):
    back = 16 * flash
    return pose(**{**AIM, "prop": (-84, 598 + back * .3, 172 - back), "chest": turn(4 - 5 * flash, -10), "flash": flash})


HIT = dict(pelvis=(0, 442, -26), hips=turn(-4, 8), chest=turn(-14, 12), foot_l=(24, 0, 24), foot_r=(-16, 34, -70), toes_r=turn(42),
           prop=(-8, 596, 130), prop_way=(1, .1, .12), prop_side=(0, 1, .2), grip_l=150, grip_r=-128,
           elbow_l=(.6, -1, -.4), elbow_r=(-.6, -1, -.4))


def lying(yaw=0.0, knees=1.0, arms=0):
    return pose(**{**kit.lying(yaw, knees, arms, .87, 104), "prop_side": (0, 1, 0)})


def dying():
    return [
        pose(gores="bleed", pelvis=(0, 430, -50), hips=turn(-10, 10), chest=turn(-24, 14), foot_l=(50, 96, 90), toes_l=turn(-20), foot_r=(-40, 0, -20),
             prop=(-190, 520, 90), prop_way=(-.7, .5, .5), prop_side=(0, .4, 1), grip_r=-44, hand_l=(220, 640, 40), elbow_l=(.4, -1, -.3)),
        pose(gores="bleed", pelvis=(0, 330, -70), hips=turn(-20, 6), chest=turn(-34, 6), foot_l=(90, 0, 90), foot_r=(-66, 0, 40),
             prop=(-230, 200, 90), prop_way=(-.95, .1, .3), prop_side=(0, .4, 1), hand_l=(180, 420, 90), hand_r=(-190, 470, 60),
             elbow_l=(.4, -1, -.3), elbow_r=(-.4, -1, -.3)),
        pose(gores="bleed", pelvis=(0, 210, -80), hips=turn(-46, 0), chest=turn(-56, 0), foot_l=(96, 0, 120), foot_r=(-80, 0, 90),
             prop=(-250, 40, 40), prop_way=(-1, 0, .2), prop_side=(0, .2, 1), hand_l=(230, 260, -60), hand_r=(-220, 250, -90),
             elbow_l=(.4, -1, -.3), elbow_r=(-.4, -1, -.3)),
        lying(0, 1.1, 0),
    ]


def sequences():
    return {0: ("running", run()), 1: ("standing", [pose(**AIM)]), 2: ("firing", [fire(0), fire(1.0)]),
            3: ("dying", dying()), 4: ("being hit", [pose(**HIT)]), 6: ("unused", 1),
            7: ("dead", [lying(0, 1.1, 0), lying(180, .5, 1), lying(75, .8, 2), lying(260, .2, 0)]),
            9: ("firing a grenade", [fire(0), fire(.0), fire(1.0)])}


MATERIALS = [
    Material(9, kit.flesh, gloss=.12),
    Material(7, kit.plate, gloss=lambda v: .30 + .30 * v),
    Material(3, kit.eye, glow=.8, gloss=.9),
    Material(0, kit.level(kit.metal, 0, .62), gloss=.35),
    Material(0, kit.level(kit.eye, -.7, .95), glow=.04, gloss=1.0),
    Material(6, kit.level(kit.eye, .2, 1), glow=.35, gloss=.9),
    Material(6, kit.wet, gloss=.6),
    Material([[(255, 120, 0), (255, 215, 40), (255, 245, 150)]] * 3, kit.bright, glow=1.0, gloss=.1),
    Material(0, kit.level(kit.plate, 0, .22), gloss=.5),
]

if __name__ == "__main__":
    Creature("trooper", "The Pfhor trooper", 8, RIG, parts, sequences(), MATERIALS, scale=1.02,
             stays="The grenade (5) and the blood splash (8) stay sprites.", detail=1.25).main()
