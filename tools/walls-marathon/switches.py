"""The switches and chip slots of all three games.

Each picture holds several panels (usually four, 64 pixels wide), and comes as a
pair: one with everything on, one with everything off or broken. Both are drawn
by the same function, so that only what the switch moves or lights differs."""
import numpy as np
from PIL import Image

from wall import *
from parts import logo, tri

MARATHON, MARATHON2, INFINITY = {}, {}, {}
GREEN, LIT_RED, LIT_YELLOW, LIT_WHITE = "04a80c", "c00806", "e0cc08", "e2e0d8"


def pair(into, coll, on, off, mat="paint", glows=False, **how):
    def keep(draw):
        for number, state in ((on, True), (off, False)):
            into.setdefault(coll, {})[number] = (lambda w, state=state: (setattr(w, "glows", glows and state), draw(w, state), weather(w)), mat, how)
        return draw
    return keep


# -- parts --
def before(w):
    """The upscaled picture that the switch had before this one, sharpened to
    full size. Its bricks, dents and wear are too good to lose."""
    if not hasattr(w, "crisp"):
        im = Image.open(w.before).convert("RGB").resize((N, N), Image.BICUBIC)
        p = np.asarray(im, np.float32) / 255
        q = p + 1.5 * (p - blur(p, .4))
        near = [np.roll(p, (a, b), (0, 1)) for a in (-k_, 0, k_) for b in (-k_, 0, k_)]
        w.crisp = np.clip(q, np.min(near, 0) * .9, np.max(near, 0) * 1.06)
    return w.crisp


k_ = max(1, round(.3 * S))


def old(w, d, relief=.9, bright=1.0, mat=None, a=1.0, light=0.0):
    """Shows the earlier picture here, with a relief of its own."""
    p = before(w)
    v = lum(p)
    w.paint(d, np.clip(p * bright, 0, 1), a, mat=mat, bare=.35, edge=False)
    w.ignore(d)
    w.h += relief * np.clip((v - blur(v, 1.6)) * 3.2, -1, 1) * inside(d, .3)
    if light:
        glow = step(.18, .45, p.max(2) - p.min(2)) * inside(d)
        w.light = np.maximum(w.light, light * glow)


def weather(w, k=.75):
    """The dents, cracks and scratches of the earlier picture on everything
    drawn anew, away from edges, which would show double."""
    v = lum(before(w)) + .03
    ratio = np.clip(v / blur(v, 2.4), .5, 1.6)
    away = k * step(.35, 1.5, w.edges) * (1 - w.light)
    w.mul *= 1 + (ratio - 1) * away
    w.h += .45 * (ratio - 1) * away


def lit(w, d, colour, on=True, dim=.3):
    """A raised pane of coloured glass with bevelled edges, in a thin rim. Off,
    it is the same pane, dark."""
    deep = max(-float(d.min()), .3)
    wide = min(1.5, .32 * deep)
    gy, gx = np.gradient(d)
    size = np.maximum(np.hypot(gx, gy), 1e-4)
    lean = -(.45 * gx + .9 * gy) / size             # 1 where an edge faces the light above
    slope = inside(d) * step(-wide * 1.15, -wide * .75, d)
    w.up(grow(d, .5), .5, .5, area=False).up(d, min(1.3, deep * .6), wide, area=False)
    flaws = 1 + .05 * noise(w.n(75), 2, 40) + .04 * noise(w.n(76), 20, 200, .6)
    shade = (1 - .1 * slope + slope * np.where(lean > 0, .5, .55) * lean) * flaws
    c = rgb(colour) * (1 if on else max(dim, .09 if colour == LIT_WHITE else .2))
    w.paint(d, np.clip(c * shade[..., None] + (.07 if on else .035) * (slope * np.clip(lean, 0, 1))[..., None], 0, 1), mat="glass", bare=0 if on else .3)
    if on:
        w.light = np.maximum(w.light, .7 * inside(d))
        if w.glows:
            y, x = np.unravel_index(np.argmin(d), d.shape)
            a, b = X[y, x] // 64 * 64, Y[y, x] // 64 * 64       # its quarter of the picture
            white = np.ptp(rgb(colour)) < .1
            glow(w, inside(d), "fff6dc" if white else {GREEN: "14c02a", LIT_YELLOW: "e8b808"}.get(colour, "e0180c"),
                 box(a + .5, b + .5, a + 63.5, b + 63.5), float(np.clip(1.1 * deep, 1.4, 3.6)), .7 if white else .9)


def glow(w, mask, colour, panel, reach=3.2, k=1.0):
    """Light that the game adds to the picture: it shows in the
    dark too, and spills softly onto what is round it. mask: what gives light;
    panel: the spill stays on this. make.py makes the glow picture of it."""
    spill = .35 * blur(mask, reach * .35) + .65 * blur(mask, reach)
    light = k * np.clip(.1 * mask + spill * (1 - .75 * mask), 0, 1) * step(0, -reach * .6, panel)
    w.halos[colour] = np.maximum(w.halos.get(colour, 0), light)


def part(w, d, h=1.2, bevel=1, colour=None, mat="paint", wear=0):
    """A piece of its own, raised or sunk."""
    w.up(d, h, bevel)
    if colour:
        w.paint(d, colour, mat=mat, wear=wear)
    elif mat != "paint":
        w.made_of(mat, d)


def well(w, d, depth=2.5, colour="0b0b0c", bevel=.9):
    w.up(d, -depth, bevel).paint(grow(d, -.25), colour, mat="cast", bare=.3)


def recess(w, d, floor, depth=2.4, rails=None, bright=1.5):
    """An opening to look into: the earlier picture's inside on a coloured
    floor, in the shadow of its upper left edges, never plain black. rails: x
    of the rails that something slides on."""
    w.up(d, -depth, .7)
    p = np.maximum(before(w) * bright, rgb(floor) * (.85 + .1 * noise(w.n(77), 6, 120, .7))[..., None])
    down, side = Y - Y[d < 0].min(), X - X[d < 0].min()
    shade = (1 - .62 * np.exp(-np.maximum(down, 0) / 2.2)) * (1 - .4 * np.exp(-np.maximum(side, 0) / 1.1))
    w.paint(grow(d, -.15), np.clip(p * shade[..., None], 0, 1), mat="cast", bare=.25)
    w.ignore(d)
    for x in rails or ():
        rail = both(box(x - .45, 0, x + .45, 128, .1), grow(d, -.3))
        w.h += 1.1 * np.clip(-rail / .4, 0, 1)
        w.paint(rail, np.clip(rgb(floor) * 2.6 * shade[..., None], 0, 1), mat="steel", bare=.5, edge=False)


def notch(w, x, y, a, to):
    """A cut in a dial, deepest at its round inner end, that runs out to the
    rim. a: where it starts, to: where it points, in degrees round the dial."""
    a, to = np.radians(a), np.radians(to)
    x0, y0, x1, y1 = x + 6.6 * np.cos(a), y + 6.6 * np.sin(a), x + 11.7 * np.cos(to), y + 11.7 * np.sin(to)
    along = np.clip(((X - x0) * (x1 - x0) + (Y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
    d = np.hypot(X - x0 - along * (x1 - x0), Y - y0 - along * (y1 - y0)) - (2.1 + .5 * along)
    d = both(d, disc(x, y, 11.9))
    gy, gx = np.gradient(d)
    lit_side = (.55 * gx + .83 * gy) / np.maximum(np.hypot(gx, gy), 1e-4)      # the far wall faces the light
    w.h -= (3 - 2.1 * along) * np.sin(np.clip(-d / 1.1, 0, 1) * np.pi / 2)
    w.edge(d)
    dark = rgb("060707") * (1 - along[..., None] ** 1.5) + rgb("2a3234") * along[..., None] ** 1.5
    w.paint(d, dark, mat="steel", bare=.2)
    bevel = step(.95, .45, abs(d - .35))
    w.paint(both(d - .9, disc(x, y, 11.9)), np.clip(rgb("8f9294") * (.62 + .62 * lit_side)[..., None], 0, 1), a=bevel * inside(-d, .1), bare=.3, edge=False)


def tube(w, points, wide, colour, mat="gloss", h=None, smooth=True, straight=False):
    """A round pipe or cable."""
    d = smooth_path(points, wide) if smooth and len(points) > 2 else path(points, wide)
    r = wide / 2
    k = np.sqrt(np.clip(1 - np.clip(1 + d / r, 0, 1) ** 2, 0, 1))
    w.h = np.where(d < 0, np.maximum(w.h, 0) * .5 + (wide * .45 if h is None else h) * (.3 + k), w.h - .5 * step(1.4, 0, d))
    w.paint(d, rgb(colour) * (.45 + .65 * k)[..., None], mat=mat, bare=.45)


def ball(w, x, y, r, colour, spot=None, ry=None, mat="gloss"):
    w.up(grow(disc(x, y, r, ry), 1), -.8, 1, area=False)
    w.dome(x, y, r, r * .55, colour, mat=mat, ry=ry)
    if spot:
        sx, sy, c = spot
        k = np.exp(-((X - sx) ** 2 + (Y - sy) ** 2) / (r * .42) ** 2) * inside(disc(x, y, r, ry))
        w.ink += (rgb(c) * .8) * k[..., None]


def text(w, d, colour, seed, line=3.2, wide=1.5, wear=.1, glow=False):
    """Small print: rows of marks with gaps, as on Bungie's labels."""
    rng = np.random.default_rng(w.n(200 + seed))
    table = (rng.random((64, 96)) > .3)
    j = np.clip(np.floor(Y / line).astype(int), 0, 63)
    i = np.clip(np.floor(X / wide).astype(int), 0, 95)
    u, v = X / wide % 1, Y / line % 1
    mark = np.maximum(np.maximum(.1 - u, u - .82) * wide, np.maximum(.2 - v, v - .8) * line)
    half = np.where(table[j, (i + 31) % 96], 0, np.where(v < .5, .6, 0))
    mark = np.where(table[j, i], np.maximum(mark, half - .3 * (half > 0)), 1)
    mark = both(mark, d)
    w.paint(mark, colour, mat="glass" if glow else None, wear=0 if glow else wear, bare=0 if glow else None, edge=False)
    w.ignore(d)
    if glow:
        w.light = np.maximum(w.light, inside(mark))


def arrow(w, x, y, r, colour, right, on=True, dim=.3):
    k = 1 if right else -1
    d = poly((x - k * r, y - r), (x - k * r, y + r), (x + k * r, y))
    lit(w, d, colour, on, dim)


def dial(w, x, y, r, colour="6d6c6a", mat="steel"):
    w.up(disc(x, y, r), 2.2, 1.8).up(disc(x, y, r * .82), -.7, .8, area=False)
    if colour:
        w.paint(disc(x, y, r), colour, mat=mat)


def house(w, x0, y0, x1, y1, h=2.2, bevel=3):
    w.up(box(x0, y0, x1, y1, 1), h, bevel)


# -- Marathon: the ship's switches --
@pair(MARATHON, 8, 1, 2, "steel", glows=True, tone=2, drip=.5, wear=.8)
def ship_switches(w, on):
    # A window, a door and a slider.
    house(w, .6, .6, 62.6, 62.6)
    part(w, box(4.5, 5, 57, 36.5, .8), 1.2, 1.4)
    part(w, box(8.5, 7, 24, 33, .6), .8, .8, "77777a", "steel")
    lit(w, box(10, 8.3, 22.6, 31.6, .5), GREEN, on, .24)
    part(w, box(26.5, 9.5, 53, 34, .8), 1, .9)
    part(w, box(28, 11.2, 51.6, 31, .6), -1, .8)
    old(w, box(28.4, 11.6, 51.2, 30.6, .5), 1.3)        # the dented plate with its red cross and label
    part(w, box(4.5, 39, 57, 60, .8), 1.2, 1.6)
    well(w, box(10, 43.5, 53, 54.5, .5), 2)
    x0, x1 = (11.5, 21) if on else (12, 43.5)
    for x in np.arange(x0, x1 - 1, 2.5):
        part(w, box(x, 44.5, x + 1.5, 53.5, .3), 1.4, .6, "b9b9b7", "steel")
    if on:
        lit(w, box(31, 45, 50.5, 53, .3), LIT_RED)
    k = 21 if on else 43.5
    part(w, box(k, 44, k + 8, 54, .6), 3, 1.2, "a5a5a3", "steel")
    # A dial with a striped rim.
    house(w, 66, 1.5, 126.5, 62.6)
    w.up(path([(66, 24.5), (77, 24.5), (82, 14.5), (91, 11)], 1.6), 1.1, .8, area=False)
    cx, cy = 96.5, 31
    w.up(disc(cx, cy, 16.6), 1, 1)
    a = np.arctan2(Y - cy, X - cx)
    stripe = step(-.06, .06, np.sin(a * 16))[..., None]
    w.paint(ring(cx, cy, 15.2, 2.4), rgb("8f1410") * stripe + rgb("dcdad2") * (1 - stripe), mat="gloss")
    w.up(disc(cx, cy, 13.9), -2.4, 1.4, area=False).paint(disc(cx, cy, 13.9), "101011", mat="cast", bare=.4)
    dial(w, cx, cy, 8.6, "9b9b9b")
    grip = box(cx - 8, cy - 2.2, cx + 8, cy + 2.2, 1) if on else box(cx - 2.2, cy - 8, cx + 2.2, cy + 8, 1)
    part(w, grip, 3, 1.4, "b8b8b6", "steel")
    lit(w, disc(*((cx - 11.1, cy) if on else (cx, cy - 11.1)), 1.7), LIT_RED)
    arrow(w, 75.5, 31, 1.8, "c81c14", True)
    w.up(disc(96, 10.3, 3.2), 1, .8)
    lit(w, disc(96, 10.3, 2.2), GREEN if on else LIT_RED)
    part(w, box(114, 17, 124, 45, .6), 1.2, .8, "cfcdc8", "gloss")
    well(w, box(116.3, 19.3, 121.7, 43, .4), 1.2)
    lit(w, box(117, 20 if on else 39.5, 121, 42.3, .3), GREEN)
    part(w, box(70, 51, 123.5, 61, .6), -1, .8)
    for a, b in ((71.5, 92), (97, 107.5), (112, 122)):
        part(w, box(a, 52.5, b, 59.5, .6), 1.4, 1)
    # A lever.
    house(w, .8, 65.5, 62.6, 126.5)
    part(w, box(3.5, 72, 16.5, 79.5, .4), 1, .8)
    lit(w, box(5, 73.5, 15, 78, .3), LIT_RED, not on, .4)
    part(w, box(4, 81, 16, 104.5, .4), 1, .8)
    lit(w, box(6.5, 83, 13.5, 102.5, .4), GREEN, on, .2)
    part(w, box(17.5, 71, 46, 125, .8), 1.8, 1.3, "b4b3b0", "steel")
    part(w, box(20.5, 75, 42.5, 108.5, .6), -3.6, 1.2)
    well(w, box(30.4, 79, 32.8, 104, .8), 1.4)
    y = 84 if on else 101
    part(w, box(29, min(y, 92), 34.2, max(y, 92), .8), 1.4, 1, "8e8e8c", "steel")
    part(w, box(20.9, y - 2.3, 42.1, y + 2.3, 1.2), 4.6, 1.9, "c2c1be", "steel")
    for x in (20.9, 38.6):
        w.paint(both(box(x, y - 2.3, x + 3.5, y + 2.3), box(20.9, y - 2.3, 42.1, y + 2.3, 1.2)), "a61812", mat="gloss", wear=.1)
    old(w, box(22.5, 111, 41, 120, .3), 0, mat="glass", light=.9)
    w.seam(box(47.5, 73, 58, 106.5, .4), 1.1, .7)
    w.dents((9, 117), (8.5, 122, .9), (52, 111, 1.4), (51, 117), (51, 91, .9), (54, 99, .9), depth=.7)
    # A trackball.
    house(w, 66, 65.5, 126.5, 126.5)
    part(w, box(69, 70, 122, 111.5, .8), 1, 1.3)
    for a, b in ((72.3, 76), (77, 79.8), (81, 83.5), (85, 86.5), (88, 90.5), (92, 94.5), (96, 97.5), (98.5, 111)):
        lit(w, box(72, a, 75, b, .2), "b3161a")
    part(w, box(79.5, 73, 112.5, 81.5, .5), -.8, .7)
    lit(w, box(81, 74.5, 111, 80, .4), GREEN, on, .2)
    w.hole(disc(116.3, 77.3, 2.4), 2.5)
    w.up(disc(95.5, 97, 12.6), -1.4, 1.6, area=False)
    ball(w, 95.5, 97, 11, "7a0d0c", (99.5, 102, "ff3a2a") if on else (91.5, 92, "ff3a2a"))
    w.vent(110, 84.5, 119.5, 101.5, 6)
    w.dome(114.3, 104.8, 1.9, 1.3, "b9b8b4")
    for a, b in ((69.5, 86), (90, 98), (112, 122)):
        part(w, box(a, 114, b, 125.3, .6), 1.4, .9, "bdbcb8", "steel")
        if a != 90:
            part(w, box(a + 2, 116, b - 2, 123.5, .6), .8, 1.2, "7e7e7d", "steel")
    well(w, box(92.8, 116, 95.4, 123.5, .4), 2)
    for x in (106.2, 108.6):
        part(w, box(x, 114, x + 1.3, 125.3, .3), 1.4, .5, "d5d4d0", "steel")


@pair(MARATHON, 8, 5, 6, "cast", glows=True, tone=2, keep=.6, drip=.4)
def ship_chip_slots(w, on):
    for x in (0, 64):
        for y in (0, 64):
            house(w, x + 1.5, y + 1.5, x + 62.6, y + 62.6, 2, 2.4)
    metal = "84847f"
    # A dial and a gauge.
    well(w, box(8.5, 7, 55, 39, .8), 1.8, "1c1c1d")
    part(w, box(10, 8.5, 53.5, 37.5, .8), 1.6, 1, metal, "steel")
    dial(w, 24, 22.5, 9.6, "a3a29e")
    w.up(disc(24, 22.5, 6.3), -1.8, 1, area=False).paint(disc(24, 22.5, 6.3), "0e0e0f", mat="cast")
    tip = (20, 25.2) if on else (21.6, 18.2)
    part(w, path([(24, 22.5), tip], 2), 1.8, .8, "d8d7d2", "steel")
    lit(w, disc(24.6, 22.5, 1.1), LIT_YELLOW if on else LIT_RED)
    part(w, box(33.8, 12, 38.8, 18.5, .4), -.8, .6, "3b3b3c")
    lit(w, disc(35.8, 31.5, 1.7), GREEN if on else LIT_RED)
    part(w, box(42, 10, 51.8, 36.5, .5), .9, .8, "92918d", "steel")
    well(w, box(43.8, 12.8, 49.6, 21.6, .3), 1)
    lit(w, box(44.3, 14.8 if on else 20, 49.1, 21.2, .2), GREEN)
    w.vent(44, 24, 49.6, 35.5, 5)
    # A slot with a slide, and its lamps.
    well(w, box(71, 7, 119.5, 40, .8), 1.8, "1c1c1d")
    part(w, box(73.5, 9, 117.5, 38, .8), 1.6, 1, metal, "steel")
    part(w, box(76.5, 11, 99, 23, .5), .7, .7)
    old(w, box(78.5, 12.8, 97, 21.5, .3), 0, mat="glass", light=.9)
    w.hole(disc(104, 17.5, 2.5), 2.2)
    part(w, box(108.3, 13.5, 112.3, 21.3, .4), -.7, .6)
    part(w, box(86.3, 26, 105.2, 35.5, .6), 1, .9, "a3a29e", "steel")
    lit(w, box(88.3, 27.8, 103.2, 33.6, .5), GREEN if on else LIT_RED)
    arrow(w, 82, 30.7, 2, LIT_RED, True)
    arrow(w, 109.5, 30.7, 2, LIT_RED, False)
    part(w, box(72.5, 46, 118, 56.5, .6), 1.4, 1, "b5b4af", "steel")
    w.vent(74.5, 47.8, 86.3, 54.7, 5, across=False)
    part(w, box(88.7, 48, 116.3, 54.6, .4), -1.2, .7, "77766f", "steel")
    x = 104.2 if on else 90
    part(w, box(x, 48.9, x + 11, 53.7, .5), 1.9, .9, "c9c8c3", "steel")
    # Screens.
    for d in ((8, 46, 54.5, 56.5), (9.5, 71.5, 54.5, 104.5), (7.8, 109.3, 54.5, 119.8), (72.5, 71.5, 118.3, 104.5), (72.5, 109.3, 118.3, 119.8)):
        part(w, box(d[0] - 1.8, d[1] - 1.8, d[2] + 1.8, d[3] + 1.8, .8), 1.1, .9, "6d6d6b", "steel")
        old(w, box(*d, .5), 0, mat="glass", light=.9)
    if on:
        w.paint(box(16, 75, 48, 91), "060908", mat="glass", bare=0)
        w.write("U.E.S.C. MARATHON", 17.5, 76, 46.5, 79.8, GREEN, wear=0)
        logo(w, 31, 85.8, 4.6, GREEN)


# -- Marathon: the Pfhor's switches --
@pair(MARATHON, 24, 5, 0, "hide", tone=2, keep=.8, drip=.5)
def alien_switches(w, on):
    for x in (0, 64):
        house(w, x + 4, 5, x + 60, 61, 2, 5)
        for line in ([(6, 7), (18, 17.5)], [(5, 31), (18, 19)], [(5, 34), (16, 34)], [(30, 5), (30, 15)], [(39, 5), (39, 17)], [(47, 31), (59, 31)], [(19.5, 43), (19.5, 60)], [(30.5, 47), (30.5, 60)]):
            d = path([(x + a, b) for a, b in line], 1.5)
            if on:
                w.up(d, .9, .6, area=False).paint(d, "d98a1c", mat="glass", bare=0)
                w.light = np.maximum(w.light, .8 * inside(d))
                glow(w, inside(d), "e87c10", box(x + 1, 1, x + 63, 63, 1), 2.6, 1.1)
            else:
                w.up(d, -.9, .6, area=False).paint(d, "2b2b2b", .6)
        c = x + 31.5
        w.up(disc(c, 31, 17), -1.4, 2.5, area=False)
        w.dome(c, 31, 14.6, 5, "8a8986", mat="steel")
        w.paint(ring(c, 31, 12.4, 1.1), "e01a14", mat="glass", bare=0)
        # Bungie's dial turns by a quarter. Each notch runs out toward a line.
        for a, to in ((-48, -57), (1, 0), (48, 52), (210, 222)) if on else ((-138, -133), (-89, -90), (-42, -55), (120, 132)):
            notch(w, c, 31, a, to)
        if not on:
            w.dents((x + 43, 51.5, 1.8), (x + 50, 51.5, 1.8), depth=1.2)
    # Three pods over a stepped eye.
    house(w, 1, 65, 62.5, 127)
    w.seam(path([(0, 78.5), (64, 78.5)], .1), 1.1, .8)
    for x in (12.5, 31, 49):
        w.up(grow(disc(x, 75.5, 5, 10.5), 1.6), -1.1, 1.6, area=False)
        w.lens(x, 75.5, 5, "111112", None, ry=10.5, glint=.9)
    part(w, box(7, 91.5, 55, 126, .8), 1.4, 1.6)
    for k in range(3):
        part(w, box(11.5 + 3.5 * k, 95 + 2.6 * k, 50.5 - 3.5 * k, 122.5 - 3.4 * k, .6), -1.5 if on else 1.5, 1.4)
    part(w, box(21.5, 103, 40.5, 113, .8), -1, .8, "151816", "cast")
    w.lens(31, 108, 8.6, "0b0b0c", None, ry=3.7, glint=.2 if on else .9)
    if on:
        k = np.exp(-((X - 31) / 4.2) ** 2 - ((Y - 108) / 2.2) ** 2)
        w.ink += rgb("ff2a1a") * k[..., None]
        w.light = np.maximum(w.light, k)
        glow(w, k, "e0180c", box(21.5, 103, 40.5, 113), 2.6, .9)
    # A great eye that opens.
    house(w, 65, 65, 126.5, 127)
    for line in ([(71.5, 64), (71.5, 128)], [(64, 101), (78, 101)], [(115, 101), (128, 101)], [(95.5, 64), (95.5, 69)], [(95.5, 119), (95.5, 128)]):
        w.seam(path(line, .1), 1.2, .8)
    part(w, box(74, 68.5, 117.5, 82, .8), 1, 1)
    part(w, box(76.5, 71, 115, 79, .8), -2, 1.2)
    part(w, box(79.5, 74.3, 112, 76.3, .5), -1.2, .6, "120b06")
    w.up(ring(96, 101, 18, 3.4), 1.7, 1.6, area=False)
    if on:
        w.lens(96, 101, 16.3, "0a0607", None, glint=.35)
        k = sum(np.exp(-((X - a) ** 2 + (Y - b) ** 2) / 7.5) for a, b in ((92.4, 97.5), (99.8, 98), (95.8, 104.8)))
        w.ink += rgb("ff2016") * np.clip(k, 0, 1.1)[..., None]
        w.light = np.maximum(w.light, np.clip(k, 0, 1))
        glow(w, np.clip(k, 0, 1), "e0180c", disc(96, 101, 15.5), 3, .9)
    else:
        w.dome(96, 101, 16.3, 7, "a46f35", mat="hide")
        w.seam(both(path([(79, 101), (113, 101)], .1), disc(96, 101, 16.3)), 1.6, .8)
        w.paint(both(box(79, 100.5, 113, 101.5), disc(96, 101, 16)), "1c1108", .8)


# -- Marathon: the Pfhor's save terminal --
def alien_save_terminal(w):
    """A black dome lit from inside, in a shell with red beads and two pods."""
    cx, cy, r = 65.4, 52.7, 40.4
    for line in ([(107, 7.2), (8, 7.2), (8, 47)], [(107, 7.2), (128, 28.7)], [(0, 42), (21, 62), (21, 83)], [(13.4, 56), (13.4, 78.4), (0, 78.4)],
                 [(118.6, 21), (118.6, 57.5), (115.6, 61)], [(118.6, 41.6), (128, 41.6)], [(115.6, 87), (115.6, 128)], [(122, 78.4), (128, 78.4)],
                 [(62.5, 95), (62.5, 98.4), (115.5, 98.4)], [(71.3, 98.4), (71.3, 107.5), (45, 115.8)], [(28, 116.4), (115.5, 116.4)],
                 [(20.5, 119), (20.5, 128)], [(0, 123.6), (20.5, 123.6)], [(115.6, 98.6), (123.3, 123.6), (128, 123.6)],
                 [(64.5, 116.4), (64.5, 128)], [(64.5, 0), (64.5, 11)]):
        # A raised rib, worn pale, with its shadow in the shell below it.
        w.seam(path([(a + .7, b + .8) for a, b in line], .1), .9, 1)
        d = path(line, 1.1)
        w.up(d, 1.1, .5, area=False).paint(d, "d8a767", .9, bare=.35)
    # Beads in sockets, and the pods.
    for x, y, a in ((19.9, 18.1, 5.3), (103.5, 14.6, 3.1), (119.8, 7.6, 3.1), (41.5, 104.4, 3.2), (82.9, 105.9, 3.1), (94.9, 105.9, 3.1), (106, 106.2, 3.1)):
        well_ = disc(x, y, a * (1.6 if a > 5 else 1.35))
        w.up(well_, -1.6, 1.2).paint(well_, "1d1006", .7, mat="cast")
        ball(w, x, y, a, "6c0806", (x - a * .3, y - a * .3, "9c100c"))
        w.light = np.maximum(w.light, .25 * inside(disc(x, y, a)))
    for x, y, a, b in ((20.7, 101.5, 9.6, 18), (115.6, 74, 6, 13.2)):
        w.up(grow(disc(x, y, a, b), 1.6), 1.2, 1.4, area=False)
        w.lens(x, y, a, "0b0907", None, ry=b, glint=.1)
        k = np.exp(-(((X - x) / a + .35) ** 2 / .12 + ((Y - y) / b + .62) ** 2 / .07)) * inside(disc(x, y, a, b))
        w.ink += (rgb("8a5c30") * .8) * k[..., None]
    # The dome in its worn lip.
    w.up(disc(cx, cy, r + 2.6), 2.2, 2).paint(ring(cx, cy, r + 1, 2), "a87840", .8, mat="hide", bare=.5)
    glass = disc(cx, cy, r) + .15 * noise(w.n(60), 4, 60, 1.3)     # chipped, not turned on a lathe
    u, v = (X - cx) / r, (Y - cy) / r
    k = np.sqrt(np.clip(1 - u * u - v * v, 0, 1))
    w.h = np.where(glass < 0, w.h - 1.5 + 9 * k, w.h)
    w.edge(glass)
    room = .62 * np.exp(-((u + .56) ** 2 + (v + .52) ** 2) / .075) + .6 * step(.5, 1.0, 1 - k) * step(-.1, .9, (u + v) / 1.4)
    w.paint(glass, rgb("060706") + rgb("a8723c") * (room * (1 + .06 * noise(w.n(61), 3, 40)))[..., None], mat="glass", bare=.3)
    # What it shows: Bungie's own strokes, as if painted by hand. Alex likes them
    # uneven ("this feels more like a drawing and i like that", 2027-01-02), so
    # nothing here is a ruled line or a true circle: the outline, the thickness
    # and the light and dark along a stroke are the earlier picture's.
    p = np.asarray(Image.open(w.before).convert("RGB").resize((N, N), Image.BICUBIC), np.float32) / 255
    p = np.clip(p + .8 * (p - blur(p, .5)), 0, 1)
    shown = inside(grow(glass, -.9), .5)
    rough = .012 * noise(w.n(62), 30, 260, .6)     # a dry brush's edge
    bristles = 1 + .1 * noise(w.n(63), 12, 220, .7) + .05 * noise(w.n(64), 60, 400, .3)
    for strength, tint, low, high, usual in (
            (p[..., 1] - 1.05 * p[..., 0], "087a3a", .1, .145, .36),
            (p[..., 0] - 1.75 * np.maximum(p[..., 1], p[..., 2]), "d80c08", .2, .32, .9)):
        full = np.maximum(strength, 0)
        m = step(low, high, full + rough * (full > low * .5)) * shown
        # Light and dark along the stroke, a little stronger than it was.
        local = blur(full * m, .4) / np.maximum(blur(m, .4), .02)
        shade = np.clip(np.maximum(local / usual, 0) ** 1.25, .3, 1.6) * np.clip(bristles, .7, 1.3)
        c = np.clip((.45 * rgb(tint) * shade[..., None] + .5 * p * np.clip(bristles, .7, 1.3)[..., None]), 0, 1)
        bloom = np.clip(blur(m, 1.3), 0, 1) * shown
        w.ink = w.ink + rgb(tint) * .1 * bloom[..., None]
        w.ink = w.ink * (1 - m[..., None]) + c * m[..., None]
        w.light = np.maximum(w.light, m)
        w.glow = w.glow * (1 - m[..., None]) + c * m[..., None] + rgb(tint) * (.08 * bloom * (1 - m))[..., None]
    # The red that shows through between the rings.
    hint = blur(np.clip(p[..., 0] - .9 * p[..., 1] - .02, 0, .2), .3) * inside(disc(61.5, 25.7, 8.6), .8) * (1 - w.light) * 1.6
    w.ink += hint[..., None] * rgb("ff2a20")
    w.glow = w.glow + hint[..., None] * rgb("ff2a20") * .8


MARATHON[24][3] = (lambda w: (alien_save_terminal(w), weather(w)), "hide", dict(tone=2, keep=.9, drip=.5))


# -- shared by Marathon 2 and Infinity --
def chip(w, on, x0, y0, x1, y1):
    """The uplink chip in its socket, or the empty socket."""
    well(w, box(x0 - 1, y0 - 1, x1 + 1, y1 + 1, .6), 1.6, "18181a")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if on:
        part(w, box(x0, y0, x1, y1, .8), 3, 1.1, "4f537c", "steel")
        part(w, box(x0 + 1.5, y0 + 4.5, x1 - 1.5, y0 + 9, .4), -1.3, .7, "17181f")
        for i in range(8):
            part(w, box(x0 + 5 + 2.6 * i, y0 + 5, x0 + 6.3 + 2.6 * i, y0 + 8.6, .2), 1.3, .4, "a3a7cf", "steel")
        part(w, box(x0 + 2, y0 + 17, x0 + 11, y1 - 2, .5), .7, .8)
        part(w, box(x0 + 12, y0 + 17, x1 - 2, y1 - 2, .5), 1, .9, "7f84b6", "steel")
        part(w, disc(cx + 1.2, cy - .2, 4.4), 1.2, .9, "8a8fbd", "steel")
        w.hole(disc(cx + 1.2, cy - .2, 2.3), 2)
    else:
        part(w, box(x0, y0, x1, y1, .8), .8, .9, "6b6b69", "cast")
        for x, y in ((x0 + 7, y0 + 8.5), (x0 + 7.5, y1 - 7), (x1 - 8, y1 - 7)):
            w.up(disc(x, y, 3.6), .9, .8, area=False).hole(disc(x, y, 2.5), 2.6)
        w.hole(path([(x1 - 13, y0 + 11), (x1 - 7, y0 + 7)], 2.8), 2.6)


def pins(w, xs, ys, inner, outer, pads):
    gold = "c5a51f"
    (x0, y0, x1, y1), (a0, b0, a1, b1) = inner, outer
    for x in xs:
        for p, q in ((b0, y0), (y1, b1)):
            tube(w, [(x, p), (x, q)], 1.8, gold, "steel", .9)
    for y in ys:
        for p, q in ((a0, x0), (x1, a1)):
            tube(w, [(p, y), (q, y)], 1.8, gold, "steel", .9)
    if pads:
        for x, y in [(x, b) for x in xs for b in (b0, b1)] + [(a, y) for y in ys for a in (a0, a1)]:
            part(w, disc(x, y, 2.3), 1, .7, "b9b8b5", "steel")
            w.hole(disc(x, y, 1.1), 1.5)


def wires(w, whole):
    """A bay of cables and meters in the lower half; shot up, it is scrap."""
    w.glows = False         # its small lamps are not a switch's
    bay = row(64, 128)
    w.area(bay)
    above = {k: getattr(w, k).copy() for k in ("h", "ink", "a", "mul", "fine", "r", "bare", "light", "edges")}
    w.paint(bay, "141415", mat="cast", edge=False)
    w.h -= 2 * inside(bay, .4)
    old(w, bay, 1.8, 1.15, mat="cast")                  # the looms behind
    red, olive, steel = ("9c1712", "7d7a14", "b9b9b6") if whole else ("521310", "4d4a12", "77777a")
    for line in ([(0, 75), (28, 75)], [(45, 64), (45, 94), (128, 94)], [(63, 64), (63, 74)], [(63, 102), (63, 113), (47, 113)], [(92, 64), (92, 75), (128, 75)],
                 [(113, 64), (113, 75)], [(79, 95), (79, 128)], [(105, 95), (105, 124), (114, 124)], [(36, 118), (36, 128)]):
        tube(w, line, 2.6, olive, "gloss", 1, smooth=False)
    for line in ([(0, 103.5), (78, 103.5)], [(37, 78), (37, 103.5)], [(32, 78), (41, 78)], [(37, 86), (52, 86)], [(50, 104), (50, 118.5), (84, 118.5)], [(98, 113), (128, 113)],
                 [(118, 103.5), (128, 103.5)], [(91.5, 88), (91.5, 102)], [(22, 118), (26, 113), (34, 113)], [(7, 110), (7, 121)]):
        tube(w, line, 3.4, red, "gloss", 1.5, smooth=False)
    for x, c in ((8, red), (17, "8a9a14"), (27, "1e3f74")):
        top = 68 if whole or x == 17 else 80
        tube(w, [(x, top), (x, 88)], 3.4, steel, "steel", 1.8)
        for y in np.arange(top + 2, 88, 2.4):
            w.seam(path([(x - 1.7, y), (x + 1.7, y)], .1), .5, .5)
        tube(w, [(x, 88), (x + (9 - x) * .12, 97)], 2.6, c, "gloss", 1.2)
    loose = [[(32, 100), (33, 117)], [(42, 97), (38, 117)], [(47, 109), (43, 117)], [(61, 103), (62, 116), (67, 122)], [(67, 103), (72, 110), (75, 112)], [(105, 66), (103, 74), (97, 80)],
             [(121, 66), (122, 74), (117, 78)], [(98, 92), (103, 101), (101, 108)], [(112, 95), (114, 106), (105, 116)], [(122, 92), (123, 103), (118, 110)], [(86, 112), (80, 116), (76, 122)]]
    if not whole:
        loose = [[(28, 66), (26, 72), (31, 77)], [(58, 100), (54, 110), (62, 112)], [(80, 116), (86, 112), (92, 118)], [(97, 66), (95, 76), (92, 79)], [(103, 72), (106, 84), (103, 88)],
                 [(118, 68), (122, 78), (128, 82)], [(88, 98), (98, 94), (106, 103)], [(127, 92), (120, 98), (123, 106)], [(108, 112), (116, 118), (124, 116)], [(56, 122), (62, 117), (70, 123)]]
    for line in loose:
        tube(w, line, 1.5, "aeaeb0" if whole else "85858c", "steel", 1.2)
    for line in ([(36, 69), (50, 68), (55, 73)], [(69, 73), (72, 69), (78, 69)]) if whole else ([(36, 68), (44, 74), (45, 84)], [(70, 70), (72, 76), (71, 90)], [(114, 84), (115, 96), (113, 107)]):
        tube(w, line, 1.8, "a39a18", "gloss", 1.2)
    tube(w, [(73, 113), (83, 110)], 2.2, "c9bd16", "gloss", 1.4)
    if whole:
        part(w, disc(16.5, 104.5, 8.6), 3, 1.6, "b3b1ad", "steel")
        for k in range(10):
            a = k * .628
            w.paint(disc(16.5 + 6.5 * np.cos(a), 104.5 + 6.5 * np.sin(a), .9), "a82a1c")
        part(w, disc(16.5, 104.5, 4.4), -1, .8, "5d2420", "cast")
        part(w, box(54, 74, 74.5, 101, 1), 3.4, 1.6, "a8a7a2", "paint")
        part(w, box(57, 77, 71.5, 88, .6), -1, .7, "2a2a2b", "glass")
        lit(w, path([(60, 79.5), (63, 86)], 1.4), "d8301c")
        lit(w, path([(66.5, 85), (69, 80)], 1.2), "2f9a48")
        for x in (59, 64.2, 69.4):
            lit(w, box(x - 1.7, 89.6, x + 1.7, 92.6, .3), "d5c81c")
        for y in (95, 97.6):
            w.seam(path([(56, y), (72.5, y)], .1), .6, .5)
        for x, c in ((92, "c22318"), (113.5, "c9bd1a")):
            part(w, disc(x, 84, 5.8), 2.4, 1.2, "a9a9a6", "steel")
            for a in (0, 2.1, 4.2):
                w.paint(disc(x + 4.6 * np.cos(a), 84 + 4.6 * np.sin(a), 1.1), c)
            w.dome(x, 84, 3, 1.8, "d9d9d6")
        part(w, box(84.5, 103, 98, 121.5, .8), 3, 1.5, "adadaa", "steel")
        for y in (107.5, 112.5, 117.5):
            part(w, box(87.5, y - 1.6, 95, y + 1.6, .6), -1, .7, "4a4a4b")
        w.bolt((86.3, 105), (96.3, 105), (86.3, 119.7), (96.3, 119.7), r=1)
        part(w, box(31.5, 115.5, 45, 120.5, 1.2), 2.4, 1.4, "b0b0ad", "steel")
        part(w, box(4, 122, 26, 129, .4), 1.6, 1, "4d6353", "cast")
        part(w, box(114, 119, 125, 129, .4), 1.6, 1, "77741a", "cast")
    else:
        scrap = [(poly((10, 99), (16, 96), (25, 98), (24, 104), (18, 105), (15, 112), (12, 108)), "7c6f66"), (poly((52, 73), (62, 73), (74, 75), (73, 84), (68, 88), (61, 84), (54, 86)), "8d857c"),
                 (poly((54, 90), (62, 88), (64, 97), (70, 99), (60, 101), (55, 97)), "75685c"), (poly((86, 81), (91, 78), (95, 82), (92, 88), (87, 87)), "93857c"),
                 (poly((84, 104), (92, 102), (97, 107), (93, 112), (95, 119), (88, 120), (87, 111)), "6e6a66"), (poly((109, 81), (115, 80), (116, 86), (110, 87)), "7e7a72"),
                 (box(33, 116, 44, 120, 1), "66666a"), (box(4, 122, 26, 129, .4), "36443b"), (box(114, 119, 125, 129, .4), "4b4914")]
        for d, c in scrap:
            d = d + .7 * w.warp[0]
            part(w, d, 2.4, 1.3, c, "cast", wear=.3)
        for x, y, r in ((18, 110, 7), (64, 84, 6), (92, 112, 6), (60, 94, 4), (91, 84, 3)):
            burnt = disc(x, y, r) + 1.6 * w.warp[0]
            w.h -= 1.6 * step(1, -3, burnt)
            w.paint(burnt, "0b0908", .7, mat="cast", edge=False)
            w.rust(disc(x, y, r + 2), .5)
        for x, y in ((62, 79), (91, 82), (88, 113)):
            w.paint(path([(x, y), (x + 2.5, y + 2.5)], 1), "b81c14", mat="gloss")
    w.bare = w.bare * (1 - .5 * inside(bay))
    for k, v in above.items():              # cable ends stay inside the bay
        now = getattr(w, k)
        setattr(w, k, np.where(bay[..., None] < 0 if now.ndim == 3 else bay < 0, now, v))


# -- Marathon 2 --
@pair(MARATHON2, 17, 0, 1, "paint", tone=2, keep=.8, drip=.5)
def water_switches(w, on):
    w.area(box(0, 0, 64, 64), "concrete")
    w.up(box(.5, .5, 63.5, 63.5, .8), 1, 1)
    pins(w, (21.5, 27, 32, 37.5, 43), (23.5, 29, 35, 41), (16, 17, 49, 47), (3.8, 6.5, 60.5, 57), True)
    chip(w, on, 17, 18, 48, 46)
    yellow = "d0c808"
    w.up(box(64.5, .5, 127.5, 63.5, .8), 1.6, 1.4).paint(box(64, 0, 128, 64), yellow, mat="paint", wear=.08)
    part(w, box(68.5, 4.5, 124, 60, .8), 1.4, 1.2)
    well(w, box(71, 7, 121, 19, .6), 2)
    if on:
        old(w, box(72, 8, 120, 18, .4), 0, mat="glass", light=.9)
    else:
        w.paint(box(72, 8, 120, 18, .4), "070809", mat="glass")
    for a, b in ((72, 86.5), (106, 120)):
        old(w, box(a - .3, 24, b + .3, 53.8, .2), 1.5, 1.1, mat="cast")       # brick rows
    well(w, box(88, 24, 105, 53, .8), 1.8)
    rocker = box(89.5, 25, 103.5, 52, .8)
    part(w, rocker, 2, 1, "ddd50c", "gloss")
    w.h += (1 if on else -1) * .2 * (Y - 38.5) * inside(rocker, .5)
    top, bottom = (.5, .88) if on else (.85, 1.3)       # lit as Bungie's is
    lower = .5 + .5 * np.tanh((Y - 38.5) / 1.5)
    w.mul *= 1 + (top + (bottom - top) * lower - 1) * inside(rocker)
    if not on:
        w.paint(box(90, 49.4, 103, 52, .4), "0b0b08", mat="cast")
    w.seam(both(path([(89.5, 38.5), (103.5, 38.5)], .1), rocker), .5, .7)
    for y in (31, 46.5):
        w.paint(box(93, y - 1.7, 100, y + 1.7, .3), "b71a10", wear=.08)
    wires(w, on)


@pair(MARATHON2, 18, 0, 1, "steel", tone=2, keep=.8, drip=.5)
def lava_switches(w, on):
    # A ball lever in lilac steel.
    w.up(box(.5, .5, 63.5, 63.5, 1), 1.2, 1.4)
    part(w, box(3.5, 5, 22.5, 61, 3), 1.4, 2)
    part(w, poly((25, 5), (39, 5), (39, 17), (44, 24), (58, 25), (58, 38), (45, 41), (39, 48), (39, 60), (25, 60)), 1.8, 2, "9094c4", "steel")
    well(w, box(10.8, 7, 15.8, 59, 2), 2.5)
    ball(w, 13.3, 51 if on else 12.5, 7.6, "2b2b36", mat="steel")
    for y in (20, 49, 56):
        w.hole(disc(28, y, 1.7), 2)
    part(w, box(25, 25.5, 47.8, 40, .5), -.8, .7)
    label = box(25.8, 26.2, 47, 39.3, .3)
    w.paint(label, "f0e80a" if on else "26262a", mat="glass", bare=0)
    old(w, label, 1.1, mat="gloss", light=.7)
    for y, live, colour in ((11.5, not on, LIT_RED), (53, on, LIT_YELLOW)):
        w.up(disc(53, y, 13), -2.6, 3, area=False).paint(both(disc(53, y, 12.6), box(0, 0, 64, 64)), "141419", mat="cast")
        w.dome(53, y, 9.4, 4.5, "8488aa", mat="steel")
        for a, b in ((48, 54.4), (55.6, 58)):
            lit(w, box(a, y - 2.8, b, y + 2.8, .2), colour, live, .05)
    # A crescent handle in a rusty plate.
    w.area(box(64, 0, 128, 64), "cast")
    w.up(box(66, 1.5, 126, 62, 1.5), 2, 2)
    old(w, box(64.5, .5, 127.5, 63.5, 1), 1.3, mat="cast")
    for x in (71.5, 120.5):
        for y in (7.5, 56.5):
            w.up(disc(x, y, 4.4), -.8, .8).bolt((x, y), r=3.2, colour="80503a")
    well(w, box(93, 15.5, 99.6, 47.5, .8), 3)
    for a, b, live in ((3.5, 12, False), (50.5, 59.5, on)):
        part(w, box(88.7, a - 1, 104.3, b + 1, .5), .8, .8)
        lit(w, box(90, a, 97.2, b, .2), LIT_YELLOW, live, .04)
        lit(w, box(98.6, a, 103, b, .2), LIT_YELLOW, live, .04)
    part(w, box(70.5, 26.5, 89, 36, .5), .8, .7)
    old(w, box(70.5, 26.5, 89, 36, .5), 1.2)
    y = 41 if on else 14
    handle = less(disc(96.5, y - 14, 20.5), disc(96.5, y - 20.5, 22))
    handle = both(handle, row(y - 6, y + 12))
    part(w, handle, 4.4, 2.2, "2c231f", "steel")
    part(w, disc(96.5, y + 3.3, 3), 1.2, 1.4, "6d7060", "steel")
    wires(w, on)


@pair(MARATHON2, 19, 0, 1, "concrete", glows=True, tone=2, keep=.85, drip=.4)
def sewage_switches(w, on):
    colour = GREEN if on else LIT_RED
    # A great valve.
    w.up(box(.5, .5, 63.5, 63.5, .8), 1, 1.2)
    old(w, box(.5, .5, 63.5, 63.5, .6), 1.5, mat="concrete", light=.5)     # lit cells, broken brickwork, the worn dial
    part(w, box(35, 2, 43, 18, .5), .8, .7)
    lit(w, box(36.3, 3.3, 41.7, 16.7, .3), LIT_RED, not on, .05)
    part(w, box(4, 34, 19, 43.3, .5), .8, .7)
    lit(w, box(5.3, 35.3, 13.3, 42, .3), GREEN, on, .05)
    lit(w, box(14.5, 35.3, 17.8, 42, .3), GREEN, on, .05)
    w.up(disc(38.5, 38, 20), -1.8, 1.6, area=False)
    part(w, disc(38.5, 38, 18.4), 1.8, 2)
    grip = box(22, 34.2, 55, 41.8, 1.6) if on else box(34.7, 21.5, 42.3, 54.5, 1.6)
    part(w, grip, 4, 2)
    # A keypad, or what is left of it.
    frame_ = box(64.5, .5, 95.5, 63.5, .6)
    part(w, frame_, 1.6, 1, "b04a10", "paint", wear=.1)
    keys = [(x, y) for y in (28.5, 37.8, 46.9, 56) for x in (71.3, 80.5, 89.7)]
    if on:
        well(w, box(67.3, 2.8, 92.7, 21, .5), 1.4)
        old(w, box(67.6, 3.1, 92.4, 20.7, .4), .5, mat="glass", light=.9)
        for x in np.arange(68.5, 91.5, 2.2):
            lit(w, box(x, 21.8, x + 1.3, 22.9, .1), LIT_YELLOW)
        for x, y in keys:
            if x == 80.5 and y in (28.5, 56):
                part(w, box(77, y - 3.7, 84, y + 3.7, .4), .6, .6, "c6560f", "paint", wear=.2)
                continue
            part(w, box(x - 3.9, y - 3.8, x + 3.9, y + 3.8, .5), -1, .7, "4a2208")
            part(w, box(x - 2.9, y - 2.8, x + 2.9, y + 2.8, .8), 2.2, 1.2, "8d8308", "gloss")
            lit(w, disc(x, y, 1.5), LIT_YELLOW)
    else:
        torn = both(box(67, 3, 93, 61, .5) + 1.1 * w.warp[0], box(66.3, 2.3, 93.7, 61.7))
        well(w, torn, 4, "0a0908")
        old(w, torn, 1.6, 1.5)
        part(w, both(box(67, 21, 93, 23.5), 82 - 3 * w.warp[1] - X), 1.6, .8, "8f4012", "paint")
        for line, c in (([(69, 30), (74, 27), (76, 35), (71, 44), (73, 51)], "187a25"), ([(88, 24), (80, 30), (74, 40), (78, 52), (82, 60)], "a01e14"), ([(84, 27), (88, 36), (85, 46), (90, 53)], "223d78"),
                        ([(70, 52), (78, 54), (80, 60)], "1f8a2b"), ([(72, 8), (80, 12), (88, 9)], "6c4a18"), ([(74, 16), (82, 11), (90, 17)], "77777a"), ([(70, 12), (78, 17), (84, 15)], "5b5b60")):
            tube(w, line, 1.5, c, "gloss", 1.4)
        part(w, box(67.4, 52.2, 75.2, 59.8, .5), 2.6, .7, "4a2208")
        part(w, box(68.4, 53.2, 74.2, 58.8, .8), 1.6, 1.2, "8d8308", "gloss")
    # Two lamps in rusting steel.
    w.area(box(96, 0, 128, 64), "steel")
    w.up(box(98.5, 1.5, 125.5, 62.5, 1), 1.6, 1.6)
    old(w, box(96.5, .5, 127.5, 63.5, .5), 1.4, mat="steel")
    for y, live, c in ((15, on, GREEN), (47, not on, LIT_RED)):
        w.up(disc(112, y, 11), -1.6, 1.8, area=False)
        w.dome(112, y, 9, 4.6, mat="steel")
        for a, b in ((107.3, 111.3), (112.5, 116)):
            lit(w, box(a, y - 2.9, b, y + 3.5, .3), c, live, .04)
    # A chip slot across the whole width.
    w.up(box(.5, 64.5, 127.5, 95.5, .6), 1, 1)
    old(w, box(.5, 64.5, 127.5, 95.5, .6), 1.3, mat="concrete")
    part(w, box(19, 75, 48, 84.5, .6), 1, .9, "8c7a74", "steel")
    well(w, box(21.5, 77.6, 45.5, 81.6, .4), 3)
    arrow(w, 12.5, 79.8, 3.4, colour if on else "d8400c", True)
    arrow(w, 54.5, 79.8, 3.4, colour if on else "d8400c", False)
    part(w, box(69.5, 71.3, 121, 87.5, .6), .9, .8, "8c7a74", "steel")
    old(w, box(71, 73, 119.5, 86, .4), 0, 1.25, mat="glass", light=.9)
    # Two buttons, one of them in.
    w.area(box(0, 96, 64, 128), "paint")
    w.up(box(2.5, 98, 62, 126.5, .8), 1.4, 1.4)
    for x0, x1, down, c in ((8.5, 30, on, GREEN if on else LIT_RED), (34, 54.5, not on, GREEN if not on else LIT_RED)):
        well(w, box(x0 - 1, 101.5, x1 + 1, 121.5, .6), 1.4, "06282f")
        part(w, box(x0, 102.5, x1, 120.5, .8), .6 if down else 3, 1.4, "0e7f92" if not down else "0a5564", "paint", wear=.08)
        m = (x0 + x1) / 2
        live = c == GREEN or not on
        lit(w, box(m - 6.5, 106.3, m + 2, 116.8, .3), c, live, .32)
        lit(w, box(m + 3.4, 106.3, m + 6.5, 116.8, .3), c, live, .32)
    # An intercom.
    w.area(box(64, 96, 128, 128), "steel")
    part(w, box(65, 97, 127, 127.3, .8), 1.4, 1, "a9a8a5", "steel")
    if on:
        part(w, box(67.3, 99.3, 124.8, 125, .6), -1, .8, "55555a", "steel")
        well(w, disc(80.5, 112, 11.6), 1.6, "1b0606")
        mesh_ = np.minimum(abs(X % 3 - 1.5), abs(Y % 3 - 1.5)) - .42
        part(w, both(mesh_, disc(80.5, 112, 11.2)), 1.2, .3, "8c1a14", "gloss")
        well(w, box(93.5, 102, 123.5, 122, .5), 1.2)
        old(w, box(94, 102.5, 123, 121.5, .3), .8, mat="glass", light=.8)
    else:
        torn = both(box(68, 100, 124.5, 124.5, .6) + 1.2 * w.warp[0], box(66.8, 98.8, 125.5, 125.6))
        well(w, torn, 4, "0a0a0a")
        old(w, torn, 1.8, 1.5)

def flesh_lever(w, on):
    """A hook held by tendons: pulled out, the lamp is lit."""
    w.up(box(3, 4, 61, 62, 1), -1.2, 1.6)
    old(w, box(.5, .5, 63.5, 63.5, .6), 1.4, mat="hide")
    part(w, box(4.5, 6, 16, 60.5, 1.5), 2.2, 2.4)
    x = 0 if on else -13.5
    for y0, y1 in ((23, 17), (28, 21), (33, 26)) if on else ((18, 16), (23, 20), (29, 25)):
        tube(w, [(14, y0), (26 + x * .4, y0 + .5), (37 + x, y1)], 4.6, "c9bd12", "hide", 2)
    part(w, blob((45 + x, 8), (53 + x, 14), (55 + x, 22), (50 + x, 30), (42 + x, 31), (41 + x, 20)), 3, 3, "3a2b0c", "hide")
    part(w, blob((34 + x, 32), (38 + x, 38), (37 + x, 48), (34.5 + x, 52), (31 + x, 47), (31 + x, 37)), 2.8, 2.6, "3c200e", "hide")
    w.hole(box(40.5 + x, 12.5, 47 + x, 26, 1), 2, "0b2c0a")
    tube(w, [(48.5 + x, 9.5), (47 + x, 8.3), (38.5 + x, 8.3), (38.5 + x, 27), (46 + x, 27.5)], 3.2, "a8a8a6", "steel", 3.2, smooth=False)
    lamp_ = box(43.5, 37, 55.5, 55.5, 2)
    w.up(grow(lamp_, 1.6), .8, 1.3, area=False)
    lit(w, lamp_, LIT_YELLOW, on, .06)
    lit(w, disc(39.5, 44.5, 1.1), LIT_YELLOW, on, .25)


def ruin(w, on, star_):
    """Infinity's star is carved in old stone: broken outlines in red, cracked
    and worn down, and a star that fades into the surface. The shapes are the
    earlier picture's, with edges cut sharp."""
    d = box(.6, 64.6, 63.4, 127.4, .6)
    m = inside(d)
    n = lambda k, *a, **kw: noise(w.n(k), *a, **kw)
    p = before(w)
    red = blur(p[..., 0] - np.maximum(p[..., 1], p[..., 2]), .22)
    chips = .045 * n(80, 20, 160, .7) + .03 * n(81, 80, 400, .3)
    piece = step(.36, .45, red + chips)                     # what is left of the red
    cut = step(.13, .05, lum(p) + .5 * chips)               # the carved grooves
    ragged = abs(n(82, 3, 70, 1.25))
    crack = step(.05, .012, ragged) * step(-.1, .5, n(83, 2, 9)) * (1 - .5 * cut)
    pit = step(1.9, 2.5, n(84, 30, 200, .5))
    grain = 1 + .09 * n(85, 6, 90, .7) + .07 * n(86, 90, 500, .1)
    stone = p * 1.3 + rgb("1a0503") * .9
    bright = np.stack([np.clip(red * 1.15 + .2, 0, .86), .09 * piece + p[..., 1] * .5, .06 * piece + p[..., 2] * .5], -1)
    col = stone * (1 - piece[..., None]) + bright * piece[..., None]
    col = col * (grain * (1 - .6 * crack) * (1 - .45 * pit) * (1 - .45 * cut * (not on)))[..., None]
    w.paint(d, np.clip(col, 0, 1), mat="rock", bare=.45, edge=False)
    w.ignore(d)
    w.h += m * (1.5 * blur(piece, .18) - 1.3 * blur(cut, .2) - .8 * crack - .5 * pit + .16 * n(87, 8, 120, 1))
    worn = np.clip(-(star_ + .7 * w.warp[0]) / 2.6, 0, 1)
    w.h += 1.5 * np.sin(worn * np.pi / 2)
    if on:
        green = np.clip(p[..., 1] - p[..., 0], 0, 1) * m
        w.light = np.maximum(w.light, np.clip(green * 1.3, 0, .6))
        glow(w, np.clip(green * 1.6, 0, 1) ** 1.5, "14c02a", d, 5, .8)


def star(w, on, octagon):
    """A red wheel, and a star of glass over it that glows green."""
    cx, cy = 32, 96
    w.up(box(1, 65, 63, 127, 1), .8, 1.4)
    x, y = X - cx, Y - cy
    r = np.maximum(np.maximum(abs(x), abs(y)), (abs(x) + abs(y)) * .7071) * 1.04 if octagon else np.hypot(x, y)
    a = np.arctan2(y, x)
    spoke = abs((a + np.pi / 8) % (np.pi / 4) - np.pi / 8) * np.hypot(x, y)
    point = 9.5 + 17.5 * np.clip(1 - abs(((a + np.pi / 8) % (np.pi / 4)) - np.pi / 8) / (np.pi / 8), 0, 1) ** 2.2
    long_ = np.where(np.round(a / (np.pi / 4)).astype(int) % 2 == 0, 1.06, 1)
    star_ = (np.hypot(x, y) - point * long_) * .55
    if octagon:
        ruin(w, on, star_)
    else:
        rim = both(np.maximum(20.3 - r, r - 26.3), 1.5 - spoke)
        hub = both(np.maximum(9 - r, r - 17.5), 2.2 - spoke)
        w.up(r - 27.4, -1.6, 1.4, area=False)
        for d, c in ((rim, "e01510"), (hub, "a8120e")):
            w.up(d, 2, 1.2, area=False).paint(d, c, mat="gloss", bare=.4)
            w.light = np.maximum(w.light, .5 * inside(d))
        w.up(star_, 3, 2.2, area=False)
        if on:
            k = np.exp(-(np.hypot(x, y) / 8.5) ** 1.5)[..., None]       # only the middle glows
            w.paint(star_, rgb("0b3d10") * (1 - k) + rgb("25c832") * k, mat="glass", bare=0)
            w.light = np.maximum(w.light, .7 * k[..., 0] * inside(star_))
            glow(w, k[..., 0] * inside(star_), "14c02a", box(1, 65, 63, 127, 1), 5, .8)
        else:
            w.paint(star_, "0c0d0d", mat="glass", bare=.3)
    # A round hub in the middle: a collar that catches the light from above
    # left, and a polished boss with a glint. Lit, the star is only a smooth
    # glow, as Bungie's is.
    if on:
        return
    far = np.hypot(x, y)
    lean = -(.6 * x + .8 * y) / np.maximum(far, .1)
    collar = np.sqrt(np.clip(1 - ((far - 4.7) / 1.35) ** 2, 0, 1))
    boss = np.sqrt(np.clip(1 - (far / 2.3) ** 2, 0, 1))
    w.h += 1.5 * collar + 2 * boss - .9 * step(.5, 0, abs(far - 2.85))
    glint = np.exp(-((x + .75) ** 2 + (y + .85) ** 2) / .7)
    shine = collar * (.1 + .34 * np.clip(lean, 0, 1) ** 1.3) + boss * (.13 + .12 * np.clip(lean * far / 2.3, 0, 1)) + glint
    shadow = 1 - .55 * step(.75, 0, abs(far - 2.85)) - .4 * step(1, 0, abs(far - 6.4)) * np.clip(.35 - lean, 0, 1)
    tint = rgb("d9dde0")
    w.ink = np.clip(w.ink * shadow[..., None] + tint * shine[..., None], 0, 1)
    w.ignore(far - 6.2)


def tendons(w, on, posts):
    """Cords and a great red tendon, or the withered rest."""
    left, right = (76.5, 115.5) if posts else (64, 128)
    bay = box(left, -9, right, 137, .1)
    w.area(box(64, 0, 128, 128))
    w.paint(bay, "0b0c10", mat="cast", edge=False)
    w.h -= 2.5 * inside(bay, .5)
    old(w, bay, 1.4, 1.2, mat="cast")
    for x in (79.5, 110.5):
        d = box(x - 3.8, -9, x + 3.8, 137, .1)
        k = np.sqrt(np.clip(1 - ((X - x) / 3.8) ** 2, 0, 1))
        twist = .5 + .5 * np.sin(2 * np.pi * (Y / 16 + (X - x) / 11))
        if on:
            w.h += (3 * k + .5 * twist * k) * inside(d, .3)
            w.paint(d, rgb("157a1e") * (.35 + .55 * k + .5 * twist * k)[..., None], mat="gloss", bare=.3)
        else:
            shred = d + 1.5 * w.warp[0]
            w.h += 1.5 * k * inside(shred, .5)
            w.paint(shred, rgb("3d4a14") * (.25 + .6 * k * twist)[..., None], mat="hide", bare=.5)
            for j in range(3):
                tube(w, [(x - 3 + 2.6 * j, 0), (x + 2.4 * np.sin(j * 2), 60), (x + 3 - 2.4 * j, 128)], .9, "77701a", "gloss", 1)
    pieces = [[(121, -6), (120, 14), (106, 34), (87, 50), (75, 70), (69, 98)], [(84, 103), (103, 119)]]
    if posts:
        pieces = [[(117, 18), (100, 36), (75, 65)], [(84, 103), (103, 119)]]
    for points in pieces:
        wide = 8 if on else 5.5
        d = smooth_path(points, wide) if len(points) > 2 else path(points, wide)
        if not on:
            d = d + 1.3 * w.warp[1]
        k = np.sqrt(np.clip(1 - np.clip(1 + d / (wide / 2), 0, 1) ** 2, 0, 1))
        d = both(d, bay)
        w.up(both(grow(d, 1.5), bay), -.6, 1.4, area=False)
        w.h = np.where(d < 0, (4.4 if on else 2) * k, w.h)
        w.paint(d, rgb("b0120e" if on else "4a0c0a") * (.35 + .75 * k)[..., None], mat="gloss" if on else "hide", bare=.3)
    if on:
        tube(w, [(78, 7), (74, 12), (71, 20), (66, 21)], 1.2, "a01410", "gloss", 1)
        tube(w, [(111, 79), (118, 86), (127, 91)], 1.2, "a01410", "gloss", 1)
    else:
        for line in ([(90, 51), (97, 48), (99, 58), (97, 70)], [(94, 43), (102, 41), (106, 52)], [(96, 17), (102, 14), (103, 8)], [(83, 42), (88, 32), (92, 28)], [(112, 70), (118, 76), (123, 74)], [(101, 79), (107, 88), (109, 100)], [(94, 110), (96, 118), (95, 126)]):
            tube(w, [(min(max(a, left + 1), right - 1), b) for a, b in line], 1.2, "8a8220" if line[0][0] < 95 else "77777c", "gloss", 1.2)
    if posts:
        for a, b in ((64.5, 76.5), (115.5, 127.5)):
            post = box(a, -9, b, 137, .1)
            w.h = np.where(post < 0, 0, w.h)
            w.a = w.a * (1 - inside(post))
            w.made_of("steel", post)
            w.up(post, 2.4, 1.4)
            for k in range(8):
                part(w, box(a + 2.8, 16 * k + 3, b - 2.8, 16 * k + 14, 1), -1.8, 1.2)


def flesh(w, on, posts):
    flesh_lever(w, on)
    star(w, on, posts)
    tendons(w, on, posts)


pair(MARATHON2, 21, 0, 1, "hide", glows=True, tone=2.2, keep=.8, drip=0)(lambda w, on: flesh(w, on, False))
pair(INFINITY, 21, 0, 1, "hide", glows=True, tone=2.2, keep=.8, drip=0)(lambda w, on: flesh(w, on, True))


# -- Infinity --
def eye_(w, on, x, y, r=10.5, rust="5b2f1c", rings=False):
    """A lamp in a deep round socket."""
    part(w, disc(x, y, r), 1.4, 1.2, rust, "cast")
    w.up(disc(x, y, r - 1.8), -2.6, 1.6, area=False).paint(disc(x, y, r - 2), "15110f", mat="cast")
    if rings:       # the stepped rings of the earlier picture
        old(w, less(disc(x, y, r - 1.9), disc(x, y, 6)), .8, 1.25, mat="cast")
    if on:
        w.up(disc(x, y, 5.8), 2, 1.6, area=False)
        lit(w, disc(x, y, 5.6), LIT_WHITE)
    else:
        part(w, disc(x, y, 5.6), 1.6, 1.2, "4d4d4f", "gloss")
        w.hole(disc(x, y, 2.5), 2.4)


def framed_eye(w, on, x, colour, see=False):
    """see: the two slots are recesses to look into, not plain dark."""
    w.up(box(x + 1, 1, x + 63, 62.5, .8), 1.8, 2)
    ring_ = less(box(x + 6, 5, x + 57.8, 56.3, .6), box(x + 13.3, 12.3, x + 50, 48.8, .4))
    gap = box(x + 51, 13.3, x + 57, 40.3, .3)
    part(w, less(ring_, gap), 1.6, 1.1, colour, "paint", wear=.1)
    if see:
        well(w, gap, 2)
        bare = box(x + 51.1, 26.5, x + 56.9, 40.2, .3) if on else box(x + 51.1, 13.4, x + 56.9, 27.1, .3)
        recess(w, bare, "4a4519", .4, rails=(x + 52.1, x + 56.1))
    else:
        well(w, gap, 2)
    y = 14 if on else 27.3
    part(w, box(x + 51, y, x + 57.3, y + 12.3, .4), 3.4, 1, colour, "paint")
    part(w, box(x + 13.3, 12.3, x + 50, 48.8, .4), -1.4, 1, None)
    part(w, box(x + 17, 16.5, x + 23.3, 45.5, .5), -.8, .7)
    if see and not on:
        recess(w, box(x + 17.4, 16.9, x + 22.9, 45.1, .4), "454015", 1.6)
    else:
        lit(w, box(x + 18.8, 18.8, x + 21.5, 43, .9), LIT_WHITE, on, .07)
    eye_(w, on, x + 31.7, 31, rings=see)
    if see and on:
        for d in (disc(x + 31.7, 31, 5.6), box(x + 18.8, 18.8, x + 21.5, 43, .9)):
            glow(w, inside(d), "fff6dc", box(x + 13.3, 12.3, x + 50, 48.8, .4), 3.6, .7)


def machinery(w, on, d, knob, boxes, slide):
    """The dark works behind a panel, with lamps in square housings."""
    well(w, d, 3, "0c0d11")
    old(w, grow(d, -.3), 1.8, 1.2, mat="cast")
    w.dome(*knob, 4.6, 3, "5c5f70")
    w.hole(disc(knob[0] + .6, knob[1] + .4, 1.7), 1.4)
    for (a, b, c, e), lamp_ in boxes:
        part(w, box(a, b, c, e, .5), 2.4, 1, "8f8f8e", "steel")
        lit(w, box(*lamp_, .3), "fffdf4" if on else LIT_WHITE, on, .05)
    a, b, c, e = slide
    part(w, box(a, b, c, e, .5), 2.6, 1.1, "868686", "steel")


@pair(INFINITY, 17, 0, 1, "paint", tone=2, keep=.75, drip=.5)
def infinity_water(w, on):
    w.up(box(.8, .8, 62.6, 62.5, .8), 1.8, 2)
    part(w, box(9.5, 9.5, 54.5, 53, .6), -1.6, 1, None, "cast")
    pins(w, (21.5, 27, 32, 37.5, 43), (23.5, 29, 35, 41), (16, 17, 49, 46), (10.5, 10.5, 53.5, 52), False)
    chip(w, on, 17, 18, 48, 45)
    framed_eye(w, on, 64, "dcd40c", see=True)
    wires(w, on)


@pair(INFINITY, 18, 0, 1, "paint", glows=True, tone=2, keep=.75, drip=.5)
def infinity_lava(w, on):
    framed_eye(w, on, 0, "a8460f")
    w.area(box(64, 0, 128, 64), "cast")
    w.up(box(64.5, .5, 127.5, 63.5, .8), 1.8, 2)
    w.seam(path([(97, 0), (97, 5)], .1), 1, .8).seam(path([(121, 33), (128, 33)], .1), 1, .8)
    machinery(w, on, box(69.5, 5, 121, 62, .6), (77.5, 14), (((101, 15, 120, 24), (102.8, 16.6, 110, 22.6)), ((76, 23, 88, 34), (78.6, 25.4, 82.2, 32))), (92.3, *((17, 98.7, 28) if on else (30, 98.7, 41))))
    part(w, box(74, 52, 118, 60.5, .5), 1.8, .8, "5b5b5d", "steel")
    well(w, box(75, 53, 117, 59.5, .3), 1.4)
    for k in range(11):
        if k != 5:
            lit(w, box(76 + 3.85 * k, 54.6, 78.2 + 3.85 * k, 57.6, .2), "fffdf4" if on else LIT_WHITE, on, .06)
    wires(w, on)


def station(w, on, clean):
    """Six panels that the sewage and Jjaro walls share, mossy or clean."""
    lamp_ = GREEN if clean else LIT_WHITE
    plate_ = "cdccc8" if clean else "bdbcb0"
    key = "d4d3cf" if clean else "c4bc98"
    # Header lamp, side slide and the main light.
    w.up(box(.8, .8, 62.6, 62.8, .8), 1.6, 1.8)
    part(w, box(4, 4, 60.3, 18.5, .6), 1.5, 1.2, plate_, "paint", wear=.08)
    well(w, box(8.6, 4.8, 21, 17, .5), 1.2)
    lit(w, box(10, 5.9, 19.8, 15.8, .4), lamp_, on, .15)
    for x, live in ((29.3, on), (40, not on)):
        w.hole(disc(x, 10.6, 3.3), 2)
        if clean:
            lit(w, disc(x, 10.6, 1.5), GREEN if x < 30 else LIT_RED, live, .1)
        else:
            part(w, disc(x, 10.6, 1.6), 1, .8, "3c3d3c", "gloss")
    well(w, box(8.8, 23, 21, 62, .5), 3)
    tube(w, [(14.8, 24), (14.8, 61)], 2.6, "6a564c", "steel", 1.2)
    y = 44.3 if on else 26
    part(w, box(9.8, y, 20, y + 15.5, .6), 4, 1.3, key, "paint")
    if clean:
        w.up(disc(40, 39.5, 17), 1, 1.2)
        part(w, disc(40, 39.5, 15.8), -2.2, 1.4, "171717", "cast")
        part(w, disc(40, 39.5, 13.8), 1.8, 1.2, "a39c87" if on else "66625a", "steel")
        part(w, box(33.5, 33.5, 46, 46, .5), 1, .8, "c9c7bf" if on else "55544f", "steel")
        well(w, box(34.6, 34.6, 44.9, 44.9, .3), 1.6)
        for k in range(4):
            a = 36 + 2.5 * k
            part(w, box(a, 35, a + 1.1, 44.5, .2) if on else box(35, a, 44.5, a + 1.1, .2), 1.2, .4, "8a836c", "steel")
        for line in (([(40, 47), (40, 53)], [(43, 28.5), (47, 34), (52, 35)]) if on else ([(26.5, 39.5), (33, 39.5)], [(51, 43), (46, 46.5), (45, 52)])):
            w.seam(path(line, .6), 1.4, .8)
        part(w, box(37.5, 57, 42.5, 61.8, .3), .6, .6)
        lit(w, box(38.5, 57.9, 41.5, 60.8, .2), GREEN, on, .15)
    else:
        part(w, box(26.5, 27, 32, 54, .5), -.8, .7)
        lit(w, box(28, 28.5, 30.5, 52.5, .9), LIT_WHITE, on, .06)
        eye_(w, on, 41, 40.5, 11.8, "3a3a30")
    # The alcove: two tubes, or a cover that gets smashed.
    w.up(box(64.5, .5, 95, 63.5, .6), 1.2, 1.4)
    if clean:
        well(w, box(67.3, 3.3, 92.7, 48, .5), 2)
        door = box(68.3, 4.3, 91.7, 47, .6)
        if on:
            part(w, door, 2.6, 1, "d0cfcb", "paint", wear=.07)
            w.vent(78.5, 28, 90, 45.5, 5, across=False, fill=.4)
        else:
            part(w, door, 1.6, 1, "5e5d5a", "steel")
            bend = .7071 * ((X - 68) * .8 + (Y - 47)) + 1.4 * w.warp[0]
            w.h += 3.2 * np.exp(-(bend / 5) ** 2) * inside(door, 1)
            w.paint(both(door, abs(bend) - 4), "b4b2ac", wear=.35, mat="paint")
            torn = both(box(79, 27, 90, 45) + 1.6 * w.warp[1], door)
            well(w, torn, 2.4)
            w.vent(80, 29, 89, 42, 4, across=False)
        w.hole(disc(75.3, 11.3, 2.7), 2, "1a2430" if on else "0a0a0a")
        w.rust(box(71, 48, 85, 57), .35, "8a5a42")
    else:
        well(w, box(67, 3, 92.7, 47.5, .5), 3.4, "15171a")
        old(w, box(67.3, 3.3, 92.4, 47.2, .5), 1.8, 1.15, mat="steel")
        for x in (71.7, 88):
            part(w, box(x - 2, 3.6, x + 2, 6.5, .4), 2, .8, "77776f", "steel")
            part(w, box(x - 2, 27, x + 2, 30, .4), 2, .8, "77776f", "steel")
            tube(w, [(x, 6), (x, 27.5)], 2.5, "55564f", "glass", 1.8)
            if on:
                lit(w, box(x - 1.15, 6.5, x + 1.15, 27, 1), LIT_WHITE)
    # Works, or a screen with arrows.
    w.up(box(97, .5, 127.5, 63.5, .6), 1.2, 1.4)
    if clean:
        well(w, box(98.5, 2.5, 125.7, 51.5, .5), 1.4)
        w.paint(box(99, 3, 125.2, 51, .4), "050706", mat="glass", bare=0)
        for d in (poly((106.3, 20.5), (117.7, 20.5), (112, 15)), box(102, 23.3, 121, 27.3, .2), poly((106.3, 29.7), (117.7, 29.7), (112, 35.3)), box(100.5, 42.8, 108.3, 44, .1), box(100.5, 46, 111.5, 46.7, .1), box(100.5, 48.5, 106, 49.2, .1)):
            lit(w, d, GREEN, on, .2)
        part(w, path([(112.5, 51), (125, 39.5)], 2), 1.6, .8, "9c9b97", "steel")
        lit(w, poly((118.8, 50.5), (124.6, 50.5), (124.6, 45)), GREEN if on else LIT_RED)
        well(w, box(98.5, 53.5, 125.7, 61, .5), 2)
        a = 113 if on else 99.5
        part(w, box(a, 54.3, a + 11, 60.2, .5), 3, 1.1, key, "paint")
    else:
        machinery(w, on, box(98.7, 3, 125.5, 60, .5), (104.3, 14), (((112.5, 13, 125, 25), (115.8, 15.8, 122, 19.2)), ((104.7, 38, 115, 56), (106.6, 39.8, 113.2, 46.8))), (106.5, 29, 118, 35.3))
    # A card reader and its screen.
    w.up(box(1.8, 66, 62, 94, .8), 1.6, 1.4)
    well(w, box(5.8, 69.5, 13.5, 92, .4), 2.4)
    y = 80 if on else 70.5
    part(w, box(6.7, y, 12.6, y + 10.8, .5), 3, 1.1, key, "paint")
    part(w, box(25.7, 70.5, 41, 88.5, 1), 1, 1.2, plate_, "steel")
    w.h += 2.4 * np.sqrt(np.clip(1 - ((Y - 79.5) / 9) ** 2, 0, 1)) * inside(box(25.7, 70.5, 41, 88.5, 1), .4)
    well(w, poly((15.5, 79), (26, 77), (42, 76), (50.5, 79), (42, 82), (26, 81)), 3.4)
    part(w, box(51, 68.5, 59, 76.3, .4), .8, .7)
    lit(w, box(52.3, 69.8, 57.7, 75, .3), lamp_, on, .15)
    part(w, box(66.5, 65.5, 125.5, 93, .8), 1.8, 1.3, plate_, "paint", wear=.08)
    well(w, box(68.7, 67.7, 123.3, 90.7, .5), 1.4)
    w.paint(box(69, 68, 123, 90.4, .5), "050706", mat="glass", bare=0)
    bars = ((98.7, 75), (102.2, 82), (105.7, 81), (109.2, 79), (112.7, 75), (116, 79), (118.8, 78.5))
    for x, top in bars:
        lit(w, box(x, top if on else 86, x + 1.9, 87.3, .1), lamp_ if clean else "c9c9c2", on, .22)
    if clean:
        for cx, cy in ((83.5, 75), (77, 81.5)):
            lit(w, ring(cx, cy, 4.3, 1.7), GREEN, on, .12)
    for k in range(3):
        lit(w, box(88.5 + 2 * k, 81 + 2.5 * k, 97, 81.8 + 2.5 * k, .1), lamp_ if clean else "8d8d88", on, .12)
    # A lens, a slide over slots, and two recesses.
    w.up(box(.5, 96.5, 63.5, 127.5, .6), .8, 1)
    part(w, box(2.8, 98, 17.3, 127, .6), 1, .9, "c9bb10", "paint", wear=.2)
    w.up(disc(10, 110, 7.2), 1, .9).paint(disc(10, 110, 7.2), "a9a89f", mat="steel")
    if clean:
        w.lens(10, 110, 5.8, "0a1a0c", None, glint=.3)
        lit(w, both(disc(10, 110, 5), path([(7, 112), (12, 108)], 4)), GREEN, on, .12)
    else:
        lit(w, disc(10, 110, 5.8), LIT_WHITE, on, .07)
    well(w, box(22, 98, 61.5, 105.7, .4), 2.4)
    a = 47.3 if on else 23
    part(w, box(a, 98.8, a + 12, 105, .5), 3.2, 1.1, key, "paint")
    part(w, box(21, 106.7, 60, 108.8, .4), 1, .7)
    w.vent(22.5, 110, 51.5, 126, 5, across=False, fill=.48)
    w.up(box(64.5, 96.5, 127.5, 127.7, .6), .8, 1)
    for a, b in ((66, 94.5), (98.3, 125.5)):
        part(w, box(a - 1, 97.5, b + 1, 127, .6), 1, .8)
        well(w, box(a, 98.6, b, 126, .5), 3.4)
        old(w, box(a + .2, 98.8, b - .2, 125.8, .5), 1.9, 1.15, mat="steel")


pair(INFINITY, 19, 0, 1, "concrete", glows=True, tone=2.2, keep=.9, drip=.6)(lambda w, on: station(w, on, False))
pair(INFINITY, 20, 0, 1, "paint", glows=True, tone=2, keep=.7, drip=.4)(lambda w, on: station(w, on, True))
