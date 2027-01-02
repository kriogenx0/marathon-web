"""A small drawing kit for Marathon 1's walls, drawn anew as real materials.

A wall is described in the original picture's own pixels (0 to 128 each way, y
down) as plates, grooves, bolts, vents, paint and glass. Each has a real height,
from which the relief, the worn edges and the dirt in the corners follow. The
colours and stains of plain surfaces come from Bungie's picture, so every wall
keeps its look; what is drawn here is everything that 128 pixels could not hold.
Everything wraps round, so the walls tile without a seam.
"""
import functools
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

N = int(os.environ.get("WALL_SIZE", 1024))    # size of the finished picture; 512 is quicker to try things with
S = N / 128             # finished pixels to one of the original's
HERE = os.path.dirname(os.path.abspath(__file__))
DETAIL = os.path.join(HERE, "..", "texture-upscale", "detail")
FONTS = os.path.join(HERE, "..", "..", "web", "fonts")
Y, X = (np.mgrid[0:N, 0:N].astype(np.float32) + .5) / S


# ---- numbers ----------------------------------------------------------------
def step(a, b, v):
    """Smooth 0 to 1 as v goes from a to b."""
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


@functools.lru_cache(8)
def _freq(n):
    return np.fft.fftfreq(n)[:, None].astype(np.float32), np.fft.rfftfreq(n)[None].astype(np.float32)


def blur(a, sigma, sy=None):
    """Gaussian blur of a repeating picture; sigma in original pixels."""
    n = a.shape[0]
    fy, fx = _freq(n)
    k = n / 128
    g = np.exp(-2 * np.pi ** 2 * ((fx * sigma * k) ** 2 + (fy * (sigma if sy is None else sy) * k) ** 2))
    one = lambda p: np.fft.irfft2(np.fft.rfft2(p) * g, s=p.shape).astype(np.float32)
    return one(a) if a.ndim == 2 else np.dstack([one(a[..., i]) for i in range(a.shape[2])])


def noise(seed, lo, hi, beta=1.0, stretch=(1, 1)):
    """Repeating noise of spread 1, with lo to hi waves across the wall. beta:
    how much weaker fine waves are. stretch: (x, y), longer that way."""
    rng = np.random.default_rng(seed)
    fy, fx = _freq(N)
    f = np.hypot(fx * N * stretch[0], fy * N * stretch[1])
    amp = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-3) ** -beta, 0)
    z = np.fft.irfft2(amp * np.exp(2j * np.pi * rng.random(f.shape)), s=(N, N))
    return (z / z.std()).astype(np.float32)


def sample(a, x, y):
    """Smooth look-up of a small repeating picture at original pixels x, y."""
    n = a.shape[0]
    u, v = x * n / 128 - .5, y * n / 128 - .5
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i, v - j
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    if a.ndim == 3:
        fu, fv = fu[..., None], fv[..., None]
    at = lambda di, dj: a[(j + dj) % n, (i + di) % n]
    return ((at(0, 0) * (1 - fu) + at(1, 0) * fu) * (1 - fv) + (at(0, 1) * (1 - fu) + at(1, 1) * fu) * fv).astype(np.float32)


# ---- shapes: distance to the edge in original pixels, negative inside --------
def _from(c, v):
    return (v - c + 64) % 128 - 64


def box(x0, y0, x1, y1, r=.5):
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    r = min(r, hx, hy)
    dx, dy = abs(_from((x0 + x1) / 2, X)) - hx + r, abs(_from((y0 + y1) / 2, Y)) - hy + r
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r


def row(y0, y1):
    return abs(_from((y0 + y1) / 2, Y)) - (y1 - y0) / 2


def col(x0, x1):
    return abs(_from((x0 + x1) / 2, X)) - (x1 - x0) / 2


def disc(x, y, r, ry=None):
    dx, dy = _from(x, X), _from(y, Y)
    if ry is None:
        return np.hypot(dx, dy) - r
    k = np.hypot(dx / r, dy / ry)
    return (k - 1) * k / np.maximum(np.hypot(dx / r ** 2, dy / ry ** 2), 1e-4)


def ring(x, y, r, w):
    return abs(disc(x, y, r)) - w / 2


def seg(x0, y0, x1, y1, w=1):
    """A line with round ends, w wide."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    px, py, ax, ay = _from(cx, X), _from(cy, Y), (x1 - x0) / 2, (y1 - y0) / 2
    t = np.clip((px * ax + py * ay) / max(ax * ax + ay * ay, 1e-6), -1, 1)
    return np.hypot(px - t * ax, py - t * ay) - w / 2


def path(points, w=1):
    return functools.reduce(np.minimum, (seg(*a, *b, w) for a, b in zip(points, points[1:])))


def poly(*points):
    p = np.array(points, np.float32)
    c = (p.min(0) + p.max(0)) / 2
    px, py = _from(c[0], X), _from(c[1], Y)
    q = p - c
    d, inside = np.full((N, N), 1e9, np.float32), np.ones((N, N), np.float32)
    for (ax, ay), (bx, by) in zip(q, np.roll(q, 1, 0)):
        ex, ey, wx, wy = bx - ax, by - ay, px - ax, py - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        a, b, c3 = py >= ay, py < by, ex * wy > ey * wx
        inside = np.where((a & b & c3) | (~a & ~b & ~c3), -inside, inside)
    return inside * np.sqrt(d)


def smooth_path(points, w=1, closed=False):
    """A path through the points with the corners rounded off."""
    p = [np.array(q, float) for q in points]
    for _ in range(2):
        n = len(p)
        cut = [] if closed else [p[0]]
        for i in range(n if closed else n - 1):
            a, b = p[i], p[(i + 1) % n]
            cut += [a * .75 + b * .25, a * .25 + b * .75]
        p = cut if closed else cut + [p[-1]]
    if closed:
        return p
    return path([tuple(q) for q in p], w)


def blob(*points):
    """A filled shape with round corners."""
    return poly(*smooth_path(points, closed=True))


def below(x0, x1, y):
    """Between x0 and x1, from y down to the bottom of the picture."""
    return np.maximum(col(x0, x1), y - Y)


def grow(d, by):
    return d - by


def both(a, b):
    return np.maximum(a, b)


def either(*d):
    return functools.reduce(np.minimum, d)


def less(a, b):
    return np.maximum(a, -b)


def inside(d, soft=.12):
    """How much of each finished pixel is inside the shape."""
    return step(soft, -soft, d)


# ---- scanned detail (CC0, see tools/texture-upscale/detail) -----------------
@functools.lru_cache(1)
def scans():
    def img(name):
        return np.asarray(Image.open(os.path.join(DETAIL, name)).convert("L").resize((N, N), Image.LANCZOS), np.float32) / 255
    c, r = img("Metal046A_1K-JPG_Color.jpg"), img("Metal046A_1K-JPG_Roughness.jpg")
    return c - blur(c, 14), r - blur(r, 14), img("Scratches002_1K-JPG_Opacity.jpg")


def rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def lum(a):
    return .3 * a[..., 0] + .59 * a[..., 1] + .11 * a[..., 2]


YELLOW, BLACK, WHITE, RED, BLUE = "c9a51c", "1c1b1a", "cfcdc6", "8f1a14", "1d2386"


class Wall:
    """mat: what it is made of, unless a part says otherwise. tone: how blurred
    (original pixels) the stains taken from Bungie's picture are."""

    def __init__(self, original, seed, mat="paint", tone=3, dirt=1.0, wear=1.0, keep=.55, drip=1.0, rim=1.0, gain=1.25):
        self.o = np.asarray(original.convert("RGB").crop((0, 0, 128, 128)), np.float32) / 255
        self.seed, self.tone, self.dirt, self.wear, self.keep = seed, tone, dirt, wear, keep
        self.drip, self.rim, self.most = drip, rim, gain
        zero = lambda: np.zeros((N, N), np.float32)
        self.h, self.edges = zero(), zero() + 99      # height; distance to drawn edges
        self.region = np.zeros((N, N), np.int16)      # surfaces whose stains don't mix
        self.regions = 1
        self.ink, self.a = np.zeros((N, N, 3), np.float32), zero()     # paint over the toned surface
        self.mul, self.r, self.fine = zero() + 1, zero() + .6, zero()
        self.bare = zero() + 1          # takes wear and dirt
        self.light = zero()             # gives light: no dirt or shade
        self.glow = np.zeros((N, N, 3), np.float32)     # what also shows in the dark
        self.halos = {}                 # {colour: light added to the picture}, from switches.glow
        self.warp = [noise(self.n(90 + i), 3, 90, 1.1) for i in range(2)]
        self.made_of(mat)

    def n(self, k):
        return self.seed * 1000 + k

    # -- materials: colour grain, fine height, roughness --
    def _mat(self, name):
        col_s, rough_s, scr = scans()
        rng = np.random.default_rng(self.n(1))
        ox, oy = rng.integers(0, N, 2)
        col_s, rough_s, scr = (np.roll(p, (oy, ox), (0, 1)) for p in (col_s, rough_s, scr))
        n = lambda k, *a, **kw: noise(self.n(k), *a, **kw)
        if name == "paint":       # painted steel
            return 1 + .035 * n(10, 3, 40) + .5 * col_s + .1 * scr, .012 * n(11, 60, 260, .3) - .05 * scr, \
                .5 + .07 * n(12, 2, 30) + .5 * rough_s - .1 * scr
        if name == "steel":       # bare rolled steel
            b = n(13, 8, 500, .4, stretch=(.05, 1))
            return 1 + .05 * n(10, 3, 30) + 1.1 * col_s + .03 * b + .2 * scr, .012 * b - .06 * scr, \
                .42 + .09 * n(12, 2, 30) + .8 * rough_s - .12 * scr
        if name == "concrete":    # cast, with pores and fine sand
            sand = n(14, 120, 500, 0)
            pore = step(2.5, 3.0, n(15, 50, 260, .5))
            return 1 + .05 * n(10, 3, 60) + .045 * sand - .3 * pore, \
                .06 * n(16, 6, 60, .8) + .025 * sand - .35 * pore, .86 + .05 * n(12, 3, 40)
        if name == "rock":        # split or hewn
            return 1 + .07 * n(10, 3, 90, .8) + .05 * n(14, 100, 500, .1), \
                .27 * n(16, 5, 120, 1.25) + .03 * n(17, 120, 500, .1), .84 + .06 * n(12, 3, 40)
        if name == "cast":        # cast or corroded iron
            return 1 + .07 * n(10, 3, 90, .7) + .06 * n(14, 90, 500, .2) + .5 * col_s, \
                .07 * n(16, 20, 300, .5) + .02 * n(17, 150, 500, 0), .74 + .08 * n(12, 3, 50) + .5 * rough_s
        if name == "hide":        # the aliens' grown, leathery shell
            cell = np.minimum(abs(n(16, 14, 60, .3)), 1.2)
            crease = step(.3, 0, cell)
            return 1 + .07 * n(10, 3, 60) + .04 * n(14, 90, 400, .2) - .07 * crease, \
                .05 * cell + .03 * n(18, 20, 90, .6) + .02 * n(17, 60, 300, .4), .5 + .1 * n(12, 3, 40) + .15 * crease
        if name == "glass":
            return 1 + .01 * n(10, 3, 20), 0 * X, .16 + .05 * n(12, 2, 20) + .1 * rough_s
        if name == "gloss":       # enamel, plastic
            return 1 + .02 * n(10, 3, 40), .004 * n(11, 60, 260, .3), .32 + .06 * n(12, 2, 30) + .3 * rough_s
        raise KeyError(name)

    def made_of(self, mat, d=None):
        m, f, r = self._mat(mat)
        a = 1 if d is None else inside(d)
        self.mul, self.fine, self.r = (o + a * (v - o) for o, v in ((self.mul, m), (self.fine, f), (self.r, r)))
        return self

    # -- parts --
    def edge(self, d):
        self.edges = np.minimum(self.edges, abs(d))

    def area(self, d, mat=None):
        """A surface of its own: its stains don't mix with its neighbours'."""
        self.region = np.where(d < 0, self.regions, self.region)
        self.regions += 1
        if mat:
            self.made_of(mat, d)
        return self

    def ignore(self, d):
        """Leaves this part of Bungie's picture out of the stains."""
        self.edges = np.where(d < 0, 0, self.edges)
        return self

    def up(self, d, h=1.0, bevel=1.0, area=True, mat=None):
        """Raises the shape by h original pixels (or sinks it, if negative),
        with a slope `bevel` wide inside its edge."""
        t = np.clip(-d / bevel, 0, 1)
        self.h = self.h + h * np.sin(t * np.pi / 2)
        self.edge(d)
        if area:
            self.area(d, mat)
        return self

    def seam(self, d, depth=.8, width=.7):
        """A joint along the edge of a shape, or along a line."""
        self.h = self.h - depth * step(width, 0, abs(d))
        self.edge(d)
        return self

    def paint(self, d, colour, a=1.0, mat=None, wear=0.0, bare=None, edge=True):
        """Colours the shape. wear: how much of it has flaked off."""
        m = inside(d) * a
        if wear:
            flake = noise(self.n(40), 4, 200, 1.0) + .5 * noise(self.n(41), 40, 400, .5)
            m = m * step(2.6 - wear * 2.2, 2.3 - wear * 2.2, flake)
        c = rgb(colour) if isinstance(colour, str) else colour
        self.ink = self.ink * (1 - m[..., None]) + c * m[..., None]
        self.a = self.a * (1 - m) + m
        if edge:
            self.edge(d)
        if mat:
            self.made_of(mat, d)
        if bare is not None:
            self.bare = self.bare * (1 - m) + bare * m
        return self

    def dome(self, x, y, r, h=None, colour=None, mat="steel", ry=None):
        h = r * .7 if h is None else h
        d = disc(x, y, r, ry)
        k = np.clip(1 + d / min(r, ry or r), 0, 1)
        self.h = np.where(d < 0, np.maximum(self.h, self.h.min()) + h * np.sqrt(1 - k * k), self.h)
        self.h = self.h - .5 * step(.9, 0, abs(d))
        self.edge(d)
        self.area(grow(d, .3), mat)
        if colour:
            self.paint(d, colour)
            dy, dx = _from(y, Y) / (ry or r), _from(x, X) / r
            # What a shiny ball shows of the room: light above, floor below.
            self.ink *= (1 + inside(d) * (.28 * step(.5, -.8, dy) - .35 * step(-.1, .9, dy) - .1 * dx))[..., None]
        return self

    def bolt(self, *spots, r=1.6, colour="8d8c88"):
        for x, y in spots:
            self.h = self.h - .35 * step(r * 1.7, r * 1.2, disc(x, y, 0))
            d = disc(x, y, r)
            self.h = self.h + .9 * np.sqrt(np.clip(1 - np.clip(1 + d / r, 0, 1) ** 2, 0, 1)) * (d < 0)
            a = (self.seed * 37 + x * 13 + y * 7) % 3.14
            slot = seg(x - r * .6 * np.cos(a), y - r * .6 * np.sin(a), x + r * .6 * np.cos(a), y + r * .6 * np.sin(a), r * .28)
            self.h = self.h - .5 * inside(slot)
            self.edge(d)
            if colour:
                self.paint(d, colour, mat="steel")
                self.paint(slot, "26241f")
        return self

    def vent(self, x0, y0, x1, y1, n, across=True, dark="0e0d0c", fill=.5, depth=2.0, r=.6):
        """n slots. across: each runs left to right."""
        for i in range(n):
            if across:
                p = (y1 - y0) / n
                d = box(x0, y0 + p * (i + .5 - fill / 2), x1, y0 + p * (i + .5 + fill / 2), r)
            else:
                p = (x1 - x0) / n
                d = box(x0 + p * (i + .5 - fill / 2), y0, x0 + p * (i + .5 + fill / 2), y1, r)
            self.h = self.h - depth * np.clip(-d / .5, 0, 1) + .25 * step(.9, 0, abs(d - .5))
            self.paint(d, dark, .94)
        return self

    def hole(self, d, depth=3.0, colour="080807", bevel=.7):
        self.up(d, -depth, bevel, area=False)
        return self.paint(grow(d, -bevel * .4), colour, mat="cast")

    def lens(self, x, y, r, colour="0b0c0e", rim="6f6e6b", ry=None, glint=.5):
        """Dark glass in a metal ring."""
        ry = ry or r
        d = disc(x, y, r, ry)
        if rim:
            self.h = self.h + .8 * step(.9, .2, abs(d - .5))
            self.paint(grow(d, 1.1), rim, mat="steel")
        self.paint(d, colour, mat="glass", bare=.15)
        u, v = _from(x, X) / r, _from(y, Y) / ry
        k = np.clip(1 - u * u - v * v, 0, 1)
        self.h = np.where(d < 0, self.h + r * .3 * np.sqrt(k), self.h)
        shine = glint * (.5 * np.exp(-((u + .38) ** 2 / .05 + (v + .45) ** 2 / .035)) + .12 * step(.1, -.9, v)
                         + .07 * step(.5, 1, v)) * inside(d)
        self.ink += shine[..., None]
        self.edge(d)
        return self

    def lamp(self, d, colour="e9e6da", frame=True, cell=1.9):
        """A light behind a ribbed diffuser."""
        if frame:
            self.h = self.h + .6 * step(1.3, .4, abs(d - .7))
            self.area(grow(d, 1.4))
        rib = np.cos(X * 2 * np.pi / cell) * np.cos(Y * 2 * np.pi / cell)
        fall = .8 + .2 * step(0, 4, -d)
        self.paint(d, rgb(colour) * (fall * (1 + .025 * rib))[..., None], mat="glass", bare=.12)
        self.h = self.h - 1.0 * np.clip(-d / .6, 0, 1) + .05 * rib * inside(d)
        self.light = np.maximum(self.light, inside(d))
        self.r = self.r + inside(d) * (.6 - self.r)
        return self

    def stripes(self, d, one=YELLOW, two=BLACK, wear=.25, fit=None, chevron=None):
        """Warning stripes that lie where the original's do. fit: the box
        (x0, y0, x1, y1) to find them in; chevron: x of the fold."""
        x0, y0, x1, y1 = fit
        part = lum(self.o[y0:y1, x0:x1])
        part = part - part.mean()
        yy, xx = np.mgrid[y0:y1, x0:x1] + .5
        fold = (lambda x: abs(x - chevron)) if chevron is not None else (lambda x: x)
        best = (-1,)
        for slope in ((1, -1) if chevron is not None else (1, -1, .8, -.8, 1.25, -1.25)):
            for period in np.arange(7, 36, .25):
                z = (part * np.exp(-2j * np.pi * (fold(xx) + slope * yy) / period)).sum()
                if abs(z) > best[0]:
                    best = (abs(z), slope, period, np.angle(z))
        _, slope, period, phase = best
        t = (fold(X) + slope * Y) / period + phase / 2 / np.pi
        k = np.cos(2 * np.pi * t) * period / (2 * np.pi * 1.4)
        edge = step(-.1, .1, k)[..., None]
        self.paint(d, rgb(two) * (1 - edge) + rgb(one) * edge, wear=wear, mat="paint")
        return self

    def pick(self, test, soften=.8, rough=.5, where=None, need=.5):
        """The pixels of Bungie's picture that pass the test, as a shape with a
        natural outline. where: only inside this shape."""
        m = blur(test(*np.moveaxis(self.o, 2, 0)).astype(np.float32), soften)
        m = sample(m, X + rough * self.warp[0], Y + rough * self.warp[1])
        d = (need - m) * 2 / need
        return d if where is None else both(d, where)

    def display(self, x0, y0, x1, y1, gain=1.15, r=.8):
        """A lit screen: what Bungie drew, as the dots of a real display."""
        d = box(x0, y0, x1, y1, r)
        u, v = np.clip(X, 0, 127.99), np.clip(Y, 0, 127.99)
        soft = sample(blur(self.o, .45), (np.floor(u * 2) + .5) / 2, (np.floor(v * 2) + .5) / 2)
        grid = .72 + .28 * step(.5, .3, np.maximum(abs(u * 2 % 1 - .5), abs(v * 2 % 1 - .5)))[..., None]
        c = np.clip((soft * 1.35 - .08) * grid * gain, 0, 1) + rgb("07090a")
        c = c + (.05 * step(18, -6, (X - x0) + (Y - y0)) * (1 - lum(c)))[..., None]
        self.up(d, -.8, .6, area=False)
        self.paint(d, c, mat="glass", bare=.08)
        self.light = np.maximum(self.light, inside(d) * step(.1, .4, soft.max(2)))
        return self

    def photo(self, d, mat="glass", gain=1.0, light=0.0):
        """Bungie's own picture, smoothed: for figures that have no other source."""
        c = sample(blur(self.o, .55), X + .35 * self.warp[0], Y + .35 * self.warp[1])
        self.paint(d, np.clip(c * gain, 0, 1), mat=mat, bare=.2)
        self.light = np.maximum(self.light, light * inside(d))
        return self

    def emboss(self, h, soften=.8, d=None):
        """Height from the light and dark of Bungie's picture, for grown shapes."""
        k = sample(blur(lum(self.o), soften), X + .3 * self.warp[0], Y + .3 * self.warp[1])
        k = blur(k, .6)     # the picture's own pixels must not show
        self.h = self.h + h * k * (1 if d is None else inside(d, 1))
        return self

    def sticker(self, d, colour="cfccc0", wear=.12):
        """Printed paper or plastic stuck on."""
        self.h = self.h + .12 * inside(d)
        return self.paint(d, colour, wear=wear, mat="gloss")

    def write(self, text, x0, y0, x1, y1, colour, wear=.15, up=False, bold=True):
        """Lettering that fills the box. up: reads from bottom to top."""
        name = next(f for f in sorted(os.listdir(FONTS)) if f.endswith(".ttf") and ("Bold" in f) == bold and "Italic" not in f)
        font = ImageFont.truetype(os.path.join(FONTS, name), 160)
        l, t, r, b = font.getbbox(text)
        im = Image.new("L", (r - l, b - t))
        ImageDraw.Draw(im).text((-l, -t), text, 255, font)
        if up:
            im = im.transpose(Image.ROTATE_90)
        w, h = round((x1 - x0) * S), round((y1 - y0) * S)
        full = Image.new("L", (N, N))
        full.paste(im.resize((max(w, 1), max(h, 1)), Image.LANCZOS), (round(x0 * S), round(y0 * S)))
        m = np.asarray(full, np.float32) / 255
        return self.ignore(box(x0, y0, x1, y1)).paint((.5 - m) * .24, colour, wear=wear, mat="paint", edge=False)

    def decal(self, d, test, colour, wear=.1, rough=.15, soften=.5):
        """A marking too small to read in the original, kept as it is."""
        return self.paint(self.pick(test, soften, rough, d), colour, wear=wear)

    def flake(self, d, depth=.25, under="8b8680", rim="2c2724", mat="cast"):
        """Paint gone from a patch, down to the metal, with a lifted rim."""
        self.h = self.h - depth * step(.25, -.25, d)
        if rim:
            self.paint(d - .9 * step(-1, 1.5, self.warp[0]), rim, .75)
        self.area(d)
        c = rgb(under) * (1 + .12 * noise(self.n(44), 3, 60, .7))[..., None]
        return self.paint(d, c, mat=mat)

    def rust(self, d, amount=.8, colour="6a3a20"):
        """Rust that feathers out from the shape."""
        k = step(1.5, -1.5, d + 1.1 * noise(self.n(50), 4, 200, .9)) * amount
        c = rgb(colour) * (1 + .3 * noise(self.n(51), 6, 200, .7))[..., None]
        self.ink = self.ink * (1 - k[..., None]) + c * k[..., None]
        self.a = self.a * (1 - k) + k
        self.r = self.r + k * (.85 - self.r)
        self.fine = self.fine + k * .05 * noise(self.n(52), 60, 400, .4)
        return self

    def dents(self, *spots, r=1.2, depth=.9):
        """Pits and bullet marks."""
        for x, y, *q in spots:
            q = q[0] if q else r
            k = disc(x, y, 0) + .25 * q * self.warp[0]
            self.h = self.h - depth * step(q, 0, k) + depth * .25 * step(q * .6, 0, abs(k - q))
        return self

    # -- finish --
    def edge_light(self):
        """The light and shade Bungie drew along edges, moved onto the new ones."""
        o = lum(self.o)
        fine = o - blur(o, 2.6)
        near = step(2.2, .6, self.edges) * (1 - self.a) * (1 - self.light)
        return np.clip(sample(blur(fine, .35), X, Y), -.25, .4) * near

    def toned(self):
        """Bungie's colours and stains, free of drawn edges and dots."""
        small = lambda a: a.reshape(128, N // 128, 128, N // 128).mean((1, 3))
        plain = small(((self.edges > 1.9) & (self.a < .05)).astype(np.float32))
        out = np.zeros((N, N, 3), np.float32)
        wx, wy = X + 1.6 * self.warp[0], Y + 1.6 * self.warp[1]
        for k in np.unique(self.region):
            here = self.region == k
            w = plain * small(here.astype(np.float32)) + 1e-5 * (small(here.astype(np.float32)) > .5) + 1e-9
            mean = (self.o * w[..., None]).sum((0, 1)) / w.sum()
            wb = blur(w, self.tone) + 2e-3
            t = (blur(self.o * w[..., None], self.tone) + 2e-3 * mean) / wb[..., None]
            t = mean + (t - mean) * self.keep
            out[here] = sample(t, wx[here], wy[here])
        return np.clip(out, 0, 1)

    def finish(self):
        """The albedo and the relief (normal x, y; roughness), 0 to 1."""
        col = self.toned()
        col = col * (1 - self.a[..., None]) + self.ink * self.a[..., None]
        col = col * (1 + (self.mul - 1) * (1 - .8 * self.light))[..., None]
        h = self.h
        light = self.edge_light() * self.rim
        col = np.clip(col + (light * (.35 + lum(col)) * 1.3)[..., None], 0, 1)
        bare = self.bare * (1 - self.light)
        sharp = h - blur(h, .55)
        shade = blur(h, 2.2) - h
        hollow = blur(h, .9) - h
        rag = noise(self.n(60), 5, 300, .8)
        # Edges that stick out are rubbed bright, in places.
        worn = step(.05, .22, sharp) * step(-.6, 1.1, rag) * bare * self.wear
        metal = np.clip(lum(col)[..., None] * .55 + col * .55 + .16, 0, .82)
        col = col + (metal - col) * (.75 * worn)[..., None]
        # Dirt settles in the corners and runs down from them.
        dirt = step(.03, .5, hollow + .05 * rag)
        fy = np.fft.fftfreq(N)[:, None]
        run = 1 / (1 + 2j * np.pi * fy * 9 * S)
        drip = np.fft.ifft(np.fft.fft(dirt, axis=0) * run, axis=0).real.astype(np.float32)
        drip = np.clip(drip * (1 + .9 * noise(self.n(61), 12, 200, .5, stretch=(1, 14))), 0, 1)
        grime = np.clip(.62 * dirt + .8 * drip * self.drip, 0, .85) * bare * self.dirt
        col = col * (1 - grime[..., None] * (1 - rgb("4a4038") * 1.1))
        # Nothing in the engine shades hollows, so the corners carry a little.
        col = col * (1 - .42 * step(.05, 1.6, shade) * (1 - self.light))[..., None]
        full = h + self.fine * (1 - self.light)
        dx = (np.roll(full, -1, 1) - np.roll(full, 1, 1)) * S / 2
        dy = (np.roll(full, -1, 0) - np.roll(full, 1, 0)) * S / 2
        k = 1 / np.sqrt(1 + (dx * .8) ** 2 + (dy * .8) ** 2)
        rough = np.clip(self.r - .14 * worn + .25 * grime, .1, 1)
        # As bright overall as Bungie's, so rooms keep their mood.
        gain = np.clip(self.o.mean() / max(col.mean(), 1e-3), .8, self.most)
        col = col * (1 + (gain - 1) * (1 - self.a * (gain > 1)))[..., None]
        # The shader's y points up the wall, the picture's down.
        return np.clip(col, .025, .96), np.dstack([-dx * .8 * k * .5 + .5, dy * .8 * k * .5 + .5, rough])
