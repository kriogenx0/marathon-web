"""The player's hand in its suit, posed from a scanned-proportion rigged hand
(ref/hand). The fingers close round the handle they are given, and the hand
always lies in one line with the forearm (Alex: "keep wrist straight").

Hand axes, right hand: +x back of the hand, +y thumb side, -z towards the
fingers, origin at the wrist joint. 1 unit is 1 mm.
"""
import functools
import json
import os
import struct

import numpy as np
import trimesh
from scipy import ndimage
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

F = np.float32
GLB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", "hand", "right.glb")
FINGERS = ("index-finger", "middle-finger", "ring-finger", "pinky-finger")
BONES = ("phalanx-proximal", "phalanx-intermediate", "phalanx-distal", "tip")
THUMB = ("thumb-metacarpal", "thumb-phalanx-proximal", "thumb-phalanx-distal", "thumb-tip")
LEATHER = 1.6      # thickness of the suit over the skin
CELL = 1.5         # grid the posed hand is measured on


def _unit(v):
    return v / np.linalg.norm(v)


def _turn(axis, deg):
    """Rotation matrix about a unit axis."""
    a, t = _unit(np.asarray(axis, float)), np.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * k @ k


@functools.lru_cache(None)
def _rest():
    """The hand at rest in hand axes: smooth vertices, triangles, skin weights
    and joint positions."""
    raw = open(GLB, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, blob = json.loads(raw[20:20 + n]), raw[28 + n:]

    def read(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        at = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, kind, a["count"] * width, at).reshape(-1, width)

    prim = doc["meshes"][0]["primitives"][0]
    v, tri = read(prim["attributes"]["POSITION"]).astype(float) * 1000, read(prim["indices"]).reshape(-1, 3)
    skin = doc["skins"][0]
    names = [doc["nodes"][i]["name"] for i in skin["joints"]]
    bind = np.linalg.inv(read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
    joints = {name: bind[k][:3, 3] * 1000 for k, name in enumerate(names)}
    weights = np.zeros((len(v), len(names)))
    slot, share = read(prim["attributes"]["JOINTS_0"]), read(prim["attributes"]["WEIGHTS_0"])
    share = share / (255 if share.dtype == np.uint8 else 65535 if share.dtype == np.uint16 else 1)
    for i in range(4):
        np.add.at(weights, (np.arange(len(v)), slot[:, i]), share[:, i])

    # Weld the texture seams, then subdivide to a smooth skin.
    _, first, same = np.unique(np.round(v, 2), axis=0, return_index=True, return_inverse=True)
    v, weights, tri = v[first], weights[first], same.reshape(-1)[tri]
    tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])]

    # Hand axes from the joints: the forearm carries straight on from the
    # metacarpals.
    wrist, mid = joints["wrist"], joints["middle-finger-phalanx-proximal"]
    z = _unit(wrist - mid)
    across = joints["index-finger-phalanx-proximal"] - joints["pinky-finger-phalanx-proximal"]
    y = _unit(across - z * (across @ z))
    frame = np.stack([np.cross(y, z), y, z])
    v = (v - wrist) @ frame.T
    joints = {k: frame @ (p - wrist) for k, p in joints.items()}
    return v, tri, weights / weights.sum(1, keepdims=True), names, joints


def _point(chain, axis, goal):
    """The finger bent and swung sideways, as little as it takes, so that the
    middle of its last bone comes to goal."""
    *_, joints = _rest()
    root = [joints[n] for n in chain]
    side = np.cross(axis, _unit(root[1] - root[0]))

    def reach(turns):
        r, p, out = _turn(side, turns[3]), root[0], []
        for i in range(3):
            r = r @ _turn(axis, turns[i])
            out.append((r, p - r @ root[i]))
            p = r @ root[i + 1] + out[-1][1]
        return out

    def miss(turns):
        r, t = reach(turns)[2]
        return np.concatenate([r @ (root[2] + root[3]) / 2 + t - goal, (turns - [25, 60, 40, 0]) * .02])
    best = least_squares(miss, [25, 60, 40, 0], bounds=([-10, 0, 0, -22], [90, 105, 70, 22])).x
    out = reach(best)
    return dict(zip(chain, out + out[-1:]))


def _close(handle, thumb, trigger=None):
    """Transforms (rotation, translation) of each bone: each finger curls
    joint by joint until it touches the handle, and the thumb reaches for
    thumb = (where its last joint goes, where its tip goes).
    handle(points) -> distance, or the angles of every finger's three joints
    (and how far neighbouring fingers are fanned out).
    trigger: where the pad of the index finger goes instead, if it isn't on
    the handle."""
    *_, joints = _rest()
    pose = {}

    def bend(chain, axis, limits, radii):
        r, t = np.eye(3), np.zeros(3)
        for i, name in enumerate(chain[:-1]):
            here, nxt = joints[name], joints[chain[i + 1]]
            pivot = r @ here + t
            best = None
            for deg in np.arange(limits[i][0], limits[i][1] + 1, 2.0):
                rr = r @ _turn(axis, deg)
                pts = pivot + np.linspace(.35, 1, 8)[:, None] * (rr @ (nxt - here))
                if best is not None and callable(handle) and handle(pts.astype(F)).min() < radii[i]:
                    break
                best = rr
            r = best
            t = pivot - r @ here
            pose[name] = (r, t)
        pose[chain[-1]] = (r, t)

    for f, name in enumerate(FINGERS):
        chain = [f"{name}-{b}" for b in BONES]
        along = _unit(joints[chain[1]] - joints[chain[0]])
        # Curling towards the palm (-x): turn about the axis across the finger.
        axis = _unit(np.cross(along, [-1, 0, 0]))
        size = (9.5, 9.8, 9.2, 8.0)[f] + LEATHER
        if not callable(handle):
            bend(chain, axis, [(deg, deg) for deg in handle[:3]], (0, 0, 0))
            if len(handle) > 3:         # fan the fingers out in the plane of the palm
                fan, root = _turn([1, 0, 0], handle[3] * (1.5 - f)), joints[chain[0]]
                for b in chain:
                    turn, move = pose[b]
                    pose[b] = (fan @ turn, fan @ (move - root) + root)
            continue
        if trigger is not None and f == 0:
            pose.update(_point(chain, axis, np.asarray(trigger, float)))
            continue
        bend(chain, axis, ((5, 95), (5, 108), (5, 75)), (size, size * .93, size * .85))

    # The thumb: the smallest turns of its three joints that reach the targets.
    root = [joints[n] for n in THUMB]
    goal = np.concatenate([np.asarray(g, float) for g in thumb])

    def reach(turns):
        r, p, out = np.eye(3), root[0], []
        for i in range(3):
            r = r @ Rotation.from_rotvec(turns[3 * i:3 * i + 3]).as_matrix()
            out.append((r, p - r @ root[i]))
            p = r @ root[i + 1] + out[-1][1]
        return out

    def miss(turns):
        out = reach(turns)
        ip, tip = (r @ q + t for (r, t), q in zip(out[1:], root[2:]))
        return np.concatenate([np.concatenate([ip, tip]) - goal, turns * np.repeat([6, 9, 9], 3)])
    for name, (r, t) in zip(THUMB, reach(least_squares(miss, np.zeros(9)).x)):
        pose[name] = (r, t)
    pose[THUMB[-1]] = pose[THUMB[-2]]
    return pose


class Hand:
    """A posed hand as distance fields in hand axes.
    skin(p): the bare hand. back(p), thumb(p): below 0 inside the green panels
    over the back of the hand and the outside of the thumb. joints: posed."""

    def __init__(self, handle, thumb, trigger=None):
        v, tri, weights, names, rest = _rest()
        pose = _close(handle, thumb, trigger)
        moved = np.zeros_like(v)
        for k, name in enumerate(names):
            r, t = pose.get(name, (np.eye(3), np.zeros(3)))
            moved += weights[:, k:k + 1] * (v @ r.T + t)
        self.joints = {n: (pose[n][0] @ p + pose[n][1] if n in pose else p) for n, p in rest.items()}
        extra = np.hstack([v, weights])
        m, mv = tri, moved
        for _ in range(2):
            new = trimesh.remesh.subdivide_loop(mv, m, iterations=1)
            data, _f = trimesh.remesh.subdivide(np.hstack([mv, extra]), m)
            # subdivide_loop and subdivide order their new vertices differently:
            # carry the extra data over by nearest straight-subdivided vertex.
            _, near = cKDTree(data[:, :3]).query(new[0])
            mv, m, extra = new[0], new[1], data[near, 3:]
        skin = trimesh.Trimesh(mv, m, process=False)
        if skin.volume < 0:
            skin.invert()
        normals = skin.vertex_normals
        rest_v, w = extra[:, :3], extra[:, 3:]
        rest_n = trimesh.Trimesh(rest_v, skin.faces, process=False).vertex_normals

        lo, hi = mv.min(0) - 12, mv.max(0) + 12
        n = np.ceil((hi - lo) / CELL).astype(int) + 1
        grid = np.stack(np.meshgrid(*[lo[i] + CELL * np.arange(n[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
        dist, near = cKDTree(mv).query(grid, k=4)
        # Distance to the tangent planes nearby is smoother than to vertices.
        off = grid[:, None] - mv[near]
        flat = (off * normals[near]).sum(-1)
        wt = 1 / (dist + .05) ** 2
        wt /= wt.sum(1, keepdims=True)
        plane = (flat * wt).sum(1)
        far = dist[:, 0]
        d = np.where(far > 4, np.sign(plane) * far, plane)
        self.lo, self.n = lo, n
        self._d = ndimage.gaussian_filter(d.reshape(n), .5).astype(F)

        def field(values):
            return ndimage.gaussian_filter((values[near] * wt).sum(1).reshape(n), 1.6).astype(F)

        # Rounded panel over the back of the hand, stopping short of the
        # knuckles, measured on the hand at rest.
        mid_y = np.mean([rest[f"{f}-phalanx-proximal"][1] for f in FINGERS])
        half = 33.0
        # its front edge follows the knuckles, which fall back to the little finger
        front = np.interp(rest_v[:, 1], sorted(rest[f"{f}-phalanx-proximal"][1] for f in FINGERS),
                          [rest[f"{f}-phalanx-proximal"][2] for f in FINGERS[::-1]]) + 9
        edge = np.maximum(np.abs(rest_v[:, 1] - mid_y) - half, front - rest_v[:, 2])
        edge = np.maximum(edge, (.25 - rest_n[:, 0]) * 26)
        is_thumb = w[:, [names.index(t) for t in THUMB[1:]]].sum(1)
        self._back = field(np.maximum(edge, (is_thumb - .2) * 30))
        # Outside of the thumb: the half that faces away from the fingers.
        a, b = rest[THUMB[1]], rest[THUMB[3]]
        along = _unit(b - a)
        fingers = rest["index-finger-phalanx-proximal"] - a
        out = -_unit(fingers - along * (fingers @ along))
        s = (rest_v - a) @ along
        length = np.linalg.norm(b - a)
        side = np.maximum((.05 - rest_n @ out) * 13, np.maximum(-26 - s, s - length + 3))
        weight = w[:, [names.index(t) for t in THUMB]].sum(1)
        self._thumb = field(np.maximum(side, (.45 - weight) * 30))

    def _read(self, data, p):
        q = (np.asarray(p, float) - self.lo) / CELL
        c = np.clip(q, 0, np.array(self.n) - 1.001)
        return ndimage.map_coordinates(data, c.T, order=1).astype(F), (np.linalg.norm(q - c, axis=1) * CELL).astype(F)

    def skin(self, p):
        d, outside = self._read(self._d, p)
        return np.where(outside > 0, np.maximum(d, 0) + outside, d)

    def creases(self, p):
        """Height of the leather's folds: across each finger joint and round
        the base of the thumb, deepest where the joint bends."""
        h = np.zeros(len(p), F)
        for f in FINGERS + ("thumb",):
            chain = THUMB if f == "thumb" else [f"{f}-{b}" for b in BONES]
            for i in (1, 2):
                before, here, after = (self.joints[c] for c in (chain[i - 1], chain[i], chain[i + 1]))
                along = _unit(_unit(here - before) + _unit(after - here))
                q = p - here.astype(F)
                t = q @ along.astype(F)
                near = np.exp(-(t / 7) ** 2) * (np.linalg.norm(q, axis=1) < 17)
                h += .5 * near * np.cos(t * 2 * np.pi / 5.2)
        return h

    def back(self, p):
        return self._read(self._back, p)[0]

    def thumb(self, p):
        return self._read(self._thumb, p)[0]
