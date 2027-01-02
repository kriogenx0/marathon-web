"""The fronts of the computer terminals and save points in the walls, redrawn.

Each wall collection keeps its terminals in one 128x128 picture, and a level
shows the part of it that fits the recess, so everything stays exactly where
Bungie drew it: casings, screens, lenses, and every word and emblem on a screen.
What is new is the material. The casing is a relief with bevels, seams and
fixings, the stains are Bungie's, the screens are dark glass with sharp lit
marks, and the lenses are domes. Each front gives three pictures:

  cNN_b0NN_albedo.jpg   colour, without painted light
  cNN_b0NN_bump.jpg     the surface's slope and roughness (Shaders/bump.frag)
  cNN_b0NN_glow.png     what is lit: it shows in the dark too

usage: fronts.py GAME SHAPES_PNGS PICTURES_PNGS PLUGIN_DIR [COLLECTION ...]
  GAME: marathon, marathon2 or infinity
  SHAPES_PNGS: cNN_bNNN.png from texture-upscale/extract_shapes.py
  PICTURES_PNGS: <id>.png of Marathon 2 and Infinity from terminal_pictures.py
  extract, in folders marathon2 and infinity: the emblems and alien letters

Needs pillow, numpy and scipy.
"""
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
N = 1024                       # finished size; 128 of Bungie's pixels
U = N // 128
SS = 3                         # the screens are drawn this much larger
Y, X = (np.mgrid[0:N, 0:N] + .5) / U
DETAIL = os.path.join(HERE, "../texture-upscale/detail")
MONO = os.path.join(HERE, "../../web/fonts/JetBrainsMono-Bold.ttf")

GREEN, RED, YELLOW, BLUE = (20, 255, 40), (255, 26, 14), (255, 226, 30), (40, 70, 255)


# ---- shapes: distance in Bungie's pixels, negative inside

def box(x0, y0, x1, y1, r=0.0):
    dx = np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2 + r
    dy = np.abs(Y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r


def disc(cx, cy, r):
    return np.hypot(X - cx, Y - cy) - r


def oval(cx, cy, rx, ry):
    k = np.hypot((X - cx) / rx, (Y - cy) / ry)
    g = np.hypot((X - cx) / rx ** 2, (Y - cy) / ry ** 2)
    return k * (k - 1) / np.maximum(g, 1e-6)


def outline(points, smooth=0.0):
    im = Image.new("L", (N, N))
    ImageDraw.Draw(im).polygon([(x * U, y * U) for x, y in points], fill=255)
    inside = np.asarray(im) > 127
    d = (nd.distance_transform_edt(~inside) - nd.distance_transform_edt(inside)) / U
    return nd.gaussian_filter(d, smooth * U) if smooth else d


def ramp(d, width):
    """0 outside, rising to 1 within `width` of the edge, with a round shoulder."""
    t = np.clip(-d / width, 0, 1)
    return np.sqrt(1 - (1 - t) ** 2)


def cover(d):
    return np.clip(.5 - d * U, 0, 1)


def noise(rng, size, octaves=4):
    """Repeats at the picture's edges. `size` in Bungie's pixels."""
    out, a = 0, 1.0
    for _ in range(octaves):
        n = nd.gaussian_filter(rng.standard_normal((N, N)), max(size * U, .6), mode="wrap")
        out, a, size = out + a * n / n.std(), a * .6, size / 2.1
    return out / out.std()


def cells(rng, count, stretch=1.0):
    """Cracked plates: distance to the nearest crack, and a random value for each."""
    p = rng.uniform(0, 128, (count, 2))
    near = np.full((2, N, N), 1e9)
    which = np.zeros((N, N), int)
    warp = noise(rng, 3, 2) * .9, noise(rng, 3, 2) * .9
    for i, (px, py) in enumerate(p):
        dx = np.abs(X + warp[0] - px); dx = np.minimum(dx, 128 - dx)
        dy = np.abs(Y + warp[1] - py); dy = np.minimum(dy, 128 - dy)
        d = np.hypot(dx, dy * stretch)
        first = d < near[0]
        near[1] = np.where(first, near[0], np.minimum(near[1], d))
        which = np.where(first, i, which)
        near[0] = np.minimum(near[0], d)
    return (near[1] - near[0]) / 2, rng.uniform(-1, 1, count)[which]


# ---- a front

class Front:
    def __init__(self, original, seed):
        self.rng = np.random.default_rng(seed)
        self.old = np.asarray(Image.open(original).convert("RGB"), np.float32)
        self.h = np.zeros((N, N))               # height in finished pixels
        self.rgb = np.zeros((N, N, 3))
        self.rough = np.full((N, N), .8)
        self.casing = np.ones((N, N))           # 1 where there is no glass
        self.ink = Image.new("RGB", (N * SS, N * SS))
        self.pen = ImageDraw.Draw(self.ink)
        self.light = np.zeros((N, N, 3))        # lit, besides the ink
        self.moving = Image.new("RGB", (N, N))  # lit in the glow picture only, by the shader
        self.levels = None
        self.gloss = np.zeros((N, N))
        self.last = None
        self.age = .85                           # how hard a life it has had
        self.emboss = 0                          # how strongly light from the top left is painted in

    # -- casing

    def stains(self, keep, size=1.1):
        """Bungie's colours without his shading's fine grain, from the parts of
        the picture where `keep`; the gaps are filled from around them."""
        k = keep[U // 2::U, U // 2::U].astype(np.float32)
        k = nd.minimum_filter(k, 3)
        out = np.zeros_like(self.old); weight = np.zeros_like(k)
        for s in (size, 3, 8, 24):
            w = nd.gaussian_filter(k, s, mode="wrap")
            v = np.dstack([nd.gaussian_filter(self.old[..., i] * k, s, mode="wrap") for i in range(3)])
            part = np.clip(w * 3, 0, 1) * (1 - weight)
            out += v / np.maximum(w, 1e-4)[..., None] * part[..., None]
            weight += part
        out /= np.maximum(weight, 1e-4)[..., None]
        # Stains have ragged edges: each point takes its colour from a little way off.
        off = [noise(self.rng, s, 5) * s * .55 + noise(self.rng, .3, 2) * .35 for s in (2.6, 2.6)]
        at = [(Y + off[0]) - .5, (X + off[1]) - .5]
        return np.clip(np.dstack([nd.map_coordinates(out[..., i], at, order=1, mode="grid-wrap") for i in range(3)]), 0, 255)

    def metal(self, where, color, rough=.5, wear=1.0, brushed=0.0):
        """Sheet metal: scanned grain and scratches over `color` (one, or a picture)."""
        load = lambda n, m: np.asarray(Image.open(os.path.join(DETAIL, n)).convert(m).resize((N, N)), np.float32)
        turn = int(self.rng.integers(0, 2)) * 2
        shift = tuple(self.rng.integers(0, N, 2))
        fit = lambda a: np.rot90(np.roll(a, shift, (0, 1)), turn)
        grain = fit(load("Metal046A_1K-JPG_Color.jpg", "L")); grain = (grain - nd.gaussian_filter(grain, 24)) / 255
        rgh = fit(load("Metal046A_1K-JPG_Roughness.jpg", "L")); rgh = (rgh - nd.gaussian_filter(rgh, 24)) / 255
        scratch = fit(load("Scratches002_1K-JPG_Opacity.jpg", "L")) / 255
        tone = 1 + grain * 1.5 * wear + .05 * noise(self.rng, 9, 3)
        if brushed:
            tone += brushed * nd.gaussian_filter(self.rng.standard_normal((N, N)), (.6, 30), mode="wrap") * 5
        c = np.broadcast_to(np.asarray(color, np.float32), (N, N, 3)) * tone[..., None] + (scratch * 16 * wear)[..., None]
        m = where[..., None]
        self.rgb = self.rgb * (1 - m) + c * m
        self.rough = self.rough * (1 - where) + np.clip(rough + rgh * .8 - scratch * .2, .15, 1) * where
        self.h += where * (.25 * noise(self.rng, 5, 3) - .8 * scratch * wear)

    def stone(self, where, color, pits=1.0, grain=1.0):
        fine = noise(self.rng, .22, 2)
        speck = np.clip(noise(self.rng, .3, 2) - 1.1, 0, 1.6) - np.clip(-noise(self.rng, .3, 2) - 1.1, 0, 1.6)
        tone = 1 + (.10 * fine + .16 * speck) * grain + .11 * noise(self.rng, 2.6, 6)
        m = where[..., None]
        self.rgb = self.rgb * (1 - m) + np.broadcast_to(np.asarray(color, np.float32), (N, N, 3)) * tone[..., None] * m
        holes = (np.clip(noise(self.rng, .32, 2) - 1.5, 0, 1.5) + np.clip(noise(self.rng, .9, 3) - 1.9, 0, 1) * 2) * pits
        self.rgb *= (1 - .35 * np.clip(holes, 0, 1.4) * where)[..., None]
        self.h += where * (.55 * fine * grain - 3 * holes + 1.5 * noise(self.rng, 1.8, 4))
        self.rough = self.rough * (1 - where) + .88 * where

    def paint(self, where, color, amount=1.0):
        m = (where * amount)[..., None]
        self.rgb = self.rgb * (1 - m) + np.asarray(color, np.float32) * m

    def wear_edges(self, color, much=1.0):
        """Paint rubbed off raised edges, in patches."""
        edge = np.clip(self.h - nd.gaussian_filter(self.h, 4, mode="wrap"), 0, 3) / 3
        patch = .30 * noise(self.rng, 2.2, 5) + .22 * noise(self.rng, .3, 2)
        chips = np.clip((edge + patch - .72) * 5, 0, 1) * (edge > .08) * self.casing
        self.paint(chips * .8 * much, color)
        self.h -= 1.2 * chips * much

    def raised(self, d, up, bevel=.8):
        self.h += up * ramp(d, bevel)

    def seam(self, d, deep=3, width=.28):
        line = np.clip(1 - np.abs(d) / width, 0, 1)
        self.h -= deep * line
        self.rgb *= (1 - .6 * line)[..., None]

    def screw(self, x, y, r=.85, color=(92, 92, 94)):
        d = disc(x, y, r)
        m = cover(d)
        self.h -= 2 * ramp(disc(x, y, r + .35), .3) * (1 - m)
        self.h += m * 2.2 * ramp(d, .5)
        a = self.rng.uniform(0, math.pi)
        slot = cover(np.maximum(np.abs((X - x) * math.sin(a) + (Y - y) * math.cos(a)) - .13, d + .18))
        self.h -= 3 * slot
        self.paint(m, color)
        self.rgb *= (1 - .7 * slot)[..., None]
        self.rough = np.where(m > .5, .45, self.rough)

    def stud(self, x, y, r=1.7):
        """The brass buttons beside the lens."""
        d = disc(x, y, r)
        m = cover(d)
        self.h -= 2.5 * ramp(disc(x, y, r + .5), .4) * (1 - m)
        self.h += m * 7 * np.sqrt(np.clip(1 - (np.hypot(X - x, Y - y) / (r * 1.1)) ** 2, 0, 1))
        self.metal(m, (150, 132, 34), .35, .4)
        self.rgb *= (1 - .55 * cover(np.abs(d) - .22))[..., None]

    # -- glass

    def screen(self, d, deep=7, bulge=5.0, wall=.9):
        """A sheet of dark glass set into the casing, `deep` below its rim."""
        m = cover(d)
        rim = nd.gaussian_filter(self.h, 6)[m > .5].mean() if (m > .5).any() else 0
        sag = nd.gaussian_filter(1 - np.exp(-np.clip(-d, 0, None) / 7), 30)    # round, without mitred corners
        glass = rim - deep + bulge * sag
        lip = np.clip(1 + d / wall, 0, 1)        # the casing's edge drops to the glass
        self.h = np.where(d < 0, np.maximum(glass, glass + (self.h - glass) * lip ** 2 * (d > -wall)), self.h)
        inner = cover(d + wall * .8)
        dark = np.array([7.5, 8.5, 9.0]) * (1 + .5 * np.clip((Y - Y[m > .5].min()) / -14 + 1, 0, 1))[..., None] \
            if (m > .5).any() else 0
        self.rgb = self.rgb * (1 - m[..., None]) * 1 + (self.rgb * .28 * (1 - inner[..., None]) + dark * inner[..., None]) * m[..., None]
        self.casing *= 1 - inner
        self.gloss = np.maximum(self.gloss, inner)

    def lens(self, x, y, r, rim=1.1, glint=True):
        """The red eye: a glass dome in a polished ring."""
        ring = np.abs(disc(x, y, r + rim * .5)) - rim * .5
        m = cover(ring)
        self.h = self.h * (1 - m) + (nd.gaussian_filter(self.h, 8) + 7 * np.sqrt(np.clip(-ring / (rim * .5), 0, 1))) * m
        self.metal(m, (150, 150, 154), .3, .6)
        d = disc(x, y, r)
        m = cover(d)
        q = np.clip(np.hypot(X - x, Y - y) / r, 0, 1)
        self.h = self.h * (1 - m) + (self.h[int(y * U), int(min((x + r + rim * .5) * U, N - 1))] - 9 + 26 * np.sqrt(1 - (q * .93) ** 2)) * m
        # Where Bungie's two lights are: one towards the upper left, one by the middle.
        u, v = (X - x) / r, (Y - y) / r
        blob = lambda a, b, s: np.exp(-((u - a) ** 2 + (v - b) ** 2) / (2 * s * s))
        red = 1.0 * blob(-.38, -.42, .17) + .85 * blob(.06, .02, .17) + .33 * blob(-.15, -.2, .42)
        inner = np.exp(-((q - .62) / .035) ** 2) * .07 + np.exp(-((q - .36) / .03) ** 2) * .08   # the lens's inner rings
        body = np.dstack([14 + 46 * np.clip(.35 + .5 * v + .2 * u, 0, 1) * (1 - q ** 4), 4 + 0 * q, 5 + 0 * q])
        self.rgb = self.rgb * (1 - m[..., None]) + body * m[..., None]
        self.light += (np.dstack([red + inner, red ** 3 * .16, red ** 3 * .10]) * 235 * m[..., None])
        if glint:                                # a ceiling light mirrored in the dome
            a = np.exp(-(((q - .80) / .045) ** 2)) * np.clip(np.cos(np.arctan2(v, u) + 1.9) * 4 - 3.0, 0, 1)
            self.rgb += (a * 120 * m)[..., None]
        self.casing *= 1 - m
        self.gloss = np.maximum(self.gloss, m)

    def led(self, x, y, r, color):
        q = np.hypot(X - x, Y - y) / r
        self.light += np.exp(-np.clip(q - .6, 0, None) ** 2 * 6)[..., None] * (q < 2.4)[..., None] * np.asarray(color, float)

    # -- what the screens show; sizes in Bungie's pixels

    def text(self, x0, y0, x1, y1, words, color, font=MONO):
        """`words` fitted to the box, capitals as tall as it is."""
        f = ImageFont.truetype(font, 200)
        a = f.getbbox(words)
        im = Image.new("L", (a[2] - a[0], a[3] - a[1]))
        ImageDraw.Draw(im).text((-a[0], -a[1]), words, font=f, fill=255)
        self.stamp(im, x0, y0, x1, y1, color)

    def stamp(self, mask, x0, y0, x1, y1, color):
        k = U * SS
        at = round(x0 * k), round(y0 * k)
        mask = mask.resize((max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))), Image.LANCZOS)
        self.ink.paste(Image.new("RGB", mask.size, tuple(int(c) for c in color)), at, mask)

    def line(self, points, color, width=.35):
        k = U * SS
        p = [(x * k, y * k) for x, y in points]
        self.pen.line(p, fill=color, width=max(1, round(width * k)), joint="curve")

    def curve(self, points, color, width=.35, closed=False):
        """A smooth line through the points."""
        p = np.array(points + points[:1] if closed else points, float)
        from scipy.interpolate import make_interp_spline
        t = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        s = make_interp_spline(t, p, k=min(3, len(p) - 1), bc_type="periodic" if closed else None)
        self.line([tuple(v) for v in s(np.linspace(0, t[-1], 80))], color, width)

    def block(self, x0, y0, x1, y1, color):
        k = U * SS
        self.pen.rectangle([round(x0 * k), round(y0 * k), round(x1 * k) - 1, round(y1 * k) - 1], fill=color)

    def meter(self, x0, y0, x1, y1, count, color, fill=.68):
        """Bars side by side that rise and fall: drawn at their full height here,
        and cut off at the level of the moment by levels() in Shaders/bump.frag."""
        pen, wide = ImageDraw.Draw(self.moving), (x1 - x0) / count
        for i in range(count):
            a = x0 + (i + .5 - fill / 2) * wide
            pen.rectangle([round(a * U), round(y0 * U), round((a + fill * wide) * U) - 1, round(y1 * U) - 1], fill=color)
        self.levels = count, x0 / 128, y0 / 128, x1 / 128, y1 / 128

    def runs(self, x0, y0, x1, y1, gap=1, least=60):
        """Where Bungie's marks are in these rows: [start, end, colour] of each word."""
        part = self.old[y0:y1, x0:x1]
        on = part.max((0, 2)) > least
        on = nd.binary_closing(np.r_[False, on, False], np.ones(gap + 1))[1:-1] if gap > 1 else on
        edge = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
        return [(x0 + a, x0 + b, part[:, a:b].reshape(-1, 3).mean(0)) for a, b in zip(edge[::2], edge[1::2])]

    def clear(self, x0, y0, x1, y1):
        """Whether that box is all on glass."""
        part = self.gloss[max(0, round(y0 * U)):round(y1 * U), max(0, round(x0 * U)):round(x1 * U)]
        return part.size and part.min() > .5

    def words(self, x0, y0, x1, y1, color=None, tall=None, at=None, **runs):
        """A line of print: words as long as each of Bungie's dashes. `at`: the
        middle of the line, if not that of the rows."""
        middle, tall = at or (y0 + y1) / 2, tall or (y1 - y0) * .8
        wide = tall * .84                        # a letter and the space after it
        for a, b, mean in self.runs(x0, y0, x1, y1, **runs):
            c = color or (GREEN if mean[1] > mean[0] * 1.5 or mean[2] > mean[0] * .7 else YELLOW if mean[1] > mean[0] * .6 else RED)
            while b - a > wide * .8:
                count = max(1, round((b - a) / wide))
                count = count if count <= 10 else min(10, count - 3)
                fits = [w for w in WORDS if len(w) == count and w != self.last] or ["0" * count]
                self.last = word = fits[int(self.rng.integers(len(fits)))]
                end = min(b, a + count * wide * 1.2)
                if count * wide * 1.2 < b - a < (count + 1) * wide * 1.2:
                    end = b
                if self.clear(a, middle - tall / 2, end, middle + tall / 2):
                    self.text(a + .1, middle - tall / 2, end - .3, middle + tall / 2, word, c)
                a = end + wide * .6

    def emblem(self, cx, cy, r, color=GREEN):
        """The Marathon logo, as in logos.py."""
        k, e = r / 41.5, U * SS
        size = round(2 * r * e)
        v, u = (np.mgrid[0:size, 0:size] + .5) / size * 83 - 41.5
        d = np.maximum(np.hypot(u, v) - 41.5, 2.3 - np.abs(np.hypot(u, v + 14) - 21.45))
        d = np.maximum(d, np.where(v > 6, 2.3 - np.abs(u), -9))
        mask = Image.fromarray((np.clip(.5 - d * k * e, 0, 1) * 255).astype(np.uint8))
        self.stamp(mask, cx - r, cy - r, cx + r, cy + r, color)

    def picture(self, art, x0, y0, x1, y1, gain=1.0, square=False):
        """One of Bungie's own terminal emblems, its edges made sharp."""
        k = U * SS
        size = round((x1 - x0) * k), round((y1 - y0) * k)
        if square:                               # only upright edges: keep them straight
            art = art.resize((art.width * 8, art.height * 8), Image.NEAREST)
        a = np.asarray(art.resize(size, Image.BICUBIC).convert("RGB"), np.float32) / 255 * gain
        v = a.max(2)
        s = nd.gaussian_filter(v, k * .12)
        for level, tone in ((.22, .52), (.72, 1.0)):   # the emblems have a dark and a bright tone
            hue = a[v > level].mean(0) if (v > level).any() else np.zeros(3)
            hue = hue / max(hue.max(), 1e-3) * 255 * tone
            mask = Image.fromarray((np.clip((s - level) * 12 + .5, 0, 1) * 255).astype(np.uint8))
            self.stamp(mask, x0, y0, x1, y1, hue)

    def alien(self, glyphs, x0, y0, x1, y1, color=RED, tall=None, **runs):
        """A line of Pfhor letters over Bungie's: as many as fit in each word."""
        middle, tall = (y0 + y1) / 2, tall or y1 - y0 - .2
        for a, b, _ in self.runs(x0, y0, x1, y1, **runs):
            count = max(1, round((b - a) / tall))
            step = (b - a) / count
            for i in range(count):
                g = glyphs[int(self.rng.integers(len(glyphs)))]
                place = a + i * step + .1, middle - tall / 2, a + (i + 1) * step - .2, middle + tall / 2
                if step > tall * .6 and self.clear(*place):
                    self.stamp(g, *place, color)

    def specks(self, x0, y0, x1, y1):
        """A broken-up picture, cell by cell as Bungie left it."""
        for y in range(y0, y1):
            for x in range(x0, x1):
                c = self.old[y, x]
                if c.max() > 40:
                    self.block(x + .06, y + .1, x + .94, y + .9, tuple(int(v) for v in np.minimum(c * 1.1, 255)))

    # -- finished pictures

    def ridge(self, points, up, wide=.9):
        """A raised rim along a closed outline."""
        d = np.abs(outline(points) + wide)
        self.h += up * np.sqrt(np.clip(1 - (d / wide) ** 2, 0, 1))

    def hairs(self, count, long, bend=.5, wide=(1, 2)):
        """Scratches: thin arcs in all directions, most of them short, 0 to 1."""
        im = Image.new("L", (N * 2, N * 2))
        pen = ImageDraw.Draw(im)
        for _ in range(count):
            x, y = self.rng.uniform(0, N * 2, 2)
            a, turn = self.rng.uniform(0, 2 * math.pi), self.rng.normal(0, bend)
            size = long * U * 2 * self.rng.uniform(.15, 1) ** 2
            p = [(x, y)]
            for _ in range(24):
                x, y, a = x + math.cos(a) * size / 24, y + math.sin(a) * size / 24, a + turn / 24
                p.append((x, y))
            pen.line(p, fill=int(self.rng.uniform(70, 255)), width=int(self.rng.integers(wide[0], wide[1] + 1)))
        a = np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255
        return a * np.clip(.65 + .5 * noise(self.rng, 2, 4), 0, 1)     # not pressed evenly

    def weather(self):
        """Years of use: dirt run down from every joint and ledge, grime in the
        hollows, dents and scratches; on the glass scratches, smears and dust."""
        much, case, h, wrap = self.age, self.casing, self.h, dict(mode="wrap")
        light = np.clip(self.rgb.mean(2) / 190, 0, 1)                   # dirt shows most on white
        ledge = np.clip(nd.gaussian_filter(h, 5, **wrap) - h, 0, 5) / 5
        source = ledge * np.clip(noise(self.rng, .7, 3) - .35, 0, 2)
        column = np.clip(.5 + .6 * nd.gaussian_filter1d(self.rng.standard_normal(N), 3, **wrap) * 3, 0, 1.6)
        fade, run, row = math.exp(-1 / (5.5 * U)), np.zeros_like(h), np.zeros(N)
        for y in range(-N // 2, N):                                     # once round first, as it repeats
            row = row * fade + source[y] * column * .2
            run[y] = row
        run = np.clip(nd.gaussian_filter(run, (2, .8), **wrap), 0, 1)
        hollow = nd.gaussian_filter(ledge, 5, **wrap) * np.clip(.7 + .5 * noise(self.rng, 2.4, 5), 0, 1.4)
        patch = np.clip(noise(self.rng, 7, 6) - .5, 0, 1.4) * .5
        dirt = np.clip((.85 * run + .9 * hollow + .5 * patch) * much, 0, .85) * case
        self.paint(dirt * (.45 + .55 * light), np.array([46, 41, 33]) * (.55 + .45 * light[..., None]))
        self.rough = np.clip(self.rough + .3 * dirt, 0, 1)

        for _ in range(round(16 * much)):
            x, y, r = *self.rng.uniform(0, 128, 2), self.rng.uniform(.8, 2.6)
            self.h -= 3.2 * np.exp(-(np.hypot(X - x, (Y - y) * self.rng.uniform(.7, 1.4)) / r) ** 2) * case
        cut = self.hairs(round(150 * much), 26) * case
        self.h -= 1.6 * cut
        tone = np.where(light[..., None] > .5, np.array([70, 68, 64]), self.rgb * 1.5 + 26)   # down to the metal, or through to what is under the white
        self.paint(cut * .6, tone)

        glass = self.gloss * (1 - case)
        rim = np.clip(nd.gaussian_filter(1 - self.gloss, 14) * 2, 0, 1)
        dust = (rim * np.clip(.5 + .5 * noise(self.rng, 1.4, 4), 0, 1) + .35 * np.clip(noise(self.rng, 9, 5) - .3, 0, 1.5)) * glass * much
        fine = self.hairs(round(110 * much), 60, .8, (1, 1)) * glass
        self.rgb += (dust * 17 + fine * 46)[..., None] * np.array([1, .98, .92])
        self.film = np.clip(dust * .30 + fine * .45, 0, .5)             # what it takes from the picture behind

    def embossed(self):
        """Light from the top left on the casing, as Bungie painted it: lit faces
        on the left and above, dark ones on the right and below, and a shadow
        beside whatever stands out."""
        g = nd.gaussian_filter(self.h, 1.2, mode="wrap")
        dx = (np.roll(g, -1, 1) - np.roll(g, 1, 1)) / 2
        dy = (np.roll(g, -1, 0) - np.roll(g, 1, 0)) / 2
        face = np.tanh((.65 * dx + .76 * dy) * 1.7)
        over = nd.gaussian_filter(np.roll(self.h, (12, 10), (0, 1)), 5, mode="wrap") - self.h
        shadow = np.clip((over - 3) / 16, 0, 1)
        tone = 1 + self.emboss * (np.where(face > 0, 1.15, .72) * face - .5 * shadow)
        return 1 + (np.clip(tone, .2, 2.4) - 1) * self.casing

    def finish(self, out):
        self.film = np.zeros((N, N))
        if self.age:
            self.weather()
        ink = np.asarray(self.ink.resize((N, N), Image.BOX), np.float32) * self.gloss[..., None]
        lines = (1 - .10 * (.5 + .5 * np.cos(Y * 2 * math.pi * 2)))[..., None]      # faint picture lines
        halo = sum(k * np.dstack([nd.gaussian_filter(ink[..., i], s) for i in range(3)])
                   for k, s in ((.30, 3), (.22, 9), (.16, 26)))
        lit = np.clip(ink * lines + halo * (.15 + .85 * self.gloss[..., None]), 0, 255)
        lit = np.clip(lit * np.maximum(self.gloss[..., None], .35) + self.light, 0, 255) * (1 - self.film[..., None])

        h, wrap = self.h, dict(mode="wrap")
        shade = np.ones((N, N))
        for s, k in ((4, .035), (12, .03), (36, .018)):     # corners get less light
            shade -= np.clip(nd.gaussian_filter(h, s, **wrap) - h, 0, None) * k
        shade = np.clip(shade, .3, 1) * self.casing + 1 - self.casing
        grime = np.clip(nd.gaussian_filter(h, 7, **wrap) - h, 0, 4) / 4 * np.clip(.5 + .4 * noise(self.rng, 4, 3), 0, 1)
        if self.emboss:
            shade = shade * self.embossed()
        rgb = self.rgb * shade[..., None] * (1 - .35 * (grime * self.casing)[..., None])
        albedo = np.clip(rgb + lit, 0, 255)

        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
        n = np.dstack([-dx, dy, np.full_like(h, 1.6)])      # green is up the wall
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        rough = np.clip(self.rough + grime * .25, .2, 1) * (1 - self.gloss) + (.2 + .9 * self.film) * self.gloss
        mat = np.dstack([(n[..., 0] + 1) * 127.5, (n[..., 1] + 1) * 127.5, rough * 255])

        lit = np.maximum(lit, np.asarray(self.moving, np.float32) * lines)
        # Solid where it is lit, and fading out with the halo.
        a = lit.max(2)
        alpha = np.clip(a / 48, 0, 1)
        color = np.clip(lit / np.maximum(alpha, 1 / 48)[..., None], 0, 255)
        glow = Image.fromarray(np.dstack([color, alpha * 255]).round().astype(np.uint8), "RGBA")

        save = lambda a, kind, size: Image.fromarray(a.round().astype(np.uint8)).resize((size, size), Image.BOX).save(f"{out}_{kind}.jpg", quality=88)
        save(albedo, "albedo", N)
        save(mat, "bump", N // 2)
        glow.quantize(256, method=Image.Quantize.FASTOCTREE).save(out + "_glow.png", optimize=True)


# Names and numbers from the top and bottom lines of Bungie's terminals.
WORDS = ("0 1 2 4 7 A B 14 42 B4 5F 02 10 802 VT9 CAS 931 UESC 0142 2337 QTERM ACCES LOGON 49C2A REMOTE SYSTEM "
         "VT0920 802.11 931.461 60231.1 CAPTAIN NETWORK UESCTERM OVERRIDE 05.10.23 CYBERACME CAS.QTERM B.4.5-23A "
         "CONNECTION 60231.14VT 05.10.2337").split()


def letters(picture):
    """Pfhor letters cut out of Bungie's picture 1612."""
    a = np.asarray(Image.open(picture).convert("RGB"), np.float32)[..., 0] / 255
    out = []
    for y0, x0, x1 in [(y, x, z) for y in (110, 132, 155, 177, 200, 223) for x, z in ((8, 108), (200, 297))]:
        row = a[y0:y0 + 18, x0:x1]
        on = row.max(0) > .45
        edge = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
        for s, e in zip(edge[::2], edge[1::2]):
            if 11 <= e - s <= 20:
                g = row[:, s:e]
                r = np.flatnonzero(g.max(1) > .45)
                g = g[r[0]:r[-1] + 1]
                big = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((g.shape[1] * 8, g.shape[0] * 8), Image.BICUBIC), np.float32) / 255
                out.append(Image.fromarray((np.clip((nd.gaussian_filter(big, 2) - .5) * 9 + .5, 0, 1) * 255).astype(np.uint8)))
    return out


# ---- parts that several fronts share

def anatomy(f, x, y, bar=True, arm=0):
    """Marathon 2's examination screen: a head and shoulders from the front and
    an arm of bone from the side, as red wire, with notes around them."""
    red, dim = (215, 16, 10), (120, 8, 6)
    at = lambda pts: [(x + a, y + b) for a, b in pts]
    ring = lambda cx, cy, rx, ry, c=red, w=.38: f.curve(
        at([(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)]), c, w, True)
    # From the front: the skull's dome and its inner folds, mirrored.
    ring(24, 20.5, 8.2, 8)
    for k in (.86, .62, .36):
        ring(24, 19.5, 8.2 * k, 7.2 * k, dim, .24)
    for s in (-1, 1):
        m = lambda pts: at([(24 + s * a, b) for a, b in pts])
        f.curve(m([(0, 12.6), (2.6, 15), (3.2, 19), (0, 22.4)]), dim, .24)
        f.curve(m([(6.8, 16), (5, 19), (2, 20.4), (.3, 24.8)]), red, .3)
        f.curve(m([(8, 21), (4.6, 24.8), (0, 29)]), red, .42)
        f.curve(m([(7.8, 23), (7.2, 27), (5, 29.6), (3, 28.6), (0, 29)]), red, .38)
        f.curve(m([(7.8, 22.6), (10.6, 23.6), (12.6, 27), (13, 33), (13, 43.8)]), red, .48)
        f.curve(m([(7.8, 23.8), (10, 24.6), (11.8, 27.6), (12.2, 33), (12.3, 43.8)]), dim, .22)
    for k, c in ((1, red), (.74, dim), (.46, red)):
        ring(24, 35, 4 * k, 5.9 * k, c, .36)
    # From the side: the long bone, its arch, and the hanging end.
    x += arm
    outer = [(43.6, 42), (43.4, 32), (43.6, 23), (45.4, 16.6), (50, 13.4), (56, 12.6), (61, 15.4), (64.6, 20), (66.8, 26), (67.4, 31)]
    inner = [(48.2, 43.6), (47.8, 34), (47.6, 24.6), (48.8, 20.6), (52, 20), (57, 21.6), (61.4, 24), (64.6, 27.4), (66.2, 31)]
    f.curve(at(outer), red, .46)
    f.curve(at(inner), red, .46)
    f.curve(at([(a * .5 + c * .5, b * .5 + d * .5) for (a, b), (c, d) in zip(outer, inner + inner[-1:])][:9]), dim, .24)
    for (a, b), (c, d) in zip(outer, inner + inner[-1:]):
        f.line(at([(a, b), (c, d)]), dim, .22)
    for i in range(8):
        (a, b), (c, d) = outer[i], inner[i + 1]
        f.line(at([(a, b), (c, d)]), dim, .18)
    ring(55.4, 17, 3.4, 2, red, .26)
    ring(60.6, 20, 2, 1.6, red, .26)
    f.line(at([(43.6, 42), (48.2, 42)]), red, .4)
    ring(65.6, 33.6, 2.7, 5.6, red, .4)
    ring(66, 34, 1.3, 3.6, dim, .26)
    f.curve(at([(64, 38), (66, 41), (67.4, 43.6)]), red, .42)
    f.curve(at([(67.8, 37), (68, 40), (67.4, 43.6)]), red, .42)
    x -= arm
    for box_, tall in (((10, 10, 37, 11), 1.5), ((57, 10, 69, 11), 1.5), ((61, 12, 69, 13), 1.4), ((62, 14, 69, 15), 1.4),
                       ((63, 16, 69, 17), 1.4), ((66, 18, 69, 19), 1.4), ((9, 32, 16, 33), 1.5), ((10, 45, 36, 46), 1.5)):
        a, b, c, d = (int(v) for v in (x + box_[0], y + box_[1], x + box_[2], y + box_[3]))
        f.words(a, b, min(c, 128), d, YELLOW, tall)
    for a, b, c, t in ((37, 13, 45, "UESC 14"), (37, 15.6, 44, "0142.05"), (37, 18, 43, "M.19 R"), (37, 21, 43, "REF 42"), (54, 27, 62.6, "CAS.931"),
                       (53, 30, 62, "60231.14"), (56, 32, 60, "VT920"), (33, 38, 40, "05.2337")):
        f.text(x + a, y + b, x + c, y + b + 1.35, t, (18, 190, 40))
    for a, b, c, t in ((9.4, 12, 12.6, "88"), (13.4, 12, 16.4, "21"), (9.4, 14.4, 15.6, "A442"), (9.4, 17, 12, "07"), (13, 17, 15.6, "31"),
                       (9.4, 19.6, 14, "E.14"), (9.4, 21.8, 12, "60"), (39, 24, 42, "R4"), (39.6, 26.6, 42.6, "11"), (40, 29.6, 42, "0")):
        f.text(x + a, y + b, x + c, y + b + 1.7, t, (176, 156, 22))
    last = 69 if bar else 40
    f.block(x + 9, y + 47, x + last, y + 48.7, (14, 128, 30))
    glyph_row(f, x + 10, y + 50.2, x + last - 2, y + 54.4)


def glyph_row(f, x0, y0, x1, y1):
    """S'pht letters: blocks with cuts, as on the bottom of that screen."""
    x = x0
    dim = (176, 156, 20)
    kinds = "abacabdabac"
    i = 0
    while x < x1 - 2:
        w = min((4.4, 1.7, 3.8, 5.2)["abcd".index(kinds[i % len(kinds)])], x1 - x)
        k, i = kinds[i % len(kinds)], i + 1
        if k == "b":
            f.block(x, y0, x + .7, y1, YELLOW)
            f.block(x + 1, y0, x + 1.7, y1, YELLOW)
        else:
            f.block(x, y0, x + w, y1, YELLOW if k != "d" else dim)
            if k == "a":
                f.block(x + w * .55, y0 + .9, x + w, y0 + 1.5, (0, 0, 0))
                f.block(x + w * .55, y0 + .9, x + w * .7, y0 + 2.9, (0, 0, 0))
            elif k == "c":
                f.block(x + .8, y0 + .9, x + w - .8, y1 - .9, (0, 0, 0))
                f.block(x + 1.4, y0 + 1.6, x + w - 1.4, y1 - 1.6, YELLOW)
            else:
                f.block(x + 1, y0 + 1, x + w - 1, y0 + 1.6, (0, 0, 0))
                f.block(x + 1, y1 - 1.6, x + w - 1, y1 - 1, (0, 0, 0))
        x += w + .6


def eye_panel(f, x, y, plate, rim=(150, 150, 148), groove=True):
    """The lens and its three brass buttons in a sunk plate (82,8 to 120,53 of
    the picture when x and y are 0)."""
    if groove:
        f.seam(box(x + 76.6, y + 3.2, x + 125.6, y + 58.8, .6), 7, .7)
    d = box(x + 82, y + 9, x + 119.6, y + 52.4, .8)
    f.h += 7 * ramp(np.abs(d) - 1, .7)
    f.paint(cover(np.abs(d) - 1), rim, .8)
    f.h -= 9 * ramp(d, .8)
    f.metal(cover(d), plate, .55, 1.2)
    f.lens(x + 101, y + 22.4, 9.4)
    s = box(x + 87, y + 35.6, x + 115, y + 42.8, .6)
    f.raised(s, 4, .5)
    f.metal(cover(s), (88, 90, 96), .45, 1, .05)
    for a in (90.4, 101, 111.4):
        f.stud(x + a, y + 39)
    for a, b in ((84.3, 11.3), (117.3, 11.3), (84.3, 50), (117.3, 50)):
        f.screw(x + a, y + b)


def banner(f, y, rows, bar=None):
    """A strip with the Marathon logo between lines of print."""
    for a, b in rows:
        f.words(8, y + a, 53, y + b)
        f.words(73, y + a, 120, y + b)
    if bar:
        f.text(54.4, y + bar, 72.6, y + bar + 1.7, "MARATHON", (16, 190, 34))


def spht(f, pics, x0, y0, x1, y1):
    f.picture(Image.open(os.path.join(pics, "marathon2", "1601.png")).convert("RGB"), x0, y0, x1, y1, square=True)


def pfhor(f, pics, game, x0, y0, x1, y1):
    f.picture(Image.open(os.path.join(pics, *(("marathon2", "1602.png") if game == "marathon2" else ("infinity", "1617.png")))).convert("RGB"),
              x0, y0, x1, y1, 1.0 if game == "marathon2" else 1.28)


# ---- the fronts

def ship(f, pics, game):
    """Marathon: dark steel. Above, the save point's half; below, a terminal."""
    everywhere = np.ones((N, N))
    for y in (0, 64):
        f.raised(box(.3, y + .3, 127.7, y + 63.7, 1.2), 20, 2.2)
        f.h -= 20 * ramp(box(3, y + 2.8, 125, y + 61.2, 1), 2.2)
    f.metal(everywhere, (92, 94, 97), .5, 1.1)
    f.rgb *= np.clip(1 + .13 * noise(f.rng, 4, 6), .6, 1.3)[..., None]      # grime
    f.emboss = .8
    f.age = .9
    f.paint(cover(np.minimum(box(4.4, 4.2, 123.4, 60.6, 1), box(4.4, 68.2, 123.4, 124.6, 1))), (50, 52, 55), .85)

    # The save point: a dark bay with the lens, cooling slots, a card slot.
    bay = box(6, 7, 54.4, 47.4, .8)
    f.h -= 3 * ramp(bay, .6)
    left = box(6.6, 7.6, 30, 46.8, .6)
    f.h -= 3 * ramp(left, .6)
    f.paint(cover(left), (30, 31, 33), .8)
    f.raised(disc(30, 26, 13.4), 15, 2.6)
    f.metal(cover(disc(30, 26, 13.4)), (64, 66, 69), .45, 1)
    f.lens(30, 25.8, 10.2, 1.3)
    for y in (9.6, 13.6, 17.6, 21.6, 25.8, 29.8, 35, 39, 43.4):
        slot = box(44.4, y, 53, y + 1.9, .5)
        f.h += 4 * ramp(slot - .7, .7) - 9 * ramp(slot, .5)
        f.rgb *= (1 - .75 * cover(slot))[..., None]
    drawer = box(6, 49.6, 52.6, 58, .7)
    f.raised(drawer, 15, 2)
    f.metal(cover(drawer), (88, 90, 93), .42, 1, .05)
    mouth = box(10.6, 52.4, 48.6, 55, .9)
    f.h -= 14 * ramp(mouth - .5, 1)
    f.rgb *= (1 - .85 * cover(mouth))[..., None]
    f.paint(cover(box(40.5, 54.2, 46.5, 54.7, .2)), (150, 150, 152))

    f.raised(box(56.4, 7.4, 121.4, 47.6, 1), 8, 1)
    f.h -= 12 * ramp(box(57.8, 9.6, 119.6, 46, .8), 1.4)
    f.screen(box(59, 10.8, 118, 44.6, .8))
    frame = box(56, 48.2, 121, 59, .6)
    f.raised(frame, 13, 1)
    f.h -= 10 * ramp(box(57.2, 49.3, 119.8, 57.9, .5), .9)
    f.metal(cover(frame), (116, 118, 121), .38, .8, .05)
    f.screen(box(58.2, 50.2, 118.8, 57, .5), 7, 2)
    for a, b, c, t in ((62, 66.4, GREEN, "0142"), (67.2, 71, GREEN, "UESC"), (72, 76, GREEN, "802"), (77, 81, GREEN, "11A"), (85, 91, RED, "HOLD"),
                       (93, 95, GREEN, "1"), (96, 100.4, GREEN, "CAS"), (101, 105.4, GREEN, "931"), (106, 110, GREEN, "461"), (111, 113.4, GREEN, "14")):
        f.text(a, 52.4, b, 54.5, t, c)

    # The pattern screen: a body being measured, its traces and its verdict.
    for i, y in enumerate(np.linspace(14, 40.6, 9)):
        f.line([(60.8, y), (63.4 if i % 2 == 0 else 62.2, y)], (18, 150, 34), .3)
    f.line([(61.2, 14), (61.2, 40.8)], (18, 200, 40), .45)
    body = [(67.2, 18.9), (69, 18.6), (71, 18.6), (72.8, 18.9), (74.4, 20), (75, 22.6), (74.8, 29.6), (73.4, 29.9), (73, 23.6), (72.7, 30),
            (72.4, 39.9), (70.5, 39.9), (70.1, 31), (69.9, 31), (69.5, 39.9), (67.6, 39.9), (67.3, 30), (67, 23.6), (66.6, 29.9), (65.2, 29.6), (65, 22.6), (65.6, 20)]
    k = U * SS
    f.pen.polygon([(a * k, b * k) for a, b in body], fill=(22, 235, 44))
    f.pen.ellipse([68.5 * k, 14.2 * k, 71.5 * k, 18.2 * k], fill=(22, 235, 44))
    grown = [(70 + (a - 70) * 1.16 + (.75 if a > 70 else -.75), 28 + (b - 28) * 1.04) for a, b in body]
    f.line(grown + grown[:1], (230, 20, 12), .4)
    f.pen.arc([67.4 * k, 13 * k, 72.6 * k, 19.4 * k], 150, 30, fill=(230, 20, 12), width=round(.4 * k))
    for y in (14.4, 20, 24.6, 30.4, 35.4, 40.4):
        f.line([(62.6, y), (65.4, y)], (190, 14, 10), .3)
    trace = [(85, 17.4), (86.4, 16.6), (87.4, 17.2), (88.6, 15), (89.4, 14), (90.2, 16.6), (91.4, 15.6), (92.6, 17.2), (94, 16.2), (95.4, 17.4)]
    f.line(trace, (235, 24, 14), .38)
    f.line([(85, 18.9), (96.2, 18.9), (96.2, 13.6)], (16, 130, 30), .3)
    f.text(99, 14.2, 105, 15.7, "M.44", (14, 120, 28))
    f.text(107, 16.6, 113.6, 18.2, "ACTIVE", (190, 16, 10))
    f.text(85, 22, 103, 23.5, "SCAN 05.10.2337", (40, 56, 210))
    f.meter(84.6, 24, 105.4, 29, 7, BLUE)
    f.line([(83, 29.6), (105.8, 29.6), (105.8, 22)], (18, 170, 34), .4)
    for y, t in ((22.2, "3.1"), (24.8, "0.7"), (27.4, "9.2")):
        f.text(107.4, y, 110.6, y + 1.5, t, (160, 14, 10))
    # Bungie's "PATTERN ANALYSIS SUCCESSFUL" is left out (Alex, 2027-01-02: "not sure this text is necessary").

    # The terminal: a keypad behind a square collar, two lockers, and the screen.
    bracket = [(45, 70), (50.6, 70), (50.6, 121.8), (26, 121.8), (26, 111), (45, 111)]
    f.metal(cover(outline(bracket)), (66, 68, 71), .45, 1)
    collar = box(11, 79.4, 41.4, 107, 1)
    f.raised(collar, 36, 5.2)
    f.metal(cover(collar), (100, 102, 105), .42, 1)
    f.h -= 16 * ramp(box(17.2, 85, 37.2, 104.4, .6), 1.5)
    f.h += 7 * ramp(box(18.4, 86.1, 36, 103.3, .5), .7)
    f.screen(box(19.8, 87.2, 34.6, 102.2, .5), 4, 2)
    lit = {(0, 0), (0, 2), (2, 0), (2, 2), (1, 2), (0, 5), (2, 5), (0, 1), (2, 4)}
    for r in range(3):
        for c in range(6):
            x, y = 21 + c * 2.05, 89 + r * 2.35
            f.block(x, y, x + 1.6, y + 1.8, (20, 240, 44) if (r, c) in lit else (10, 84, 22))
    f.block(21, 96.9, 33.4, 98.8, (20, 240, 44))
    hollow = np.clip(1 - (np.hypot(X - 9.4, Y - 75.2) / 2.9) ** 2, 0, 1)
    f.h -= 22 * hollow                           # a round hollow, worn bright
    f.paint(np.clip(hollow * 3, 0, 1), (104, 106, 109), .8)
    for d in (box(4.8, 111, 23.8, 121.8, .6), box(26, 111, 44.4, 121.8, .6)):
        f.metal(cover(d), (66, 68, 71), .48, 1.1)
    f.ridge([(4.8, 111), (23.8, 111), (23.8, 121.8), (4.8, 121.8)], 9)
    f.ridge(bracket, 9)
    for y in (113.2, 116, 118.8):
        slot = box(29, y, 36.4, y + 1.3, .4)
        f.h += 3 * ramp(slot - .5, .5) - 8 * ramp(slot, .4)
        f.rgb *= (1 - .75 * cover(slot))[..., None]
    f.raised(box(52.2, 70.4, 121.4, 121.8, 1), 8, 1)
    f.h -= 12 * ramp(box(53.8, 71.8, 119.4, 120.2, .8), 1.4)
    f.screen(box(55, 73, 118, 118.8, .9))
    f.emblem(86.5, 87.3, 6.6)
    f.text(65, 97.1, 109, 100.6, "U.E.S.C. MARATHON", (22, 222, 42))
    f.text(76, 109.2, 97, 110.9, "RESTRICTED ACCESS", (190, 16, 12))
    f.text(85.4, 112, 88.6, 113.3, "TO", (150, 12, 9))
    f.text(76, 114.2, 98, 115.9, "AUTHORIZED PERSONNEL", (190, 16, 12))
    for a, b in ((122.4, 9.5), (122.4, 56), (122.4, 73.5), (122.4, 120)):
        f.screw(a - .1, b, .75)
    f.wear_edges((116, 118, 121), .8)


def frames(f, holes, keep, color, rough, stone, tint=.8):
    """A casing of stone or plates around its screens, with Bungie's stains."""
    old = f.stains(keep)
    mean = old.reshape(-1, 3).mean(0)
    c = np.asarray(color, np.float32) * (1 - tint + tint * old / mean)
    (f.stone if stone else f.metal)(np.ones((N, N)), c, **({"pits": .55} if stone else {"rough": rough}))


def water(f, pics, game):
    """The save point above and the Pfhor terminal below."""
    inf = game == "infinity"
    low = box(6, 70.5, 121.6, 112, .6) if inf else outline(
        [(14, 71), (114, 71), (117.8, 75), (117.8, 108), (113, 112), (14, 112), (10, 107), (10, 75)], .25)
    top = box(7.4, 8, 70.4, 57.2, .6)
    frames(f, None, np.minimum(np.minimum(low, top), box(82, 9, 120, 53)) > 1, (118, 114, 92) if inf else (98, 99, 94), .7, True)
    if inf:
        for d in (box(.3, .5, 76, 62.6, 1), box(77, .5, 127.7, 62.6, 1), box(.3, 64.4, 127.7, 127.5, 1)):
            f.raised(d, 9, 1.1)
        for x in (25, 44, 62, 84, 104):
            f.seam(np.where((Y > 64.5) & (Y < 70) | (Y > 113) & (x % 2 == 0), X - x, 9))
    else:
        f.raised(box(0, 0, 72, 64, 1.5), 9, 2.2)
        f.raised(box(73, 0, 128, 64, 1.5), 7, 2)
        # Blocks around the lower screen, worn and uneven.
        f.h += 9 * ramp(box(-4, 65, 132, 130, 2), 2)
        for x in (22, 27, 42, 64, 69, 88, 97):
            f.seam(np.where(Y > 113, X - x, 9), 3, .35)
        # The blocks slope in to the screen: dark above it, light below.
        here = Y > 65
        slope = np.clip(1 - np.clip(low, 0, None) / 13, 0, 1) * here
        f.h -= 34 * slope
        f.rgb *= (1 + slope * np.where(Y < 71, -.35, np.where(Y > 112, .22, -.12)))[..., None]
        for a, b, c, d in ((0, 65, 14, 72.5), (128, 65, 114, 72.5), (0, 128, 14, 110.5), (128, 128, 113, 110.5)):
            # A round post in each corner.
            along = np.clip(((X - a) * (c - a) + (Y - b) * (d - b)) / ((c - a) ** 2 + (d - b) ** 2), 0, 1)
            off = np.hypot(X - a - along * (c - a), Y - b - along * (d - b))
            round_ = np.sqrt(np.clip(1 - (off / 2.6) ** 2, 0, 1)) * here
            f.h += 24 * round_
            f.rgb *= (1 + .45 * round_ - .45 * np.clip(1 - np.abs(off - 2.8) / .7, 0, 1) * here)[..., None]
    f.h -= 5 * ramp(box(5, 5.4, 72.6, 59.6, .8), 1.4)
    f.screen(top, 6)
    anatomy(f, 0, 0)
    eye_panel(f, 0, 0, *(((74, 72, 44), (168, 163, 132), False) if inf else ((70, 72, 74),)))
    f.h -= 4 * ramp(low - 1.2, 1.4)
    f.screen(low, 7)
    g = letters(os.path.join(pics, "marathon2", "1612.png"))
    for y in (80, 84, 88, 92, 96, 101, 105):
        f.alien(g, 14, y, 26, y + 1, tall=2.1)
    for y in (79, 83, 91, 96, 101, 105):
        f.alien(g, 99, y, 113, y + 1, tall=2.1)
    if inf:
        pfhor(f, pics, game, 47.5, 80, 78.2, 101.5)
    else:
        pfhor(f, pics, game, 44.6, 76.6, 79.4, 105.4)
    f.alien(g, 44, 107, 81, 108, tall=2.1)


def lava(f, pics, game):
    inf = game == "infinity"
    a, b = (box(6, 4.2, 122.4, 25.4, .6), box(6, 36.2, 122.4, 57.4, .6)) if inf else (box(6, 5, 122, 27, .6), box(6, 37, 122, 59, .6))
    c = box(7.4, 72, 70.4, 121.2, .6)
    keep = np.minimum.reduce([a, b, c, box(82, 73, 120, 117)]) > 1
    frames(f, None, keep, (122, 117, 88) if inf else (102, 102, 100), .7, True)
    if inf:
        for d in (box(.3, .6, 127.7, 31, 1), box(.3, 32.6, 127.7, 63, 1), box(.3, 64.6, 76, 127.5, 1), box(77, 64.6, 127.7, 127.5, 1)):
            f.raised(d, 9, 1.1)
        for x in (20, 36, 52, 84, 100, 114):
            f.seam(np.where((Y > 26) & (Y < 31) | (Y > 58) & (Y < 63), X - x, 9))
    else:
        for d in (box(0, 0, 128, 31.6, 1.5), box(0, 32.4, 128, 63.6, 1.5), box(0, 64, 72, 128, 1.5), box(73, 64, 128, 128, 1.5)):
            f.raised(d, 9, 1.8)
    for d in (a, b, c):
        f.h -= 4 * ramp(d - 1.5, 1.4)
        f.screen(d, 6)
    banner(f, 0, ((10, 13), (14, 17), (21, 24)), 22.1)
    f.emblem(63.5, 13.3, 6.9)
    spht(f, pics, 13.8, 39.4, 47, 56.4)
    for p in ((59.4, 39.4, 115.6, 52.8),):
        f.line([(p[0], p[1]), (p[2], p[1]), (p[2], p[3]), (p[0], p[3]), (p[0], p[1])], (200, 16, 10), .7)
    for y, at in ((43, 43.1), (46, 46.1), (48, 49.1)):
        f.words(64, y, 111, y + 1, YELLOW, 2, at)
    f.words(53, 55, 121, 57 if not inf else 56, RED, 1.5)
    anatomy(f, 0, 64)
    eye_panel(f, 0, 64, *(((78, 74, 30), (168, 163, 132), False) if inf else ((72, 73, 76),)))


def sewage(f, pics, game):
    inf = game == "infinity"
    g = letters(os.path.join(pics, "marathon2", "1612.png"))
    if inf:
        a, b = box(5, 5, 123, 27, .5), box(5, 37, 123, 59, .5)
        c, d = box(5, 69, 59, 91, .5), box(5, 101, 59, 123, .5)
        keep = np.minimum.reduce([a, b, c, d, disc(96, 96, 27)]) > 1
        frames(f, None, keep, (124, 122, 102), .6, False)
        for e in (box(2, 2.4, 126, 30, 1), box(2, 34.4, 126, 62, 1), box(2, 66.4, 62, 94, 1), box(2, 98.4, 62, 126, 1), box(66, 66.4, 126, 126, 1)):
            f.raised(e, 10, .9)
        for x in (20, 52, 84):
            f.seam(np.where((Y > 30) & (Y < 34.4) | (Y > 62) & (Y < 66.4), X - x, 9))
    else:
        a, b = box(10, 7, 118, 24, 1), box(10, 39, 118, 56, 1)
        c, d = box(5, 68, 60, 90, .8), box(4.4, 100, 60, 122, .8)
        keep = np.minimum.reduce([a, b, c, d, box(67, 67, 125, 128)]) > 1
        frames(f, None, keep, (92, 90, 84), .7, True)
        for e in (box(0, 0, 128, 31.6, 2), box(0, 32.4, 128, 63.6, 2), box(0, 64.4, 64, 95.6, 2), box(0, 96.4, 64, 128, 2), box(65, 64.4, 128, 128, 2)):
            f.raised(e, 9, 2.2)
        for x in (30, 40, 58, 64, 102, 106):
            f.seam(np.where((Y > 57) & (Y < 64), X - x, 9), 3, .4)
    for e in (a, b, c, d):
        f.h -= 4 * ramp(e - 1.3, 1.3)
        f.screen(e, 6)
    y = 1 if inf else 0
    f.alien(g, 18, 9 + y, 108, 14 + y)
    f.alien(g, 13, 17 + y, 115, 22 + y)
    f.emblem(63.5, 47.4 + y, 6.9)
    banner(f, 32 + y, ((11, 14), (16, 19)))
    f.specks(5, 70, 60, 90)
    spht(f, pics, 14.8, 101.8 + y, 48, 118.8 + y)
    for x in (7, 11, 51, 56):
        f.text(x, 118 + y, x + 2.1, 119.8 + y, str(x % 10), RED)
    if inf:
        f.h -= 9 * ramp(box(68.6, 69, 123.4, 123.4, .8), .8)
        f.paint(cover(box(68.6, 69, 123.4, 123.4, .8)), (62, 63, 64), .85)
        big_eye(f, 96, 96, 24.4, 14, (196, 188, 158))
    else:
        s = box(67, 67, 124, 115, .6)
        f.h -= 4 * ramp(s - 1.3, 1.3)
        f.screen(s, 6)
        anatomy(f, 58, 59, False, -3)
        ring = disc(112.6, 113.6, 13)
        f.raised(ring, 8, 1.6)
        f.casing = np.maximum(f.casing, cover(ring))
        f.gloss *= 1 - cover(ring)
        f.pen.ellipse([v * U * SS for v in (99.4, 100.4, 125.8, 126.8)], fill=(0, 0, 0))
        f.metal(cover(ring), (84, 84, 84), .5, 1.1)
        f.lens(112.6, 113.6, 9.8, 1.2)
        p = box(68, 118, 98, 126.6, .6)
        f.raised(p, 4, .5)
        f.metal(cover(p), (84, 86, 90), .45, 1, .05)
        for x in (72.4, 83, 93.2):
            f.stud(x, 122)


def big_eye(f, x, y, r, lens, ring):
    """The large lens: a bright hoop, a black barrel with fittings, the dome."""
    f.h -= 10 * ramp(disc(x, y, r + 1), 1.2)
    f.metal(cover(disc(x, y, r + 1)), (24, 25, 27), .4, .8)
    hoop = np.abs(disc(x, y, r - .6)) - 1
    f.h += 9 * np.sqrt(np.clip(-hoop, 0, 1))
    f.metal(cover(hoop), ring, .34, .7)
    a = np.arctan2(Y - y, X - x)
    q = np.hypot(X - x, Y - y)
    for k in range(16):                         # ribs around the barrel
        t = (a - k * math.pi / 8 + math.pi) % (2 * math.pi) - math.pi
        rib = np.maximum(np.abs(t * q) - .75, np.abs(q - (r + lens) / 2 - .2) - (r - lens) / 2 + 2.6)
        f.raised(rib, 5, .7)
        f.paint(cover(rib), (52, 53, 56) if k % 5 else (118, 119, 122), .8)
    f.raised(np.abs(q - lens - 1.9) - .8, 5, .7)
    f.lens(x, y, lens, 1.0)


def alien(f, pics, game):
    """Pfhor: eye-shaped screens in hide or rock, and a wall of writing."""
    inf = game == "infinity"
    one, two = oval(64, 15.6, 58.6, 11), oval(64, 47.4, 59.4, 11)
    words_ = outline([(39, 69), (105, 69), (110, 78), (121, 85), (121, 92), (118, 104), (108, 101), (113, 112), (108, 120), (93, 120),
                      (86, 110), (81, 96), (74, 85), (73, 118), (70, 120), (63, 114), (52, 97)], .5)
    keep = np.minimum.reduce([one, two, words_, disc(28, 103.5, 10)]) > 1
    old = f.stains(keep, .8)
    band = (Y < 32).astype(float), ((Y >= 32) & (Y < 64)).astype(float), (Y >= 64).astype(float)
    crack, value = cells(f.rng, 190, 1.25)
    tall = np.clip(crack / 1.4, 0, 1)
    f.stone(np.ones((N, N)), old * 1.45 + 6, .6)
    plates = band[0] + band[1]
    f.h += plates * (7 * np.sqrt(tall) + 1.5 * value)
    line = np.clip(1 - crack / .55, 0, 1) * plates
    if inf:
        f.rgb *= (1 - .7 * line)[..., None]
        f.rough = np.where(plates > 0, .8, f.rough)
    else:
        f.paint(line * band[0], (70, 8, 40), .8)
        f.rgb *= (1 - .7 * line * band[1])[..., None]
        f.rough = np.where(plates > 0, .48, f.rough)       # wet hide
    f.rgb *= (1 + .16 * value * plates)[..., None]
    for d in (one, two):
        f.h += 7 * np.exp(-(np.clip(d - 1, 0, None) / 2) ** 2)       # a lid around each
        f.screen(d, 8, 9, 1.6)
    f.seam(np.where(np.abs(Y - 32) < 2, Y - 32, 9), 5, .6)
    f.seam(np.where(np.abs(Y - 64) < 2, Y - 64, 9), 5, .6)

    # Below: a horn curling around the lens, the writing in hollows beside it.
    bone = outline([(17, 101), (18, 88), (27, 81), (35, 77), (41, 80), (47, 96), (58, 112), (66, 121), (50, 121), (40, 117), (35, 112), (24, 112)], .8)
    f.raised(bone, 10, 5)
    blade = outline([(74.6, 86), (78, 92), (83, 106), (87, 119), (75, 119)], .5)
    f.raised(blade, 10, 4)
    pale = np.clip(cover(np.minimum(bone, blade)), 0, 1)
    f.paint(pale, (104, 106, 140) if not inf else (100, 104, 134), .55)
    f.h += band[2] * (1.6 * noise(f.rng, .8, 2)) * (.4 + pale)
    for off in (0, 1.5):
        groove = np.abs(outline([(36 + off, 78), (42 + off, 97), (58 + off, 120), (0, 120), (0, 60), (30, 60)], .6))
        f.h -= 3 * np.clip(1 - groove / .5, 0, 1) * (bone < 0)
        f.paint(np.clip(1 - groove / .5, 0, 1) * (bone < 0), (16, 62, 78), .7)
    f.h += 5 * np.exp(-(np.clip(words_ - .6, 0, None) / 1.6) ** 2)
    f.screen(words_, 9, 3, 1.3)
    f.lens(28, 103.4, 9.6, .9)
    if not inf:
        f.stud(23, 75, 1.9); f.stud(14, 87.5, 1.9)

    f.emblem(63.5, 13.3, 6.9)
    for a, b, lo, hi in ((10, 13, 16, 111), (14, 17, 10, 117), (19, 22, 18, 109)):
        f.words(lo, a, 53, b)
        f.words(73, a, hi, b)
    f.text(54.4, 22.1, 72.6, 23.8, "MARATHON", (16, 190, 34))
    g = letters(os.path.join(pics, "marathon2", "1612.png"))
    if inf:
        pfhor(f, pics, game, 50.4, 39.6, 75.8, 57)
        for y in (43, 48):
            f.alien(g, 15, y, 46, y + 3)
            f.alien(g, 80, y, 112, y + 3)
    else:
        f.emblem(64, 45, 7, (196, 18, 12))
        for (a, b, c, d) in ((57.6, 41.4, 62, 41.4), (60.6, 38.6, 60.6, 44), (66, 44.6, 70.6, 44.6), (67.6, 41, 67.6, 46.8), (59, 47, 62.4, 47), (62, 45, 62, 50), (66, 49, 69.6, 49)):
            f.line([(a, b), (c, d)], (0, 0, 0), .45)
        for y in (43, 48):
            f.alien(g, 15, y, 55, y + 3)
            f.alien(g, 73, y, 112, y + 3)
        f.alien(g, 47, 54, 82, 56)
    for y in (70, 75, 80, 85, 90, 95, 100, 105, 110, 115):
        f.alien(g, 40, y, 122, y + 3)


def jjaro(f, pics, game):
    """Infinity's white ship."""
    white = (196, 198, 199)
    f.age, f.emboss = 1.15, .55
    low = box(1.8, 66, 124.2, 125.4, 1)
    top = box(3, 3, 123, 59.4, 1)
    f.metal(np.ones((N, N)), (30, 31, 31), .6, 1)
    case = cover(np.minimum(top, low))
    f.raised(top, 12, 1.2)
    f.raised(low, 12, 1.2)
    f.metal(case, white, .42, .7)
    stain = f.stains(np.minimum(box(11, 8, 94, 56), disc(31.5, 95.6, 22.5)) > 1, 1.6).mean(2)
    f.rgb *= (1 - case * (1 - np.clip(.55 + .45 * stain / 190, .72, 1.05)))[..., None]
    # Panel joints.
    for d in (np.where(Y < 8, X - 62, 9), np.where(Y < 8, X - 85.5, 9), np.where(Y > 56, X - 50, 9), np.where((Y > 66) & (Y < 88) | (Y > 112), X - 20.6, 9),
              np.where((Y > 66) & (Y < 78), X - 47.6, 9), np.where((X > 48) & (X < 109), Y - 92, 9), np.where((X > 20) & (X < 72), Y - 120.6, 9),
              np.where(Y > 66, X - 109, 9), np.where((X < 10) & (Y < 60), Y - 17, 9), np.where((X > 109) & (Y > 66), Y - 115, 9)):
        f.seam(np.where((case > .5) & (np.hypot(X - 31.5, Y - 95.6) > 23), d, 9), 4, .25)
    wedge = outline([(65.5, 3), (81.5, 3), (86, 7.4), (61, 7.4)], .15)      # the plate let into the top edge
    f.raised(wedge, 7, .8)
    f.seam(np.where(Y < 8, wedge, 9), 5, .4)
    for y in (17, 23.4, 31.6):                                             # joints and a latch at the sides
        f.seam(np.where((case > .5) & ((X < 8) | (X > 120)), Y - y, 9), 6, .45)
    latch = box(2.6, 24.4, 6.4, 30.6, .5)
    f.raised(latch, -6, .7)
    f.rgb *= (1 - .35 * cover(latch))[..., None]
    for d in (np.where((Y > 42) & (Y < 57), X - 100.8, 9), np.where((X > 100.8) & (X < 108), Y - 48, 9)):
        f.seam(d, 4, .3)
    plate = outline([(20.8, 120.4), (66, 120.4), (72, 125.2), (20.8, 125.2)], .15)
    f.raised(plate, 6, .8)
    shape = box(8.6, 8, 94, 56, .8)
    shape = np.maximum(shape, outline([(8.6 + 15 * (1 - math.sin(t)), 8 + 15 * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, 16)][::-1]
                                       + [(96, 8), (96, 58), (8.6, 58)][:3]))
    f.h -= 3 * ramp(shape - 1, 1)
    f.screen(shape, 7)
    # The screen: a border, the emblem, a list, and its question.
    line = ([(10.6, 53.4)] + [(10.6 + 13 * (1 - math.cos(t)), 10.3 + 13 * (1 - math.sin(t))) for t in np.linspace(0, math.pi / 2, 16)]
            + [(91.6, 10.3), (91.6, 53.4), (10.6, 53.4)])
    f.line(line, (14, 150, 32), .55)
    jj = Image.open(os.path.join(pics, "infinity", "1610.png")).convert("RGB")
    f.picture(jj.crop((15, 15, 145, 145)), 29, 17, 56, 44.2)
    for y in (13, 17, 20, 24, 27, 31):
        f.words(66, y, 90, y + 2, (186, 16, 12), 1.8, gap=2, least=30)
    for y in (37, 40):
        f.words(72, y, 90, y + 2, (178, 158, 22), 1.8, gap=2, least=30)
    f.text(14, 48.1, 70.4, 51.3, "Talking are you tough guy?", (20, 205, 40))
    # Its controls.
    lamp = box(96, 13, 106, 23, .4)
    f.screen(lamp, 3, 1, .5)
    f.block(97.2, 14.2, 105, 21.8, (240, 222, 26))
    for y, c in ((29.4, (120, 120, 122)), (39, (34, 35, 36))):
        knob(f, 100.8, y, 3.2, c)
    strip = box(108, 8, 119.8, 56, .5)
    f.h -= 6 * ramp(strip, .6)
    f.metal(cover(strip), (22, 23, 24), .45, .8)
    knob(f, 113.8, 14, 4.6, (150, 152, 154)); f.led(113.8, 14, 1.1, (24, 200, 44))
    dial = disc(114.6, 27.6, 5)
    f.h -= 2 * ramp(dial, .6)
    f.metal(cover(np.maximum(dial, (X - 114.6) + (Y - 27.6))), (196, 198, 198), .4, .6)
    tube = box(111, 36, 117, 52, 1.4)
    f.raised(tube, 6, 2.6)
    f.metal(cover(tube), (52, 53, 55), .3, .7)
    for y in (48, 50):
        f.paint(cover(np.maximum(tube, np.abs(Y - y) - .5)), (190, 168, 24))
    # Below: the large lens on its arm, grilles, a locker.
    big_eye(f, 31.5, 95.6, 21.4, 12.6, (206, 208, 209))
    clasp = box(52, 86, 60, 108.4, .8)
    f.raised(clasp, 7, 1)
    f.metal(cover(clasp), white, .4, .7)
    rail = box(60, 93.2, 109, 100, .5)
    f.h -= 9 * ramp(rail, .7)
    f.metal(cover(rail), (44, 45, 47), .35, .8, .08)
    f.h += 5 * ramp(box(60, 95.2, 109, 98, 1), 1.2)
    door = box(71.6, 107.6, 79.6, 125, .6)
    f.raised(door, 4, .6)
    f.screen(box(74.2, 111, 78.2, 114.6, .6), 3, 1, .4); f.block(75.2, 111.8, 77.2, 113.8, (50, 120, 230))
    for x in (80, 86, 92, 98, 104):
        slot = box(x + .2, 101.4, x + 4.2, 125, .8)
        f.h -= 10 * ramp(slot, 1.2)
        f.metal(cover(slot), (26, 27, 28), .5, .8)
        f.h += 6 * ramp(box(x + 2.4, 101.4, x + 4, 125, .6), .7)
        f.metal(cover(box(x + 2.5, 102, x + 3.9, 124.4, .6)), (150, 152, 153), .38, .7)
    f.screen(box(110.6, 73, 122.6, 85, .5), 4, 1.5, .5)
    f.block(112.6, 77.4, 120.8, 83, (26, 74, 150))
    f.text(113.2, 74.6, 120.2, 76.2, "UESC 14", (30, 90, 180))
    knob(f, 116.6, 92.8, 4, (40, 41, 42)); f.led(116.6, 92.8, 1, (24, 200, 44))
    knob(f, 116.6, 104, 4, (30, 31, 32))
    for a, b in ((5.4, 5.4), (120.8, 57.2), (5.4, 57.2), (4.6, 68.8), (4.6, 122.6), (121.6, 68.8), (121.6, 122.6), (62.6, 68.8), (68, 122.8)):
        f.screw(a, b, .8, (150, 152, 154))
    f.wear_edges((84, 84, 82), .95)                 # the white is paint: dark metal under it


def knob(f, x, y, r, color):
    f.h -= 5 * ramp(disc(x, y, r + .6), .6)
    f.rgb *= (1 - .6 * cover(disc(x, y, r + .6)))[..., None]
    f.raised(disc(x, y, r - .3), 9, 1)
    f.metal(cover(disc(x, y, r - .3)), color, .4, .7)
    f.h -= 4 * ramp(disc(x, y, r * .55), .7)
    f.rgb *= (1 - .5 * cover(disc(x, y, r * .55)))[..., None]


FRONTS = {
    "marathon": {8: (0, ship)},
    "marathon2": {17: (4, water), 18: (4, lava), 19: (4, sewage), 21: (4, alien)},
    "infinity": {17: (4, water), 18: (4, lava), 19: (4, sewage), 20: (4, jjaro), 21: (4, alien)},
}


def main(game, shapes, pics, plugin, only):
    mml = os.path.join(plugin, "textures.mml")
    text = open(mml).read()
    for coll, (bitmap, draw) in FRONTS[game].items():
        if only and coll not in only:
            continue
        name = f"c{coll:02d}_b{bitmap:03d}"
        f = Front(os.path.join(shapes, name + ".png"), coll * 1000 + len(game))
        draw(f, pics, game)
        f.finish(os.path.join(plugin, "textures", name))
        old = rf'<texture coll="{coll}" bitmap="{bitmap}" [^>]*/>'
        new = (f'<texture coll="{coll}" bitmap="{bitmap}" offset_image="textures/{name}_bump.jpg" normal_image="textures/{name}_albedo.jpg" '
               f'glow_image="textures/{name}_glow.png" minimum_glow_intensity="0.7"')
        if f.levels:
            new += ' levels="%d" levels_left="%.4f" levels_top="%.4f" levels_right="%.4f" levels_bottom="%.4f"' % f.levels
        new += "/>"
        text, count = re.subn(old, new, text)
        print(game, name, "listed" if count == 1 else f"LISTED {count} TIMES")
    open(mml, "w").write(text)


if __name__ == "__main__":
    main(*sys.argv[1:5], [int(c) for c in sys.argv[5:]])
