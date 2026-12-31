"""Marathon 1's rocket launcher as others see it: lying on the ground and on a
player's shoulder. models.m1_launcher is only the side of it that the player who
carries it sees, up close; this is all of it, from Bungie's other pictures of it:
the one on the ground (Shapes collection 7, bitmap 3), the green drawing in the
weapon display (collection 0, bitmap 18) and the player carrying it (collection 6,
bitmaps 35, 65, 37, 66 and 70).

Laid out in the pixels of the picture on the ground, which shows its left side
with the rockets pointing left: c right, r down, d towards the viewer."""
import numpy as np
from scipy.interpolate import PchipInterpolator

from sdf import Material as M, Piece

UNIT = 6.0                     # one pixel, in the game's units
MIDDLE = np.array([50.0, 24.0, 0.0])   # the pixel that is the model's origin
F = np.float32


def crd(p):
    return (p[:, 0] / UNIT + MIDDLE[0]).astype(F), (MIDDLE[1] - p[:, 1] / UNIT).astype(F), (p[:, 2] / UNIT).astype(F)


def S(g):
    return lambda p: (UNIT * g(*crd(p))).astype(F)


def line(*points):
    x, y = np.array(points, float).T
    span = np.linspace(x[0], x[-1], 1200)
    table = PchipInterpolator(x, y)(span)
    return lambda c: np.interp(c, span, table).astype(F)


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def joined(*fs, k):
    """Smoothly joined shapes."""
    def f(c, r, d):
        out = fs[0](c, r, d)
        for g in fs[1:]:
            b = g(c, r, d)
            h = np.clip(.5 + .5 * (b - out) / k, 0, 1)
            out = b + (out - b) * h - k * h * (1 - h)
        return out
    return f


def without(a, b, k=.3):
    def f(c, r, d):
        x, y = a(c, r, d), -b(c, r, d)
        h = np.clip(.5 - .5 * (y - x) / k, 0, 1)
        return y + (x - y) * h + k * h * (1 - h)
    return f


def body(top, low, half, c0, c1, n=2.3, mid=None):
    """A form with an outline seen from the side and a width, both along c."""
    def f(c, r, d):
        t, b, w = top(c), low(c), np.maximum(half(c), .3)
        h = np.maximum((b - t) / 2, .3)
        m = mid(c) if mid else 0
        k = (np.abs((d - m) / w) ** n + np.abs((r - (t + b) / 2) / h) ** n) ** (1 / n)
        return np.maximum((k - 1) * np.minimum(w, h) * .8, np.maximum(c0 - c, c - c1))
    return f


def turned(profile, r0, d0):
    """A round thing along c: (c, radius) pairs."""
    x, y = np.array(profile, float).T

    def f(c, r, d):
        out = np.hypot(r - r0, d - d0) - np.interp(c, x, y)
        return np.maximum(out * .8, np.maximum(x[0] - c, c - x[-1]))
    return f


def block(c0, c1, r0, r1, d0, d1, e=.3):
    lo, hi = np.array([c0, r0, d0], F) + e, np.array([c1, r1, d1], F) - e

    def f(c, r, d):
        q = np.stack([c, r, d], 1)
        q = np.maximum(lo - q, q - hi)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - e
    return f


def rod(points, radii, squash=1.0):
    """A chain of points (c, r, d) with a radius at each; squash: how thick across d."""
    a, w = np.array(points, F), np.array(radii, F)

    def f(c, r, d):
        q, best = np.stack([c, r, d / squash], 1), np.full(len(c), 1e9, F)
        b = a * np.array([1, 1, 1 / squash], F)
        for i in range(len(b) - 1):
            along = b[i + 1] - b[i]
            t = np.clip((q - b[i]) @ along / float(along @ along), 0, 1)
            best = np.minimum(best, np.linalg.norm(q - b[i] - t[:, None] * along, axis=1) - (w[i] + (w[i + 1] - w[i]) * t))
        return best * min(1, squash)
    return f


def mottle(c, r, d, k=1.0):
    return (np.sin(c * .9 * k + 1.7 * np.sin(r * .7 * k + d * .4)) * np.sin(r * .8 * k + 1.3 * np.sin(c * .5 * k + d * .6)) + .5 * np.sin(c * 2.1 * k + r * 1.7 + 2 * np.sin(d * 1.3)))[:, None]


# ---- the hull ----

TOP = line((58, 7.2), (62, 6.0), (66, 6.0), (72, 6.9), (80, 7.4), (86, 8.6), (91, 10.6), (95, 13.0), (98.4, 15.6), (100.6, 17.8), (101.4, 18.6))
SEAM = line((58, 19.0), (74, 18.2), (101.4, 18.7))
LOW = line((58, 21.4), (63, 23), (68, 25.4), (73, 27.6), (78, 28.4), (83, 27.4), (88, 25.6), (93, 23.2), (97, 21.2), (100.6, 19.5), (101.4, 18.8))
HALF = line((58, 9.0), (63, 10.0), (70, 11.2), (78, 11.2), (86, 9.8), (92, 7.6), (97, 4.4), (100.4, 1.7), (101.4, .4))
PORT = (77.2, 16.4, 4.4)       # c, r, radius
hull = body(TOP, LOW, HALF, 63.6, 101.4)


def side(c, r):
    """How far out the hull's side is."""
    t, b = TOP(c), LOW(c)
    return HALF(c) * np.maximum(1 - np.abs((r - (t + b) / 2) / np.maximum((b - t) / 2, .3)) ** 2.3, 0) ** (1 / 2.3)


# dents and burns on the side that the player who carries it sees: (c, r, radius, depth)
BURNS = [(70, 11, 1.0, .12), (73.5, 9.6, .8, .1), (83, 12, 1.1, .14), (87.5, 14.6, .8, .1), (69, 21, 1.0, .12), (84, 21.6, 1.1, .12), (90.5, 12.8, .6, .08), (75, 23.5, .8, .1)]


def skin(c, r, d):
    h = hull(c, r, d)
    for x, y, s, k in BURNS:
        for way in (-1, 1):
            at = x + (0 if way < 0 else 2.7), y + (0 if way < 0 else 1.1)
            h = h + (way * d > 0) * k * np.exp(-((c - at[0]) ** 2 + (r - at[1]) ** 2) / (.45 * s * s))
    port = PORT[2] - np.hypot(c - PORT[0], r - PORT[1])
    deep = 1.1                                              # the round port on either side
    h = np.maximum(h, np.minimum(port - .35, np.abs(d) - side(np.full_like(c, PORT[0]), np.full_like(c, PORT[1])) + deep))
    return h + .03 * np.sin(c * 2.2 + 2 * np.sin(r * .7)) * np.sin(r * 1.9 + c * .5)


def on(shape, lift, sink=.4, base=hull):
    """A plate shaped by shape(c, r, d), lying on the hull."""
    return lambda c, r, d: np.max([base(c, r, d) - lift, -base(c, r, d) - sink, shape(c, r, d)], axis=0)


def paint_hull(p):
    """Pale and worn at the front, dark behind the port; darker below the seam."""
    c, r, d = crd(p)
    m = mottle(c, r, d, .7)
    edge = c + .35 * (r - 16) + .9 * np.sin(r * .8 + d * .3)
    pale = 1 - ease(edge, 72, 77.5)
    pale = np.maximum(pale, .3 * (1 - ease(r - TOP(c), .3, 2.0)) * (1 - ease(c, 80, 90)))
    pale = np.maximum(pale * (1 - .55 * ease(r, 21, 25)), 0)[:, None]
    col = np.array([40, 40, 39]) * (1 + .09 * m) * (1 - pale) + np.array([158, 158, 155]) * (1 + .05 * m) * pale
    under = ease(r - SEAM(c), .2, 1.2) * ease(c, 80, 84)
    rust = (under * (1 - ease(r - SEAM(c), 1.2, 2.6 + .6 * np.sin(c * 1.7))) * .5)[:, None]
    col = col * (1 - .3 * under[:, None]) * (1 - rust) + np.array([98, 66, 58]) * rust
    for x, y, s, _ in BURNS:
        for way in (-1, 1):
            q = np.hypot(c - x - (0 if way < 0 else 2.7), r - y - (0 if way < 0 else 1.1)) / s
            col = col * (1 - .6 * (way * d > 0) * (1 - ease(q + .13 * np.sin(c * 7 + r * 5), .2, 1.15)))[:, None]
    return np.clip(col, 0, 255).astype(np.uint8)


def horn(c, r, d):
    """The blade that stands on the hull's front and leans forward, hollow in front."""
    t = np.clip((7.4 - r) / 9.8, 0, 1)                     # 0 at the hull, 1 at the tip
    back = 69.4 - 10.8 * t ** .8
    front = 63.4 - 5.2 * t ** 1.4
    half = 3.1 * (1 - t) ** .8 + .25
    e = np.max([c - back, front - c, np.abs(d) - half, -2.6 - r, r - 9], axis=0) * .8
    hollow = np.min([back - 1.0 - .5 * (1 - t) - c, half - .6 - np.abs(d), 6.4 - r], axis=0)
    return np.maximum(e, hollow)


def paint_horn(p):
    c, r, d = crd(p)
    t = np.clip((7.4 - r) / 9.8, 0, 1)
    pale = ease(c - (69.4 - 10.8 * t ** .8), -1.5, -.7)[:, None]
    return np.clip((np.array([30, 30, 29]) * (1 - pale) + np.array([168, 168, 165]) * pale) * (1 + .05 * mottle(c, r, d)), 0, 255).astype(np.uint8)


def jaw(c, r, d):
    """The ribbed hose under the hull's end."""
    a = np.array([81.0, 25.9], F)
    way = np.array([18.4, -3.5], F)
    long = float(np.hypot(*way))
    way = way / long
    along = (c - a[0]) * way[0] + (r - a[1]) * way[1]
    off = (r - a[1]) * way[0] - (c - a[0]) * way[1]
    t = np.clip(along / long, 0, 1)
    size = 4.9 * np.sqrt(np.maximum(1 - (1.9 * t - .85) ** 2 * .82, .02))
    ribs = .42 * np.abs(np.cos(along * np.pi / 2.3)) ** 3 - .2
    out = np.sqrt(off ** 2 + (d / 1.35) ** 2) - size - ribs
    return np.maximum(out * .7, np.maximum(-along - .2, along - long - .2))


def paint_jaw(p):
    c, r, d = crd(p)
    crest = np.abs(np.cos(((c - 81.0) * .982 - (r - 25.9) * .187) * np.pi / 2.3))[:, None] ** 3
    return np.clip((np.array([20, 13, 13]) * (1 - crest) + np.array([50, 36, 34]) * crest) * (1 + .1 * mottle(c, r, d)), 0, 255).astype(np.uint8)


# ---- the rockets ----

ROCKETS = ((8.5, -2.6, 0.0), (15.0, 2.9, .9))     # r, d, how much further back


def rocket(r0, d0, back):
    nose = [(.2 + 9.6 * t, .35 + 4.05 * np.sin(t * np.pi / 2) ** 1.05) for t in np.linspace(0, 1, 16)]
    shell = [(c + back, w) for c, w in nose + [(10.1, 4.75), (12.0, 4.75), (12.6, 3.7), (14.8, 3.7), (15.3, 4.6), (16.6, 4.6), (17.1, 3.7), (19.1, 3.7), (19.7, 4.95), (23.4, 4.95),
                                               (23.8, 4.5), (26, 4.45), (44, 4.45), (45.2, 5.0), (54.6, 5.0), (54.9, 4.5), (56.6, 4.5)]]

    def paint(p):
        c, r, d = crd(p)
        a = c - back
        base = np.interp(a, [0, 3, 9.8, 10, 12.3, 19.4, 23.6, 24.4, 27, 30, 44.4, 45.4, 54.6], [150, 128, 116, 150, 150, 158, 158, 84, 92, 122, 122, 146, 146])[:, None] * np.array([1, 1, .985])
        soot = .12 * np.sin(c * .7 + 2 * np.sin(np.arctan2(r - r0, d - d0) * 2))[:, None] * (a > 24)[:, None]
        # wear: thin long scratches and a little rust, as the brown specks of the picture
        turn = np.arctan2(r - r0, d - d0)
        rust = (np.clip(np.sin(turn * 5 + c * .33) * np.sin(c * .41 + 2.1 * np.sin(turn * 3)) - .82, 0, 1) * 3.2 * (a > 24))[:, None]
        col = base * (1 + .05 * mottle(c, r, d) - soot) * (1 - rust) + np.array([104, 74, 58]) * rust
        return np.clip(col, 0, 255).astype(np.uint8)
    slot = block(47 + back, 52.6 + back, r0 - .5, r0 + .5, d0 - 9, d0 + 9, .3)
    tube = without(turned(shell, r0, d0), lambda c, r, d: np.maximum(slot(c, r, d), 4.55 - np.abs(d - d0)), .15)
    black = [Piece(S(turned([(x0 + back, w), (x1 + back, w)], r0, d0)), M((15, 15, 15), gloss=.3, kind=M.PLAIN), 1.6, .5) for x0, x1, w in ((12, 15.3, 4.2), (16.5, 19.6, 4.2))]
    return black + [Piece(S(tube), M((130, 130, 128), metal=.3, gloss=.45, kind=M.METAL).painted(paint), 1.25, .8)]


# ---- what holds them together ----

def vents(c, r, d):
    """The block between the rockets and the hull: a slotted housing with ribs."""
    out = body(line((55.4, 3.6), (58, 3.2), (64, 4.4)), line((55.4, 20.6), (64, 21.6)), line((55.4, 8.6), (64, 10.2)), 57.9, 64.2, 5)(c, r, d)
    slots = np.min([block(x - .55, x + .55, y, y + 1.8, -30, 30, .2)(c, r, d) for x in (59.6, 61.9) for y in (5.4, 11.4)], axis=0)
    ribs = np.min([block(x - .45, x + .45, 14.6, 18, -30, 30, .2)(c, r, d) for x in (59.2, 60.7, 62.2)], axis=0)
    inside = 7.4 - np.abs(d)                                # the slots are not cut right through
    return np.maximum(out, -np.maximum(np.minimum(slots, ribs), inside))


def paint_vents(p):
    c, r, d = crd(p)
    deep = ease(vents_out(c, r, d), -1.2, -.35)[:, None]
    return np.clip(np.array([112, 112, 110]) * (1 + .06 * mottle(c, r, d)) * (.12 + .88 * deep), 0, 255).astype(np.uint8)


vents_out = body(line((55.4, 3.6), (58, 3.2), (64, 4.4)), line((55.4, 20.6), (64, 21.6)), line((55.4, 8.6), (64, 10.2)), 57.9, 64.2, 5)
clamp = body(line((54, 3.2), (59, 3.2)), line((54, 20.4), (59, 20.4)), line((54, 8.7), (59, 8.7)), 54.9, 57.95, 5)
beam = body(line((25.5, 17.2), (30, 16.6), (44, 17.4), (52, 18.0), (64, 18.2)), line((25.5, 20.2), (30, 21.6), (44, 23.0), (52, 23.6), (60, 23.2), (66, 24)),
            line((25.5, 4.4), (32, 6.4), (50, 7.4), (62, 9.4), (66, 9.6)), 25.5, 66, 3, mid=line((25.5, 1.4), (50, .7), (62, 0), (66, 0)))
wedge = body(line((13, 17.2), (20, 17.6), (30, 18)), line((13, 19.0), (18, 20.6), (24, 22.4), (28, 24.4), (31, 25.4)), line((13, 1.6), (18, 3.2), (24, 4.6), (31, 5.4)), 13, 31, 2.6, mid=line((13, 2.6), (31, 1.2)))
WAVE = line((27, 24.6), (33, 26.0), (40, 26.2), (44, 26.8), (46.6, 27.9), (49.6, 27.2), (54, 24.9), (58, 24.4), (62, 24.9), (66, 26.6), (70, 29.6), (74, 31.0), (78, 30.2), (81, 28.0), (83, 26.6))
belly = body(line((27, 21), (40, 21.6), (52, 22), (62, 22), (70, 24.4), (83, 25)), WAVE, line((27, 4.8), (36, 5.6), (50, 6.4), (60, 7.4), (70, 8), (83, 6.6)), 27, 82.6, 3)


def pads(c, r, d):
    """The segmented rest where it lies on the shoulder."""
    slope = (WAVE(c + .3) - WAVE(c - .3)) / .6
    under = (r - WAVE(c)) / np.sqrt(1 + slope ** 2)
    gap = .28 - np.abs((c - 45) % 3.1 - 1.55)
    wide = line((44, 5.2), (50, 6.8), (58, 7.8), (63, 7.4), (68, 6.0))(c)
    out = np.max([np.abs(under - .1) - .75, np.abs(d) - wide, 45.2 - c, c - 67.6], axis=0)
    return np.maximum(out, np.minimum(gap, .4 - under)) * .8


# ---- the grip ----

neck = joined(rod([(33.0, 22, 0), (33.2, 27.0, 0), (34.0, 33.0, 0)], [4.6, 3.6, 2.9], .85), rod([(38.5, 23.5, 0), (36.4, 28.5, 0)], [2.6, 1.6], 1.1), k=2)
spur = rod([(36.4, 31.8, 0), (37.0, 34.4, 0)], [1.5, 1.0], 1.2)


def grip(c, r, d):
    """Leans forward at the bottom, with hollows for the fingers in front."""
    out = rod([(34.4, 33.4, 0), (32.6, 38.5, 0), (29.8, 45.6, 0)], [2.7, 2.75, 2.7], .82)(c, r, d)
    front = c - (34.4 - 4.6 * (r - 33.4) / 12.2) < 0
    out = out + front * .32 * np.cos((r - 33.6) * 2 * np.pi / 3.1)
    out = np.maximum(out, (r - 47.4) + .35 * (c - 30))
    return out * .85


def paint_grip(p):
    c, r, d = crd(p)
    middle = c - (34.4 - 4.6 * (r - 33.4) / 12.2)
    red = (1 - ease(middle, .5, 1.3))[:, None]
    fine = 1 + .14 * np.sin(r * 5.2 + c * 1.5)[:, None] * np.sin(d * 5 + r)[:, None]
    return np.clip((np.array([44, 9, 9]) * red + np.array([17, 16, 16]) * (1 - red)) * fine, 0, 255).astype(np.uint8)


trigger = rod([(31.6, 31.4, 0), (30.0, 32.6, 0), (29.5, 34.6, 0), (28.9, 35.4, 0)], [.7, .6, .55, .5], 1.6)

BLACK = M((20, 21, 21), gloss=.22, kind=M.LEATHER)
DARK = M((34, 35, 35), metal=.2, gloss=.3, kind=M.METAL)
STEEL = M((150, 150, 147), metal=.4, gloss=.45, kind=M.METAL)
GREY = M((104, 104, 101), metal=.2, gloss=.35, kind=M.METAL)
LAMP = [(66.4, 17.4)]          # the red light with its orange rim


def beams(p):
    c, r, d = crd(p)
    return np.clip(np.array([136, 136, 133]) * (1 + .07 * mottle(c, r, d)) * (1 - .55 * ease(r, 20.4, 23.4))[:, None], 0, 255).astype(np.uint8)


def pieces():
    out_at = lambda c, r: float(side(np.array([c], F), np.array([r], F))[0])
    port = out_at(PORT[0], PORT[1])
    ring = lambda c, r, d: np.hypot(np.hypot(c - PORT[0], r - PORT[1]) - PORT[2] + .1, hull(c, r, d) - .05) - .42
    dial = lambda c, r, d: np.max([np.hypot(c - PORT[0], r - PORT[1]) - 2.3, np.abs(np.abs(d) - port + 1.0) - .45,
                                   .28 - np.abs((c - PORT[0]) * .8 + (r - PORT[1]) * .6)], axis=0)
    stripe = lambda c: np.abs((c - 85.0) % 2.3 - 1.15) - .55
    tape = lambda c, r, d: np.max([np.abs(c - 88.6) - 4.2 + .1 * np.sin(r * 3), np.abs(r - 15.9 - .03 * (c - 88)) - 1.05, d], axis=0)
    seam = lambda c, r, d: np.maximum(np.abs(r - SEAM(c)) - .17, 81 - c)
    lip = lambda c, r, d: np.maximum(np.abs(r - SEAM(c) - .42) - .16, 82 - c)
    lamp = lambda c, r, d: np.sqrt((c - LAMP[0][0]) ** 2 + (r - LAMP[0][1]) ** 2 + (np.abs(d) - out_at(*LAMP[0])) ** 2)
    out = {
        "rocket1": rocket(*ROCKETS[0]), "rocket2": rocket(*ROCKETS[1]),
        "hull": [
            Piece(S(skin), M((60, 60, 58), metal=.1, gloss=.28, kind=M.METAL).painted(paint_hull), 1.9, .6),
            Piece(S(on(seam, .05)), M((9, 9, 9), gloss=.15, kind=M.PLAIN), 1.1, .5),
            Piece(S(on(lip, .14)), STEEL, 1.1, .5),
            Piece(S(ring), GREY, 1.3, .5),
            Piece(S(dial), DARK, 1.3, .5),
            Piece(S(on(tape, .07)), M((12, 12, 11), gloss=.35, kind=M.PLAIN), 1.1, .5),
            Piece(S(on(lambda c, r, d: np.maximum(tape(c, r, d) + .1, stripe(c + .6 * (r - 16))), .11)), M((250, 214, 34), gloss=.3, kind=M.PLAIN), 1.1, .5),
        ],
        "frame": [
            Piece(S(horn), M((150, 150, 147), metal=.2, gloss=.35, kind=M.METAL).painted(paint_horn), 1.3, .7),
            Piece(S(lambda c, r, d: lamp(c, r, d) - 1.15), M((176, 104, 60), metal=.4, gloss=.5, kind=M.METAL), 1, .5),
            Piece(S(lambda c, r, d: np.minimum(*[np.sqrt((c - LAMP[0][0]) ** 2 + (r - LAMP[0][1]) ** 2 + (w * d - out_at(*LAMP[0]) - .55) ** 2) for w in (-1, 1)]) - .85), M((190, 10, 24), gloss=.8, glow=.35, kind=M.PLAIN), 1, .5),
            Piece(S(vents), M((112, 112, 110), metal=.25, gloss=.35, kind=M.METAL).painted(paint_vents), 1.6, .55),
            Piece(S(clamp), M((14, 14, 14), gloss=.3, kind=M.PLAIN), 1.8, .5),
            Piece(S(lambda c, r, d: np.maximum(clamp(c, r, d) - .25, np.abs(c - 56.4) - .4)), GREY, 1.5, .5),
            Piece(S(beam), M((136, 136, 133), metal=.25, gloss=.38, kind=M.METAL).painted(beams), 2, .5),
        ],
        "under": [
            Piece(S(jaw), M((60, 40, 36), gloss=.22, kind=M.LEATHER).painted(paint_jaw), 1.7, .5),
            Piece(S(wedge), BLACK, 2, .5),
            Piece(S(joined(belly, neck, k=2.4)), BLACK, 2, .5),
            Piece(S(pads), M((32, 33, 33), gloss=.2, kind=M.LEATHER), 1.4, .5),
            Piece(S(spur), DARK, 1.5, .5),
            Piece(S(trigger), DARK, 1.2, .5),
            Piece(S(lambda c, r, d: np.sqrt((c - 32.6) ** 2 + (r - 27.4) ** 2 + ((np.abs(d) - 3.1) * 2) ** 2) - .8), GREY, 1.1, .5),
            Piece(S(grip), M((44, 9, 9), gloss=.3, kind=M.LEATHER).painted(paint_grip), 1.4, .5),
        ]}
    return out
