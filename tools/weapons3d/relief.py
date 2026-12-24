"""Shapes traced from a weapon's own in-hand picture.

Where a gun is only ever seen from the game's camera, its 3D model can take
its outline straight from Bungie's picture of it: the picture's silhouette
becomes the model's profile, seen from the camera (x right, y up, z towards
the viewer), and is given rounded depth behind it, thickest in the middle.
Parts of the picture (by colour) become their own pieces laid on its front,
and light and dark detail in the picture becomes small dents and bumps, so
the surface keeps the original's spots and seams under real lighting.

Units match sdf.py: 1024 is the screen's height, so one pixel of the
original 640x480 screen is 1024/480 units.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

F = np.float32
PX = 1024 / 480


class Picture:
    """An RGBA picture of a weapon, centred on its middle."""

    def __init__(self, path, cropped=(), extend=80):
        """cropped: the sides ("top", "bottom", "left", "right") where the
        game's screen edge cuts the original picture off; the shape is carried
        on past them by extend pixels, so no cut edge comes into view when the
        gun bobs or the screen is wider than the original's."""
        im = np.asarray(Image.open(path).convert("RGBA"))
        h, w = im.shape[:2]
        a = im[..., 3] > 0
        e = lambda side: extend if side in cropped else 0
        pad = [(e("top"), e("bottom")), (e("left"), e("right"))]
        im = np.pad(im, pad + [(0, 0)], mode="edge")
        self.rgb = im[..., :3].astype(F)
        self.alpha = im[..., 3] > 0
        self.h, self.w = self.alpha.shape
        # the original picture's centre, in padded pixels: placements stay as fitted
        self.cy, self.cx = pad[0][0] + h / 2, pad[1][0] + w / 2
        self.top, self.left, self.h0, self.w0 = pad[0][0], pad[1][0], h, w

    def grid(self):
        """Row and column of every padded pixel, counted in the original picture."""
        r, c = np.mgrid[:self.h, :self.w]
        return r - self.top, c - self.left

    def mask(self, test):
        """Pixels inside the picture for which test(r, g, b) is true."""
        r, g, b = self.rgb[..., 0], self.rgb[..., 1], self.rgb[..., 2]
        return self.alpha & test(r, g, b)

    def _lookup(self, grid, p, fill):
        # picture rows run down, so y up is negative row
        col = p[:, 0] / PX + self.cx - .5
        row = -p[:, 1] / PX + self.cy - .5
        return ndimage.map_coordinates(grid, [row, col], order=1, mode="constant", cval=fill).astype(F)

    def at(self, row, col):
        """The point on the whole picture's front, at a pixel of the original picture."""
        row, col = row + self.top, col + self.left
        x, y = (col + .5 - self.cx) * PX, (self.cy - row - .5) * PX
        z = float(ndimage.map_coordinates(self.base, [[row], [col]], order=1)[0])
        return x, y, z

    def paint(self, dark, light, blur=2.0, gamma=1.0, low=5, high=95):
        """Colour that fades between dark and light as the original picture
        does (its brightness, blurred by blur pixels so only broad shading
        and soft stains remain), for a Material's paint."""
        lum = ndimage.gaussian_filter(self.rgb.mean(-1), blur)
        lo, hi = np.percentile(lum[self.alpha], [low, high])
        t = (np.clip((lum - lo) / max(hi - lo, 1), 0, 1) ** gamma).astype(F)
        dark, light = np.array(dark, F), np.array(light, F)

        def f(v):
            tt = self._lookup(t, v.astype(F), .5)[:, None]
            return np.clip(dark + (light - dark) * tt, 0, 255).astype(np.uint8)
        return f

    def relief(self, mask, depth, lift=0.0, round_px=None, detail=0.0, smooth=1.0, bulge=0.0):
        """A shape whose outline, seen from the front, is mask; depth is its
        thickness behind the front at its thickest; lift raises its front
        above the picture's whole relief (for a part laid on top); bulge
        rounds a part on its own, so fingers or ribs stand out one by one."""
        m = ndimage.binary_closing(mask, iterations=1) if smooth else mask
        inside = ndimage.distance_transform_edt(m)
        outside = ndimage.distance_transform_edt(~m)
        d2 = ndimage.gaussian_filter(((outside - inside) * PX).astype(F), .8 * smooth)  # signed 2D distance, pixel steps smoothed
        body = self.alpha
        bin_ = ndimage.distance_transform_edt(body)
        t = np.clip(bin_ / (round_px or bin_.max() * .8), 0, 1)
        swell = np.sqrt(1 - (1 - t) ** 2).astype(F)                          # a rounded dome across the whole outline
        lum = self.rgb.mean(-1)
        fine = ndimage.gaussian_filter(lum, 1.2) - ndimage.gaussian_filter(lum, 5)  # local light and dark, without pixel noise
        front = ndimage.gaussian_filter(depth * .35 * swell + detail * np.clip(fine / 40, -1, 1) * swell, 1)
        base = front.astype(F)
        if bulge:
            own = ndimage.distance_transform_edt(m)
            own = np.sqrt(1 - (1 - np.clip(own / max(own.max(), 1), 0, 1)) ** 2)
            front = front + bulge * ndimage.gaussian_filter(own.astype(F), .7)
        front = (front + lift).astype(F)
        back = (-depth * .65 * swell).astype(F) if not (lift or bulge) else (base - 6).astype(F)  # a part is a layer on the front
        if not (lift or bulge):
            self.base = base
        D2 = lambda p: self._lookup(d2, p, 1e3)
        FR = lambda p: self._lookup(front, p, 0)
        BK = lambda p: self._lookup(back, p, 0)

        def f(p):
            return np.maximum(D2(p), np.maximum(p[:, 2] - FR(p), BK(p) - p[:, 2]))
        return f


# ---- clean parts placed on the traced surface ----
# Small parts (tape, seams, bars, studs, ribs) are drawn as simple 2D shapes
# in the original picture's pixels and laid on the traced front, so their
# edges are clean instead of following the picture's pixels.

def _xy(pic, row, col):
    return (col + pic.left + .5 - pic.cx) * PX, (pic.cy - row - pic.top - .5) * PX


def rect2d(pic, row, col, w, h, angle=0.0, r=0.0):
    """A w x h rectangle (original pixels) centred at row, col, turned by
    angle degrees (clockwise on screen), corners rounded by r pixels."""
    cx, cy = _xy(pic, row, col)
    a = np.radians(angle)
    c, s = np.cos(a), np.sin(a)
    hw, hh, rr = w / 2 * PX, h / 2 * PX, r * PX

    def d(p):
        x, y = p[:, 0] - cx, p[:, 1] - cy
        u, v = c * x - s * y, s * x + c * y
        qx, qy = np.abs(u) - (hw - rr), np.abs(v) - (hh - rr)
        return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr).astype(F)
    return d


def line2d(pic, points, radius):
    """A rounded stroke through (row, col) points, radius in original pixels."""
    pts = [np.array(_xy(pic, r, c), F) for r, c in points]
    rad = radius * PX

    def d(p):
        q = p[:, :2]
        best = np.full(len(p), 1e9, F)
        for a, b in zip(pts[:-1], pts[1:]) if len(pts) > 1 else [(pts[0], pts[0])]:
            ab = b - a
            t = np.clip(((q - a) @ ab) / max(float(ab @ ab), 1e-6), 0, 1)
            best = np.minimum(best, np.linalg.norm(q - a - t[:, None] * ab, axis=1))
        return best - rad
    return d


def decal(pic, d, lift=1.0, bulge=0.0, round_px=2.0, thick=6.0):
    """A part shaped by the 2D distance d, laid on the picture's traced front:
    its top sits lift above the surface and rises by bulge in its middle
    (rounded over round_px pixels from its edge)."""
    base = pic.base
    B = lambda p: pic._lookup(base, p, 0)

    def f(p):
        dd = d(p)
        t = np.clip(-dd / (round_px * PX), 0, 1)
        top = B(p) + lift + bulge * np.sqrt(1 - (1 - t) ** 2)
        return np.maximum(dd, np.maximum(p[:, 2] - top, B(p) - thick - p[:, 2]))
    return f
