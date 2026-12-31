"""A small landscape renderer for sky pictures: noise, terrain seen from a
point as a strip that joins up at its ends, moons, stars and spires.

Everything is sampled per picture point, so detail stays crisp at any size.
"""
import numpy as np

_rng = np.random.default_rng(1995)
_T = _rng.random((512, 512)).astype(np.float32)


def noise(x, y, seed=0):
    """Value noise 0..1 and its slopes, one feature per unit."""
    x = x + seed * 37.17
    y = y + seed * 91.73
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
    ix, iy = xi.astype(np.int64) & 511, yi.astype(np.int64) & 511
    jx, jy = (ix + 1) & 511, (iy + 1) & 511
    a, b, c, d = _T[iy, ix], _T[iy, jx], _T[jy, ix], _T[jy, jx]
    ux, uy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    dx, dy = 30 * fx * fx * (fx * (fx - 2) + 1), 30 * fy * fy * (fy * (fy - 2) + 1)
    k1, k2, k3 = b - a, c - a, a - b - c + d
    return a + k1 * ux + k2 * uy + k3 * ux * uy, dx * (k1 + k3 * uy), dy * (k2 + k3 * ux)


def fbm(x, y, octaves=6, seed=0, gain=0.5):
    v, amp, total = 0, 1.0, 0
    for i in range(octaves):
        v = v + amp * noise(x, y, seed + i)[0]
        total += amp
        amp *= gain
        x, y = 1.6 * x - 1.2 * y, 1.2 * x + 1.6 * y
    return v / total


def eroded(x, y, octaves=9, seed=0):
    """Rock relief 0..1: detail gathers on flat ground and fades on steep
    slopes, which leaves gullies and ridges like worn mountains."""
    v, amp, total = 0, 1.0, 0
    sx = sy = 0
    for i in range(octaves):
        n, dx, dy = noise(x, y, seed + i)
        sx, sy = sx + dx, sy + dy
        v = v + amp * n / (1 + sx * sx + sy * sy)
        total += amp
        amp *= 0.5
        x, y = 1.6 * x - 1.2 * y, 1.2 * x + 1.6 * y
    return v / total * 1.6


def ridges(x, y, octaves=6, seed=0):
    v, amp, total = 0, 1.0, 0
    for i in range(octaves):
        v = v + amp * (1 - np.abs(2 * noise(x, y, seed + i)[0] - 1)) ** 2
        total += amp
        amp *= 0.5
        x, y = 1.6 * x - 1.2 * y, 1.2 * x + 1.6 * y
    return v / total


def strip(f, u, margin=0.2):
    """f(u) for a strip that must join up at its ends: near the right end it
    turns into what lies left of the left one."""
    t = smooth(1 - margin, 1, u)
    return f(u) * (1 - t) + f(u - 1) * t


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def rgb(*c):
    """A colour given as it looks on screen, in linear light."""
    return (np.array(c, np.float32) / 255) ** 2.2


class View:
    """W x H points; the horizon at row `horizon` (0..1 from the top). Angles:
    the strip's width is one turn of the world, `focal` points per unit slope."""

    def __init__(self, w, h, horizon, focal):
        self.w, self.h, self.hor, self.f = w, h, horizon * h, focal * w
        self.u, self.v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
        self.u, self.v = self.u.astype(np.float32), self.v.astype(np.float32)
        self.slope = (self.hor - (np.arange(h) + 0.5)) / self.f

    def terrain(self, height, eye, near, far, steps=900):
        """Distance to the ground at every point (inf for sky)."""
        th = (np.arange(self.w) + 0.5) / self.w * 2 * np.pi
        r = near * (far / near) ** (np.arange(steps) / (steps - 1))
        R, TH = np.meshgrid(r, th)
        s = (height(R * np.cos(TH), R * np.sin(TH), R) - eye) / R
        top = np.maximum.accumulate(s, axis=1)
        out = np.full((self.h, self.w), np.inf, np.float32)
        want = self.slope[::-1]                          # rising
        lr = np.log(r)
        for i in range(self.w):
            k = np.searchsorted(top[i], want)
            ok = k < steps
            j, i0 = k[ok], np.maximum(k[ok] - 1, 0)
            s0, s1 = top[i][i0], top[i][j]
            t = np.clip((want[ok] - s0) / np.maximum(s1 - s0, 1e-9), 0, 1)
            col = np.full(self.h, np.inf)
            col[ok] = np.exp(lr[i0] + t * (lr[j] - lr[i0]))
            out[:, i] = col[::-1]
        return out


def normal(height, x, y, r, eps):
    h = height(x, y, r)
    hx = (height(x + eps, y, r) - h) / eps
    hy = (height(x, y + eps, r) - h) / eps
    n = np.stack([-hx, -hy, np.ones_like(h)], -1)
    return h, n / np.linalg.norm(n, axis=-1, keepdims=True)


def shadow(height, x, y, h, light, reach, steps=20):
    """How much of the sun reaches each point, 0..1, with soft edges."""
    flat = np.hypot(light[0], light[1])
    lit = np.ones_like(h)
    for i in range(1, steps + 1):
        d = reach * (i / steps) ** 2
        px, py = x + light[0] / flat * d, y + light[1] / flat * d
        over = height(px, py, np.hypot(px, py)) - (h + light[2] / flat * d)
        lit = np.minimum(lit, 1 - smooth(-0.02 * d, 0.05 * d + 1e-3, over))
    return lit


def ball(view, u, v, radius):
    """Points on a sphere drawn at (u, v), radius in picture heights:
    mask with a clean edge, and the surface normal facing the viewer."""
    asp = view.w / view.h
    du = (view.u - u + 0.5) % 1 - 0.5
    x, y = du * asp / radius, (v - view.v) / radius
    d = np.sqrt(x * x + y * y)
    mask = np.clip((1 - d) * radius * view.h + 0.5, 0, 1)
    z = np.sqrt(np.clip(1 - d * d, 0, 1))
    return mask, x, y, z


def craters(x, y, z, count, seed, smallest=0.03, largest=0.3):
    """Relief of a cratered ball: bowls with raised rims, and bright rays."""
    rng = np.random.default_rng(seed)
    h = np.zeros_like(x)
    for _ in range(count):
        c = rng.normal(size=3)
        c /= np.linalg.norm(c)
        if c[2] < -0.2:
            continue
        size = smallest * (largest / smallest) ** (rng.random() ** 3)
        d = np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) / size
        bowl = np.where(d < 1, d * d - 1, 0) * 0.5
        rim = np.exp(-((d - 1) / 0.22) ** 2) * 0.35
        h += (bowl + rim) * size
    return h


def gas_cloud(view, scale, seed, octaves=8):
    """Billowing gas 0..1 all over the strip."""
    def at(u):
        x, y = u * view.w / view.h * 3.2 * scale, view.v * 3.2 * scale
        bend, bend2 = fbm(x * .8, y * .8, 5, seed + 40), fbm(x * .8, y * .8, 5, seed + 45)
        return fbm(x + 1.7 * bend, y - 1.7 * bend2, octaves, seed)
    return strip(at, view.u)


def blob(view, u, v, size):
    """1 at a place, fading out over `size` picture heights."""
    d = np.hypot(((view.u - u + .5) % 1 - .5) * view.w / view.h, view.v - v) / size
    return np.exp(-d * d)


def stars(view, count, seed, brightness=1.0):
    """Points of light of many strengths and star colours, a pixel or two wide."""
    rng = np.random.default_rng(seed)
    img = np.zeros((view.h, view.w, 3), np.float32)
    px, py = rng.random(count) * view.w, rng.random(count) * view.h
    power = brightness * 0.05 / (rng.random(count) ** 0.75 + 0.012)
    heat = rng.random(count)
    size = view.h / 1080
    for x, y, p, t in zip(px, py, power, heat):
        s = 0.55 * size * (1 + 0.25 * min(p, 3))
        rad = int(np.ceil(s * 4))
        ys, xs = np.arange(int(y) - rad, int(y) + rad + 1), np.arange(int(x) - rad, int(x) + rad + 1)
        ok = (ys >= 0) & (ys < view.h)
        g = np.exp(-((ys[ok, None] + 0.5 - y) ** 2 + (xs[None] + 0.5 - x) ** 2) / (2 * s * s))
        colour = mix(np.array([1, .78, .55]), np.array([.7, .82, 1]), t)
        img[np.ix_(ys[ok], xs % view.w)] += (g * p)[..., None] * colour
    return img


def finish(img, size, grain=0.006):
    """Linear light to a picture: film-like shoulder, fine grain, scaled down."""
    from PIL import Image
    img = np.clip(img, 0, None)
    img = img * (1 + img / 9) / (1 + img * 0.55)
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    img += np.random.default_rng(3).normal(0, grain, img.shape[:2])[..., None]
    out = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    return out.resize(size, Image.LANCZOS) if out.size != size else out
