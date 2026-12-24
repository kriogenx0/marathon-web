"""The weapons, gloves and shell casings, modelled after the original sprites.

usage: models.py OUT_DIR [NAME ...]      (needs numpy, scikit-image, fast-simplification)

Each function returns the parts of one model: name -> pieces, or a flash.
How the parts are placed and move is in "web/plugins/3D Weapons/weapons.mml".
"""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from sdf import (Material, Piece, both, box, build_part, bump, cone, cut, cyl, ellipsoid,
                 flash_quad, loft, place, torus, union, write_model)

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
SCOPE_RING = M((74, 20, 18), metal=.3, gloss=.45, kind=M.PLAIN)   # red eyepiece ring of the original magnum
GLOVE = M((58, 31, 28), gloss=.26, kind=M.LEATHER)   # the originals' red-brown gloves
GLOVE_PAD = M((58, 30, 26), gloss=.3, kind=M.LEATHER)
SLEEVE = M((36, 62, 37), gloss=.3, kind=M.CLOTH)    # the originals' green suit sleeve
SHELL = M((132, 14, 78), metal=.25, gloss=.6, kind=M.LEATHER)      # alien weapon
# Marathon 1's own guns (web/plugins-marathon/3D Weapons).
M1_GREY = M((150, 153, 160), metal=.65, gloss=.6, kind=M.METAL)
M1_HULL = M((78, 80, 82), metal=.2, gloss=.35, kind=M.PLAIN)    # the launcher's mottled grey
M1_DARK = M((70, 72, 78), metal=.6, gloss=.5, kind=M.METAL)
HAZARD = M((214, 178, 24), gloss=.45, kind=M.PLAIN)
M1_TEAL = M((18, 128, 150), metal=.35, gloss=.55, kind=M.METAL)       # fusion pistol's frame
M1_MAROON = M((70, 40, 38), metal=.35, gloss=.4, kind=M.METAL)       # magnum's barrel panel and grip
M1_OLIVE = M((86, 92, 52), metal=.3, gloss=.45, kind=M.METAL)
M1_STEEL = M((92, 94, 98), metal=.85, gloss=.6, kind=M.METAL)
M1_GUNMETAL = M((24, 25, 28), metal=.9, gloss=.75, kind=M.METAL)   # near-black with sharp highlights
M1_SHELL = M((104, 8, 72), metal=.1, gloss=.45, kind=M.LEATHER)
M1_SHELL_DARK = M((96, 8, 66), metal=.15, gloss=.5, kind=M.LEATHER)
SHELL_DARK = M((78, 6, 50), metal=.25, gloss=.5, kind=M.LEATHER)
HIDE = M((206, 188, 22), metal=.1, gloss=.55, kind=M.LEATHER)


def lamp(rgb, glow=1.0):
    return M(rgb, gloss=.9, glow=glow)


# ---- hands ----

def forearm(a, b, ra, rb, seed=0.0):
    """Rolled-up combat sleeve from wrist a to elbow b."""
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, [0, 1, 0]).astype(np.float32)
    side /= np.linalg.norm(side)
    up = np.cross(side, d)

    def folds(p):
        q = p - a
        t, s, u = q @ d, q @ side, q @ up
        ang = np.arctan2(u, s)
        w = np.sin(t * .075 + 1.7 * np.sin(ang + seed) + seed) * 3.2
        w += np.sin(t * .031 - 2 * ang + seed * 2) * 4.5
        w += np.sin(t * .16 + 3 * ang + 1.3 * np.sin(t * .05)) * 1.6
        return w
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


def grip_hand(elbow=(215, -330, 300), radius=30, thumb=True, seed=0.0):
    """Right hand closed round an upright handle at the origin, seen from
    behind, with human proportions: the back of the hand and the knuckles on
    the outer (+x) side, four separate jointed fingers wrapping round the
    front of the handle with their tips curled in on the far side, the palm
    and its heel behind the handle, the web between thumb and forefinger
    wrapping the back of the grip, and a full two-jointed thumb along the
    inner side. The hand narrows at the wrist before the cuff. Units are
    millimetres-ish: a finger is about 20 thick, the palm about 85 wide."""
    r = radius
    ch = []
    # index, middle, ring, little: slightly different lengths and thicknesses
    for i, (y, rad, back, ln) in enumerate(((46, 10.5, 0, 1.0), (22, 11, 2, 1.06),
                                             (-2, 10.5, 5, 1.0), (-25, 9, 9, .86))):
        mcp = (r + 16, y, 18 + back)                      # knuckle
        pip = (r + 9, y - 2, -r * ln - 8 + back * .5)     # first joint, front of the handle
        dip = (-r * .2, y - 3, -r * ln - 16)              # second joint, across the front
        tip = (-r - 6, y - 4, -r * .55)                   # tip curled in on the far side
        ch.append(([mcp, pip, dip, tip], rad))
    digits = fingers(ch, k=1.2)                           # creases between fingers
    knuckles = union(*[ellipsoid((8, 9.5, 10), (r + 24, y, 18 + back))
                       for y, back in ((46, 0), (22, 2), (-2, 5), (-25, 9))])
    # Back of the hand and palm: wide across the knuckles, flat, wrapping the
    # back of the grip in a curve (the web), with the heel below.
    palm = union(box((11, 38, 24), (r + 10, 10, 22), r=9),
                 box((r + 6, 30, 10), (4, 6, r + 10), r=9),
                 ellipsoid((22, 24, 15), (-r * .3, -26, r + 12)), k=10)
    web = cone((r + 6, 54, 20), (-r * .2, 52, r + 8), 13, 11)
    glove = union(digits, palm, web, knuckles, k=4)
    thumb_parts = None
    if thumb:
        base = np.array([-r * .4, 0, r + 16]); j1 = np.array([-r - 6, 36, 14])
        j2 = np.array([-r - 10, 46, -22]); tp = np.array([-r - 8, 48, -46])
        thumb_parts = (base, j1, j2, tp)
        th = union(cone(base, j1, 18, 14), cone(j1, j2, 14, 12), cone(j2, tp, 12, 10),
                   ellipsoid((9, 6, 6), tuple(tp + (2, 6, -2))), k=5)
        glove = union(glove, th, k=6)
    # Narrow wrist, then the cuff.
    wrist = np.array([r * .45, -78, r + 30])
    w2 = wrist + (np.array(elbow) - wrist) * .16
    glove = union(glove, cone((r * .45, -26, r + 18), wrist, 30, 23), cone(wrist, w2, 23, 26), k=10)
    s0 = wrist + (np.array(elbow) - wrist) * .06
    pieces = [Piece(glove, GLOVE, 2.2, .2),
              Piece(forearm(s0, elbow, 46, 62, seed), SLEEVE, 4.5, .3)]
    if thumb:
        # The originals' gloves are green on the outside of the thumb only.
        base, j1, j2, tp = thumb_parts
        outside = union(cone(base, j1, 19.5, 15.5), cone(j1, j2, 15.5, 13.5),
                        cone(j2, tp, 13.5, 11.5), k=5)
        pieces.append(Piece(both(outside, box((28, 120, 140), (-r - 14, 20, 0))), SLEEVE, 2.0, .2))
    return pieces


def _aim(d):
    """Rotation that turns the z axis towards d."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    return dict(rx=float(np.degrees(np.arctan2(-d[1], np.hypot(d[0], d[2])))),
                ry=float(np.degrees(np.arctan2(d[0], d[2]))))


def moved(pieces, **kw):
    return [Piece(place(p.shape, **kw), p.material, p.voxel, p.keep) for p in pieces]


def flash(size, center):
    return ("flash", size, center)


# ---- weapons ----

def magnum():
    body = [
        Piece(cut(box((37, 34, 205), (0, 92, -150), r=8), box((50, 30, 130), (0, 62, -270), r=4)), DARK),
        Piece(cyl(17, -390, -200, (0, 98)), DARK),                                     # barrel lug
        Piece(union(*[box((22, 4, 6), (0, 82, z), r=2) for z in range(-380, -200, 22)]), BLACK, 2.5),
        Piece(place(box((25, 78, 32), r=12), at=(0, 6, 12), rx=-10), BLACK),            # grip
        Piece(torus(30, 6, (0, 48, -78), axis=0), DARK),                              # trigger guard
        Piece(union(box((8, 22, 20), (0, 172, -300), r=4), box((8, 22, 20), (0, 172, -190), r=4)), DARK),
        # Telescopic sight.
        Piece(cut(union(cyl(33, -300, -190, (0, 214), r=5), cyl(41, -400, -296, (0, 214), r=6),
                        cyl(40, -196, -120, (0, 214), r=6), k=8),
                  cyl(33, -140, -100, (0, 214), r=1)), DARK, 2.6),
        Piece(ellipsoid((33, 33, 8), (0, 214, -138)), GLASS),
        Piece(torus(37, 4.5, (0, 214, -122)), SCOPE_RING, 2.4),
        Piece(union(cyl(14, 244, 268, (0, -248), axis=1), cyl(14, 26, 54, (214, -248), axis=0)), DARK, 2.5),
    ]
    slide = [
        Piece(cut(union(box((42, 34, 214), (0, 132, -168), r=11), cyl(40, -382, 44, (0, 128), r=8), k=6),
                  box((30, 26, 52), (36, 154, -110), r=3),
                  *[box((3.5, 26, 4), (s * 43, 134, z), r=1) for s in (-1, 1) for z in range(-20, 40, 14)]),
              STEEL, 2.6, .25),
        Piece(box((20, 17, 48), (12, 142, -110), r=4), STEEL),                       # chamber
        Piece(cut(box((26, 10, 9), (0, 172, 26), r=3), box((7, 9, 20), (0, 182, 26), r=1)), BLACK, 2.2),
        Piece(union(box((8, 20, 9), (0, 138, 56), r=4), cone((0, 150, 54), (0, 162, 74), 8, 7)), DARK, 2.4),
    ]
    mag = [
        Piece(box((18, 74, 27), (0, 0, 0), r=5), DARK),
        Piece(box((22, 7, 32), (0, -76, 0), r=4), STEEL),
        Piece(union(cyl(10, -26, 8, (0, 80), r=2), ellipsoid((9.5, 9.5, 20), (0, 80, -24))), BRASS, 2),
    ]
    return {"body": body + grip_hand(), "slide": slide, "mag": mag,
            "offhand": moved(grip_hand(elbow=(150, -330, 330), radius=22, seed=2), mirror=True),
            "flash": flash(230, (0, 132, -420))}


def shotgun():
    barrels = union(cyl(39, -640, -20, (-41, 128), r=4), cyl(39, -640, -20, (41, 128), r=4))
    bores = union(cyl(30, -700, -560, (-41, 128), r=1), cyl(30, -700, -560, (41, 128), r=1))
    gun = [
        Piece(cut(barrels, bores), STEEL, 3.2, .22),
        Piece(union(cyl(30.5, -600, -560, (-41, 128)), cyl(30.5, -600, -560, (41, 128))), BLACK),
        Piece(box((11, 9, 300), (0, 160, -330), r=4), DARK),
        Piece(union(torus(39, 5, (-41, 128, -632)), torus(39, 5, (41, 128, -632))), BRIGHT, 2.4),
        Piece(union(box((50, 26, 130), (22, 150, -170), r=8)), STEEL),                 # loading block
        Piece(union(loft([(-120, 84, 70, 172), (0, 86, 62, 178), (20, 82, 66, 172)], power=2.6),
                    ellipsoid((85, 57, 72), (0, 120, 16)), k=12), STEEL, 3, .25),      # receiver
        Piece(cut(union(box((88, 40, 165), (0, 92, -330), r=22)), box((60, 60, 200), (0, 158, -330), r=4)), WOOD),
        Piece(union(cone((0, 80, 30), (0, -6, 58), 34, 31), cone((0, -6, 58), (0, -110, 92), 31, 40), k=14), REDWOOD),
        Piece(union(cone((0, 60, -40), (0, 4, -66), 7, 7), cone((0, 4, -66), (0, -74, -62), 7, 7),
                    cone((0, -74, -62), (0, -96, -20), 7, 7), k=5), BRIGHT, 2.4),      # lever
        Piece(union(cone((-86, 124, -30), (-98, 112, 6), 9, 7), ellipsoid((12, 12, 14), (-100, 112, 12))), BRIGHT, 2.4),
        Piece(union(box((9, 9, 34), (0, 176, -6), r=4), cone((0, 172, 34), (0, 186, 62), 8, 7), k=5), DARK, 2.4),   # hammer
    ]
    return {"gun": gun, "hand": moved(grip_hand(radius=32, seed=1), at=(0, -8, 52), rx=-14),
            "flash": flash(330, (0, 128, -700))}


def rifle():
    cowl = loft([(-640, 26, 96, 176), (-600, 62, 60, 212), (-500, 98, 34, 250), (-340, 120, 20, 272),
                 (-160, 128, 14, 274), (10, 122, 16, 258)], r=6, power=2.3)
    spine = loft([(-655, 10, 150, 192), (-600, 18, 180, 232), (-500, 24, 220, 270), (-340, 27, 240, 292),
                  (-150, 27, 240, 290)], r=5, power=2.4)
    groove = [box((3.5, 60, 300), (s * 40, 262, -420), r=2) for s in (-1, 1)]
    well = loft([(-250, 34, 200, 330), (-205, 62, 190, 330), (-120, 72, 180, 330), (60, 74, 170, 330)], power=3)
    body = [
        Piece(cut(union(cut(cowl, *groove), spine, k=4), well, k=5), COWL, 4, .2),
        Piece(loft([(-236, 34, 150, 214), (-200, 54, 150, 246), (-110, 62, 140, 256), (40, 62, 130, 236)],
                   r=5, power=2.6), WOOD, 3.4, .2),
        Piece(loft([(-20, 100, 30, 210), (40, 128, 6, 214), (110, 132, -14, 196), (190, 112, -30, 160),
                    (230, 60, 0, 110)], r=8, power=2.2), COWL, 4, .2),                # stock hump
        Piece(torus(62, 6, (0, 150, 34)), BRIGHT, 3),
        Piece(box((104, 52, 290), (0, 34, -230), r=16), DARK, 4),                     # lower receiver
        Piece(cut(cyl(40, -720, -300, (0, 18), r=5), cyl(29, -760, -640, (0, 18), r=1)), STEEL, 3.4),   # grenade tube
        Piece(cyl(29.5, -690, -650, (0, 18)), BLACK),
        Piece(cut(cyl(20, -740, -600, (0, 122), r=3), cyl(11, -760, -700, (0, 122), r=1)), DARK, 3),
        Piece(box((13, 60, 40), (0, -40, -80), r=6), BLACK),
        # Side lamp.
        Piece(cut(union(cyl(44, -120, 0, (-146, 72), r=12), cone((-100, 72, -60), (-140, 72, -60), 26, 26)),
                  cyl(32, -14, 20, (-146, 72), r=2)), STEEL, 3),
        Piece(ellipsoid((30, 30, 13), (-146, 72, -10)), lamp((225, 232, 240), .55)),
        Piece(union(*[box((3, 14, 26), (s * 103, 60, z), r=2) for s in (-1, 1) for z in (-420, -360, -300)]), BLACK),
    ]
    grip = [Piece(place(box((26, 74, 32), r=13), at=(0, -78, 30), rx=-12), BLACK)]
    mag = [
        Piece(loft([(-52, 26, -110, 96), (-20, 29, -118, 96), (44, 29, -118, 96), (54, 25, -112, 96)], r=5, power=5), COWL),
        Piece(union(*[box((31, 4, 40), (0, y, 0), r=2) for y in (-84, -58, -32)]), DARK, 2.6),
        Piece(union(cyl(11, 0, 38, (0, 104), r=2), cone((0, 104, 0), (0, 104, -34), 10, 3)), BRASS, 2),
    ]
    return {"body": body + grip + moved(grip_hand(elbow=(230, -340, 320)), at=(0, -80, 26), rx=-12),
            "mag": mag,
            "offhand": moved(grip_hand(elbow=(120, -340, 330), radius=30, seed=3), at=(0, -60, 4), mirror=True),
            "flash": flash(330, (0, 122, -780))}


def fusion():
    shell = cut(union(box((64, 52, 190), (0, 130, -130), r=16), box((56, 30, 24), (0, 122, 66), r=14), k=16),
                box((2.4, 80, 260), (0, 182, -100), r=1),
                box((80, 3, 3), (0, 180, 22), r=1), box((11, 16, 62), (26, 182, -92), r=4))
    body = [
        Piece(shell, CERAMIC, 2.8, .24),
        Piece(union(box((72, 28, 60), (0, 132, -60), r=12), box((70, 22, 46), (0, 132, -210), r=12)), CERAMIC, 3),
        Piece(box((46, 34, 150), (0, 70, -120), r=12), CERAMIC_DARK),
        Piece(union(cyl(44, -370, -300, (0, 128), r=10), cyl(34, -420, -350, (0, 128), r=8)), CERAMIC_DARK, 3),
        Piece(union(*[torus(39, 7, (0, 128, z)) for z in (-338, -364, -390)]), BRIGHT, 2.6),
        Piece(union(*[box((9, 9, 26), (s * 34, 184, -290), r=4) for s in (-1, 1)]), DARK, 2.6),
        Piece(place(box((27, 98, 34), r=12), at=(0, -14, 20), rx=-10), CERAMIC),
        Piece(torus(30, 6, (0, 40, -70), axis=0), CERAMIC_DARK),
        Piece(box((9, 5, 58), (26, 178, -92), r=2), lamp((120, 150, 235), .5), 2.2),
    ] + grip_hand(seed=4)
    return {"body": body,
            "coil": [Piece(cyl(24, -432, -330, (0, 128), r=8), lamp((60, 200, 255), .8)),
                     Piece(ellipsoid((8, 8, 8), (26, 184, 4)), lamp((90, 170, 255), .9), 1.6)],
            "charge": [Piece(ellipsoid((9, 9, 9), (26, 186, 4)), lamp((255, 40, 20), 1), 1.6)],
            "flash": flash(270, (0, 128, -450))}


def launcher():
    tube = cut(cyl(150, -760, 330, (0, 190), r=8), cyl(126, 180, 400, (0, 190), r=2),
               cyl(126, -900, -640, (0, 190), r=2))
    body = [
        Piece(tube, LAUNCHER, 6, .16),
        Piece(union(cyl(127, 170, 190, (0, 190)), cyl(127, -660, -640, (0, 190))), BLACK, 6, .2),
        Piece(union(torus(152, 20, (0, 190, 318)), torus(152, 15, (0, 190, 60)), torus(152, 15, (0, 190, -240)),
                    torus(150, 20, (0, 190, -745))), COWL, 4.5, .16),
        # Two rockets' rear ends in the breech.
        Piece(union(cyl(54, 160, 214, (-58, 222), r=10), cyl(54, 160, 214, (58, 158), r=10)), DARK, 4),
        Piece(union(torus(38, 6, (-58, 222, 214)), torus(38, 6, (58, 158, 214))), BRIGHT, 3),
        Piece(union(box((30, 24, 460), (0, 340, -200), r=8)), DARK, 4.5),
        Piece(loft([(-250, 78, -70, 60), (-120, 96, -90, 70), (120, 100, -96, 70), (170, 84, -76, 60)], r=10, power=4),
              LAUNCHER, 4.5, .2),
        Piece(union(*[box((104, 5, 90), (0, y, 0), r=2) for y in (-58, -30, -2)]), DARK, 3.5),
        Piece(union(box((26, 34, 34), (118, -30, 40), r=7), box((16, 48, 14), (138, -34, 40), r=5)), BRIGHT, 3),
        Piece(cone((-20, -80, 60), (-60, -420, 180), 52, 46), COWL, 4.5),              # shoulder rest
        Piece(place(box((28, 90, 34), r=13), at=(120, -140, 40), rx=-8), BLACK),
        # Sight.
        Piece(cut(box((44, 38, 60), (138, 330, -160), r=8), box((32, 26, 90), (138, 330, -160), r=4)), DARK, 3),
        Piece(box((33, 27, 3), (138, 330, -190), r=1), GLASS, 2.6),
    ] + moved(grip_hand(elbow=(240, -300, 280), seed=5), at=(120, -120, 40), rx=-8)
    return {"body": body, "flash": flash(520, (0, 190, -840))}


def flamethrower():
    body = [
        Piece(union(ellipsoid((132, 122, 190), (0, 92, -120)), loft([(-460, 40, 60, 140), (-380, 66, 40, 170),
              (-220, 104, 10, 200), (-120, 110, 0, 204)], power=2.2), k=30), DARK, 4.5, .2),
        Piece(union(loft([(-300, 34, 100, 206), (-160, 44, 100, 232), (-40, 46, 100, 226), (40, 34, 100, 190)],
                         r=6, power=3)), COWL, 3.6, .2),                              # top plate
        Piece(loft([(-20, 74, 40, 176), (50, 80, 30, 162), (92, 52, 50, 130)], r=8, power=2.4), COWL, 3.6),
        Piece(cut(cyl(36, -620, -420, (0, 100), r=5), cyl(25, -700, -560, (0, 100), r=1)), STEEL, 3.2),
        Piece(cyl(25.5, -600, -570, (0, 100)), BLACK),
        Piece(union(torus(40, 7, (0, 100, -600)), torus(40, 7, (0, 100, -540)), torus(40, 7, (0, 100, -480))), DARK, 3),
        Piece(cyl(10, -640, -300, (0, 40), r=4), BRIGHT, 2.8),                        # pilot pipe
        # Pressure gauge.
        Piece(place(cut(cyl(38, -16, 14, r=5), cyl(30, 6, 30, r=1)), at=(92, 196, -40), rx=-38, ry=8), BRIGHT, 2.4),
        Piece(place(cyl(30, -4, 7, r=1), at=(92, 196, -40), rx=-38, ry=8), lamp((235, 235, 230), .22), 2.4),
        Piece(place(both(cyl(26, 4, 9, r=1), box((30, 30, 30), (30, 24, 0), r=1)), at=(92, 196, -40), rx=-38, ry=8),
              lamp((225, 30, 16), .35), 2),
        Piece(place(cone((0, 0, 9), (-16, 14, 9), 2.6, 1.6), at=(92, 196, -40), rx=-38, ry=8), BLACK, 1.2, .5),
        # Fuel bottle and hose.
        Piece(cyl(46, -120, 64, (-168, 26), r=26), CERAMIC, 3.4),
        Piece(cyl(48, -70, -20, (-168, 26), r=5), DARK, 3.4),
        Piece(union(cone((-168, 26, -110), (-150, 40, -190), 13, 13), cone((-150, 40, -190), (-80, 60, -230), 13, 13), k=8), BLACK, 3),
        Piece(place(box((27, 84, 32), r=13), at=(20, -50, 60), rx=-10), BLACK),
    ] + moved(grip_hand(elbow=(260, -300, 300), seed=6), at=(20, -34, 60), rx=-10) \
      + moved(grip_hand(elbow=(60, -420, 60), radius=44, seed=7), at=(-168, 10, -20), rx=-62, rz=20, mirror=True)
    return {"body": body,
            "pilot": [Piece(ellipsoid((9, 9, 24), (0, 46, -652)), lamp((90, 150, 255), 1), 2)],
            "flash": flash(330, (0, 100, -660))}


def alien():
    def ridges(p):
        return 7 * np.sin(p[:, 2] * .12 + .02 * np.abs(p[:, 0])) * np.clip((p[:, 1] - 60) / 80, 0, 1)

    def scales(p):
        return 3.5 * np.sin(p[:, 2] * .06 + p[:, 1] * .05) * np.sin(p[:, 1] * .08)
    side = loft([(-420, 26, 20, 120), (-340, 56, -20, 190), (-160, 78, -70, 214), (60, 86, -130, 196),
                 (240, 80, -170, 120)], r=8, power=2.5)
    body = [
        Piece(bump(union(place(side, at=(-122, 20, 0), ry=-7), place(side, at=(122, 20, 0), ry=7)), scales), SHELL, 5, .2),
        Piece(bump(loft([(-560, 16, 120, 176), (-480, 48, 70, 214), (-300, 84, 40, 250), (-120, 92, 30, 250),
                         (20, 84, 30, 226)], power=2.1), ridges), SHELL, 4, .3),
        Piece(loft([(-150, 40, 110, 238), (-90, 84, 60, 256), (40, 104, 0, 240), (200, 118, -80, 190),
                    (300, 112, -120, 130)], r=8, power=2.4), HIDE, 4.5, .2),
        Piece(box((150, 60, 180), (0, -40, 40), r=30), SHELL_DARK, 6),
        Piece(union(cone((-60, 60, -380), (-34, 110, -600), 26, 8), cone((60, 60, -380), (34, 110, -600), 26, 8)), SHELL_DARK, 3.4),
        Piece(union(*[ellipsoid((13, 13, 18), (s * 122, 226, z)) for s in (-1, 1) for z in (-180, -110, -40)]), HIDE, 3),
    ]
    return {"body": body,
            "core": [Piece(ellipsoid((24, 24, 60), (0, 120, -550)), lamp((255, 150, 30), .7), 3)],
            "flash": flash(400, (0, 120, -620))}


def smg():
    ring = union(torus(50, 6, (0, 304, -300)), cone((0, 262, -300), (0, 296, -300), 5, 4))
    body = [
        Piece(ring, DARK, 2.4, .25),
        Piece(union(cyl(34, -330, -140, (0, 214), r=8), cyl(42, -300, -262, (0, 222), r=8), k=8), TEAL, 3),
        Piece(union(loft([(-560, 62, 60, 176), (-480, 84, 46, 206), (-330, 88, 40, 212)], r=6, power=2.1)), DARK, 4),   # shroud
        Piece(cut(cyl(30, -640, -500, (0, 126), r=4), cyl(17, -700, -600, (0, 126), r=1)), STEEL, 3),
        Piece(union(cyl(80, -350, 40, (0, 140), r=16)), TEAL, 4, .2),                 # upper cylinder
        Piece(torus(68, 4, (0, 140, 40)), DARK, 3),
        Piece(cyl(14, 34, 48, (0, 140), r=4), BRIGHT, 2.8),
        Piece(box((34, 40, 130), (22, 40, -110), r=12), BLACK, 4),                    # cradle the drum slides over
        Piece(union(cone((-60, 60, -80), (-150, -70, 70), 34, 40), cone((-150, -70, 70), (-190, -220, 150), 40, 46), k=16), DARK, 4),
        Piece(cone((-88, 150, -120), (-128, 168, -84), 12, 12), BRIGHT, 2.6),
        Piece(place(box((27, 80, 32), r=13), at=(20, -140, 40), rx=-10), BLACK),
    ] + moved(grip_hand(elbow=(260, -300, 300), seed=8), at=(20, -130, 40), rx=-10)
    drum = [Piece(cyl(112, -300, 96, r=20), TEAL, 4.2, .2),
            Piece(torus(96, 4, (0, 0, 96)), DARK, 3),
            Piece(cyl(18, 90, 106, r=5), BRIGHT, 2.8),
            Piece(union(*[box((5, 6, 170), (113 * np.cos(a), 113 * np.sin(a), -110), r=2.5)
                          for a in np.radians((-20, 5, 30, 150, 175, 200))]), STEEL, 3)]
    return {"body": body, "drum": drum,
            "offhand": moved(grip_hand(elbow=(240, 220, 440), radius=44, thumb=False, seed=9), at=(-66, -62, -60), rx=80, rz=-20, mirror=True),
            "flash": flash(300, (0, 126, -690))}


def fist():
    """Left fist, knuckles forward, with a spiked knuckleduster (mirrored for the right)."""
    ch = []
    for i, x in enumerate((-60, -21, 19, 57)):
        r = (19, 21.5, 22, 20)[i]
        d = (-10, 2, 4, -4)[i]
        ch.append(([(x, 26, 0), (x, 24, -70 - d), (x + 1, -26, -88 - d), (x + 2, -48, -44), (x + 2, -34, -14)], r))
    glove = union(fingers(ch, k=3), box((74, 34, 66), (0, 4, 22), r=26),
                  cone((70, -8, 30), (72, -36, -40), 25, 21), cone((72, -36, -40), (22, -58, -76), 21, 18),
                  cone((0, 0, 60), (-6, -4, 128), 50, 43), k=11)
    duster = union(cone((-80, 28, -76), (78, 28, -82), 11, 11), cone((-80, 28, -76), (-92, 0, -30), 9, 9),
                   cone((78, 28, -82), (92, 0, -36), 9, 9), k=6)
    studs = union(*[cone((x, 32, -86 - d), (x, 38, -122 - d), 13, 4) for x, d in ((-60, -8), (-21, 2), (19, 4), (57, -2))])
    arm = np.array([-10, -4, 128]), np.array([-190, -230, 1080])
    band = place(union(cyl(53, -16, 16, r=5)), at=(-14, -10, 146), **_aim(arm[1] - arm[0]))
    return {"body": [Piece(glove, GLOVE, 3.2, .22), Piece(duster, BRIGHT, 2.6), Piece(studs, BRIGHT, 2.2, .3),
                     Piece(box((66, 7, 34), (0, 38, 14), r=6), GLOVE_PAD),
                     Piece(union(*[box((13, 7, 15), (x, 43, -36), r=5) for x in (-60, -21, 19, 57)]), GLOVE_PAD),
                     Piece(band, BRIGHT, 3),
                     Piece(place(torus(54, 4), at=(-14, -10, 146), **_aim(arm[1] - arm[0])), DARK, 2.6),
                     Piece(forearm((-20, -20, 176), arm[1], 52, 96, 2.2), SLEEVE, 4.5, .3)]}


def casing(length, radius):
    def make():
        h = length / 2
        return {"body": [Piece(cut(union(cyl(radius, -h, h, r=2), cyl(radius * 1.12, h - 5, h, r=1.5)),
                                   cyl(radius * .8, -h - 20, h * .6, r=1), cyl(radius * .3, h - 2, h + 9, r=.5),
                                   torus(radius * 1.05, 2.2, (0, 0, h - 8))), BRASS, 1.8, .3)]}
    return make


# Marathon 1. Each is shaped after that game's own sprite (collection 1 of
# its Shapes), seen from the same angle; the hands are the same outfit.
def m1_fist():
    """Marathon 1's fist (Alex's notes on its pictures): the LEFT hand,
    upright, seen from the finger side with the thumb across the top, its
    fingers closed tight round a short steel rod. The rod is mostly hidden
    by the hand: a ball end shows above the thumb and below the little
    finger (the punch frames). A studded steel bar joined to the rod's top
    runs down over the knuckles, a thin wire curves from it round the
    outside of the wrist, and a pale band circles the sleeve.
    Built as a right hand, then mirrored. Origin = the rod's middle; +y = up."""
    rod = union(cyl(14, -50, 70, (0, 0), r=5, axis=1),
                ellipsoid((18, 17, 18), (0, 74, 0)), ellipsoid((17, 16, 17), (0, -54, 0)), k=6)
    knuckles = [(50, 50, -14), (54, 25, -18), (54, 0, -18), (50, -24, -14)]
    bar = union(cone((0, 82, 0), (42, 70, -16), 8, 8),
                *[cone(p, q, 8, 8) for p, q in zip([(42, 70, -16)] + knuckles[:-1], knuckles)], k=6)
    studs = union(*[ellipsoid((11, 11, 11), (x + 9, y, z - 8)) for x, y, z in knuckles])
    wire = union(cone((-8, 86, 4), (-30, 24, 30), 3.5, 3.5), cone((-30, 24, 30), (-4, -60, 70), 3.5, 3.5),
                 cone((-4, -60, 70), (-64, -186, 134), 3.5, 3.5), k=6)  # from the bar's top round the thumb side of the wrist
    elbow = np.array([-120, -360, 260]); wrist = np.array([40, -70, 50])
    at = wrist + .32 * (elbow - wrist)
    band = place(cyl(50, -14, 14, r=4), at=tuple(at), **_aim(elbow - wrist))
    body = [Piece(rod, M1_STEEL, 2.2, .3), Piece(union(bar, studs, k=3), BRIGHT, 2.2, .3),
            Piece(wire, DARK, 1.6), Piece(band, M1_GREY, 3),
            Piece(box((34, 56, 22), (18, 10, -12), r=18), GLOVE, 3)]  # fills the closed fingers into one fist
    body += grip_hand(elbow=tuple(elbow), radius=14, seed=8)
    return {"body": moved(body, mirror=True)}


def m1_magnum():
    """Marathon 1's magnum, built from its pickup picture (a side view): a long
    near-black slide, a bright fluted revolver cylinder bulging out on the right, level
    with the hammer, right above the trigger guard (Alex), a long scope along most of the top (Alex; seen from above in the
    recoil and reload frames) whose rear lens is the
    bright circle seen in the hand, the hammer just behind the slide below the
    scope, a narrow barrel reaching past the scope, a rounded brown foregrip
    around the lower barrel, wider than it, a grey trigger guard
    and a maroon grip sloping back. Held in the LEFT hand, as the original
    shows (thumb on the right of the grip). Origin = grip; -z = muzzle."""
    slide = union(box((24, 40, 205), (0, 172, -170), r=14),
                  cyl(28, -330, 30, (0, 182), r=12), cyl(17, -470, -300, (0, 182), r=6), k=16)
    body = [
        Piece(slide, DARK, 3, .2),
        Piece(union(cyl(26, -330, 30, (0, 240), r=10), union(box((10, 12, 30), (0, 216, -60), r=4), box((10, 12, 30), (0, 216, -260), r=4))), DARK, 2.6),  # scope
        Piece(cyl(10, 30, 37, (0, 240), r=3), BRIGHT, 2),                             # scope's rear lens
        Piece(torus(15, 4, (0, 240, 33)), BLACK, 2),
        Piece(place(box((5, 13, 7), r=2), at=(0, 196, 40), rx=25), M1_GREY, 2),       # hammer
        Piece(box((38, 42, 155), (0, 140, -285), r=30), M1_MAROON, 3),                # brown foregrip from the guard almost to the muzzle, wider than the barrel (Alex)
        Piece(cut(cyl(20, -490, -460, (0, 182), r=5), cyl(9, -500, -440, (0, 182), r=1)), DARK, 2.4),  # muzzle on the narrow barrel
        Piece(cut(cyl(34, -140, -40, (14, 168), r=8),
                  union(*[cyl(7, -150, -30, (14 + 34 * np.cos(q), 168 + 34 * np.sin(q)), r=2)
                          for q in np.linspace(0, 2 * np.pi, 6, endpoint=False)])), BRIGHT, 2.2, .3),  # revolver cylinder (Alex)
        Piece(torus(36, 7, (0, 100, -90), axis=0), M1_GREY, 2.4),                     # trigger guard
        Piece(union(cone((0, 128, -96), (0, 100, -100), 6, 5), cone((0, 100, -100), (0, 82, -86), 5, 4)), BRIGHT, 1.8),  # trigger
        # Ergonomic grip as in the pickup: finger grooves on the front, a flared
        # base and a screw on the side, sloping back.
        Piece(place(cut(union(box((22, 80, 30), (0, 0, 0), r=12), box((26, 16, 40), (0, -78, 8), r=10), k=14),
                        union(*[cyl(13, -40, 40, (y, -40), r=2, axis=0) for y in (40, 10, -20)])),
                    at=(0, 60, 18), rx=-18), M1_MAROON),
        Piece(place(cyl(6, 22, 26, (-50, 6), r=1, axis=0), at=(0, 60, 18), rx=-18), BRIGHT, 2),  # screw
    ]
    body += moved(grip_hand(elbow=(-420, -420, 520), seed=3), at=(0, 98, 14), rx=-18, mirror=True)
    return {"body": body, "flash": flash(260, (0, 182, -520))}


def m1_rifle():
    """Marathon 1's assault rifle. In first person (what players see all the
    time, so it wins where the pictures clash) you look along it from behind
    and a little above: a near-black bell-shaped housing that runs off the
    bottom of the view, narrowing to a stepped tip, the bullet barrel (Alex).
    A window round the upper half of the housing shows a ring of heat sink
    plates (Alex: "plates, like heat sink"), which from above-behind read as
    the arc of bright blocks. Red lights sit low on the left of the back, with
    a thin bright rib down the middle. From the pickup and Alex's notes: four
    separate smooth grenade cylinders under the housing with a band round the
    middle, a small grenade barrel, the trigger inside a pale guard, a pistol
    grip and an open stock with a pale strip curving down beneath it.
    Origin = middle of the back of the housing; -z = muzzle."""
    housing = union(ellipsoid((146, 146, 34), (0, 0, 0)),
                    cyl(142, -240, 0, r=30),
                    cone((0, 0, -240), (0, 0, -360), 130, 66), k=30)
    window = both(cyl(160, -215, -140), box((170, 110, 60), (0, 110, -178), r=0))
    core = cyl(84, -250, -100, r=6)
    plates = union(*[place(box((5, 30, 36), (0, 112, 0), r=1.5), at=(0, 0, -178), rz=a)
                     for a in np.linspace(-72, 72, 13)])
    tip = union(cyl(64, -420, -350, r=10), cyl(50, -470, -420, r=8),
                ellipsoid((40, 40, 30), (0, 0, -476)), k=4)
    tube_at = [(-42, -190), (42, -190), (-42, -250), (42, -250)]
    tubes = union(*[cyl(28, -400, -60, (x, y), r=20) for x, y in tube_at])
    bands = union(*[cyl(30, -250, -215, (x, y), r=3) for x, y in tube_at])
    body = [
        Piece(cut(housing, window), M1_GUNMETAL, 5, .2),
        Piece(core, BLACK, 4),
        Piece(plates, BRIGHT, 2, .3),                                                # heat sink plates (Alex)
        Piece(tip, M1_GUNMETAL, 3.5, .2),                                            # bullet barrel (Alex)
        Piece(cyl(16, -510, -480), BLACK, 2),
        Piece(box((5, 6, 70), (0, 143, -70), r=2), BRIGHT, 1.8, .3),                 # thin bright rib
        Piece(union(*[ellipsoid((6.5, 6.5, 6.5), at) for at in ((-62, 128, -112), (-84, 116, -62), (-102, 100, -14))]),
              lamp((240, 30, 20), .9), 2),                                           # red lights (Alex: 3)
        Piece(tubes, M1_STEEL, 3, .3),                                               # grenade cylinders (Alex)
        Piece(bands, BLACK, 2.4),
        Piece(cyl(16, -450, -400, (0, -220), r=4), BLACK, 2),                        # grenade barrel
        Piece(place(box((22, 90, 30), r=10), at=(0, -300, 60), rx=-22), BLACK, 3),   # pistol grip
        Piece(union(cone((0, -270, -60), (0, -360, 10), 7, 7), cone((0, -360, 10), (0, -400, 100), 7, 7), k=6), M1_GREY, 2, .3),  # pale guard
        Piece(cone((0, -280, -20), (0, -330, -24), 7, 5), BLACK, 1.8),               # trigger (Alex)
        Piece(cut(box((22, 55, 150), (0, -120, 200), r=12), box((40, 32, 118), (0, -120, 200), r=8)), M1_GUNMETAL, 3, .2),  # open stock frame
        Piece(union(cone((0, -170, 110), (0, -200, 260), 6, 6), cone((0, -200, 260), (0, -235, 360), 6, 5), k=6), M1_GREY, 2, .3),
    ] + moved(grip_hand(elbow=(260, -420, 420), seed=4), at=(0, -300, 60), rx=-22)
    return {"body": body, "flash": flash(380, (0, 0, -530))}


def m1_fusion():
    """Marathon 1's fusion pistol, built from its pickup picture (a side
    view): a dark boxy upper body with a rail, a rounded silver back with
    three small red lights set into it (what the player sees: two
    shoulders with a dip, tapering to a point over the hand), a long barrel
    with a groove down the middle (Alex), a teal frame below that
    runs from a front block with a pale panel round to the grip, enclosing
    the fingers, and a small trigger. Held in the left hand like the magnum.
    Origin = grip; -z = muzzle."""
    frame = union(box((34, 90, 38), (0, -70, -300), r=12),                     # front block
                  box((32, 22, 130), (0, -150, -150), r=10),                    # bottom bar
                  place(box((32, 85, 36), r=12), at=(0, -70, -10), rx=-8), k=14)  # grip
    body = [
        # Long rounded barrel with a groove down the middle (Alex), seen from
        # above in the recoil frame.
        Piece(cut(union(box((36, 34, 200), (0, 44, -190), r=26), k=4),
                  box((6, 20, 190), (0, 80, -200), r=3)), M1_STEEL, 3, .2),
        # The back the player sees: dark steel with two rounded shoulders and a
        # dip between them where the groove starts, three small red lights set
        # into it, tapering down to a point above the hand.
        Piece(union(ellipsoid((26, 30, 28), (-20, 54, 40)), ellipsoid((26, 30, 28), (20, 54, 40)),
                    cone((0, 34, 40), (0, -8, 30), 30, 12), k=10), M1_STEEL, 2.4, .2),
        Piece(box((36, 6, 6), (0, 34, 64), r=3), DARK, 2),
        Piece(union(*[ellipsoid((4.5, 4.5, 3), (x, 34, 71)) for x in (-16, 0, 16)]), lamp((240, 30, 20), 1), 1.6),
        Piece(ellipsoid((5, 5, 5), (0, -10, 38)), BRIGHT, 1.6, .3),                      # small stud above the hand
        Piece(frame, M1_TEAL, 3.5, .2),
        Piece(box((6, 60, 26), (-35, -60, -300), r=4), lamp((200, 205, 210), .15), 2.4),  # pale panel
        Piece(box((6, 60, 26), (35, -60, -300), r=4), lamp((200, 205, 210), .15), 2.4),
        Piece(union(cone((0, -4, -86), (0, -40, -92), 6, 5), cone((0, -40, -92), (0, -60, -80), 5, 4)), BRIGHT, 1.8),
    ]
    body += moved(grip_hand(elbow=(-420, -420, 520), seed=4), at=(0, -12, -6), rx=-8, mirror=True)
    return {"body": body, "flash": flash(300, (0, 40, -420))}


def m1_launcher():
    """Marathon 1's rocket launcher, built from its pickup picture (a side
    view) and carried on the left shoulder: two ribbed grey tubes in front,
    and at the back, beside the player's head, a mottled shark-like head with
    a big dark eye ring, a small thin fin, caution tape (Alex) over a fine seam on
    its inner side and brown teeth along its underside. Origin = middle of the head;
    -z = muzzle."""
    def pits(p):
        n = np.sin(p[:, 0] * .11 + 1.3) * np.sin(p[:, 1] * .13 + .4) * np.sin(p[:, 2] * .07 + 2.1)
        return -6 * np.clip(n - .55, 0, 1) / .45
    head = union(ellipsoid((80, 125, 150), (0, 40, 20)),
                 cone((0, 0, 80), (0, -40, 220), 85, 62),
                 cone((0, 30, -120), (0, 25, -230), 80, 80), k=40)
    tubes = union(cyl(46, -800, -200, (0, 68), r=10), cyl(46, -760, -200, (0, -22), r=10), k=8)
    bores = union(cyl(30, -830, -740, (0, 68), r=2), cyl(30, -790, -700, (0, -22), r=2))
    ribs = union(*[both(union(cyl(50, z0, z1, (0, 68), r=2), cyl(50, z0, z1, (0, -22), r=2)), box((80, 140, 400), (0, 23, -400)))
                   for z0, z1 in ((-700, -665), (-635, -600), (-250, -220))])
    stripes = union(*[place(box((40, 16, 3.2), r=.5), at=(-60, -14, z), rx=35) for z in range(146, 220, 14)])
    # Caution tape (Alex): a thin flat strip stuck to the curved side.
    tape_band = both(lambda p: head(p) - 1.6, box((50, 10, 34), (-60, -14, 180), r=.5))
    eye = dict(at=(-78, 30, -110), ry=90)
    body = [
        Piece(head, M1_HULL, 4, .2),
        Piece(cut(tubes, bores), M1_GREY, 4, .2),
        Piece(ribs, M1_DARK, 3),
        Piece(place(torus(34, 10), **eye), BLACK, 3),                                  # eye ring
        Piece(place(cyl(26, -4, 6, r=3), **eye), M1_DARK, 3),
        Piece(place(box((3.5, 24, 30), r=2.5), at=(0, 118, -200), rx=-28), M1_HULL, 2),  # short curved blade just above the nose
        Piece(both(lambda p: head(p) - 1.5, box((95, 22, 260), (0, 150, -10), r=4)), M1_STEEL, 2.4),  # pale rim along the top edge
        Piece(cut(tape_band, stripes), HAZARD, 1.2),
        Piece(both(tape_band, stripes), BLACK, 1.2),
        Piece(both(lambda p: head(p) - 1.2, box((60, 2.2, 150), (-50, -32, 130), r=.5)), M1_DARK, 1.2),  # fine seam line
        Piece(ellipsoid((6, 7, 7), (-72, -52, -60)), BRIGHT, 2),                       # bolt
        Piece(union(*[cone((x, -70, z), (x, -92, z + 3), 8, 4) for z in range(-20, 210, 16) for x in (-44, 44)]),
              M1_MAROON, 2),                                                           # ribbed dark-red teeth
    ]
    # built with the taped side at -x, then mirrored, so that side faces the head with the nose ahead
    return {"body": moved(body, mirror=True), "flash": flash(500, (0, 23, -860))}


def m1_flamethrower():
    """Marathon 1's flamethrower. Alex's notes on its pickup and player
    pictures: the striped tanks are a backpack, joined by a hose to the hand
    unit. The unit is a silver upper arm with the dial on its back end (facing
    the player) and the barrel at the front, the flame coming out of a red and
    yellow glow inside it; a thin dark prong under the barrel; a dark body
    below the arm; and under that a pale silver sleeve that the right forearm
    goes into ("where hand goes", "see right hand here"). The left hand holds
    a handle on the left side. Origin = back of the sleeve; -z = barrel."""
    gauge = dict(at=(0, 70, 66), rx=-12)
    arm = union(cyl(50, -420, 20, (0, 70), r=16), ellipsoid((50, 50, 46), (0, 70, 20)), k=20)
    body = [
        Piece(arm, M1_GREY, 3.5, .2),                                                  # silver upper arm
        Piece(box((40, 18, 46), (0, 132, 0), r=8), M1_DARK, 2.6),                       # cap on top at the back
        Piece(place(cut(cyl(34, -8, 8, r=3), cyl(28, 3, 20, r=1)), **gauge), BRIGHT, 2),  # dial on the back end (Alex)
        Piece(place(cyl(28, -3, 5, r=1), **gauge), lamp((235, 235, 230), .22), 2),
        Piece(place(cone((0, 0, 7), (16, 10, 7), 2.5, 1.5), **gauge), lamp((225, 30, 16), .4), 1.2, .5),
        Piece(cut(cyl(40, -480, -410, (0, 70), r=6), cyl(26, -500, -440, (0, 70))), M1_DARK, 2.4),  # barrel (Alex)
        Piece(cyl(25, -470, -440, (0, 70)), lamp((250, 120, 20), 1), 2),                 # red and yellow glow inside
        Piece(ellipsoid((14, 14, 8), (0, 70, -452)), lamp((240, 40, 16), 1), 2),
        Piece(cone((0, 30, -400), (0, 10, -520), 6, 4), BLACK, 1.8),                     # thin prong under the barrel
        Piece(box((46, 36, 170), (0, 4, -200), r=16), DARK, 3.5, .2),                    # dark body
        Piece(cut(cyl(54, -200, 30, (28, -62), r=12), cyl(44, -60, 60, (28, -62))), M1_GREY, 3, .3),  # silver sleeve
        Piece(cone((0, -30, -60), (0, -420, -40), 14, 14), BLACK, 2.6),                  # hose to the backpack
        Piece(place(cyl(15, -70, 50, axis=1, r=4), at=(-82, -40, -110), rz=18), BLACK, 2.6),  # left handle
        Piece(cone((28, -62, -70), (60, -120, 110), 40, 38), GLOVE, 3, .2),             # right glove going into the sleeve
        Piece(forearm((60, -120, 110), (220, -380, 440), 44, 60, 6), SLEEVE, 4.5, .3),  # right forearm
    ]
    body += moved(grip_hand(elbow=(260, -420, 420), seed=7), at=(-82, -40, -110), rx=-10, rz=18, mirror=True)
    return {"body": body,
            "pilot": [Piece(ellipsoid((9, 9, 20), (0, 70, -470)), lamp((90, 150, 255), 1), 2)],
            "flash": flash(330, (0, 70, -500))}


def m1_alien():
    """Marathon 1's alien gun. Alex's notes: it wraps the player's right
    side, worn from the shoulder down, and the hand reaches in through an
    opening on its left ("top of hand"); a row of upright cyan ribs sits in
    a dark slot along the lower front, where the shot comes out. In first
    person you look down at it from the shoulder: the magenta flesh curves up
    and over the hand, then slopes down to the right, with a long cyan oval
    on its flank and the first ribs at the lower right. From the pickup: two
    lobes like ears at the front top and a small cyan eye.
    Origin = the hand; -z = front."""
    def flesh(p):
        return (8 * np.sin(p[:, 0] * .05 + p[:, 2] * .03) * np.sin(p[:, 1] * .045 + p[:, 2] * .02)
                + 3 * np.sin(p[:, 0] * .09 + p[:, 1] * .07) * np.sin(p[:, 2] * .08 + p[:, 1] * .05))
    shell = union(ellipsoid((190, 150, 300), (150, 10, -120)),                  # main body beside and over the hand
                  ellipsoid((150, 120, 150), (60, 70, 40)),                     # curve over the hand
                  ellipsoid((120, 140, 130), (-30, 150, 60)),                   # tall lobe arching over the hand
                  ellipsoid((120, 95, 160), (230, -70, -330)),                  # lower front snout
                  place(ellipsoid((40, 66, 34)), at=(150, 150, -330), rx=30),   # lobes at the front top
                  place(ellipsoid((36, 58, 30)), at=(240, 140, -300), rx=25), k=60)
    opening = union(ellipsoid((85, 80, 110), (-95, 10, 70)), cyl(70, 0, 400, (-20, -30), r=20), k=30)  # hand reaches in at the back left
    slot = box((70, 30, 40), (230, -150, -380), r=10)
    oval_at = dict(at=(-50, 40, -160), ry=10, rx=-10)
    socket = place(ellipsoid((30, 40, 90)), **oval_at)
    body = [
        Piece(bump(cut(shell, union(opening, slot, socket)), flesh), M1_SHELL, 6, .2),
        Piece(both(bump(shell, flesh), lambda p: socket(p) - 8), M1_SHELL_DARK, 4, .2),   # dark socket round the oval
        Piece(both(bump(shell, flesh), lambda p: slot(p) - 8), BLACK, 4),                 # dark slot holding the ribs
        Piece(both(bump(shell, flesh), lambda p: -opening(p) - 14), M1_SHELL_DARK, 6, .2),
        Piece(union(*[box((6, 18, 8), (x, -150, -380), r=3) for x in range(180, 290, 20)]), lamp((70, 200, 215), .4), 2),  # cyan ribs (Alex)
        Piece(place(ellipsoid((18, 28, 74)), at=(-32, 40, -160), ry=10, rx=-10), lamp((34, 140, 160), .3), 2.4),  # long cyan oval
        Piece(ellipsoid((12, 14, 12), (290, 140, -330)), lamp((90, 220, 235), .9), 2),  # small eye
    ]
    body += moved(grip_hand(elbow=(-60, -420, 460), seed=5), at=(0, 0, 0), rx=-15)
    # built on the left and mirrored, so it sits on the right arm with the hand opening on its inner side
    return {"body": moved(body, mirror=True), "flash": flash(300, (-230, -150, -500))}


MODELS = {"fist": fist, "magnum": magnum, "fusion": fusion, "rifle": rifle, "launcher": launcher,
          "flamethrower": flamethrower, "alien": alien, "shotgun": shotgun, "smg": smg,
          "magnum_casing": casing(62, 17), "rifle_casing": casing(108, 20), "smg_casing": casing(56, 18),
          "m1_magnum": m1_magnum, "m1_rifle": m1_rifle, "m1_fusion": m1_fusion, "m1_launcher": m1_launcher,
          "m1_flamethrower": m1_flamethrower, "m1_alien": m1_alien, "m1_fist": m1_fist}


def build(name, out):
    start = time.time()
    model = MODELS[name]()
    parts, tris = [], 0
    for part, spec in model.items():
        if isinstance(spec, tuple):
            groups, idx = flash_quad(*spec[1:])
            parts.append((part, True, groups, idx))
        else:
            groups, idx = build_part(spec)
            parts.append((part, False, groups, idx))
            tris += len(idx)
    size = write_model(os.path.join(out, name + ".a1w"), parts)
    return f"{name}: {tris} triangles, {size // 1024} KB, {time.time() - start:.0f} s"


if __name__ == "__main__":
    names = sys.argv[2:] or list(MODELS)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(build, names, [sys.argv[1]] * len(names)):
            print(line, flush=True)
