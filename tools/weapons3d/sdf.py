"""Small signed-distance-field modelling kit for the 3D weapons.

A shape is a function from an (N, 3) array of points to distances (negative
inside). A Piece is a shape with one material; pieces are meshed separately
and may overlap. Axes: x right, y up, z towards the viewer, so guns point
along -z. 1024 units are the screen's height at the weapon's distance.
"""
import struct

import fast_simplification
import numpy as np
from skimage.measure import marching_cubes

F = np.float32
DETAIL = 0.45  # scales every piece's `keep`: the share of triangles left after simplifying
HASTE, PASSES = 8, 1  # how roughly triangles are merged, and how often; thin or grooved shapes need less haste


def vec(*v):
    return np.array(v, dtype=F)


# ---- shapes ----

def box(size, center=(0, 0, 0), r=4.0):
    """Box with half-sizes `size` and edges rounded by r."""
    half, c = vec(*size) - r, vec(*center)

    def f(p):
        q = np.abs(p - c) - half
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - r
    return f


def cyl(radius, z0, z1, center=(0, 0), r=3.0, axis=2):
    """Cylinder along an axis from z0 to z1; center is in the other two axes."""
    others = [i for i in range(3) if i != axis]
    mid, half = (z0 + z1) / 2, abs(z1 - z0) / 2

    def f(p):
        d = np.hypot(p[:, others[0]] - center[0], p[:, others[1]] - center[1]) - radius + r
        h = np.abs(p[:, axis] - mid) - half + r
        return np.minimum(np.maximum(d, h), 0) + np.hypot(np.maximum(d, 0), np.maximum(h, 0)) - r
    return f


def cone(a, b, ra, rb):
    """Capsule from a to b whose radius goes from ra to rb."""
    a, b = vec(*a), vec(*b)
    ab = b - a
    n = float(ab @ ab)

    def f(p):
        t = np.clip((p - a) @ ab / n, 0, 1)
        return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
    return f


def ellipsoid(radii, center=(0, 0, 0)):
    radii, c = vec(*radii), vec(*center)

    def f(p):
        q = p - c
        k0 = np.linalg.norm(q / radii, axis=1)
        k1 = np.linalg.norm(q / (radii * radii), axis=1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
    return f


def torus(radius, thick, center=(0, 0, 0), axis=2):
    others = [i for i in range(3) if i != axis]
    c = vec(*center)

    def f(p):
        q = p - c
        return np.hypot(np.hypot(q[:, others[0]], q[:, others[1]]) - radius, q[:, axis]) - thick
    return f


def slab(outline, holes=(), half=None, r=4.0):
    """A side view given thickness: outline and holes are closed (z, y)
    polygons, half(p) half the width at each point, edges rounded by r."""
    def ring(points, q):
        a = np.array(points, F)
        b = np.roll(a, -1, axis=0)
        best, inside = np.full(len(q), 1e18, F), np.zeros(len(q), bool)
        for s, e in zip(a, b):
            w, along = q - s, e - s
            t = np.clip((w @ along) / max(float(along @ along), 1e-6), 0, 1)
            best = np.minimum(best, ((w - t[:, None] * along) ** 2).sum(1))
            if s[1] != e[1]:
                cross = (s[1] > q[:, 1]) != (e[1] > q[:, 1])
                inside ^= cross & (w[:, 0] < w[:, 1] / along[1] * along[0])
        return np.where(inside, -1, 1) * np.sqrt(best)

    def f(p):
        q = p[:, [2, 1]]
        d = np.max([ring(outline, q)] + [-ring(h, q) for h in holes], axis=0) + r
        e = np.abs(p[:, 0]) - half(p) + r
        return np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r
    return f


def loft(sections, r=0.0, power=2.0):
    """Hull along z. sections: (z, half width, y bottom, y top) with increasing z;
    the cross-section is a superellipse (power 2 round, higher squarer)."""
    s = np.array(sections, dtype=F)

    def f(p):
        z = p[:, 2]
        w = np.interp(z, s[:, 0], s[:, 1])
        lo, hi = np.interp(z, s[:, 0], s[:, 2]), np.interp(z, s[:, 0], s[:, 3])
        h = (hi - lo) / 2
        k = (np.abs(p[:, 0] / w) ** power + np.abs((p[:, 1] - (hi + lo) / 2) / h) ** power) ** (1 / power)
        d = (k - 1) * np.minimum(w, h) * 0.8
        e = np.maximum(s[0, 0] - z, z - s[-1, 0])
        if not r:
            return np.maximum(d, e)
        d, e = d + r, e + r
        return np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r
    return f


# ---- combining ----

def union(*fs, k=0.0):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            e = g(p)
            if k:
                h = np.clip(0.5 + 0.5 * (e - d) / k, 0, 1)
                d = e + (d - e) * h - k * h * (1 - h)
            else:
                d = np.minimum(d, e)
        return d
    return f


def cut(a, *bs, k=0.0):
    def f(p):
        d = a(p)
        for b in bs:
            e = -b(p)
            if k:
                h = np.clip(0.5 - 0.5 * (e - d) / k, 0, 1)
                d = e + (d - e) * h + k * h * (1 - h)
            else:
                d = np.maximum(d, e)
        return d
    return f


def both(*fs):
    return lambda p: np.max([f(p) for f in fs], axis=0)


def bump(f, g):
    """Push f's surface out by g(points)."""
    return lambda p: f(p) - g(p)


# ---- placing ----

def rot(rx=0, ry=0, rz=0):
    """Rotation matrix, degrees, applied x then y then z."""
    x, y, z = np.radians([rx, ry, rz])
    mx = np.array([[1, 0, 0], [0, np.cos(x), -np.sin(x)], [0, np.sin(x), np.cos(x)]])
    my = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    mz = np.array([[np.cos(z), -np.sin(z), 0], [np.sin(z), np.cos(z), 0], [0, 0, 1]])
    return (mz @ my @ mx).astype(F)


def place(f, at=(0, 0, 0), rx=0, ry=0, rz=0, scale=1.0, mirror=False):
    m, t = rot(rx, ry, rz), vec(*at)

    def g(p):
        q = ((p - t) @ m) / scale
        if mirror:
            q = q * vec(-1, 1, 1)
        return f(q) * scale
    return g


# ---- meshing ----

class Material:
    """kind selects the surface grain in the shader (see weapon3d.frag).
    paint, if given, maps (N, 3) vertex positions to (N, 3) colours, for
    colour that fades across a surface instead of one flat rgb."""
    METAL, LEATHER, CLOTH, WOOD, PLAIN, FLASH, HALO = range(7)

    def __init__(self, rgb, metal=0.0, gloss=0.3, glow=0.0, kind=PLAIN, paint=None):
        self.rgb, self.metal, self.gloss, self.glow, self.kind = rgb, metal, gloss, glow, kind
        self.paint = paint

    def painted(self, paint):
        """The same material, its colour given by paint."""
        return Material(self.rgb, self.metal, self.gloss, self.glow, self.kind, paint)


class Piece:
    def __init__(self, shape, material, voxel=3.0, keep=0.22):
        self.shape, self.material, self.voxel, self.keep = shape, material, voxel, keep


REACH = 1240  # how far from the middle shapes are looked for


def _bounds(f):
    extent, step = REACH, REACH / 62
    ax = np.arange(-extent, extent + step, step, dtype=F)
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    gy, gz = np.meshgrid(ax, ax, indexing="ij")
    for x in ax:
        p = np.stack([np.full(gy.size, x, F), gy.ravel(), gz.ravel()], axis=1)
        near = p[f(p) < step]
        if len(near):
            lo, hi = np.minimum(lo, near.min(0)), np.maximum(hi, near.max(0))
    return lo - step, hi + step


def _gradient(f, p, e=0.8):
    g = np.stack([f(p + e * a) - f(p - e * a) for a in np.eye(3, dtype=F)], axis=1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)


def mesh(piece):
    f, v = piece.shape, piece.voxel
    lo, hi = _bounds(f)
    n = np.ceil((hi - lo) / v).astype(int) + 1
    axes = [(lo[i] + v * np.arange(n[i])).astype(F) for i in range(3)]
    gy, gz = np.meshgrid(axes[1], axes[2], indexing="ij")
    vol = np.empty(n, dtype=F)
    for i, x in enumerate(axes[0]):
        p = np.stack([np.full(gy.size, x, F), gy.ravel(), gz.ravel()], axis=1)
        vol[i] = f(p).reshape(gy.shape)
    verts, faces, _, _ = marching_cubes(vol, 0.0)
    verts = (verts * v + lo).astype(F)
    faces = faces[:, ::-1]
    if piece.keep < 1 and len(faces) > 400:
        wanted = len(faces) * piece.keep * DETAIL
        for i in range(PASSES):
            fewer, left = fast_simplification.simplify(verts, faces.astype(np.int32), 1 - wanted / len(faces), agg=getattr(f, "haste", HASTE) + min(i, 3))
            # Going over it again can make a thin shape collapse: then the last one was enough.
            if i and np.abs(f(fewer[left].mean(axis=1).astype(F))).max() > 2.2 * v:
                break
            verts, faces = fewer, left
            if len(faces) < wanted * 1.15:
                break
        verts = verts.astype(F)
    # Settle the simplified vertices back on the surface.
    for _ in range(2):
        verts = verts - np.clip(f(verts), -2, 2)[:, None] * _gradient(f, verts)
    return verts, faces, _gradient(f, verts)


def _seen(v, t, under):
    """The triangles that aren't wholly under other pieces. A large one can have
    its corners under two pieces and show between them, so points inside it count too."""
    hidden = under(v)[t].all(axis=1)
    at = np.flatnonzero(hidden)
    if len(at):
        spots = np.array([[1, 1, 1], [1, 1, 0], [1, 0, 1], [0, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4]], F)
        spots /= spots.sum(1, keepdims=True)
        inside = np.einsum("sc,tcx->tsx", spots, v[t[at]])
        hidden[at] = under(inside.reshape(-1, 3).astype(F)).reshape(len(at), -1).all(axis=1)
    return t[~hidden]


def build_part(pieces, scene=None):
    """Mesh pieces into one vertex/index list. scene (default: the pieces) is what
    shades and hides them: buried triangles are dropped, creases get darker."""
    scene = scene if scene is not None else pieces
    out, idx, base = [], [], 0
    for piece in pieces:
        v, t, n = mesh(piece)
        others = [q.shape for q in scene if q is not piece]
        if others:
            t = _seen(v, t, lambda p: np.min([g(p) for g in others], axis=0) < -3)
        used, t = np.unique(t, return_inverse=True)
        t = t.reshape(-1, 3)
        v, n = v[used], n[used]
        ao = np.ones(len(v), F)
        for h, w in ((6, .30), (16, .25), (36, .22), (70, .16)):
            q = v + n * h
            d = np.min([g.shape(q) for g in scene], axis=0)
            ao -= w * np.clip(1 - d / h, 0, 1)
        m = piece.material
        out.append((v, n, np.clip(ao, 0.05, 1), m))
        idx.append(t + base)
        base += len(v)
    return out, np.concatenate(idx)


def write_model(path, parts):
    """parts: list of (name, additive, vertex groups, triangles)."""
    with open(path, "wb") as fh:
        fh.write(b"A1W1" + struct.pack("<I", len(parts)))
        for name, additive, groups, tris in parts:
            nv = sum(len(g[0]) for g in groups)
            assert nv < 65536, (name, nv)
            fh.write(struct.pack("<16sIII", name.encode(), int(additive), nv, tris.size))
            rec = np.zeros(nv, dtype=[("p", "<i2", 3), ("n", "i1", 3), ("pad", "i1"),
                                      ("c", "u1", 4), ("m", "u1", 4)])
            o = 0
            for v, n, ao, m in groups:
                r = rec[o:o + len(v)]
                r["p"] = np.round(np.clip(v * 16, -32767, 32767))
                r["n"] = np.round(n * 127)
                r["c"][:, :3] = m.paint(v) if m.paint else m.rgb
                r["c"][:, 3] = np.round(ao * 255)
                r["m"] = [round(m.metal * 255), round(m.gloss * 255), round(m.glow * 255), m.kind]
                o += len(v)
            fh.write(rec.tobytes())
            fh.write(tris.astype("<u2").tobytes())
        return fh.tell()


def halo_part(pieces, width, voxel=5.0):
    """The outline of pieces, `width` larger all round, for a glow around them;
    the shader draws only the rim that shows past the gun."""
    outline = union(*[p.shape for p in pieces])
    v, t, n = mesh(Piece(lambda p: outline(p) - width, None, voxel))
    return [(v, n, np.ones(len(v), F), Material((255, 255, 255), glow=1, kind=Material.HALO))], t


def flash_quad(size, center):
    """Camera-facing square for muzzle flashes; the shader draws the fire. The
    normal carries the position within it (-1..1)."""
    s, c = size, vec(*center)
    k = np.array([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], F)
    m = Material((255, 255, 255), glow=1, kind=Material.FLASH)
    return [(c + k * s, k, np.ones(4, F), m)], np.array([[0, 1, 2], [0, 2, 3]])
