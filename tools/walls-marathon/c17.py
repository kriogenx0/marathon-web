"""Collection 17: Never Burn Money, The Rose, G4 Sunbathing, Bob-B-Q and some net levels."""
import numpy as np

from wall import *
from parts import *

W = {}
wall = register(W)


@wall(0, "steel")
def striped(w):
    striped_trio(w)


@wall(1, "concrete", tone=2)
def round_hatch(w):
    edge_frame(w, 4)
    w.up(box(10, 9, 76, 21, 1.5), -.5, 1, area=False)
    for y in (12.5, 18.3):
        w.hole(box(11, y - .9, 74.5, y + .9, .9), 2.4)
    w.up(disc(95, 101, 17), -3, 3).up(disc(95, 101, 12), 2.2, 2.5)
    w.bolt((95, 89.5), (95, 112.5), (83.5, 101), (106.5, 101), r=1.5, colour="6d6c69")


@wall(2, "cast")
def rust_doors(w):
    for b in ((5, 4, 61, 123), (73, 4, 124, 123)):
        w.up(box(*b, 1), 1.5, 1.3)
    nozzle(w, 98, 99)
    w.dents((18, 106, 1.5), (45, 108, 1.7), (102, 25, 1.6), (103, 69, 2), (98, 81, 1.5), (111, 105, 1.3), depth=.7)
    w.bolt((9, 8), (57, 8), (9, 119), (57, 119), (77, 8), (120, 8), (77, 119), (120, 119), r=1, colour=None)


@wall(3, "paint")
def rose_slot(w):
    w.up(box(3, -6, 123.5, 25.5, 1), 1.8, 1.4).up(box(3, 32, 123.5, 64, 1), 1.2, 1.3)
    w.up(box(5, 64, 123, 74, 1), 2.4, 2.4).up(box(5, 74, 123, 107.5, .6), .8, 1).up(box(5, 108, 123, 126, 1), .4, 1)
    slot_drawer(w, 11.5, 78)
    w.dents((72, 9.5, 1.5), (99, 3.5, 1.2), (98, 50, 1.4), (79, 88, 1.5), depth=.5)
    w.bolt((8, 4), (119, 4), (8, 21), (119, 21), (8, 37), (119, 37), r=1.1, colour=None)


@wall(4, "cast", tone=2.4, keep=.8)
def ember_panels(w):
    w.up(row(0, 31), 1.4, 1.2).up(row(31, 62), -.8, 1).up(row(63, 71.5), 2.2, 2.2).up(row(116, 124), -1.8, 1.4)
    for x0, x1 in ((6.5, 15), (19, 28), (113.5, 121.5)):
        w.up(box(x0, 4, x1, 27, .6), -1.5, 1.4)
    w.up(box(30, 74.5, 54, 111.5, .8), .8, .7).up(box(32, 77, 49, 109, .5), -1.8, .8)
    mesh(w, box(32.6, 77.6, 48.4, 108.4, .4), 2.1)
    w.up(box(72, 73, 113.5, 112, 1), 1.8, 3)
    w.paint(tri(103, 82, 4.2), "c5180f", wear=.08)
    w.hole(box(3, 64.5, 9, 68, .4), 1, "1c0d08")
    w.dents((74, 14, 2), (17, 84, 2), (22, 84, 2), (66, 92, 1.6), depth=.8)


@wall(5, "steel", tone=3.5, drip=0, keep=.7, wear=.35, gain=1)
def steel_studs(w):
    u, v = X % 16 - 8, Y % 16 - 8
    d = np.maximum(abs(u), abs(v)) - 7.3
    d = np.hypot(np.maximum(abs(u) - 5.8, 0), np.maximum(abs(v) - 5.8, 0)) - 1.5
    w.h += 2.2 * np.sin(np.clip(-d / 2.4, 0, 1) * np.pi / 2)
    w.edge(d)
    rng = np.random.default_rng(5)
    w.mul = w.mul * (1 + .05 * rng.standard_normal((8, 8)))[(Y // 16).astype(int), (X // 16).astype(int)]
    w.ignore(grow(-d, 1.5))
    w.paint(grow(-d, -.2), "3d3528", .8, mat="cast")


@wall(6, "paint")
def light_wall(w):
    lamps(w, [(3, 38), (47.5, 82), (90, 125)], [(4.5, 17.5), (22, 35), (38.5, 51.5), (57, 70), (74, 87), (91, 104), (110, 123)])


@wall(7, "steel", drip=0)
def grating(w):
    grate(w, -1)


@wall(8, "steel")
def fan(w):
    w.up(box(6, 7, 121, 119, .8), -2, 1.4)
    w.paint(box(7, 8, 120, 118), "15130f", mat="cast")
    w.area(box(7, 8, 120, 118))
    w.rust(abs(box(7.5, 8.5, 119.5, 117.5)) - .6, .8, "7a4a20")
    hole_ = disc(63.5, 64, 53)
    u, v = (X - .7) % 3.05 - 1.52, (Y - .7) % 3.05 - 1.52
    bars = 1.52 - np.maximum(abs(u), abs(v)) - .42
    w.paint(hole_, "d9d7cd", mat="gloss", bare=.2)
    w.light = np.maximum(w.light, .8 * inside(hole_))
    w.paint(both(hole_, bars), "1a1917", mat="steel", edge=False)
    for a in (35, 125, 215, 305):
        t = np.radians(a - 62)
        c, s = np.cos(t), np.sin(t)
        q = lambda r, e: (63.5 + r * c - e * s, 64 + r * s + e * c)
        b = both(blob(q(8, -5), q(24, -15), q(51, -15), q(56, 2), q(51, 13), q(24, 10), q(8, 5)), disc(63.5, 64, 50.5))
        across = (-(X - 63.5) * s + (Y - 64) * c) / 13
        w.h = np.where(b < 0, 1.5 + 1.8 * across, w.h)
        tone_ = rgb("4b3526") * (1 + .55 * across + .08 * noise(w.n(a), 4, 120, .8))[..., None]
        w.paint(b, tone_, mat="cast", bare=1)
        w.light *= 1 - inside(b)
        w.rust(both(b, abs(grow(b, 0)) - 1.2), .7, "8a5522")
    for seg_ in (seg(63.5, 11, 63.5, 117, 1.6), seg(10.5, 64, 116.5, 64, 1.6)):
        w.up(seg_, 2, .7, area=False).paint(seg_, "4a4946", mat="steel")
        w.light *= 1 - inside(seg_)
    w.up(ring(63.5, 64, 53, 3), 2, 1.2, area=False).paint(ring(63.5, 64, 53, 3), "8a8178", mat="steel")
    w.light *= 1 - inside(ring(63.5, 64, 53, 3))
    w.up(disc(63.5, 63.5, 13), 1.4, 1, area=False).paint(disc(63.5, 63.5, 13), "4c4a48", mat="steel")
    w.light *= 1 - inside(disc(63.5, 63.5, 13))
    w.dome(63, 62, 10, 6, "5d5350")
    w.bolt((11, 12), (116, 12), (11, 115), (116, 115), r=1.5)
    w.stripes(row(120.5, 128), wear=.3, fit=(12, 121, 116, 128))


@wall(9, "paint")
def lockers(w):
    for x0, lx, ly0, ly1, arrow in ((0, 20, 60, 90, 1), (43, 63.5, 48, 90, 1), (86, 106, 52, 90, 0)):
        w.up(box(x0 + .8, -40, x0 + 41.5, 168, 1), 1.8, 1.5)
        w.up(box(x0 + 5, 8, x0 + 35.5, 96, .8), -1.4, 2)
        w.up(box(x0 + 5.5, 97.5, x0 + 35.5, 105.5, .4), .8, .8)
        w.up(box(x0 + 6, 98, x0 + 17.5, 105, .3), -.5, .5).paint(box(x0 + 6, 98, x0 + 17.5, 105, .3), "686653", mat="gloss")
        w.sticker(box(lx - 4, ly0, lx + 4, ly1, .3), "c9c6bc", wear=.1)
        w.paint(tri(lx, ly0 + 3.5 if arrow else ly1 - 3.5, 2.6, bool(arrow)), "c2201a")
        t = {20: "VACUUM", 63.5: "O2 SUPPLY", 106: "AIR HOSE"}[lx]
        w.write(t, lx - 2, ly0 + (8 if arrow else 2), lx + 2, ly1 - (2 if arrow else 8), "c2201a", up=True)
    w.dents((20, 42, 2), depth=.4)


@wall(10, "cast")
def dark_tray(w):
    w.up(col(6, 34), -1.2, 1.2).up(col(34.5, 40), 1.8, 1.4).up(col(0, 4.5), 1.4, 1.2)
    ladder(w, 41, 62)
    w.up(col(64, 122), -1, 1.4)


@wall(11, "paint", tone=3)
def rusted_girders(w):
    girders(w)
    w.rust(w.pick(lambda r, g, b: r > g + .09, 1, 1.5, need=.42), .6, "6d4638")


@wall(12, "paint")
def light_wall_screen(w):
    lamps(w, [(3, 37), (91, 125)], [(13.5, 27), (30.5, 44), (47.5, 61), (64.5, 78), (81.5, 95), (98.5, 112), (115.5, 129)])
    lamps(w, [(11, 28), (99, 116)], [(4.5, 9.5)])
    lamps(w, [(47, 80)], [(107, 120)])
    w.up(box(42, 35, 85.5, 75, 1), 2.4, 2.6)
    w.display(48, 42.5, 78, 67)
    for r in (7.3, 4.3):
        w.seam(disc(64, 89, r), .8, .7)
    w.hole(disc(64, 89, 1.5), 2)
    w.paint(tri(52.5, 89, 2, False), RED, wear=.1).paint(tri(74.5, 89, 2), RED, wear=.1)


@wall(13, "paint")
def air_lock(w):
    door(w, 18.5)
    w.up(disc(64.5, 41, 22), 2.4, 2.6).up(disc(64.5, 41, 19), -.9, .8, area=False)
    w.paint(disc(64.5, 41, 18.8), "9b9a97", mat="gloss")
    logo(w, 64.3, 40.5, 18.5)
    for y0, y1, n in ((1, 14, 3), (64, 81.5, 4), (90, 108, 4)):
        w.vent(46, y0, 82, y1, n, fill=.5)
    w.write("AIR LOCK", 46, 84, 82, 89, "a3201a")
    for x in (43.5, 84.5):
        w.paint(poly((x - 2, 86.5), (x, 84.5), (x + 2, 86.5), (x, 88.5)), "a3201a")
    w.bolt((36.5, 38), (91, 38), (36.5, 104.5), (91, 104.5), r=3)
    for x0 in (3, 101.5):
        w.stripes(box(x0, 9, x0 + 23.5, 112, .2), "1f2290", "c4c3bd", wear=.2, fit=(int(x0 + 1), 11, int(x0 + 22), 110))
    gouge = lambda r, g, b: (abs(r - b) < .08) & (r < .68)
    w.flake(both(either(box(3, 9, 26.5, 112), box(101.5, 9, 125, 112)), w.pick(gouge, .9, .6)), .5, "6e6d6a")


@wall(14, "steel", tone=2, keep=.9)
def weathered(w):
    w.up(box(7, 7, 121, 121, 2), -1, 2).up(box(12, 62, 55, 110, .8), -.5, .8).up(box(15, 75, 55, 97.5, .5), -1, 1)
    w.up(box(89, 40, 111, 99, .8), -.6, .9).up(box(62, 30, 121, 121, 1), .5, 1)
    w.vent(12, 12, 18, 31, 7, dark="2c1712", fill=.45)
    w.bolt((6, 6), (64, 5), (122, 6), (4, 66), (123, 62), (5, 122), (64, 123), (122, 121), r=1.6)
    w.rust(w.pick(lambda r, g, b: r > g + .12, 1, 1.6, need=.45), .6)


@wall(15, "cast")
def rust_pipes(w):
    for x in (3.5, 13.5, 27, 39, 109, 120):
        w.h = np.maximum(w.h, 3.2 * np.sqrt(np.clip(1 - (_x(x) / 3.3) ** 2, 0, 1)))
        w.edge(abs(_x(x)) - 3.3)
        w.area(col(x - 3.3, x + 3.3))
    w.up(box(52.5, 15, 91.5, 51, .8), .9, .8)
    w.seam(disc(72, 25, 6.5), .7, .7).seam(disc(72, 25, 3.2), .7, .7)
    w.dents((57.5, 31, 1.4), (83, 30, 1.4), depth=.8)
    w.sticker(box(61, 39.5, 84, 47.5), "b5b2a8", wear=.45)
    w.write("PIPE 08", 62.5, 41, 82.5, 46, "2a2624", wear=.3)
    w.bolt((55, 17.5), (89, 17.5), (55, 48.5), (89, 48.5), r=.9, colour=None)
    for y in (75.5, 86.5, 97.5, 107.5, 117, 126, 2):
        d = box(56.5, y - 2.7, 88, y + 2.3, 1.6)
        w.up(d, 1.8, 2.2)
        w.hole(box(57.5, y + 2, 87, y + 4, .8), 2, bevel=.6)


def _x(x):
    return (X - x + 64) % 128 - 64


@wall(16, "steel", tone=2.4, keep=.9)
def streaked(w):
    w.hole(seg(93.5, 42, 93.5, 58, 2.6), 1.6, "191918")
    w.hole(seg(40, 103, 40, 120, 2.6), 1.6, "191918")
    w.dents((50, 78, 2.4), (38, 88, 1.8), (108, 87, 3), depth=.6)
    w.bolt((20, 64), (64, 64), (108, 64), (20, 126), (64, 126), (108, 126), r=1.1, colour=None)


@wall(17, "rock", tone=2)
def white_maze(w):
    edge_frame(w, 3, 2)
    ball_row(w, (10.5, 66.5, 115), 10, 5, "b5b3ae")
    line = path([(11, 19), (11, 48), (15, 48), (15, 117), (38, 117)], .1)
    line = either(line, path([(11, 18.5), (112, 18.5), (112, 48.5), (76, 48.5), (76, 75), (118, 75), (118, 112), (40, 113)], .1))
    line = either(line, path([(38, 75), (38, 49), (60, 49), (60, 75), (38, 75)], .1))
    w.h -= 1.4 * step(1.3, .3, line)
    w.edge(line)
    for x0 in (61, 68):
        w.up(box(x0, 49, x0 + 6, 75.5, 1), 2, 1.6)
    w.vent(13, 21, 20.5, 39, 4, across=False)
    w.vent(112, 94, 117, 110, 3, across=False)
    w.dents((45, 37, 2), (65, 29, 1.7), (65, 36, 1.7), (83, 10, 1.6), (29, 95, 2), (93, 93, 2), (69, 98, 2), (102, 86, 1.7), depth=1)
    w.rust(box(77, 49.5, 111, 51, 1), .4, "9a5a3a")


@wall(18, "rock", tone=2.2)
def white_blocks(w):
    for b in ((2, 2, 37, 67.5), (39.5, 2, 93, 67.5), (96, 2, 126, 28.5), (96, 32, 126, 98.5), (2, 70, 21, 125.5), (23.5, 70, 92, 99), (23.5, 101, 83.5, 125.5),
              (86, 101, 125, 125.5)):
        w.up(box(*b, 1), 2, 1.5)
    w.dents((43, 34, 2.4), (82, 39, 2.4), (79, 7, 2), (82, 59, 2), (9, 74, 2), (28, 75, 1.6), (38, 73, 1.6), depth=.9)


@wall(19, "cast")
def round_door(w):
    edge_frame(w, 3)
    w.up(disc(65, 64, 53), -2.6, 5).up(disc(65, 64, 41), 1.8, 4).up(disc(66, 64, 30), 1.6, 1.4)
    w.up(box(36, 57.5, 95, 71.5, .8), 1.6, 1.2).paint(box(36, 57.5, 95, 71.5, .8), "5d5c5a", mat="steel")
    w.stripes(box(39, 60.5, 92, 68.5, .2), "9a8418", wear=.25, fit=(40, 61, 91, 68))
    for y in (50, 80):
        w.up(disc(65.5, y, 5), .7, 1).hole(disc(65, y, 2.6), 2)
    w.bolt((9, 11), (117, 11), (9, 119), (117, 119), r=4, colour="a3a19c")


@wall(20, "cast", keep=.8)
def machine_bay(w):
    shaft(w)


@wall(21, "cast")
def strip_lights(w):
    for x0 in (13, 57, 99.5):
        w.lamp(box(x0, 4, x0 + 16.5, 89, 1), "e6e5e0")
    w.sticker(box(37, 32, 50, 47, .2), "d0cec6", wear=.12)
    for i in range(6):
        w.paint(box(38.5, 34 + 2 * i, 48 - (i * 7) % 4, 34.8 + 2 * i, .1), "3b3a38", .85)
    w.up(row(93, 97), 2, 1.3).up(row(97, 112), .8, 1).up(row(112, 115), -1, 1)
    w.stripes(box(12, 98, 119, 110, .2), wear=.25, fit=(13, 99, 117, 110))
    w.dents((85, 10, 2), (44, 53, 2.5), (90, 22, 1.5), (3, 68, 1.5), depth=.6)


@wall(22, "rock", tone=3, drip=0, rim=1.5)
def blue_slabs(w):
    v, h = ((22, 0, 128), (57.5, 0, 39), (78.5, 0, 80), (85, 39, 80), (100.5, 0, 61), (57.5, 80, 128), (78, 80, 128), (101, 80, 128), (111, 80, 92.5)), \
        ((0, 22, 61.5), (0, 22, 93), (22, 85, 39), (22, 111, 80), (57.5, 100.5, 20), (85, 128, 61), (101, 128, 93))
    line = either(*(seg(x, a, x, b, .1) for x, a, b in v), *(seg(a, y, b, y, .1) for a, b, y in h))
    w.h += 1.7 * np.sin(np.clip((line - .2) / 1.5, 0, 1) * np.pi / 2)
    w.edge(line)


@wall(23, "paint", tone=2.2)
def bays_hatch(w):
    bays(w)
    w.hole(box(11, 9, 31, 34, .4), 4, "0b0b0b", 1)
    w.up(seg(32, 70, 57, 66, 4), 2.6, 1.8).paint(seg(32, 70, 57, 66, 4), "6a6a69", mat="steel")


@wall(25, "steel")
def press(w):
    w.up(box(17, 17.5, 111, 112, .8), 2, 1.2).up(box(19, 20, 109, 72.5, .5), -2.4, 1)
    w.paint(less(box(17, 17.5, 111, 112, .8), box(19, 20, 109, 110.5)), "98979a", mat="steel")
    w.up(box(40, 35, 72.5, 72.5, .5), 1.4, 1).paint(box(42, 66, 59.5, 71.5, .3), "cbcac4", mat="gloss")
    w.vent(91.5, 21, 104, 66, 10)
    w.bolt((31, 31), r=4.5)
    w.stripes(box(18.5, 74, 109, 110.5, .2), wear=.1, fit=(20, 76, 108, 109))


@wall(26, "cast")
def trays(w):
    for x in (0, 32, 64, 96):
        w.up(col(x + .5, x + 4.5), 1.6, 1.3)
        ladder(w, x + 5.5, x + 26)
        w.up(col(x + 27, x + 32), -2, 1.6)


@wall(27, "cast", tone=2.4)
def console(w):
    for x in (21.5, 109):
        w.lens(x, 10, 5.3, "141414")
    w.up(box(9.5, 24, 121, 94, .8), 1.6, 1.2)
    frame(w, 13, 27.5, 49.5, 52, 2)
    w.display(15, 29.5, 48, 50)
    frame(w, 13, 67.5, 49.5, 91, 2)
    w.display(15, 69.5, 48, 89)
    w.up(box(54, 27.5, 118, 90.5, 1), 2.4, 3.4)
    w.up(box(61.5, 34.5, 110, 60, .6), -.8, .8)
    w.display(63, 38.5, 73.5, 55.5)
    w.display(98.5, 36.5, 109, 59, .72)
    w.lens(86, 47.5, 10, "1a0808")
    w.paint(disc(86, 47.5, 2.6), "e0221a", mat="glass", bare=0)
    w.light = np.maximum(w.light, inside(disc(86, 47.5, 2.6)))
    w.display(64, 62.5, 109, 82)
    ball_row(w, (22.5, 65, 107.5), 112, 11.5, "7b7a77")


@wall(28, "cast", tone=2.6)
def patched_rust(w):
    for b in ((6, 6.5, 49.5, 48), (80.5, 84, 125, 126)):
        w.up(box(*b, .6), .8, .7)
        w.bolt(*[(x, y) for x in (b[0] + 3, b[2] - 3) for y in (b[1] + 3, b[3] - 3)], r=1, colour=None)
    w.seam(seg(81, 112, 124.5, 109, .1), .8)
    w.bolt((36.5, 61), (45.7, 74), (54, 73), r=1.8)
    w.dents((55, 7, 2.4), (94, 15, 2.4), (97, 49, 2.6), (72, 101, 2), (79, 105, 2), (14, 62, 2), depth=.7)
    crack = path([(70.5, 20), (73, 35)], .1)
    crack = either(crack, path([(121, 32), (117, 45), (116, 62), (108, 75), (101, 88), (104, 94)], .1), path([(51, 97), (54, 108), (50, 118), (54, 126)], .1))
    w.h -= .7 * step(.9, 0, crack + .5 * abs(w.warp[0]))


@wall(29, "gloss", drip=0)
def red_studs(w):
    for x in (0, 32, 64, 96):
        for y in (0, 32, 64, 96):
            w.up(box(x + .5, y + .5, x + 31.5, y + 31.5, 1), 2.4, 3).up(box(x + 6.5, y + 6.5, x + 25, y + 25, 1), -1.4, 2, area=False)
            w.area(box(x + .5, y + .5, x + 31.5, y + 31.5))
            w.dome(x + 15.5, y + 15, 6, 4.5, "9d9b96")
