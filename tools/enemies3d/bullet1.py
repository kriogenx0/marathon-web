"""Where a bullet of the first game hits a wall: a yellow flash, sparks, and chips that fly off and fall.

    bullet1.py [--look PICTURE]

It takes the place of sequence 3 of collection 1, which the magnum, the assault rifle and
the trooper's gun share. The flash and the sparks are those of blood.py, in Bungie's yellow.

The skin also has a strip of light, where others have their blood: the trail that the
bullet draws behind it (trace_bullet() in GameWorld/blood.cpp). Bungie's bullets can't be
seen on their way; the <tracer> element adds the trail, and without it there is none.
"""
import argparse
import os

import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull

import blood
import kit
from kit import A, noise
from rig import Mesh, Part, Skeleton, bake, colour, draw, turn, unit, write_dim3

TICKS = 16
CHIPS = 14
CHIP = 2  # the material after blood.SPARK and blood.FLASH
TRACER = 2400  # world units
AFAR = [blood.around(i, CHIPS, .4) * blood.SPREAD * .8 for i in range(CHIPS)]
RIG = Skeleton(blood.BONES | {f"Chip{i}": (None, tuple(AFAR[i])) for i in range(CHIPS)})

YELLOW = kit.ramp("4a1a00", "7a3c00", "9c6200", "b08414", "c4a85a")  # dark, because its glow is added to the light it stands in
GREY = kit.ramp("2a2a2c", "4c4c50", "74747a", "9a9aa0", "c4c4ca")
TRAIL = kit.ramp("000000", "24140a", "6a4214", "c08c34", "ffe6a0")  # light is added, so black is nothing


def chip(i):
    """A splinter with flat faces and sharp edges."""
    r = np.random.RandomState(900 + i)
    points = A([unit(r.normal(size=3)) * r.uniform(.7, 1.1) for _ in range(9)]) * r.uniform(3.5, 9) * [1, r.uniform(.5, .8), r.uniform(.35, .6)]
    hull = ConvexHull(points)
    v = points[hull.simplices]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    inward = (n * v.mean(1)).sum(1) < 0
    v[inward] = v[inward][:, ::-1]
    n[inward] *= -1
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    return Part((v.reshape(-1, 3) + AFAR[i], np.repeat(n, 3, 0), np.arange(len(v) * 3).reshape(-1, 3)), CHIP, f"Chip{i}", scene=False)


def hit(seed):
    """Chips jump off with the sparks, slower, turn over and fall."""
    r = np.random.RandomState(seed)
    thrown = []
    for _ in range(CHIPS):
        a, off = r.uniform(0, 2 * np.pi), np.sqrt(r.uniform())
        way = unit([np.cos(a) * off, np.sin(a) * off + .3, -np.sqrt(max(1 - off * off, .05))])
        thrown.append((way * 520 * r.lognormal(0, .4), r.uniform(-900, 900, 3), r.uniform(.3, .55)))
    out = []
    for k, w in enumerate(blood.glint(seed, fast=1150, bright=.55, ticks=TICKS)):
        now = (k + .7) / 30
        for i, (speed, spin, gone) in enumerate(thrown):
            w[f"Chip{i}"] = (turn(*(spin * now)), blood.flown(A([0, 0, 0.0]), speed, now)[0]) if now < gone else kit.AWAY
        out.append(w)
    return out


def surface(p, n, material):
    if material == CHIP:
        return np.clip(.5 + .7 * (noise(p * .35, 7) - .5), 0, 1)
    return blood.surface(p, n, material)


if __name__ == "__main__":
    options = argparse.ArgumentParser()
    options.add_argument("--look")
    options = options.parse_args()
    mesh = Mesh([*blood.parts(.6), *[chip(i) for i in range(CHIPS)]])
    mesh.uv = np.asarray(mesh.uv) * blood.SHEET
    print(len(mesh.t), "triangles", len(mesh.v), "vertices")
    sequences = [hit(40 + k) for k in range(blood.KINDS)]
    value, material, _ = bake(mesh, 256, lambda p, n, m, ao, edge, height=False: surface(p, n, m))

    models = os.path.join(kit.PLUGIN_1, "models")
    write_dim3(os.path.join(models, "bullet.dim3"), os.path.join(models, "bullet-poses.dim3"), mesh, RIG, sequences)
    size = len(value)
    first = round(size * blood.STRIP[0]) - 4
    skin = np.asarray(colour(value, material, [YELLOW, YELLOW, GREY])).copy()
    skin[first:] = np.round(np.stack([np.interp(np.linspace(0, 1, size), np.linspace(0, 1, len(TRAIL)), A(TRAIL, float)[:, c]) for c in range(3)], -1))
    Image.fromarray(skin).save(os.path.join(models, "bullet.jpg"), quality=95, subsampling=0)
    # Red: what shines in the dark. Green: gloss. Blue: how high the surface stands.
    shines = np.where(material == CHIP, 0, 235)
    shines[first:] = 255
    look = np.stack([shines, np.where(material == CHIP, 90, 0), np.full(shines.shape, 128)], -1).astype(np.uint8)
    look[first:, :, 1] = 0
    Image.fromarray(look).save(os.path.join(models, "bullet-surface.jpg"), quality=95, subsampling=0)
    with open(os.path.join(kit.PLUGIN_1, "bullet.mml"), "w") as fh:
        fh.write(f"""<!--
  Where a bullet hits, as a 3D model in place of its sprites, and the trail it draws on its way.
  Written by tools/enemies3d/bullet1.py; see the README there for how it works.
-->
<marathon>
  <opengl>
    <model coll="1" type="dim3" file="models/bullet.dim3" file1="models/bullet-poses.dim3"
           lit="true" scale="1" side="0" force_sprite_depth="true">
      <seq_map seq="3" model_seq="0"/>
      <sparks model_seq="0" kinds="{blood.KINDS}" ticks="{TICKS}"/>
      <tracer length="{TRACER}"/>
      <skin clut="0" normal_image="models/bullet.jpg" glow_image="models/bullet-surface.jpg"/>
    </model>
  </opengl>
</marathon>
""")
    if options.look:
        page = Image.new("RGB", (8 * 240, 2 * 240 + 256))
        for row, poses in enumerate(sequences[:2]):
            for i, f in enumerate((0, 1, 2, 3, 5, 8, 11, 14)):
                page.paste(draw(mesh, RIG, poses[f], Image.fromarray(skin), 20, height=240, width=240, scale=.5, up=0), (i * 240, row * 240))
        page.paste(Image.fromarray(skin), (0, 480))
        page.save(options.look)
