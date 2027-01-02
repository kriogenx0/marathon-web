"""Parts that several of Marathon 1's walls share."""
import numpy as np

from wall import *


def register(into):
    def wall(number, mat="paint", **how):
        def keep(draw):
            into[number] = (draw, mat, how)
            return draw
        return keep
    return wall


def tri(x, y, r, up=True):
    k = 1 if up else -1
    return poly((x - r, y + k * r * .8), (x + r, y + k * r * .8), (x, y - k * r))


def frame(w, x0, y0, x1, y1, wide, h=1.1, colour="7d7e80"):
    """A raised rim round something."""
    w.up(box(x0, y0, x1, y1, .8), h, .9)
    w.area(box(x0, y0, x1, y1))
    if colour:
        w.paint(box(x0, y0, x1, y1, .8), colour, mat="steel")
    w.h -= h * .6 * inside(box(x0 + wide, y0 + wide, x1 - wide, y1 - wide, .4), .4)


def plate(w, d, h=1.0):
    w.up(d, h, .7).seam(d, .5, .6)


def tread_plate(w):
    """Steel floor plate with lens-shaped lugs, ten each way."""
    p = 12.8
    u, v = (X - 12.5 + p / 2) % p - p / 2, (Y - 2.4 + p / 2) % p - p / 2
    i, j = np.floor((X - 12.5 + p / 2) / p).astype(int), np.floor((Y - 2.4 + p / 2) / p).astype(int)
    flat = (i + j) % 2 == 1
    along, across = np.where(flat, u, v), np.where(flat, v, u)
    k = 1 - (along / 6.1) ** 2
    lug = np.sqrt(np.clip(k, 0, 1)) * np.sqrt(np.clip(1 - (across / (2.1 * np.maximum(k, .05))) ** 2, 0, 1))
    w.h += 1.9 * np.minimum(lug * 1.25, 1)
    w.mul = w.mul * (1 + .2 * step(.4, 1, lug))
    w.r = w.r - .12 * lug


def grate(w, lean):
    """Pressed grating: eight columns of slanted slots, every other one turned."""
    c = np.floor(X / 16).astype(int)
    s = np.where(c % 2 == 0, lean, -lean)
    p = 128 / 12
    u = X % 16 - 8
    d = np.full_like(X, 99)
    for shift in (-1, 0, 1):
        v = (Y - s * 0 - (4.7 if lean > 0 else 8) + p / 2) % p - p / 2 + shift * p
        t = np.clip((u * .83 + v * .56 * s), -5.6, 5.6)
        d = np.minimum(d, np.hypot(u - t * .83, v - t * .56 * s) - 2.35)
    w.h += .9 * step(.1, 1.6, d) - 2.6 * step(.3, -.5, d)
    w.edge(d)
    w.area(d)
    w.paint(grow(d, -.1), "1d1512", .8, mat="cast")
    w.bare = w.bare * (1 - .5 * inside(d))


def nozzle(w, x, y, r=7):
    """A short pipe end with its collar."""
    w.up(disc(x, y, r), 2.6, 3.2)
    w.up(disc(x + .6, y + .4, r * .62), 1.3, .8, area=False)
    w.hole(disc(x + .8, y + .6, r * .42), 4.5, "120c0a", 1)


def eye(w, x, y, r, pupil=True):
    """A black lamp glass; the light it throws on the wall is in the picture."""
    w.up(ring(x, y, r + .8, 2.2), 1, .8, area=False)
    w.lens(x, y, r, "0c0c0e", glint=.9)
    if pupil:
        w.paint(disc(x + .3, y + .6, 2.6), "e02418", mat="glass", bare=0)
        w.light = np.maximum(w.light, inside(disc(x + .3, y + .6, 2.6)))


def bulkhead(w):
    """The rose bulkhead's three folds."""
    w.up(row(-3, 31), 1.8, 1.4).up(row(38, 78), 1.2, 1.2).up(row(79, 106), 2.2, 4.5).up(row(114, 125), .6, 1)
    w.seam(col(1.5, 1.7), 1, .9)
    w.dents((21, 7.5, 2.4), (112, 12.5, 2.4), (54, 17, 2.6), (21, 74, 3), (61, 66, 2), (98, 12, 1.2), r=1.4, depth=.5)
    w.bolt((6, 4), (123, 4), (6, 28), (123, 28), (6, 42), (123, 42), (6, 74), (123, 74), r=1.1, colour=None)


def door(w, left):
    """The pressure door between two striped posts, with the sill under it."""
    w.up(box(30.5, -40, 100, 113, .8), 1.8, 1.5)
    w.seam(box(30.5, -40, 100, 113, .8), .8, .7)
    w.up(row(118.5, 123), 2.2, 1.4).up(row(123, 128), -.8, .8)
    w.paint(row(119, 122.4), "b9b7b0", wear=.2)
    w.paint(both(box(24, 122.8, 104, 126.5), w.pick(lambda r, g, b: r > g + .2, .8, .8)), RED, wear=.2)
    w.rust(both(row(123.5, 128), w.pick(lambda r, g, b: (r > g + .04) & (r < .6), 1, 1)), .6, "75473a")


def logo(w, x, y, r, colour=BLUE):
    """The UESC Marathon's mark: a disc with a broken ring and a stem cut out."""
    k = r / 18.5
    d = less(disc(x, y, r), ring(x - .3, y - 5.6 * k, 11.6 * k, 2.7 * k))
    d = less(d, both(box(x - 2.1 * k, y + 5 * k, x + 2.1 * k, y + 22 * k, .1), y - Y))
    d = less(d, poly((x + 7 * k, y - 16 * k), (x + 17 * k, y - 22 * k), (x + 11 * k, y - 11.5 * k)))
    w.paint(d, colour, wear=.24)


def lamps(w, columns, rows, colour="e9e6da"):
    for x0, x1 in columns:
        for y0, y1 in rows:
            w.lamp(box(x0, y0, x1, y1, .6), colour)


def sign(w, text=("DANGER", "FORCE FIELD")):
    w.up(box(43, 32.5, 83, 95.5, .8), 1, .8).area(box(44.5, 34, 81.5, 94))
    w.paint(box(44.5, 34, 81.5, 94), "45413f")
    w.paint(less(box(43, 32.5, 83, 95.5, .8), box(44.8, 34.3, 81.2, 93.7, .4)), "c8c6bf", wear=.15)
    w.sticker(box(46, 36, 80, 47, .3), "d5d2c7", wear=.06)
    w.write(text[0], 53.5, 37.2, 72.5, 41, "b4461f")
    w.write(text[1], 49.5, 42.4, 76.5, 46, "b4461f")


def cabinet(w, y, screens):
    """One of the two stacked freezer doors."""
    w.seam(row(y + 63.6, y + 64), 1.2, .9)
    w.up(box(34, y + 4.5, 93, y + 59.5, .8), 2, 1.1).seam(box(34, y + 4.5, 93, y + 59.5, .8), .8, .7)
    w.up(box(36.3, y + 7, 90.7, y + 57, .5), -.5, .6, area=False)
    w.up(box(29, y + 7, 31, y + 58, .9), 1, .9)
    w.up(box(89, y + 25, 97, y + 42.5, .7), 2, 1).paint(box(89, y + 25, 97, y + 42.5, .7), "55565a", mat="gloss")
    w.display(91.3, y + 28, 95.6, y + 38.5)
    w.bolt((31, y + 12), (31, y + 52), r=1.1)
    for s in screens:
        x0, y0, x1, y1 = s
        frame(w, x0 - 2, y + y0 - 2, x1 + 2, y + y1 + 2, 2)
        w.display(x0, y + y0, x1, y + y1)


def tiles(w, xs, ys, h=1.1):
    dx = functools.reduce(np.minimum, (abs((X - x + 64) % 128 - 64) for x in xs))
    dy = functools.reduce(np.minimum, (abs((Y - y + 64) % 128 - 64) for y in ys))
    d = np.minimum(dx, dy)
    w.h += h * np.sin(np.clip((d - .35) / .9, 0, 1) * np.pi / 2)
    w.edge(d)
    rng = np.random.default_rng(w.n(70))
    i = sum((X > x).astype(int) for x in xs) % len(xs)
    j = sum((Y > y).astype(int) for y in ys) % len(ys)
    w.mul = w.mul * (1 + .05 * rng.standard_normal((len(ys), len(xs)))[j, i])
    # Each tile lies a hair off level.
    tilt = rng.standard_normal((2, len(ys), len(xs))) * .012
    w.fine = w.fine + (tilt[0][j, i] * ((X % 32) - 16) + tilt[1][j, i] * ((Y % 32) - 16)) * step(.5, 2, d)
    return i, j


def girders(w):
    """Crossed beams over sheet steel."""
    w.up(col(58, 65), 2.4, 1.3).seam(col(58, 65), .5, .8)
    w.up(both(row(64, 90), less(row(64, 90), col(58, 65))), 1, 1.4)
    for y0, y1 in ((63.5, 67), (86, 90.5)):
        w.up(row(y0, y1), 1.3, 1)
    w.bolt(*[(61.5, y) for y in (8, 24, 40, 56, 100, 118)], *[(x, 77) for x in (12, 32, 52, 76, 96, 116)], r=1.2, colour=None)


def bays(w):
    """Three long sunken bays."""
    for x0, x1 in ((6.5, 36.5), (50, 80), (92.5, 122.5)):
        w.up(box(x0, 3.5, x1, 125, 1), -2.2, 1.5)
        w.seam(box(x0 - 1, 2.5, x1 + 1, 126, 1.4), .4, .5)
        w.bolt((x0 + 4, 8), (x1 - 4, 8), (x0 + 4, 120.5), (x1 - 4, 120.5), r=1, colour=None)


def chips(w, where=None, rim="26221f"):
    """Paint gone where it is in the original: there its picture is mottled pink."""
    bare = lambda r, g, b: (r - b > .07) & (r - b < .32) & (r - g < .2) & (r > .4)
    w.flake(w.pick(bare, 1.3, 1.0, where, need=.2), .3, rim=rim)


def glazed(w):
    """Four thick glazed tiles."""
    for x in (0, 64):
        for y in (0, 64):
            w.up(box(x + .6, y + .6, x + 63.4, y + 63.4, 2), 2.6, 3)
            w.area(box(x + .6, y + .6, x + 63.4, y + 63.4, 2))


def edge_frame(w, by, h=1.6):
    w.up(box(by, by, 128 - by, 128 - by, 1), h, 1.6)


def ball_row(w, xs, y, r, colour="a3a19c"):
    for x in xs:
        w.dome(x, y, r, r * .8, colour)


def striped_trio(w):
    """The plate painted with yellow, red and yellow warning stripes."""
    w.stripes(either(col(0, 42.5), col(85.5, 128)), wear=.18, fit=(88, 2, 126, 126))
    w.stripes(col(42.5, 85.5), "b9b7b0", "7c1310", wear=.14, fit=(44, 60, 84, 104))
    w.seam(col(42.5, 85.5), 1, .7).seam(box(7.5, 9.5, 34.5, 120, 1), .9, .8)
    w.up(box(7.5, 9.5, 34.5, 120, 1), .5, .8, area=False)
    chips(w)
    w.bolt((11, 13), (31, 13), (11, 116), (31, 116), r=1.1, colour=None)


def ladder(w, x0, x1, n=19):
    """A cable tray: thin rungs over a dark shaft."""
    w.up(box(x0, -40, x1, 168), -3.2, 1)
    w.paint(box(x0 + .8, -40, x1 - .8, 168), "15100f", .8, mat="cast")
    for i in range(n):
        y = (i + .5) * 128 / n
        d = box(x0 + .5, y - 1.5, x1 - .5, y + 1.3, .9)
        w.up(d, 2.3, 1.2, area=False)
        w.paint(d, "4f3a35", mat="paint")


def shaft(w):
    """The dark machine bay under a striped lintel."""
    w.up(row(0, 24), 2.4, 1.8).up(row(3, 19), -.7, .7).stripes(box(3, 3.5, 124, 18, .2), "a88f1c", wear=.4, fit=(4, 4, 122, 18))
    w.up(box(-18, 25, 18, 53, 1.5), 2.2, 1.6)
    w.up(box(20, 24, 108, 42, .8), 1, 1)
    for x in (6.5, 121):
        w.up(box(x - 7, 27, x + 7, 51, .6), -.5, .6, area=False)
        w.paint(tri(x, 38, 2.6, x < 60), "9a1a14", wear=.1)
    w.decal(box(27, 26, 62, 41), lambda r, g, b: r + g + b > .95, "8e8b86", wear=.3, soften=.4)
    w.hole(box(26, 42.5, 104, 57, 1), 4, "070606", 2)
    w.up(below(7, 39, 64), .8, 1).up(below(49, 79, 64), 1.2, 1.2).up(below(80, 88, 60), 1.8, 1.4)
    w.vent(50, 78, 77, 106, 4, fill=.35, dark="050404")



def mesh(w, d, p, dark="0d0a09"):
    """Woven wire or punched sheet over a dark hole."""
    u, v = ((X + Y) * .7071) % p - p / 2, ((X - Y) * .7071) % p - p / 2
    holes = np.maximum(abs(u), abs(v)) - p * .33
    w.h -= .9 * inside(both(d, holes), .15)
    w.paint(both(d, holes), dark, .9, mat="cast", edge=False)
    w.edge(d)


def slot_drawer(w, x, y):
    """The reader with a dark slot, on two little feet."""
    w.up(box(x, y, x + 47, y + 15, 1), 2, 1.6)
    w.hole(box(x + 7, y + 5, x + 42.5, y + 9.5, .6), 3)
    for a in (x + 1.5, x + 43):
        w.up(box(a, y + 15, a + 3.5, y + 26, .8), 1.2, 1.2, area=False)
