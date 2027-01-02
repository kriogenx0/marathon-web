"""Collection 19: Defend THIS!, Shake Before Using, Habe Quiddam, Ingue Ferroque and others."""
import numpy as np

from wall import *
from parts import *

W = {}
wall = register(W)


@wall(0, "paint")
def drawers(w):
    for y0, y1, k, l in ((1, 39, 12, 7), (46.5, 79, 56.5, 52), (86, 123.5, 96.5, 92)):
        w.up(box(1, y0, 123, y1, 1.2), 2.6, 3)
        w.up(disc(11.5, k, 5.5), -.8, .8, area=False).dome(11.5, k, 3.8, 3, "3a3b3f")
        w.up(box(80, l, 120.5, l + 10.5, .6), -1.4, 1)
        w.sticker(box(83, l + 2, 104, l + 8.5), "c9c8bd", wear=.35)
        for i in range(2):
            w.paint(box(85, l + 3.6 + 2 * i, 101 - 5 * i, l + 4.5 + 2 * i, .1), "4a4a48", .8)
        w.paint(tri(114, l + 5.5, 2), RED, wear=.1)


def _hatch(w):
    w.seam(box(34.5, 5, 92, 95.5, .8), .9, .8)
    w.up(box(34.5, 5, 92, 95.5, .8), .5, 1)
    w.up(path([(14, 34), (14, 8.5), (23, 8.5)], 3.6), 2, 1.7)
    w.up(row(98, 105), 1.8, 1.6).up(row(105, 115), .7, .8).up(row(115, 121), -1.8, 1.2)
    w.stripes(box(3, 106, 59.5, 114.5, .2), "b9b7b0", "7c1310", wear=.3, fit=(5, 107, 57, 114))
    w.stripes(box(67, 106, 124, 114.5, .2), "b9b7b0", "7c1310", wear=.3, fit=(69, 107, 121, 114))
    w.dents((104, 13, 1.3), (108, 17, 1), (101, 19, .9), (106, 23, 1.2), (110, 12, .8), (15, 82, 1.1), (19, 87, 1.2), (13, 89, .9), (21, 81, .8), depth=.9)
    w.bolt((38, 9), (88.5, 9), (38, 91.5), (88.5, 91.5), r=1, colour=None)


@wall(1, "cast")
def rose_hatch(w):
    _hatch(w)


@wall(24, "cast")
def rose_hatch_screen(w):
    _hatch(w)
    w.up(box(41, 19.5, 84.5, 52.5, .8), 1.6, 1.4).paint(box(41, 19.5, 84.5, 52.5, .8), "2b2725", mat="gloss")
    w.display(43.5, 22, 82, 50)
    w.up(box(57.5, 53.5, 67.5, 64.5, .6), 1, .8).dome(62.5, 59, 2.9, 1.8, "4b4340")


@wall(2, "paint", tone=2.4)
def blue_grille(w):
    w.up(row(5.5, 14), 1.6, 2).up(row(74, 82), -2, 1.6).up(row(83, 91), 1.5, 2).up(row(106, 114), -1.8, 1.4)
    w.up(box(34, 11, 39.5, 77, 1), 2, 1.6)
    w.up(box(51.5, 23.5, 118.5, 70, .8), 1.6, 1.3).up(box(55, 27, 114.5, 66.5, .5), -1.8, .9)
    mesh(w, box(55.8, 27.8, 113.8, 65.8, .4), 2.2)
    w.vent(36.5, 93, 60, 104, 6, across=False)
    w.seam(row(121, 121.2), .7, .6)
    w.dents((12, 20, 1.4), (17, 25, 1.2), (21, 19, 1.2), (21, 53, 1.8), (9, 62, 1.8), (16, 62, 1.8), depth=.7)
    w.rust(either(disc(44, 19, 2), disc(109, 97, 1.5), disc(62, 117, 2), disc(88, 99, 2)), .6)


@wall(3, "paint")
def rose_slots(w):
    bulkhead(w)
    w.vent(7, 9, 30.5, 24.5, 8, across=False, dark="1d1614")
    w.vent(79, 89, 102, 105, 8, across=False, dark="1d1614")
    w.up(box(4, 40.5, 65.5, 78, .8), 1.4, 1.4)
    slot_drawer(w, 11.5, 51)


@wall(4, "steel", tone=3, gain=1.05)
def beam(w):
    w.up(row(0, 14), 1.4, 1.4).up(row(113, 128), 1.4, 1.4)
    for y0, y1 in ((15, 25), (102, 112)):
        w.h += 3.6 * np.sqrt(np.clip(1 - ((Y - (y0 + y1) / 2) / 5) ** 2, 0, 1))
        w.area(row(y0, y1))
        shade = 1 - .35 * (Y - (y0 + y1) / 2) / 5
        w.paint(row(y0, y1), rgb("7a1710") * shade[..., None], mat="gloss", wear=.12)
    near = np.full_like(X, 99)
    for x0 in (6, 53.5, 97.5):
        w.up(box(x0, 27, x0 + 18, 101, .8), 1.8, 1.4).up(box(x0 + 3, 30, x0 + 14, 98, .6), -1.2, 1)
        for x in (x0 + 1, x0 + 17):
            near = np.minimum(near, abs(X - x))
    away = abs(Y - 62.5)
    flicker = 1.1 * noise(w.n(5), 2, 40, 1.2, stretch=(2.5, .6))
    reach = 17 + 9 * np.exp(-near / 1.3) + flicker
    for at, colour in ((1.0, "d8330a"), (.78, "ff7a0c"), (.5, "ffc51e"), (.28, "fff0a0")):
        m = step(at * reach + 1.5, at * reach - 2.5, away)
        w.ink = w.ink * (1 - m[..., None]) + rgb(colour) * m[..., None]
        w.a = np.maximum(w.a, m)
        w.light = np.maximum(w.light, m)
    w.h *= 1 - w.light
    spill = np.exp(-np.maximum(away - reach, 0) / 9) * (1 - w.a) * .5
    w.ink = w.ink * (w.a / np.maximum(w.a + spill * (1 - w.a), 1e-4))[..., None] + rgb("b5521c") * (spill / np.maximum(w.a + spill, 1e-4))[..., None]
    w.a = w.a + spill * (1 - w.a)
    w.r = w.r * (1 - w.light) + w.light


@wall(5, "concrete", tone=2.4, drip=0, rim=1.6)
def grey_tiles(w):
    tiles(w, [0, 32.5, 64.5, 96.8], [0, 32, 63.8, 96.8], .9)
    w.dents((24, 11, 1.5), (25, 26, 1.5), (81, 13, 1.2), (90, 72, 1.6), (72, 89, 1.8), depth=.5)


@wall(6, "steel", tone=2, keep=.9)
def weathered(w):
    w.up(box(9.5, 10, 126, 117, 1.5), -1, 2).up(box(61.5, 30, 126, 117, 1), .6, 1).up(box(89, 41, 111, 99, .8), -.6, .9)
    w.vent(12, 12, 18, 31, 7, dark="2c1712", fill=.45)
    w.bolt((5, 5), (64, 5), (122, 6), (5, 66), (122, 65), (5, 122), (64, 122), (122, 121), r=1.6)
    w.rust(w.pick(lambda r, g, b: r > g + .12, 1, 1.6, need=.45), .6)


@wall(7, "steel", drip=0)
def grating(w):
    grate(w, -1)


@wall(8, "cast", tone=2.4)
def green_machine(w):
    for x0, x1 in ((3, 35), (91, 121)):
        w.up(box(x0, -8, x1, 6, .8), 1.2, 1.2)
    w.up(row(7, 15), -2, 1.5).up(row(121.5, 129), 1.6, 1.6)
    big = less(box(24, 17.5, 121, 120, 1.2), box(53.5, 64, 132, 124, 1))
    w.up(big, 2.4, 2.6)
    w.up(box(58.5, 71, 109, 119, 1), 2.4, 2.8)
    w.up(box(91, 27, 119, 57, .8), -1.4, 1.2)
    for x, y, r in ((105, 41.5, 5.4), (39, 86, 4.6), (39, 104.5, 4.6)):
        w.lens(x, y, r, "0c0f0d", "33503a", glint=.9)
    w.dents(*[(52 + a, 38 + b, .9) for a, b in ((0, 0), (5, 3), (-4, 4), (8, -4), (3, -6), (11, 5), (-2, 9), (6, 9))],
            *[(86 + a, 92 + b, 1) for a, b in ((0, 0), (5, 4), (-6, 3), (7, -6), (-3, -7), (3, 11), (11, 2), (-8, 11), (9, 12))], depth=1)


@wall(9, "steel")
def ribbed_lights(w):
    for k in range(4):
        y = 31.4 * k
        w.up(box(.5, y + .8, 127.5, y + 30.6, .8), 1, .9)
        lamps(w, [(27, 103)], [(y + 4.5, y + 12), (y + 18, y + 26)], "eeede8")
        for x in (15.5, 115.5):
            w.up(disc(x, y + 15, 9.6), -2.4, 5.5).lens(x, y + 15, 4, "101010", "4a4a4a")


@wall(10, "rock", tone=2.2, rim=1.4)
def white_rock(w):
    line = either(seg(25.5, 0, 25.5, 14, .1), seg(0, 14, 55, 14, .1), seg(55, 14, 55, 36, .1), seg(25.5, 50, 128, 2, .1), seg(25.5, 50, 25.5, 128, .1),
                  seg(55, 14, 77, 0, .1), seg(77.5, 27, 77.5, 128, .1), seg(77.5, 77, 128, 77, .1), seg(0, 77, 25.5, 77, .1))
    w.h += 1.6 * np.sin(np.clip((line - .2) / 1.4, 0, 1) * np.pi / 2)
    w.edge(line)
    w.rust(w.pick(lambda r, g, b: r > g + .1, .9, 1, need=.3), .6, "8a5a42")
    w.dents((12, 104, 2.6), depth=.8)


def _tube(w, y0, y1, h=5):
    c, r = (y0 + y1) / 2, (y1 - y0) / 2
    w.h += h * np.sqrt(np.clip(1 - ((Y - c + 64) % 128 - 64) ** 2 / r ** 2, 0, 1))
    w.edge(row(y0, y1))
    w.area(row(y0, y1))


def _lower(w):
    """The lower half that two of these walls share."""
    w.up(row(62, 78), .8, .8)
    w.hole(disc(64.5, 70.5, 4.6), 2.5, "1c1b1a", 1)
    w.up(row(78, 84), 1.4, 1.2)
    w.stripes(row(94.5, 108.5), wear=.34, fit=(2, 95, 126, 108))
    w.up(row(109, 114), -1.6, 1.3).up(row(114, 128), .6, .9)
    w.rust(w.pick(lambda r, g, b: (r > g + .1) & (r < .62), 1, 1.2, both(row(114, 128), row(112, 129))), .75, "7c4c3c")


@wall(11, "steel", gain=1.05)
def piped_wall(w):
    _tube(w, 0, 13), _tube(w, 41, 56)
    w.up(row(14, 18), -1, 1).up(row(57, 61), -1.2, 1)
    w.stripes(box(25, 25.5, 121, 40, .2), wear=.3, fit=(30, 27, 118, 38))
    w.vent(3.5, 66, 39.5, 77, 2)
    _lower(w)


@wall(18, "steel", gain=1.05)
def windowed_wall(w):
    w.up(box(88, 3.5, 176.5, 39, 3), -2.6, 1.2).area(box(89, 4.5, 175.5, 38, 3))
    w.made_of("glass", box(89, 4.5, 175.5, 38, 3))
    _tube(w, 41, 53), w.up(row(55, 61), -1.2, 1.2)
    _lower(w)


@wall(12, "paint")
def valve_bay(w):
    w.up(row(0, 6.5), 1.8, 1.6)
    w.up(box(32.5, 7, 95.5, 47.5, .8), 1.4, 1.2).up(box(38, 9.5, 90, 44.5, .5), -4, 1.2)
    w.paint(box(38.5, 10, 89.5, 44), "0c0b0b", mat="cast")
    for y in (15, 25, 34.5):
        d = box(40, y - 3, 89.3, y + 3, .6)
        k = np.sqrt(np.clip(1 - ((Y - y) / 3) ** 2, 0, 1))
        w.h += 3 * k * inside(d)
        w.paint(d, rgb("7b7c7e") * (.45 + .75 * step(3, -2.6, Y - y))[..., None], mat="steel")
        w.paint(both(d, box(47, y - 3, 53.5, y + 3)), "8a1a12", wear=.2)
    for x0 in (20.5, 97):
        w.stripes(box(x0, 7.5, x0 + 9, 45.5, .2), wear=.25, fit=(int(x0 + 1), 9, int(x0 + 8), 44))
    w.up(row(48, 54), -2.2, 1.4).up(box(2, 56.5, 125.5, 123, .8), .9, .9)
    w.up(box(5, 61.5, 18.5, 120, .6), .7, .7).hole(box(6.8, 63.5, 16.8, 118, .5), 2.4, "232628")
    w.up(disc(64, 90, 24), 1.6, 1.4).up(disc(64, 90, 12.3), -2.4, 1.6)
    w.up(box(52, 86.5, 76, 90.5, .8), 2.6, 1.4)


@wall(13, "cast", tone=2.2, keep=.7)
def ember_wall(w):
    w.up(row(5, 13), 2, 2.4).up(row(27, 32), -2, 1.4).up(row(60, 64.5), 1.8, 1.8).up(row(108, 114.5), -2, 1.5)
    w.seam(box(70, 36.5, 83, 58.5, .5), .7, .6)
    w.seam(box(3, 67.5, 68, 107, 1), 1.2, .9).up(box(5, 69, 66, 105, 1.5), 2.2, 4)
    w.hole(box(11, 80, 16, 96, .5), 2.5, "1f0f08").paint(tri(20.5, 88, 2), RED, wear=.1)
    w.dents((69, 19, 2), (89, 20, 2.2), (96.5, 76, 1.8), (106, 86, 1.8), (90, 91, 2), (88, 97, 1.6), (108, 44, 1.6), (113, 51, 1.6), depth=.9)


@wall(14, "paint", tone=2, drip=.3)
def dark_plate(w):
    w.up(box(7, 5, 122.5, 120, 1), -1.3, 1.6)
    w.vent(11.5, 97.5, 48.5, 117, 4, dark="0d0d0a")
    w.dents((70, 40, 1.3), (26, 51, 1.4), (103, 46, 1.2), (57, 56, 1.3), (87, 78, 1.8), depth=.6)
    w.bolt((11, 9), (118, 9), (118, 116), r=1.2, colour=None)


@wall(15, "paint")
def biohazard(w):
    w.up(box(103, -40, 146, 168, 1), 2, 2).up(col(18.5, 24), -1.6, 1.3).up(col(99, 102.5), -1.2, 1)
    w.up(box(36.5, 9.5, 91, 62, .8), 1.4, 1.4).up(box(39.5, 12, 87, 58.5, .5), -1.2, .8)
    w.paint(box(39.5, 12, 87, 58.5, .5), "111111", mat="gloss")
    cx, cy = 63, 37
    sign_ = np.full_like(X, 99)
    for a in (-90, 30, 150):
        c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
        x, y = cx + 11.2 * c, cy + 11.2 * s
        crescent = less(disc(x, y, 10.3), disc(x + 1.7 * c, y + 1.7 * s, 7.9))
        crescent = less(crescent, both(seg(x, y, x + 14 * c, y + 14 * s, 4), -disc(x, y, 7)))
        sign_ = either(sign_, crescent)
    sign_ = either(less(sign_, disc(cx, cy, 2.3)), ring(cx, cy, 7, 1.8))
    w.paint(sign_, "c01a14", wear=.1, mat="gloss")
    for t, x0, y0, x1, y1 in (("WARNING", 37.5, 67, 67.5, 72), ("AUTHORIZED", 39.5, 75.5, 67, 78.7), ("PERSONNEL", 41, 81, 66, 84.2), ("ONLY", 44, 86.5, 60, 90.5)):
        w.write(t, x0, y0, x1, y1, "a81d16", wear=.18)
    w.up(box(73, 65.5, 99, 92.5, .8), 1.8, 1.4).paint(box(74, 66.5, 98, 91.5, .6), "a9a8a4", mat="gloss")
    w.display(76.5, 69.5, 95, 80.5)
    for i in range(6):
        for j in range(2):
            k = box(77.5 + i * 2.95, 83.3 + j * 3, 79.8 + i * 2.95, 85.6 + j * 3, .3)
            w.up(k, .5, .5, area=False).paint(k, "b0201a" if j and i < 2 else "d4d2ca", mat="gloss")
    w.up(box(26, 104, 100.5, 124.5, .8), 1.4, 1.3).hole(box(30, 107, 97, 121, .6), 3.5, "0e0e0e", 1.6)


@wall(16, "steel")
def medical(w):
    for y in (0, 64):
        cabinet(w, y, ((9, 18, 22, 52),) if y == 0 else ())
        w.up(box(41, y + 13, 87, y + 53, .8), -1, 1.5)
        for b in (box(46.5, y + 21.5, 57.5, y + 25.5, .2), box(50, y + 18, 54, y + 29, .2)):
            w.paint(b, "7e1612", wear=.2)
        w.sticker(box(60, y + 19, 82.5, y + 29.5), "c7c5bb", wear=.25)
        for i in range(3):
            w.paint(box(62, y + 21 + 2.6 * i, 80 - 5 * i, y + 22 + 2.6 * i, .1), "4b4a47", .8)
        w.up(box(101, y + 5.5, 121.5, y + 59, .8), 1.4, 1)
        w.display(106, y + 11, 117, y + 27.5)
        w.vent(104, y + 30.5, 119, y + 57, 8, fill=.45)
        w.rust(seg(14, y + 55, 14, y + 59, 7), .6)
    w.up(box(6, 78.5, 25.5, 119, .8), 1.4, 1)
    for y0 in (81.5, 106.5):
        w.vent(8.5, y0, 23.5, y0 + 10, 6, across=False)
    w.up(disc(16, 99, 5), -1.4, 2.5)


@wall(17, "paint")
def chevrons(w):
    w.stripes(col(0, 60), "1f2290", "c4c3bd", wear=.16, fit=(2, 53, 58, 103), chevron=32)
    w.stripes(col(64, 128), "1f2290", "c4c3bd", wear=.16, fit=(66, 2, 126, 126), chevron=96)
    for b in ((5, 6, 54, 47), (6, 105, 54, 122.5)):
        w.up(box(*b, .8), -1.6, 1.6)
    w.up(both(col(0, 60), row(47.5, 51)), .9, .9, area=False).paint(both(col(0, 60), row(47.5, 51)), "c4c3bd", wear=.2)
    w.up(col(60, 64), -2.4, 1.2).paint(col(60, 64), "2a2a2c", .9)
    gouge = lambda r, g, b: (abs(r - b) < .1) & (r < .6) & (r > .12)
    w.flake(both(w.pick(gouge, .9, .6, need=.45), less(row(-1, 129), either(abs(box(5, 6, 54, 47)) - 3, abs(box(6, 105, 54, 122.5)) - 3, col(57, 67)))), .5, "6e6d6a")


@wall(19, "cast", tone=2.4)
def board(w):
    pipe = w.pick(lambda r, g, b: (r > g * 1.25) & (r > .24) & (g > .1), .45, .04)
    k = np.clip(-pipe / 1.6, 0, 1)
    w.h += 2.2 * np.sqrt(k)
    w.paint(pipe, rgb("9a5a17") * (.7 + .5 * k)[..., None], mat="gloss")
    w.up(box(25.5, 48, 48.5, 79.5, .8), 3, 1.6).paint(box(25.5, 48, 48.5, 79.5, .8), "3a3a3e", mat="gloss")
    w.display(28, 50.5, 46, 70)
    w.up(box(90, 28.5, 113.5, 97.5, .8), 3.4, 2).paint(box(90, 28.5, 113.5, 97.5, .8), "47474b", mat="gloss")
    w.display(94, 33.5, 110.5, 88.5, 1.4)
    frame(w, 53, 91, 81, 100, 1.2, colour="2c2c30")
    w.display(54, 92, 80, 99)
    for x, y, c in ((45, 34.5, "d8301c"), (71, 32.5, "d8301c"), (18.5, 39.5, "d8301c"), (58.5, 69.3, "27c226"), (66.3, 69.3, "d8301c"), (74.6, 69.5, "27c226"),
                    (83, 69.5, "27c226"), (77.5, 104.7, "27c226"), (18.5, 71, "40301c"), (28.5, 106, "40301c"), (93, 104.5, "40301c")):
        w.up(disc(x, y, 2.9), 1.8, .8, area=False).paint(disc(x, y, 2.9), "77716a", mat="steel")
        w.lens(x, y, 1.9, c, None)
        w.light = np.maximum(w.light, .8 * inside(disc(x, y, 1.9)) * (c != "40301c"))


@wall(20, "cast")
def caution(w):
    w.up(box(5, 5, 122, 122, 1), -1.8, 2)
    w.write("CAUTION", 38, 9.5, 93.5, 18.5, "8a1a14", wear=.25)
    k = np.degrees(np.arctan2(Y - 42.5, X - 68.5))
    blade = abs((k - 90 + 60) % 120 - 60) - 30
    w.paint(disc(68.5, 42.5, 22), "a8911c", wear=.3)
    r_ = disc(68.5, 42.5, 0)
    w.paint(np.maximum(blade * np.radians(1) * np.maximum(r_, 1) * -1, np.maximum(7.5 - r_, r_ - 20.5)), "191817", wear=.3, edge=False)
    w.paint(disc(68.5, 42.5, 4.6), "191817", wear=.2)
    w.sticker(box(17, 52.5, 30.5, 72.5), "c9c8c0", wear=.25)
    for i in range(6):
        w.paint(box(18.8, 55 + 2.7 * i, 28.5 - (5 * i) % 4, 56 + 2.7 * i, .1), "4b4a48", .8)
    w.stripes(box(16, 74, 115, 86, .2), "a8911c", wear=.35, fit=(18, 75, 113, 85))
    w.up(box(15.5, 89, 115.5, 116, .8), -1.4, 1.6).up(box(24, 93.5, 107.5, 111, 1), 2.2, 2.6)


@wall(21, "cast", keep=.8)
def machine_bay_cables(w):
    shaft(w)
    for points, colour in (([(51, 50), (51, 60), (46, 78), (32, 86), (18, 78), (13, 62), (12, 52)], "7c1414"), ([(34, 44), (37, 56), (47, 64), (57, 65), (68, 58), (75, 44)], "15156e"),
                           ([(52, 44), (60, 58), (76, 64), (94, 63), (112, 54)], "2b2b2c")):
        d = smooth_path(points, 3.4)
        k = np.sqrt(np.clip(1 - ((d + 1.7) / 1.7) ** 2, 0, 1))
        w.h = w.h + 2.4 * k * (d < 0)
        w.paint(d, rgb(colour) * (.6 + .6 * k)[..., None], mat="gloss", bare=.4)


@wall(22, "rock", tone=2.2)
def white_pipes(w):
    strip = either(ring(53.5, 65.5, 30, 6.5), seg(45.5, 0, 45.5, 35, 2.6), seg(74.5, 0, 74.5, 38, 2.6), seg(45.5, 21.5, 74.5, 21.5, 2),
                   seg(0, 44.5, 24, 44.5, 2.6), seg(84, 44.5, 128, 44.5, 2.6), seg(122.5, 45, 122.5, 78, 2), seg(85, 78, 128, 78, 2), seg(34, 92, 34, 118, 2.6),
                   row(117.5, 120), col(126, 129.5), row(-1, 1.5))
    strip = less(strip, disc(53.5, 65.5, 26.5))
    w.up(strip, 2.4, 1.3).paint(strip, "cbc9c4", mat="paint", wear=.12)
    w.dents((45, 79, 2.6), (52, 84, 2), (40, 84, 1.8), (58, 107, 2.4), (43, 10, 2), (104, 10, 2), depth=1)


@wall(23, "paint")
def teal_silos(w):
    for y in (0, 64):
        for x in (0, 65.5):
            w.up(poly((45 + x, y + 13), (85.5 + x, y + 13), (92.5 + x, y + 32), (85.5 + x, y + 50), (45 + x, y + 50), (38.5 + x, y + 32)), -2, 1.8)
        for x in (31, 96.5):
            for cy, top in ((y, 1), (y + 1, 0)):
                half = both(disc(x, cy, 6.8, 19.5 if top else 15.5), (Y - cy + 64) % 128 - 64 if top else -((Y - cy + 64) % 128 - 64))
                k = np.sqrt(np.clip(1 - ((X - x) / 6.8) ** 2, 0, 1))
                w.h += 4.5 * k * inside(half, .3)
                w.paint(half, rgb("6c6b69") * (.55 + .6 * k)[..., None], mat="steel")
            w.paint(tri(x, y + 6, 2), "a3201a", wear=.1)
        for x0, y0 in ((47.5, y + 2.5), (48, y - 9)):
            w.sticker(box(x0, y0, x0 + 31, y0 + 7), "b9b8b0", wear=.3)
        w.write("LOADED", 50, y + 4 if y else 4, 76, y + 8 if y else 8, "3c3a38", wear=.25)
        w.write("UNIT 1" if y else "UNIT 2", 50.5, y + 56.5, 76.5, y + 60.5, "3c3a38", wear=.25)


@wall(25, "gloss", tone=3)
def cream_tiles(w):
    for b in ((1, 1, 31, 62), (33.5, 1, 63, 62), (65.5, 1, 127, 30.5), (65.5, 33, 127, 62.5), (1, 65, 31, 95), (33.5, 65, 63, 95), (65.5, 65, 127, 95),
              (1, 97.5, 31, 127), (33.5, 97.5, 63, 127), (65.5, 97.5, 127, 127)):
        w.up(box(*b, 1.5), 2.4, 2.8)
    w.flake(w.pick(lambda r, g, b: (r < .62) & (r > .3) & (b < .5), .8, .9, where=None, need=.62), .25, "857e5e", rim=None)
    w.seam(path([(50, 2), (53, 6)], .1), .4, .3).seam(path([(48, 46), (44, 60)], .1), .4, .3).seam(path([(78, 38), (92, 42), (108, 48)], .1), .4, .3)


@wall(26, "paint")
def light_wall_panel(w):
    lamps(w, [(4, 38), (88.5, 123)], [(4.5, 17.5), (22, 35), (38.5, 52), (57, 70), (74, 87), (91, 105), (109.5, 123)])
    sign(w)
    w.up(box(47.5, 60.5, 78, 92.5, 1), 2.2, 2.6).paint(box(47.5, 60.5, 78, 92.5, 1), "55565a", mat="gloss")
    w.display(56, 68, 70.5, 84)


@wall(27, "cast")
def trays(w):
    for x in (0, 32, 64, 96):
        w.up(col(x + .5, x + 4.5), 1.6, 1.3)
        ladder(w, x + 5.5, x + 26)
        w.up(col(x + 27, x + 32), -2, 1.6)


@wall(28, "steel")
def striped(w):
    striped_trio(w)
