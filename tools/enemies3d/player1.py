"""The first game's player as others see them (its Shapes collection 6).

The game draws legs and a torso that holds a gun, each with its own sequences, and one
whole body when they die: so these are two models, "player1" and "player1-torso", as in
player.py, where the ways to hold a gun come from. The death is the crew's (crew1.py).
"""
import sys

import numpy as np

import crew1 as crew
import falls
import kit
import player as later
import sdf
from kit import A, Burst, Creature, Material, chain, loft_y, noise, smooth, tube
from people import Figure, leather, ribs
from rig import Part, Skeleton, turn
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

(SUIT, BLACK, TEAM, SHIN, SKIN, VISOR, BADGE, GORE, FLASH, BONE, PALM, STEEL, DARK, PALE, WOOD, ALIEN, TEAL, RED, TAPE, GUT, PLATE, SILVER, BLUE, EMBER, WOUND, LEATHER) = range(26)

# The guns that lie in a hand: apart from the body in the rest pose, along +y with the top at +z and the handle at the origin.
GUNS = ("Magnum", "Fusion", "Rifle", "Rocket", "Flamer")
LIES = {name: A([480.0 + 330 * (i % 3), -760.0 + 620 * (i // 3), 0]) for i, name in enumerate(GUNS)}
FLASH_AT, BLUE_AT, EMBER_AT = A([-800.0, 400, 0]), A([-800.0, 0, 0]), A([-800.0, -300, 0])
BURST = Burst("Flash", 12, FLASH_AT, forward=-.1)
WORN = ("Tank", "Alien")  # these hang on the body
STEELS = {"Knuck": "HandL", "Cuff": "LArmL"}  # what the left fist strikes with


class Player(Figure):
    CURL = {k: ({**v, 1: (12, 42, 46)} if k in "LR" else v) for k, v in later.Player.CURL.items()}  # with the thumbs across the fingers

    def __init__(self):
        joint = Figure().human.joint
        near = lambda names: {n: (own, tuple(joint[own])) for n, own in names.items()}
        super().__init__({n: (None, tuple(at)) for n, at in LIES.items()} | {"Muzzle": (None, tuple(FLASH_AT)), "Blue": (None, tuple(BLUE_AT)), "Ember": (None, tuple(EMBER_AT))}
                         | BURST.bones("Muzzle") | near(crew.LOOSE) | near(STEELS) | {n: ("Chest", tuple(joint["Chest"])) for n in WORN}
                         | {n: (None, (0, 0, 0)) for n in crew.BLEEDS})


WHO = Player()
RIG = WHO.rig
LEG = WHO.human.joint["ShinL"][0]
side = crew.side


# ---- the suit ----

def beside(p):
    """Above 0 on an arm."""
    return np.abs(p[:, 0]) - 118 + .4 * np.clip(p[:, 1] - 600, 0, 60)


def legs():
    """Close-fitting, up into the black waist, down into the shin plates."""
    seat = union(WHO.suit(), ellipsoid((22, 18, 20), (0, 394, -12)), k=14)
    return both(lambda p: seat(p) + 6 * smooth(474, 490, p[:, 1]), lambda p: p[:, 1] - 516, lambda p: 226 - p[:, 1], beside)


def stripe():
    """The player's colour: broad, down the outside of each leg to the knee."""
    middle = lambda p: np.abs(p[:, 2] - 4 - 10 * smooth(300, 480, p[:, 1])) - 25 - 6 * smooth(330, 420, p[:, 1]) + 9 * smooth(300, 262, p[:, 1])
    return both(lambda p: WHO.loose(p) - 5.8, middle, lambda p: p[:, 1] - 500, lambda p: 264 - p[:, 1], lambda p: 34 + 14 * smooth(260, 400, p[:, 1]) - np.abs(p[:, 0]), beside)


SHINS = loft_y([(22, 38, 45, 5), (60, 35.5, 41, 1), (130, 33, 39.5, -6), (200, 32.5, 38, -4), (240, 32, 36, 2)], power=2.3)


def shins():
    """Plates around the lower legs, straight and wide over the shoe, with a ridge down the front and a rim above and below."""
    def f(p):
        q = side(p) - A([LEG, 0, 0], np.float32)
        ridge = 4.5 * np.exp(-(np.abs(q[:, 0]) / 9) ** 2) * (q[:, 2] > 0)
        seam = 2.2 * np.exp(-((q[:, 2] + 7) / 1.7) ** 2)
        rim = 2.4 * (smooth(222, 225, p[:, 1]) + smooth(33, 30, p[:, 1]))
        return SHINS(q) - ridge + seam - rim
    top = lambda p: p[:, 1] - 236 - 14 * smooth(6, 34, p[:, 2])
    hollow = lambda p: np.maximum(SHINS(side(p) - A([LEG, 0, 0], np.float32)) + 5, np.minimum(p[:, 1] - 30, 214 - p[:, 1]))
    return cut(both(f, top, lambda p: 17 - .10 * np.clip(p[:, 2], -20, 40) - p[:, 1], lambda p: 2.6 - np.abs(p[:, 0])), hollow)


def each(bone):
    """On this bone of the side where it lies."""
    def bones(p):
        own = [bone + ("L" if x > 0 else "R") for x in p[:, 0]]
        return own, own, np.zeros(len(p))
    return bones


def knees():
    """A dark band around each knee and a cap on it."""
    band = both(lambda p: WHO.loose(p) - 7, lambda p: np.abs(p[:, 1] - 246) - 24)
    cap = lambda p: ellipsoid((25, 31, 17), (0, 0, 0))(side(p) - A([LEG, 256, 33], np.float32))
    return union(band, cap, k=6)


def buckle():
    front = np.linspace(20, 130, 441)
    z = front[np.argmax(WHO.loose(np.stack([0 * front, 0 * front + 460, front], 1)) > 3.4)]
    return place(cut(union(cyl(13, -4, 3, r=2), cyl(7, 0, 6, r=2), k=1), cyl(2, 3, 9)), at=(0, 460, z), rx=6)


def under():
    """What is black: the yoke, the sides, the waist down over the hips, and the arms to the elbow."""
    arm = lambda p: np.where(np.abs(p[:, 0]) > 125, WHO.reach(p) - 12, -9)
    hem = lambda p: 482 + 5 * np.sin(p[:, 0] * .045) - p[:, 1]
    return both(lambda p: WHO.suit()(p) - 3.2 * smooth(540, 505, p[:, 1]) * (np.abs(p[:, 0]) < 118), hem, arm, lambda p: np.where(p[:, 1] < 560, beside(p), -9))


def split(p):
    """Where a body bursts: 0 the trunk, 1 the arms from the middle of the upper arm."""
    return np.where((np.abs(p[:, 0]) > 104) & (WHO.reach(p) > -58), 1, 0)


TRUNK = WHO.human.hang("Pelvis", "Chest", "UArmL", "UArmR")  # not the thighs, which the torso's own model doesn't have


def trunk_bones(p):
    one, two, share = TRUNK(p)
    to = {b: n for n, b in crew.LOOSE.items()}
    return [to.get(n, n) for n in one], [to.get(n, n) for n in two], share


ARMS = WHO.human.hang("UArmL", "LArmL", "UArmR", "LArmR")


def arm_bones(p):
    """The forearm's pull ends where the trunk's part begins, which knows only the upper arm: else the two come apart there."""
    one, two, share = ARMS(p)
    lower = np.where([n[0] == "L" for n in one], 1 - share, np.where([n[0] == "L" for n in two], share, 0))
    s = ["L" if x > 0 else "R" for x in p[:, 0]]
    return ["UArm" + k for k in s], ["LArm" + k for k in s], lower * smooth(-56, -22, WHO.reach(p))


def chestplate():
    """The green shell: under a black yoke in front; up to the collar behind."""
    x = lambda p: np.abs(p[:, 0])
    top = lambda p: np.where(p[:, 2] > 18, 634 - 6 * smooth(26, 0, x(p)), 688 - .30 * x(p))
    low = lambda p: 520 + .20 * x(p) - 8 * smooth(34, 0, x(p)) - p[:, 1]
    chest = [ellipsoid((46, 32, 14), (k * 30, 604, 63)) for k in (-1, 1)]
    shape = union(lambda p: WHO.loose(p) - 7.5, *chest, ellipsoid((44, 50, 20), (0, 560, 54)), ellipsoid((50, 74, 16), (0, 606, -36)), k=18)
    shell = both(shape, lambda p: p[:, 1] - top(p), low, lambda p: x(p) - 76 - .08 * (p[:, 1] - 540))
    # Panels: beside the belly, and beside the spine.
    line = lambda p: np.where(p[:, 2] > 0, x(p) - 44 - .22 * (p[:, 1] - 540), x(p) - 52 - .10 * (p[:, 1] - 560))
    shell = bump(shell, lambda p: -2.6 * np.exp(-(line(p) / 2.0) ** 2) * smooth(616, 604, p[:, 1]))
    return cut(shell, *[cyl(6, -90, -14, center=(0, y), r=1) for y in (572, 628)], k=2)


def mantle():
    """A ribbed turtleneck, and an oval pad on each shoulder that slopes from the neck over the upper arm."""
    neck = both(cone((0, 655, 0), (0, 716, 6), 50, 41), lambda p: p[:, 1] - 714 + .30 * (p[:, 2] - 6), lambda p: 658 - p[:, 1])
    around = lambda p: np.arctan2(p[:, 0], p[:, 2] - 4)
    neck = bump(neck, lambda p: (2.4 * np.abs(np.sin(around(p) * 7)) - 1.2) * smooth(664, 676, p[:, 1]))
    yoke = both(lambda p: WHO.loose(p) - 9, lambda p: 660 + .5 * np.abs(p[:, 0]) - p[:, 1], lambda p: np.abs(p[:, 0]) - 62, lambda p: p[:, 1] - 696)
    out = []
    for k in (-1, 1):
        shape = union(place(ellipsoid((25, 54, 45)), at=(k * 100, 650, 8), rz=k * 38), cone((k * 36, 682, -10), (k * 82, 673, 2), 17, 27), k=14)
        out.append(cut(shape, place(ellipsoid((25, 63, 39)), at=(k * 89, 627, 8), rz=k * 38), k=3))
    return union(neck, yoke, *out, k=7)


def medal():
    front = np.linspace(20, 130, 441)
    z = front[np.argmax(chestplate()(np.stack([0 * front + 60, 0 * front + 622, front], 1)) > 0)]
    return place(cut(cyl(19, -6, 4, r=2), lambda p: np.abs(np.hypot(p[:, 0], p[:, 1]) - 13) - 1.2 + 2 * (p[:, 2] < 2), k=1), at=(60, 622, z), ry=26, rx=-14)


# ---- the head ----

def HELMET(p):
    """Round above; below the middle of the band it narrows more slowly, down to the nape."""
    q = p - A([0, 764, 12.5], np.float32)
    q[:, 1] *= np.where(q[:, 1] < 0, .62, 1)
    return np.maximum(ellipsoid((61, 64, 66), (0, 0, 0))(q), 721 - p[:, 1])



def cap():
    """Green, over the mirrored band; below the face a cup over the chin, on straps from the band."""
    top = bump(both(lambda p: HELMET(p) + 1.2, lambda p: 776 - p[:, 1]), lambda p: 1.4 * (noise(p * .05, 9) - .5))
    chin = both(lambda p: WHO.face(p) - 5.5, lambda p: p[:, 1] - 721 - .16 * (p[:, 2] - 60), lambda p: 696 + .10 * p[:, 2] - p[:, 1], lambda p: 34 - p[:, 2])
    strap = both(lambda p: WHO.face(p) - 5, lambda p: np.abs(p[:, 2] - 22 - .55 * (p[:, 1] - 700)) - 8, lambda p: np.abs(p[:, 1] - 722) - 30)
    return union(top, chin, strap, k=3)


def visor():
    """A mirrored band around the whole helmet: over the eyes in front, over the ears and down to the nape behind."""
    opening = lambda p: np.maximum(p[:, 1] - 741 - 7 * np.exp(-(p[:, 0] / 13) ** 2), 26 + .2 * np.abs(p[:, 0]) - p[:, 2])
    inside = lambda p: np.maximum(WHO.face(p) - 3, p[:, 1] - 748)
    return cut(both(HELMET, lambda p: p[:, 1] - 779), opening, inside, k=1.5)


def face():
    return both(WHO.head(), lambda p: 6 - p[:, 2], lambda p: p[:, 1] - 757, lambda p: 690 - p[:, 1])


# ---- what the player holds ----

along = lambda r, low, high, x=0, z=0, edge=1.5: cyl(r, low, high, center=(x, z), r=edge, axis=1)


def magnum():
    """A revolver in a dark shroud, with a wooden fore-end and a scope."""
    shroud = union(box((9, 44, 9), (0, 86, 30), r=3), along(9.5, 122, 142, 0, 30), ellipsoid((10, 20, 21), (0, 8, 24)), k=3)
    vents = [box((12, 2, 5), (0, y, 31), r=.5) for y in (70, 80, 90, 100)]
    scope = union(along(7, 20, 116, 0, 55, 2), along(8.6, 104, 118, 0, 55, 2), along(8.6, 18, 32, 0, 55, 2), box((4, 34, 6), (0, 66, 44), r=1), k=1)
    drum = cut(along(15, 20, 48, 0, 25, 3), *[along(3.2, 26, 60, 15 * np.cos(a), 25 + 15 * np.sin(a)) for a in np.arange(6) * np.pi / 3], k=1)
    guard = cut(box((4, 15, 11), (0, 26, -2), r=3), box((7, 11, 7), (0, 26, -1), r=2))
    grip = union(place(box((8, 12, 21), r=5), at=(0, -4, -6), rx=16), place(box((8, 15, 5), r=3), at=(0, -11, -26), rx=16), k=5)
    return [(cut(shroud, along(5, 134, 150, 0, 30), *vents), DARK), (scope, SILVER), (union(drum, guard, k=1), PALE), (union(box((12, 34, 13), (0, 92, 12), r=6), grip), WOOD)]


def fusion():
    """A grey top over a teal frame that runs down in front and back to the handle."""
    top = union(box((17, 62, 15), (0, 50, 40), r=8), box((6, 50, 5), (0, 48, 55), r=2), k=3)
    frame = union(box((14.5, 56, 11), (0, 50, 22), r=4), box((13, 16, 27), (0, 88, -4), r=4), chain([(0, 90, -28), (0, 52, -34), (0, 10, -32)], [8, 6, 8], 5), place(box((9, 13, 27), r=5), at=(0, -2, -8), rx=10), k=4)
    slots = [box((20, 3.4, 3), (0, y, 38), r=.5) for y in range(6, 47, 9)]
    lights = union(*[ellipsoid((3, 3, 3), (x, -12, 38)) for x in (-9, 0, 9)])
    plates = union(box((14.2, 10, 12), (0, 88, -8), r=1.5), *[box((14.8, 11, 2), (0, 88, z), r=.8) for z in (10, 16)], ellipsoid((5, 14, 5), (0, 20, 58)))
    return [(cut(top, *slots), STEEL), (frame, TEAL), (plates, PALE), (along(10, 104, 118, 0, 38, 2), DARK), (lights, RED)]


def rifle():
    """A long dark receiver over a drum of grenade tubes in two rows, a ringed nose, and an open stock."""
    spots = [(34 * np.cos(a), 34 * np.sin(a)) for a in np.arange(6) * np.pi / 3 + np.pi / 6]
    tubes = [along(16.5, low, high, x, z, 4) for x, z in spots for low, high in ((56, 130), (142, 214))]
    hubs = union(*[along(47, y - 5, y + 5, 0, 0, 3) for y in (50, 136, 219)], along(20, 46, 224), k=2)
    receiver = union(chain([(0, -46, 34), (0, 20, 42), (0, 60, 50)], [17, 20, 18], 8), box((14, 92, 13), (0, 132, 58), r=5), box((11, 40, 9), (0, 116, 76), r=3), k=5)
    nose = union(along(15, 214, 262, 0, 56, 3), along(23, 200, 230, 0, 56, 4), along(18, 240, 249, 0, 56, 2),  # the first ring is thick (Alex)
                 along(9, 256, 286, 0, 56, 2), along(7, 214, 258, 0, 26, 2), k=1)
    stock = union(chain([(0, -36, 34), (0, -78, 26), (0, -112, 6)], [14, 14, 21], 8), box((11, 6, 34), (0, -122, 4), r=4), k=5)
    grip = union(place(box((8, 12, 28), r=5), at=(0, -4, -12), rx=14), chain([(0, 0, 24), (0, 0, 4)], [12, 10], 4), chain([(0, 10, -8), (0, 34, -14), (0, 44, 12)], [4, 4, 4], 2), k=3)
    lights = union(*[ellipsoid((3, 3, 3), (x, y, 84)) for x in (-7, 7) for y in (96, 116, 136)])
    sink = union(*[box((3, 11, 3), (x, 191, 71), r=.8) for x in (-9, 0, 9)], k=0)
    return [(sink, PALE), (union(*tubes, k=0), STEEL), (hubs, DARK), (receiver, DARK), (cut(nose, along(5, 276, 300, 0, 56)), STEEL), (stock, DARK), (grip, DARK), (lights, RED)]


def rocket():
    """Two rockets lie in a cradle, tips ahead; behind them a dark head with an eye and a jaw, and a fin on top."""
    spots = ((5, 64), (-5, 22))
    bodies = [union(cone((x, 60, z), (x, 122, z), 20, 19.5), cone((x, 122, z), (x, 170, z), 19.5, 1.5), along(20, -70, 64, x, z, 2), k=1) for x, z in spots]
    bands = [along(23.5, 84, 95, x, z, 1.5) for x, z in spots]
    bands += [both(lambda p, b=cone((x, 122, z), (x, 170, z), 23.5, 6): b(p), lambda p: np.abs(p[:, 1] - 129) - 21) for x, z in spots]
    cradle = union(box((29, 21, 50), (0, -58, 44), r=6), box((10, 84, 8), (0, 10, -2), r=4), chain([(0, -74, -4), (0, -95, -8)], [13, 11], 4), k=5)
    slots = [box((40, 3.5, 5), (0, y, z), r=1) for y in (-66, -52) for z in (14, 36, 58, 80)]
    head = union(chain([(0, -84, 42), (0, -140, 44), (0, -196, 34), (0, -236, 18)], [42, 47, 38, 12], 12), ellipsoid((28, 52, 26), (0, -160, 6)), k=10)
    jaw = lambda p: 3.4 * np.exp(-((p[:, 2] - 18 - .05 * (p[:, 1] + 160)) / 2.4) ** 2) * smooth(-150, -170, p[:, 1])
    head = bump(head, lambda p: -jaw(p) + 2.5 * np.sin(p[:, 1] * .42) * smooth(12, 4, p[:, 2]) * smooth(-128, -140, p[:, 1]))
    eyes = union(*[place(cut(cyl(17, -5, 5, r=2), cyl(11, 1, 9)), at=(k * 42, -140, 46), ry=90 * k) for k in (-1, 1)])
    fin = chain([(0, -84, 86), (0, -98, 112), (0, -116, 136)], [6, 4, 1.4], 3)
    grip = union(place(box((8, 13, 32), r=6), at=(0, -101, -28), rx=12), chain([(0, -8, 0), (30, -8, -24), (46, -8, -44)], [9, 10, 10], 4), k=0)
    ahead = lambda f: place(f, at=(0, 95, 0))
    return [(ahead(f), m) for f, m in [(union(*bodies, k=0), PALE), (union(*bands), DARK), (cut(cradle, *slots), STEEL), (head, DARK), (eyes, STEEL), (fin, PALE), (grip, WOOD),
            (union(*[ellipsoid((4, 5, 5), (k * 40, -98, 48)) for k in (-1, 1)]), RED), (both(lambda p: head(p) - .8, lambda p: np.abs(p[:, 1] + 190) - 17, lambda p: np.abs(p[:, 2] - 40) - 6), TAPE)]]


def flamer():
    """The hand unit: a pale drum around the fist, a black block with claws ahead of it, a bright rail on top."""
    block = union(box((27, 46, 27), (0, 104, 26), r=9), box((20, 58, 14), (0, 70, 48), r=5), cyl(33, 56, 72, center=(0, 2), r=4, axis=1), box((8, 14, 20), (0, 26, 32), r=3), chain([(0, 120, 4), (0, 158, 2)], [15, 9], 5), k=5)
    claws = [chain([(x, 134, 34), (x * 1.2, 166, 26), (x * .7, 190, 8)], [6, 5, 2.4], 3) for x in (-20, 20)]
    ribs_ = union(*[box((29, 3.5, 25), (0, y, 24), r=2) for y in (76, 92, 108, 124)])
    drum = union(along(32, 4, 58, 0, -4, 7), *[along(34, y, y + 6, 0, -4, 2) for y in (4, 52)], k=1)
    rail = tube([(0, 8, 56), (0, 26, 74), (0, 84, 76), (0, 116, 66)], [8, 9, 9, 7], 5)
    nozzle = union(along(9, 146, 178, 0, 26, 2), along(12, 160, 168, 0, 26, 2))
    back = lambda f: place(f, at=(0, -48, 0))
    return [(back(f), m) for f, m in [(union(block, *claws, k=3), DARK), (ribs_, DARK), (drum, PALE), (rail, PALE), (cut(nozzle, along(5.5, 166, 190, 0, 26)), STEEL), (union(ellipsoid((6, 6, 6), (0, 152, 48))), RED)]]


def tank():
    """On the back: two black bottles in a frame, with bright domes and warning stripes, a harness, and the hose that hangs down to the gun."""
    x = 51
    w = sequences_torso()[13][1][0]
    turned, at = w["Tank"]
    hose = [A(q, float) for q in ((-50, 536, -96), (-58, 440, -100), (-66, 344, -40), (-68, 312, 70), (-68, 370, 190))] + [w["Flamer"][1] + w["Flamer"][0] @ (A([0, 40, -8.0]) * SIZE["Flamer"])]
    hose = [RIG.joint["Tank"] + turned.T @ (q - at) for q in hose]
    bottle = lambda k: cone((k * x, 528, -94), (k * x, 664, -94), 41, 41)
    out = [(union(bottle(-1), bottle(1), box((74, 62, 15), (0, 600, -58), r=6), box((16, 66, 24), (0, 600, -96), r=6), *[along(44, y, y + 10, k * x, -94, 3) for k in (-1, 1) for y in (534, 646)], k=3), DARK),
           (union(*[ellipsoid((28, 28, 28), (k * x, 682, -94)) for k in (-1, 1)], tube([(-x, 704, -94), (0, 720, -92), (x, 704, -94)], [6, 6, 6]), *[ellipsoid((15, 17, 15), (k * 92, 640, -84)) for k in (-1, 1)], k=2), STEEL),
           (union(*[both(lambda p, k=k: bottle(k)(p) - 1.4, lambda p: np.abs(p[:, 1] - 590) - 30, lambda p: p[:, 2] + 88) for k in (-1, 1)]), TAPE),
           (union(*[tube([(k * 62, 560, -46), (k * 68, 650, -40), (k * 60, 706, 0), (k * 60, 676, 58), (k * 66, 590, 66), (k * 78, 548, 10)], [9] * 6, 5) for k in (-1, 1)]), BLACK),
           (union(ellipsoid((7, 8, 8), (-60, 694, 44))), RED),
           (tube(hose, [5.5] * 6, 8), PALE)]
    return out


def alien():
    """It is worn like a sleeve: a wrinkled hide over the left shoulder and arm, with a snout that has a row of teeth, a bulb behind, and a hook around the neck."""
    folds = lambda p: 4.5 * ((1 - np.abs(np.sin(p[:, 1] * .045 - p[:, 2] * .03 + 3 * noise(p * .013, 4)))) ** 2 - .4) + 3 * (noise(p * .05, 5) - .5)
    hide = union(ellipsoid((66, 86, 92), (116, 606, -30)), ellipsoid((104, 74, 34), (14, 622, -62)), ellipsoid((44, 52, 30), (-52, 640, -58)), chain([(118, 588, 30), (112, 570, 104), (106, 556, 160)], [76, 66, 52], 20), ellipsoid((40, 34, 34), (104, 548, 186)), k=26)
    hook = tube([(96, 686, -52), (40, 706, -64), (-18, 712, -52), (-54, 706, -14), (-62, 692, 26), (-60, 656, 56), (-56, 634, 62)], [34, 24, 19, 17, 16, 13, 6], 6)
    body = bump(union(hide, hook, k=16), folds)
    gap = tube([(66, 538, 206), (102, 530, 224), (140, 528, 196), (160, 528, 140)], [12, 13, 13, 9], 6)
    pits = [ellipsoid((15, 9, 14), at) for at in ((158, 628, 66), (168, 622, 36), (112, 638, 104))]
    teeth = [ellipsoid((8, 13, 8), at) for at in tube_points([(72, 540, 200), (102, 532, 214), (134, 530, 190), (152, 530, 146)], 8)]
    eyes = [ellipsoid((13, 15, 40), (172, 566, -52)), ellipsoid((7, 8, 9), (152, 600, 92))]
    return [(cut(body, gap, *pits, k=6), ALIEN), (union(*teeth, *eyes, k=0), TEAL)]


def tube_points(line, count):
    line = A(line, float)
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, far[-1], count), far, line[:, i]) for i in range(3)], 1)


def knuckles():
    """Steel over the left hand's knuckles, with studs; and the ring on the forearm that it is strapped to."""
    j, way = WHO.human.joint, WHO.arm
    row = [j[f"{f}1L"] + way * 6 for f in range(2, 6)]
    back = np.cross(way, [0, 0, 1.0])
    back = back * np.sign(back[0])
    plate = chain([row[0] + back * 5 + [0, 0, 9]] + [q + back * 6 for q in row] + [row[-1] + back * 4 - [0, 0, 8]], [6, 8, 8, 8, 8, 6], 5)
    studs = [ellipsoid((5.5, 5.5, 5.5), q + back * 9 + way * 9) for q in row]
    wrist = j["HandL"] + way * 6
    strap = both(lambda p: WHO.loose(p) - 4.5, cone(tuple(row[1] + back * 6), tuple(wrist + back * 14), 17, 15))
    ring = both(lambda p: WHO.loose(p) - 9, lambda p: np.abs(WHO.reach(p) - 78) - 7, lambda p: 150 - p[:, 0])
    return union(plate, *studs, strap, k=2), ring


SHAPES = {"Magnum": magnum, "Fusion": fusion, "Rifle": rifle, "Rocket": rocket, "Flamer": flamer}
SIZE = {"Magnum": .92, "Fusion": .95, "Rifle": .9, "Rocket": .9, "Flamer": 1.28}
MUZZLES = {n: tuple(A(at, float) * SIZE[n]) for n, at in {"Magnum": (0, 148, 30), "Fusion": (0, 122, 38), "Rifle": (0, 290, 56), "Rocket": (0, 265, 43), "Flamer": (0, 136, 26)}.items()}


# ---- both models ----

def upper(scale=1.0):
    """What the torso and the dying body share."""
    hang, arms = WHO.hang, WHO.human.hang("LArmL", "LArmR")
    v = lambda x: x * scale
    return [
        Part(under(), [BLACK, BLACK], [trunk_bones, arm_bones], voxel=v(3.6), keep=.17, split=split),
        Part(later.sleeves(), SUIT, arms, voxel=v(3.0), keep=.18),
        *[Part(later.hand(s, False), PALM, hang, voxel=1.7, keep=.16) for s in "LR"],
        *[Part(later.hand(s, True), SUIT, hang, voxel=1.9, keep=.18) for s in "LR"],
        Part(chestplate(), PLATE, "Breast", voxel=v(3.2), keep=.18),
        Part(mantle(), TEAM, "Breast", voxel=v(2.8), keep=.17),
        Part(medal(), BADGE, "Breast", voxel=2.0, keep=.22),
        Part(cap(), PLATE, "Head", voxel=2.4, keep=.18),
        Part(visor(), VISOR, "Head", voxel=2.0, keep=.13),
        Part(face(), SKIN, "Head", voxel=1.5, keep=.17, fine=1.8, scene=False),
    ]


def lower(scale=1.0):
    bones = WHO.human.hang("Pelvis", *(b + s for b in ("Thigh", "Shin", "Foot") for s in "LR"))
    v = lambda x: x * scale
    return [
        Part(legs(), SUIT, bones, voxel=v(3.4), keep=.2),
        Part(stripe(), TEAM, bones, voxel=v(2.8), keep=.22),
        Part(knees(), LEATHER, bones, voxel=v(3.0), keep=.2),
        Part(shins(), SHIN, each("Shin"), voxel=v(2.8), keep=.2),
        Part(crew.shoes(), LEATHER, each("Foot"), voxel=v(2.8), keep=.2),
        Part(buckle(), PALE, "Pelvis", voxel=1.8, keep=.24),
    ]


def soaked():
    """The shot goes through the plate: blood around both holes, with runs down to the waist."""
    shell = union(chestplate(), lambda p: WHO.loose(p) - 6)
    def ragged(p):
        front = p[:, 2] > 15
        x, y = p[:, 0] - np.where(front, 6, -8), p[:, 1] - np.where(front, 598, 612)
        a = np.arctan2(y, x)
        size = np.where(front, 1.0, .74) * (1 + .18 * np.sin(5 * a + 1) + .13 * np.sin(9 * a) + .10 * np.sin(14 * a + 2))
        runs = np.minimum.reduce([np.maximum(np.abs(x - at) / 66 - .085, (598 - long - p[:, 1]) / 66) for at, long in ((-38, 92), (-14, 116), (12, 104), (31, 122), (50, 78))])
        return 40 * np.minimum(np.hypot(x / 66, y / 58) - size, np.where(y < 0, runs, 9))
    return both(lambda p: shell(p) - 1.6, lambda p: -2.5 - shell(p), ragged, lambda p: np.abs(p[:, 0]) - 94, lambda p: 492 - p[:, 1])


def body_parts():
    red = dict(scene=False)
    return [
        *lower(1.15), *upper(1.25),
        Part(soaked(), WOUND, "Soak", voxel=3.4, keep=.22, **red),
        Part(kit.splat(1.15, rx=-90), GORE, kit.twins("Splash"), **red),
        Part(kit.splat(.85, 7, rx=-90, count=15), GORE, kit.twins("Exit"), **red),
        Part(kit.splat(1.7, 9, rx=-90), GORE, kit.twins("Burst"), **red),
        Part(crew.cough(), GORE, kit.twins("Cough"), voxel=4, keep=.22, **red),
        *[Part(crew.stump(b), GORE, crew.only(b), voxel=4, keep=.22, **red) for b in ("Pelvis", "Head", "UArmL", "UArmR")],
        Part(kit.stains(1.45), GORE, kit.twins("Puddle"), voxel=7, keep=.11, **red),
        *kit.lumps((0, 590, 10), .85, GORE, count=3),
        *[Part(place(crew.coil(3 + i), at=RIG.joint[f"Gore{3 + i}"]), GUT, f"Gore{3 + i}", voxel=5.5, keep=.2, **red) for i in range(2)],
        Part(ribs(), BONE, "Ribs", voxel=4, keep=.16, **red),
    ]


def careful(piece):
    """Thin parts of a gun would fall away if its surface were made simpler in haste."""
    piece[0].haste = 2
    return piece


def torso_parts():
    out = upper(1.05)
    for name in GUNS:
        out += [Part(place(f, at=LIES[name], scale=SIZE[name]), m, name, voxel=1.8 if m in (RED, TAPE) else 2.6 if name in ("Magnum", "Fusion") else 3.4, keep=.15) for f, m in map(careful, SHAPES[name]())]
    out += [Part(f, m, "Tank", voxel=3.4, keep=.14, scene=False) for f, m in tank()]
    out += [Part(f, m, "Alien", voxel=3.4, keep=.15, scene=False) for f, m in alien()]
    out += [Part(f, SILVER, n, voxel=1.8, keep=.2, scene=False) for f, n in zip(knuckles(), STEELS)]
    out += [Part(ellipsoid((26, 26, 26), BLUE_AT), BLUE, "Blue", voxel=4, keep=.3, scene=False), Part(ellipsoid((46, 30, 40), EMBER_AT), EMBER, "Ember", voxel=5, keep=.3, scene=False)]
    return out + BURST.parts(FLASH, 40, 9, voxel=3, keep=.2)


# ---- poses ----

STAND = dict(pelvis=(0, 406, -26), hips=turn(2, 4), chest=turn(3), head=turn(), foot_l=(84, 0, 4), foot_r=(-54, 0, -24), toes_l=turn(0, 14), toes_r=turn(0, -12), knee_l=(.12, 0, 1), knee_r=(-.52, 0, 1),
             elbow_l=(.45, -1, -.35), elbow_r=(-.45, -1, -.35))
SIDE_L = dict(hand_l=(116, 452, 72), elbow_l=(.12, -.5, -1))
SIDE_R = dict(hand_r=(-116, 452, 72), elbow_r=(-.12, -.5, -1))
BLOOD = [n for n in crew.BLEEDS]

# player.py's ways to hold guns, for this body and these guns.
later.WHO, later.RIG, later.GUNS, later.MUZZLES, later.BURST, later.STAND, later.INSIDE = WHO, RIG, GUNS, MUZZLES, BURST, STAND, ("Ribs",)
_held = later.held


def held(guns, bare=False, flash=None, tank=False, worn=None, steel=False, shine=None, **body):
    """What player.py's does, and: worn, the alien gun over the left arm; steel, on the left fist; shine, the
    glow of a shot and where it is: ("Blue" or "Ember", place, size)."""
    w = _held(guns, bare, flash, tank, **body)
    for n, bone in crew.LOOSE.items():
        w[n] = w[bone]
    for names, shown in ((("Alien",), worn), (STEELS, steel)):
        for n in names:
            if shown:
                kit.carry(RIG, w, n)
            else:
                w[n] = kit.AWAY
    for n in ("Blue", "Ember"):
        w[n] = (turn(), A(shine[1], float)) if shine and shine[0] == n else kit.AWAY
    kit.put_away(RIG, w, *BLOOD)
    return w


later.held = held


class Lit:
    """Where a glow without rays lights the body."""

    def __init__(self, name):
        self.name = name

    def lit(self, rig, world):
        at = world[self.name][1]
        return None if at[0] >= kit.AWAY[1][0] else at


def torso(w):
    """Only what is above the belt."""
    kit.put_away(RIG, w, "ThighL", "ThighR")
    return w


def only_legs(w):
    kit.put_away(RIG, w, *crew.LOOSE, "Head", "UArmL", "UArmR")
    return w


def sequences_torso():
    shots, GRIP_R, GRIP_L, below_r = later.shots, later.GRIP_R, later.GRIP_L, later.below_r
    right = dict(r=GRIP_R)
    chest = lambda yaw=0, lean=3: dict(chest=turn(lean, yaw), head=turn(0, yaw * .2))
    up = {**right, "prop": (-104, 664, 206), "prop_way": (.02, .95, .30), "prop_side": (0, .3, -.95)}
    ahead = dict(prop_way=(0, 0, 1), prop_side=(0, 1, 0))
    aim = {**right, "prop": (-76, 604, 258), **ahead}
    low = {**right, "prop": (-82, 582, 236), **ahead}
    rifle_up = dict(l=GRIP_L, r=below_r(106, -42), prop=(18, 612, 142), prop_way=(-.90, .40, .06), prop_side=(.38, .90, -.1), elbow_l=(.3, -1, -.2), elbow_r=(-.3, -1, -.1))
    rifle_out = dict(l=GRIP_L, r=below_r(110, -42), prop=(92, 552, 60), prop_way=(-.08, 0, 1), prop_side=(0, 1, 0), elbow_l=(.3, -1, -.5))
    rocket_ = dict(l=GRIP_L, r=((0, 1, 0), (-1, 0, 0), (35, 73, -32), (0, .2, 1)), elbow_r=(-.7, -1, .2), prop=(120, 662, 78), prop_way=(-.03, .02, 1), prop_side=(0, 1, 0))
    flamer_ = {**right, "prop": (-72, 520, 222), **ahead}
    guard = dict(elbow_r=(-.12, -1, -.45), head=turn(0, -2), steel=True)

    def fists(left=(84, 562, 190), right_=(-84, 548, 160), roll=-.35, body=turn(4, -8), elbow=(.12, -1, -.45)):
        """As if around two handles."""
        hands = {"Magnum": {**right, "prop": right_, "prop_way": (.35, .1, 1), "prop_side": (.6, .8, 0)},
                 "Fusion": dict(l=GRIP_L, prop=left, prop_way=(-.1, .1, 1), prop_side=(roll, 1, 0))}
        return torso(held(hands, bare=True, chest=body, elbow_l=elbow, **guard))

    one = lambda guns, **body: [torso(held(guns, **body))]
    muzzle = lambda w, name: w[name][1] + w[name][0] @ A(MUZZLES[name], float)

    def fusion_shots():
        """The recoil, with a blue glow at the muzzle in place of the flash."""
        poses = shots({"Fusion": low}, [0], 8, .9, name=False, **SIDE_L, **chest(6))
        for w in poses[:3]:
            w["Blue"] = (turn(), muzzle(w, "Fusion"))
        return poses

    FREE = {"~": {**right, "prop": SIDE_R["hand_r"], "prop_way": (0, -.35, 1), "prop_side": (0, 1, .35)}}

    def alien_shots():
        """It shudders; the teeth glow."""
        out = []
        for t in range(5):
            push = [1, .7, .35, .12, 0][t]
            w = torso(held(FREE, worn=True, chest=turn(3 - 3 * push, -6), head=turn(0, -2), hand_l=(108, 548, 150 - 10 * push), elbow_l=(.5, -.8, -.6), **SIDE_R))
            if t < 3:
                r, at = w["Alien"]
                w["Ember"] = (r, at + r @ (A([104, 534, 220.0]) - RIG.joint["Alien"]))
            out.append(w)
        return out

    hum = [torso(held({"Fusion": {**low, "prop": A(low["prop"]) + A([1.6 * np.sin(t * 2.1), 1.6 * np.sin(t * 3.3), 0])}}, **{**SIDE_L, **chest(6)})) for t in range(6)]
    for w in hum:
        w["Blue"] = (turn(), muzzle(w, "Fusion") - [0, 0, 16])
    return {
        5: ("pistol idle", one({"Magnum": up}, **SIDE_L)),
        6: ("pistol firing", shots({"Magnum": aim}, [0], 30, 1.0, lit=3, **SIDE_L, **chest(12))),
        17: ("fists idle", [fists()]),
        18: ("fists punching", [fists((14, 696, 292), (-84, 560, 140), -1.1, turn(6, -28), (.8, -.55, .1))]),
        19: ("fusion idle", one({"Fusion": up}, **SIDE_L)), 20: ("fusion charging", hum), 21: ("fusion firing", fusion_shots()),
        1: ("rifle idle", one({"Rifle": rifle_up}, **chest(-8))),
        2: ("rifle firing", shots({"Rifle": rifle_out}, [0], 4, .35, **chest(-14))),
        11: ("rockets idle", one({"Rocket": rocket_}, **chest(14))),
        12: ("rockets firing", one({"Rocket": {**rocket_, "prop": (120, 690, 58), "prop_way": (-.03, .08, 1)}}, **chest(14, -2))),
        13: ("flamethrower idle", one({"Flamer": flamer_}, tank=True, **SIDE_L, **chest(6))),
        14: ("flamethrower firing", shots({"Flamer": flamer_}, [0], 2, .25, tank=True, **SIDE_L, **chest(6))),
        15: ("alien weapon idle", one(FREE, worn=True, chest=turn(3, -6), head=turn(0, -2), hand_l=(108, 548, 150), elbow_l=(.5, -.8, -.6), **SIDE_R)),
        16: ("alien weapon firing", alien_shots()),
    }


def pose(gores=None, **body):
    w = held({}, **body)
    kit.scatter(RIG, w, gores)
    return w


def strides():
    """Flat out, as the crew runs. The waist ends where the other model's is, however the hips move below it."""
    at = lambda *a: tuple(A(a, float))
    contact = dict(foot_l=at(20, 10, 222), toes_l=turn(-14), foot_r=at(-24, 226, -334), toes_r=turn(84), knee_l=(.06, 0, 1), knee_r=(-.08, 0, 1), pelvis=at(0, 372, -26))
    passing = dict(foot_l=at(18, 0, -30), toes_l=turn(4), foot_r=at(-24, 246, -160), toes_r=turn(76), knee_l=(.06, 0, 1), knee_r=(-.1, .2, 1), pelvis=at(0, 418, -26))
    keys = [contact, passing, kit.other_side(contact), kit.other_side(passing)]
    return [only_legs(pose(hips=turn(5), **kit.between(keys[i], keys[(i + 1) % 4], u))) for i in range(4) for u in (0, .33, .67)]


def die(keys):
    return crew.bled(kit.play(RIG, pose(**{**STAND, "hand_l": (112, 520, 110), "hand_r": (-112, 520, 110)}), keys, 3))


def fall():
    return [pose(**crew.HURT), pose(**crew.THROWN), crew.fallen(pose)]


def others_body(mesh):
    """The player's other deaths, and the body that each leaves."""
    ways = falls.Body(RIG, mesh, WHO.body, pose, loose=crew.BLEEDS, on=crew.LOOSE).ways(crew.HURT, die) + [falls.turned_over(RIG, die, fall())]
    burst = falls.scattered(RIG, sequences_body()[7][1], crew.TORN)
    return {8: ways, 10: falls.last_of(ways), 7: burst, 9: falls.last_of(burst)}


def sequences_body():
    still = pose(**{**STAND, "hand_l": (112, 520, 110), "hand_r": (-112, 520, 110)})
    soft = die(fall())
    hard = crew.bled(kit.play(RIG, still, crew.dying_hard(pose, RIG), 4), hard=True)
    fly = dict(pelvis=(0, 406, -26), foot_l=(24, 40, 170), foot_r=(-26, 176, -300), toes_l=turn(28, 4), toes_r=turn(74, -4), knee_l=(.06, 0, 1), knee_r=(-.08, 0, 1), hips=turn(4))
    return {4: ("standing", [only_legs(pose())]), 0: ("running", strides()), 3: ("in the air", [only_legs(pose(**fly))]),
            8: ("dying", soft), 7: ("dying (hard)", hard), 10: ("dead", [soft[-1]] * 6), 9: ("dead (hard)", [hard[-1]] * 2)}


# ---- surfaces ----

def enamel(p, n, ao, edge):
    """The green shell: mottled, rubbed pale at its edges, lighter where it swells."""
    v = .37 + .20 * (noise(p * .05, 1) - .5) + .10 * (noise(p * .30, 2) - .5)
    return (v + .16 * np.clip(n[:, 2] * .6 + n[:, 1] * .5, -1, 1) + .4 * np.clip(edge - .45, 0, 1)) * (.25 + .75 * ao)


def padded(p, n, ao, edge):
    """In the player's colour: a smooth, faintly mottled cloth, darker below."""
    v = .43 + .10 * (noise(p * .04, 1) - .5) + .04 * (noise(p * .4, 3) - .5) + .02 * np.sin((p[:, 0] + p[:, 1]) * 1.7)
    return (v + .22 * np.clip(n[:, 1] * .7 + n[:, 2] * .3, -1, 1) + .3 * np.clip(edge - .45, 0, 1)) * (.22 + .78 * ao ** 1.2)


def brushed(p, n, ao, edge):
    """The shin plates: grey, brighter down the front and the outside."""
    v = .41 + .10 * (noise(p * [.10, .012, .10], 1) - .5) + .10 * (noise(p * .03, 2) - .5)
    return (v + .24 * np.clip(n[:, 2] + .4 * np.abs(n[:, 0]), 0, 1) + .35 * np.clip(edge - .45, 0, 1)) * (.25 + .75 * ao)


def hide(p, n, ao, edge):
    """Wet and wrinkled, nearly black in the folds."""
    v = .30 + .30 * (noise(p * .035, 1) - .5) + .10 * (noise(p * .15, 2) - .5)
    return (v + .5 * np.clip(edge - .45, 0, 1)) * (.06 + .94 * smooth(.2, .95, ao) ** 1.5)


SKIN_TONES = [[(20, 10, 6), (76, 44, 22), (128, 80, 40), (170, 114, 64), (206, 150, 98), (236, 190, 140)]] * 8
FIRE = [[(230, 90, 0), (255, 190, 20), (255, 245, 150)]] * 8
LEATHERS = [[(8, 4, 3), (38, 20, 16), (72, 40, 32), (110, 70, 58)]] * 8

MATERIALS = [
    Material(2, later.weave, gloss=.16, relief=.35, grain=.08),
    Material(0, kit.level(WHO.cloth, .02, .22), gloss=.2, relief=.35, grain=.1),
    Material(3, padded, gloss=.42, relief=.25, grain=.12),
    Material(0, brushed, gloss=.6, relief=.3, grain=.35),
    Material(SKIN_TONES, WHO.skin, glow=kit.HUMAN, gloss=.25, relief=.15, grain=.05),
    Material(0, later.mirror, gloss=.8, relief=.1, grain=.05),
    Material(1, kit.level(kit.metal, .45, .85), gloss=.45, relief=.3, grain=.3),
    Material([kit.BLOOD["red"]] * 8, kit.level(kit.wet, .1, .9), gloss=.72, relief=.4),
    Material(FIRE, kit.bright, glow=1.0, gloss=.1),
    Material(4, kit.horn, gloss=.4),
    Material(LEATHERS, leather, gloss=.3, relief=.4, grain=.25),
    Material(1, kit.level(kit.metal, .22, .74), gloss=.6, relief=.2, grain=.35),
    Material(0, kit.level(kit.metal, .02, .20), gloss=.55, relief=.5),
    Material(0, kit.level(kit.metal, .38, .86), gloss=.55, relief=.2, grain=.35),
    Material([[(20, 8, 3), (92, 44, 12), (160, 84, 22), (206, 128, 50)]] * 8, kit.level(leather, .15, .95), gloss=.45, relief=.3, grain=.3),
    Material(7, hide, gloss=.4, relief=.5, grain=.2),
    Material(8, kit.level(kit.metal, .30, .85), gloss=.6, relief=.3, grain=.3),
    Material(6, kit.level(kit.bright, .7, 1), glow=.6, gloss=.5, relief=0),
    Material([[(8, 8, 8), (120, 108, 8), (255, 231, 22)]] * 8, later.tape, gloss=.4, relief=0),
    Material(4, kit.level(kit.wet, .30, .92), gloss=.6, relief=.4),
    Material(2, enamel, gloss=.42, relief=.35, grain=.4),
    Material(1, kit.level(kit.metal, .42, .96), gloss=.65, relief=.2, grain=.35),
    Material([[(0, 60, 80), (0, 150, 190), (120, 230, 255)]] * 8, kit.bright, glow=1.0, gloss=kit.GLASS),
    Material([[(120, 40, 0), (250, 150, 30), (255, 235, 150)]] * 8, kit.bright, glow=1.0, gloss=kit.GLASS),
    Material(6, crew.opened, gloss=.72, relief=.4),
    Material(0, kit.level(leather, .04, .58), gloss=.42, relief=.45, grain=.3),
]

if __name__ == "__main__":
    # player1.py [legs | torso] [what Creature.main() takes]
    only = [sys.argv.pop(1)] if sys.argv[1:2] in (["legs"], ["torso"]) else ["legs", "torso"]
    detail = sdf.DETAIL
    if "legs" in only:
        Creature("player1", "The first game's player: the legs, and the player dying,", 6, RIG, body_parts, sequences_body(), MATERIALS, others=others_body, first=True).main()
    sdf.DETAIL = detail
    if "torso" in only:
        Creature("player1-torso", "The first game's player from the belt up, with every gun,", 6, RIG, torso_parts, sequences_torso(), MATERIALS, first=True, detail=1,
                 stays="Two sequences of a gun that is not in the game (22 and 23) stay sprites.",
                 flash=[(BURST, (1.4, 1.0, .35), 230), (Lit("Blue"), (.2, .9, 1.2), 200), (Lit("Ember"), (1.4, .8, .25), 260)]).main()
