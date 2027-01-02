"""Rigging kit for the 3D enemies: a skeleton, poses solved from hand and foot
positions, a baked skin for every colour variant, and the Dim3 model format that
Aleph One loads by itself.

Model axes, in Marathon world units (1024 to a map unit): x is the creature's
left, y up, z the way it faces. The shapes come from tools/weapons3d/sdf.py.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
import xatlas
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "weapons3d"))
import sdf  # noqa: E402

sdf.DETAIL = 0.17  # coarser than the weapons, which are seen from close up
sdf.HASTE, sdf.PASSES = 5, 6

# To the engine's axes: x forwards, y right, z up. A reflection: the map is left-handed.
TO_ENGINE = np.array([[0, 0, 1], [-1, 0, 0], [0, 1, 0]], float)


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def turn(pitch=0, yaw=0, roll=0):
    """Rotation in degrees: pitch leans forwards, yaw turns to its left, roll
    leans to its right."""
    return np.asarray(sdf.rot(pitch, yaw, roll), float)


def frame(direction, side):
    d = unit(direction)
    s = np.asarray(side, float)
    s = unit(s - d * (s @ d))
    return np.stack([d, s, np.cross(d, s)], axis=1)


def aim(rest_direction, rest_side, direction, side):
    """The rotation that takes one direction and roughly one side to others."""
    return frame(direction, side) @ frame(rest_direction, rest_side).T


# ---- skeleton ----

class Skeleton:
    """bones: name -> (parent or None, joint position in the rest pose)."""

    def __init__(self, bones):
        self.names = list(bones)
        long = [n for n in self.names if len(n) > 7]
        if long:  # its frames would be lost without a word, see BoneTagSize in Dim3_Loader.cpp
            raise ValueError(f"the engine knows bones by 7 letters: {long}")
        self.parent = {n: p for n, (p, _) in bones.items()}
        self.joint = {n: np.asarray(j, float) for n, (_, j) in bones.items()}

    def bend(self, root, target, upper, lower, pole):
        """Two-bone limb from root to target: where its middle joint goes."""
        to = np.asarray(target, float) - root
        reach = np.clip(np.linalg.norm(to), abs(upper - lower) + 1, (upper + lower) * 0.999)
        d = unit(to)
        along = (upper ** 2 - lower ** 2 + reach ** 2) / (2 * reach)
        side = np.asarray(pole, float)
        side = unit(side - d * (side @ d))
        return root + d * along + side * np.sqrt(max(upper ** 2 - along ** 2, 0)), root + d * reach

    def local(self, world):
        """World transforms (rotation, joint position) to what Dim3 stores for a
        bone: the turn about its joint and the joint's move, both within its parent."""
        out = {}
        for n in self.names:
            r, at = world[n]
            p = self.parent[n]
            if p is None:
                out[n] = (r, at - self.joint[n])
            else:
                pr, pat = world[p]
                out[n] = (pr.T @ r, pr.T @ (at - pat) + self.joint[p] - self.joint[n])
        return out


def dim3_angles(r):
    """Dim3 applies z, then x, then y, and reads y and z with the sign flipped."""
    x = np.arcsin(np.clip(-r[1, 2], -1, 1))
    y = np.arctan2(r[0, 2], r[2, 2])
    z = np.arctan2(r[1, 0], r[1, 1])
    return np.degrees([x, -y, -z])


# ---- mesh ----

class Part:
    """A shape with a material (its index) and how it hangs on the bones: a bone's
    name, or a function from points to (first bone, second bone, share of the second).
    shape: a distance function, or a mesh: (vertices, normals, triangles).
    split: a function from points to 0, 1, 2... for a shape that comes apart there. The
    pieces share one surface, so nothing shows while they are together; material and
    bones are then lists, one for each piece."""

    def __init__(self, shape, material, bones, voxel=5.0, keep=0.3, scene=True, split=None, fine=1.0, hard=0, flat=False):
        self.flat = flat  # has large flat faces: a triangle can lie buried at its corners and still show in between
        self.fine = fine  # its share of the skin's texels, for what is looked at most
        self.split = split
        self.hard = hard  # degrees: edges sharper than this stay crisp, for what is made of plates
        self.shape, self.material, self.bones = shape, material, bones
        self.voxel, self.keep, self.scene = voxel, keep, scene


_parts = []


def _mesh(i):
    p = _parts[i]
    if isinstance(p.shape, tuple):
        return p.shape
    v, t, n = sdf.mesh(sdf.Piece(p.shape, None, p.voxel, p.keep))
    # Drop what other parts bury.
    others = [q.shape for q in _parts if q is not p and q.scene and q.bones == p.bones]
    if others:
        under = lambda q: np.min([g(q.astype(np.float32)) for g in others], axis=0) < -4
        hidden = under(v)[t].all(axis=1) & under(v[t].mean(axis=1))
        if p.flat:
            for spot in ((1, 1, 0), (1, 0, 1), (0, 1, 1), (5, 1, 1), (1, 5, 1), (1, 1, 5), (2, 2, 1), (2, 1, 2), (1, 2, 2)):
                hidden &= under(np.einsum("c,tcx->tx", np.array(spot) / sum(spot), v[t]))
        t = t[~hidden]
        used, t = np.unique(t, return_inverse=True)
        v, n, t = v[used], n[used], t.reshape(-1, 3)
    return creased(v, t, p.hard) if p.hard else (v, n, t)


def creased(v, t, angle):
    """Flat faces with crisp edges: each corner takes the direction of the triangles
    around it that face about the same way."""
    face = np.cross(v[t[:, 2]] - v[t[:, 0]], v[t[:, 1]] - v[t[:, 0]]).astype(float)  # as long as twice its area
    size = np.linalg.norm(face, axis=1)
    t, face, size = t[size > 1e-6], face[size > 1e-6], size[size > 1e-6]
    way, near = face / size[:, None], np.cos(np.radians(angle))
    around = [[] for _ in v]
    for i, corners in enumerate(t):
        for c in corners:
            around[c].append(i)
    # Around a corner, triangles belong together when a chain of small turns joins them.
    # (Each triangle picking its own neighbours would tear round surfaces, and their skin, to strips.)
    groups = []
    for faces in around:
        left, found = list(faces), {}
        while left:
            group = [left.pop()]
            for j in group:
                close = [q for q in left if way[q] @ way[j] > near]
                group += close
                left = [q for q in left if q not in close]
            group.sort()
            found.update(dict.fromkeys(group, group))
        groups.append(found)
    where, new_v, new_n, new_t = {}, [], [], np.empty_like(t)
    for i, corners in enumerate(t):
        for k, c in enumerate(corners):
            same = groups[c][i]
            key = (c, same[0])
            if key not in where:
                where[key] = len(new_v)
                new_v.append(v[c])
                new_n.append(unit(face[same].sum(axis=0)))
            new_t[i, k] = where[key]
    return np.array(new_v, np.float32), np.array(new_n, np.float32), new_t


class Mesh:
    def __init__(self, parts):
        _parts[:] = parts
        self.parts = parts
        with ProcessPoolExecutor(mp_context=get_context("fork")) as pool:
            meshed = list(pool.map(_mesh, range(len(parts))))
        base, vs, ns, ts, ms, bs = 0, [], [], [], [], []
        for p, (v, n, t) in zip(parts, meshed):
            if p.split:
                pieces = p.split(v[t].mean(axis=1))
                corners, t = np.unique(np.stack([t.ravel(), np.repeat(pieces, 3)]), axis=1, return_inverse=True)
                v, n, t = v[corners[0]], n[corners[0]], t.reshape(-1, 3)
                ms.append(np.array(p.material)[corners[1]])
                hung = [None] * len(v)
                for k in np.unique(corners[1]):
                    its = np.flatnonzero(corners[1] == k)
                    held = [(p.bones[k], None, 0.0)] * len(its)
                    if callable(p.bones[k]):
                        one, two, share = p.bones[k](v[its])
                        held = zip(one, two, np.clip(share, 0, 1))
                    for i, bone in zip(its, held):
                        hung[i] = bone
                bs += hung
            else:
                ms.append(np.full(len(v), p.material))
            vs.append(v); ns.append(n); ts.append(t + base)
            if p.split:
                pass
            elif callable(p.bones):
                a, b, share = p.bones(v)
                bs += list(zip(a, b, np.clip(share, 0, 1)))
            else:
                bs += [(p.bones, None, 0.0)] * len(v)
            base += len(v)
        self.v, self.n = np.concatenate(vs).astype(float), np.concatenate(ns).astype(float)
        self.fine = np.concatenate([np.full(len(v), float(p.fine)) for p, v in zip(parts, vs)])
        self.t, self.m, self.bones = np.concatenate(ts), np.concatenate(ms), bs
        self.unwrap()

    def unwrap(self):
        texels = 0  # to a unit; 0: xatlas chooses
        while True:
            atlas = xatlas.Atlas()
            atlas.add_mesh((self.v * self.fine[:, None]).astype(np.float32), self.t.astype(np.uint32), self.n.astype(np.float32))
            pack = xatlas.PackOptions()
            pack.resolution, pack.padding, pack.bilinear, pack.texels_per_unit = 1024, 3, True, texels
            atlas.generate(pack_options=pack)
            if atlas.atlas_count == 1 and max(atlas.width, atlas.height) < 1.5 * min(atlas.width, atlas.height):
                break
            # Now and then a sheet comes out hundreds of times wider than high, with nearly
            # all of it empty, or in two: another scale sorts that out.
            texels = atlas.texels_per_unit * .93
        self.source, tris, self.uv = atlas[0]
        self.uv_tris = tris.astype(int)

    def span(self):
        """How many units the skin's width covers."""
        two = lambda v, ix: (v[ix[:, 1]] - v[ix[:, 0]], v[ix[:, 2]] - v[ix[:, 0]])
        a, b = two(self.v[np.asarray(self.source)], self.uv_tris)
        c, d = two(np.asarray(self.uv, float), self.uv_tris)
        return np.sqrt(np.linalg.norm(np.cross(a, b), axis=1).sum() / np.abs(c[:, 0] * d[:, 1] - c[:, 1] * d[:, 0]).sum())

    def posed(self, skeleton, world):
        """Vertices and normals in a pose."""
        v, n = np.empty_like(self.v), np.empty_like(self.n)
        first = np.array([skeleton.names.index(b[0]) for b in self.bones])
        second = np.array([skeleton.names.index(b[1] or b[0]) for b in self.bones])
        share = np.array([b[2] for b in self.bones])[:, None]
        r = np.stack([world[b][0] for b in skeleton.names])
        at = np.stack([world[b][1] for b in skeleton.names])
        joint = np.stack([skeleton.joint[b] for b in skeleton.names])
        one = lambda b: np.einsum("nij,nj->ni", r[b], self.v - joint[b]) + at[b]
        v = one(first) * (1 - share) + one(second) * share
        n = (np.einsum("nij,nj->ni", r[first], self.n) * (1 - share)
             + np.einsum("nij,nj->ni", r[second], self.n) * share)
        return v, n


# ---- skin ----

def noise(p, seed=0):
    """Smooth value noise, 0 to 1."""
    p = p + seed * 17.31
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def lattice(c):
        h = (c[:, 0] * 374761393 + c[:, 1] * 668265263 + c[:, 2] * 1274126177) & 0xffffffff
        h = ((h ^ (h >> 13)) * 1103515245) & 0xffffffff
        return ((h ^ (h >> 16)) & 0xffff) / 65535.0
    total = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = np.abs(1 - dx - f[:, 0]) * np.abs(1 - dy - f[:, 1]) * np.abs(1 - dz - f[:, 2])
                total = total + w * lattice(i + np.array([dx, dy, dz]))
    return total


def bake(mesh, size, paint):
    """Brightness (0 to 1), material and height (0 to 1) of every texel. paint(points, normals,
    material, occlusion, edges) gives the brightness of one material's texels."""
    pos = np.zeros((size, size, 3), np.float32)
    nor = np.zeros((size, size, 3), np.float32)
    mat = np.full((size, size), -1, np.int8)
    uv = mesh.uv * size - 0.5
    for tri in mesh.uv_tris:
        q = uv[tri]
        lo = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(q.max(0)).astype(int) + 2, size)
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        a, b, c = q
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        w1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / det
        w2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / det
        inside = (w1 > -0.02) & (w2 > -0.02) & (w1 + w2 < 1.02)
        w = np.stack([1 - w1 - w2, w1, w2], -1)[inside]
        src = mesh.source[tri]
        y, x = gy[inside], gx[inside]
        pos[y, x] = w @ mesh.v[src]
        nor[y, x] = w @ mesh.n[src]
        mat[y, x] = mesh.m[src[0]]

    filled = mat >= 0
    p, n, m = pos[filled], nor[filled], mat[filled]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    scene = [q.shape for q in mesh.parts if q.scene]
    near = lambda q: np.min([f(q) for f in scene], axis=0)
    chunks = np.array_split(np.arange(len(p)), 64)

    def shade(ix):
        ao = np.ones(len(ix), np.float32)
        # Flat triangles cut a little below round shapes: start from the shape itself.
        q = p[ix] + n[ix] * np.clip(-near(p[ix]), 0, 14)[:, None]
        for h, w in ((5, .22), (14, .26), (34, .26), (70, .16)):
            ao -= w * np.clip(1 - near(q + n[ix] * h) / h, 0, 1)
        edge = np.clip(near(q - n[ix] * 7) / 7 + 1, 0, 1)  # thin or convex: worn
        return np.clip(ao, 0, 1), edge
    global _shade
    _shade = shade
    with ProcessPoolExecutor(mp_context=get_context("fork")) as pool:
        done = list(pool.map(_shade_chunk, chunks))
    ao = np.concatenate([d[0] for d in done])
    edge = np.concatenate([d[1] for d in done])

    value = np.zeros(len(p), np.float32)
    for k in np.unique(m):
        s = m == k
        value[s] = paint(p[s].astype(float), n[s].astype(float), int(k), ao[s], edge[s])
    # The same surface without its shading stands for how high its details stand.
    height = np.zeros(len(p), np.float32)  # paint(..., True)
    even = np.ones(len(p), np.float32)
    for k in np.unique(m):
        s = m == k
        height[s] = paint(p[s].astype(float), n[s].astype(float), int(k), even[s], even[s] * .45, True)
    out = np.zeros((size, size), np.float32)
    out[filled] = np.clip(value, 0, 1)
    high = np.zeros((size, size), np.float32)
    high[filled] = np.clip(height, 0, 1)
    # Spread colours over the gaps, so filtering never shows a seam.
    ix = ndimage.distance_transform_edt(~filled, return_distances=False, return_indices=True)
    return out[tuple(ix)], mat[tuple(ix)], high[tuple(ix)]


_shade = None


def _shade_chunk(ix):
    return _shade(ix)


def colour(value, material, ramps):
    """ramps: per material, colours from dark to light."""
    rgb = np.zeros(value.shape + (3,), np.float32)
    for k, ramp in enumerate(ramps):
        s = material == k
        r = np.asarray(ramp, float)
        at = np.linspace(0, 1, len(r))
        for c in range(3):
            rgb[..., c][s] = np.interp(value[s], at, r[:, c])
    return Image.fromarray(np.round(rgb).astype(np.uint8))


# ---- file ----

def write_dim3(path, poses_path, mesh, skeleton, sequences, others=()):
    """The mesh and the poses, in two files because the engine can only place
    bones in a pose once it has read all bones. sequences: lists of world poses,
    one for each of the sprite's frames. others: more of them, which don't count for its size."""
    v, n = mesh.v @ TO_ENGINE.T, mesh.n @ TO_ENGINE.T
    everything = np.concatenate([mesh.posed(skeleton, w)[0] for s in sequences for w in s]) @ TO_ENGINE.T
    everything = everything[np.abs(everything).max(1) < 1e5]  # not what is put away
    lo, hi = np.percentile(everything, 0.2, axis=0), np.percentile(everything, 99.8, axis=0)
    size, mid = hi - lo, (hi + lo) / 2
    f = lambda a, d=1: ",".join(f"{x:.{d}f}".rstrip("0").rstrip(".") if d else f"{x:.0f}" for x in a)
    out = ["<Model>",
           # The loader takes y as measured down from the offset.
           f'<Bound_Box size="{f(size)}" offset="{f([mid[0], hi[1], mid[2]])}"/>', "<Bones>"]
    for name in skeleton.names:
        parent = skeleton.parent[name]
        out.append(f'<Bone tag="{name}" c3="{f(TO_ENGINE @ skeleton.joint[name])}"'
                   + (f' parent="{parent}"' if parent else "") + "/>")
    packed = os.path.splitext(path)[0] + ".a1m"
    out.append(f'</Bones><Packed file="{os.path.basename(packed)}"/></Model>')
    size = _write_packed(packed, v, n, mesh, skeleton)
    size += _write(path, out)

    packed = os.path.splitext(path)[0] + ".a1p"
    size += write_packed_poses(packed, skeleton, [*sequences, *others])
    return size + _write(poses_path, [f'<Model><Packed file="{os.path.basename(packed)}"/></Model>'])


def write_packed_poses(path, skeleton, sequences):
    """For each pose, for each bone, its turns and its move, in the format that Dim3_Loader.cpp describes."""
    poses = []
    for world in (w for s in sequences for w in s):
        local = skeleton.local(world)
        poses.append([[*dim3_angles(TO_ENGINE @ r @ TO_ENGINE.T), *(TO_ENGINE @ move)]
                      for r, move in (local[name] for name in skeleton.names)])
    poses = np.round(poses, 2).astype("<f4")
    data = b"A1P1" + np.array([poses.shape[1], len(sequences), *map(len, sequences)], "<u4").tobytes() + poses.tobytes()
    with open(path, "wb") as file:
        file.write(data)
    return len(data)


def _write_packed(path, v, n, mesh, skeleton):
    """Vertices and triangles, in the format that Dim3_Loader.cpp describes."""
    place = {name: i for i, name in enumerate(skeleton.names)} | {None: 255}
    vertices = np.zeros(len(v), [("at", "<f4", 3), ("normal", "i1", 3), ("bones", "u1", 2), ("share", "u1"), ("pad", "u1", 2)])
    vertices["at"], vertices["normal"] = v, np.round(n * 127)
    for i, (a, b, share) in enumerate(mesh.bones):
        blend = b and share > 0.005
        vertices["bones"][i] = place[a], place[b if blend else None]
        vertices["share"][i] = round(share * 100) if blend else 0
    turns = mesh.uv_tris.reshape(-1)
    corners = np.zeros(len(turns), [("vertex", "<u2"), ("uv", "<u2", 2)])
    corners["vertex"] = np.asarray(mesh.source)[turns]
    corners["uv"] = np.round(np.clip(np.asarray(mesh.uv)[turns], 0, 1) * 65535)
    with open(path, "wb") as fh:
        fh.write(b"A1M1" + np.array([len(v), len(turns)], "<u4").tobytes() + vertices.tobytes() + corners.tobytes())
    return os.path.getsize(path)


class PackedMesh:
    """The mesh of a model that is already written, to add poses to it: making it
    again takes minutes and changes its skin."""

    def __init__(self, path, skeleton):
        data = open(path, "rb").read()
        assert data[:4] == b"A1M1", path
        count, corners = np.frombuffer(data, "<u4", 2, 4)
        kind = [("at", "<f4", 3), ("normal", "i1", 3), ("bones", "u1", 2), ("share", "u1"), ("pad", "u1", 2)]
        vertices = np.frombuffer(data, kind, count, 12)
        self.v, self.n = vertices["at"] @ TO_ENGINE, vertices["normal"] / 127.0 @ TO_ENGINE
        names = skeleton.names
        self.bones = [(names[a], names[b] if b != 255 else None, share / 100) for (a, b), share in zip(vertices["bones"], vertices["share"])]
        ends = np.frombuffer(data, [("vertex", "<u2"), ("uv", "<u2", 2)], corners, 12 + vertices.nbytes)
        self.t, self.uv = ends["vertex"].reshape(-1, 3).astype(int), ends["uv"].reshape(-1, 3, 2) / 65535.0

    posed = Mesh.posed


def _write(path, lines):
    with open(path, "w") as fh:
        return fh.write("\n".join(lines) + "\n")


# ---- a quick look without the engine ----

def draw(mesh, skeleton, world, skin, yaw=0, height=300, width=300, scale=0.32, up=430):
    """A small picture of a pose seen from the front, or turned by yaw degrees."""
    v, n = mesh.posed(skeleton, world)
    r = turn(yaw=yaw)
    v, n = v @ r.T, n @ r.T
    x, y = width / 2 + v[:, 0] * scale, height / 2 - (v[:, 1] - up) * scale
    tex = np.asarray(skin, np.float32) / 255
    depth = np.full((height, width), -1e9)
    out = np.full((height, width, 3), 0.42)
    src, light = mesh.source, unit([-0.45, 0.8, 0.5])
    for tri in mesh.uv_tris:
        i = src[tri]
        X, Y = x[i], y[i]
        det = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0])
        if det <= 1e-9:  # faces away
            continue
        x0, x1 = max(int(X.min()), 0), min(int(X.max()) + 2, width)
        y0, y1 = max(int(Y.min()), 0), min(int(Y.max()) + 2, height)
        if x0 >= x1 or y0 >= y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        b = ((gx - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (gy - Y[0])) / det
        c = ((X[1] - X[0]) * (gy - Y[0]) - (gx - X[0]) * (Y[1] - Y[0])) / det
        a = 1 - b - c
        z = a * v[i[0], 2] + b * v[i[1], 2] + c * v[i[2], 2]
        ok = (a >= 0) & (b >= 0) & (c >= 0) & (z > depth[y0:y1, x0:x1])
        if not ok.any():
            continue
        w = np.stack([a, b, c], -1)[ok]
        uv = (w @ mesh.uv[tri] * len(tex)).astype(int) % len(tex)
        nn = w @ n[i]
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-6
        lit = 0.42 + 0.28 * nn[:, 1] + 0.75 * np.maximum(nn @ light, 0)
        out[y0:y1, x0:x1][ok] = np.clip(tex[uv[:, 1], uv[:, 0]] * lit[:, None], 0, 1)
        depth[y0:y1, x0:x1][ok] = z[ok]
    return Image.fromarray((out * 255).astype(np.uint8))
