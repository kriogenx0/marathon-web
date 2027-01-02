"""Draws Marathon 1's walls anew and puts them in its HD Textures plugin.

usage: make.py SHAPES PLUGIN_DIR [COLL[:BITMAP] ...] [--preview FILE]

SHAPES: "data/Scenarios/Marathon/Shapes.shps". Only the walls named, or all.
--preview: only a sheet of them, lit as Shaders/bump.frag does, next to the original.
"""
import importlib
import os
import re
import sys
import tempfile
from multiprocessing import Pool

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "texture-upscale")]
import extract_shapes  # noqa: E402
import wall  # noqa: E402

COLLECTIONS = [c for c in (2, 17, 18, 19) if os.path.exists(os.path.join(HERE, f"c{c:02}.py"))]


def lit(colour, mat, light=.85):
    """What Shaders/bump.frag makes of it, seen straight on."""
    n = mat[..., :2] * 2 - 1
    z = np.sqrt(np.clip(1 - (n ** 2).sum(2), 0, 1))
    at_key = np.maximum(n[..., 1] * .55 + z * .835, 0)
    a2 = np.clip(mat[..., 2], .08, 1) ** 4
    ggx = lambda c: np.minimum(a2 / (np.pi * (c * c * (a2 - 1) + 1) ** 2), 8)
    half = np.array([0, .55, 1.835]) / np.hypot(.55, 1.835)
    spec = ggx(z) * .12 + ggx(np.maximum(n[..., 1] * half[1] + z * half[2], 0)) * .1 * at_key
    metal = np.clip(1 - 4 * (colour.max(2) - colour.min(2)), 0, 1)[..., None] * .6
    return np.clip(colour * ((.25 + .95 * at_key) * light)[..., None] + (.04 * (1 - metal) + colour * metal) * spec[..., None] * light ** 2, 0, 1)


def draw(job):
    coll, number, original = job
    fn, mat, how = importlib.import_module(f"c{coll:02}").W[number]
    w = wall.Wall(Image.open(original), coll * 100 + number, mat, **how)
    fn(w)
    return (coll, number, original) + w.finish()


def picture(a, size=None):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    return im.resize((size, size), Image.LANCZOS) if size else im


def main(args):
    preview = None
    if "--preview" in args:
        i = args.index("--preview")
        preview = args[i + 1]
        del args[i:i + 2]
    shapes, plugin, *names = args
    jobs = []
    with tempfile.TemporaryDirectory() as tmp, Pool(max(1, os.cpu_count() - 2)) as pool:
        extract_shapes.main(shapes, tmp, COLLECTIONS)
        for c in COLLECTIONS:
            for b in sorted(importlib.import_module(f"c{c:02}").W):
                if not names or str(c) in names or f"{c}:{b}" in names:
                    jobs.append((c, b, f"{tmp}/c{c:02}_b{b:03}.png"))
        done = pool.imap(draw, jobs)
        if preview:
            side, cols = 500, 3
            sheet = Image.new("RGB", (cols * (side + 6), -(-len(jobs) // cols) * (side + 6)))
            for i, (_, _, original, colour, mat) in enumerate(done):
                im = picture(lit(colour, mat), side)
                im.paste(Image.open(original).convert("RGB").resize((110, 110), Image.LANCZOS), (side - 110, side - 110))
                sheet.paste(im, (i % cols * (side + 6), i // cols * (side + 6)))
            sheet.save(preview)
            return
        textures, mml = os.path.join(plugin, "textures"), os.path.join(plugin, "textures.mml")
        text = open(mml).read()
        for c, b, _, colour, mat in done:
            base = os.path.join(textures, f"c{c:02}_b{b:03}")
            picture(colour).save(base + "_albedo.jpg", quality=COLOUR_QUALITY, optimize=True, progressive=True)
            picture(mat, RELIEF_SIZE).save(base + "_bump.jpg", quality=RELIEF_QUALITY, optimize=True, subsampling=0)
            name = f"textures/c{c:02}_b{b:03}"
            line = f'<texture coll="{c}" bitmap="{b}" offset_image="{name}_bump.jpg" normal_image="{name}_albedo.jpg"/>'
            text = re.sub(rf'<texture coll="{c}" bitmap="{b}" [^>]*/>', line, text)
        open(mml, "w").write(text)


COLOUR_QUALITY, RELIEF_SIZE, RELIEF_QUALITY = 72, 512, 78

if __name__ == "__main__":
    main(sys.argv[1:])
