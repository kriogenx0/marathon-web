"""The Pfhor trooper, modelled after its sprites (Shapes collection 8)."""
import numpy as np

import falls
import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, noise, scatter, sides, smooth, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

SKIN, ARMOUR, EYE, GUN, ARCH, GEM, GORE, FLASH, DARK, VENTS, FACE = range(11)

# ---- bones ----

ARM = unit([.42, -.9, .06])
GUN_AT = A([430.0, 400, 0])
MUZZLE = Burst("Flash", 1, GUN_AT + [0, 330, 3], forward=1.0)
BODY = Biped(pelvis=(0, 450, -20), chest=(0, 520, -25), head=(0, 740, 0), hip=(50, 458, -20), thigh=204, shin=213,
             shoulder=(112, 672, -20), upper=138, fore=152, fist=36, arm=ARM, prop=("Gun", GUN_AT), palm=27,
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
    rings = lambda p: 5.5 * np.abs(np.sin((p[:, 1] - F[1] - 30) * np.pi / 36)) ** .6 - 3.5
    return both(bump(shell, rings), top, low)


def thigh_plate():
    return cut(ellipsoid((26, 68, 23), H + [31, -78, 14]), ellipsoid((37, 96, 40), H + [2, -70, 0]), k=4)


def foot():
    """Two big toes, spread and hooked at the end, and a short heel."""
    toes = [chain([F + [x * .1, -8, 2], F + [x * .5, -14, 38], F + [x, -12, 72], F + [x * 1.12, -30, 98]], [18, 18, 16, 9], 6) for x in (-38, 38)]
    return union(ellipsoid((19, 18, 22), F), *toes, chain([F, F + [0, -24, -40]], [15, 8], 5), k=7)


def arm():
    return union(cone(S, E, 24, 17), ellipsoid((21, 42, 22), S + ARM * 50 + [0, 0, 3]), cone(E, W, 17, 13), k=9)


def gauntlet():
    """Smooth and thick, a little wider at the elbow."""
    along = lambda p: (p - A(E, np.float32)) @ A(ARM, np.float32)
    shell = cone(E - ARM * 6, W - ARM * 4, 35, 27)
    lip = both(lambda p: np.abs(along(p) - 2) - 5, lambda p: shell(p) - 3)
    return union(both(shell, lambda p: np.abs(along(p) - 72) - 74), lip, k=5)


def resting_hand():
    """The left one lies on top of the gun: a flat palm, the fingers draped over
    the far side, the thumb along the near one."""
    palm = unit(np.cross(ARM, [0, 0, 1]))
    top = W + ARM * BODY.fist
    at = lambda out, down, z: top + ARM * out + palm * down + [0, 0, z]
    fingers = [chain([at(-8, 1, z), at(14, 0, z * 1.1), at(29, 13, z * 1.15), at(33, 34, z * 1.15), at(28, 49, z * 1.1)], [13, 13, 12, 10, 6], 4) for z in (-17, 13)]
    thumb = chain([at(-20, 2, 14), at(-8, 7, 34), at(6, 11, 46), at(16, 20, 50)], [11, 11, 9, 5], 4)
    return union(cone(W - ARM * 10, W + ARM * 10, 14, 17), cone(W + ARM * 8, at(0, 1, 0), 17, 20), *fingers, thumb, k=6)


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
                     (724, 112, 88, -60), (768, 92, 78, -56), (808, 70, 64, -46), (838, 48, 46, -36), (858, 16, 16, -28)], power=2.2),
             ellipsoid((58, 60, 66), (90, 700, -40)), ellipsoid((58, 60, 66), (-90, 700, -40)), k=24)


def lips(k):
    """The raised edge of the collar, from the shoulder to the jewel on the breast."""
    return chain([(k * 104, 716, 26), (k * 84, 720, 70), (k * 58, 708, 98), (k * 30, 692, 112), (k * 9, 678, 116), (k * 5, 660, 112)],
                 [9, 13, 13, 12, 11, 8], 9)


def shell():
    """The armour over chest and back, split open in front below the neck."""
    opening = union(place(ellipsoid((84, 80, 82)), at=(0, 780, 46)), ellipsoid((16, 24, 30), (0, 640, 118)), k=8)
    belly = union(ellipsoid((84, 90, 46), (0, 572, 44)), ellipsoid((86, 66, 58), (0, 648, 46)), k=20)
    ribs = [both(lambda p, y=y: np.abs(p[:, 1] - .16 * p[:, 2] - y - 8) - 5,
                 lambda p: np.where(np.abs(p[:, 0]) > 70, -(HULL(p) + 9), 9.0)) for y in (504, 534, 564, 594)]
    waist = both(lambda p: np.abs(p[:, 1] - 492) - 3, lambda p: -(HULL(p) + 5))
    slit = place(ellipsoid((27, 60, 40)), at=(0, 676, -152), rx=-14)
    # Below each nozzle the armour is hollowed out.
    holes = [union(ellipsoid((27, 56, 34), (k * 52, 528, -158)), bore(k)) for k in (1, -1)]
    furrow = ellipsoid((9, 50, 14), (0, 540, -162))
    return cut(union(cut(union(HULL, belly, k=16), opening, k=8), lips(1), lips(-1), k=9), *ribs, waist, slit, *holes, furrow, k=5)


# The head is a polished black bubble. All that shows through it are three dim
# red lights and, below them, the faintest of faces; the white on the sprite is light mirrored in its crown.
# It comes to a blunt point, a little towards the back.
DOME = union(loft_y([(690, 92, 74, 30), (720, 92, 76, 30), (752, 85, 72, 26), (786, 74, 64, 19), (818, 59, 53, 11), (846, 41, 38, 3), (864, 25, 24, -2), (874, 9, 9, -5)]),
             ellipsoid((86, 44, 62), (0, 724, 30)), k=24)


def eyes():
    return both(lambda p: DOME(p) - 1.6, union(*[place(ellipsoid((10, 6, 60)), at=(x, y, 90), rz=a) for x, y, a in ((-25, 750, -12), (25, 750, 12), (0, 756, 0))]))


def features(p):
    """How light a face is behind the glass: long, with sunken cheeks and folded jaws."""
    x, y = np.abs(p[:, 0]), p[:, 1]
    spot = lambda ax, ay, w, h: np.exp(-((x - ax) / w) ** 2 - ((y - ay) / h) ** 2)
    v = spot(0, 724, 6, 18) + .8 * spot(19, 729, 12, 6) + .75 * spot(24, 710, 8, 13) + .9 * spot(9, 694, 6, 14)
    return v * (1 - .8 * spot(0, 692, 2.5, 13))


def face():
    """Just to be made out below the eyes; only its lit parts, so that it has no outline."""
    return both(lambda p: DOME(p) - 1.6, lambda p: (.22 - features(p)) * 12, lambda p: 40 - p[:, 2])


def pauldron():
    """The cape over the shoulder: smooth, with a thick rim that arches over the
    arm from the breast to the back, a small spike and a socket for the orb."""
    cape = union(ellipsoid((44, 58, 86), S + [0, 6, -24]), ellipsoid((41, 41, 42), ORB - [4, 2, 20]), ellipsoid((40, 74, 46), (92, 664, -104)), k=30)
    rim = chain([(98, 598, 58), (116, 640, 48), (128, 676, 20), (132, 694, -26), (128, 676, -76), (116, 630, -118), (98, 566, -136)],
                [9, 14, 17, 19, 19, 17, 8], 24)
    under = ellipsoid((60, 60, 62), S + [34, -62, -8])  # where the arm comes out
    spike = [chain([S + [26, y, z], S + [46, y - 4, z], S + [64, y - 12, z]], [11, 7, 1.5], 6) for y, z in ((-4, 22),)]
    return cut(union(cut(cape, under, k=8), rim, *spike, k=12), ellipsoid((26, 26, 26), ORB + [2, 0, 12]), k=4)


def orb():
    return ellipsoid((18, 18, 17), ORB + [2, 0, 4])


def jewels():
    drop = union(ellipsoid((19, 21, 14), (0, 647, 113)), cone((0, 652, 113), (0, 682, 122), 14, 4), k=10)
    return union(drop, place(ellipsoid((17, 42, 20)), at=(0, 676, -134), rx=-14))


VENT, BLOW = A([52, 584, -136]), unit([0, -.72, -1])  # the left one, and which way it blows


def bore(k):
    at = VENT * [k, 1, 1]
    return cone(at - BLOW * 14, at + BLOW * 60, 22, 31)


def vents():
    """Two nozzles in the back, like boosters."""
    out = []
    for k in (1, -1):
        at = VENT * [k, 1, 1]
        tube = cone(at - BLOW * 26, at + BLOW * 18, 26, 30)
        lip = cone(at + BLOW * 13, at + BLOW * 20, 31, 31)
        out.append(cut(union(tube, lip, k=5), bore(k), k=2))
    return union(*out)


def loincloth():
    front = place(loft_y([(292, 3, 5), (340, 18, 8), (410, 42, 12), (476, 62, 14)]), at=(0, 0, 36))
    back = place(loft_y([(306, 20, 8), (330, 32, 11), (410, 38, 14), (486, 50, 18)]), at=(0, 0, -74))
    return union(front, back, both(ellipsoid((82, 56, 72), (0, 476, -26)), box((100, 24, 100), (0, 480, -26), r=6)), k=8)


def gun_metal():
    """Traced from the sprite's side view, muzzle up here. The top is one straight
    line. Below it the barrel swells evenly up to a step, where a second, short
    barrel looks out of the belly. The belly ends in a point at the bottom; behind
    it are the handle inside its guard, a neck and a butt that droops."""
    g = GUN_AT
    at = lambda *sections: place(loft_y(sections, power=2.3), at=g)
    barrel = at((140, 28, 40, -23), (198, 24, 33, -16), (244, 19, 25, -8), (290, 13, 16, 1), (311, 11, 11, 6))
    belly = at((-14, 18, 30, -13), (8, 26, 44, -27), (28, 31, 56, -39), (50, 34, 66, -49), (92, 34, 68, -51), (130, 33, 62, -45), (162, 29, 54, -37), (182, 23, 42, -25))
    keel = cone(g + [0, 84, -78], g + [0, 82, -133], 40, 4)
    second = cone(g + [0, 100, -95], g + [0, 178, -95], 17, 15)
    neck = at((-112, 15, 25, -10), (0, 18, 28, -12))
    butt = at((-166, 9, 12, -17), (-152, 14, 28, -27), (-134, 17, 48, -41), (-94, 16, 38, -22))
    handle = cone(g + [0, -36, -30], g + [0, -40, -108], 13, 11)
    guard = chain([g + [0, -42, -106], g + [0, -10, -110], g + [0, 50, -108]], [6, 5, 6], 3)
    rim = cone(g + [0, 302, 6], g + [0, 313, 6], 13, 13)
    lumpy = lambda p: .5 * np.sin(p[:, 1] * .07 + p[:, 2] * .06) + .5 * np.sin(p[:, 0] * .11 + p[:, 1] * .04)
    bores = [cone(g + [0, 262, 6], g + [0, 330, 6], 7, 8), cone(g + [0, 140, -95], g + [0, 200, -95], 9, 10)]
    whole = union(bump(union(barrel, belly, k=5), lumpy), neck, butt, handle, k=8)
    return cut(union(whole, keel, rim, second, guard, k=4), *bores, k=3)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(leg(), SKIN, LEG, voxel=4.6, keep=.32),
        *two(greave(), ARMOUR, "Shin", voxel=4, keep=.25),
        *two(thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.3),
        *two(foot(), SKIN, "Foot", voxel=4, keep=.24),
        *two(arm(), SKIN, ELBOW, voxel=4.6, keep=.3),
        *two(gauntlet(), ARMOUR, "LArm", voxel=4, keep=.2),
        two(resting_hand(), SKIN, "Hand", voxel=3.6, keep=.2)[0],
        two(hand(), SKIN, "Hand", voxel=3.6, keep=.2)[1],
        *two(pauldron(), ARMOUR, "Chest", voxel=4, keep=.2),
        *two(orb(), ARCH, "Chest", voxel=3.4, keep=.3),
        Part(shell(), ARMOUR, TRUNK, voxel=5, keep=.24),
        Part(DOME, DARK, "Head", voxel=3.6, keep=.3),
        Part(vents(), VENTS, "Chest", voxel=3, keep=.24),
        Part(face(), FACE, "Head", voxel=2.6, keep=.4),
        Part(eyes(), EYE, "Head", voxel=1.5, keep=.6),
        Part(jewels(), GEM, "Chest", voxel=3.6, keep=.3),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.24),
        Part(gun_metal(), GUN, "Gun", voxel=4, keep=.24),
        *MUZZLE.parts(FLASH, 32, 17, voxel=2.6, keep=.5),
        *kit.gore((0, 640, -40), 1, GORE),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 466, -10), **body})
    MUZZLE.place(RIG, w, flash, 24)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


# The gun held out from the right side, the left hand reaching across to it, the
# right one inside it, around the handle.
HANDLE = (0, -38, -72), (0, -.05, -1)
AIM = dict(pelvis=(0, 446, 0), hips=turn(4, -6), chest=turn(5, -10), head=turn(0, -4), foot_l=(96, 0, -96), foot_r=(-118, 0, 104),
           toes_l=turn(0, 12), toes_r=turn(0, -34), knee_l=(.25, 0, 1), knee_r=(-.8, 0, 1),
           prop=(-94, 592, 160), prop_way=(.05, .01, 1), prop_side=(0, 1, 0), grip_l=0, grip_r=-96,
           hold_l=((-1, .62, .1), (0, -1, 0)), hold_r=((.75, .1, .65), (.6, 0, -.8), *HANDLE),
           elbow_l=(.4, -.6, 1), elbow_r=(-1, -.5, -.3))
ACROSS = dict(grip_l=222, grip_r=-68, hold_l=((0, .5, 1), (0, 1, -.5)), hold_r=((0, -.4, 1), (0, -1, -.4)),
              elbow_l=(.7, -1, -.3), elbow_r=(-.8, -.8, -.4))
RUN = dict(hips=turn(5), chest=turn(7), head=turn(1), prop=(-52, 572, 164), prop_way=(1, .02, .06), prop_side=(0, 1, .1), **ACROSS)


def run():
    legs = kit.stride(.93)
    # It runs with the front knee well bent and the other heel high behind.
    contact = dict(foot_l=(30, 0, 72), toes_l=turn(4), foot_r=(-34, 205, -215), toes_r=turn(84), knee_l=(.1, 0, 1), knee_r=(-.1, 0, 1), pelvis=(0, 436, 0))
    legs[0], legs[2] = contact, kit.other_side(contact)
    return [pose(**{**RUN, **stride}) for stride in legs]


def fire(flash):
    back = 16 * flash
    return pose(**{**AIM, "prop": (-94, 592 + back * .3, 160 - back), "chest": turn(5 - 4 * flash, -10), "flash": flash})


HIT = dict(pelvis=(0, 466, -26), hips=turn(-4, 8), chest=turn(-14, 12), foot_l=(24, 0, 24), foot_r=(-16, 34, -70), toes_r=turn(42),
           prop=(-46, 586, 130), prop_way=(1, .1, .12), prop_side=(0, 1, .2), **ACROSS)


def lying(yaw=0.0, knees=1.0, arms=0):
    return pose(**{**kit.lying(yaw, knees, arms, .87, 104), "prop_side": (0, 1, 0), "grip_r": -88})


REEL = dict(gores="bleed", pelvis=(0, 430, -50), hips=turn(-10, 10), chest=turn(-24, 14), foot_l=(50, 96, 90), toes_l=turn(-20), foot_r=(-40, 0, -20),
            prop=(-190, 520, 90), prop_way=(-.7, .5, .5), prop_side=(0, .4, 1), grip_r=-88, hand_l=(220, 640, 40), elbow_l=(.4, -1, -.3))


def dying():
    return [
        pose(**REEL),
        pose(gores="bleed", pelvis=(0, 330, -70), hips=turn(-20, 6), chest=turn(-34, 6), foot_l=(90, 0, 90), foot_r=(-66, 0, 40),
             prop=(-230, 200, 90), prop_way=(-.95, .1, .3), prop_side=(0, .4, 1), hand_l=(180, 420, 90), hand_r=(-190, 470, 60),
             elbow_l=(.4, -1, -.3), elbow_r=(-.4, -1, -.3)),
        pose(gores="bleed", pelvis=(0, 210, -80), hips=turn(-46, 0), chest=turn(-56, 0), foot_l=(96, 0, 120), foot_r=(-80, 0, 90),
             prop=(-250, 40, 40), prop_way=(-1, 0, .2), prop_side=(0, .2, 1), hand_l=(230, 260, -60), hand_r=(-220, 250, -90),
             elbow_l=(.4, -1, -.3), elbow_r=(-.4, -1, -.3)),
        lying(0, 1.1, 0),
    ]


def soft(keys):
    return kit.play(RIG, pose(**AIM), keys, 4)


def others(mesh):
    ways = falls.Body(RIG, mesh, BODY, pose, props=["Gun"]).ways(REEL, soft) + [falls.turned_over(RIG, soft, dying())]
    return {3: ways, 7: falls.last_of(ways)}


def sequences():
    return {0: ("running", run()), 1: ("standing", [pose(**AIM)]), 2: ("firing", [fire(0), fire(1.0)]),
            3: ("dying", kit.play(RIG, pose(**AIM), dying(), 4)), 4: ("being hit", [pose(**HIT)]), 6: ("unused", 1),
            7: ("dead", [lying(0, 1.1, 0)] * 4),
            9: ("firing a grenade", [fire(0), fire(.0), fire(1.0)])}


def hide(p, n, ao, edge):
    """Pale skin with dark specks, darker towards the body."""
    specks = smooth(.70, .84, noise(p * .17, 8)) * .34 + smooth(.72, .84, noise(p * .30, 9)) * .22
    v = .74 + .22 * (noise(p * .02, 1) - .5) + .14 * (noise(p * [.12, .03, .12], 4) - .5) + .10 * (noise(p * .5, 3) - .5) - specks
    # The thighs are in the dark on the inside and behind.
    away = smooth(.22, -.50, n[:, 2] * .8 + n[:, 0] * np.sign(p[:, 0]) * .6) * (p[:, 1] < 470) * smooth(K[1] - 10, K[1] + 40, p[:, 1])
    return (v + .18 * (edge - .5)) * (.05 + .95 * ao ** 1.6) * (1 - .78 * away)


def carapace(p, n, ao, edge):
    """Polished, dark in the hollows, stippled like the back of a beetle."""
    dots = smooth(.60, .85, noise(p * .30, 6))
    v = .56 + .24 * (noise(p * .016, 1) - .5) + .12 * (noise(p * .06, 2) - .5) - .12 * dots + .26 * np.clip(n[:, 1], -.6, 1)
    # Scorched below the nozzles in the back.
    soot = smooth(1, .35, np.hypot((np.abs(p[:, 0]) - 52) / 34, (p[:, 1] - 534) / 62)) * (p[:, 2] < -110)
    soot = np.maximum(soot, smooth(4, 1, np.minimum(bore(1)(p), bore(-1)(p))))
    return (v + .62 * np.clip(edge - .45, 0, 1)) * (.03 + .97 * ao ** 2.0) * (1 - .92 * soot)


def pitted(p, n, ao, edge):
    """Cast, stony metal."""
    pits = smooth(.66, .84, noise(p * .24, 5))
    v = .44 + .30 * (noise(p * .025, 1) - .5) + .20 * (noise(p * .3, 3) - .5) - .10 * pits + .26 * n[:, 2]
    front = smooth(.35, .9, n[:, 1])  # black when it points at you
    return (v + .55 * np.clip(edge - .45, 0, 1)) * (.05 + .95 * ao ** 1.5) * (1 - .75 * front)


def pearl(p, n, ao, edge):
    return (.66 + .10 * n[:, 1] + .08 * (noise(p * .04, 2) - .5)) * (.25 + .75 * ao)


def nozzle(p, n, ao, edge):
    """Bare metal, black inside, bright along the upper edge."""
    along = (p - VENT * [1, 1, 1])[:, 1:] @ BLOW[1:]
    inside = smooth(-.1, .5, -np.sum((p - VENT * np.stack([np.sign(p[:, 0]), *np.ones((2, len(p)))], 1) - along[:, None] * BLOW) * n, 1) / 30)
    return (.05 + .42 * smooth(.2, 1, n[:, 1]) + .1 * (noise(p * .2, 3) - .5)) * (1 - inside * smooth(34, 28, along))


def glass(p, n, ao, edge):
    """Black, with the sky mirrored softly in its crown."""
    return .02 + .42 * smooth(.78, 1.0, n @ unit([0, .80, .60])) ** 1.5


def shimmer(p, n, ao, edge):
    """The face, mostly lost in the dark."""
    return .34 * smooth(.2, 1.1, features(p)) * (.8 + .5 * noise(p * .2, 4))


def fire_skin(p, n, ao, edge):
    return .62 + .7 * (noise(p * .09, 3) - .5)


MATERIALS = [
    Material(9, hide, gloss=.16, relief=.12),
    Material(7, carapace, gloss=lambda v: .42 + .30 * v, relief=.3),
    Material(3, kit.level(kit.eye, 0, .34), glow=.25, gloss=.68, relief=0),
    Material(0, kit.level(pitted, .06, .92), gloss=.45, relief=.1),
    Material(0, pearl, gloss=.9, relief=.2),
    Material(6, kit.level(kit.eye, .2, .9), glow=.08, gloss=.9, relief=0),
    Material(6, kit.level(kit.wet, 0, .72), gloss=.6),
    Material([[(255, 170, 0), (255, 225, 20), (255, 250, 130)]] * 3, fire_skin, glow=1.0, gloss=.1),
    Material(0, glass, gloss=.68, relief=0),
    Material(0, nozzle, gloss=.45, relief=.2),
    Material(7, shimmer, gloss=.35, relief=0),
]

if __name__ == "__main__":
    Creature("trooper", "The Pfhor trooper", 8, RIG, parts, sequences(), MATERIALS, others=others, scale=1.02,
             stays="The grenade (5) and the blood splash (8) stay sprites.", detail=1.25,
             flash=(MUZZLE, (2.5, 1.7, .12), 360)).main()
