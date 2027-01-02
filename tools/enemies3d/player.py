"""The player as others see them, modelled after the sprites (Shapes collection 6).

The game draws a player as two objects, legs and a torso that holds a gun, each with
its own sequences, and one whole body when they die. So these are two models from one
body: "player" (the legs, and the deaths) and "player-torso" (every gun).
"""
import sys

import numpy as np

import falls
import inhand
import kit
import sdf
from kit import A, Burst, Creature, Material, chain, loft_y, noise, scatter, smooth, tear, tube
from people import Figure, Poses, bursting, falling, leather, ribs, ruin, spray
from rig import Part, aim, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

(SUIT, BLACK, TEAM, BOOT, SKIN, VISOR, BADGE, GORE, FLASH, BONE, PALM, STEEL, DARK, SKULL, TAPE, PLATE) = range(16)

# Each gun lies apart from the body and from the others in the rest pose. It points along +y,
# its top is +z and the right hand's side +x; its handle is at the origin.
GUNS = ("Magnum", "Magnum2", "Fusion", "Rifle", "Rocket", "Flamer", "Alien", "Shotgn", "Shotgn2", "Smg", "Skull")
LIES = {name: A([440.0 + 260 * (i % 3), -760.0 + 560 * (i // 3), 0]) for i, name in enumerate(GUNS)}
FLASH_AT = A([-800.0, 400, 0])
BASE = (0.0, 509.0, -5.0)  # the chest's joint: the bone Breast is the chest without the waist, to leave out of the legs
BURST = Burst("Flash", 12, FLASH_AT, forward=-.1)
INSIDE = ("Ribs", "Spray0", "Spray1", "Spray2")  # what only a death brings out


class Player(Figure):
    """Both hands closed into fists: the player also fights without a gun."""
    CURL = {"R": {1: (0, 26, 34), 2: (58, 80, 48), 3: (66, 86, 52), 4: (70, 88, 54), 5: (74, 88, 54)}, "thumbR": (.75, .1, .65),
            "L": {1: (0, 26, 34), 2: (58, 80, 48), 3: (66, 86, 52), 4: (70, 88, 54), 5: (74, 88, 54)}, "thumbL": (.75, .1, .65)}


WHO = Player({name: (None, tuple(at)) for name, at in LIES.items()} | {"Muzzle": (None, tuple(FLASH_AT))} | BURST.bones("Muzzle")
             | {"Tank": ("Chest", (0, 590, -70)), "Breast": ("Chest", tuple(BASE)), "IndexR": ("Chest", (-274, 428, 24)), "IndexL": ("Chest", (274, 428, 24))} | {f"Spray{i}": (None, (0, 0, 0)) for i in range(3)})
RIG, ARM = WHO.rig, WHO.arm
K, S, E, W = (WHO.human.joint[n + "L"] for n in ("Shin", "UArm", "LArm", "Hand"))
HEAD = A([0, 768.0, 14])


def upward(*bones):
    """How the body hangs on its bones, with everything on the chest on Breast."""
    f = WHO.human.hang(*bones) if bones else WHO.hang

    def hang(p):
        first, second, share = f(p)
        swap = lambda names: ["Breast" if n == "Chest" else n for n in names]
        return swap(first), swap(second), share
    return hang


def pointing(hang, side):
    """A hand with its first finger on a bone of its own, which can spread from the others or reach for a trigger."""
    j = WHO.human.joint

    def near(p, *names):
        ends = [j[n + side] for n in names]
        return np.min([np.linalg.norm(p - a - np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a), axis=1) for a, b in zip(ends, ends[1:])], axis=0)

    def bones(p):
        first, second, share = hang(p)
        on = smooth(-2, 3, near(p, "Hand", "31", "32", "33") - near(p, "21", "22", "23")) * smooth(-2, 4, near(p, "Hand", "11", "12", "13") - near(p, "21", "22", "23"))
        out = [(a, b, s) if w < .01 else ("Hand" + side, "Index" + side, w) for a, b, s, w in zip(first, second, share, on)]
        return [o[0] for o in out], [o[1] for o in out], A([o[2] for o in out], float)
    return bones


# ---- the suit: one piece from the fingers to the boots ----

def outside(p):
    """Beside the body, on an arm."""
    return np.abs(p[:, 0]) - 118 + .4 * np.clip(p[:, 1] - 600, 0, 60)


def legs():
    # The top runs up inside the chest plate, which hides where the two models meet.
    seat = union(WHO.suit(), ellipsoid((22, 18, 20), (0, 394, -12)), k=14)
    return both(lambda p: seat(p) + 5 * smooth(536, 552, p[:, 1]), lambda p: p[:, 1] - 580, outside)


def stripe():
    """The player's colour, down the outside of each leg to the boot."""
    middle = lambda p: p[:, 2] - 9 - 8 * smooth(300, 480, p[:, 1])
    return both(lambda p: WHO.loose(p) - 5.6, lambda p: np.abs(middle(p)) - 19, lambda p: np.abs(p[:, 1] - 380) - 128,
                lambda p: 40 + 14 * smooth(260, 400, p[:, 1]) - np.abs(p[:, 0]), outside)


def toecaps():
    foot = WHO.human.joint["FootL"][0] * 1.12
    here = lambda p: np.stack([np.abs(p[:, 0]) - foot, p[:, 1] - 20, p[:, 2] - 58], 1).astype(np.float32)
    return both(lambda p: ellipsoid((30.5, 23, 38), (0, 0, 0))(here(p)), lambda p: 48 - p[:, 2], lambda p: 13 - p[:, 1])


def under():
    """What is black: the yoke, the sides, and the arms down to the elbow."""
    arm = lambda p: np.where(np.abs(p[:, 0]) > 125, WHO.reach(p) - 12, -9)
    return both(WHO.suit(), lambda p: 545 - p[:, 1], arm)


def belly():
    """The torso's end, which goes down into the legs."""
    return both(lambda p: WHO.suit()(p) + 4.0, lambda p: np.abs(p[:, 1] - 530) - 32, outside)


def sleeves():
    """From the elbow to the wrist, a little fuller than the arm, and on over the back of the hand."""
    full = lambda p: 5.0 + 4.5 * np.exp(-((WHO.reach(p) - 34) / 34) ** 2)
    arm = both(bump(lambda p: WHO.loose(p) - full(p), WHO.folds), lambda p: 2 - WHO.reach(p), lambda p: WHO.reach(p) - 122, lambda p: 150 - np.abs(p[:, 0]))
    return arm


def back_of_hand(p):
    """Above 0 on the back of either hand."""
    q = p * A([1, 1, 1.0])
    side = np.sign(q[:, 0])
    out = np.cross(ARM, [0, 0, 1.0])
    out = out * np.sign(out[0])
    return (np.abs(q[:, 0]) - W[0]) * out[0] + (q[:, 1] - W[1]) * out[1] + 0 * side


def hand(side, back):
    glove = WHO.glove(side)
    knuckles = lambda p: (A(np.abs(p[:, 0])) - W[0]) * ARM[0] + (p[:, 1] - W[1]) * ARM[1]
    split = lambda p: np.maximum(-back_of_hand(p), knuckles(p) - 62)
    if back:
        return both(lambda p: glove(p) - 1.8, split)
    return glove


def chestplate():
    """The green shell: up to a V under the yoke in front, high between the shoulders behind."""
    top = lambda p: np.where(p[:, 2] > 18, 604 + .28 * np.abs(p[:, 0]), 662 - .35 * np.abs(p[:, 0]))
    low = lambda p: 536 + .22 * np.abs(p[:, 0]) - 18 * smooth(30, 0, np.abs(p[:, 0])) - p[:, 1]
    shape = union(lambda p: WHO.loose(p) - 7.5, ellipsoid((60, 44, 22), (0, 590, 56)), k=14)
    side = lambda p: np.abs(p[:, 0]) - 74 - .10 * (p[:, 1] - 540)
    shell = both(shape, lambda p: p[:, 1] - top(p), low, side)
    ports = [cyl(8, -80, -14, center=(0, y), r=1) for y in (560, 614)]
    return cut(shell, *ports, k=2)


def ports():
    """Two round sockets in the back, with dark middles."""
    out = []
    for y in (560, 614):
        z = -min(np.linspace(10, 80, 281), key=lambda d: abs(WHO.loose(A([[0, y, -d]]))[0] - 6.5))
        out.append(place(cut(cyl(11, -4, 3, r=1.5), cyl(6, -9, 9, r=1)), at=(0, y, z)))
    return union(*out)


def mantle():
    """A ribbed turtleneck, and pads over each shoulder from the neck to the middle of the upper arm."""
    neck = both(cone((0, 655, 0), (0, 716, 6), 50, 41), lambda p: p[:, 1] - 716 + .34 * (p[:, 2] - 6), lambda p: 658 - p[:, 1])
    around = lambda p: np.arctan2(p[:, 0], p[:, 2] - 4)
    neck = bump(neck, lambda p: (1.8 * np.abs(np.sin(around(p) * 9)) - .9) * smooth(664, 676, p[:, 1]))
    yoke = both(lambda p: WHO.loose(p) - 9, lambda p: 652 + .20 * np.abs(p[:, 0]) + 10 * smooth(30, 0, np.abs(p[:, 0])) - p[:, 1], lambda p: p[:, 2] - 14, lambda p: np.abs(p[:, 0]) - 80, lambda p: p[:, 1] - 700)
    out = []
    for k in (-1, 1):
        shape = union(place(ellipsoid((36, 60, 49)), at=(k * 104, 630, 10), rz=k * 34), cone((k * 40, 672, 2), (k * 88, 654, 8), 25, 35), k=22)
        out.append(cut(shape, place(ellipsoid((32, 70, 42)), at=(k * 98, 604, 10), rz=k * 36), k=3))
    return union(neck, yoke, *out, k=7)


def medal():
    front = np.linspace(20, 130, 441)
    z = front[np.argmax(WHO.loose(np.stack([0 * front + 50, 0 * front + 622, front], 1)) > 4.2)]
    return place(union(cyl(17, -3, 3, r=2), ellipsoid((13, 13, 6), (0, 0, 2)), k=1), at=(50, 622, z), ry=22, rx=-10)


# ---- the head ----

def shell():
    return union(ellipsoid((54, 60, 62), HEAD), loft_y([(700, 40, 46, 16), (735, 48, 56, 13), (768, 53, 61, 14)]), k=10)


def helmet():
    """Green above the visor; below it cheek pieces and a strap under the chin."""
    whole = shell()
    cap = both(lambda p: whole(p) - .6, lambda p: 797 - p[:, 1])
    seam = both(lambda p: np.abs(p[:, 0]) - 1.6, lambda p: 790 - p[:, 1], lambda p: -(whole(p) + 1.2))
    cheeks = both(lambda p: whole(p) + 1.5, lambda p: p[:, 1] - 754, lambda p: 712 - p[:, 1] + .25 * (p[:, 2] - 10), lambda p: p[:, 2] - 40)
    strap = both(lambda p: WHO.face(p) - 6, lambda p: np.abs(p[:, 1] - 699 - .08 * p[:, 2]) - 8, lambda p: 8 - p[:, 2])
    inside = both(ellipsoid((46, 80, 55), (0, 760, 14)), lambda p: p[:, 1] - 790)
    return union(cut(cap, seam, k=1.5), cut(cheeks, inside, k=2), strap, k=3)


def visor():
    """A mirrored band around the whole helmet, down to the cheekbones in front, with room for the nose."""
    whole = ellipsoid((57, 65, 63), HEAD)
    low = lambda p: 750 - 3 * smooth(30, 60, p[:, 2]) + 9 * smooth(13, 6, np.abs(p[:, 0])) * smooth(20, 50, p[:, 2]) - p[:, 1]
    return both(whole, low, lambda p: p[:, 1] - 801)


def face():
    return both(WHO.head(), lambda p: 8 - p[:, 2], lambda p: p[:, 1] - 765, lambda p: 690 - p[:, 1])


# ---- what the player holds ----

def tank():
    """On the back: two black bottles in a frame, with bright domes on top and warning stripes."""
    out = [(union(*[cone((x, 540, -76), (x, 640, -76), 33, 33) for x in (-41, 41)], box((56, 60, 13), (0, 590, -48), r=6), box((14, 58, 20), (0, 592, -78), r=5),
                  *[box((37, 5, 37), (x, y, -76), r=4) for x in (-41, 41) for y in (546, 636)], k=3), BOOT),
           (union(*[ellipsoid((23, 21, 23), (x, 676, -76)) for x in (-41, 41)], tube([(-41, 694, -76), (0, 706, -80), (41, 694, -76)], [5, 5, 5]), k=2), STEEL),
           (union(*[both(cone((x, 590, -76), (x, 591, -76), 34.6, 34.6), lambda p: np.abs(p[:, 1] - 592) - 31, lambda p: p[:, 2] + 74) for x in (-41, 41)]), TAPE),
           (union(*[chain([(x, 552, -38), (x * 1.18, 640, -34), (x * 1.15, 690, 6), (x, 654, 58), (x * .9, 580, 72)], [7, 7, 7, 7, 7], 6) for x in (-48, 48)]), BLACK),
           (tube([(52, 552, -96), (78, 420, -92), (92, 310, -10), (90, 305, 110), (74, 370, 210), (58, 466, 252)], [6.5] * 6, 6), DARK)]
    return out


def skull():
    """The ball that teams fight over."""
    dome = union(ellipsoid((44, 58, 46), (0, 0, 20)), box((27, 22, 22), (0, 42, -18), r=10), k=14)
    eyes = [ellipsoid((13, 18, 12), (x, 56, 2)) for x in (-17, 17)]
    teeth = [box((1.2, 12, 9), (x, 64, -34), r=.5) for x in range(-20, 21, 8)]
    return cut(dome, *eyes, ellipsoid((6, 12, 9), (0, 64, -13)), *teeth, k=2)


MUZZLES = dict(inhand.MUZZLES)


# ---- both models ----

def upper(scale=1.0, index=False):
    """What the torso and the dying body share. index: the first fingers can move."""
    finger = lambda side: pointing(hang, side) if index else hang
    hang, arms = WHO.hang, WHO.human.hang("LArmL", "LArmR")
    v = lambda x: x * scale
    return [
        Part(under(), BLACK, upward(), voxel=v(3.6), keep=.17),
        Part(belly(), SUIT, WHO.human.hang("Pelvis", "Chest"), voxel=v(3.8), keep=.17),
        Part(sleeves(), SUIT, arms, voxel=v(3.0), keep=.18),
        *[Part(hand(s, False), PALM, finger(s), voxel=1.7, keep=.17) for s in "LR"],
        *[Part(hand(s, True), SUIT, finger(s), voxel=1.9, keep=.18) for s in "LR"],
        Part(chestplate(), SUIT, "Breast", voxel=v(3.4), keep=.18),
        Part(ports(), STEEL, "Breast", voxel=2.0, keep=.2),
        Part(mantle(), TEAM, "Breast", voxel=v(2.8), keep=.17),
        Part(medal(), BADGE, "Breast", voxel=2.0, keep=.22),
        Part(helmet(), PLATE, "Head", voxel=2.4, keep=.17),
        Part(visor(), VISOR, "Head", voxel=1.9, keep=.13, hard=40),
        Part(face(), SKIN, "Head", voxel=1.3, keep=.15, fine=2.4, scene=False),
    ]


def lower(scale=1.0):
    hang = WHO.hang
    v = lambda x: x * scale
    return [
        Part(legs(), SUIT, WHO.human.hang("Chest", "Pelvis", *(b + s for b in ("Thigh", "Shin", "Foot") for s in "LR")), voxel=v(3.4), keep=.2),
        Part(stripe(), TEAM, hang, voxel=v(2.8), keep=.22),
        Part(WHO.boots(knee=30, top=230), BOOT, hang, voxel=v(3.0), keep=.2),
        Part(WHO.buckles(), STEEL, hang, voxel=1.9, keep=.26),
        Part(toecaps(), DARK, WHO.human.hang("FootL", "FootR"), voxel=2.6, keep=.22),
    ]


def body_parts():
    return [
        *lower(1.1), *upper(1.15),
        *[Part(spray(i), GORE, f"Spray{i}", voxel=4.4, keep=.17, scene=False) for i in range(3)],
        *kit.gore((0, 590, 10), .7, GORE, pool=(kit.stains(1.1), GORE)),
        Part(ribs(), BONE, "Ribs", voxel=3.8, keep=.18, scene=False),
    ]


def moved(f, at):
    out = place(f, at=at)
    out.haste = getattr(f, "haste", sdf.HASTE)
    return out


def torso_parts():
    out = upper(1.0, index=True)
    for name, gun in inhand.TAKEN.items():
        for i, (f, *_, v, keep, fine) in enumerate(gun.parts()):
            if callable(f):
                out.append(Part(moved(f, LIES[name]), FIRST[gun] + i, name, voxel=v, keep=keep, hard=38, fine=fine))
            else:  # a mesh
                out.append(Part((f[0] + LIES[name].astype(np.float32), *f[1:]), FIRST[gun] + i, name, scene=False))
    out.append(Part(place(skull(), at=LIES["Skull"]), SKULL, "Skull", voxel=2.6, keep=.15))
    out += [Part(f, m, "Tank", voxel=3.2, keep=.12, scene=False) for f, m in tank()]
    return out + BURST.parts(FLASH, 40, 9, voxel=3, keep=.2)


# ---- poses ----

STAND = dict(pelvis=(0, 434, -26), foot_l=(76, 0, 4), foot_r=(-76, 0, -14), toes_l=turn(0, 20), toes_r=turn(0, -18), knee_l=(.3, 0, 1), knee_r=(-.3, 0, 1),
             elbow_l=(.45, -1, -.35), elbow_r=(-.45, -1, -.35))
UP, OUT = dict(prop_side=(0, .45, -.9)), dict(prop_way=(0, 0, 1), prop_side=(0, 1, 0))

# How a hand closes around a handle (reaches forward, down the handle) or holds a barrel from below.
GRIP_R = ((0, 1, 0), (-1, 0, 0), (0, -6, -3), (0, .2, 1))
GRIP_L = ((0, 1, 0), (1, 0, 0), (0, -6, -3), (0, .2, 1))
below_r = lambda y, z=0: ((-1, .25, .2), (0, 0, 1), (0, y, z), (0, 1, 0))
def around(gun, side, at=None, way=None, nudge=(0, 10, 0)):
    """A hand closed around a handle of a borrowed gun: its own, or the one at this spot of its picture."""
    where = A(gun.spot(*at) if at else inhand.HANDLE, float) + nudge
    return ((0, 1, 0), (-1 if side == "r" else 1, 0, 0), tuple(where), tuple(gun.up(*way) if way else gun.way))


SIDE_L = dict(hand_l=(112, 470, 92), elbow_l=(.35, -.6, -1))
SIDE_R = dict(hand_r=(-112, 470, 92), elbow_r=(-.35, -.6, -1))


def held(guns, bare=False, flash=None, tank=False, **body):
    """guns: {name: dict(prop=, prop_way=, prop_side=, l=hold or None, r=hold or None)}
    index: how far the first finger of the right hand is spread from the others; trigger: how far the left hand's one
    reaches forward, and how much it straightens
    bare: only place the hands, as if they held these, and leave the guns out."""
    body = {**STAND, **body}
    world, spread = None, max([g.get("index", 0) for g in guns.values()], default=0)
    reach, straight = next((g["trigger"] for g in guns.values() if "trigger" in g), (0, 0))
    if guns:  # a free hand is a loose fist, as if around a bar
        for side, grip in (("l", GRIP_L), ("r", GRIP_R)):
            if "hand_" + side in body:
                guns = {**guns, "~" + side: {side: grip, "prop": body["hand_" + side], "prop_way": (0, -.35, 1), "prop_side": (0, 1, .35)}}
    for name, g in guns.items():
        g = {k: v for k, v in g.items() if k not in ("index", "trigger")}
        l, r = g.pop("l", None), g.pop("r", None)
        turned = aim([0, 1, 0], [0, 0, 1], unit(g["prop_way"]), g["prop_side"])
        hold = {}
        for side, h in (("l", l), ("r", r)):
            if h:
                hold |= {"grip_" + side: 0, "hold_" + side: (turned @ unit(h[0]), turned @ A(h[1], float), h[2], h[3]), "hand_" + side: None}
        free = {"hand_l": (112, 470, 92), "hand_r": (-112, 470, 92)}
        w = WHO.body.pose(RIG, **{**free, **body, **g, **hold})
        gun = w.pop("Gun")
        if world is None:
            world = w
        else:
            for side, h in (("L", l), ("R", r)):
                if h:
                    world |= {n + side: w[n + side] for n in ("UArm", "LArm", "Hand")}
        if name in GUNS:
            world[name] = gun
    if world is None:
        world = WHO.body.pose(RIG, **{"hand_l": (112, 470, 92), "hand_r": (-112, 470, 92), "prop": (0, 0, 0), **body})
    world["Gun"] = kit.AWAY
    kit.carry(RIG, world, "Breast")
    for name in GUNS:
        if bare or name not in guns:
            world[name] = kit.AWAY
    if tank:
        kit.carry(RIG, world, "Tank")
    else:
        world["Tank"] = kit.AWAY
    world["Muzzle"] = kit.AWAY
    if flash:
        name, strength = flash
        r, at = world[name]
        world["Muzzle"] = (r, at + r @ A(MUZZLES[name], float))
        BURST.place(RIG, world, strength, 12)
    else:
        BURST.place(RIG, world, 0, 0)
    for side, far, bend in (("R", (0, 0, spread), 0), ("L", (0, -reach, 0), straight)):
        if "Index" + side not in RIG.joint:             # the first game's player (player1.py) has stiff hands
            continue
        r, at = world["Hand" + side]
        world["Index" + side] = (r @ turn(roll=bend), at + r @ (RIG.joint["Index" + side] - RIG.joint["Hand" + side] + far))
    kit.put_away(RIG, world, *INSIDE)
    scatter(RIG, world, None)
    return world


def torso(w):
    """Only what is above the belt."""
    kit.put_away(RIG, w, "ThighL", "ThighR")
    return w


def only_legs(w):
    kit.put_away(RIG, w, "Breast", "Head", "UArmL", "UArmR")
    return w


def shots(guns, at, ticks, kick, name=None, flash=1.0, lean=1.0, every=None, lit=1, **body):
    """One pose a tick from the shot on: the recoil throws the gun up and back, through the
    arms into the shoulders, and they settle. at: the ticks at which it goes off; lit: for how many more it flashes."""
    out = []
    for t in range(ticks + 1):
        since = min([t - a for a in at if t >= a], default=99)
        push = float(kit.smooth(-.6, 1.4, since) * np.exp(-max(since - 1.4, 0) / 4.5)) * kick
        now = {}
        for n, g in guns.items():
            g = {**g}
            g["prop"] = A(g["prop"], float) + A([0, 20, -34]) * push
            g["prop_way"] = unit(g["prop_way"]) + A([0, .30, 0]) * push
            now[n] = g
        own = dict(body)
        own["chest"] = turn(-6 * push * lean) @ body.get("chest", turn())
        own["head"] = turn(-3 * push * lean) @ body.get("head", turn())
        fire = (name or next(iter(guns)), flash) if name is not False and since <= lit else None
        out.append(torso(held(now, flash=fire, **own)))
    return out


def sequences_torso():
    right, left = dict(r=GRIP_R), dict(l=GRIP_L)
    chest = lambda yaw=0, lean=0: dict(chest=turn(lean, yaw), head=turn(0, yaw * .2))
    def one_hand(gun):
        """Raised beside the face in either hand, aimed in the right hand, and aimed two at a time."""
        up = {"r": around(gun, "r"), "prop": (-82, 640, 142), "prop_way": (.02, .86, .50), **UP}
        out = {"r": around(gun, "r"), "prop": (-62, 588, 262), **OUT}
        other = dict(l=around(gun, "l"))
        return up, {**other, **UP, "prop": (82, 640, 142), "prop_way": (-.02, .86, .50)}, out, {**out, "prop": (-84, 556, 236)}, {**other, **OUT, "prop": (84, 556, 236)}
    up_r, up_l, out_r, two_r, two_l = one_hand(inhand.MAGNUM)
    gun_r, gun_l, gun_out, guns_r, guns_l = one_hand(inhand.SHOTGUN)
    fusion_up = {**one_hand(inhand.FUSION)[0], "r": around(inhand.FUSION, "r", nudge=(0, 3, 0)), "index": 6}
    low = {**fusion_up, "prop": (-88, 560, 232), **OUT}
    # Long guns: the left hand has the handle, the right one carries the barrel.
    def long_gun(gun, under, up, out, **more):
        """Across the chest, and aimed from the hip; under: the spot in its picture that the right hand carries."""
        hands = dict(l=around(gun, "l"), r=below_r(*gun.spot(*under)[1:]), **more)
        return ({**hands, "prop": up, "prop_way": (-.86, .51, .06), "prop_side": (.42, .88, -.2)},
                {**hands, "prop": out, "prop_way": (-.06, 0, 1), "prop_side": (0, 1, 0)})
    rifle_up, rifle_out = long_gun(inhand.RIFLE, (46, 28), (-10, 616, 146), (66, 556, 96))
    alien_up, alien_out = long_gun(inhand.ALIEN, (50, 19.5), (-2, 612, 150), (70, 552, 100), trigger=(9, -14))
    smg_up, smg_out = long_gun(inhand.SMG, (36, 25.8), (-4, 614, 146), (66, 560, 104))
    # The launcher rests on the shoulder: the right hand has the grip and the trigger, the left one the plate before the shoulder.
    rocket_ = dict(l=around(inhand.LAUNCHER, "l"), r=around(inhand.LAUNCHER, "r", (56.4, 29.9, 2.3), (1.6, 11)),
                   prop=(118, 680, 72), prop_way=(-.03, .02, 1), prop_side=(0, 1, 0))
    flamer_ = dict(l=around(inhand.FLAMER, "l"), r=around(inhand.FLAMER, "r", (28.4, 40), (4, 13)), prop=(60, 520, 168), prop_way=(-.05, 0, 1), prop_side=(0, 1, 0))
    ball = dict(r=((-.2, .4, -.3), (0, 0, 1), (0, -4, -34), (1, 0, 0)), prop=(-96, 684, 150), prop_way=(0, 0, 1), prop_side=(0, 1, 0))
    guard = dict(elbow_l=(.6, -1, -.1), elbow_r=(-.7, -1, -.1), head=turn(0, -2))

    def fists(at=(-34, 600, 150), roll=.35, body=turn(4, -10)):
        hands = {"Magnum": {**right, "prop": at, "prop_way": (.3, .1, 1), "prop_side": (roll, 1, 0)},
                 "Magnum2": {**left, "prop": (84, 584, 206), "prop_way": (-.3, .15, 1), "prop_side": (-.35, 1, 0)}}
        return torso(held(hands, bare=True, chest=body, **guard))

    def punch():
        out = []
        for t in range(19):
            far = float(kit.smooth(0, 4, t) * kit.smooth(14, 6, t))
            to = kit.between(dict(h=(-34, 600, 150), c=turn(4, -10), k=.35), dict(h=(6, 652, 318), c=turn(8, 26), k=1.2), far)
            out.append(fists(tuple(to["h"]), to["k"], to["c"]))
        return out

    one = lambda guns, **body: [torso(held(guns, **body))]
    hum = [torso(held({"Fusion": {**low, "prop": A(low["prop"]) + A([1.6 * np.sin(t * 2.1), 1.6 * np.sin(t * 3.3), 0])}}, **{**SIDE_L, **chest(6)})) for t in range(11)]
    return {
        3: ("pistol idle", one({"Magnum": up_r}, **SIDE_L)),
        4: ("pistol firing", shots({"Magnum": out_r}, [0], 16, 1.0, **SIDE_L, **chest(14))),
        1: ("fist idle", [fists()]), 2: ("fist firing", punch()),
        5: ("two pistols idle", one({"Magnum": up_r, "Magnum2": up_l})),
        6: ("two pistols firing", shots({"Magnum": two_r, "Magnum2": two_l}, [0, 8], 16, .9, name="Magnum2")),
        20: ("fusion idle", one({"Fusion": fusion_up}, **SIDE_L)), 21: ("fusion charged", hum),
        22: ("fusion firing", shots({"Fusion": low}, [0], 8, .9, **SIDE_L, **chest(6))),
        26: ("rifle idle", one({"Rifle": rifle_up}, **chest(-8))),
        27: ("rifle firing", shots({"Rifle": rifle_out}, [0], 4, .35, **chest(-14))),
        14: ("rockets idle", one({"Rocket": rocket_}, **chest(8))),
        15: ("rockets firing", shots({"Rocket": rocket_}, [0], 10, .28, **chest(8))),
        12: ("flamethrower idle", one({"Flamer": flamer_}, tank=True, **chest(-6))),
        13: ("flamethrower firing", shots({"Flamer": flamer_}, [0, 2, 4, 6, 8], 10, .25, tank=True, **chest(-6))),
        31: ("alien weapon idle", one({"Alien": alien_up}, **chest(-8))),
        32: ("alien weapon firing", shots({"Alien": alien_out}, [0], 4, .35, **chest(-14))),
        16: ("shotgun idle", one({"Shotgn": gun_r}, **SIDE_L)),
        17: ("shotgun firing", shots({"Shotgn": gun_out}, [0], 15, 1.5, **SIDE_L, **chest(14))),
        18: ("two shotguns", one({"Shotgn": gun_r, "Shotgn2": gun_l})),
        19: ("two shotguns firing", shots({"Shotgn": guns_r, "Shotgn2": guns_l}, [0, 12], 24, 1.4, name="Shotgn2")),
        33: ("submachine gun idle", one({"Smg": smg_up}, **chest(-8))),
        34: ("submachine gun firing", shots({"Smg": smg_out}, [0, 5, 10, 15], 20, .35, **chest(-14))),
        28: ("carrying the ball", one({"Skull": ball}, **SIDE_L)),
    }


def pose(gores=None, apart=(), prop=None, prop_way=None, **body):
    w = held({}, **{k: v for k, v in body.items() if k not in ("prop_side", "grip_l", "grip_r")})
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


def remains():
    w = pose(**Poses.human_lying(0, .3))
    kit.strew(RIG, w, 0, .86)
    ruin(RIG, w, 0, kept=())
    return w


def die(keys):
    out = kit.play(RIG, pose(**{**STAND, "hand_l": (112, 520, 110), "hand_r": (-112, 520, 110)}), keys, 3)
    for i, w in enumerate(out[1:], 1):
        r, at = w["Chest"]
        tick = i * 18 / (len(out) - 1)
        if tick < 15:
            w[f"Spray{(tick > 4) + (tick > 9)}"] = (turn(), at + r @ A([0, 80, 52]) + [0, 0, 14])
    return out


def strides(size):
    """The legs' stride: two steps in eight poses, and back to the first."""
    keys = Poses.stride()
    out = []
    still = dict(foot_l=A([30.0, 0, 0]), foot_r=A([-30.0, 0, 0]))
    for legs in keys + keys[:1]:
        legs = {k: A(v, float) if not k.startswith("toes") else v for k, v in legs.items()}
        for k in ("foot_l", "foot_r"):
            legs[k] = still[k] + (legs[k] - still[k]) * A([1, size, size])
        legs["pelvis"] = (0, 430 - (436 - legs["pelvis"][1]) * size, -26)
        out.append(legs)
    # Halfway poses, so that knees bend as they pass.
    full = []
    for a, b in zip(out, out[1:]):
        full += [a, kit.between(a, b, .5)]
    # The waist ends where the other model's chest is, however the hips move below it.
    chest, poses = pose()["Chest"], []
    for legs in full + out[-1:]:
        w = only_legs(pose(hips=turn(4 * size), **legs))
        w["Chest"] = chest
        poses.append(w)
    return poses


def fall():
    return falling(pose, [((0, 0, 0), (0, 1, 0))] * 5, Poses.human_lying())


def others_body(mesh):
    ways = falls.Body(RIG, mesh, WHO.body, pose, loose=["Spray", "Ribs"]).ways(Poses.REEL, die) + [falls.turned_over(RIG, die, fall())]
    burst = falls.scattered(RIG, sequences_body()[9][1])
    return {8: ways, 10: falls.last_of(ways), 9: burst, 11: falls.last_of(burst)}


def sequences_body():
    down = die(fall())
    burst = die(bursting(RIG, pose, remains(), kept=()))
    slide = dict(pelvis=(0, 418, -40), foot_l=(64, 0, 78), foot_r=(-66, 0, -60), toes_l=turn(-10, 8), toes_r=turn(18, -12), hips=turn(-6))
    fly = dict(pelvis=(0, 440, -26), foot_l=(56, 92, 46), foot_r=(-56, 40, -66), toes_l=turn(18, 6), toes_r=turn(42, -6))
    return {7: ("standing", [only_legs(pose())]), 0: ("running", strides(1.12)), 25: ("walking", strides(.68)),
            23: ("in the air", [only_legs(pose(**fly))]), 24: ("sliding", [only_legs(pose(**slide))]),
            8: ("dying", down), 9: ("dying (hard)", burst), 10: ("dead", [down[-1]] * 4), 11: ("dead (hard)", [burst[-1]] * 2)}


# ---- surfaces ----

def weave(p, n, ao, edge):
    """The suit: dark green, mottled, in a close weave."""
    v = WHO.cloth(p, n, ao, edge)
    return v * (.80 + .50 * noise(p * .035, 31)) - .02


def enamel(p, n, ao, edge):
    v = .44 + .16 * (noise(p * .04, 1) - .5) + .06 * (noise(p * .35, 2) - .5)
    return (v + .35 * np.clip(edge - .45, 0, 1)) * (.3 + .7 * ao)


def quilt(p, n, ao, edge):
    """Woven, in the player's colour."""
    v = .62 + .10 * (noise(p * .03, 1) - .5) + .06 * np.sin((p[:, 0] + p[:, 1]) * 1.7) + .06 * (noise(p * .4, 3) - .5)
    return (v + .3 * np.clip(edge - .45, 0, 1)) * (.25 + .75 * ao ** 1.2)


def mirror(p, n, ao, edge):
    return .34 + .05 * (noise(p * .02, 1) - .5)


def tape(p, n, ao, edge):
    """Slanting stripes, yellow and black."""
    return np.where(np.sin((p[:, 1] + p[:, 0] * .8 + p[:, 2]) * .30) > 0, .92, .06) * (.5 + .5 * ao)


SKIN_TONES, lay_skin, SKIN_LIES = inhand.items.inks([[(20, 10, 8), (76, 42, 32), (134, 82, 62), (178, 118, 90), (210, 154, 122), (234, 190, 160)]],
                                                    [[(30, 10, 9), (82, 40, 32), (138, 76, 61), (184, 110, 88)]])


def bare(p, n, ao, edge):
    """The part of the face that shows: skin, and lips with a bow in the upper one."""
    x, y = np.abs(p[:, 0]), p[:, 1] - WHO.eye[1] - WHO.lips
    v = WHO.skin(p, n, ao, edge)
    full = np.sqrt(np.clip(1 - (x / 13.5) ** 2, 0, 1))
    upper = (3.2 - 1.0 * np.exp(-(x / 2.2) ** 2)) * full
    lips = (y < upper) & (y > -4.2 * full) & (p[:, 2] > 50)
    return np.where(lips, lay_skin(1, v + .04), lay_skin(0, v))


FIRE = [[(230, 90, 0), (255, 190, 20), (255, 245, 150)]] * 8

MATERIALS = [
    Material(8, weave, gloss=.16, relief=.35, grain=.08),
    Material(0, kit.level(WHO.cloth, 0, .34), gloss=.22, relief=.35, grain=.1),
    Material(10, quilt, gloss=.24, relief=.4, grain=.15),
    Material(0, kit.level(leather, 0, .55), gloss=.42, relief=.45, grain=.3),
    Material(SKIN_TONES * 8, bare, glow=kit.HUMAN, gloss=.25, relief=.12, grain=.05, inks=SKIN_LIES),
    Material(0, mirror, glow=kit.HUMAN, gloss=.92, relief=0, grain=0),
    Material(1, kit.level(kit.metal, .55, .98), gloss=.6, relief=.3, grain=.3),
    Material([kit.BLOOD["red"]] * 8, kit.level(kit.wet, .1, .9), gloss=.7),
    Material(FIRE, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
    Material([[(8, 4, 3), (38, 20, 16), (72, 40, 32), (110, 70, 58)]] * 8, leather, gloss=.3, relief=.4, grain=.25),
    Material(0, kit.level(kit.metal, .22, .74), gloss=.6, relief=.2, grain=.35),
    Material(0, kit.level(kit.metal, .03, .34), gloss=.5, relief=.5),
    Material(7, kit.horn, gloss=.35),
    Material([[(8, 8, 8), (120, 100, 5), (240, 210, 20)]] * 8, tape, gloss=.4, relief=0),
    Material(8, enamel, gloss=.45, relief=.35, grain=.4),
]


def at_gun(names, p):
    """Points of the rest pose as seen from the gun that they are on, which is one of these."""
    at = A([LIES[n] for n in names])
    return p - at[np.argmin(((p[:, None] - at) ** 2).sum(2), axis=1)]


TAKEN, FIRST = inhand.materials([n for n in GUNS if n in inhand.TAKEN], at_gun)
FIRST = {gun: k + len(MATERIALS) for gun, k in FIRST.items()}

if __name__ == "__main__":
    # player.py [legs | torso] [what Creature.main() takes]
    only = [sys.argv.pop(1)] if sys.argv[1:2] in (["legs"], ["torso"]) else ["legs", "torso"]
    detail = sdf.DETAIL
    if "legs" in only:
        Creature("player", "The player's legs, and the player dying,", 6, RIG, body_parts, sequences_body(), MATERIALS, scale=1.06, others=others_body).main()
    sdf.DETAIL = detail
    if "torso" in only:
        Creature("player-torso", "The player from the belt up, with every gun,", 6, RIG, torso_parts, sequences_torso(), MATERIALS + TAKEN, scale=1.06,
                 stays="The ball by itself (29) and the hand that holds it (30) stay sprites.",
                 flash=(BURST, (1.4, 1.0, .35), 230)).main()
