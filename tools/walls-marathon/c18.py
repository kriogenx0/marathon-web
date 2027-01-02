"""Collection 18: Arrival, Couch Fishing, Cool Fusion and ten other levels."""
import numpy as np

from wall import *
from parts import *

W = {}
wall = register(W)


@wall(0, "steel", tone=3, drip=0)
def tread(w):
    tread_plate(w)


@wall(1, "steel")
def locker(w):
    w.up(box(23, 8, 107, 121), -1.6, 1.2)
    w.seam(box(23, 8, 107, 121), .5)
    for y0, y1 in ((3, 38), (45, 80)):
        w.up(box(-16, y0, 16, y1, 1), 1.8, 1.5)
    w.dome(0, 20, 9.5, 5, "9a9a98")
    for y0, y1 in ((55, 57.5), (59, 61.5), (63, 69)):
        w.paint(box(-10.5, y0, 9, y1, .2), RED, wear=.15)
    w.stripes(box(26, 107, 102, 117, .2), wear=.5, fit=(28, 109, 100, 116))


@wall(2, "cast")
def rust_panels(w):
    for b in ((5, 4, 61, 48), (5, 52, 61, 122), (73, 4, 124, 79), (73, 87, 124, 122)):
        w.up(box(*b, 1), 1.5, 1.3)
    for x, y in ((20, 103), (41, 103), (99, 101)):
        nozzle(w, x, y)
    w.vent(76, 111, 85, 120, 4, across=False)
    w.bolt((8, 8), (58, 8), (8, 118), (58, 118), (77, 8), (120, 8), (77, 75), (120, 75), r=.9, colour=None)


@wall(3, "paint")
def rose_bulkhead(w):
    bulkhead(w)
    w.vent(79, 89, 102, 105, 8, across=False, dark="2a211e", fill=.45)


@wall(4, "paint")
def bay_four(w):
    for x0 in (11, 76):
        w.up(box(x0, 3, x0 + 24.5, 99), -2.6, 1.4)
        w.area(box(x0 + 2, 5, x0 + 22.5, 97))
        for y in (20, 79):
            w.dome(x0 + 12, y, 7.5, 1.6, "5c5f5d", mat="cast")
            w.dome(x0 + 12, y, 4.6, .9, "757876")
    w.sticker(box(38.5, 90.5, 56, 98.5, .4))
    for i in range(3):
        w.paint(box(40.5, 92 + i * 2, 50 - 2 * i, 92.9 + i * 2, .1), "a84a2c")
    w.up(row(103, 122), .9, 1)
    w.stripes(box(3, 109.5, 69, 115, .2), wear=.12, fit=(4, 110, 68, 115))
    w.bolt((71.5, 110), (71.5, 120.5), (116, 110), (116, 120.5), r=1)


@wall(5, "cast")
def rust_lamp(w):
    for b in ((5, 4, 61, 88), (5, 91, 61, 123), (73, 4, 124, 123)):
        w.up(box(*b, 1), 1.5, 1.3)
    poster = both(box(16, 21, 47.5, 56, .3), w.pick(lambda r, g, b: (r > .6) & (g > .5) | (r > .7), .7, .8))
    w.sticker(poster, "c9c5b6", wear=.1)
    for i, e in enumerate((26, 34, 30, 37, 33, 29, 35)):
        w.paint(both(poster, box(19.5, 24 + 3.2 * i, e, 25.4 + 3.2 * i, .1)), "b4532c", .85)
    for i in range(3):
        w.paint(both(poster, box(36, 25 + 2.2 * i, 45, 25.9 + 2.2 * i, .1)), "3a3835", .8)
    eye(w, 98.5, 29.5, 12)
    nozzle(w, 99, 100)
    w.bolt((8, 8), (58, 8), (8, 84), (58, 84), (77, 8), (120, 119), r=.9, colour=None)


@wall(6, "paint", keep=.9, rim=1.8)
def olive_lamp(w):
    w.up(row(8, 16), 1.6, 1.4).up(row(48, 65), -2, 2).up(row(55, 59), 1.2, 1.5)
    w.up(box(15, -17, 109, 8, 1), -2, 1.5)
    for x in (29, 99):
        d = both(disc(x, 39, 14), Y - 39.5)
        w.hole(d, 2.2, "14120c", 1.2)
    w.vent(48, 19, 79, 47, 5, across=False, dark="1a170f")
    eye(w, 66, 87, 12, pupil=False)


@wall(7, "steel", keep=1.1, drip=0)
def grating(w):
    grate(w, 1)


@wall(8, "steel")
def cryo(w):
    for y in (0, 64):
        cabinet(w, y, ((11.5, 17, 24.5, 53),))
        w.decal(box(50, y + 10, 75, y + 17), lambda r, g, b: b > r + .12, "20246e", soften=.3)
        w.decal(box(62, y + 51, 94, y + 58), lambda r, g, b: (r > g + .12), RED, soften=.3)
        w.up(box(100, y + 5, 121.5, y + 25, .8), 1.1, .9).area(box(100, y + 5, 121.5, y + 25))
        w.display(103, y + 8, 118.5, y + 21)
        w.rust(seg(110, y + 26, 110, y + 32, 1.6), .7)
        w.rust(seg(18, y + 54, 18, y + 59, 5), .7)


@wall(9, "paint")
def consoles(w):
    for x in (0, 64):
        w.up(box(x + 1.5, -40, x + 61.5, 168, 1), 2.4, 2.2)
    for x in (32, 96):
        w.lens(x + .5, 11.5, 15, "0a0a0c", ry=3.6)
        w.paint(disc(x - .5, 11, 1.9), "d81a12", mat="glass", bare=0)
        w.seam(disc(x - .5, 32, 4.5), .6, .7)
        w.up(both(disc(x - .5, 34, 8), less(box(x - 9, 32, x + 8, 44), disc(x - .5, 32, 5))), .7, .8, area=False)
    for a in ((11, 51.5, 15.5, 69), (49, 51.5, 53.5, 69)):
        w.vent(*a, 6, fill=.4)
    frame(w, 19, 48, 45, 73.5, 3)
    w.display(22.5, 51.5, 41.5, 70.5)
    w.up(box(19, 75, 45.5, 82, .5), .8, .7).hole(box(22, 78, 34, 79.6), 1)
    frame(w, 78, 46, 114.5, 78, 2)
    w.display(80, 48.5, 112, 76)
    frame(w, 76, 80, 117, 92.5, 1.2)
    w.display(77, 81, 116, 91.5)


@wall(10, "steel", tone=2, drip=0)
def deck_tiles(w):
    tiles(w, [0, 32.3, 64.3, 96.8], [0, 31.8, 63.8, 96.3])


@wall(11, "paint", rim=1.8)
def olive_door(w):
    w.up(box(35, 7, 88, 94, 1.5), 1.6, 2.4).up(box(41, 13, 80, 86, .8), -1.8, 1.4)
    for b in ((6, 15.5, 29.5, 90), (8, 18, 28, 47), (8, 49.5, 28, 55)):
        w.seam(box(*b, .6), .7, .6)
    w.up(box(23, 102, 101, 120, 1.5), 1.8, 2.4)
    w.hole(box(29, 108.5, 57.5, 114.5), 2)
    w.bolt((9.5, 19.5), (26.5, 19.5), (9.5, 45.5), (26.5, 45.5), r=.7, colour=None)


@wall(12, "rock", tone=3, drip=0, rim=2.2)
def hex_slabs(w):
    d = np.full_like(X, 99)
    for j in range(3):
        for k in (0, 1):
            x, y = 32 + 64 * k, 42.67 * j
            d = np.minimum(d, either(seg(x, y + 8, x, y + 21.3, .1), seg(x + 32, y + 29.3, x + 32, y + 42.67, .1),
                                     *(seg(x, y + 8, x + q, y, .1) for q in (-32, 32)),
                                     *(seg(x, y + 21.3, x + q, y + 29.3, .1) for q in (-32, 32))))
    w.h += 1.6 * step(0, 1.8, d)
    w.edge(d)


@wall(13, "paint")
def blast_door(w):
    door(w, 18.5)
    logo(w, 64.3, 40.5, 18.5)
    for y0, y1, n in ((1, 18, 4), (64, 81.5, 4), (90, 108, 4)):
        w.vent(46, y0, 82, y1, n, fill=.5)
    for x0 in (3, 103):
        w.stripes(box(x0, 10, x0 + 21.5, 118, .2), wear=.3, fit=(x0 + 1, 12, x0 + 20, 116))


@wall(14, "paint")
def light_wall_sign(w):
    lamps(w, [(4, 37), (90, 124)], [(1.5, 15), (19.5, 34), (39, 52), (56.5, 70), (75, 88), (93, 107), (112, 125)])
    sign(w)
    w.stripes(box(59, 60, 79.5, 91, .2), wear=.12, fit=(60, 61, 79, 90))
    w.up(box(48, 72, 55.5, 90, .5), .7, .6).hole(box(49.5, 73.5, 54, 88), 1.5)
    w.up(box(49.7, 78, 53.8, 83, .4), 2, .6).paint(box(49.7, 78, 53.8, 83, .4), "77756f", mat="steel")


@wall(15, "cast")
def rack(w):
    for i in range(7):
        x = 10 + 20.6 * i if i < 6 else None
        if x:
            w.up(box(x - 20.6 + 2, 5, x - .5, 26, .5), -1.6, 1)
    w.up(row(28, 32), 1.3, .9).up(row(33.5, 46), -.9, 1)
    for y0, y1 in ((49.5, 62), (64, 79), (81.5, 106), (108, 119)):
        w.up(row(y0, y1), 1.1, .8)
    for y0, y1 in ((46, 49), (62, 64), (79, 81), (106, 108), (117, 119.5)):
        w.up(row(y0, y1), -1, .8)
    w.ignore(row(63, 67)).ignore(row(91, 97))
    for y0, y1 in ((64.2, 65.8), (92.5, 95)):
        w.paint(row(y0, y1), "6d1210", wear=.35)
    w.sticker(box(2, 52, 21, 60.5), "b9b6ab", wear=.3)
    w.write("PFS-4", 3.5, 53.5, 19.5, 59, "262422")
    w.vent(9.5, 83, 39.5, 90, 12, across=False)
    for x, y in ((39.5, 57), (117, 57)):
        w.paint(tri(x, y, 2.2), RED, wear=.1)
    for x, y in ((7, 70), (63, 70), (118, 70)):
        w.paint(tri(x, y, 2.2, False), RED, wear=.1)
    w.bolt((19.5, 112.5), (62.5, 112.5), (109.5, 112.5), r=1.9)


@wall(16, "paint", tone=2, rim=1.8)
def amber_panels(w):
    w.up(row(16, 19.5), 1, 1.2).up(row(97, 103), -2, 1.6)
    for x0 in (6, 88):
        w.up(box(x0, 26, x0 + 30.5, 93, 1), 1.9, 2.4)
    for x, y0, y1 in ((20, 32, 78), (103, 32, 78), (44, 32, 52), (43, 62, 82), (70, 30, 54), (51, 42, 60), (59, 44, 76)):
        w.up(seg(x, y0, x, y1, 2.4), -.6, 1.2, area=False)
    w.paint(tri(110, 86, 2), RED, wear=.1)


@wall(17, "concrete", tone=2)
def concrete_hatch(w):
    edge_frame(w, 3)
    ball_row(w, (8.5, 62, 117.5), 9.5, 3.2)
    w.seam(box(9, 20, 59, 111), .9, .7)
    w.up(box(59.5, 33, 120, 59.5, .8), 1.1, .8)
    w.up(box(61, 35, 74, 57.5, .6), -1.2, 1.2)
    w.up(box(80, 37, 113, 55, .8), 1.2, 1.4).up(box(84, 41, 109, 51, .5), -1, .8)
    w.vent(13, 92, 23.5, 107, 4, across=False)
    for x, up_ in ((8, 0), (118, 0)):
        w.paint(tri(x, 120, 2), RED, wear=.2)


@wall(18, "concrete", tone=2, drip=0, rim=2)
def crossed_slab(w):
    for a in ((0, 0, 128, 128), (128, 0, 0, 128)):
        d = abs((X - Y if a[0] == 0 else X + Y - 128)) / 2 ** .5
        w.h -= 1.3 * step(1.0, .5, d)
        w.edge(d)
    w.dents((79, 83, 3), (47, 30, 2), (30, 104, 1.6), r=1)


@wall(19, "cast", tone=2)
def green_ruin(w):
    hollow_ = lambda r, g, b: (g < .115)
    for b in ((3, 2, 51, 50), (39, 94, 60, 126), (111, 64, 122, 99)):
        d = both(box(*b, .4), w.pick(hollow_, 1.2, 1.2))
        w.up(d, -2.2, .9)
        w.paint(grow(d, -.5), "0c130d", .7)
    w.seam(row(60, 60.4), 1, .9).up(row(56.5, 60), .7, .8, area=False)
    w.up(both(col(64, 66), box(64, 60, 66, 128)), .7, .8, area=False)
    w.seam(box(-2, 60.2, 64, 188), .8, .7)


@wall(20, "paint", tone=3)
def grey_girders(w):
    girders(w)


@wall(22, "paint", tone=2.2)
def copper_plates(w):
    for b in ((0, -50, 33, 23.4), (0, 23.4, 33, 78), (0, 78, 33, 78.1 + 0), (33.6, 7, 88.5, 57), (33.6, 57, 88.5, 114),
              (88.8, -50, 128.5, 24), (88.8, 24, 128.5, 77), (88.8, 77, 128.5, 78)):
        if b[3] - b[1] > 2:
            plate(w, box(*b, .3))
    plate(w, box(0, 78, 33, 151, .3)), plate(w, box(88.8, 77, 128.5, 152, .3))
    w.seam(seg(33.6, 11, 53, -1, .1), .8).seam(seg(53, 128, 88.6, 106.5, .1), .8)
    w.bolt((4, 27), (29, 27), (4, 74), (29, 74), (37, 61), (85, 61), (92.5, 28), (125, 28), (92.5, 73), (125, 73), r=1, colour=None)


@wall(23, "paint", tone=2.2)
def grey_bays(w):
    bays(w)


@wall(24, "paint")
def valve(w):
    w.up(box(2, 3, 39, 55, .8), -1.8, 1.2)
    for x in (4.5, 14, 23.5, 33):
        w.up(box(x, 4.5, x + 4, 54, 1.6), 2.6, 1.8)
    w.bolt(*[(121.5, y) for y in (7, 16, 24.5, 32.5)], *[(x, 122.3) for x in (6, 15, 24, 33)], r=2.6)
    for x0, x1 in ((11.5, 43.5), (86, 117.5)):
        w.stripes(box(x0, 87.5, x1, 97, .2), "8f7a1c", wear=.4, fit=(x0.__ceil__(), 88, int(x1), 96))
    w.up(disc(65, 92.5, 18), 2.6, 2.6).paint(disc(65, 92.5, 17.6), "5a5957", mat="steel")
    w.up(disc(65, 92.5, 13.5), -2, 4, area=False).paint(ring(65, 92.5, 14, 1.4), "7d1a14", wear=.25)
    w.dome(65, 92.5, 6, 2.2, "3e3c3a").paint(ring(65, 92.5, 7, 1), "7d1a14", wear=.25)
    w.hole(disc(63.5, 92, 1.8), 2)


@wall(25, "steel")
def hazard_plates(w):
    w.stripes(col(0, 64), wear=.18, fit=(2, 2, 62, 126))
    w.stripes(col(64, 128), "b9b7b0", "7c1310", wear=.14, fit=(66, 2, 126, 126))
    w.seam(col(64, 64.2), 1.2, .8).seam(col(0, .2), 1.2, .8)
    chips(w)


@wall(26, "paint", tone=2, drip=.3, rim=1.6)
def drab_plate(w):
    w.up(box(7, 5, 122.5, 120, 1), -1.3, 1.6)
    w.dents((87, 75, 2.6), (50, 70, 1.8), (100, 99, 1.6), (71, 76, 1.5), (55, 50, 1), r=1.2, depth=.6)
    w.bolt((11, 9), (118, 9), (11, 116), (118, 116), r=1.2, colour=None)


@wall(27, "gloss", tone=3)
def green_tiles(w):
    glazed(w)


@wall(28, "steel", tone=2)
def framed_slate(w):
    for cx, cy in ((32, 0), (32, 64), (96, 32), (96, 96)):
        w.up(box(cx - 31, cy - 31, cx + 31, cy + 31, 1), 1.8, 1.4)
        q = box(cx - 22, cy - 22, cx + 22, cy + 22, .4)
        w.up(q, -1.5, .9, mat="rock")
        w.bolt(*[(cx + a * 25.7, cy + b * 25.7) for a in (-1, 1) for b in (-1, 1)], r=1.5)


@wall(29, "gloss", tone=3)
def blue_tiles(w):
    glazed(w)
