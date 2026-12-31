"""An anatomically real human body for the characters that are people.

The body is MakeHuman's base mesh with its shape targets, skeleton weights and
skin (makehumancommunity.org), which its authors released as CC0. ref/human holds
the parts that are needed here; prepare() made them:

    human.py FOLDER     with base.obj, default.mhskel, default_weights.mhw, the .target
                        files named in SHAPE, and the skin and eye pictures from the system assets
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, label, map_coordinates
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from rig import aim, unit

A = np.array
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ref", "human")
# A young, fit man, taller than he is broad.
SHAPE = {"african-male-young": 1.0, "maxmuscle": .1, "ideal": .6}
BODY, EYES = 13380, (14598, 14742)  # where the mesh keeps the body's corners and the eyes'
LIMBS = {"Pelvis": ("root", "pelvis", "spine05", "spine04"), "Head": ("head", "jaw", "neck02", "neck03", "eye", "levator", "oculi", "orbicularis",
         "oris", "risorius", "special", "temporalis", "tongue"), "Thigh": ("upperleg",), "Shin": ("lowerleg",), "Foot": ("foot", "toe"),
         "UArm": ("upperarm", "shoulder01"), "LArm": ("lowerarm",), "Hand": ("wrist", "metacarpal")}


def limb(bone):
    """Which of our bones a MakeHuman bone belongs to; fingers keep their own."""
    side = bone[-1] if bone[-2:] in (".L", ".R") else ""
    if bone.startswith("finger"):
        return bone[6:9].replace("-", "") + side
    for ours, theirs in LIMBS.items():
        if bone.startswith(theirs):
            return ours + (side if ours not in ("Pelvis", "Head") else "")
    return "Chest"


def prepare(folder):
    at = lambda name: os.path.join(folder, name)
    v, uv, faces, corners, group = [], [], [], [], ""
    for line in open(at("base.obj")):
        w = line.split()
        if line.startswith("v "):
            v.append([float(x) for x in w[1:4]])
        elif line.startswith("vt "):
            uv.append([float(x) for x in w[1:3]])
        elif line.startswith("g "):
            group = w[1]
        elif line.startswith("f ") and group in ("body", "helper-l-eye", "helper-r-eye"):
            q = [[int(x) - 1 for x in c.split("/")[:2]] for c in w[1:]]
            for t in ((0, 1, 2), (0, 2, 3))[:len(q) - 2]:
                if len({q[i][0] for i in t}) == 3:
                    faces.append([q[i][0] for i in t])
                    corners.append([q[i][1] for i in t])
    v = A(v)
    for name, share in SHAPE.items():
        for line in open(at(name + ".target")):
            if line[0] != "#" and line.strip():
                i, *move = line.split()
                v[int(i)] += share * A([float(x) for x in move])
    skeleton = json.load(open(at("default.mhskel")))
    weights = json.load(open(at("default_weights.mhw")))["weights"]
    joint = lambda bone, end: v[skeleton["joints"][skeleton["bones"][bone][end]]].mean(0)
    names = sorted({limb(b) for b in weights})
    share = np.zeros((len(v), len(names)), np.float32)
    for bone, pairs in weights.items():
        for i, w in pairs:
            share[int(i), names.index(limb(bone))] += w
    share[EYES[0]:EYES[1]] = np.eye(len(names))[names.index("Head")]
    share /= np.maximum(share.sum(1, keepdims=True), 1e-6)
    first = {"Pelvis": "root", "Chest": "spine03", "Head": "neck03", "ThighL": "upperleg01.L", "ShinL": "lowerleg01.L", "FootL": "foot.L",
             "UArmL": "upperarm01.L", "LArmL": "lowerarm01.L", "HandL": "wrist.L"}
    first |= {f"{f}{k}L": f"finger{f}-{k}.L" for f in range(1, 6) for k in range(1, 4)}
    joints = {n: joint(b, "head") for n, b in first.items()}
    joints |= {f"{f}4L": joint(f"finger{f}-3.L", "tail") for f in range(1, 6)}
    keep = np.r_[0:BODY, EYES[0]:EYES[1]]
    new = np.full(len(v), -1)
    new[keep] = np.arange(len(keep))
    used, corners = np.unique(corners, return_inverse=True)
    np.savez_compressed(os.path.join(HERE, "body.npz"), v=v[keep].astype(np.float32), t=new[A(faces)].astype(np.uint16),
                        uv=A(uv)[used].astype(np.float32), c=corners.reshape(-1, 3).astype(np.uint16),
                        share=np.round(share[keep] * 255).astype(np.uint8), names=names, joints=list(joints), at=A(list(joints.values())))
    Image.open(at("skin.png")).convert("RGB").save(os.path.join(HERE, "skin.jpg"), quality=88)
    Image.open(at("eye.png")).convert("RGB").resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "eye.jpg"), quality=90)


class Human:
    """The body, scaled to a height and brought into the rest pose that kit.Biped
    wants: legs straight down, the arms along one line. curl: how far the fingers
    of a hand close, as degrees for the knuckles, middle and end joints. frame: a
    lighter build: (how wide the chest is, how far apart the shoulders are, how far they
    drop, how thick the arms are), 1, 1, 0, 1 being the body as it is."""

    def __init__(self, tall=810.0, curl=None, frame=None):
        d = np.load(os.path.join(HERE, "body.npz"))
        self.t, self.uv, self.c = d["t"].astype(int), d["uv"], d["c"].astype(int)
        v, share = d["v"].astype(float), d["share"].astype(float)
        self.share = share / share.sum(1, keepdims=True)
        self.names = [str(n) for n in d["names"]]
        joint = {str(n): p for n, p in zip(d["joints"], d["at"])}
        size = tall / np.ptp(v[:, 1])
        ground = v[:, 1].min()
        middle = joint["ThighL"][2]

        def fit(p):
            """To size, and a little slimmer below the neck, as the sprites are."""
            p = (p - [0, ground, middle]) * size
            slim = 1 - .08 * np.clip((.885 * tall - p[..., 1:2]) / (.04 * tall), 0, 1)
            return p * np.concatenate([slim, np.ones_like(slim), slim ** .5], -1)
        v = fit(v)
        joint = {n: fit(p) for n, p in joint.items()}
        joint |= {n[:-1] + "R": p * [-1, 1, 1] for n, p in joint.items() if n.endswith("L")}
        for n in ("Pelvis", "Chest", "Head"):
            joint[n] = joint[n] * [0, 1, 1]
        self.eyes = v[BODY:]

        # Move the limbs into the rest pose.
        self.arm = unit((joint["HandL"] - joint["UArmL"]) * [1, 1, 0])
        move = {}
        for s, k in (("L", 1), ("R", -1)):
            length = lambda a, b: np.linalg.norm(joint[b + s] - joint[a + s])
            down, along = A([0, -1.0, 0]), self.arm * [k, 1, 1]
            for chain, way in ((("Thigh", "Shin", "Foot"), down), (("UArm", "LArm", "Hand"), along)):
                new = joint[chain[0] + s]
                for a, b in zip(chain, chain[1:]):
                    move[a + s] = (aim(joint[b + s] - joint[a + s], [0, 0, 1], way, [0, 0, 1]), joint[a + s], new)
                    new = new + way * length(a, b)
                last = chain[2] + s
                r = np.eye(3)
                if chain[2] == "Hand":  # along the arm, the back of the hand outwards
                    knuckle = joint["31" + s]
                    r = aim(knuckle - joint[last], joint["21" + s] - joint["51" + s], along, [0, 0, 1])
                move[last] = (r, joint[last], new)
            # Fingers close towards the palm, about the line of the knuckles.
            hand, palm = move["Hand" + s], np.cross(along, [0, 0, k * 1.0])
            for f in range(1, 6):
                r, _, _ = hand
                old = joint[f"{f}1{s}"]
                new = hand[2] + r @ (old - hand[1])
                turned = 0
                for i in range(1, 4):
                    here, there = joint[f"{f}{i}{s}"], joint[f"{f}{i + 1}{s}"]
                    way = r @ unit(there - here)
                    turned = turned + (curl[s][f][i - 1] if curl else 0)
                    if f == 1:
                        axis = unit(A(curl["thumb" + s], float) * [k, 1, 1]) if curl else A([0, 0, 1.0])
                    else:
                        axis = unit(np.cross(along, palm))
                    q = Rotation.from_rotvec(axis * np.radians(turned)).as_matrix()
                    move[f"{f}{i}{s}"] = (q @ r, here, new)
                    new = new + q @ way * np.linalg.norm(there - here)
                self.__dict__.setdefault("tips", {})[f"{f}{s}"] = new
        rows = []
        for n in self.names:
            r, old, new = move.get(n, (np.eye(3), np.zeros(3), np.zeros(3)))
            rows.append((v - old) @ r.T + new)
        self.v = np.einsum("bnk,nb->nk", np.stack(rows), self.share)
        self.joint = {n: (move[n][2] if n in move else p) for n, p in joint.items()}
        self.move = move
        # Fingers count as their hand from here on.
        self.bones = sorted({self.whole(n) for n in self.names})
        self.weight = np.stack([self.share[:, [i for i, n in enumerate(self.names) if self.whole(n) == b]].sum(1) for b in self.bones], 1)
        if frame:
            self.lighten(*frame)
        self.near = cKDTree(self.v[:BODY])

    def lighten(self, wide, broad, drop, thick):
        """Narrows the chest and the shoulders, lets these slope, and thins the arms."""
        shoulder = self.joint["UArmL"].copy()
        step = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
        inwards = A([-(1 - broad) * shoulder[0], -drop, 0])
        limb = lambda s: [self.bones.index(b + s) for b in ("UArm", "LArm", "Hand")]
        v = self.v[:BODY].copy()
        held = np.maximum(self.weight[:BODY][:, limb("L")].sum(1), self.weight[:BODY][:, limb("R")].sum(1))[:, None]
        mirror = np.where(v[:, :1] < 0, A([-1.0, 1, 1]), A([1.0, 1, 1]))
        q = v * mirror
        # The arms: thinner about their middle line, but for the hands.
        line = q - shoulder
        along = line @ self.arm
        middle = shoulder + along[:, None] * self.arm
        thin = 1 - (1 - thick) * held[:, 0] * step(-45, 10, along) * (1 - step(150, 220, along))
        arm = middle + (q - middle) * thin[:, None] + inwards
        # The trunk: by how high it is, and the shoulders' slope by how far out.
        high = .6 * step(385, 450, q[:, 1]) + .4 * step(480, 560, q[:, 1])
        high *= 1 - step(684, 712, q[:, 1])
        flat = np.where(q[:, 2] > 0, .75, .3) * (1 - wide) * q[:, 2] * step(540, 600, q[:, 1]) * (1 - step(660, 700, q[:, 1]))  # less of a chest
        at_top = (1 - wide) + (wide - broad) * step(610, 655, q[:, 1]) * step(20, 60, q[:, 0])
        trunk = q + np.stack([-at_top * q[:, 0] * high, -drop * step(24, shoulder[0], q[:, 0]) * step(580, 640, q[:, 1]) * (1 - step(712, 730, q[:, 1])), -flat], 1)
        self.v[:BODY] = (arm * held + trunk * (1 - held)) * mirror
        for n in list(self.joint):
            if n[:-1] in ("UArm", "LArm", "Hand") or n[0].isdigit():
                self.joint[n] = self.joint[n] + inwards * [1 if n[-1] == "L" else -1, 1, 1]
        for n in self.tips:
            self.tips[n] = self.tips[n] + inwards * [1 if n[-1] == "L" else -1, 1, 1]

    @staticmethod
    def whole(name):
        return "Hand" + name[-1] if name[0].isdigit() else name

    def hang(self, *only, firm=1.0):
        """How a shape on the body hangs on the bones, like the body under it. only: the bones it may use.
        firm: above 1 the bones share less, so that an arm at the side folds against the chest."""
        cols = [i for i, b in enumerate(self.bones) if not only or b in only]
        names = [self.bones[i] for i in cols]

        def bones(p):
            far, ix = self.near.query(p, k=6)
            w = 1 / (far + 1.0)
            w = np.einsum("nk,nkb->nb", w / w.sum(1, keepdims=True), self.weight[ix][:, :, cols]) + 1e-9
            order = np.argsort(-w, axis=1)[:, :2]
            two = np.take_along_axis(w, order, 1)
            two = two ** firm
            return [names[i] for i in order[:, 0]], [names[i] for i in order[:, 1]], two[:, 1] / two.sum(1)
        return bones

    def field(self, low, high, voxel, soft=0.0, eyes=False):
        """The body as a shape for sdf.py within a box. soft: how far to blur it, which
        bridges what cloth would."""
        tris = self.v[self.t[(self.t < BODY).all(1)] if not eyes else self.t]
        return field(tris, low, high, voxel, soft)

    def eyeball(self, side):
        e = self.v[BODY:]
        e = e[e[:, 0] * side > 0]
        return (e.min(0) + e.max(0)) / 2, np.ptp(e, axis=0).mean() / 2

    def colour(self, p, name="skin"):
        """The skin's painted colours at places on the body, 0 to 1."""
        if not hasattr(self, "_skin"):
            image = np.asarray(Image.open(os.path.join(HERE, "skin.jpg")), np.float32) / 255
            body = (self.t < BODY).all(1)
            tris, uv = self.v[self.t[body]], self.uv[self.c[body]]
            many = np.clip((np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1) * 2.5).astype(int), 3, 60)
            ix = np.repeat(np.arange(len(tris)), many)
            w = np.random.default_rng(1).dirichlet([1, 1, 1], len(ix))
            spots, st = np.einsum("nk,nkj->nj", w, tris[ix]), np.einsum("nk,nkj->nj", w, uv[ix])
            h, wide = image.shape[:2]
            at = [(1 - st[:, 1]) * h - .5, st[:, 0] * wide - .5]
            rgb = np.stack([map_coordinates(image[..., c], at, order=1, mode="nearest") for c in range(3)], 1)
            self._skin = cKDTree(spots), rgb
        tree, rgb = self._skin
        far, ix = tree.query(p, k=5)
        w = 1 / (far + .15) ** 2
        return np.einsum("nk,nkc->nc", w / w.sum(1, keepdims=True), rgb[ix])


def field(tris, low, high, voxel, soft=0.0):
    """Signed distance to a closed surface of triangles, on a grid, as a function of points."""
    low, high = A(low, float), A(high, float)
    pad = 14 + voxel * 3
    near = ((tris.max(1) > low - pad) & (tris.min(1) < high + pad)).all(1)
    tris = tris[near]
    normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(normal, axis=1)
    normal = normal / np.maximum(size, 1e-9)[:, None]
    many = np.clip((size / 2 / (voxel * .45) ** 2).astype(int) + 3, 3, 400)
    ix = np.repeat(np.arange(len(tris)), many)
    w = np.random.default_rng(2).dirichlet([1, 1, 1], len(ix))
    spots = np.einsum("nk,nkj->nj", w, tris[ix])
    tree = cKDTree(spots)
    n = np.ceil((high - low) / voxel).astype(int) + 1
    # Only close to the surface is it worked out; further away it is counted in voxels.
    mark = np.zeros(n, bool)
    cell = np.round((spots - low) / voxel).astype(int)
    ok = ((cell >= 0) & (cell < n)).all(1)
    mark[tuple(cell[ok].T)] = True
    rough = distance_transform_edt(~mark) * voxel
    band = rough < 3.2 * voxel
    where = np.argwhere(band)
    p = low + where * voxel
    far, hit = tree.query(p, k=4, workers=-1)
    # The side comes from the closest spots' faces together: at an edge one alone can be wrong.
    way = np.einsum("nkj,nkj->nk", p[:, None] - spots[hit], normal[ix[hit]])
    inside = (way / (far + .05 * voxel)).sum(1) < 0
    plane = np.abs(way[:, 0])
    distance = np.where(far[:, 0] < voxel, np.maximum(plane, far[:, 0] - .35 * voxel), far[:, 0])
    signed = np.full(n, np.nan, np.float32)
    signed[band] = np.where(inside, -distance, distance)
    outside = np.zeros(n, bool)
    regions, count = label(~band)
    # A region is outside if the band around it is.
    grown = np.stack([regions[tuple(np.clip(where + d, 0, n - 1).T)] for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))])
    vote = np.zeros(count + 1)
    for g in grown:
        np.add.at(vote, g, np.where(inside, -1, 1))
    outside = vote[regions] >= 0
    signed = np.where(band, signed, np.where(outside, rough, -rough)).astype(np.float32)
    if soft:
        signed = gaussian_filter(signed, soft / voxel)

    def f(p):
        q = (np.asarray(p, float) - low) / voxel
        inner = np.clip(q, 0, n - 1)
        beyond = np.linalg.norm(q - inner, axis=1) * voxel
        return (map_coordinates(signed, inner.T, order=1, mode="nearest") + beyond).astype(np.float32)
    return f


if __name__ == "__main__":
    prepare(sys.argv[1])
