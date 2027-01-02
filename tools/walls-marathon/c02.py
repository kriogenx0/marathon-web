"""Collection 2: the Pfhor's ships. Grown shell, set with lamps and black glass."""
import numpy as np

from wall import *
from parts import *

W = {}
wall = register(W)


def glow(w, x, y, r, colour="f4f2ea"):
    """A small bright lamp."""
    d = disc(x, y, r)
    w.dome(x, y, r, 1.2, colour, mat="glass")
    w.paint(d, colour, bare=0)
    w.light = np.maximum(w.light, inside(d))


def pod(w, x, y, rx, ry, colour="08080a", glint=.55):
    """Black glass bulging from a hollow in the shell."""
    w.up(grow(disc(x, y, rx, ry), 1.8), -1.2, 1.8, area=False)
    w.lens(x, y, rx, colour, None, ry=ry, glint=glint)


def socket(w, x, y, rx, ry, colour="070707"):
    """A hole with a swollen lip."""
    d = disc(x, y, rx, ry)
    w.up(less(grow(d, 2.4), d), 1.1, 1.2, area=False).hole(d, 5, colour, 2.5)


def veins(w, *lines, h=1.6, wide=3):
    """Round ridges along the lines."""
    for points in lines:
        d = path(points, wide)
        w.h += h * np.sqrt(np.clip(1 - (1 + d / (wide / 2)) ** 2, 0, 1)) * (d < 0)
        w.area(d)
        w.edge(d)


def cuts(w, *lines, depth=1.3, lit=None):
    d = either(*(path(p, .1) for p in lines))
    if lit:     # the edge that catches the light
        w.paint(either(*(path([(x + .9, y + .9) for x, y in p], 1) for p in lines)), lit, .75, wear=.08, edge=False)
    w.h += depth * np.sin(np.clip((d - .15) / 1.2, 0, 1) * np.pi / 2)
    w.edge(d)


def calm(w, k=.12):
    """For shapes taken straight from the picture: hardly any wander."""
    w.warp = [k * v for v in w.warp]


def framed(w, x0=3, y0=3, x1=124, y1=124):
    w.up(box(x0, y0, x1, y1, 2), 1.8, 2.5)


@wall(0, "hide", keep=1, tone=2.4)
def lit_slot(w):
    d = box(11, 7, 116, 21, 6.9)
    w.up(grow(d, 2), 1, 1.6, area=False).hole(d, 5, "0a0a0a", 3)
    for x in (28, 100):
        glow(w, x, 13.2, 1.7)
    w.up(box(27, 86.5, 104.5, 107, 1.2), 1.8, 1.5).up(box(29.5, 89, 102, 107, .8), -1.1, 1)
    w.up(box(27, 107, 104.5, 113, .8), -1.6, 2)


@wall(1, "hide", keep=.9)
def pearls(w):
    for x in (0, 32, 64, 96):
        w.dome(x, 26.5, 10, 4.5, mat="hide")
        w.lens(x, 27, 3.3, "0c0c0e", None, glint=.9)
    w.up(row(62, 66.5), 1.8, 1.8).seam(row(48.5, 48.7), .7, .8)
    for x in (0, 64):
        pod(w, x, 100, 15.3, 15.3, "0a0604", .25)
        w.ink = w.ink + (rgb("c4701c") * .8)[None, None] * (.8 * np.exp(-((((X - x + 64) % 128 - 64) + 9) ** 2 + (Y - 92.5) ** 2) / 9) * inside(disc(x, 100, 15.3)))[..., None]


@wall(2, "hide", keep=.9, tone=2)
def great_eye(w):
    w.emboss(2.6, 1, -grow(disc(62.5, 64, 27.5), 3))
    w.up(ring(62.5, 64, 31, 6), 1.8, 3, area=False)
    pod(w, 62.5, 64, 27.3, 27.3, "0b0603", .2)
    w.ink = w.ink + (rgb("c8741e") * .85)[None, None] * np.exp(-((X - 50) ** 2 + (Y - 52) ** 2) / 32)[..., None]


@wall(3, "hide", tone=2, rim=1.5)
def blue_shell(w):
    w.emboss(3, 1.1)
    veins(w, [(35.5, -5), (35.5, 133)], [(35.5, 1), (124, 1)], [(35.5, 33.5), (67, 33.5), (67, 50)], [(66, 74), (66, 96), (111.5, 96), (111.5, 17.5), (132, 17.5)], [(.7, -5), (.7, 133)], h=2)
    w.up(both(ring(66, 64, 18, 5), (X - 66) + (Y - 64) - 8), 1.6, 1.5)
    pod(w, 67, 64, 13.3, 13.3, glint=.9)
    for y in (30, 90):
        d = smooth_path([(13.5, y - 15), (10.5, y - 4), (9, y + 12)], 4)
        w.up(grow(d, 1.5), -1.6, 1.6, area=False).up(d, 3.5, 2)


@wall(5, "rock", tone=2.4, keep=.8, rim=1.4)
def shrine(w):
    w.emboss(2, 1)
    veins(w, [(28, 27), (50, 27), (50, 74), (82, 74), (82, 27), (103, 27)], [(-3, 90.5), (15, 90.5), (15, 75)], [(131, 90.5), (115, 90.5), (115, 75)], h=2.6, wide=5.4)
    socket(w, 66, 47, 5.6, 13)
    glow(w, 66, 62, 2, "b9bccb")
    low = row(90, 129)
    ball = both(disc(66, 129, 31), low)
    w.up(both(less(disc(66, 129, 34), disc(66, 129, 31)), low), 1.5, 1.5, area=False)
    w.photo(ball, gain=1.05)
    w.h += 8 * np.sqrt(np.clip(1 - ((X - 66) / 31) ** 2 - ((Y - 129) / 31) ** 2, 0, 1)) * inside(low)


@wall(6, "rock", tone=3, keep=.35, rim=.5)
def carving(w):
    calm(w, .5)
    outer = poly((5, 2), (125, 2), (125, 60), (87, 60), (87, 39), (5, 39))
    inner = poly((12, 9), (117, 9), (117, 54), (94, 54), (94, 32), (12, 32))
    w.up(outer, 3, 4).up(inner, -2.6, 2.4)
    w.up(box(4, 46, 78, 124, 1), 3, 4).up(box(14, 58, 67, 117, .8), -2.6, 2.4)
    w.up(box(82, 62, 125, 124, 1), 3, 4).up(box(93, 67, 112, 116, .8), -2.8, 2.4)
    mark = w.pick(lambda r, g, b: r < .36, .6, .25, either(grow(inner, -3.4), box(17, 62, 63, 112)))
    w.up(mark, -2.2, 1.3, area=False).paint(mark, "2e1d1b", .7, edge=False)
    w.emboss(2.2, .8, box(17, 62, 63, 112))


@wall(7, "hide", tone=3, rim=1.2)
def magenta_plates(w):
    for b in ((1, 1, 60.5, 84), (1, 87.5, 60.5, 127.5), (63, 1, 89.5, 127.5), (93, 1, 127.5, 28.5), (93, 31.5, 127.5, 127.5)):
        d = box(*b, 1)
        w.up(d, 2, 1.8)
        # Bungie's bright lines along the top and the right-hand side.
        line = either(box(b[0] + .6, b[1] + .6, b[2] - .6, b[1] + 2.1, .4), box(b[2] - 2.1, b[1] + .6, b[2] - .6, b[3] - .6, .4))
        w.paint(line, "b4007a", .95, wear=.06, mat="gloss")
        w.light = np.maximum(w.light, .75 * inside(line))
    w.emboss(5, .8, either(box(2, 89, 59, 126), box(94, 2, 126, 27)))


@wall(8, "cast", tone=2, drip=0)
def city(w):
    w.emboss(2, .9)
    rng = np.random.default_rng(8)
    for _ in range(70):
        x, y = rng.uniform(0, 128, 2)
        a, b = rng.uniform(2, 11), rng.uniform(1.5, 6)
        if not 49 < y < 76:
            w.up(box(x - a / 2, y - b / 2, x + a / 2, y + b / 2, .3), rng.choice([-1, .9, 1.3]), .5, area=False)
    veins(w, [(-5, 54), (133, 54)], [(-5, 71), (133, 71)], h=1.8, wide=2.4)
    veins(w, *[[(x, 57), (x, 68)] for x in (3, 10, 50.5, 58, 98, 105, 120)], h=1.5, wide=2.2)
    lit = w.pick(lambda r, g, b: r > .72, .28, 0, need=.4)
    w.photo(lit, gain=1.1, light=1)


def _claws(w):
    framed(w)
    for k in range(5):
        y = 14.5 + 6.2 * k
        w.up(path([(58.5, y), (67, y + .8), (74.5, y - .6)], 2), 1.3, .9, area=False)
        w.seam(path([(58.5, y + 1.8), (74.5, y + 1.4)], .5), .8, .8)
    for x in (9.5, 26, 65, 82.5, 101):
        # A slit that opens downwards, and the talon bent over its left side.
        wide = 4.6 * np.sqrt(np.clip((Y - 67) / 17, 0, 1))
        slit = np.maximum(abs(X - x - .6) - wide, np.maximum(67 - Y, Y - 91))
        w.h -= 4 * step(.3, -2.5, slit) * step(92, 84, Y)
        w.paint(slit, "08080a", step(91, 80, Y), edge=False)
        w.edge(slit)
        bend = x - 1.6 - 3.6 * np.clip((Y - 57) / 34, 0, 1) ** .7
        half = 1.9 * np.maximum(np.sin(np.clip((Y - 56) / 36, 0, 1) * np.pi), 0) ** .6
        w.h += 2.8 * np.sqrt(np.clip(1 - ((X - bend) / np.maximum(half, .05)) ** 2, 0, 1)) * (half > .1)
        w.edge(abs(X - bend) - half + 9 * (half < .1))
    for points in ([(37, 3), (46, 12), (57, 17)], [(22, 36), (28, 43)], [(101, 50), (100, 64)], [(40, 100), (38, 112), (42, 124)], [(72, 101), (78, 112)]):
        w.seam(smooth_path(points, .1), .6, .5)


@wall(9, "hide", keep=1)
def claws(w):
    _claws(w)


@wall(29, "hide", keep=1)
def claws_and_vent(w):
    for x in (10.5, 15, 19.6):
        w.hole(box(x - 1.5, 7, x + 1.5, 36, 1), 3, "060607", .8)
    _claws(w)
    w.up(less(disc(92.5, 111.5, 22.5, 7), disc(93, 111.5, 17.5, 4.4)), 2, 1.5, area=False)
    w.hole(disc(93, 111.5, 17.5, 4.4), 4, "0a0a0b", 1.5)


@wall(10, "hide", tone=2.4, keep=.85)
def alcove(w):
    w.hole(np.maximum(col(49, 77), Y - 13), 3, "1d1211", 1.5)
    mouth = poly(*[(65 - 31 * np.cos(t), 76 - 43 * np.sin(t)) for t in np.linspace(0, np.pi, 24)], (95, 92), (89, 109), (41, 109), (35, 92))
    w.up(both(less(grow(mouth, 3), mouth), row(20, 111)), 1.8, 1.8, area=False)
    w.up(mouth, -4, 2.5, area=False).photo(mouth, gain=1.15)
    w.emboss(6, .8, grow(mouth, -2))
    for y in (21.8, 25.2):
        w.lamp(box(54, y - 1.2, 74, y + 1.2, .6), "f6efe9", frame=False)
    for x, y in ((17.5, 76), (111, 73)):
        w.dome(x, y, 5.4, 4, "8d8a62", mat="hide", ry=4.6)
    w.up(row(112, 120.5), 2.2, 2)


@wall(11, "rock", tone=2.4)
def rose_slabs(w):
    cuts(w, [(36.5, 0), (36.5, 128)], [(36.5, 21), (79, 58)], [(0, 56), (36.5, 82)], [(36.5, 58), (128, 58)], [(106, 0), (106, 58)], [(79, 73), (128, 101)], [(79, 73), (79, 128)], depth=1.6)


@wall(12, "hide", tone=2.4)
def green_ribs(w):
    for k in range(4):
        x = 32 * k
        w.up(col(x + .5, x + 4.5), 2.6, 2).up(col(x + 5, x + 27.5), 1, 2).seam(col(x + 29.5, x + 30), 1.4, 2)
        for y in (20, 100):
            socket(w, x + 15, y, 7.6, 17)
            w.dome(x + 14.8, y + 18.5, 4.4, 3.4, "4c8150", mat="gloss")


@wall(13, "steel", tone=2.6)
def chrome_studs(w):
    for k in range(4):
        x = 32 * k
        w.up(col(x + .5, x + 4), 2.6, 1.8).seam(col(x + 31, x + 31.4), 1.4, 1.6)
        for y in (23, 64.5, 107):
            w.up(grow(disc(x + 14.3, y, 8, 15), 1.2), -1, 1.2, area=False)
            w.dome(x + 14.3, y, 8, 3, "a9a9ad", ry=15)
            w.dome(x + 14.3, y + .6, 4.6, 2.2, "dadadc", mat="gloss", ry=10)


@wall(14, "rock", tone=2.6, keep=.7)
def mossy_drain(w):
    w.up(box(4, 4, 124, 123, .8), -2.4, 2)
    w.up(disc(63, 62.5, 42.5), 2.6, 5).up(disc(63, 62.5, 22.5), -3.4, 3)
    w.up(both(disc(63, 62.5, 21.5), row(56.5, 68)), 2.4, 2)
    moss = w.pick(lambda r, g, b: g > r + .06, .7, 1.1, need=.42)
    tuft = noise(w.n(51), 20, 160, .8)
    w.h += (1.1 + .35 * tuft) * np.clip(-moss / 1.2, 0, 1)
    w.paint(moss, rgb("27511f") * (1 + .2 * tuft)[..., None] * (.75 + .5 * inside(grow(moss, -.8)))[..., None], mat="cast", bare=.4)


@wall(15, "hide", keep=1, tone=2)
def three_lamps(w):
    for x in (19.5, 63.5, 109):
        socket(w, x, 33, 8.6, 22.5)
        glow(w, x, 53, 2.5)


@wall(16, "gloss", tone=.7, keep=.9, rim=0, drip=0)
def folds(w):
    calm(w)
    w.emboss(4, .7)


@wall(17, "hide", tone=2, keep=.8)
def amber_console(w):
    w.up(box(5, 6, 122, 87, 2), 2.4, 3)
    veins(w, [(16, 36), (16, 8.8), (91, 8.8), (106, 14)], [(26, 118), (26, 123), (45, 123), (52, 111)], [(67, 118), (67, 123), (87, 123), (95, 111)], [(112, 118), (112, 131)], h=1, wide=1.3)
    w.up(disc(69, 30, 37, 14), -1.5, 3, area=False)
    pod(w, 68.5, 29.5, 29.5, 10, glint=.8)
    pod(w, 49, 64, 12.3, 12.3, glint=.9)
    hollow = poly((75, 56), (88, 58), (102, 51), (104, 69), (90, 67), (82, 68))
    w.up(both(grow(hollow, 9), -grow(hollow, 4)), 1.8, 2, area=False).up(grow(hollow, 1.5), -1.5, 1.5, area=False)
    w.photo(hollow, gain=1.05).up(hollow, 2.5, 3, area=False)
    for y in (42.5, 54, 65.5, 77):
        pod(w, 16.5, y, 4.3, 4.3, "4c0a3c", .7)
    pod(w, 111.5, 16.5, 4.3, 4.3, glint=.9)
    for x in (26, 67.5, 112.5):
        pod(w, x, 110, 10.3, 10.3, glint=.8)
        w.paint(ring(x + .5, 110.5, 4.6, .9), "5a1040", .8, mat="glass", bare=0)


@wall(18, "cast", tone=2.2)
def amber_lamps(w):
    for x in (0, 65):
        for b in ((x + 1.5, 1.5, x + 60, 63), (x + 1.5, 69.5, x + 60, 125)):
            w.up(box(*b, 1), 2, 2)
        for y0 in (9, 100):
            w.up(box(x + 8, y0 - 3, x + 54.5, y0 + 23.5, 1), 1.2, 1)
            d = box(x + 11, y0, x + 51, y0 + 20, 1.5)
            sheen = np.clip(1.12 - .3 * ((X - x - 11) / 40 + (Y - y0) / 20) / 2, 0, 1.2)
            w.lamp(d, "e3b878", frame=False).paint(d, rgb("f0c486") * sheen[..., None], .75, bare=.1)
            w.light = np.maximum(w.light, inside(d))
        w.vent(x + 16.5, 40, x + 26, 57, 5, across=False, dark="120a07")
        w.vent(x + 42, 74, x + 51.5, 91, 5, across=False, dark="120a07")


@wall(19, "hide", keep=1, tone=2)
def green_lamp(w):
    socket(w, 65, 99.5, 9.6, 23)
    glow(w, 65, 80, 3.3)


@wall(20, "hide", tone=1.6, keep=.9)
def magenta_eye(w):
    w.emboss(3.2, 1, -disc(66.5, 62, 31, 16))
    w.up(row(61, 65.5), -2, 1.8).up(row(66, 71), 1.8, 1.8)
    pod(w, 66.5, 62, 28, 13, glint=.9)


@wall(21, "rock", tone=2)
def green_slabs(w):
    w.up(box(1.5, 1.5, 62.5, 60, 1), 2.6, 2.6).up(box(1.5, 63.5, 62.5, 125, 1), 2.6, 2.6)
    w.up(poly((66.5, 1.5), (95, 1.5), (95, 76), (122, 125), (66.5, 125)), 2.6, 2.6)
    w.up(poly((98, 1.5), (126, 1.5), (126, 122), (98, 74)), 2.6, 2.6)


@wall(22, "hide", tone=1.8, keep=.75)
def rose_console(w):
    framed(w, 2, 2, 125, 125)
    cuts(w, [(62.5, 3), (62.5, 18)], [(112, 36.5), (125, 36.5)], [(25, 48), (25, 62)], [(2, 108.5), (32, 108.5)], [(2, 117), (32, 117)], [(32, 99), (32, 125)], [(57, 117), (122, 117)], depth=.9)
    w.up(disc(64.5, 37, 47.5, 18.5), 1.8, 2).paint(disc(64.5, 37, 47.5, 18.5), "6f4f4b", .75)
    eye_ = disc(64.5, 37, 38.7, 13.6)
    w.lens(64.5, 37, 38.7, "060506", None, ry=13.6, glint=.5)
    text = w.pick(lambda r, g, b: (r > .35) & (g < .15), .35, 0, eye_, .4)
    w.paint(text, "d01414", mat="glass", bare=0)
    w.light = np.maximum(w.light, inside(text))
    for points in ([(20, 76), (27, 65), (50, 67), (66, 62), (92, 63), (107, 75)], [(18, 88), (40, 81.5), (58, 83.5), (70, 94), (84, 100)]):
        d = smooth_path(points, 6)
        w.up(d, -3, 2.6, area=False).paint(grow(d, -.8), "2a191a", .85)
    for x, y in ((27, 67), (35, 67), (31, 71), (40.5, 69.5), (36.5, 72.5), (28, 75), (30, 87.5), (35.5, 86.5), (41.5, 85), (25, 89.5)):
        w.dome(x, y, 1.9, 1.6, "c41712", mat="gloss")
    for x, y in ((22.5, 76), (19.5, 88.5), (71, 97.5), (76.5, 99.5), (82.5, 100), (92.5, 71), (87.5, 73.5), (98, 74), (81.5, 76.5), (87, 78.5), (92.5, 76.5), (97.5, 78.5), (92, 81.5), (103.5, 75.5)):
        w.dome(x, y, 1.8, 1.6, "4a2fc0", mat="gloss")
    for x, y in ((69, 68), (79, 66), (79, 70.5), (31, 92.5), (42, 92), (49, 87.5)):
        w.dome(x, y, 4.6, 1.8, "3a20a4", mat="gloss", ry=1.5)
    pod(w, 105.5, 99, 11.8, 11.8, glint=.8)
    for r in (3.5, 6.5):
        w.paint(ring(105.5, 99, r, .8), "6a1450", .8, mat="glass", bare=0)
    w.up(poly((5, 8), (27, 7), (20, 24), (12, 36), (6, 24)), -2, 1.8, area=False)
    for k in range(3):
        tube = smooth_path([(8.5 + 4 * k, 9.5), (8.8 + 3.8 * k, 19), (9.5 + 3 * k, 27)], 2.6)
        w.up(tube, 2.4, 1.3, area=False).paint(tube, rgb("7d1018") * step(8, 15, Y)[..., None] + rgb("c9b8b0") * step(15, 8, Y)[..., None], mat="gloss")


@wall(23, "hide", tone=2, keep=.8)
def tank(w):
    framed(w)
    d = disc(66.5, 64, 24, 59)
    w.up(less(grow(d, 3), d), 2, 1.8, area=False)
    w.lens(66.5, 64, 24, "050506", None, ry=59, glint=.45)
    w.photo(d, gain=1.1)
    for x, y in ((9.5, 9), (18.5, 12.5), (119.5, 9), (110.5, 16), (9.5, 118.5), (118.5, 118.5)):
        socket(w, x, y, 2.9, 2.9)
    for x, y in ((19.5, 41.5), (20, 55.5), (106.5, 41.5), (107, 55.5)):
        w.h += 3.4 * np.sqrt(np.clip(1 - ((X - x) / 13.5) ** 2 - ((Y - y) / 4.4) ** 2, 0, 1))
        w.edge(disc(x, y, 13.5, 4.4))
    w.hole(disc(22, 78.5, 7.3), 3, "0a0d0a", 2).dome(20.8, 78.5, 4.8, 4, "b3120e", mat="gloss")


@wall(24, "hide", tone=.9, keep=.85, rim=0)
def swollen(w):
    calm(w)
    w.emboss(7, 1.2)


@wall(25, "hide", tone=2.4)
def gills(w):
    w.up(row(0, 14), 1.4, 2)
    for x in (23.5, 103):
        for k in range(7):
            y = 24 + 14.2 * k
            r = np.sqrt(np.clip(1 - ((X - x) / 21.5) ** 2 - ((Y - y) / 5.6) ** 2, 0, 1))
            w.h += 4.2 * r
            w.edge(disc(x, y, 21.5, 5.6))
    w.up(box(49.5, 15.5, 77.5, 123.5, 1), 1.6, 1.4).up(box(52, 18, 75, 120, .8), -2, 1)
    for x in (55.5, 61, 66.5, 72):
        w.h += 2 * np.sqrt(np.clip(1 - ((X - x) / 2.2) ** 2, 0, 1)) * inside(row(19, 119), .5)
        w.edge(box(x - 2.2, 19, x + 2.2, 119))


@wall(26, "hide", tone=2, keep=.8)
def veined(w):
    for points in ([(23, -5), (23, 16), (40, 42), (41, 88), (23, 106), (23, 133)], [(74, -5), (67, 20), (67, 100), (79, 122), (88, 133)],
                   [(104, 20), (97, 42), (100, 55), (90, 76), (92, 95), (112, 112)], [(104, 28), (116, 46), (104, 62), (113, 84), (109, 106)], [(41, 96), (62, 106)]):
        d = smooth_path(points, 6)
        w.h += 2.6 * np.sqrt(np.clip(1 - (1 + d / 3) ** 2, 0, 1)) * (d < 0)
        w.edge(d)
    for y in (44, 71):
        w.dome(17, y, 9.5, 6, mat="hide")
        w.hole(disc(17.5, y + 1, 3.9), 4, "170e0d", 1.4)


@wall(27, "hide", tone=2.2, keep=.9)
def egg(w):
    framed(w, 2, 2, 125, 125)
    w.up(disc(63, 33, 14.5, 28), -3, 3, area=False).paint(both(disc(63, 33, 14, 27.5), Y - 50), "1f1208", .6)
    w.dome(62.5, 42, 12, 7, "a8703a", mat="hide", ry=22)


@wall(28, "rock", tone=2.2, rim=2)
def amber_slabs(w):
    cuts(w, [(25.5, 128), (25.5, 20), (58, 0)], [(0, 13), (25.5, 34)], [(25.5, 35), (46.5, 35)], [(46.5, 10), (46.5, 70)], [(46.5, 22), (128, 22)], [(85.5, 22), (85.5, 70)],
         [(100.5, 0), (100.5, 22)], [(46.5, 70), (128, 70)], [(96, 70), (48, 127.5)], [(66, 107), (128, 107)], [(0, 52), (25.5, 52)], [(0, 93), (25.5, 93)], depth=1.6, lit="a9692c")
