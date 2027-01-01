"""The weapons, hands and shell casings, modelled after the original sprites.

usage: models.py OUT_DIR [NAME ...]      (see README.md for what it needs)

Each function returns the parts of one model: name -> pieces, or a flash.
How the parts are placed and move is in "web/plugins/3D Weapons/weapons.mml".
"""
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import m1_launcher_whole
from hand import FINGERS, LEATHER, Hand
from scipy import ndimage
from scipy.interpolate import PchipInterpolator
from sdf import (Material, Piece, both, box, build_part, bump, cone, cut, cyl, ellipsoid,
                 flash_quad, halo_part, loft, place, rot, slab, torus, union, write_model)

M = Material
STEEL = M((56, 60, 74), metal=.75, gloss=.62, kind=M.METAL)   # the originals' dark blue steel
DARK = M((34, 36, 42), metal=.55, gloss=.45, kind=M.METAL)
BLACK = M((13, 13, 15), metal=.2, gloss=.35, kind=M.PLAIN)
BRIGHT = M((176, 180, 188), metal=.9, gloss=.8, kind=M.METAL)
COWL = M((70, 73, 75), metal=.7, gloss=.68, kind=M.METAL)
WOOD = M((112, 52, 18), gloss=.5, kind=M.WOOD)
REDWOOD = M((92, 24, 12), gloss=.5, kind=M.WOOD)
CERAMIC = M((190, 192, 196), metal=.12, gloss=.65, kind=M.METAL)
CERAMIC_DARK = M((120, 122, 128), metal=.2, gloss=.55, kind=M.METAL)
LAUNCHER = M((92, 97, 98), metal=.55, gloss=.5, kind=M.METAL)
TEAL = M((66, 80, 92), metal=.7, gloss=.62, kind=M.METAL)
BRASS = M((196, 150, 62), metal=.95, gloss=.75, kind=M.METAL)
GLASS = M((30, 34, 38), metal=.4, gloss=1.0, kind=M.PLAIN)
MAGNUM_STEEL = M((33, 36, 50), metal=.75, gloss=.58, kind=M.METAL)   # blue-black, with a soft sheen
MAGNUM_FRAME = M((26, 27, 36), metal=.6, gloss=.5, kind=M.METAL)
MAGNUM_GREY = M((66, 69, 84), metal=.65, gloss=.55, kind=M.METAL)   # its hammer, tang and safety
MAGNUM_GRIP = M((50, 24, 19), metal=.1, gloss=.4, kind=M.LEATHER)
MAGNUM_SCOPE = M((17, 19, 24), metal=.25, gloss=.35, kind=M.PLAIN)
SHOTGUN_STEEL = M((45, 48, 63), metal=.7, gloss=.6, kind=M.METAL)
SMG_STEEL = M((70, 76, 89), metal=.7, gloss=.62, kind=M.METAL)
SMG_CAP = M((50, 55, 64), metal=.6, gloss=.42, kind=M.METAL)
SMG_SHROUD = M((31, 31, 27), metal=.1, gloss=.32, kind=M.PLAIN)
SMG_GRIP = M((24, 27, 24), metal=.05, gloss=.35, kind=M.LEATHER)
SMG_DARK = M((17, 15, 16), metal=.3, gloss=.4, kind=M.PLAIN)
CHROME = M((132, 136, 146), metal=.85, gloss=.75, kind=M.METAL)
RIFLE_COWL = M((50, 52, 53), metal=.7, gloss=.66, kind=M.METAL)
RIFLE_DARK = M((27, 29, 30), metal=.5, gloss=.45, kind=M.METAL)
RIFLE_EDGE = M((98, 100, 105), metal=.7, gloss=.55, kind=M.METAL)
RIFLE_WOOD = M((50, 26, 6), gloss=.42, kind=M.WOOD)
RIFLE_GRIP = M((44, 15, 8), gloss=.42, kind=M.WOOD)
FUSION_VIOLET = M((88, 96, 150), metal=.2, gloss=.6, kind=M.PLAIN)   # the inlay of the later games' fusion pistol
COPPER = M((134, 86, 60), metal=.9, gloss=.65, kind=M.METAL)
SHOTGUN_WOOD = M((47, 18, 10), gloss=.42, kind=M.WOOD)
SCOPE_DARK = M((42, 18, 15), metal=.3, gloss=.4, kind=M.PLAIN)      # the scope's reddish-brown rim and knob
SCOPE_RING = M((74, 20, 18), metal=.3, gloss=.45, kind=M.PLAIN)   # red eyepiece ring of the original magnum
# Alex: the player wears "an entire suit", with no separate glove or sleeve:
# brown, with green parts (back of the hand, outside of the thumb, outer arm).
SUIT = M((44, 25, 20), gloss=.3, kind=M.LEATHER)
STRAP = M((50, 29, 22), gloss=.35, kind=M.LEATHER)
SUIT_GREEN = M((36, 62, 37), gloss=.32, kind=M.LEATHER)
SHELL = M((132, 14, 78), metal=.25, gloss=.6, kind=M.LEATHER)      # alien weapon
# Marathon 1's own guns (web/plugins-marathon/3D Weapons).
M1_GREY = M((150, 153, 160), metal=.65, gloss=.6, kind=M.METAL)
M1_HULL = M((74, 76, 78), metal=.2, gloss=.38, kind=M.PLAIN)    # the launcher's mottled grey
M1_HULL_PALE = M((140, 142, 145), metal=.2, gloss=.4, kind=M.PLAIN)  # its worn pale top
M1_HULL_DARK = M((30, 31, 34), metal=.2, gloss=.3, kind=M.PLAIN)     # its seam and spots
M1_HULL_LOW = M((62, 60, 58), metal=.2, gloss=.35, kind=M.PLAIN)     # its darker lower section
M1_SOCKET = M((40, 3, 28), metal=.1, gloss=.4, kind=M.LEATHER)        # the alien gun's dark sockets
M1_DARK = M((70, 72, 78), metal=.6, gloss=.5, kind=M.METAL)
HAZARD = M((214, 178, 24), gloss=.45, kind=M.PLAIN)
M1_TEAL = M((18, 128, 150), metal=.35, gloss=.55, kind=M.METAL)       # fusion pistol's frame
M1_MAROON = M((70, 40, 38), metal=.35, gloss=.4, kind=M.METAL)       # magnum's barrel panel and grip
M1_BROWN = M((44, 27, 24), metal=.25, gloss=.45, kind=M.METAL)       # magnum's foregrip and grip
M1_OLIVE = M((86, 92, 52), metal=.3, gloss=.45, kind=M.METAL)
M1_STEEL = M((92, 94, 98), metal=.85, gloss=.6, kind=M.METAL)
FUSION_STEEL = M((80, 82, 86), metal=.75, gloss=.6, kind=M.METAL)
WHITE = M((206, 208, 211), metal=.1, gloss=.5, kind=M.PLAIN)   # painted markings
M1_GUNMETAL = M((24, 25, 28), metal=.9, gloss=.75, kind=M.METAL)   # near-black with sharp highlights
M1_SHELL = M((104, 8, 72), metal=.1, gloss=.45, kind=M.LEATHER)
M1_SHELL_DARK = M((96, 8, 66), metal=.15, gloss=.5, kind=M.LEATHER)
SHELL_DARK = M((78, 6, 50), metal=.25, gloss=.5, kind=M.LEATHER)
HIDE = M((206, 188, 22), metal=.1, gloss=.55, kind=M.LEATHER)


def lamp(rgb, glow=1.0):
    return M(rgb, gloss=.9, glow=glow)


# ---- hands ----

HAND = 2.1           # the hand's size on screen, the same with every gun: size = HAND / the gun's scale in weapons.mml
PALM = 17            # from the hand's bones to the palm of the glove

def forearm(a, b, ra, rb, seed=0.0, smooth=0.0):
    """Arm of the suit from wrist a to elbow b. The material gathers in
    slanting folds that run out round the arm; the first `smooth` units have
    none."""
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, [0, 1, 0]).astype(np.float32)
    side /= np.linalg.norm(side)
    up = np.cross(side, d)

    def folds(p):
        q = p - a
        t, s, u = q @ d, q @ side, q @ up
        ang = np.arctan2(u, s)
        w = 0
        for i, (length, height) in enumerate(((74, 5.0), (47, 3.2), (29, 1.5))):
            k = seed * 1.7 + i * 2.1
            phase = np.pi * t / length + (1.1 - .3 * i) * np.sin(ang + k) + .5 * np.sin(2 * ang - k) + .8 * np.sin(t * .013 + k)
            ridge = (1 - np.abs(np.sin(phase))) ** 1.6                # sharp crests, wide valleys
            w = w + height * ridge * (.55 + .45 * np.sin(ang * (1 + i) + 1.3 * k + t * .02))
        return w * np.clip((t - smooth) / 60, 0, 1)
    return bump(cone(a, b, ra, rb), folds)


def fingers(chains, k=5.0):
    segs = []
    for pts, r in chains:
        for i in range(len(pts) - 1):
            segs.append(cone(pts[i], pts[i + 1], r * (1 - .05 * i), r * (1 - .05 * (i + 1))))
    # Fingers stay separate from one another; segments of one blend.
    per, i = [], 0
    for pts, r in chains:
        per.append(union(*segs[i:i + len(pts) - 1], k=4))
        i += len(pts) - 1
    return union(*per, k=k)


def suit_hand(handle, thumb, seed=0.0, length=330, trigger=None, palm=False):
    """A right hand and forearm in the player's suit, closed on
    handle (see hand.py), in hand.py's axes. The arm always carries straight on from
    the hand (Alex: "keep wrist straight"). Every gun has this same hand.
    palm: the player sees the palm, not the back of the hand.
    Returns the pieces and the posed Hand."""
    hand = Hand(handle, thumb, trigger)
    # One suit from the fingertips to the elbow (Alex), so hand and arm are a
    # single surface.
    arm = forearm((-3, 0, 6), (-3, 0, length), 25, 50, seed, smooth=14)
    suit = union(both(lambda p: hand.skin(p) - LEATHER - hand.creases(p), lambda p: p[:, 2] - 14), arm, k=16)

    # The green parts are panels in that surface: the back of the hand, the
    # outside of the thumb, and the arm from a slanting fold at the wrist on, as
    # in the original fist. The side the player sees behind a gun, from the
    # thumb's base down the arm, stays brown as in the originals (Alex).
    def wrist(p):
        x, y, z = p.T
        fold = 1 - .3 * y - .15 * x + 2 * np.sin(y * .13) - z
        brown = np.maximum(np.maximum(np.abs(x - 16 - 2 * np.sin(z * .06)) - 30 + z * .03, -22 - y), z - 170)
        return fold if palm else np.maximum(fold, -brown)
    strip = cone(tuple(hand.joints["thumb-metacarpal"] + [-20, -2, -4]), (-30, 8, 42), 19, 19)
    def thumb_edge(p):      # only the thumb's outer edge: what the player sees of it from behind is brown (Alex's pin)
        a, b = (hand.joints[n].astype(np.float32) for n in ("thumb-phalanx-proximal", "thumb-tip"))
        t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), -.6, 1)
        side = p[:, 0] - (a[0] + t * (b[0] - a[0]))
        return np.maximum(hand.thumb(p), 4 - side if palm else side + 3)
    back = lambda p: np.maximum(hand.back(p), p[:, 1] - 13)
    green = union(back, thumb_edge, k=14) if palm else union(back, thumb_edge, strip, k=14)

    def panels(p):          # the hand's are drawn in a little: more of it is brown (Alex)
        return union(lambda q: green(q) + 5, wrist, k=8)(p)

    def raised(p):
        return suit(p) - 1.5 - 2.2 * np.exp(-((wrist(p) + 5) / 4.5) ** 2)
    return [Piece(suit, SUIT, 1.7, .12), Piece(both(raised, panels), SUIT_GREEN, 1.5, .15)], hand


def from_hand(pieces, turn, middle, size):
    """Pieces in hand axes, scaled by size and turned so that the hand's axes
    become the columns of turn (a mirrored turn gives a left hand), with the
    point `middle` at the origin."""
    turn, middle = np.asarray(turn, np.float32), np.asarray(middle, np.float32)

    def seen(f):
        return lambda p: f((p / np.float32(size)) @ turn + middle) * np.float32(size)
    return [Piece(seen(p.shape), p.material, p.voxel * size, p.keep) for p in pieces]


def grip_hand(arm=(0, -.45, 1), radius=30, thumb=None, size=1.2, trigger=None, deep=0, long=0, **kw):
    """Right hand closed round an upright handle at the origin (mirror it for
    the left hand). arm is where the forearm points from the handle; the
    fingers close on the handle from there. thumb: where its last joint and
    its tip go, in handle axes (default: along the handle's side, pointing
    forward). trigger: where the index finger's pad goes, in handle axes, if
    it isn't on the handle. deep: how much further back in the hand the handle
    lies. long: how much longer than round it is from front to back, to each side. size: 1 is a real hand's size in mm (see HAND). The rest is suit_hand's."""
    radius, long = radius / size, long / size
    thumb = thumb or ((-radius - 9, 30, 6), (-radius - 7, 32, -24))
    z = np.array(arm, float) / np.linalg.norm(arm)
    y = np.array([0, 1, 0]) - z * z[1]
    y /= np.linalg.norm(y)
    turn = np.stack([np.cross(y, z), y, z], axis=1)        # hand axes -> handle axes
    grip = np.array([-(PALM + radius), 2, deep - 74.0])        # the handle's middle, in the palm

    def handle(p):
        q = (p - grip) @ turn.T
        return np.hypot(q[:, 0], np.maximum(np.abs(q[:, 2]) - long, 0)) - radius
    if trigger is not None:
        kw["trigger"] = np.array(trigger, float) / size @ turn + grip
    pieces, _ = suit_hand(handle, [np.array(t, float) @ turn + grip for t in thumb], **kw)
    return from_hand(pieces, turn, grip, size)


def held(arm, at=(0, 0, 0), rx=0, ry=0, rz=0, mirror=False, trigger=None, **kw):
    """grip_hand on a handle that stands at `at`, turned by rx, ry and rz, with
    the forearm pointing along arm, and the index finger's pad at trigger, both
    in the gun's own axes."""
    local = np.array(arm, float) @ rot(rx, ry, rz)
    if mirror:
        local[0] *= -1
    if trigger is not None:
        kw["trigger"] = (np.array(trigger, float) - at) @ rot(rx, ry, rz) * [-1 if mirror else 1, 1, 1]
    return moved(grip_hand(tuple(local), **kw), at=at, rx=rx, ry=ry, rz=rz, mirror=mirror)


def _aim(d):
    """Rotation that turns the z axis towards d."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    return dict(rx=float(np.degrees(np.arctan2(-d[1], np.hypot(d[0], d[2])))),
                ry=float(np.degrees(np.arctan2(d[0], d[2]))))


def moved(pieces, **kw):
    return [Piece(place(p.shape, **kw), p.material, p.voxel, p.keep) for p in pieces]


def flash(size, center):
    return ("flash", size, center)


def halo(pieces, width):
    return ("halo", pieces, width)


# ---- weapons ----

def magnum():
    """Marathon 2's and Infinity's magnum, one gun that fits all of its
    pictures: idle and firing (from behind, then its long top as it kicks),
    reloading (its left side), the pickup, and the side drawing in the weapon
    display (Shapes collection 0, frame 37). A rounded blue-black slide whose
    broad back curves down like a dome, split by a slot with the hammer in it;
    a flat tang behind it and a long frame below; a trigger guard of three
    rings, the last one for the middle finger; a dark maroon grip; and a long
    black scope on a bracket that comes up on the right.
    Held like Marathon 1's: the right hand, the index finger on the trigger.
    Origin = middle of the grip; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 59) * 6.6, (38 - row) * 7.5

    def yz(col, row):
        return at(col, row)[::-1]

    def side(points, rounds=2):     # everything within an outline of the drawing, however wide
        return slab(_smooth([at(*p) for p in points], rounds), [], lambda p: np.full(len(p), 200, np.float32), r=1)

    def arched(half, row):          # endless along z: upright sides with a round top
        top = at(0, row)[1] - half
        return lambda p: np.hypot(p[:, 0], np.maximum(p[:, 1] - top, 0)) - half

    def fit(shape, outline, k=9):   # shape inside the outline, with rounded edges
        return cut(shape, lambda p: -outline(p), k=k)
    sight = at(0, 4.75)[1]
    front, back = at(0, 0)[0], at(41, 0)[0]
    bore = at(0, 15)[1]
    # The slide: a broad dome behind, a slimmer front with a step along it, and
    # a block with the front sight at the muzzle.
    dome = fit(arched(30, 10), side([(40.5, 9), (59, 9.6), (64, 11), (67.5, 15), (69.3, 21), (69.3, 21.4), (40.5, 21.4)]), 14)
    low = fit(arched(27, 14.3), side([(1.5, 12), (44, 12), (44, 21.4), (1.5, 21.4)], 1), 6)
    top = fit(arched(22.5, 11.3), side([(3, 9), (44, 9), (44, 20), (3, 20)], 1), 5)
    nose = fit(arched(24.5, 10.2), side([(2, 9), (8, 9), (8, 20), (2, 20)], 1), 5)
    slot = box((11.5, 62, 46), (2, at(0, 20)[1], at(68, 0)[0]), r=3)
    slide = [
        Piece(cut(union(dome, low, top, nose, k=7), slot, cyl(15, -900, at(4, 0)[0], (0, bore), r=1), box((60, 60, 3), (0, at(0, 10)[1], at(8.6, 0)[0]), r=1.5),
                  *[box((8, 26, 2.6), (s * 31, at(0, 17)[1], at(c, 0)[0]), r=1.2) for s in (-1, 1) for c in (52, 54, 56, 58, 60)]), MAGNUM_STEEL, 1.7, .35),
        Piece(cut(cyl(13, at(1.8, 0)[0], at(12, 0)[0], (0, bore), r=2), cyl(8, -900, at(9, 0)[0], (0, bore), r=1)), BRIGHT, 1.6, .4),       # barrel
    ]
    # Rounded like the slot's own edge, ridged for the thumb. It turns on its
    # lower end: weapons.mml throws it back when the gun fires.
    slide.append(Piece(fit(box((14, 60, 60), (2, at(0, 17)[1], at(60, 0)[0]), r=1), side([(52, 13), (60, 13), (61.5, 21.3), (52, 21.3)], 1), 2), BLACK, 2, .3))   # dark inside the slot
    hammer = [Piece(cut(fit(box((7, 60, 40), (-1.5, at(0, 18)[1], at(66, 0)[0]), r=2.5), side([(61, 12), (64.4, 12.4), (66.8, 15.5), (68, 21), (63, 22)]), 4),
                        *[box((14, 1.3, 4), (0, at(0, r)[1], at(c, 0)[0]), r=.6) for c, r in ((65.3, 13.2), (66, 14.2), (66.6, 15.2), (67.1, 16.2))]), MAGNUM_GREY, 1.2, .4)]
    guard = []                      # three rings, seen from the side
    for (col, row), r, n in (((31, 30.8), 5.3, 3.8), ((41.2, 30.2), 4.7, 3.6), ((47.2, 37), 5.2, 3.8)):
        y, z = yz(col, row)
        guard.append(torus(r * 6.8, n, (0, y, z), axis=0))
    hook = [(45, 24.5), (45.8, 27), (46, 29.6), (45.2, 32), (43.7, 33.8)]
    grip = side([(47.8, 22.4), (48, 27), (50.5, 32), (52.6, 36), (52, 41), (54, 46), (54.6, 51), (54.4, 57), (70, 57), (71, 53), (69.4, 48), (67.6, 41), (64.4, 36.5), (61.6, 31.5), (60.6, 27), (61.5, 22.4)])
    body = [
        Piece(fit(box((24, 60, 300), (0, at(0, 27)[1], at(34, 0)[0]), r=8),
                  side([(1.8, 20.8), (1.8, 23), (5, 25.4), (9, 27.8), (16, 29.4), (24, 30.6), (26.4, 28.6), (29, 25.6), (35, 25), (47, 25), (50, 23), (65, 22.6), (66, 20.8)], 1), 7), MAGNUM_FRAME, 2.2, .3),
        # The tang: a flat plate that ends in a round edge over the hand.
        Piece(union(box((31, 5, 60), (0, at(0, 22)[1], at(59, 0)[0]), r=3), cyl(33, at(0, 22.6)[1], at(0, 21.3)[1], (0, at(67.3, 0)[0]), r=3, axis=1)), MAGNUM_GREY, 1.8, .3),
        Piece(union(*guard), MAGNUM_FRAME, 1.5, .35),
        Piece(union(*[cone((0, *yz(*p)), (0, *yz(*q)), a, b) for p, q, a, b in zip(hook, hook[1:], (6.5, 6, 5.5, 4.8), (6, 5.5, 4.8, 3.6))], k=2), BRIGHT, 1.5, .4),   # trigger, hooked forward (Alex)
        Piece(cut(fit(box((20, 150, 100), (0, 0, at(60, 0)[0]), r=13), grip, 9), place(box((15.5, 60, 31.5), r=4), at=(0, -120, 21), rx=-10)), MAGNUM_GRIP, 2.2, .3),
        # Left side: slide stop and safety.
        Piece(union(box((5, 7.5, 26), (-27, *yz(41.8, 23.2)), r=3), box((4, 5, 9), (-30, *yz(39.4, 22.8)), r=2)), MAGNUM_GREY, 1.4, .4),
        Piece(union(cone((-27, *yz(64.5, 21.2)), (-42, *yz(64, 20.8)), 6, 4.5), box((7, 4, 11), (-39, *yz(63.4, 20.4)), r=3), k=3), MAGNUM_GREY, 1.3, .4),
        # The scope is an open tube, so the clear glass lets you see through it (Alex).
        Piece(cut(union(cyl(33.5, front, back, (0, sight), r=5), cyl(36, at(36.6, 0)[0], back, (0, sight), r=5), cyl(37, at(24.4, 0)[0], at(29.6, 0)[0], (0, sight), r=3), k=3),
                  cyl(29, front - 40, back + 40, (0, sight), r=1)), MAGNUM_SCOPE, 2, .3),
        Piece(cut(cyl(35, back - 5, back + 2.5, (0, sight), r=2), cyl(30, back - 20, back + 20, (0, sight), r=1)), SCOPE_DARK, 1.5, .4),
        Piece(union(*[cut(cyl(31, z - 2, z + 2, (0, sight), r=1), cyl(27.5, z - 20, z + 20, (0, sight), r=1)) for z in (back - 12, front + 9)]), MAGNUM_GREY, 1.4, .4),
        Piece(union(box((9, 15, 15), (-41, sight, at(27, 0)[0]), r=3), *[box((2, 13, 1.4), (-50, sight, at(27, 0)[0] + z), r=.7) for z in (-9, -3, 3, 9)]), SCOPE_DARK, 1.4, .4),    # its knob, on the left
        # The bracket: a plate from the frame up the right side to the scope's ring.
        # Cut where it meets the scope, or its corner shows inside the open tube (Alex).
        Piece(cut(union(box((4.5, 62, 19), (35, (sight + at(0, 22)[1]) / 2 - 8, at(27, 0)[0]), r=3), box((12, 7, 19), (27, at(0, 22.4)[1], at(27, 0)[0]), r=3), box((11, 5, 19), (27, sight - 22, at(27, 0)[0]), r=3), k=5),
                  cyl(32, front, back, (0, sight))), MAGNUM_SCOPE, 1.8, .3),
    ]
    size = HAND / 1.9
    hands = held((.5, -.7, 1), size=size, seed=3, at=(0, *yz(56.2, 28.5)), rx=-10, radius=20, long=17, deep=-8,
                 thumb=((-40, 44, 38), (-64, 56, 14)), trigger=(-3, *yz(43.6, 29)), palm=True)
    # Reloading: the other hand brings a black magazine with a brass round at
    # its top, then pushes it home with an open palm.
    in_grip = dict(at=(0, -58, 10), rx=-10)
    magazine = moved([
        Piece(cut(box((14, 78, 30), r=5), box((9, 20, 24), (0, 78, 0), r=2), *[box((3, 50, 2.5), (s * 14, -8, z), r=1) for s in (-1, 1) for z in (-13, 13)]), DARK, 2, .3),
        Piece(union(cyl(9.5, -20, 14, (0, 70)), cone((0, 70, -27), (0, 70, -9), 3.4, 9)), BRASS, 1.4, .4),
    ], **in_grip) + [Piece(fit(box((23, 14, 74), (0, *yz(62.5, 57.6)), r=8), side([(54, 55.4), (66, 55.4), (70, 53), (72, 53.4), (72.6, 57), (69, 60), (57, 60), (54, 58)]), 5), DARK, 2, .3)]
    lower = np.array([0, -66, 0]) @ rot(-10, 0, 0).T + in_grip["at"]
    loader = magazine + held((-.1, -.7, .8), size=size, seed=5, at=tuple(lower), rx=-10, radius=22, mirror=True)
    pieces, _ = suit_hand((6, 9, 7, 13), ((-22, 44, -60), (-30, 62, -78)), seed=6, palm=True)
    push = np.array([.5, -.85, .15])
    push /= np.linalg.norm(push)
    back_of = np.array([0, 0, -1.0]) + push * push[2]
    back_of /= np.linalg.norm(back_of)
    palm = from_hand(pieces, np.stack([back_of, np.cross(push, back_of), push], axis=1) * [[-1], [1], [1]], (-14, 0, -60), size)
    return {"body": body, "slide": slide, "hammer": hammer, "mag": magazine, "mag_in": magazine, "hands": hands, "loader": loader, "palm": palm, "flash": flash(190, (0, bore, at(-3, 0)[0]))}


def shotgun():
    """Marathon 2's and Infinity's shotgun, one gun that fits all of its
    pictures: idle and firing (from behind, then its long top as it kicks), the
    reload that spins it round its ring lever, the pickup, and the side drawing
    in the weapon display (Shapes collection 0, frame 47). Two barrels side by
    side that run into one broad steel dome, a flat plate in between their back
    halves (Alex; Bungie's sits over the right one), a chrome loading port on each side, a ribbed wooden foreend wrapped round
    the barrels, a big ring lever for the fingers and a wooden grip with a steel cap.
    Held like the magnum. Origin = middle of the grip; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 98) * 5, (20 - row) * 5

    def yz(col, row):
        return at(col, row)[::-1]

    def side(points, rounds=2):
        return slab(_smooth([at(*p) for p in points], rounds), [], lambda p: np.full(len(p), 200, np.float32), r=1)

    def fit(shape, outline, k=9):
        return cut(shape, lambda p: -outline(p), k=k)
    bore = at(0, 7)[1]
    muzzle, back = at(0, 0)[0], at(76, 0)[0]
    barrels = union(*[cyl(34, muzzle, back, (x, bore), r=2.5) for x in (-38, 38)])
    bores = union(*[cyl(28, muzzle - 40, at(12, 0)[0], (x, bore), r=1) for x in (-38, 38)])
    dome = cut(ellipsoid((73, 42.5, 64), (0, at(0, 8.4)[1], at(77, 0)[0])), lambda p: p[:, 2] - at(75.5, 0)[0], k=5)
    wood = fit(box((86, 62, 140), (0, at(0, 15.5)[1], at(30.5, 0)[0]), r=50),
               side([(4, 7), (13, 6), (14.5, 4), (43, 4), (47.5, 9), (56, 10), (57.2, 12), (57.2, 26), (45, 26.4), (43, 27.6), (21, 27.6), (18, 24.4), (12, 22.6), (7, 19), (4, 15)], 1), 8)
    grooves = union(*[(lambda z: lambda p: np.maximum(np.abs(p[:, 2] - z) - 4.5, np.maximum(-(wood(p) + 5), p[:, 1] - at(0, 14)[1])))(at(c, 0)[0]) for c in (22, 27, 32, 37, 42)], k=0)
    channel = union(box((72, 60, 400), (0, bore + 60, -300), r=2), box((30, 20, 400), (0, bore - 8, -300), r=2), *[cyl(35.5, -900, 400, (x, bore)) for x in (-38, 38)])
    def wide(p):                    # the grip: broad where it meets the steel, slim in the hand, wider at its end
        down = p[:, 2] * .5 - p[:, 1] * .86
        neck = np.clip((14 - down) / 70, 0, 1)
        return 27 + 24 * neck * neck * (3 - 2 * neck) + 9 * np.clip((down - 40) / 110, 0, 1)
    grip = fit(lambda p: np.abs(p[:, 0]) - wide(p),
               side([(83, 10), (90, 10.5), (96, 12), (101, 15.5), (105.5, 21), (109, 28), (112.5, 35), (115.5, 42), (116.5, 47), (113.5, 51), (106, 51), (104, 46), (100.5, 39), (96.5, 32), (93, 26), (89, 22), (83, 21.5)]), 15)
    cap = side([(109.6, 27), (120, 25), (125, 55), (103, 55), (107, 48.6), (111.4, 45), (112, 40)])

    def grain(p):                   # runs down the grip, not along the gun
        x, down, across = p[:, 0], p[:, 2] * .5 - p[:, 1] * .86, p[:, 2] * .86 + p[:, 1] * .5
        lines = .6 * np.sin(.4 * x + .26 * across + 1.7 * np.sin(.02 * down + .04 * x)) + .4 * np.sin(.9 * x - .5 * across + 2 * np.sin(.028 * down + 1))
        return np.array([SHOTGUN_WOOD.rgb]) * (1 + .2 * lines[:, None])
    guard = cut(cyl(37, -9, 9, yz(75.6, 24.5), r=2.5, axis=0), cyl(31.5, -30, 30, yz(75.6, 24.5), r=1, axis=0))
    ring = cut(cyl(70, -14, 14, yz(88, 38), r=2.5, axis=0), cyl(63, -30, 30, yz(88, 38), r=1, axis=0))
    hook = [(79.7, 21), (80.3, 24.5), (80.1, 27), (78.9, 29.2), (77.3, 30.6)]
    gun = [
        Piece(cut(barrels, bores), SHOTGUN_STEEL, 2.2, .3),
        Piece(union(*[cyl(28.5, at(9, 0)[0], at(12, 0)[0], (x, bore)) for x in (-38, 38)]), BLACK, 3),
        Piece(box((9, 9, 186), (0, bore + 4, at(37, 0)[0]), r=3), BLACK, 3),                                             # deep between the barrels
        Piece(box((27, 18, (back - at(36, 0)[0]) / 2), (0, bore + 18, (back + at(36, 0)[0]) / 2), r=4), SHOTGUN_STEEL, 2, .3),    # the flat plate in between them (Alex)
        Piece(dome, SHOTGUN_STEEL, 2, .35),
        # The steel below: a box with two rods along each side.
        Piece(union(box((60, 24, (at(84.5, 0)[0] - at(56, 0)[0]) / 2), (0, at(0, 15)[1], at(70.2, 0)[0]), r=10), *[cyl(6.5, at(56, 0)[0], at(82, 0)[0], (x, at(0, row)[1]), r=3) for x in (-58, 58) for row in (16.6, 20)]), MAGNUM_FRAME, 2.4, .3),
        Piece(union(*[fit(box((6, 19, 46), (x, at(0, 6)[1], at(69, 0)[0]), r=3), side([(60, 2), (78, 2), (78, 10), (60, 10)], 2), 3) for x in (-68.5, 68.5)]), CHROME, 1.8, .35),      # chrome loading ports
        Piece(cut(wood, channel, grooves), SHOTGUN_WOOD, 2.2, .3),
        Piece(fit(grip, lambda p: -cap(p) - 1, 1.5), M(SHOTGUN_WOOD.rgb, gloss=.42).painted(grain), 1.8, .6),
        Piece(cut(bump(grip, lambda p: np.full(len(p), 1.5, np.float32)), lambda p: -cap(p)), MAGNUM_GREY, 2, .35),            # steel cap
        Piece(ring, MAGNUM_GREY, 1.4, .5),
        Piece(union(cone((0, *yz(84.5, 21)), (0, *yz(84.5, 26)), 8, 7), box((12, 7, 11), (0, *yz(84.5, 22.5)), r=3), k=5), MAGNUM_GREY, 2, .35),    # where the lever turns
        Piece(guard, MAGNUM_FRAME, 1.6, .35),
        Piece(union(*[cone((0, *yz(*p)), (0, *yz(*q)), a, b) for p, q, a, b in zip(hook, hook[1:], (6, 5.5, 5, 4.3), (5.5, 5, 4.3, 3.2))], k=2), BRIGHT, 1.5, .4),   # trigger, hooked forward (Alex)
    ]
    # A part of its own, so that weapons.mml can swing it back and forward.
    hammer = [Piece(union(cone((0, *yz(89, 13)), (0, *yz(91.5, 7.5)), 7, 6), cone((0, *yz(91.5, 7.5)), (0, *yz(95.4, 6.6)), 6, 4.5), cone((0, *yz(91, 8)), (0, *yz(88, 6.5)), 5, 4), k=5), MAGNUM_GREY, 1.4, .4)]
    size = HAND / 2
    hands = held((.5, -.6, 1), size=size, seed=1, at=(0, *yz(100, 25.6)), rx=-28, radius=25, long=6, deep=-4,
                 thumb=((-18, 62, 40), (-46, 76, 20)), trigger=(-3, *yz(79.2, 27)), palm=True)
    # The reload: the gun turns on the fingers of an open hand, palm to the player.
    pieces, _ = suit_hand((24, 30, 18, 7), ((-14, 63, -56), (-18, 88, -80)), seed=6, palm=True)
    fingers_, up = np.array([-.8, .5, -.33]), np.array([0, 1., 0])
    elbow = -fingers_ / np.linalg.norm(fingers_)
    up = up - elbow * (up @ elbow)
    up /= np.linalg.norm(up)
    spin = from_hand(pieces, np.stack([np.cross(up, elbow), up, elbow], axis=1), (-24, 0, -100), size)
    return {"gun": gun, "hammer": hammer, "hands": hands, "spin": spin, "flash": flash(400, (0, bore, muzzle - 20))}


def rifle():
    """Marathon 2's and Infinity's assault rifle, one gun that fits all of its
    pictures: idle and firing (from behind), the reload (its left side, rolled
    over), the pickup, and the side drawing in the weapon display (Shapes
    collection 0, frame 40). A broad steel cowl with a ridge along the middle
    whose sides end in points; a dark receiver under it that runs back into the
    stock, with a wooden back and a bright line along each side of that; a dark
    grenade launcher below the barrel, with two studs at its back; a long curved
    magazine; and a wooden grip. Origin = the cowl's lower edge, above the
    magazine; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 60) * 6.6, (16 - row) * 6.8

    def yz(col, row):
        return at(col, row)[::-1]

    def side(points, rounds=2, half=300):
        return slab(_smooth([at(*p) for p in points], rounds), [], lambda p: np.full(len(p), half, np.float32), r=1)

    def fit(shape, outline, k=9):
        return cut(shape, lambda p: -outline(p), k=k)

    def hull(*sections, r=6, power=2.3):    # (col, half width, bottom row, top row), widths in the drawing's pixels too
        cols, *rest = zip(*sections)
        fine = np.linspace(cols[0], cols[-1], 60)
        w, lo, hi = (PchipInterpolator(cols, v)(fine) for v in rest)
        return loft([(at(c, 0)[0], a * 6.6, at(0, b)[1], at(0, t)[1]) for c, a, b, t in zip(fine, w, lo, hi)], r=r, power=power)

    def along(cols, values):        # something that changes along the gun, in gun units
        return lambda p: np.interp(p[:, 2] / 6.6 + 60, cols, np.array(values) * 6.6).astype(np.float32)

    # The cowl: its lower half stands upright, its upper half is an arch.
    arch = hull((0, 1.6, 20, 13), (1, 3, 20, 10), (3, 5.2, 20, 6.8), (6, 7.4, 19.6, 4.6), (10, 9.4, 19.6, 3.2), (16, 10.8, 19.6, 2.2), (28, 11.6, 19.6, 1.6), (45, 11.8, 19.6, 1.4), (60, 11.4, 19.6, 1.7), (72, 10.6, 19.6, 2.5), (82, 9.5, 19.6, 3.7), (94, 7.8, 19.6, 5.6), power=2.1)
    cowl = fit(arch, side([(-2, 0), (30, -3), (83, -3), (83, 4), (87.4, 9.2), (90.4, 15.8), (90, 16.2), (60, 16.2), (-2, 16.2)], 0), 3.5)
    crown = PchipInterpolator((-1, 0, 1, 3, 6, 10, 16, 28, 45, 60, 72, 80, 84.4, 90), (13, 10.6, 8.4, 5.2, 3, 1.7, .8, .3, .1, .3, .9, 1.9, 3, 5))
    span = along((0, 10, 40, 84), (3.6, 3.4, 2.7, 2))
    def ridge(p):                   # a rounded bar that stands out of the arch
        h, y = span(p), at(0, crown(np.clip(p[:, 2] / 6.6 + 60, -1, 90)).astype(np.float32))[1]
        d = (np.hypot(p[:, 0] / h, np.maximum(p[:, 1] - y + 14, 0) / 14) - 1) * 12
        return np.maximum(np.maximum(d, y - 40 - p[:, 1]), np.maximum(-396 - p[:, 2], p[:, 2] - at(84.4, 0)[0]))
    def grooves(p):                 # one on each side of the ridge, over the whole length
        return np.maximum(np.abs(np.abs(p[:, 0]) - span(p) - 2) - 2.6, -(arch(p) + 8))
    lip = both(bump(arch, lambda p: np.full(len(p), -5, np.float32)), side([(4, 13.6), (90, 13.6), (90, 17.6), (4, 17.6)], 0))
    # Receiver and stock, one dark piece of steel from inside the cowl to the shoulder.
    half = along((78, 84, 90, 96, 104, 114, 121, 126), (5.8, 5.7, 5.1, 4.4, 3.8, 3.9, 4.8, 5.2))
    top = PchipInterpolator((78, 88, 94, 104, 113, 119, 126), (2.6, 3.2, 3.9, 4.6, 5.6, 6.8, 9))
    def rounded(p):                 # upright sides with a round top that follows the drawing's line
        y = at(0, top(np.clip(p[:, 2] / 6.6 + 60, 78, 126)).astype(np.float32))[1]
        h = half(p)
        return h * ((np.abs(p[:, 0] / h) ** 2.4 + (np.maximum(p[:, 1] - y + .8 * h, 0) / (.8 * h)) ** 2.4) ** (1 / 2.4) - 1) * .85
    stock = fit(rounded, side([(78, -2), (120, -2), (126, 6), (126, 22), (124.6, 26.6), (121.6, 26.4), (117, 20.8), (112, 17), (107, 15), (101, 14.6), (96.4, 15.8), (94.8, 18.6), (94, 21.4), (88.6, 22), (78, 22)]), 8)
    back = side([(94.6, -2), (119.4, -2), (119.4, 8.6), (112, 7.5), (104, 6.7), (98.4, 6.6), (95.4, 5.8), (94.2, 4)], 1)
    wood = both(bump(rounded, lambda p: np.full(len(p), 2.2, np.float32)), back)
    edge = PchipInterpolator((93.6, 97, 104, 112, 119.6), (5.2, 6.7, 7.2, 8, 9.1))
    def rail(s):                    # the bright line along the wood
        out = [(s * (float(half(np.array([[0, 0, at(c, 0)[0]]]))[0]) + .2), *yz(c, r)) for c, r in zip(np.linspace(93.6, 119.6, 18), edge(np.linspace(93.6, 119.6, 18)))]
        return union(*[cone(a, b, 2, 2) for a, b in zip(out, out[1:])])
    # The grenade launcher.
    pod = hull((28, 3, 26, 20.6), (30, 5.4, 28, 18.8), (34, 9, 29.8, 16), (40, 11, 30.6, 13.6), (47, 11.4, 30.9, 13), (55, 11.4, 30.9, 13), power=2.5)
    pod = cut(pod, both(bump(pod, lambda p: np.full(len(p), -7, np.float32)), lambda p: at(52.6, 0)[0] - p[:, 2]), k=2)
    tube = at(0, 26)[1]
    grip = fit(box((20, 120, 80), (0, *yz(95, 31)), r=17),
               side([(89, 20), (94.6, 20), (95.4, 24.6), (98, 26.6), (100, 30), (102, 33.6), (101, 35.6), (97.6, 37.6), (94.4, 40.4), (92.4, 39.6), (91.4, 35), (89.6, 32.6), (88.6, 28.4), (88.6, 23)]), 13)
    guard = cut(box((7, 29, 34), (0, *yz(85, 23.8)), r=7), box((30, 20, 25), (0, *yz(84.6, 23.6)), r=7))
    hook = [(85.2, 20.6), (86, 22.4), (86, 24.4), (85.2, 26), (84.2, 27)]
    body = [
        Piece(union(cut(cowl, grooves, k=2), ridge, k=2), RIFLE_COWL, 2.6, .3),
        Piece(lip, DARK, 4, .25),
        Piece(stock, RIFLE_DARK, 3, .3),
        Piece(fit(bump(rounded, lambda p: np.full(len(p), 3, np.float32)), side([(120.4, -2), (127, -2), (126.4, 20), (125, 27.4), (121.4, 27), (120.4, 20)], 1), 6), RIFLE_COWL, 3, .3),    # the plate at the shoulder
        Piece(wood, RIFLE_WOOD, 2, .3),
        Piece(union(rail(-1), rail(1)), RIFLE_EDGE, 1.8, .4),
        Piece(side([(1, 15.4), (30, 15.4), (30, 22.6), (25, 21.8), (17, 19.4), (9, 17.6), (1, 17.2)], 1, 40), RIFLE_DARK, 3.4, .25),    # chin
        Piece(pod, RIFLE_DARK, 3, .3),
        Piece(box((68, 38, 4), (0, *yz(52.2, 22)), r=3), BLACK, 4, .25),
        Piece(union(*[cut(cyl(15.5, at(52, 0)[0], at(55, 0)[0], (x, at(0, r)[1]), r=4), cyl(11, at(54.2, 0)[0], 0, (x, at(0, r)[1]), r=1)) for r in (20.4, 25) for x in (-52, 52)]), STEEL, 1.8, .4),     # the studs at its back
        Piece(union(*[ellipsoid((11.5, 11.5, 10), (x, at(0, r)[1], at(54.4, 0)[0])) for r in (20.4, 25) for x in (-52, 52)]), CHROME, 1.6, .4),
        Piece(cut(cyl(20, at(22, 0)[0], at(32, 0)[0], (0, tube), r=4), cyl(14, at(18, 0)[0], at(27, 0)[0], (0, tube), r=1)), RIFLE_COWL, 2.4, .35),       # where the grenades leave
        Piece(cyl(15, at(26, 0)[0], at(28, 0)[0], (0, tube)), BLACK, 3),
        # The magazine's housing, ribbed, with the catch in front of it.
        Piece(cut(box((27.5, 44, 60), (0, *yz(71, 21.8)), r=5), *[box((4, 24, 1.8), (s * 29.5, *yz(c, 22.4)), r=1) for s in (-1, 1) for c in np.arange(64.5, 79, 2.6)],
                  box((21, 50, 52), (0, *yz(70.6, 27)), r=3)), RIFLE_COWL, 2.4, .3),
        Piece(box((30, 3.4, 62), (0, *yz(71, 28)), r=2.5), RIFLE_DARK, 2.4, .3),
        Piece(union(box((9, 5, 26), (0, *yz(59, 20.6)), r=4), cone((0, *yz(60.6, 21)), (0, *yz(60.8, 28)), 6, 6), cone((0, *yz(60.8, 28)), (0, *yz(57.8, 33)), 6, 4), k=5), RIFLE_DARK, 2.2, .35),
        Piece(grip, RIFLE_GRIP, 2, .35),
        Piece(guard, RIFLE_DARK, 1.8, .35),
        Piece(union(*[cone((0, *yz(*p)), (0, *yz(*q)), a, b) for p, q, a, b in zip(hook, hook[1:], (7, 6.5, 6, 5), (6.5, 6, 5, 4))], k=2), BRIGHT, 1.8, .4),    # trigger, hooked forward (Alex)
    ]
    curve = [(62.4, 17.6), (78.6, 17.6), (78.6, 32), (77.4, 40), (75, 49), (72.6, 56.4), (69, 56.6), (63.4, 53.8), (57, 50), (59.4, 44), (61.4, 36), (62.4, 29)]
    case = fit(box((20, 150, 90), (0, *yz(68, 36)), r=5), side(curve, 1), 5)
    def rib(c0, c1):                # a pressed line that follows the magazine's curve
        path = [(c0, 30), (c0 - .5, 36), (c0 - 2, 43), (c1, 52)]
        return union(*[cone((s * 21.5, *yz(*a)), (s * 21.5, *yz(*b)), 4, 4) for s in (-1, 1) for a, b in zip(path, path[1:])])
    mag = [
        Piece(cut(case, rib(65.6, 62), rib(75.4, 70.6), box((15.5, 24, 49), (0, *yz(70.4, 16.4)), r=2), k=2), RIFLE_COWL, 2.2, .35),
        Piece(box((15.5, 5, 48), (0, *yz(70.4, 20.4)), r=1), BLACK, 3),
        Piece(union(cyl(13.5, at(74.4, 0)[0], at(77.6, 0)[0], (0, at(0, 17.8)[1]), r=2), cone((0, *yz(75.4, 17.8)), (0, *yz(73, 17.8)), 12.4, 11.4)), BRASS, 1.6, .4),
        Piece(union(cone((0, *yz(73, 17.8)), (0, *yz(68.4, 17.8)), 10.6, 9.4), cone((0, *yz(68.4, 17.8)), (0, *yz(64.2, 17.8)), 9.4, 2.6), k=2), COPPER, 1.6, .4),
    ]
    size = HAND / 1.9
    hands = held((.3, -.55, 1), size=size, seed=1, at=(0, *yz(95.4, 31)), rx=-22, radius=22, long=8, deep=-4,
                 thumb=((-32, 34, 14), (-34, 30, -20)), trigger=(-4, *yz(86.6, 24)), palm=True)
    # The other hand: the magazine stands on its palm, fingers on its right, thumb on its left; then it opens.
    pieces, _ = suit_hand((34, 38, 34, 8), ((-40, 42, -58), (-60, 36, -86)), seed=9, palm=True)
    offhand = moved(from_hand(pieces, [[0, -1, 0], [-1, 0, 0], [0, 0, 1]], (-24, 0, -72), size), ry=-14)
    offhand = moved(offhand, at=(0, -6, 12), rx=40)
    pieces, _ = suit_hand((12, 22, 16, 9), ((-14, 63, -56), (-18, 90, -78)), seed=9, palm=True)
    push = from_hand(pieces, [[0, -1, 0], [0, 0, -1], [-1, 0, 0]], (-24, 0, -72), size)     # fingers up, palm to the player
    muzzle = (0, *yz(2, 21))
    return {"body": body, "hands": hands, "mag": mag, "offhand": offhand, "push": push,
            "flash": flash(215, muzzle), "arms": flash(np.array((500, 90, 1), np.float32), muzzle)}


def fusion():
    """Marathon 2's and Infinity's fusion pistol, one gun that fits all of its
    pictures: idle, charged and firing (from behind, then more of its top as it
    kicks), the pickup, and the side drawing in the weapon display (Shapes
    collection 0, frame 39). White: a wide block with the magazine, hazard
    stripes and a red label on its sides, a muzzle ahead of it, and a slimmer
    back that ends in a sloping hood with a crease and a darker lip. A seam down
    the middle, a violet inlay that runs along the sides, up and across the top
    and down the hood to a small lamp, a white disc on either side, an open slot,
    a tongue for the trigger and a dark brown grip in a white frame.
    Held in the right hand. Origin = top of the grip; -z = muzzle."""
    U = 4.05

    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 75) * U, (17 - row) * U

    def yz(col, row):
        return at(col, row)[::-1]

    def colrow(p):
        return p[:, 2] / U + 75, 17 - p[:, 1] / U

    def side(points, half, r, holes=(), rounds=1):
        width = half if callable(half) else lambda p: np.full(len(p), half, np.float32)
        return slab(_smooth([at(*c) for c in points], rounds), [_smooth([at(*c) for c in h], 2) for h in holes], width, r=r)

    def patch(c0, c1, r0, r1, r=2):     # a rounded rectangle of the drawing, endless in x
        (z0, y1), (z1, y0) = at(c0, r0), at(c1, r1)

        def f(p):
            a, b = np.abs(p[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2 + r, np.abs(p[:, 1] - (y0 + y1) / 2) - (y1 - y0) / 2 + r
            return (np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r).astype(np.float32)
        return f

    # The front: the block with the magazine, and the muzzle.
    block = side([(12.6, .4), (39.8, .4), (39.8, 58.8), (12.6, 58.8)], 56, 15, rounds=0)
    muzzle = side([(0, 7), (1.5, 3.4), (5, 1.4), (11.2, 1.2), (11.2, 46.6), (6, 46.6), (2.5, 43.5), (0, 39)], 51, 7)
    mouth = both(patch(-4, 2.4, 7, 40, 6), lambda p: np.abs(p[:, 0]) - 37)

    # The back: wide above, narrowing to the tongue, the guard and the grip's frame.
    def half(p):
        c, r = colrow(p)
        guard = np.clip(((61 - c) * 19 - (r - 33) * 16) / 160 + .5, 0, 1)
        w = 15 + 22 * guard * guard * (3 - 2 * guard)
        tongue = np.clip((c - 47) / 9, 0, 1) * np.clip((r - 22) / 4, 0, 1)
        w = w + (np.minimum(w, 13) - w) * tongue
        neck = np.clip((c - 67) / 3, 0, 1)
        return (w + (np.interp(r, [16, 19, 27, 30], [33, 24, 21, 14]) - w) * neck).astype(np.float32)
    opening = [(47.2, 20), (70, 19.6), (71, 25), (67, 26.6), (66.6, 31), (67.8, 38), (69, 45), (67.4, 49.4), (60, 49.4), (57, 46), (57.4, 41), (60.6, 36.6), (62.8, 33), (62.6, 28), (61, 26.2), (47.2, 26)]
    frame = side([(37, .5), (64, .5), (72, 4), (76, 17), (80.4, 18.6), (80.8, 25), (83.4, 32), (85.6, 40), (88.6, 46), (92, 48.8), (91.6, 51.8), (87, 53), (74, 54), (62, 56), (37, 56)],
                 half, 5, holes=[opening])
    slope = [(64, .6), (70, 2.1), (75, 4), (80, 6.1), (84, 8.3), (88, 11.2)]
    profile = side([(42, .4), *slope, (88.4, 13.4), (87.4, 17.2), (72, 18.6), (42, 18.6)], 300, 1.6, rounds=0)
    hood = cut(profile, lambda p: 39 - np.abs(p[:, 0]), k=12)

    # The inlay: along the sides, up, across the top, and down the hood on the right.
    gutter = box((60, 8, 4.8), (0, yz(61, .6)[0], at(61, 0)[0]), r=1)
    a, b = np.array(at(62.4, .7)), np.array(at(77.4, 5))
    stripe = place(box((5.6, 3, np.hypot(*(b - a)) / 2), r=1), at=(19, *((a + b) / 2)[::-1]), rx=float(np.degrees(np.arctan2(a[1] - b[1], b[0] - a[0]))))
    spot = np.array([19, *yz(80.4, 6.2)])
    tilt = _aim((0, 1, .45))["rx"]
    socket = place(cyl(3.4, -9, 20, r=.6), at=tuple(spot), rx=tilt)
    seam = box((1.5, 200, 200), (0, 90, at(76, 0)[0] + 90), r=.5)
    seam = both(seam, lambda p: -profile(p) - 2.6)
    lines = [both(box((1.6, 200, 90), (x, 100, at(26, 0)[0]), r=.5), lambda p: at(0, .4)[1] - 2.6 - p[:, 1]) for x in (0, -9)]
    channel = both(box((1.6, 200, 60), (0, 90, at(52, 0)[0]), r=.5), lambda p: at(0, 1.2)[1] - 2.6 - p[:, 1])
    back = cut(union(frame, hood, k=2), gutter, stripe, socket, seam, channel)
    front = cut(block, *lines)
    along = [patch(18, 37.6, 7.8, 10.9, 1), union(patch(38, 62.6, 7.8, 10.9, 1), patch(59.4, 62.6, -4, 10.9, 1))]

    def inlaid(shape, line):        # lies flush in the sides
        return both(lambda p: shape(p) - .7, lambda p: 30 - np.abs(p[:, 0]), line)

    def violet(p):                  # dark in the gutter, pale towards the lamp
        c, _ = colrow(p)
        t = np.clip((c - 61.4) / 12, 0, 1)[:, None] * (np.abs(p[:, :1] - 19) < 7) * (p[:, 1:2] > 40)
        return (np.array([30, 32, 58]) * (1 - t) + np.array([128, 138, 212]) * t).astype(np.uint8)

    def striped(p):                 # the black of the hazard stripes
        c, r = colrow(p)
        return (np.abs(np.mod(c + r * 1.02, 8.6) - 4.3) - 2.15) * U * .7

    def sticker(area, thick):       # on both sides of the block
        return both(lambda p: front(p) - thick, lambda p: 40 - np.abs(p[:, 0]), area)
    label, tape = patch(18, 35.4, 12.3, 17.2, 1.2), patch(18, 35.4, 18.6, 56.8, 1.2)
    letters = union(*[patch(c, c + w, r, r + .9, .2) for r, row in ((13.4, ((19.6, 4), (24.4, 6), (31.2, 2.4))), (15.3, ((19.6, 7), (27.4, 3)))) for c, w in row])
    lip = lambda p: np.maximum(11.3 - colrow(p)[1], 79 - colrow(p)[0]) * U
    WHITE_SHELL = M((116, 118, 122), metal=.12, gloss=.62, kind=M.METAL)
    body = [
        Piece(cut(back, lip), WHITE_SHELL, 1.5, .4),
        Piece(both(back, lip), M((80, 81, 84), metal=.12, gloss=.5, kind=M.METAL), 1.6, .35),      # darker under the hood's crease
        Piece(front, WHITE_SHELL, 2.6, .3),
        Piece(cut(muzzle, mouth), WHITE_SHELL, 2.6, .3),
        Piece(side([(8, 3.4), (16, 3.4), (16, 44.4), (8, 44.4)], 46, 3, rounds=0), CERAMIC_DARK, 3, .3),       # the seam between them
        Piece(union(*[both(patch(.6, 2.6, r, r + 1.7, .8), lambda p: np.abs(p[:, 0]) - 38) for r in (11, 16.4, 21.8, 27.2, 32.6)]), FUSION_VIOLET, 2, .4),   # bars across the mouth
        Piece(union(inlaid(front, along[0]), inlaid(back, along[1])), FUSION_VIOLET, 1.3, .5),
        Piece(union(cut(both(hood, lambda p: np.abs(p[:, 0]) - 37, box((60, 6, 4.6), (0, yz(61, .6)[0] - 5, at(61, 0)[0]), r=.5)), seam),
                    both(lambda p: hood(p) + .9, lambda p: stripe(p) - .4)), FUSION_VIOLET.painted(violet), 1.1, .5),
        Piece(cut(place(torus(5, 1.5), at=tuple(spot), rx=tilt), socket), BRIGHT, .9, .5),                       # the lamp's ring
        Piece(place(cyl(3.6, -5, -2.6, r=.5), at=tuple(spot), rx=tilt), BLACK, .9, .5),
        Piece(sticker(tape, .5), M((206, 172, 14), gloss=.45), 1.6, .4),
        Piece(both(sticker(tape, .8), striped), M((16, 16, 15), gloss=.45), 1.6, .4),
        Piece(sticker(label, .5), M((158, 24, 16), gloss=.45), 1.6, .4),
        Piece(sticker(letters, .8), M((214, 204, 198), gloss=.45), 1.2, .5),
        Piece(union(*[ellipsoid((11, 27, 30), (s * 38, *yz(74, 9.8))) for s in (-1, 1)]), M((160, 161, 165), metal=.1, gloss=.7, kind=M.METAL), 1.8, .35),
        Piece(side([(66.6, 28.4), (72, 28), (81.4, 26.6), (82.6, 31), (84, 38), (86, 45), (87, 50.4), (68, 50.4), (69.4, 46), (68.2, 39), (66.6, 33)], 17.5, 9), MAGNUM_GRIP, 2.2, .3),
        Piece(union(*[cut(cyl(9.5, s * 13 - 3, s * 13 + 3, yz(57.2, 30.8), r=1.5, axis=0), cyl(3.5, s * 16 - 2, s * 16 + 2, yz(57.2, 30.8), r=.5, axis=0)) for s in (-1, 1)]), CERAMIC_DARK, 1.3, .4),   # the round pivot on the tongue
    ]
    hands = held((.42, -.6, 1), size=HAND / 1.85, seed=4, at=(0, *yz(76, 28.8)), rx=-13, radius=18, long=16, deep=-8,
                 thumb=((-58, 32, 34), (-86, 36, 6)), trigger=(-3, *yz(63.2, 30.4)), palm=True)
    emitter = [Piece(both(patch(2, 3.2, 8, 39, 5), lambda p: np.abs(p[:, 0]) - 36), lamp((20, 120, 140), .15), 2.4, .3)]      # the charge glows behind the bars
    return {"body": body, "hands": hands, "core": emitter,
            "charge": [Piece(place(ellipsoid((4.4, 4.4, 3.4)), at=tuple(spot), rx=tilt), lamp((255, 34, 16), 1), .9, .4)],
            "flash": flash(300, (0, yz(0, 22)[0], at(-6, 0)[0]))}


class Flat(list):
    """Pieces that the model file squashes along the gun to `depth` of their length.
    Bungie drew some guns with a long lens, and the game's own lens is short: a gun
    that reaches `depth` as far looks the same in the game as the whole one through
    the long lens. Colour, shade and the way surfaces face come from the whole gun."""
    def __init__(self, pieces, depth):
        super().__init__(pieces)
        self.depth = depth


LAUNCHER_DEPTH = .144


def launcher_whole():
    """Marathon 2's and Infinity's rocket launcher at its full length: two long
    barrels of the same size, the second one below the first and to its left, held
    together by two bands that run round both; a padded bar beside the lower barrel,
    a shoulder rest with a leather-lined arch, a trigger unit and a wooden grip.
    Columns and rows are pixels of the side drawing in the weapon display (Shapes
    collection 0, frame 41), which shows its right side, mirrored. The picture on the
    ground (collection 7, frame 14) agrees with it, and so do the ones in the player's
    hands (collection 1, frames 34 and 35), seen through a long lens.
    Origin = column 60 on the upper barrel's axis; -z = muzzle."""
    U = LAUNCHER_U
    AXIS, R, BAND_R = 7, 5.5, 6.05          # row of the upper barrel's axis; radii of barrels and bands
    LOW = np.array((-6.47, -9.03), np.float32)          # the lower barrel's axis from the upper's

    def pt(x, col, row):
        return x * U, (AXIS - row) * U, (col - 60) * U

    def rod(radius, c0, c1, r=.3, at=(0, 0)):
        return cyl(radius * U, (c0 - 60) * U, (c1 - 60) * U, (at[0] * U, at[1] * U), r=r * U)

    def both_rods(radius, c0, c1, r=.3):
        return union(rod(radius, c0, c1, r), rod(radius, c0, c1, r, LOW))

    def hull(radius, c0, c1, r=.3):         # round both barrels, straight between them
        z0, z1, low = (c0 - 60) * U, (c1 - 60) * U, LOW * U

        def f(p):
            t = np.clip(p[:, :2] @ low / (low @ low), 0, 1)
            d = np.hypot(p[:, 0] - t * low[0], p[:, 1] - t * low[1]) - radius * U + r * U
            h = np.abs(p[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2 + r * U
            return np.minimum(np.maximum(d, h), 0) + np.hypot(np.maximum(d, 0), np.maximum(h, 0)) - r * U
        return f

    def block(x0, x1, c0, c1, r0, r1, r):
        a, b = np.array(pt(x0, c0, r1)), np.array(pt(x1, c1, r0))
        return box(tuple((b - a) / 2), tuple((a + b) / 2), r=r * U)

    def side(points, half, r=.4, rounds=2, holes=(), x=0.):
        line = lambda q: [pt(0, *p)[2:0:-1] for p in q]
        f = slab(_smooth(line(points), rounds), [_smooth(line(h), rounds) for h in holes], lambda p: np.full(len(p), half * U, np.float32), r=r * U)
        return place(f, at=(x * U, 0, 0))

    def chain(points, radius):
        return union(*[cone(pt(*p), pt(*q), radius * U, radius * U) for p, q in zip(points, points[1:])], k=.15 * U)

    def ball(x, c, row, rx, rr):
        return ellipsoid((rx * U, rr * U, rr * U), pt(x, c, row))

    TUBE = M((31, 33, 38), metal=.45, gloss=.5, kind=M.METAL)
    BAND = M((84, 87, 90), metal=.45, gloss=.58, kind=M.METAL)
    PAD = M((50, 52, 57), metal=.1, gloss=.42, kind=M.PLAIN)
    REST = M((98, 98, 97), metal=.25, gloss=.5, kind=M.METAL)
    SHINE = M((168, 170, 172), metal=.55, gloss=.75, kind=M.METAL)
    LINING = M((44, 20, 12), gloss=.35, kind=M.LEATHER)
    CAP = M((48, 51, 54), metal=.5, gloss=.6, kind=M.METAL)
    seams = union(*[block(x + s * R - .3, x + s * R + .3, 2, 138, AXIS - y - .2, AXIS - y + .2, .05) for x, y in ((0, 0), LOW) for s in (-1, 1)])
    # The shoulder rest's outline, with an arch for the shoulder, and a small window ahead of it.
    arch = [(97.5, 43), (99, 37.5), (102, 32.5), (106, 29.6), (110.5, 28.8), (115, 30), (119, 33.5), (121.5, 38), (122.8, 43)]
    rest = [(84, 21), (84.5, 28), (87.5, 33), (91.5, 38.3), (94.5, 41.6), (97.8, 42)] + arch[1:-1] + [(123.5, 42), (126.6, 42), (131, 37), (137, 33), (143.5, 31), (146, 28), (147, 21)]
    liner = union(*[cone(pt(0, *a), pt(0, *b), .7 * U, .7 * U) for a, b in zip(arch[:-1], arch[1:])])

    def lining(p):                          # a strip of leather round the arch, wider than the plate
        q = p.copy()
        q[:, 0] = np.maximum(np.abs(p[:, 0] + .6 * U) - 1.3 * U, 0)
        return liner(q)
    # The grip is shaped for a right hand (Alex: "more ergonomic"): grooves for three fingers
    # in front, a hollow under the rail for the web of the thumb, a swell for the palm, a flared end.
    outline = [(55.6, 25.6), (56, 28.4), (57.1, 30.1), (56.6, 31.7), (57.7, 33.2), (57.2, 34.8), (58.3, 36.3), (57.7, 38.3), (57.8, 39.9),
               (59.5, 40.7), (64.3, 40.5), (66.1, 39.6), (65.7, 38), (64.5, 36), (64.5, 33.6), (64.5, 31.6), (63.6, 29.6), (62.6, 28), (63.4, 26.8), (64, 25.6)]
    line, rows = _smooth([pt(0, *q)[2:0:-1] for q in outline], 2), np.linspace(25, 41.5, 67)
    half = np.interp(rows, [25.4, 28, 30, 33.5, 36.8, 39.4, 41.5], [1.05, 1.3, 1.6, 1.95, 1.7, 2.1, 2.1])
    half = np.convolve(np.pad(half, 6, mode="edge"), np.ones(13) / 13, "valid")

    def thick(p):                           # half its width: slim under the thumb, full in the palm, wide at the end, oval all the way
        row, col = AXIS - p[:, 1] / U, p[:, 2] / U + 60
        off = (col - 60.6 - .11 * (row - 28)) / 4.6
        return (U * np.interp(row, rows, half) * np.sqrt(np.clip(1 - .62 * off * off, .2, 1))).astype(np.float32)
    wood = slab(line, [], thick, r=1.25 * U)

    def checks(p):                          # a panel of fine diamonds cut into each side, for the palm and the fingertips
        row, col = AXIS - p[:, 1] / U, p[:, 2] / U + 60
        u, v = (col - 61.1 - .11 * (row - 28)) / 2.1, (row - 33.4) / 3.6
        edge = np.sqrt(u * u + v * v) - 1
        saw = lambda t: np.abs((t / .62) % 1 - .5) * 2
        cuts = np.maximum(saw(col + .6 * row), saw(col - .6 * row)) ** 3
        return np.clip(-edge * 8, 0, 1) * cuts + .9 * np.exp(-(edge * 14) ** 2)     # the lines, and a border round them
    grip = place(lambda p: wood(p) + .8 * checks(p), at=(.6 * U, 0, 0))

    def grain(p):                           # runs down the grip
        x, down, across = p[:, 0], -p[:, 1], p[:, 2] + .18 * p[:, 1]
        lines = .6 * np.sin(.4 * x + .26 * across + 1.7 * np.sin(.02 * down + .04 * x)) + .4 * np.sin(.9 * x - .5 * across + 2 * np.sin(.028 * down + 1))
        return np.array([SHOTGUN_WOOD.rgb]) * (1 + .2 * lines[:, None] - .45 * checks(p)[:, None])
    return Flat([
        # the barrels: open at the muzzle, closed by a sunken cap at the back, a seam along each side
        Piece(cut(both_rods(R, 0, 145, .5), both_rods(4.5, -40, 30, .1), seams), TUBE, 2.7, .2),
        Piece(cut(both_rods(R, 143, 150, .45), both_rods(4.75, 120, 200, .1)), TUBE, 1.8, .3),
        Piece(both_rods(4.8, 27, 31), BLACK, 4, .15),
        Piece(both_rods(4.9, 143.5, 146.5, .1), BLACK, 3, .2),
        Piece(cut(both_rods(4.3, 145, 149.2, .7), both_rods(2.6, 148.7, 160, .2)), CAP, 1.8, .35),
        # the bands, crowned, and the plates that close the space between the barrels inside them
        *[Piece(cut(union(hull(BAND_R, a, b, .4), hull(BAND_R + .25, a + 3, b - 3, .3), k=.3 * U), hull(5.45, 0, 200)), BAND, 2.2, .16) for a, b in ((54, 66), (139, 151))],
        *[Piece(cut(hull(5.7, a + 3, b - 2), both_rods(R - .3, 0, 200)), TUBE, 2.6, .12) for a, b in ((54, 66), (139, 151))],
        # the padded bar on the lower barrel's right, its end plate, and the shoulder rest
        Piece(union(block(-1.9, 2.2, 80, 146.5, 15.8, 22.6, 1.5), block(-1.4, 1.7, 79.2, 147.5, 16.6, 21.8, .8), k=.5 * U), PAD, 2.6, .14),
        Piece(cut(block(-1.7, 2, 146, 149.6, 16.1, 22.2, .7), *[block(-1.2, 1.5, 149.4, 155, r, r + .5, .1) for r in (17.3, 18.6, 19.9)]), REST, 1.8, .35),
        Piece(cut(side(rest, 1.15, r=.55, rounds=1, x=-.6, holes=[[(90, 27.5), (95, 27.5), (95, 31), (92.8, 33.6), (90.6, 31.5)]]),
                  lambda p: np.abs(p[:, 0] + .6 * U) - .3 * U + np.maximum(0, -side(rest, 5, r=.05, rounds=1)(p) - .5 * U) * 9), REST, 2.2, .2),
        Piece(lining, LINING, 2, .25),
        # the rail between the shoulder rest and the trigger unit
        Piece(block(-1.5, .3, 58, 88, 20.5, 26.6, .5), REST, 2.2, .2),
        # the trigger unit: a housing, its bright knobs, the guard and the trigger
        Piece(union(side([(50, 20.5), (62, 20.5), (63, 23.6), (61, 27.4), (57, 28.6), (52, 28), (49.5, 23.6)], .95, r=.4, x=.5), side([(30.5, 26.8), (30.5, 21.5), (33, 18.3), (62, 18.3), (62, 23), (39, 23), (37, 24.4), (36.4, 26.8)], .5, r=.3, rounds=1, x=.35), k=.2 * U), REST, 1.8, .35),
        Piece(union(ball(.6, 54, 19.8, 1.15, 1.45), block(-.3, 1.2, 52, 56, 18.4, 21.6, .3), block(-.4, 1.7, 57, 64, 21.5, 22.4, .3), ball(.95, 47.5, 25.6, .85, 1.0), k=.2 * U), SHINE, 1.3, .5),
        Piece(side([(33, 17.9), (62, 17.9), (62, 19.7), (39, 19.7), (37.8, 20.5), (37.8, 23.2), (40, 25), (52, 25.4), (52, 27.3), (40, 27.1), (35.4, 25.9), (33, 23.2)], .7, r=.5, rounds=1, x=1.05), SHINE, 1.5, .4),
        Piece(chain([(.6, 52, 21.9), (.6, 47.5, 22.5), (.6, 45, 23.8), (.6, 44, 24.9)], .6), REST, 1.4, .5),
        Piece(grip, M(SHOTGUN_WOOD.rgb, gloss=.42).painted(grain), 1.2, .55),
        Piece(ellipsoid((2.35 * U, .55 * U, .55 * U), pt(.6, 62.1, 38.9)), SHINE, 1.2, .35),      # its screw
    ], LAUNCHER_DEPTH)


LAUNCHER_U = 25.7 / 2.2         # one pixel of the drawing; weapons.mml scales by 2.2


def launcher():
    """The launcher over the player's left shoulder, its grip in the right hand."""
    S, U = 2.2, LAUNCHER_U
    hands = held((1.05, -.6, .5), size=HAND / S, seed=6, at=(.9 * U, (7 - 28.1) * U, 0), ry=2, radius=1.7 * U, palm=True,
                 trigger=(.6 * U, (7 - 24) * U, (46.5 - 60) * U * LAUNCHER_DEPTH),
                 thumb=((-1.7 * U / (HAND / S) - 9, 12, 6), (-1.7 * U / (HAND / S) - 5, 6, -22)))
    hands[1].shape = cut(hands[1].shape, ellipsoid((14, 14, 14), (45, -233, 4)))       # a stray speck of green on the palm
    gun = launcher_whole()          # its grip, the last two pieces, is a part of its own: one part holds 65535 points
    return {"body": Flat(gun[:-2], gun.depth), "grip": Flat(gun[-2:], gun.depth), "hands": hands}       # no flash: Bungie's has none, the rocket leaves smoke


def flamethrower():
    """Marathon 2's and Infinity's flamethrower, from its two in-hand pictures
    (idle, and firing lit by its own flame), the pickup and the side drawing in
    the weapon display (Shapes collection 0, frame 36). A black body, broad and
    deep in front and round like a helmet behind, with a hump on top and a
    raised plate along it that stops short of the back; a white nozzle and a
    pilot light on a strut; a fuel dial on the right shoulder; on the left a
    drum with a white cap, where the wooden handle for the left hand hangs; a
    wooden grip behind, and a grey hose down the right to the tanks on the
    player's back.
    Origin = the drawing's column 60, row 17; -z = muzzle."""
    U = 5.0

    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 60) * U, (17 - row) * U

    def yz(col, row):
        return at(col, row)[::-1]

    def pt(x, col, row):            # x in the drawing's pixels too, to the right of the middle
        return (x * U, *yz(col, row))

    def side(points, half, r, rounds=2, holes=()):
        width = half if callable(half) else lambda p: np.full(len(p), half * U, np.float32)
        return slab(_smooth([at(*c) for c in points], rounds), [_smooth([at(*c) for c in h], 2) for h in holes], width, r=r)

    def hull(sections, power, r=0):     # (column, half width, top row, bottom row), rounded lengthwise
        s = np.array(sections, float)
        c = np.linspace(s[0, 0], s[-1, 0], 60)
        return loft([(at(k, 0)[0], w * U, at(0, lo)[1], at(0, hi)[1]) for k, w, hi, lo in zip(c, *[PchipInterpolator(s[:, 0], s[:, i])(c) for i in (1, 2, 3)])], r=r, power=power)

    def chain(points, radii, k=0):
        return union(*[cone(pt(*p), pt(*q), a * U, b * U) for p, q, a, b in zip(points, points[1:], radii, radii[1:])], k=k)
    # The body: the deep front with the drum, and the round back over the grip.
    front = hull([(20, 14.4, 8.8, 28), (21, 16, 7.8, 30), (24, 17.2, 7.2, 34), (30, 18.4, 6.8, 37), (37, 18.8, 6.8, 37), (41, 18, 7.4, 35), (44, 15, 9, 29)], 3.8, 8)
    round_back = hull([(34, 17.8, 6.8, 27), (42, 18.6, 7.2, 24), (50, 18.6, 7.2, 22), (57, 18, 7, 21.4), (62, 16.8, 7.4, 21.4), (66, 14.8, 9, 21.4), (69.5, 12, 11.2, 21.4), (72.4, 8.6, 13.6, 21), (74.4, 4.6, 16, 20), (75.2, 1.8, 17.4, 19)], 2.1)

    def back(p):                    # narrower below, where it runs down into the grip
        t = np.clip((13 - 17 + p[:, 1] / U) / -8, 0, 1)
        g = (1 - .4 * t * t).astype(np.float32)
        return round_back(np.stack([p[:, 0] / g, p[:, 1], p[:, 2]], axis=1)) * g

    def ridge(p):                   # half the hump's width: narrow on top, spreading to the shoulders
        r = 17 - p[:, 1] / U
        c = p[:, 2] / U + 60
        return (np.interp(r, [0, 1, 3, 6.5, 10, 14], [6, 6.6, 8.6, 12, 13.6, 14]) * np.interp(c, [20, 56, 66, 74], [1, 1, .8, .5]) * U).astype(np.float32)
    TOP = [(20.6, 2.6), (22, 1.2), (26, 0), (32, -.7), (40, -.5), (48, .4), (54, 1.8), (58, 3.3), (62, 5.6), (65.6, 8.6), (68, 12)]
    hump = side([*TOP, (66, 16), (20.6, 16)], ridge, 6, rounds=1)
    plate = side([(c, r - .9) for c, r in TOP if 22 <= c <= 62] + [(65.6, 7.4), (66.4, 8.8), (65, 12), (22, 12)], 5.3, 3.4, rounds=0)
    groove = side([(21, -5), (66.6, -5), (66.6, 9.6), (62, 6.8), (58, 4.7), (54, 3.2), (48, 1.8), (40, .9), (32, .7), (26, 1.4), (21, 3)], .55, .8, rounds=0)
    lines = union(*[place(groove, at=(s * 5.8 * U, 0, 0)) for s in (-1, 1)])
    collar = both(lambda p: -front(p) - 2.4, box((200, 300, 1.4), (0, 0, at(26, 0)[0]), r=.5))
    knots = np.array([(9, 38, 33), (12, 46, 37), (14.4, 57, 35.6), (15.4, 66, 30), (15.5, 74, 26), (15.8, 81, 28), (16.4, 86, 36), (17, 90, 52), (17, 93, 80)], float)
    hose = PchipInterpolator(np.arange(9), knots)(np.linspace(0, 8, 41))
    # The dial, tilted up from the right shoulder towards the player.
    dial = dict(at=pt(11.8, 57.4, 5.9), rx=-56)
    R = 4.7 * U
    IRON = M((21, 22, 23), metal=.5, gloss=.5, kind=M.METAL)
    PLATE = M((30, 31, 33), metal=.5, gloss=.55, kind=M.METAL)
    WHITE_CAP = M((150, 151, 154), metal=.1, gloss=.65, kind=M.METAL)
    body = [
        Piece(cut(union(union(front, back, k=26), hump, k=10), lines, collar, place(cyl(R + 3.4, -7, 90, r=3), **dial), k=1.5), IRON, 2, .35),
        Piece(plate, PLATE, 1.8, .35),
        # muzzle: the white nozzle, the dark ring in it and the pilot light on its strut
        Piece(cut(cyl(4.8 * U, at(5, 0)[0], at(22, 0)[0], (0, yz(0, 13)[0]), r=3), cyl(3.5 * U, -900, at(16, 0)[0], (0, yz(0, 13)[0]), r=1)), WHITE_CAP, 1.8, .5),
        Piece(side([(8, 17), (22, 17), (22, 27), (15, 27), (10, 22.6)], 6, 6), IRON, 2.6, .3),
        Piece(union(ellipsoid((2.8 * U,) * 3, pt(0, 4.4, 21.4)), ellipsoid((2.6 * U,) * 3, pt(0, 16.6, 31.8)), chain([(0, 4.4, 21.4), (0, 16.6, 31.8), (0, 27, 38)], [1.1, 1.1, 1.6]), k=4), CHROME, 2, .4),
        # the dial on its short drum
        Piece(place(cut(cyl(R, -40, 9, r=3.4), cyl(R - 4, 5, 20, r=1)), **dial), CERAMIC_DARK, 1.5, .5),
        Piece(place(cyl(R - 4.4, 0, 5.8, r=.6), **dial), lamp((206, 206, 200), .16), 1.6),
        Piece(place(both(cyl(R - 6, 2, 6.6, r=.3), cut(box((20, 20, 20), (20, 20.5, 0), r=.2), place(box((40, 20, 20), (0, -20, 0), r=.2), rz=16))), **dial), lamp((196, 16, 10), .3), .9, .6),
        Piece(place(union(*[place(box((.6, 2.1, .7), (0, R - 7.6, 6.2), r=.2), rz=a) for a in (75, 50, 25, 0)]), **dial), BLACK, .6, .8),
        # the drum on the left with its white cap, and the wooden handle under it
        Piece(union(cyl(8.4 * U, -23.7 * U, -18.4 * U, center=yz(32, 35.4), r=6, axis=0), cyl(6.8 * U, -19.4 * U, -9 * U, center=yz(32, 36), r=4, axis=0), k=2), IRON, 1.8, .45),
        Piece(both(ellipsoid((5 * U, 6.4 * U, 6.4 * U), pt(-23.8, 32, 35.4)), lambda p: p[:, 0] + 23.6 * U), WHITE_CAP, 1.8, .45),
        Piece(chain([(-26.4, 32, 38), (-28, 32, 41.4)], [3.6, 3.9]), WHITE_CAP, 1.8, .4),
        Piece(chain([(-28, 32, 42), (-28.8, 32, 47), (-29.4, 32, 60)], [3, 4, 3.8], 6), SHOTGUN_WOOD, 2, .35),
        Piece(chain([(-29.4, 32, 61), (-29.4, 32, 65)], [4.6, 4]), WHITE_CAP, 2.2, .35),
        # the trigger under its arch, the grip and the hose
        Piece(side([(44, 17), (60, 17), (60, 21.4), (56, 21.2), (50, 21.4), (45, 24)], 4, 5), IRON, 2.2, .35),
        Piece(side([(57.6, 19), (60.4, 19), (60.2, 25), (59.4, 29.4), (56.8, 28.4), (58, 25)], 1.6, 3), CHROME, 1.8, .4),
        Piece(side([(61.6, 17), (62.4, 22), (65, 30), (66, 34), (64.6, 38), (65.4, 41), (67, 42), (67, 50), (72, 49.6), (80, 45), (80.2, 42), (78, 40), (78, 30), (76.4, 26), (73, 24.6), (72.6, 17)], 4, 12), SHOTGUN_WOOD, 2.2, .35),
        Piece(chain(hose, [2.3] * len(hose)), M((92, 94, 98), metal=.4, gloss=.5, kind=M.METAL), 1.8, .4),
    ]
    hands = held((.4, -.6, 1), size=HAND / 2, seed=6, at=pt(0, 72, 26.2), rx=-13, radius=4 * U, long=14, deep=-6,
                 thumb=((-54, 30, 32), (-80, 34, 6)), trigger=pt(0, 59.6, 23), palm=True) \
        + held((-.7, -.55, 1), size=HAND / 2, seed=7, at=pt(-29.8, 32, 43), radius=4 * U, mirror=True, palm=True)
    return {"body": body, "hands": hands,
            # the dial's needle, straight up; weapons.mml puts it on the dial and turns it with the fuel left (Alex)
            "needle": [Piece(union(cone((0, -1, 7.4), (0, R - 8, 7.4), 1.5, .7), cyl(2.8, 5.4, 9, r=1), k=.5), M((20, 20, 22), gloss=.5), .8, .6)],
            "pilot": [Piece(ellipsoid((5, 5, 12), pt(0, 1.6, 20)), lamp((90, 150, 255), 1), 2)],
            "flash": flash(230, pt(0, 2, 13))}


def alien():
    """Marathon 2's and Infinity's alien weapon, seen from behind over its butt.
    Laid out in the pixels of its picture on the ground (Shapes collection 7,
    frame 15), x across, c along (0 = muzzle) and r down, but less than half as
    long as there: Bungie's in-hand picture has much less perspective than the
    game. A living thing: a soft magenta body with a fat lobe on either side, five
    horny plates that overlap along its back up to a spike over the muzzle, and
    from under the last one a smooth yellow shell that runs back over the butt.
    The player's hands never show, as in the original."""
    U, LONG = 12.0, .45             # the scale is in weapons.mml
    F32 = np.float32
    ease = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

    def pix(p):                     # x, c and r of points, all in drawing pixels
        return p[:, 0] / U, p[:, 2] / (U * LONG) + 60, 8 - p[:, 1] / U

    def pt(x, c, r):
        return x * U, (8 - r) * U, (c - 60) * U * LONG

    def strand(points, sides=1.0):  # round, through (x, c, r, radius) points; sides squeezes it sideways
        a = np.array(points, float)
        t = np.arange(len(a))
        a = PchipInterpolator(t, a)(np.linspace(0, len(a) - 1, 5 * (len(a) - 1) + 1))
        return union(*[cone(pt(*s[:3]), pt(*e[:3]), s[3] * U, e[3] * U) for s, e in zip(a, a[1:])], k=6)

    def shell(half, top, base, power=2.0):    # an arch over the back: half its width, its top row and the row it stands on, all along c
        def f(p):
            x, c, r = pix(p)
            w, t = half(c), top(c)
            k = (np.abs(x / w) ** power + np.abs(np.minimum(r - base, 0) / (base - t)) ** power) ** (1 / power)
            return (np.maximum((k - 1) * np.minimum(w, base - t) * .8, (r - base - 3) * .9) * U).astype(F32)
        return f

    def span(a, b):                 # between two places along the gun
        return lambda p: np.maximum(pt(0, a, 0)[2] - p[:, 2], p[:, 2] - pt(0, b, 0)[2])
    PLATES = ((10.5, 20.5), (22, 33.5), (35, 46), (47.5, 58.5), (60, 71.5))

    def lift(c):                    # each plate stands up at its front edge and slopes down towards the player
        out = np.zeros_like(c)
        for a, b in PLATES:
            out = np.maximum(out, ease(c, a, a + 2.6) * (1 - .92 * ease(c, a + 3, b + 1.5)))
        return out
    back = shell(lambda c: 5.3 + 1.2 * lift(c) + .9 * ease(-c, -16, -8), lambda c: 3.9 - 1.1 * ease(-c, -16, -8) - 2.2 * lift(c), 9)
    lobes = union(*[strand([(s * 10.6, 3, 9.4, 3.7), (s * 11.6, 12, 9.3, 4.3), (s * 11.6, 40, 9.2, 4.6), (s * 11.4, 72, 9.0, 4.9), (s * 10.6, 88, 9.6, 4.6),
                            (s * 9.6, 97, 10.6, 4.4), (s * 11, 105, 11, 5), (s * 12.5, 116, 11.6, 5.6), (s * 12.6, 126, 12, 5.6)]) for s in (-1, 1)],
                  *[strand([(s * 12.6, 3.5, 8.6, 3.3), (s * 13.2, 20, 8.6, 3.5), (s * 13, 50, 8.8, 3.5), (s * 12.4, 84, 9.4, 3.2)]) for s in (-1, 1)], k=10)
    trunk = loft([(pt(0, 1, 0)[2], 9 * U, pt(0, 0, 17)[1], pt(0, 0, 6.6)[1]), (pt(0, 40, 0)[2], 10 * U, pt(0, 0, 15.5)[1], pt(0, 0, 6.6)[1]),
                  (pt(0, 90, 0)[2], 9 * U, pt(0, 0, 15.5)[1], pt(0, 0, 7)[1]), (pt(0, 126, 0)[2], 11 * U, pt(0, 0, 21)[1], pt(0, 0, 8)[1])], r=6, power=2.6)
    skin = union(lobes, trunk, k=16)

    def veins(p):                   # 1 along thin branching lines in the skin
        x, c, r = pix(p)
        d, y = c * LONG, r + .6 * np.abs(x)
        a = np.sin(x * .55 + 1.5 * np.sin(d * .33 + .4 * y) + .9 * np.sin(y * 1.1 - d * .5)) + .4 * np.sin(d * .9 + 1.7 * np.sin(x * .8))
        b = np.sin(d * .8 + 1.8 * np.sin(x * .6 + .5 * y) + .8 * np.sin(y * .9)) + .35 * np.sin(x * 2 - d * .6)
        return np.maximum(np.exp(-(a / .24) ** 2), .7 * np.exp(-(b / .22) ** 2))

    def hide(p):                    # the living skin: soft swellings, veins, and creases that run round the lobes
        x, c, r = pix(p)
        s = np.sign(x)
        swell = .20 * np.sin(c * .16 + 1.3 * s) * np.sin(r * .9 + c * .05) + .10 * np.sin(c * .55 + 2 * np.sin(r * .8 + s)) * np.sin(x * 1.1) + .035 * grain(p)[:, 0]
        crease = -.42 * np.exp(-((c - 84 - 1.6 * (r - 6) - 2 * s) / 1.7) ** 2) - .3 * np.exp(-((c - 101 + 1.2 * (r - 6)) / 1.6) ** 2)
        return (skin(p) - (swell + crease + .11 * veins(p)) * U * ease(np.abs(x), 5, 9)).astype(F32)

    def grain(p):
        x, c, r = pix(p)
        d = c * LONG
        return (np.sin(x * 2.1 + 2 * np.sin(d * 1.7 + r)) * np.sin(d * 2.3 + 2 * np.sin(x * 1.3)) + .6 * np.sin(x * .8 - d * 1.1 + 2 * np.sin(r * .7)))[:, None]

    def flesh(p):                   # deep in the folds beside the back, dusky on the flanks
        x, c, r = pix(p)
        a = np.abs(x)
        high = .66 * ease(a, 6.6, 11) * (1 - .8 * ease(r, 7, 12)) + .08
        high = high * (1 - .55 * np.exp(-((c - 84 - 1.6 * (r - 6) - 2 * np.sign(x)) / 3.0) ** 2))
        high = np.clip(high * (1 + .10 * grain(p)[:, 0]) * (1 - .18 * veins(p)) + .16 * np.exp(-((c - 40) / 26) ** 2 - ((a - 12) / 2.4) ** 2), 0, 1)[:, None]
        return np.clip(np.array([26, 0, 18]) * (1 - high) + np.array([78, 0, 51]) * high, 0, 255).astype(np.uint8)

    def horn(p):                    # the plates: bright lips, dark where one goes under the next
        x, c, r = pix(p)
        up = lift(c) * (1 - .7 * ease(np.abs(x), 3.4, 6.6))
        up = up * (1 - .3 * ease(x, .5, 5)) * (.86 + .14 * np.sin(x * 1.5 + c * .9))     # lit from the left, in patches
        fine = .5 + .5 * np.sin(np.arctan2(8 - r, x) * 46 + 3 * np.sin(c * .5))
        high = np.clip(.05 + .85 * up ** 2.4 * (.80 + .20 * fine) + .05 * grain(p)[:, 0], 0, 1)[:, None]
        return np.clip(np.array([26, 0, 17]) * (1 - high) + np.array([156, 0, 82]) * high, 0, 255).astype(np.uint8)

    def amber(p):                   # the shell: long streaks from front to back, olive down its sides
        x, c, r = pix(p)
        streak = np.sin(x * 2.4 + .5 * np.sin(c * .09) + .05 * c) * .5 + .5 * np.sin(x * 5.3 + 1.7 * np.sin(c * .06 + x))
        high = np.clip(.93 - .75 * ease(np.abs(x + .5), 2.8, 6.2) + .16 * streak + .05 * grain(p)[:, 0], 0, 1)[:, None]
        return np.clip(np.array([36, 29, 3]) * (1 - high) + np.array([152, 136, 8]) * high, 0, 255).astype(np.uint8)
    HIDE_ = M((70, 0, 43), gloss=0, kind=M.LEATHER)
    HORN = M((110, 0, 58), gloss=0, kind=M.PLAIN)
    AMBER = M((150, 134, 10), metal=.03, gloss=.52, kind=M.PLAIN)
    dome = lambda c: np.sqrt(np.clip(1 - ((80 - c) / 9.5) ** 2 * (c < 80), .0025, 1))      # its round front end
    hump = shell(lambda c: (5.1 + 1.5 * ease(c, 74, 122)) * dome(c), lambda c: 9 - 6.0 * dome(c), 9, 2.3)
    muzzle = cyl(4.6 * U, pt(0, -12, 0)[2], pt(0, 16, 0)[2], (0, pt(0, 0, 11)[1]), r=4)
    body = [
        Piece(cut(hide, muzzle), HIDE_.painted(flesh), 2.8, .5),
        Piece(cut(both(back, span(4, 76)), muzzle), HORN.painted(horn), 2.0, .5),
        # over the muzzle: a thin collar and the spike
        Piece(union(cut(both(shell(lambda c: 8.3 + 0 * c, lambda c: .9 + 0 * c, 8, 1.45), span(1.5, 6.5)), shell(lambda c: 7.1 + 0 * c, lambda c: 1.9 + 0 * c, 8, 1.45)),
                    cone(pt(0, 6, 1.6), pt(0, 5, -.7), .8 * U, .3 * U), k=9), M((84, 0, 48), gloss=0, kind=M.PLAIN), 1.6, .5),
        Piece(both(bump(hump, lambda p: .10 * U * np.sin(pix(p)[1] * 1.1 + .25 * np.abs(pix(p)[0])) * ease(pix(p)[1], 76, 90)), span(68, 124)), AMBER.painted(amber), 2.0, .5),
        # the shell's lower rim, which comes out from under the hide near the butt
        Piece(both(shell(lambda c: 8.1 * ease(c, 90, 100) + .01, lambda c: 6.4 + 0 * c, 10.5, 3), span(96, 125)), AMBER.painted(amber), 2.2, .5),
        Piece(cut(cyl(5.4 * U, pt(0, -1, 0)[2], pt(0, 10, 0)[2], (0, pt(0, 0, 11)[1]), r=10), muzzle), HORN, 3, .3),
    ]
    return {"body": body, "flash": flash(500, pt(0, -4, 23))}


def smg():
    """Infinity's submachine gun, one gun that fits all of its pictures: idle
    and firing (from behind), reloading (rolled to its right, from above), the
    pickup, and the side drawing in the weapon display (Shapes collection 0,
    frame 56). A steel receiver tube, closed by a flat cap, with a slimmer tube
    on top; a ring sight with a post in front and a stub sight at the back;
    a wide olive shroud round the barrel; flared steel sides that hold the drum;
    and a black pistol grip. Origin = the receiver tube's axis at its back;
    -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 100) * 7.8, (20.9 - row) * 11

    def yz(col, row):
        return at(col, row)[::-1]

    def side(points, rounds=2):
        return slab(_smooth([at(*p) for p in points], rounds), [], lambda p: np.full(len(p), 300, np.float32), r=1)

    def fit(shape, outline, k=9):
        return cut(shape, lambda p: -outline(p), k=k)
    front, back = at(53.5, 0)[0], at(104.5, 0)[0]
    top, slim = 73, 45                                      # the upper tube's axis and radius
    sight = at(93, 0)[0]                                    # the stub sight on it
    axis = 14                                               # the shroud's
    s0, s1, s2 = (at(c, 0)[0] for c in (-7, 25, 52))
    shroud = cut(union(cone((0, axis, s0 + 26), (0, axis, s1 + 20), 88, 118), cyl(118, s1 - 14, s2, (0, axis), r=12), k=16),
                 cyl(40, s0 - 100, s0 + 120, (0, axis), r=3), lambda p: p[:, 2] - s0 - 4, k=6)

    def flare(p):                   # steel sides that run down and out from the receiver
        half = np.interp(p[:, 1], (-76, -40, 0, 40), (90, 81, 69, 60)).astype(np.float32)
        return (np.abs(p[:, 0]) - half) * .9
    z0, z1 = at(56.5, 0)[0], at(78, 0)[0]
    sides = cut(flare, lambda p: 38 - p[:, 1], lambda p: p[:, 1] + 74, lambda p: p[:, 2] - front - 12, lambda p: back - 44 - p[:, 2], k=26)
    drum_hole = cyl(101, z0 - 4, z1 + 30, (0, -106), r=4)
    ring = cut(cyl(58, at(54, 0)[0], at(57.4, 0)[0], (0, top + slim + 54), r=3), cyl(50, -900, 0, (0, top + slim + 54), r=1))
    grip = fit(box((40, 220, 160), (0, *yz(95, 44)), r=26),
               side([(77, 27), (101, 27), (101, 32), (97, 34.5), (95, 37.5), (97, 40.5), (101, 45), (104.5, 51), (106, 57), (105, 60.5), (94, 60.5), (93, 54), (90, 48), (86, 43), (83.5, 40), (82, 36), (81, 32.5), (77, 32)]), 14)
    guard = cut(box((9, 54, 42), (0, *yz(80.4, 37.3)), r=8), box((30, 47, 35), (0, *yz(80.4, 37.3)), r=7))
    hook = [(79.4, 32), (80.4, 35), (80.5, 37.5), (79.6, 40), (78.2, 41)]
    # Parts of their own: weapons.mml draws them larger in the view from behind,
    # where Bungie's picture has less perspective than the game.
    shroud = [Piece(shroud, SMG_SHROUD, 3.4, .3), Piece(cyl(38, s0 + 90, s0 + 130, (0, axis)), BLACK, 5)]
    ring = [Piece(ring, SMG_CAP, 1.6, .45),
            Piece(cone((0, top + slim - 6, at(55.7, 0)[0]), (0, top + slim + 52, at(55.7, 0)[0]), 6, 3.6), BLACK, 1.8, .4),
            Piece(box((16, 9, 15), (0, top + slim - 3, at(55.8, 0)[0]), r=4), SMG_CAP, 2.4)]
    body = [
        # The stub sight flows out of the upper tube, whose back end is round: from
        # behind there is one small tube on top and a larger one underneath (Alex).
        Piece(cut(union(cyl(67, front, back - 34, r=4),
                        union(cyl(slim, front, back - 4, (0, top), r=30), cone((0, 92, sight), (0, 132, sight), 40, 31), cone((0, 122, sight), (0, 150, sight + 2), 31, 31), k=12), k=5),
                  lambda p: 159 - p[:, 1], k=5), SMG_STEEL, 2.2, .35),
        Piece(cyl(slim + 3.5, back - 44, back - 30, (0, top), r=4), SMG_STEEL, 2.2, .4),
        # The collar at the back, and the cap in it.
        Piece(cut(cyl(71, back - 38, back, r=5), cyl(63, back - 5, back + 20, r=2)), SMG_STEEL, 2.2, .4),
        Piece(cyl(63.5, back - 12, back - 4), SMG_CAP, 3),
        Piece(union(*[cone((x, y, front + 30), (x, y, back - 46), 4, 4) for x, y in ((68, 10), (-68, 10), (66, -8), (-66, -8))]), SMG_STEEL, 2, .4),   # rails along it
        Piece(cut(sides, drum_hole, cyl(66, -900, 200)), SMG_STEEL, 3, .3),
        Piece(place(cyl(21, -5, 5, r=2), at=(0, 157, sight), rx=90), BLACK, 2.4),        # the sight's hollow top
        Piece(grip, SMG_GRIP, 3, .3),
        Piece(guard, SMG_GRIP, 2.2, .35),
        Piece(union(*[cone((0, *yz(*p)), (0, *yz(*q)), a, b) for p, q, a, b in zip(hook, hook[1:], (10, 9, 8, 7), (9, 8, 7, 5))], k=2), BRIGHT, 2.2, .4),
    ]
    size = 1.6
    hands = held((.3, -.5, 1), size=size, seed=1, at=(0, *yz(95, 45)), rx=-20, radius=38, long=16, deep=-4,
                 thumb=((-52, 70, 30), (-58, 78, -20)), trigger=(-4, *yz(80.8, 38)), palm=True)
    drum = [Piece(cyl(99, z0, z1 - 14, r=9), SMG_STEEL, 3, .3),
            Piece(cut(cyl(99, z1 - 16, z1, r=5), cyl(90, z1 - 5, z1 + 20, r=2)), SMG_STEEL, 2.6, .35),
            Piece(cyl(90.5, z1 - 12, z1 - 4), SMG_DARK, 4),
            # Its mouth, with the first cartridges showing.
            Piece(cut(box((30, 26, 62), (6, 94, (z0 + z1) / 2 + 26), r=6), box((14, 40, 50), (14, 116, (z0 + z1) / 2 + 26), r=3)), SMG_CAP, 2.4, .35),
            Piece(cone((14, 100, (z0 + z1) / 2 - 14), (14, 100, (z0 + z1) / 2 + 62), 12, 12), BRIGHT, 2.4, .4)]
    # The other hand carries the drum from below: palm up, fingers forward, thumb out.
    pieces, _ = suit_hand((16, 20, 12, 6), ((-30, 58, -40), (-44, 74, -66)), seed=9, palm=True)
    offhand = moved(from_hand(pieces, [[0, -1, 0], [-1, 0, 0], [0, 0, 1]], (-27, 0, -78), size), ry=-46)
    offhand = moved(offhand, at=(-14, -97, (z0 + z1) / 2 + 40), rx=34)
    return {"body": body, "shroud": shroud, "ring": ring, "hands": hands, "drum": drum, "offhand": offhand}


def casing(length, radius):
    def make():
        h = length / 2
        return {"body": [Piece(cut(union(cyl(radius, -h, h, r=2), cyl(radius * 1.12, h - 5, h, r=1.5)),
                                   cyl(radius * .8, -h - 20, h * .6, r=1), cyl(radius * .3, h - 2, h + 9, r=.5),
                                   torus(radius * 1.05, 2.2, (0, 0, h - 8))), BRASS, 1.8, .3)]}
    return make


# Marathon 1. Each is shaped after that game's own sprite (collection 1 of
# its Shapes), seen from the same angle; the hands are the same outfit.
def _clean(pic, m, k=2):
    """A colour area with clean edges: gaps closed, holes filled, specks gone."""
    m = ndimage.binary_fill_holes(ndimage.binary_closing(m, iterations=k))
    return ndimage.binary_opening(m, iterations=1) & pic.alpha


def _largest(m, n=1):
    lab, k = ndimage.label(m)
    if not k:
        return m
    sizes = ndimage.sum(m, lab, range(1, k + 1))
    return np.isin(lab, 1 + np.argsort(sizes)[::-1][:n])


def m1_fist():
    """The fist of all three games: the player's LEFT hand, after its three
    in-hand pictures. Marathon 2 and Infinity mirror it for the right hand. A curved steel plate with four studs lies over the front of the
    fist; at the index finger it narrows to a ball joint, from which a flat steel
    strap runs down past the thumb to a band round the forearm. Brown straps
    cross at the wrist. Modelled in hand axes: -x palm, y thumb, z elbow."""
    pieces, hand = suit_hand((78, 98, 62), ((-70, 13, -74), (-72, -4, -76)), seed=2, length=460, palm=True)
    # Front of the closed fist at each finger, and past its ends.
    ys, front = [-56], []
    for f in FINGERS[::-1]:
        a, b = (hand.joints[f"{f}-phalanx-{j}"] for j in ("proximal", "intermediate"))
        ys.append(a[1])
        front.append(min(a[2], b[2]) - 13.5)
    front = PchipInterpolator(ys + [38], [front[0] + 17] + front + [front[-1] + 9])
    slope = front.derivative()
    MIDDLE, HALF = -26, 33          # the plate reaches from the knuckles to the second joints

    def plate(p):
        x, y, z = p.T
        y_ = np.clip(y, -56, 38)
        across = (x - MIDDLE) / HALF
        d = (z - front(y_) - 13 * np.abs(across) ** 3) / np.hypot(np.hypot(1, slope(y_)), 1.2 * across ** 2)
        out = np.stack([np.abs(x - MIDDLE) - HALF + 4 * np.cos(np.clip((y + 8) / 44, -1, 1) * np.pi / 2), np.abs(y + 8) - 44], 1) + 4     # its corners flare out
        edge = np.linalg.norm(np.maximum(out, 0), axis=1) + np.minimum(out.max(1), 0) - 4
        q = np.stack([edge, np.abs(d) - 2.4], 1) + 1.2
        return (np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - 1.2).astype(np.float32)

    def strap(points, thick=1.9):
        """A flat strap through (z, x, y, half its width) points, lying on the thumb's side."""
        z, x, y, w = np.array(points, float).T
        x, y, w = (PchipInterpolator(z, v) for v in (x, y, w))
        slope = y.derivative()

        def f(p):
            t = np.clip(p[:, 2], z[0], z[-1])
            q = np.stack([np.abs(p[:, 0] - x(t)) - w(t), np.abs(p[:, 1] - y(t)) / np.hypot(1, slope(t)) - thick,
                          np.abs(p[:, 2] - t)], 1) + [1, 1, 0]
            return (np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q[:, :2].max(1), 0) - 1).astype(np.float32)
        return f
    steel = M((56, 58, 62), metal=.85, gloss=.7, kind=M.METAL)
    ball = (-24, 41, -70)
    knuckles = [(MIDDLE + 6, y, float(front(y)) - 3) for y in ys[1:]]
    loop = lambda at, tilt, turn: place(cut(cyl(32, -4.2, 4.2, r=2.5), cyl(27.5, -10, 10)), at=at, rx=tilt, ry=turn)
    pieces += [
        Piece(union(plate, strap([(-101, MIDDLE, 38, 17), (-92, MIDDLE, 39, 9), (-80, -24, 40, 6), (-70, -24, 41, 6)], 2.3), k=5), steel, 1.2, .35),
        Piece(union(*[union(cyl(8, k[2] - 3, k[2] + 2, k[:2], r=1), ellipsoid((6.3, 6.3, 7.5), (k[0], k[1], k[2] - 4)), k=1.5) for k in knuckles]), BRIGHT, 1.2, .5),
        Piece(place(torus(9.5, 2.6, (0, 0, 0), axis=1), at=ball), M1_GUNMETAL, 1.2, .5),
        Piece(ellipsoid((8, 8, 8), ball), BRIGHT, 1.2, .5),
        Piece(strap([(-66, -24, 41, 4.5), (-52, -23, 46, 5), (-34, -20, 49, 5.5), (-12, -15, 45, 5.5), (12, -10, 37, 6), (40, -8, 33.5, 8), (64, -7, 34, 9)]), steel, 1.3, .5),
        Piece(union(loop((-3, 0, 27), 15, 6), loop((-3, 0, 29), -13, -8)), STRAP, 1.7, .4),
        Piece(place(cut(cyl(36, -8, 8, r=2), cyl(30.5, -14, 14)), at=(-3, 0, 66), rx=-5), M1_GREY, 1.8, .4),
        Piece(union(*[ellipsoid((4, 4, 4), (-3 + 36 * np.cos(a), 36 * np.sin(a), 66 + 3 * np.sin(a))) for a in np.radians((95, 180, 265, 0))]), BRIGHT, 1.2, .5),
    ]
    # Seen from the player: the arm rises nearly upright, the palm faces us and
    # the thumb is on the left. weapons.mml turns it for the punch.
    z = np.array([-.06, -1, .35])
    z /= np.linalg.norm(z)
    x = np.array([-.25, 0, -1.0])
    x -= z * (x @ z)
    x /= np.linalg.norm(x)
    return {"body": from_hand(pieces, np.stack([x, np.cross(x, z), z], axis=1), (0, 0, -60), 1.0)}


def m1_magnum():
    """Marathon 1's magnum, one gun that fits all of its pictures: idle and
    firing (from behind, then its top as it kicks), reloading (its top), the
    pickup, and the side drawing in the game's weapon display (Shapes
    collection 0, bitmap 14). A near-black barrel housing with vents and a round
    muzzle, over a rounded brown foregrip wider than it (Alex); a bright fluted
    cylinder bulging out on both sides (Alex) in front of a dark round shield;
    a long scope (Alex) with clear glass (Alex); the hammer low on the shield
    where Alex put it; a grey trigger guard and a maroon grip flaring back at the bottom.
    Held in the right hand (Alex, 2026-12-31, as in Bungie's reload), the index finger on the trigger.
    Origin = middle of the grip; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 65) * 7.2, (42 - row) * 7.2

    def yz(col, row):
        return at(col, row)[::-1]
    axis, sight = at(0, 17.5)[1], at(0, 4.2)[1]                 # heights of the barrel and the scope
    front, back = at(23, 0)[0], at(65.5, 0)[0]
    (z0, y0), (z1, y1) = at(7, 36), at(41.5, 19.5)
    (h0, y2), (h1, y3) = at(7, 21), at(63, 10)
    c0, c1 = at(43, 0)[0], at(57.5, 0)[0]
    shine = _sheen((23, 24, 27), (128, 131, 136), 0, 60)
    housing = box((33, (y3 - y2) / 2, (c0 - 3 - h0) / 2), (0, (y2 + y3) / 2, (h0 + c0 - 3) / 2), r=15)     # up to the cylinder, which only the rail crosses
    tilt = -14
    grip = _smooth([at(*p) for p in ((57, 23), (64, 16), (70, 18), (71.5, 23), (69.5, 30), (71, 38), (75, 44), (80, 48.5), (72, 52), (57, 58), (55.5, 56),
                                     (60, 52), (60.5, 48), (58, 44), (58.5, 41), (57, 37), (59, 33), (58, 28))])
    handle = slab(grip, [], lambda p: np.where(p[:, 1] < at(0, 52)[1], 27, 25).astype(np.float32), r=12)
    tang = at(0, 28)[1]

    def steel(v):                   # the cylinder: worn mid-grey steel, darker in its flutes and rings (Alex: it looked blank from above)
        out = np.hypot(v[:, 0], v[:, 1] - axis)
        k = np.clip((out - 49) / 7, 0, 1)[:, None]
        streak = .92 + .08 * np.sin(np.arctan2(v[:, 0], v[:, 1] - axis) * 24)[:, None]
        return ((np.array([26, 27, 30]) * (1 - k) + np.array([112, 115, 121]) * k) * streak).astype(np.uint8)
    hook = [(53.4, 22.5), (54.4, 24.8), (54.8, 27.2), (54.2, 29.6), (52.8, 31.4), (50.8, 32.4)]
    body = [
        Piece(cut(housing, *[box((8, 3.4, (h1 - h0) * .235), (side * 34, y, (at(11, 0)[0] + at(38, 0)[0]) / 2), r=1.5) for side in (-1, 1) for y in (axis - 9, axis + 4, axis + 17)]),
              DARK.painted(shine), 1.6, .5),                                       # barrel housing with its vents
        Piece(cut(union(cyl(38, at(1, 0)[0], h0 + 10, (0, axis), r=10), cyl(43, h0 - 14, h0 + 10, (0, axis), r=4)), cyl(17, -700, at(3, 0)[0] + 40, (0, axis), r=2)), DARK.painted(shine), 2.4, .3),  # muzzle
        Piece(slab([at(12, 11), at(12, 6), at(20, 5.5), at(21, 8), at(38, 9.5), at(38, 11)], [], lambda p: np.full(len(p), 9, np.float32), r=2.5), DARK, 2, .3),  # front sight and its ramp
        Piece(cut(box((58, (y1 - y0) / 2, (z1 - z0) / 2), (0, (y0 + y1) / 2, (z0 + z1) / 2), r=30),
                  *[box((8, 3, 27), (side * 60, at(0, row)[1], at(14, 0)[0]), r=2) for side in (-1, 1) for row in (23.5, 26.5, 29.5, 32.5)]), M1_BROWN, 2.8, .25),  # brown foregrip (Alex), ribbed at the front
        # Scope: an open tube, so the clear glass lets you see through it
        # (Alex); a thin bright edge marks each lens.
        Piece(cut(union(cyl(22, front, back, (0, sight), r=6), cyl(27, back - 46, back, (0, sight), r=6), cyl(27, front, front + 40, (0, sight), r=6),
                        *[box((11, 24, 16), (0, (sight + y3) / 2 - 8, at(c, 0)[0]), r=4) for c in (33, 44, 60)], k=3),
                  cyl(18.5, front - 40, back + 40, (0, sight), r=1)), DARK.painted(shine), 2.2, .3),
        Piece(union(*[cut(cyl(21, z - 2.5, z + 2.5, (0, sight), r=1), cyl(17, z - 20, z + 20, (0, sight), r=1)) for z in (back - 9, front + 9)]), BRIGHT, 1.4, .4),
        Piece(box((15, 7, (c1 + 78 - c0) / 2), (0, y3 + 4, (c0 + c1 - 2) / 2), r=2.5), DARK.painted(shine), 1.8, .3),
        # The round shield behind it, narrowing to the back, with the hammer's slot.
        # It stops short of the scope, which stands on its own mounts on a flat rail (Alex).
        Piece(cut(union(cyl(54, c1 + 3, c1 + 38, (0, axis - 2), r=16),
                        ellipsoid((46, 50, 44), (0, axis - 4, c1 + 24)), k=20), box((8, 34, 40), (0, axis, at(67, 0)[0] + 18), r=3), box((8, 14, 60), (0, axis + 28, c1 + 30), r=2)), DARK.painted(shine), 2.6, .3),   # the slot goes right through at the top, to the cartridge
        Piece(cut(handle, lambda p: tang - p[:, 1] - .5 * p[:, 2]), M1_BROWN, 2.6, .25),
        Piece(both(handle, lambda p: tang - p[:, 1] - .5 * p[:, 2]), DARK.painted(shine), 2.6, .25),   # the dark frame above the hand, as seen from behind
        Piece(union(*[cut(cyl(17, a, b, (yz(67, 45)), r=2, axis=0), box((3, 2.5, 13), (c, *yz(67, 45)), r=.5)) for a, b, c in ((-26, 0, -26), (0, 26, 26))]), BRIGHT, 1.8, .3),  # screw
        Piece(cut(box((8, 47, 50), (0, *yz(50.5, 29.5)), r=7), box((30, 38, 41), (0, *yz(50.5, 29.5)), r=22)), M1_GREY, 2.2, .3),   # trigger guard
        Piece(union(*[cone((0, *yz(*p)), (0, *yz(*q)), a, b) for p, q, a, b in zip(hook, hook[1:], (6.5, 6, 5.5, 5, 4.5), (6, 5.5, 5, 4.5, 3.5))], k=2), BRIGHT, 1.6, .4),  # trigger, hooked forward (Alex)
    ]
    hands = held((-.15, -.7, 1), size=HAND / 1.27, seed=3, at=(0, *yz(65, 39)), rx=tilt, radius=33, trigger=(0, *yz(51, 28)))
    # Reloading: the other hand brings a steel magazine with a brass round at
    # its top and a red dot, then pushes it home with an open palm.
    magazine = [
        Piece(cut(box((14, 72, 27), r=5), box((9, 20, 21), (0, 72, 0), r=2), *[box((3, 46, 2.5), (side * 14, -8, z), r=1) for side in (-1, 1) for z in (-12, 12)]), BRIGHT, 2, .3),
        Piece(union(cyl(8.5, -20, 10, (0, 64)), cone((0, 64, -22), (0, 64, -9), 3, 8)), BRASS, 1.4, .4),
        Piece(ellipsoid((3, 5, 5), (-14, 52, 0)), M((190, 16, 12), gloss=.6, kind=M.PLAIN), 1.2),
    ]
    loader = magazine + held((-.1, -.7, .8), size=HAND / 1.27, seed=5, at=(0, -62, 0), radius=22, mirror=True)
    pieces, hand = suit_hand((6, 9, 7, 13), ((-22, 44, -60), (-30, 62, -78)), seed=6)
    push = np.array([.5, -.85, .15])
    push /= np.linalg.norm(push)
    back_of = np.array([0, 0, -1.0]) + push * push[2]
    back_of /= np.linalg.norm(back_of)
    palm = from_hand(pieces, np.stack([back_of, np.cross(push, back_of), push], axis=1) * [[-1], [1], [1]], (-14, 0, -60), HAND / 1.27)
    # Cylinder, bright and fluted, bulging on both sides (Alex). It turns by one
    # chamber with each shot (Alex). It looks the same after that turn, so the
    # model has it twice: weapons.mml shows the one that turns during the turn
    # and the still one the rest of the time, and nothing has to turn back.
    cylinder = [Piece(cut(cyl(57, c0, c1, (0, axis), r=7), *[cyl(14, c0 - 40, c1 - 30, (62 * np.sin(q), axis + 62 * np.cos(q)), r=6) for q in np.radians(np.arange(0, 360, 60))],
                  *[cut(cyl(70, z - 1.6, z + 1.6, (0, axis)), cyl(54.5, z - 5, z + 5, (0, axis))) for z in (c1 - 9, c1 - 16)]), M1_STEEL.painted(steel), 1.6, .4)]
    rounds = [(26 * np.sin(q), axis + 26 * np.cos(q)) for q in np.radians(np.arange(0, 360, 60))]       # the backs of its six cartridges
    cylinder += [Piece(union(*[cyl(11, c1 - 6, c1 + 1.5, at_, r=1) for at_ in rounds]), BRASS, 1.4, .4),
                 Piece(union(*[cyl(4.5, c1 - 6, c1 + 2.2, at_, r=.6) for at_ in rounds]), M1_GREY, 1.2, .4)]
    # A part of its own, so weapons.mml can swing it back and forward (Alex). Its
    # head narrows forward into a pointed firing pin that goes through the shield
    # and rests on the back of the top cartridge (Alex).
    hammer = [
        Piece(union(cone((0, axis - 26, at(64, 0)[0]), (0, axis + 18, at(68, 0)[0]), 6.5, 6), box((7, 21, 6), (0, axis + 9, at(69, 0)[0]), r=3), box((7, 5, 12), (0, axis + 27, at(70, 0)[0]), r=3),
                    loft([(c1 + 24, 4.4, axis + 20, axis + 32), (at(68, 0)[0], 6.4, axis + 6, axis + 33)], r=1.5, power=5), k=5), M1_GREY, 1.6, .35),
        Piece(cone((0, axis + 26, c1 + 27), (0, axis + 26, c1 + 4.5), 4.6, 1.6), BRIGHT, 1, .5),
    ]
    return {"body": body, "cylinder": cylinder, "cylinder_turn": cylinder, "hammer": hammer, "hands": hands, "loader": loader, "palm": palm, "flash": flash(260, (0, axis, at(-5, 0)[0]))}


def _sheen(dark, light, x0=10, x1=150):
    """Paint for a dark housing whose right side catches a soft light."""
    dark, light = np.array(dark, np.float32), np.array(light, np.float32)

    def f(v):
        t = np.clip((v[:, 0] - x0) / (x1 - x0), 0, 1)[:, None] ** 1.5
        return np.clip(dark + (light - dark) * t, 0, 255).astype(np.uint8)
    return f


def m1_rifle():
    """Marathon 1's assault rifle, one gun that fits all of its pictures: idle
    (from behind and above), reloading (the whole front, from the side), the
    pickup, and the side drawing in the game's weapon display (Shapes
    collection 0, bitmap 17). A fat barrel: a smooth body, an opening over the
    top with heat sink plates (Alex), a lip, and a tip of three
    steps, the largest with a black back half (Alex). Under it
    hangs a drum of smooth grenade cylinders with a band round the middle
    (Alex), a small grenade barrel at its centre. Behind: the receiver, a
    trigger inside a pale guard, a pistol grip, and an open stock with a pale
    strip curving down beneath it.
    Origin = on the barrel's axis, by the red lights; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return (col - 44.5) * 14 + 99, (13 - row) * 14

    def turned(*steps):             # a ring or cylinder per (z from, z to, radius)
        return union(*[cyl(r, a, b, r=min(8, (b - a) / 3)) for a, b, r in steps])
    shine = _sheen((22, 23, 26), (165, 168, 173), 0, 125)
    reach = np.radians(63)          # the plates sit in an opening over the top; the rest of the barrel is smooth (Alex)

    def opened(p):
        return (np.abs(p[:, 0]) * np.cos(reach) - p[:, 1] * np.sin(reach)).astype(np.float32)
    plates = union(cyl(104, -232, -96, r=2), *[place(box((13.5, 12, 66), (0, 109, 0), r=3), at=(0, 0, -164), rz=a) for a in np.arange(-56, 57, 16)])
    drum = -190                     # its middle, below the barrel
    around = [(165 * np.sin(a), drum + 165 * np.cos(a)) for a in np.radians(np.arange(80, 320, 40))] + [(-154, -64), (154, -64)]
    front, back = at(21, 0)[0], at(67, 0)[0]
    tubes = union(*[cyl(55, front, back, p, r=22) for p in around])
    # The ring in front of the plates: thick, and it reaches back over them, so
    # only a short piece of the heat sink shows (Alex). Its back is in the dark,
    # and it leaves room for the two cylinders that lie against the barrel.
    rear_edge = -178
    nests = [cyl(59, front - 8, back, p, r=18) for p in around[-2:]]

    def bevel(p):                   # its front edge slopes in, so the slim tip stands clear of it
        return ((np.hypot(p[:, 0], p[:, 1]) - 131 - (p[:, 2] + 306) * .4) * .93).astype(np.float32)
    outline = [at(*p) for p in ((66, 8), (72, 8), (73, 3), (86, 3), (87, 6), (93, 9), (113, 8), (114, 5.5), (117, 5.5), (118, 14), (124, 25), (125, 27.5), (122, 27),
                                (117, 22), (94, 21.5), (92.5, 28), (94.5, 31), (98, 42), (92, 45), (86, 49), (84, 47), (83, 44), (70, 37), (66, 35))]
    fingers = [at(*p) for p in ((73, 23), (84, 23), (84, 28), (81, 30), (88.5, 37), (91, 43), (88, 45.5), (86, 45), (84, 41), (74, 31))]
    # The cutout follows the stock at an even margin, to save weight (Alex).
    opening = [at(*p) for p in ((106.8, 10.7), (111, 10.7), (114.6, 9.4), (115.5, 9.8), (117.3, 17), (116.7, 17.7), (107, 17.7), (106.2, 17), (106.2, 11.3))]
    rear = slab(_smooth(outline), [_smooth(fingers), _smooth(opening, 1)], lambda p: np.where(p[:, 1] > at(0, 22)[1], 40, 22).astype(np.float32), r=9)

    def pale(p):                    # the guard in front of the fingers, and the strip below the stock
        col, row = (p[:, 2] - 99) / 14 + 44.5, 13 - p[:, 1] / 14
        guard = np.maximum(23 - row, col - 74 - (row - 31) * .85)
        strip = np.maximum(94 - col, 19.5 + np.maximum(col - 115, 0) * .9 - row)
        return np.minimum(guard, np.maximum(strip, 98 - col)) * 14

    # The housing over the top, black (Alex), with the three lights down its
    # left side and a notch along the middle with a pale edge (Alex): the box on
    # the pickup and the dark top seen behind the plates in the hand. It rises
    # towards the back, so the plates show over it.
    def height(z):
        return np.interp(z, (-92, 40), (131, 160)).astype(np.float32)

    def shell(p, reach=np.radians(60)):
        side = np.abs(p[:, 0]) * np.cos(reach) - p[:, 1] * np.sin(reach)
        return np.maximum(np.maximum(np.hypot(p[:, 0], p[:, 1]) - height(p[:, 2]), side), np.abs(p[:, 2] - 77) - 169)

    def floor(p):
        return np.maximum(np.maximum(np.abs(p[:, 0]) - 15, np.abs(p[:, 1] - height(p[:, 2]) + 15) - 6), np.abs(p[:, 2] - 73) - 177)

    def light(z, a=np.radians(-41)):
        return ellipsoid((8, 8, 8), ((height(z) + 1) * np.sin(a), (height(z) + 1) * np.cos(a), z))
    top = [
        Piece(cut(shell, lambda p: np.maximum(np.abs(p[:, 0]) - 15, height(p[:, 2]) - 14 - p[:, 1])), BLACK, 2.8, .2),
        Piece(floor, M1_GREY.painted(lambda v: np.where(v[:, :1] < -8, 178, 84).repeat(3, 1).astype(np.uint8)), 2, .3),
        Piece(union(*[light(z) for z in (-58, 60, 178)]), lamp((240, 30, 20), .9), 2),   # Alex: 3
        Piece(slab([at(55, 1.8), at(63, 3), at(71, 4), at(71, 9), at(55, 9)], [], lambda p: np.full(len(p), 26, np.float32), r=5), M1_GUNMETAL, 2.6, .25),
    ]

    # What the weapon display draws on the receiver (Alex: "get some of this
    # detail"), the same on both sides.
    def disc(r, col, row, half, edge=3):
        z, y = at(col, row)
        return cyl(r, -half, half, (y, z), r=edge, axis=0)
    (z0, y0), (z1, y1) = at(80, 20.3), at(93, 11.6)
    z2, y2 = at(70, 15.5)
    zs, ys = at(101.5, 15)
    detail = [
        Piece(box((49, (y1 - y0) / 2, (z1 - z0) / 2), (0, (y0 + y1) / 2, (z0 + z1) / 2), r=5), M1_STEEL.painted(_sheen((58, 60, 65), (120, 123, 128), -100, 20)), 2.6, .25),  # the panel that stands out (Alex)
        Piece(union(disc(19, 83.4, 16.2, 58, 6), disc(19, 90.4, 16.2, 58, 6)), BRIGHT, 2.2, .25),  # its two bolts
        Piece(cut(ellipsoid((86, 86, 112), (0, y2, z2)), lambda p: p[:, 2] - z2), M1_STEEL.painted(_sheen((40, 42, 46), (150, 153, 158), y2 - 60, y2 + 80)), 2.6, .3),   # half-sphere behind the drum (Alex)
        Piece(cut(disc(37, 101.5, 15, 46), *[box((4, *size), (side * 46, ys, zs), r=1) for side in (-1, 1) for size in ((26, 4), (4, 26))]), M1_GREY, 2.4, .25),   # big screw
        Piece(union(disc(10, 90.5, 31, 27), disc(10, 94, 40, 27)), BRIGHT, 2, .25),    # rivets in the grip
        # Hammer (Alex): a neck leaning back with a spur for the thumb.
        Piece(union(cone((0, *at(90, 10)[::-1]), (0, *at(91.5, 5.6)[::-1]), 15, 11), box((13, 9, 24), (0, *at(93, 5)[::-1]), r=5), k=8), M1_GREY, 2.2, .25),
    ]
    body = [
        Piece(turned((-96, 420, 126)), M1_STEEL.painted(shine), 4, .2),
        Piece(plates, M1_GREY, 2.4, .3),                                             # heat sink plates (Alex)
        Piece(cut(both(turned((-306, rear_edge, 155)), bevel), cyl(121, -250, -100, r=1), *nests), M1_STEEL.painted(shine), 3, .2),
        Piece(cut(cyl(149, rear_edge - 6, rear_edge + 1.5, r=1.5), cyl(121, -250, -100, r=1), *nests), BLACK, 2.6, .25),
        Piece(cut(turned((-290, -98, 138)), opened), M1_STEEL.painted(shine), 3.5, .2),  # smooth on either side of the opening
        Piece(tubes, M1_STEEL.painted(_sheen((50, 52, 56), (140, 143, 148), -60, 210)), 3.4, .25),  # grenade cylinders (Alex)
        Piece(union(*[cyl(55.8, 96, 101, p, r=1) for p in around]), BLACK, 2.4),
        Piece(union(cyl(150, front + 30, back - 14, (0, drum), r=6), cyl(205, back - 14, back + 8, (0, drum), r=6)), BLACK, 4, .3),  # the drum's core and back plate
        # The grenade barrel at the front of the drum (Alex): a ribbed collar and a smooth, bright cap.
        Piece(cut(cyl(66, front - 40, front + 40, (0, drum - 14), r=6),
                  *[cyl(5, front - 60, front - 8, (66 * np.sin(a), drum - 14 + 66 * np.cos(a)), r=1) for a in np.radians(np.arange(0, 360, 18))]), M1_GUNMETAL, 2.6, .3),
        Piece(cut(cyl(50, front - 92, front - 30, (0, drum - 14), r=9), cyl(36, front - 130, front - 45, (0, drum - 14), r=3)), M1_STEEL.painted(_sheen((50, 52, 56), (165, 168, 173), -60, 60)), 2.6, .3),
        Piece(cyl(37, front - 50, front - 43, (0, drum - 14), r=1), BLACK, 2),       # dark inside: the grenades leave here (Alex)
        Piece(cut(rear, pale), M1_GUNMETAL, 3, .2),                                  # receiver, grip and open stock
        Piece(both(rear, pale), M1_GREY, 2.4, .25),
        Piece(cone((0, *at(83, 24)[::-1]), (0, *at(81, 29)[::-1]), 8, 6), BLACK, 2),  # trigger (Alex)
    ] + top + detail
    # The tip: three sizes of circle, each clearly smaller than the last (Alex).
    # Bungie drew it slim at rest and large in the reload, so it is a part of its
    # own, made as large as in the reload and drawn smaller the rest of the time
    # (keys in weapons.mml). Its neck reaches far into the ring to leave no gap.
    nose = [
        Piece(turned((-340, -185, 100), (-340, -298, 110), (-442, -388, 130)), M1_STEEL.painted(shine), 3, .2),  # the neck, and the front of the large one
        Piece(turned((-392, -334, 130)), BLACK, 3, .25),                             # its black back half
        Piece(turned((-514, -428, 86)), M1_STEEL.painted(_sheen((32, 33, 37), (150, 153, 158), 0, 82)), 2.6, .25),
        Piece(cut(union(turned((-575, -498, 43)), ellipsoid((40, 40, 20), (0, 0, -569)), k=4), cyl(25, -640, -520, r=3), k=4), M1_STEEL.painted(_sheen((40, 42, 46), (176, 179, 184), -16, 46)), 1.5, .5),
        Piece(cut(cyl(25, -530, -515, r=1), cyl(15, -560, -500, r=1)), BLACK, 1.6, .3),   # rim deep in the bore the bullets leave by (Alex)
    ]
    hands = held((.35, -.6, 1), size=1.55, seed=4, trigger=(0, -192, 603), at=(0, *at(88, 32)[::-1]), rx=-16, radius=34) \
        + held((-1, -.1, 1), size=1.6, seed=3, at=(-30, drum, -100), rx=-90, radius=230, mirror=True)     # left hand, palm up under the grenade cylinders (Alex)
    return {"body": body, "nose": nose, "hands": hands, "flash": flash(380, (0, 0, -560))}


def _smooth(points, rounds=2):
    """A closed polygon with its corners cut off round."""
    a = np.array(points, float)
    for _ in range(rounds):
        b = np.roll(a, -1, axis=0)
        a = np.stack([.75 * a + .25 * b, .25 * a + .75 * b], axis=1).reshape(-1, 2)
    return a


def m1_fusion():
    """Marathon 1's fusion pistol. Its side is the drawing in the game's weapon
    display (Shapes collection 0, bitmap 16) and its pickup; its back, top and
    size come from the four in-hand pictures. A deep block at the front, a
    closed opening for the fingers, and a grip that flows up into a curved back.
    It is as long as the pickup, and its sides are blue up to the top (Alex);
    the back and the top are steel, as in hand.
    The upper body is wide, with two rounded ridges and a groove between
    them (Alex: "groove down the middle"). The back has a thin line over three
    small red lights and narrows below them to a point with a bright stud.
    Held in the left hand. Origin = grip; -z = muzzle."""
    def at(col, row):               # a pixel of the drawing, in (z, y)
        return 62 - (87 - col) * 3.1, 87 - (row - 3.5) * 3.4 - max(row - 24, 0) * .1
    outline = [at(*c) for c in (
        (8.5, 5), (10, 3.5), (74, 3.5), (78, 5), (82, 9), (83, 12), (84, 16.5), (86, 19), (87, 23), (85.5, 27), (81, 32),
        (78.5, 37), (78, 42), (78.5, 48), (80, 51.5), (83, 54.5), (82, 57.5), (54, 57.5), (50.5, 53), (45.5, 49), (11, 49), (8.5, 46))]
    opening = [at(*c) for c in (
        (37.5, 28), (63, 28), (66, 30), (66, 33), (63, 37.5), (65, 40), (67, 47), (67.5, 54), (58, 54), (55, 50),
        (52, 42), (50.5, 39), (45, 37.5), (41, 33.5))]

    behind = PchipInterpolator([-30, -20, -6, 16, 38, 64, 80, 90], [12, 12.5, 16, 36, 50, 51, 45, 36])
    ahead = PchipInterpolator([-30, -14, 4, 36, 64, 80, 90], [16, 17, 42, 50, 51, 45, 36])

    def half(p):
        # Wide above, and behind it narrowing below the lights towards the stud.
        _, y, z = p.T
        y = np.clip(y, -30, 90)
        share = np.clip((z - 2) / 34, 0, 1)
        wide = ahead(y) + (behind(y) - ahead(y)) * share * share * (3 - 2 * share)
        return (wide * (1 - .0005 * np.clip(20 - z, 0, 260))).astype(np.float32)
    whole = slab(_smooth(outline), [_smooth(opening)], half, r=10)
    # A soft valley between the ridges, deeper towards the muzzle.
    valley = cone((0, 106, 74), (0, 92, -210), 24, 25)
    groove = cone((0, 78, 22), (0, 66, -210), 7, 13)
    shaped = cut(cut(whole, valley, k=12), groove, k=5)
    seam = at(0, 23)[1]

    def steel(p):                   # the back down past the lights, and the top between the sides' upper edges
        x, y, z = p.T
        return np.min([np.maximum(40 - z, seam - y), np.maximum(np.abs(x) - 37, 66 - y), np.maximum(np.abs(x) - 21, 44 - y)], axis=0)

    def dark(p):                    # the back below the steel, narrowing to the stud
        x, y, z = p.T
        return np.maximum(np.maximum(26 - z, y - seam), -24 - y)

    def blue(p):
        return np.maximum(-steel(p), -dark(p))

    def fade(p):                    # the pickup's blue, darker towards the top
        t = np.clip((p[:, 1:2] + 50) / 125, 0, 1) ** .8
        return np.array([18, 132, 154]) * (1 - t) + np.array([8, 66, 82]) * t

    # White markings, lying just proud of the sides (Alex, from the pickup): a
    # strip on the block that goes all the way up, and a stripe towards the
    # back with two dots ahead of it.
    def marked(shape, out=1.2):
        return both(lambda p: whole(p) - out, lambda p: np.where(p[:, 1] > 20, 28, 8) - np.abs(p[:, 0]), shape)

    def patch(z0, z1, y0, y1, r):
        return lambda p: rounded(np.abs(p[:, 2] - (z0 + z1) / 2) - (z1 - z0) / 2, np.abs(p[:, 1] - (y0 + y1) / 2) - (y1 - y0) / 2, r)

    def rounded(a, b, r):
        a, b = a + r, b + r
        return (np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r).astype(np.float32)

    def dot(col):
        z, y = at(col, 14.5)
        return lambda p: np.hypot(p[:, 2] - z, p[:, 1] - y) - 5.5
    front, muzzle = at(21, 0)[0], at(8.5, 0)[0]
    lights = [(x, 34) for x in (-27, 0, 27)]
    bore = cyl(20, -400, muzzle + 34, (0, 44), r=1)
    body = [
        Piece(cut(both(shaped, steel), bore, *[cyl(8.6, 49, 80, spot, r=1) for spot in lights]), FUSION_STEEL, 1.8, .3),
        Piece(cut(both(whole, blue), bore), M1_TEAL.painted(fade), 1.8, .3),
        Piece(both(lambda p: whole(p) - .5, lambda p: np.abs(p[:, 1] - seam) - 1.3, lambda p: p[:, 2] - 42, lambda p: at(30, 0)[0] - p[:, 2]), BLACK, 1.3, .4),  # seam
        Piece(both(whole, dark), DARK, 1.8, .3),                                                     # the dark back, narrowing to the stud
        Piece(cut(both(cut(whole, valley, k=12), lambda p: groove(p) - 2.5, lambda p: -groove(p) - .6, lambda p: p[:, 2] - 20), bore), DARK, 1.5, .3),  # the groove's dark floor
        Piece(both(lambda p: whole(p) - .5, lambda p: np.abs(p[:, 1] - 49) - .8, lambda p: np.abs(p[:, 0]) - 30, lambda p: 40 - p[:, 2]), BLACK, .9, .6),   # thin line over the lights
        Piece(union(*[cyl(9, 44, 50, spot, r=1) for spot in lights]), BLACK, 1.2),                     # the bottoms of the lights' holes
        Piece(ellipsoid((5.5, 5.5, 4), (0, -9, 49)), BRIGHT, 1.3, .4),                               # small stud above the hand
        Piece(union(ellipsoid((13, 13, 13), (0, 79, at(25, 0)[0])), cyl(5, 50, 80, (at(25, 0)[0], 0)[::-1], axis=1, r=1), k=3), BRIGHT, 1.4, .4),   # iron sight, a round bead in the groove (Alex)
        Piece(cut(union(cyl(30, muzzle - 3, muzzle + 8, (0, 44), r=2), cyl(26, muzzle - 16, muzzle, (0, 44), r=4), k=2), cyl(18, -400, muzzle + 60, (0, 44), r=1)), DARK, 1.6, .4),  # muzzle, open: the charge comes from there (Alex)
        Piece(cut(cyl(19.5, muzzle - 9, muzzle - 5, (0, 44), r=1), cyl(15, -400, 0, (0, 44), r=1)), BRIGHT, 1.2, .5),   # a steel ring inside it
        Piece(marked(patch(front - 21, front + 21, at(0, 46.5)[1], 68, 3), 1.6), WHITE, 1.4, .4),   # the strip
        Piece(union(marked(patch(at(52, 0)[0], 36, at(0, 14.5)[1] - 4.5, at(0, 14.5)[1] + 4.5, 2)), *[marked(dot(c)) for c in (41, 47)]), WHITE, 1.4, .4),
        Piece(cone((0, 2, at(62, 0)[0]), (0, -18, at(60, 0)[0]), 5, 4), BRIGHT, 1.6),                # trigger
    ]
    body += held((.2, -1, 1), size=HAND / 1.86, seed=4, at=(0, -47, at(72, 0)[0]), radius=19, rx=-4, mirror=True, trigger=(0, -8, -33))
    # The red lights are set into the steel, and subtle (Alex); a part each, so
    # weapons.mml can brighten them one by one as the pistol charges (Alex).
    lamps = {f"light{i + 1}": [Piece(ellipsoid((6.4, 6.4, 4), (x, y, 50)), lamp((104, 11, 9), .1), 1, .3)] for i, (x, y) in enumerate(lights)}
    core = [Piece(union(ellipsoid((14, 14, 9), (0, 44, muzzle + 8)), cyl(20, muzzle + 8, muzzle + 30, (0, 44))), lamp((14, 58, 112), .12), 1.4, .4)]   # glows as the pistol charges
    return {"body": body, **lamps, "core": core, "flash": flash(210, (0, 44, muzzle - 40))}   # a blue flash, not an outline (Alex)


def m1_launcher():
    """Marathon 1's rocket launcher, carried on the left shoulder and seen from
    beside the head, nose forward. Measured from its in-hand picture and laid
    out in that picture's own pixels (c right, r down, d towards the viewer):
    a round dark grey hull that slopes down to a small nose with a curved horn,
    pale and worn along its top, spotted with burns and with a round port at
    the back. A bolt and a straight seam with a bright lip run to the nose under
    a strip of caution tape (Alex). Below, the darker belly is open and shows a
    ribbed dark red hose, its steel clamp and the hose going on past it."""
    SIZE, EYE, FAR = 2.0, np.array([-.375 * 1024 * 1.6, -256.0]), 1200.0   # scale and place in weapons.mml, WEAPON_DISTANCE
    UNIT = 6 / SIZE                                                        # one pixel of the picture

    def crd(p):
        near = FAR / np.maximum(FAR - SIZE * p[:, 2], 400)
        c = ((EYE[0] + SIZE * p[:, 0]) * near - EYE[0] + 216) / 6
        r = (504 + EYE[1] - (EYE[1] + SIZE * p[:, 1]) * near) / 6
        return c.astype(F32), r.astype(F32), (p[:, 2] / UNIT).astype(F32)
    F32 = np.float32
    S = lambda g: lambda p: (UNIT * g(*crd(p))).astype(F32)

    span = np.linspace(-60, 110, 1701)

    def line(points):
        x, y = np.array(points, float).T
        table = PchipInterpolator(x, y)(np.clip(span, x[0], x[-1]))
        return lambda c: np.interp(c, span, table).astype(F32)
    top = line([(-48, -14), (-25, -9.5), (-10, -4.5), (0, 0), (8, 3.5), (14, 6.5), (22, 10.5), (28, 13.8), (34, 18.2), (40, 24.2), (46, 31.4), (52, 39), (58, 46.8), (62, 52.8),
                (65, 58.5), (67.5, 63), (71, 65.6), (76, 66.4), (82, 67), (87, 69), (91, 73), (94.5, 79.5), (96.6, 86), (97.7, 92)])
    low = line([(-48, 142), (68, 140), (76, 133), (80, 128), (84, 123), (89, 116.5), (93, 109.5), (96, 101.5), (97.7, 93)])
    wide = line([(-48, 46), (0, 46), (40, 42), (62, 35), (75, 29), (88, 19), (94, 11), (97.7, 1.5)])
    deep = line([(-48, 12), (0, 0), (40, -10), (70, -20), (98, -34)])
    N = 2.5

    def hull(c, r, d):
        t, b, w = top(c), low(c), wide(c)
        h = np.maximum((b - t) / 2, .5)
        k = (np.abs((d - deep(c)) / w) ** N + np.abs((r - (t + b) / 2) / h) ** N) ** (1 / N)
        return np.maximum((k - 1) * np.minimum(w, h) * .8, np.maximum(-46 - c, c - 97.7))

    def face(c, r):
        """How far towards the viewer the hull's side reaches."""
        t, b = top(c), low(c)
        h = np.maximum((b - t) / 2, .5)
        return deep(c) + wide(c) * np.maximum(1 - np.abs((r - (t + b) / 2) / h) ** N, 0) ** (1 / N)

    def poly(points):
        a = np.array(points, F32)

        def f(c, r):
            q, best, inside = np.stack([c, r], 1), np.full(len(c), 1e9, F32), np.zeros(len(c), bool)
            for s, e in zip(a, np.roll(a, -1, axis=0)):
                w, along = q - s, e - s
                t = np.clip(w @ along / float(along @ along), 0, 1)
                best = np.minimum(best, np.hypot(*(w - t[:, None] * along).T))
                if s[1] != e[1]:
                    inside ^= ((s[1] > r) != (e[1] > r)) & (w[:, 0] < w[:, 1] / along[1] * along[0])
            return np.where(inside, -best, best)
        return f

    def stroke(points):
        a = np.array(points, F32)

        def f(c, r):
            q, best = np.stack([c, r], 1), np.full(len(c), 1e9, F32)
            for s, e in zip(a[:-1], a[1:]):
                w, along = q - s, e - s
                t = np.clip(w @ along / float(along @ along), 0, 1)
                best = np.minimum(best, np.hypot(*(w - t[:, None] * along).T))
            return best
        return f

    def on(shape, lift, sink=2.0):
        """A plate shaped by shape(c, r), lying on the hull: lift above it, sink into it."""
        def f(c, r, d):
            h = hull(c, r, d)
            return np.max([h - lift, -h - sink, shape(c, r), deep(c) - d], axis=0)
        return f
    ease = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    carve = lambda a, b, k: (lambda h: b + (a - b) * h + k * h * (1 - h))(np.clip(.5 - .5 * (b - a) / k, 0, 1))   # smooth maximum

    # burns, dents and chips: (c, r, radius, depth)
    burns = [(11, 31, 3.4, .5), (15.4, 36, 3.2, .5), (25.5, 33.4, 3.8, .6), (.5, 39, 3.2, .4), (25.3, 62, 4.4, .7), (38.2, 60.4, 3.2, .5), (17, 64.8, 2, .3),
             (-16, 26, 3.6, .5), (-24, 48, 3, .4), (34, 41, 1.6, .2), (4, 95, 2.4, .3), (86, 98.5, 4.4, .5), (-20, 97, 3, .4), (46, 63, 1.5, .2)]
    rng = np.random.default_rng(4)
    chips = [(56 + 6.2 * x, 50.5 + 6.6 * y, .5 + .9 * s, .3) for x, y, s in rng.uniform([-1, -1, 0], [1, 1, 1], (30, 3)) if x * x + y * y < 1 and x - y < .75]
    valley = stroke([(69.5, 65), (73.5, 71), (78, 78.5), (83, 85.5), (88, 89.6)])
    port = lambda c, r: np.hypot((c + 3) / 11, (r - 71) / 17)

    def skin(c, r, d):
        """The hull with its dents, its valley beside the horn, and the round port."""
        h = hull(c, r, d)
        front = d > deep(c)
        for x, y, s, k in burns + chips:
            h = h + front * k * np.exp(-((c - x) ** 2 + (r - y) ** 2) / (.45 * s * s))
        h = h + front * 1.5 * np.exp(-(valley(c, r) / 2.8) ** 2)
        h = h + front * .12 * np.sin(c * .37 + 2 * np.sin(r * .11)) * np.sin(r * .31 + c * .08)     # hammered by hand, not perfectly smooth
        return carve(h, np.where(front, (1 - port(c, r)) * 11 - .6 - np.clip(-hull(c, r, d) - 3.2, 0, 99) * 3, -9), .4)

    mouth = poly([(-60, 124), (-20, 117), (0, 111.5), (8, 106.5), (16, 103.6), (24, 104), (34, 107), (48, 108.6), (60, 108.4), (68, 105), (73, 99.5), (76, 97.5), (76.4, 106), (79, 116), (84, 126), (86, 160), (-60, 160)])

    def upper(c, r, d):
        return np.max([skin(c, r, d), r - 91, deep(c) - 8 - d], axis=0)

    def lower(c, r, d):
        h = np.max([skin(c, r, d) + .45, 90.6 - r, deep(c) - 8 - d], axis=0)
        return carve(h, -np.maximum(mouth(c, r), face(c, np.minimum(r, 112)) - 19 - d), 1.6)

    def edge(c, r):
        """How far a point of the side lies inside the outline's top edge."""
        slope = (top(c + .5) - top(c - .5))
        return (r - top(c)) / np.sqrt(1 + slope ** 2)

    def mottle(c, r, d):
        return (np.sin(c * .21 + 1.7 * np.sin(r * .13 + d * .05)) * np.sin(r * .17 + 1.3 * np.sin(c * .09)) + .5 * np.sin(c * .53 + r * .41 + 2 * np.sin(r * .23)))[:, None]

    def stains(c, r, col):
        for x, y, s, k in burns + chips:
            q = np.hypot(c - x, r - y) / s
            q = q + .13 * np.sin(c * 1.9 + 1.3 * r + x) * np.sin(r * 2.3 - c * .7 + y)
            col = col * (1 - .55 * (1 - ease(q, .2, 1.1)))[:, None]
            rim = np.exp(-((q - 1.05) / .22) ** 2)[:, None] * (.35 if s > 1.6 else 0)
            col = col * (1 - rim) + np.array([58, 38, 32]) * rim
        return col

    rim_line = stroke([(89.5, 71), (91, 73), (94.5, 79.5), (96.6, 86), (97.7, 92)])

    def paint_top(p):
        c, r, d = crd(p)
        e = edge(c, r) + .7 * np.sin(c * .23 + r * .16)
        slope = (1 - ease(e, 6.5, 16)) * (1 - ease(c, 65, 70))
        slope = np.maximum(slope, .9 * np.exp(-(((c - 58) / 7.5) ** 2 + ((r - 66) / 9.5) ** 2) ** 1.5))
        pale = np.maximum(slope, .9 * (1 - ease(rim_line(c, r), 2.5, 10)))[:, None]
        col = np.array([66, 64, 60]) * (1 + .07 * mottle(c, r, d))
        col = col * (1 - pale) + np.array([166, 166, 163]) * (1 + .04 * mottle(c, r, d)) * pale
        dark = np.maximum(.5 * np.exp(-(valley(c, r) / 3.6) ** 2), np.where(port(c, r) < .93, .75, 0))[:, None]
        col = col * (1 - .7 * dark)
        return np.clip(stains(c, r, col), 0, 255).astype(np.uint8)

    def paint_low(p):
        c, r, d = crd(p)
        col = np.array([62, 65, 61]) * (1 + .10 * mottle(c, r, d))
        run = 97.2 + 1.8 * np.sin(c * .31) + 1.2 * np.sin(c * .83 + 1) + 4.5 * np.exp(-((c - 43) / 2.2) ** 2)
        rust = ((1 - ease(r, run - 2.5, run + .8)) * ease(c, 25, 32) * (1 - ease(c, 72, 82)) * .75)[:, None]
        col = col * (1 - rust) + np.array([108, 74, 66]) * rust
        inside = ease(face(c, np.minimum(r, 112)) - d, 2, 9)[:, None] * (mouth(c, r) < 1.5)[:, None]
        return np.clip(stains(c, r, col) * (1 - .85 * inside), 0, 255).astype(np.uint8)

    # the horn: a curved blade standing on the nose, hollow and dark on the side
    # that faces the player, its pale outer edge running on into the nose's
    horn_side = poly([(74.2, 50.8), (78, 53), (82, 55.9), (86, 59.6), (89.6, 64.2), (92.4, 69.4), (94.6, 75.6), (96.2, 82), (97.2, 88), (95.4, 88), (92, 80), (87, 74), (81.4, 69), (79.2, 62.6), (77.4, 57.6), (75.6, 53.8)])
    outer = stroke([(74.2, 50.8), (78, 53), (82, 55.9), (86, 59.6), (89.6, 64.2), (92.4, 69.4), (94.6, 75.6), (96.2, 82), (97.2, 88)])
    rim = lambda r: np.interp(r, [51, 53, 56, 60, 64, 70, 88], [.1, .3, 1.2, 2.6, 3.2, 3.8, 3.8])

    def horn(c, r, d):
        half = .7 + 5.4 * ease(r, 49, 68) * (1 - .8 * ease(r, 74, 88))
        e = np.abs(d - deep(np.maximum(c, 84))) - half + .8
        s = horn_side(c, r) + .8
        f = np.minimum(np.maximum(s, e), 0) + np.hypot(np.maximum(s, 0), np.maximum(e, 0)) - .8
        return carve(f, np.minimum(outer(c, r) - rim(r), .9 + e), .5)

    def paint_horn(p):
        c, r, d = crd(p)
        pale = (1 - ease(outer(c, r), rim(r) - .3, rim(r) + .4))[:, None]
        return np.clip((np.array([22, 22, 21]) * (1 - pale) + np.array([170, 170, 167]) * pale) * (1 + .04 * mottle(c, r, d)), 0, 255).astype(np.uint8)

    # the hose: its middle runs just inside the open belly, away from the viewer
    run_r = line([(-50, 124), (0, 119.5), (28, 121), (48, 123.8), (76, 128), (92, 132.6), (110, 144)])
    run_d = lambda c: face(np.minimum(c, 74), np.full_like(c, 108)) - 11 - .35 * np.maximum(c - 74, 0)
    AX = np.array([.87, .07, -.48])

    def hose(radius, c0, c1):
        def f(c, r, d):
            dr, dd = r - run_r(c), d - run_d(c)
            along = c + (dr * AX[1] + dd * AX[2]) / AX[0]
            return np.maximum((np.hypot(dr, dd) - radius(along)) * .8, np.maximum(c0 - along, along - c1))
        return f
    ribs = lambda a: 7.2 + 3.4 * np.abs(np.cos((a - 27.5) * np.pi / 8)) ** 4
    boot = lambda c, r, d: (np.sqrt(((c - 9 + .5 * (r - 120)) / 17) ** 2 + ((r - 120.5) / 11) ** 2 + ((d - run_d(c) + 1.5) / 11) ** 2) - 1) * 8
    lump = lambda c, r, d: (np.sqrt(((c - 91.5) / 7.4) ** 2 + ((r - 131.6) / 10.6) ** 2 + ((d - run_d(c)) / 10.6) ** 2) - 1) * 7

    def ring(at, radius, thick, half):
        def f(c, r, d):
            dr, dd = r - run_r(c), d - run_d(c)
            along = c + (dr * AX[1] + dd * AX[2]) / AX[0] - at
            q = np.hypot(np.maximum(np.abs(along) - half, 0), np.hypot(dr, dd) - radius)
            return (q - thick) * .8
        return f

    def paint_hose(p):
        c, r, d = crd(p)
        dr, dd = r - run_r(c), d - run_d(c)
        crest = ease(np.hypot(dr, dd), 8.4, 10.6)[:, None]
        return np.clip((np.array([26, 15, 14]) * (1 - crest) + np.array([100, 74, 68]) * crest) * (1 + .1 * mottle(c, r, d)), 0, 255).astype(np.uint8)

    def disc(x, y, radius, lift):
        def f(c, r, d):
            top_ = face(np.full_like(c, x), np.full_like(c, y))
            return (np.sqrt((c - x) ** 2 + (r - y) ** 2 + ((d - top_) * radius / lift) ** 2) - radius) * min(1, lift / radius)
        return f
    tape = poly([(39.6, 75.6), (43.2, 75.2), (43.4, 76.2), (58, 77.6), (73.8, 79.4), (74, 88), (41.6, 87.8), (41.4, 82), (39.2, 81.6)])

    def stripes(c, r):
        u = c + .6 * (r - 82)                       # closer together towards the nose, as in the picture
        return np.maximum(.86 * np.min([np.abs(u - at) - half for at, half in ((39.4, 2.3), (45.4, 2.2), (53.6, 2.2), (61.4, 2.0), (67.4, 1.5), (72.6, 1.3))], axis=0), tape(c, r) + .25)
    PAINT = M((60, 60, 58), metal=.08, gloss=.24, kind=M.METAL)
    return {"hull": [
        Piece(S(upper), PAINT.painted(paint_top), 2.2, .6),
        Piece(S(horn), PAINT.painted(paint_horn), 1.3, 1.2),
        Piece(S(on(lambda c, r: np.abs(r - 90.8) - .75, .14)), M((9, 9, 9), gloss=.15, kind=M.PLAIN), 1, .5),
        Piece(S(on(lambda c, r: np.maximum(np.abs(r - 92.3) - .6, 25 - c), .6)), M((150, 150, 147), metal=.3, gloss=.4, kind=M.METAL), 1, .5),
        Piece(S(on(lambda c, r: np.abs(port(c, r) - 1) * 11 - .8, .55)), M((84, 84, 82), metal=.3, gloss=.4, kind=M.METAL), 1.4, .5),
        Piece(S(on(lambda c, r: port(c, r) * 11 - 3.4, -1.4, 5)), M((52, 52, 50), metal=.3, gloss=.4, kind=M.METAL), 1.4, .5),
        Piece(S(on(tape, .32)), M((12, 12, 11), gloss=.35, kind=M.PLAIN), 1, .5),
        Piece(S(on(stripes, .5)), M((255, 222, 34), gloss=.3, kind=M.PLAIN), 1, .5),
        Piece(S(disc(20, 91.6, 2.5, 1.7)), M((92, 92, 90), metal=.35, gloss=.4, kind=M.METAL), 1, .5),
    ], "belly": [
        Piece(S(lower), M((40, 42, 40), metal=.04, gloss=.16, kind=M.METAL).painted(paint_low), 2.2, .5),
        Piece(S(disc(19, 100.6, 1.3, 1)), M((84, 84, 82), metal=.6, gloss=.5, kind=M.METAL), .9, .5),
        Piece(S(lambda c, r, d: np.minimum(hose(ribs, 20, 74)(c, r, d), boot(c, r, d))), M((60, 40, 36), gloss=.22, kind=M.LEATHER).painted(paint_hose), 1.8, .45),
        Piece(S(lambda c, r, d: np.minimum(hose(lambda a: 0 * a + 7.2, 74, 112)(c, r, d), lump(c, r, d))), M((60, 40, 36), gloss=.22, kind=M.LEATHER).painted(paint_hose), 2, .5),
        Piece(S(ring(76.5, 8.6, 1.5, 1.2)), M((150, 150, 148), metal=.7, gloss=.6, kind=M.METAL), 1.4, .5),
    ]}


def m1_rockets():
    """The two rockets loaded in Marathon 1's launcher. The game draws them as a
    picture of their own behind the launcher's horn, with one or two rockets for
    the shots that are left (Shapes collection 1, sequence 20), so they are a
    model of their own too: weapons.mml shows the second one only when both are
    loaded. Fat steel rockets pointing the way the launcher does, a bright ring
    and a collar before the blunt nose."""
    SIZE, EYE, FAR = 2.0, np.array([(.125 + 1 / 12 - .5) * 1024 * 1.6, (.5 - .75 + 1 / 15) * 1024]), 1200.0
    ahead = np.array([.87, -.10, -.48])
    ahead = ahead / np.linalg.norm(ahead)

    def rocket(col, row, depth):
        """One rocket, the middle of its ring at a pixel of the picture, depth pixels behind the launcher's anchor."""
        z = -depth * 6
        far = (FAR - z) / FAR
        ring = np.array([((EYE[0] - 120 + 6 * col) * far - EYE[0]) / SIZE, ((EYE[1] + 150 - 6 * row) * far - EYE[1]) / SIZE, z / SIZE])
        k = 3 * far                                              # one pixel of the picture, at that depth
        nose = [(6 + 17.5 * t, 14.2 * (1 - t ** 2.1) ** .5) for t in np.linspace(0, 1, 14)]
        shell = np.array([(-37, 9), (-36, 12.5), (-34, 14.8), (-31, 15.7), (5.4, 15.7), (6, 15.2), (6.01, 14.2)] + nose[1:]) * k

        def turned(profile):
            def f(p):
                q = p - ring
                along = q @ ahead
                out = np.linalg.norm(q - along[:, None] * ahead, axis=1)
                return np.maximum((out - np.interp(along, profile[:, 0], profile[:, 1])) * .75, np.maximum(profile[0, 0] - along, along - profile[-1, 0])).astype(np.float32)
            return f

        def band(t, half, radius):
            return turned(np.array([(t - half, radius - .5), (t - half * .5, radius), (t + half * .5, radius), (t + half, radius - .5)]) * k)

        def paint(p):
            along = (p - ring) @ ahead / k
            worn = .06 * np.sin(p[:, 0] * .07 + 2 * np.sin(p[:, 1] * .05)) + .04 * np.sin(p[:, 1] * .19 + along)
            soot = np.clip((along - 6) / 18, 0, 1) * .28
            groove = np.exp(-((along + 3.4) / .5) ** 2) * .6 + np.exp(-((along - 6.2) / .7) ** 2) * .6
            return np.clip(np.array([112, 112, 109]) * (1 + worn - soot - groove)[:, None], 0, 255).astype(np.uint8)
        return [Piece(turned(shell), M((112, 112, 109), metal=.3, gloss=.42, kind=M.METAL).painted(paint), 2, .5),
                Piece(band(0, 1.3, 16.5), BRIGHT, 1.4, .5)]
    return {"rocket": rocket(32, 16.5, 60), "second": rocket(22, 5.8, 78)}


def m1_flamethrower():
    """Marathon 1's flamethrower, from its in-hand picture and laid out in that
    picture's own pixels (c right, r down, d towards the player), so weapons.mml
    adds no offset. Seen from behind and a little above: a worn grey block with a
    short wide stub on it, a rectangular frame with a rivet in each corner and,
    bulging out of that, a short round housing with the dial for the ammo left
    and a bright rim along its bottom (Alex's notes). On the right a bright bar
    over a silver bottle, on the left a narrow silver knob and the black handle
    for the left hand. The right hand holds the grip right below the housing.
    The tanks are a backpack, joined to it by the hose."""
    U = 6 / 1.9                                             # one pixel of the picture; the scale is in weapons.mml
    at = lambda c, r, d=0.0: ((c - 60) * U, (60 - r) * U, d * U)

    def slab_(c0, c1, r0, r1, d0, d1, round_):
        a, b = np.array(at(c0, r1, d0)), np.array(at(c1, r0, d1))
        return box(tuple((b - a) / 2), tuple((a + b) / 2), r=round_ * U)

    def chain_(points, radii, k=1.0):
        return union(*[cone(at(*p), at(*q), a * U, b * U) for p, q, a, b in zip(points, points[1:], radii, radii[1:])], k=k * U)

    def patches(p):
        return (np.sin(p[:, 0] * .11 + 1.9 * np.sin(p[:, 1] * .07 + p[:, 2] * .03)) * np.sin(p[:, 1] * .13 + 1.4 * np.sin(p[:, 0] * .05 + p[:, 2] * .06)) + .45 * np.sin(p[:, 0] * .31 + p[:, 1] * .27 + 2 * np.sin(p[:, 2] * .17)))[:, None]
    ease = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

    def worn(rgb, rust=0.0):
        """Grey paint with stains, browner towards the right as in the picture."""
        def paint(p):
            m = patches(p)
            brown = rust * ease(m[:, 0] + .9 * ease(p[:, 0], -10, 50) - .55, 0, .5)[:, None]
            return np.clip(np.array(rgb) * (1 + .10 * m) * (1 - brown) + np.array([72, 55, 49]) * (1 + .1 * m) * brown, 0, 255).astype(np.uint8)
        return paint
    GREY = M((104, 104, 101), metal=.25, gloss=.4, kind=M.METAL)
    PALE = M((168, 168, 165), metal=.5, gloss=.55, kind=M.METAL)
    COAL = M((34, 35, 36), metal=.3, gloss=.4, kind=M.METAL)
    MID, R = 59.5, 13.2                                     # the housing's middle and radius
    gauge = dict(at=at(MID, 25.6, 4.6), rx=-14)
    cylinder = lambda r0, r1, radius, round_: cyl(radius * U, (60 - r1) * U, (60 - r0) * U, center=((MID - 60) * U, -6 * U), axis=1, r=round_ * U)
    window = both(cyl(6.7 * U, -2, 60, r=1), box((60, 40, 60), (0, 40, 0), r=0))
    ring = both(torus(6.9 * U, .62 * U, (0, 0, 2.2 * U)), lambda p: -p[:, 1] - 1)
    block = slab_(47, 77, 7.4, 19, -17, -3.4, 3.4)
    body = [
        Piece(cut(block, slab_(54.5, 69, 10, 14.4, -5, 3, .8), k=1.5), GREY.painted(worn((112, 112, 108), .75)), 1.8, .5),
        Piece(slab_(55, 68.5, 10.4, 14, -8, -4.6, .4), GREY.painted(worn((66, 60, 56), .5)), 1.8, .4),       # the darker panel sunk into it
        # a short wide stub on top, in the block's colour
        Piece(cut(cyl(4.3 * U, (60 - 9) * U, (60 - .4) * U, center=((63.2 - 60) * U, -10 * U), axis=1, r=1.1 * U), cyl(2.6 * U, (60 - 1.4) * U, 260, center=((63.2 - 60) * U, -10 * U), axis=1, r=1), k=1), GREY.painted(worn((112, 112, 108), .5)), 1.5, .6),
        # the rectangular frame, joined to the block, with its four rivets
        Piece(slab_(42.2, 76.2, 18.2, 35.4, -12, 0, 1.3), GREY.painted(worn((92, 92, 90), .3)), 1.7, .5),
        Piece(union(*[ellipsoid((1.15 * U, 1.15 * U, .9 * U), at(c, r, .1)) for c in (44.6, 73.8) for r in (20.8, 32.8)]), PALE, 1.1, .6),
        # the housing with the dial's window
        Piece(cut(cylinder(18.6, 37.2, R, 2.4), place(window, **gauge), k=1), GREY.painted(worn((108, 108, 105))), 1.6, .6),
        Piece(place(ring, **gauge), PALE, 1.1, .6),
        Piece(place(both(cyl(6.6 * U, -7, 1, r=.5), box((60, 40, 12), (0, 40, 0), r=0)), **gauge), lamp((232, 232, 226), .2), 1.6),
        Piece(place(box((6.9 * U, .5 * U, 1.7 * U), (0, -.4 * U, 1.2 * U), r=1.2), **gauge), COAL, 1.2, .5),
        Piece(place(union(*[box((.7, 2.2, .8), tuple(np.array([np.sin(a), np.cos(a), 0]) * 5.7 * U + [0, 0, 1.2]), r=.3) for a in np.radians([-72, -48, -24, 0, 24, 48, 72])]), **gauge), COAL, .7, .8),
        # its bright rim, and the round piece that sticks out toward the player's face
        Piece(cylinder(36.4, 38.6, R + 1.1, .9), PALE, 1.4, .6),
        Piece(union(cyl(1.7 * U, 0, 9.4 * U, center=at(57.2, 39.2)[:2], r=2), cyl(2.3 * U, 7.6 * U, 10.6 * U, center=at(57.2, 39.2)[:2], r=3), k=2), PALE, 1.2, .6),
        # right: a dark bracket, the bright bar over it and the silver bottle
        Piece(slab_(75, 84.6, 15.4, 32, -16, -2.6, 1.4), COAL, 1.8, .5),
        Piece(union(chain_([(70, 15.2, -1.2), (82.6, 15.4, -1.2)], [2.1, 2.1]), k=0), PALE, 1.4, .6),
        Piece(chain_([(78.8, 21.8, -1.6), (80.2, 23.4, -1), (80.9, 25.6, -.6), (80.9, 28.6, -.6), (80.2, 31, -1), (78.8, 32.6, -1.6)], [1.7, 2.4, 2.8, 2.8, 2.4, 1.7], 1.5), PALE, 1.4, .6),
        Piece(chain_([(82.4, 31, -7), (84.4, 33.6, -5), (85.9, 36.8, -4), (86.8, 41, -3.4), (87.2, 47, -3), (87.4, 74, -3)], [1.9] * 6, 0), PALE, 1.6, .5),   # the pipe down the right side
        # left: the knob and the handle
        Piece(union(chain_([(38.6, 29.6, 0), (38.4, 32.6, .4)], [2.1, 2.3]), k=0), PALE, 1.2, .6),
        Piece(union(chain_([(43, 26, -5), (41.4, 31, -5), (39.6, 35.6, -5), (25.6, 40.2, -5)], [2.1] * 4, 0)), COAL, 1.6, .5),
        Piece(chain_([(24.4, 37.6, -5), (32, 66, -7)], [3.8, 3.8]), BLACK, 2.2, .4),
        # below and in front: the grip, the dark body, the barrel and the hose
        Piece(slab_(50, 69, 36, 48, -40, -5, 3), DARK, 2.4, .4),
        Piece(place(cyl(4.4 * U, -30 * U, 0, axis=1, r=6), at=at(MID, 38, -3), rx=-8), BLACK, 2.4, .4),
        Piece(chain_([(60, 26, -16), (60, 30, -76)], [7.5, 9]), DARK, 3.2, .3),
        Piece(place(cut(cyl(9.4 * U, -10 * U, 0, r=6), cyl(6.6 * U, -20 * U, -3 * U)), at=at(60, 30, -76), rx=-6), M1_DARK, 2.4, .4),
        Piece(cyl(6 * U, -84 * U, -80 * U, at(60, 30.6)[:2]), lamp((250, 120, 20), 1), 2),
        Piece(chain_([(47, 42, -9), (44.5, 52, -6), (45, 76, -4)], [2.8] * 3, 0), BLACK, 2.4, .4),
    ]
    body += held((.02, -.8, .9), size=HAND / 1.9, seed=6, radius=15, at=at(MID, 47.5, -4), rx=-8)
    body += held((-.32, -.8, .8), size=HAND / 1.9, seed=7, radius=13, at=at(28, 50.5, -5.9), rx=-6, rz=15, mirror=True)
    return {"body": body,
            # The dial's needle, straight up; weapons.mml puts it on the dial,
            # tilted like it, and turns it with the ammo left (Alex).
            "needle": [Piece(union(cone((0, -1, 5.4), (0, 16.5, 5.4), 1.7, .8), cyl(3.2, 3, 7, r=1), k=.5), lamp((205, 26, 14), .3), .8, .6)],
            "flash": flash(225, at(60, 9, -90))}


def m1_alien():
    """Marathon 1's alien weapon: a living thing that has swallowed the player's
    right arm. Laid out in the pixels of its in-hand picture (c right, r down, d
    towards the player), so weapons.mml adds no offset. A fat lobe arches over the
    hand and runs down the right side to the muzzle, which the player never sees;
    a tendon comes down from it to the swollen belly. Between them lie deep dark
    folds and a long cyan eye, and at the lower right the first of a row of cyan
    ribs. Through the opening on the left shows the hand, its green back up and
    its brown thumb on the left, closed around a handle inside."""
    SIZE, EYE, FAR = 2.0, np.array([0.0, (.5 - 1.04) * 1024]), 1200.0      # scale and place in weapons.mml, WEAPON_DISTANCE
    UNIT = 6 / SIZE                                                        # one pixel of the picture
    F32 = np.float32

    def crd(p):
        near = FAR / np.maximum(FAR - SIZE * p[:, 2], 400)
        c = ((EYE[0] + SIZE * p[:, 0]) * near - EYE[0] + 204) / 6
        r = (432 + EYE[1] - (EYE[1] + SIZE * p[:, 1]) * near) / 6
        return np.stack([c, r, p[:, 2] / UNIT], 1).astype(F32)

    def at(c, r, d):
        far = (FAR - 6 * d) / FAR
        return ((6 * c - 204 + EYE[0]) * far - EYE[0]) / SIZE, ((432 - 6 * r + EYE[1]) * far - EYE[1]) / SIZE, d * UNIT
    S = lambda g: lambda p: (UNIT * g(crd(p))).astype(F32)
    ease = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    carve = lambda a, b, k: (lambda h: b + (a - b) * h + k * h * (1 - h))(np.clip(.5 - .5 * (b - a) / k, 0, 1))   # smooth maximum

    def strand(*points):
        """A round strand through (c, r, d, radius) points, its bends rounded."""
        a = np.array(points, float)
        t = np.arange(len(a))
        a = PchipInterpolator(t, a)(np.linspace(0, len(a) - 1, 4 * (len(a) - 1) + 1)).astype(F32)

        def f(q):
            best = np.full(len(q), 1e9, F32)
            for s, e in zip(a[:-1], a[1:]):
                along = e[:3] - s[:3]
                k = np.clip((q - s[:3]) @ along / float(along @ along), 0, 1)
                best = np.minimum(best, np.linalg.norm(q - s[:3] - k[:, None] * along, axis=1) - (s[3] + (e[3] - s[3]) * k))
            return best
        return f

    def joined(k, *fs):
        def f(q):
            out = fs[0](q)
            for g in fs[1:]:
                b = g(q)
                h = np.clip(.5 + .5 * (b - out) / k, 0, 1)
                out = b + (out - b) * h - k * h * (1 - h)
            return out
        return f
    ANGLE = np.radians(36.5)

    def lens(c, r, d, long, wide, deep):
        def f(q):
            x, y = q[:, 0] - c, q[:, 1] - r
            u, v = x * np.cos(ANGLE) + y * np.sin(ANGLE), y * np.cos(ANGLE) - x * np.sin(ANGLE)
            v = v + .010 * u * u - .9                        # bent a little, as in the picture
            k = np.sqrt((u / long) ** 2 + (v / wide) ** 2 + ((q[:, 2] - d) / deep) ** 2)
            return (k - 1) * wide * .8
        return f
    lobe = strand((8.4, 20.6, -1, 5.0), (9.6, 14.6, 1, 6.2), (18, 10.8, 4, 7.9), (31, 9.2, 5, 8.7), (43, 9.8, 5, 8.7), (52.5, 14, 4, 8.2))
    side = strand((52.5, 14, 4, 8.2), (59.6, 23.4, 3.4, 7.2), (67, 32.2, 3, 7.2), (74.8, 40.6, 3, 7.4), (83.4, 49.4, 3, 7.9), (89.4, 58, 2, 8), (94, 67, 1, 8), (98, 80, 0, 9))
    tendon = strand((46, 13, 4, 7), (44.6, 23, 4, 5.0), (43.6, 32, 4, 4.2), (44.6, 41, 4, 5.4), (46.5, 50, 4, 8))
    belly = strand((45, 50, 4, 6.5), (41, 61, 4, 9), (33, 74, 3, 10), (30, 84, 2, 10))
    paunch = strand((48, 55, 4, 8), (60, 60, 5, 9.5), (70, 66, 4, 10), (74, 82, 3, 11))
    floor = strand((13, 19.5, -8, 6.5), (24, 20, -5.5, 8.6), (36, 22, -4, 9.6), (48, 27, -8, 9), (61, 38, -9, 9.5), (73, 52, -8, 10), (86, 66, -8, 11), (90, 82, -8, 11))
    bed = strand((44, 40, -9, 8), (54, 48, -9, 9), (66, 57, -9, 9.5), (78, 68, -8, 10))      # and under the eye
    back = strand((9, 20, -10, 5), (11, 31, -16, 4.5), (8, 36, -14, 5.2), (7, 41, -13, 6.0), (9, 47, -15, 5.0))
    lump = strand((55.4, 21, -1, 2.6), (56.6, 27, 0, 3.6), (59.6, 32, -1, 3.0))              # between the eye and the side
    folds = [strand((56, 9.4, 13.2, .3), (48, 11.6, 13.6, 1.2), (40, 11.4, 14, 1.4), (33, 9.4, 14.6, .3)),            # creases on the lobe
             strand((60, 15.4, 11, .7), (50, 17.8, 11.5, 1.1), (40, 16.6, 11, 1.0)),
             strand((66.5, 24, 11, .3), (64.4, 29, 10.4, 1.0), (60.4, 33.6, 7, 1.4)),
             strand((79, 35, 10.6, .3), (74, 38, 10.8, .8), (68, 38.6, 8, 1.4)),
             strand((56, 55.5, 14, .5), (50.5, 59.5, 14, 1.3), (47.5, 64, 13.4, .6)),
             strand((71, 60, 13.5, .5), (63, 66, 14, 1.4), (58, 74, 14, 1.2))]
    gutter = strand((69, 50, 6, 1.6), (78, 55, 7, 2.6), (87, 63, 7, 3.4), (90, 78, 6, 4.2))        # from the eye down to the ribs
    slot = strand((84, 66, 7, 3.0), (80, 80, 9, 4.2))

    def swell(q):
        """Lumps and wrinkles of the hide."""
        c, r, d = q.T
        a = np.sin(c * .33 + 1.6 * np.sin(r * .21 + d * .15)) * np.sin(r * .37 + 1.5 * np.sin(c * .17 - d * .11))
        b = np.sin(c * .9 + 2.2 * np.sin(r * .5)) * np.sin(r * 1.1 + 1.8 * np.sin(c * .6 + d * .4))
        return .30 * a + .05 * b

    flesh = joined(6, joined(4, lobe, side, tendon), joined(5, belly, paunch), floor, bed, lump, back)

    def hide(q):
        h = flesh(q) + swell(q)
        for g in folds:
            h = carve(h, -g(q) - .35, 2.6)
        h = carve(h, -gutter(q), 3)
        h = carve(h, -slot(q), 1.6)
        return carve(h, -lens(59.6, 42.0, 5.5, 15.2, 6.2, 8.5)(q), 1.2)

    def paint(p):
        """Bright on the swellings, nearly black in the folds, mottled all over."""
        q = crd(p)
        c, r, d = q.T
        high = ease(d + 1.6 * np.sin(c * .4 + r * .3), -3, 9.5)
        for g in folds + [gutter, slot]:
            high = high * (.35 + .65 * ease(g(q), -.2, 1.6))
        spots = np.sin(c * 1.3 + 2 * np.sin(r * .9)) * np.sin(r * 1.5 + 2 * np.sin(c * .7 + d)) + .5 * np.sin(c * .5 - r * .6 + 2 * np.sin(r * .3))
        high = np.maximum(high, .85 * ease(-np.hypot(c - 3, .7 * (r - 41)), -7, -3.5))              # the lump beside the hand
        high = np.clip(high * (1 + .08 * spots), 0, 1)[:, None]
        under = (1 - .5 * ease(r, 14, 25) * ease(-c, -40, -34))[:, None]                      # the shadow below the lobe
        col = np.array([24, 3, 18]) * (1 - high) + np.array([128, 2, 80]) * high
        return np.clip(col * under, 0, 255).astype(np.uint8)

    def shine(p):
        """The eye: bright at its upper end, deep blue-green at the lower."""
        q = crd(p)
        u = (q[:, 0] - 59.2) * np.cos(ANGLE) + (q[:, 1] - 42.4) * np.sin(ANGLE)
        v = (q[:, 1] - 42.4) * np.cos(ANGLE) - (q[:, 0] - 59.2) * np.sin(ANGLE)
        k = np.clip(.52 - .042 * u - .105 * v, 0, 1)[:, None]
        grain = 1 + .05 * np.sin(u * 2.3 + np.sin(v * 3))[:, None]
        return np.clip((np.array([1, 20, 24]) * (1 - k) + np.array([10, 176, 205]) * k) * grain, 0, 255).astype(np.uint8)
    HIDE_ = M((128, 2, 80), metal=.05, gloss=.34, kind=M.LEATHER)
    body = [
        Piece(S(hide), HIDE_.painted(paint), 2.2, .55),
        Piece(S(lens(59.2, 42.4, 0, 14.4, 5.3, 6)), M((10, 150, 175), gloss=.95, glow=.03).painted(shine), 1.5, .6),
        # the inside of the opening, behind the hand
        Piece(S(strand((14, 32, -24, 9), (27, 40, -26, 14), (24, 60, -26, 12), (22, 84, -26, 12))), M((22, 4, 16), gloss=.3, kind=M.LEATHER), 3.5, .3),
        Piece(cyl(11, at(10, 0, 0)[0], at(44, 0, 0)[0], (at(0, 37, -10)[1], at(0, 37, -10)[2]), axis=0, r=4), M1_SOCKET, 2.6, .4),
    ]
    for c, r in ((83.4, 67.2), (80, 73), (77.4, 79.5)):       # the ribs, with pale tips
        body += [Piece(S(strand((c, r, 5.5, .85), (c + 2.6, r + 4.6, 6.4, 1.0), (c + 4.6, r + 10, 5, .9))), lamp((12, 150, 176), .06), 1, .6),
                 Piece(S(strand((c - .3, r - .6, 5.4, .95), (c + .5, r + .9, 5.8, .95))), lamp((205, 222, 226), .06), .9, .6)]
    body += held((-.04, -1, .28), size=HAND / SIZE, seed=8, radius=11, at=at(19.4, 37, -10), ry=-14, rz=90)
    return {"body": body, "flash": flash(210, at(74, 26, -50))}


MODELS = {"fist": m1_fist, "magnum": magnum, "fusion": fusion, "rifle": rifle, "launcher": launcher,
          "flamethrower": flamethrower, "alien": alien, "shotgun": shotgun, "smg": smg,
          "magnum_casing": casing(62, 17), "rifle_casing": casing(108, 20), "smg_casing": casing(56, 18),
          "m1_magnum": m1_magnum, "m1_rifle": m1_rifle, "m1_fusion": m1_fusion, "m1_launcher": m1_launcher, "m1_rockets": m1_rockets,
          "m1_launcher_whole": m1_launcher_whole.pieces,
          "m1_flamethrower": m1_flamethrower, "m1_alien": m1_alien, "m1_fist": m1_fist,
          "hand": lambda: {"body": grip_hand(length=300)}}


def build(name, out):
    start = time.time()
    model = MODELS[name]()
    parts, tris = [], 0
    for part, spec in model.items():
        if isinstance(spec, tuple):
            groups, idx = {"flash": flash_quad, "halo": halo_part}[spec[0]](*spec[1:])
            parts.append((part, True, groups, idx))
        else:
            groups, idx = build_part(spec)
            if isinstance(spec, Flat):      # painted at full length, then squashed
                groups = [(v * np.array([1, 1, spec.depth], np.float32), n, ao, m.painted(lambda _, c=m.paint(v): c) if m.paint else m) for v, n, ao, m in groups]
            parts.append((part, False, groups, idx))
            tris += len(idx)
    size = write_model(os.path.join(out, name + ".a1w"), parts)
    return f"{name}: {tris} triangles, {size // 1024} KB, {time.time() - start:.0f} s"


if __name__ == "__main__":
    # Without names, those that the weapons.mml beside the models' folder uses.
    names = sys.argv[2:]
    if not names:
        with open(os.path.join(sys.argv[1], os.pardir, "weapons.mml")) as fh:
            names = sorted(set(re.findall(r'file="models/(\w+)\.a1w"', fh.read())))
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, names, [sys.argv[1]] * len(names)):
            print(line, flush=True)
