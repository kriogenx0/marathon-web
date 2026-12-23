"""The Pfhor trooper, modelled after its sprites (Shapes collection 8)."""
import numpy as np

import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, noise, scatter, sides, smooth, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

SKIN, ARMOUR, EYE, GUN, ARCH, GEM, GORE, FLASH, DARK, CLAW = range(10)

# ---- bones ----

ARM = unit([.42, -.9, .06])
GUN_AT = A([430.0, 400, 0])
MUZZLE = Burst("Flash", 1, GUN_AT + [0, 318, 14], forward=1.0)
BODY = Biped(pelvis=(0, 450, -20), chest=(0, 520, -25), head=(0, 740, 0), hip=(50, 458, -20), thigh=204, shin=213,
             shoulder=(112, 672, -20), upper=138, fore=128, fist=36, arm=ARM, prop=("Gun", GUN_AT), palm=27,
             more=MUZZLE.bones("Gun") | kit.gore_bones((0, 640, -40)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
ORB = A([104, 728, 34])
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 28, -K[1] + 28)
ELBOW = fold("UArmL", "LArmL", ARM, E @ ARM - 20, E @ ARM + 20)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 480, 530)


# ---- shapes, for the creature's left; the right is mirrored ----

def leg():
    thigh = union(cone(H + [0, 10, 0], H + [2, -100, 8], 46, 40), cone(H + [2, -100, 8], K + [0, 14, 4], 40, 21), k=16)
    knee = ellipsoid((21, 26, 24), K + [0, 4, 8])
    # A long spur curls down behind the knee, a short one in front.
    spur = chain([K + [6, 8, -10], K + [14, 4, -44], K + [16, -30, -62], K + [14, -84, -58]], [11, 8, 6, 1.5], 6)
    toe = chain([K + [0, 14, 20], K + [2, 22, 44], K + [4, 12, 62]], [11, 7, 2], 5)
    return union(thigh, knee, spur, toe, cone(K, F + [0, 20, 0], 17, 13), k=10)


def greave():
    """Swollen rings around the shin, pointed up at the knee."""
    shell = union(cone(K + [0, -26, 0], F + [0, 34, 0], 30, 22), ellipsoid((29, 64, 32), K + [1, -74, -8]), k=10)
    top = lambda p: p[:, 1] - (K[1] - 34 + .7 * np.maximum(p[:, 2] - K[2], -20) + .3 * np.abs(p[:, 0] - K[0]))
    low = lambda p: F[1] + 30 - p[:, 1]
    rings = lambda p: 3.4 * np.abs(np.sin((p[:, 1] - F[1] - 30) * np.pi / 38)) - 1.5
    return both(bump(shell, rings), top, low)


def thigh_plate():
    return cut(ellipsoid((27, 72, 34), H + [33, -76, 0]), ellipsoid((37, 96, 40), H + [2, -70, 0]), k=4)


def foot():
    toes = [chain([F + [0, -8, 4], F + [x * .6, -20, 40], F + [x, -29, 74], F + [x * 1.05, -34, 92]], [16, 12, 9, 3], 5)
            for x in (-28, 0, 30)]
    return union(ellipsoid((17, 17, 21), F), *toes, chain([F, F + [0, -27, -36]], [14, 6], 5), k=8)


def arm():
    return union(cone(S, E, 24, 17), ellipsoid((21, 42, 22), S + ARM * 50 + [0, 0, 3]), cone(E, W, 17, 13), k=9)


def gauntlet():
    """Smooth and thick, a little wider at the elbow."""
    along = lambda p: (p - A(E, np.float32)) @ A(ARM, np.float32)
    shell = cone(E - ARM * 6, W - ARM * 4, 35, 27)
    lip = both(lambda p: np.abs(along(p) - 2) - 5, lambda p: shell(p) - 3)
    return union(both(shell, lambda p: np.abs(along(p) - 60) - 62), lip, k=5)


def hand():
    """Two thick fingers and a thumb, closed around a bar that lies across the palm."""
    palm = unit(np.cross(ARM, [0, 0, 1]))
    bar = W + ARM * BODY.fist + palm * BODY.palm
    around = lambda t, z, r=27: bar + (ARM * np.sin(t) - palm * np.cos(t)) * r + [0, 0, z]
    fingers = [chain([around(t, z) for t in (-.1, .75, 1.6, 2.4, 3.1)], [13, 13, 12, 10, 6], 4) for z in (-17, 13)]
    thumb = chain([around(-.5, 16), around(-1.2, 27), around(-2.0, 27), around(-2.7, 22)], [11, 11, 9, 5], 4)
    back = cone(W + ARM * 8, W + ARM * 34, 17, 19)
    return union(cone(W - ARM * 10, W + ARM * 10, 14, 17), back, *fingers, thumb, k=6)


# The body without the head: a hump that is highest behind the neck.
HULL = union(loft_y([(476, 88, 72, -36), (506, 102, 92, -40), (560, 110, 108, -46), (620, 116, 108, -50), (676, 122, 100, -52),
                     (724, 110, 84, -62), (768, 86, 68, -62), (806, 58, 50, -56), (832, 18, 18, -48)], power=2.3),
             ellipsoid((58, 60, 66), (90, 700, -40)), ellipsoid((58, 60, 66), (-90, 700, -40)), k=24)


def lips(k):
    """The raised edge of the collar, from the shoulder to the jewel on the breast."""
    return chain([(k * 104, 700, 20), (k * 78, 688, 58), (k * 50, 684, 76), (k * 34, 668, 84), (k * 25, 640, 80), (k * 20, 606, 70)],
                 [9, 13, 14, 13, 12, 7], 9)


def shell():
    """The armour over chest and back, split open in front below the neck."""
    opening = union(place(ellipsoid((84, 80, 82)), at=(0, 752, 50)), ellipsoid((24, 60, 40), (0, 660, 78)), k=14)
    belly = ellipsoid((78, 84, 34), (0, 556, 42))
    ribs = [both(lambda p, y=y: np.abs(p[:, 1] + .12 * p[:, 2] - y) - 5,
                 lambda p: np.where(np.abs(p[:, 0]) > 70, -(HULL(p) + 9), 9.0)) for y in (504, 534, 564, 594)]
    waist = both(lambda p: np.abs(p[:, 1] - 492) - 3, lambda p: -(HULL(p) + 5))
    slit = place(ellipsoid((27, 60, 40)), at=(0, 676, -152), rx=-14)
    holes = [ellipsoid((25, 20, 30), (x, 572, -152)) for x in (-50, 50)]
    furrow = ellipsoid((13, 52, 20), (0, 540, -160))
    return cut(union(cut(union(HULL, belly, k=16), opening, k=8), lips(1), lips(-1), k=9), *ribs, waist, slit, *holes, furrow, k=5)


# The head is a polished black bubble. All that shows through it are three dim
# red lights; the white on the sprite is light mirrored in its crown.
DOME = union(place(ellipsoid((84, 112, 70)), at=(0, 748, 12), rx=-9), ellipsoid((95, 72, 74), (0, 692, 22)), k=40)


def eyes():
    return both(lambda p: DOME(p) - 1.6, union(*[place(ellipsoid((10, 6, 60)), at=(x, y, 80), rz=a) for x, y, a in ((-25, 774, -12), (25, 774, 12), (0, 780, 0))]))


def pauldron():
    """A swollen shoulder with spikes behind the arm and a socket for the orb."""
    cap = cut(union(ellipsoid((50, 48, 58), S + [2, 14, -4]), ellipsoid((41, 41, 40), ORB - [4, 2, 18]), k=16),
              ellipsoid((36, 44, 44), S + [4, -24, 0]), place(box((130, 60, 130), r=2), at=S + [0, -62, 0], rz=-14),
              ellipsoid((26, 26, 26), ORB + [2, 0, 12]), k=5)
    spikes = [chain([S + [36, y, z], S + [62, y - 2, z - 6], S + [84, y - 14, z - 6]], [12, 8, 1.5], 6) for y, z in ((2, 4), (-10, -24))]
    return union(cap, *spikes, k=7)


def orb():
    return ellipsoid((18, 18, 17), ORB + [2, 0, 4])


def jewels():
    drop = union(ellipsoid((15, 17, 13), (0, 644, 84)), cone((0, 648, 84), (0, 690, 84), 13, 2), k=5)
    return union(drop, place(ellipsoid((17, 42, 20)), at=(0, 676, -134), rx=-14))


def claws():
    """Teeth along the upper edge of the holes in the back."""
    return union(*[chain([(x + 22 * np.cos(a), 572 + 18 * np.sin(a), -150 + 6 * abs(np.cos(a))), (x + 21 * np.cos(a), 572 + 16 * np.sin(a) - 4, -162),
                          (x + 14 * np.cos(a), 572 + 8 * np.sin(a) - 6, -164)], [5.5, 4.5, 1.5], 3) for x in (-50, 50) for a in (.2, .85, 1.5, 2.2, 2.9)])


def loincloth():
    front = place(loft_y([(292, 3, 5), (340, 18, 8), (410, 42, 12), (476, 62, 14)]), at=(0, 0, 36))
    back = place(loft_y([(306, 20, 8), (330, 32, 11), (410, 38, 14), (486, 50, 18)]), at=(0, 0, -74))
    return union(front, back, both(ellipsoid((82, 56, 72), (0, 476, -26)), box((100, 24, 100), (0, 480, -26), r=6)), k=8)


def gun_metal():
    """One organic lump, flat on top, that tapers into its muzzle. Behind it is a
    neck for the hands and a butt that droops."""
    g = GUN_AT
    bulb = union(ellipsoid((40, 76, 62), g + [0, 24, -40]), ellipsoid((34, 88, 42), g + [0, 78, -22]), k=24)
    taper = union(cone(g + [0, 20, -6], g + [0, 130, 2], 38, 25), cone(g + [0, 130, 2], g + [0, 296, 14], 25, 16), k=16)
    rim = cone(g + [0, 288, 14], g + [0, 302, 14], 18, 19)
    neck = cone(g + [0, -130, 2], g + [0, -10, 0], 16, 19)
    butt = chain([g + [0, -128, 0], g + [0, -152, -12], g + [0, -160, -44]], [20, 23, 13], 10)
    under = chain([g + [0, 84, -72], g + [0, 118, -72], g + [0, 142, -52]], [13, 12, 8], 9)
    lumpy = lambda p: 2.0 * np.sin(p[:, 1] * .07 + p[:, 2] * .06) + 1.6 * np.sin(p[:, 0] * .11 + p[:, 1] * .04)
    bore = cone(g + [0, 235, 14], g + [0, 330, 14], 11, 13)
    return cut(union(bump(union(bulb, taper, k=18), lumpy), neck, butt, under, rim, k=10), bore, k=3)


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
        *two(orb(), ARCH, "Chest", voxel=3.4, keep=.3),
        Part(shell(), ARMOUR, TRUNK, voxel=5, keep=.24),
        Part(DOME, DARK, "Chest", voxel=3.6, keep=.3),
        Part(claws(), CLAW, "Chest", voxel=2.8, keep=.24),
        Part(eyes(), EYE, "Chest", voxel=1.5, keep=.6),
        Part(jewels(), GEM, "Chest", voxel=3.6, keep=.3),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.24),
        Part(gun_metal(), GUN, "Gun", voxel=4, keep=.24),
        *MUZZLE.parts(FLASH, 120, 58, voxel=5, keep=.4),
        *kit.gore((0, 640, -40), 1, GORE),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 466, -10), **body})
    MUZZLE.place(RIG, w, flash, 24)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


# The gun held out from the right side, the left hand reaching across to it.
AIM = dict(pelvis=(0, 440, -14), hips=turn(3, -6), chest=turn(4, -10), foot_l=(98, 0, 62), foot_r=(-92, 0, -84),
           toes_l=turn(0, 24), toes_r=turn(0, -14), knee_l=(.4, 0, 1), knee_r=(-.4, 0, 1),
           prop=(-92, 556, 212), prop_way=(0, .03, 1), prop_side=(0, 1, 0), grip_l=-58, grip_r=-108,
           hold_l=((-1, -.15, 0), (0, -1, 0)), hold_r=((1, .1, 0), (0, 1, 0)),
           elbow_l=(.8, -.6, .2), elbow_r=(-1, -.4, -.3))
ACROSS = dict(grip_l=205, grip_r=-84, hold_l=((0, .5, 1), (0, 1, -.5)), hold_r=((0, -.4, 1), (0, -1, -.4)),
              elbow_l=(.7, -1, -.3), elbow_r=(-.8, -.8, -.4))
RUN = dict(hips=turn(6), chest=turn(9), prop=(-46, 572, 140), prop_way=(1, .02, .06), prop_side=(0, 1, .1), **ACROSS)


def run():
    return [pose(**{**RUN, **legs}) for legs in kit.stride(.93)]


def fire(flash):
    back = 16 * flash
    return pose(**{**AIM, "prop": (-92, 556 + back * .3, 212 - back), "chest": turn(4 - 5 * flash, -10), "flash": flash})


HIT = dict(pelvis=(0, 466, -26), hips=turn(-4, 8), chest=turn(-14, 12), foot_l=(24, 0, 24), foot_r=(-16, 34, -70), toes_r=turn(42),
           prop=(-46, 586, 130), prop_way=(1, .1, .12), prop_side=(0, 1, .2), **ACROSS)


def lying(yaw=0.0, knees=1.0, arms=0):
    return pose(**{**kit.lying(yaw, knees, arms, .87, 104), "prop_side": (0, 1, 0), "grip_r": -88})


def dying():
    return [
        pose(gores="bleed", pelvis=(0, 430, -50), hips=turn(-10, 10), chest=turn(-24, 14), foot_l=(50, 96, 90), toes_l=turn(-20), foot_r=(-40, 0, -20),
             prop=(-190, 520, 90), prop_way=(-.7, .5, .5), prop_side=(0, .4, 1), grip_r=-88, hand_l=(220, 640, 40), elbow_l=(.4, -1, -.3)),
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


def hide(p, n, ao, edge):
    """Pale skin with dark specks, darker towards the body."""
    specks = smooth(.70, .84, noise(p * .17, 8)) * .34 + smooth(.72, .84, noise(p * .30, 9)) * .22
    v = .74 + .22 * (noise(p * .02, 1) - .5) + .14 * (noise(p * [.12, .03, .12], 4) - .5) + .10 * (noise(p * .5, 3) - .5) - specks
    return (v + .18 * (edge - .5)) * (.05 + .95 * ao ** 1.6)


def carapace(p, n, ao, edge):
    """Polished, dark in the hollows, stippled like the back of a beetle."""
    dots = smooth(.60, .85, noise(p * .30, 6))
    v = .56 + .24 * (noise(p * .016, 1) - .5) + .12 * (noise(p * .06, 2) - .5) - .12 * dots + .26 * np.clip(n[:, 1], -.6, 1)
    return (v + .62 * np.clip(edge - .45, 0, 1)) * (.03 + .97 * ao ** 2.0)


def pitted(p, n, ao, edge):
    """Cast, stony metal."""
    pits = smooth(.66, .84, noise(p * .24, 5))
    v = .44 + .30 * (noise(p * .025, 1) - .5) + .20 * (noise(p * .3, 3) - .5) - .22 * pits + .10 * np.clip(n[:, 2], 0, 1)
    return (v + .55 * np.clip(edge - .45, 0, 1)) * (.05 + .95 * ao ** 1.5)


def pearl(p, n, ao, edge):
    return (.66 + .10 * n[:, 1] + .08 * (noise(p * .04, 2) - .5)) * (.25 + .75 * ao)


def glass(p, n, ao, edge):
    """Black, with the sky mirrored softly in its crown."""
    return .03 + .80 * smooth(.80, .99, n @ unit([0, .80, .60])) ** 1.3


def fire_skin(p, n, ao, edge):
    return .62 + .7 * (noise(p * .09, 3) - .5)


MATERIALS = [
    Material(9, hide, gloss=.16, relief=.35),
    Material(7, carapace, gloss=lambda v: .42 + .30 * v, relief=.45),
    Material(3, kit.level(kit.eye, 0, .34), glow=.25, gloss=.95, relief=0),
    Material(0, kit.level(pitted, 0, .8), gloss=.42, relief=.45),
    Material(0, pearl, gloss=.9, relief=.2),
    Material(6, kit.level(kit.eye, .2, .9), glow=.08, gloss=.9, relief=0),
    Material(6, kit.wet, gloss=.6),
    Material([[(255, 170, 0), (255, 225, 20), (255, 250, 130)]] * 3, fire_skin, glow=1.0, gloss=.1),
    Material(0, glass, gloss=.95, relief=0),
    Material(0, pearl, gloss=.5, relief=.3),
]

if __name__ == "__main__":
    Creature("trooper", "The Pfhor trooper", 8, RIG, parts, sequences(), MATERIALS, scale=1.02,
             stays="The grenade (5) and the blood splash (8) stay sprites.", detail=1.25).main()
