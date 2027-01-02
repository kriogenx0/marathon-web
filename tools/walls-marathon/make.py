"""Draws Marathon 1's walls and all three games' switches anew and puts them in
a game's HD Textures plugin.

usage: make.py SHAPES PLUGIN_DIR [COLL[:BITMAP] ...] [--game GAME] [--preview FILE]

SHAPES: the game's own, such as "data/Scenarios/Marathon/Shapes.shps". Only the
walls named, or all. GAME: marathon (if left out), marathon2 or infinity.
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



def drawings(game):
    """What draws each bitmap: {collection: {bitmap: (function, material, how)}}."""
    import switches
    if game != "marathon":
        return {"marathon2": switches.MARATHON2, "infinity": switches.INFINITY}[game]
    return {**{c: importlib.import_module(f"c{c:02}").W for c in (2, 17, 18, 19)}, **switches.MARATHON}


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
    game, coll, number, original = job
    fn, mat, how = drawings(game)[coll][number]
    w = wall.Wall(Image.open(original), coll * 100 + number, mat, **how)
    w.before = os.path.join(HERE, "upscaled", game, f"c{coll:02}_b{number:03}.jpg")
    fn(w)
    colour, mat = w.finish()
    return coll, number, original, colour, mat, w.glow if w.glow.any() else None, w.halos or None


def glow_picture(lights):
    """{colour: how strong, as opacity}. Each point has its strongest colour."""
    levels = 256 // len(lights)
    small = [np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((GLOW_SIZE, GLOW_SIZE), Image.LANCZOS)) for a in lights.values()]
    which, a = np.argmax(small, 0), np.max(small, 0).astype(int)
    im = Image.fromarray((which * levels + (a * (levels - 1) + 127) // 255).astype(np.uint8), "P")
    im.putpalette(b"".join(bytes.fromhex(c) * levels for c in lights))
    im.info["transparency"] = bytes(k * 255 // (levels - 1) for k in range(levels)) * len(lights)
    return im


def picture(a, size=None):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    return im.resize((size, size), Image.LANCZOS) if size else im


def lights(glow):
    """What is lit, solid where it is bright and clear where it is dark."""
    alpha = np.clip(glow.max(2) * 5, 0, 1)
    colour = glow / np.maximum(alpha, .2)[..., None]
    im = Image.fromarray((np.clip(np.dstack([colour, alpha]), 0, 1) * 255 + .5).astype(np.uint8), "RGBA")
    return im.quantize(256, method=Image.Quantize.FASTOCTREE)


def main(args):
    preview = None
    if "--preview" in args:
        i = args.index("--preview")
        preview = args[i + 1]
        del args[i:i + 2]
    game = "marathon"
    if "--game" in args:
        i = args.index("--game")
        game = args[i + 1]
        del args[i:i + 2]
    todo = drawings(game)
    shapes, plugin, *names = args
    jobs = []
    with tempfile.TemporaryDirectory() as tmp, Pool(int(os.environ.get("WALL_JOBS", max(1, os.cpu_count() - 2)))) as pool:
        extract_shapes.main(shapes, tmp, sorted(todo))
        for c in sorted(todo):
            for b in sorted(todo[c]):
                if not names or str(c) in names or f"{c}:{b}" in names:
                    jobs.append((game, c, b, f"{tmp}/c{c:02}_b{b:03}.png"))
        done = pool.imap(draw, jobs)
        if preview:
            side, cols = int(os.environ.get("SHEET", 500)), 3
            sheet = Image.new("RGB", (cols * (side + 6), -(-len(jobs) // cols) * (side + 6)))
            for i, (_, _, original, colour, mat, _, halos) in enumerate(done):
                if halos:
                    colour = colour + sum(wall.rgb(c) * a[..., None] for c, a in halos.items())
                im = picture(lit(colour, mat), side)
                im.paste(Image.open(original).convert("RGB").resize((110, 110), Image.LANCZOS), (side - 110, side - 110))
                sheet.paste(im, (i % cols * (side + 6), i // cols * (side + 6)))
            sheet.save(preview)
            return
        textures, mml = os.path.join(plugin, "textures"), os.path.join(plugin, "textures.mml")
        text = open(mml).read()
        for c, b, _, colour, mat, glow, halos in done:
            base = os.path.join(textures, f"c{c:02}_b{b:03}")
            picture(colour).save(base + "_albedo.jpg", quality=COLOUR_QUALITY, optimize=True, progressive=True)
            picture(mat, RELIEF_SIZE).save(base + "_bump.jpg", quality=RELIEF_QUALITY, optimize=True, subsampling=0)
            name = f"textures/c{c:02}_b{b:03}"
            line = f'<texture coll="{c}" bitmap="{b}" offset_image="{name}_bump.jpg" normal_image="{name}_albedo.jpg"/>'
            if glow is not None:        # as the terminals' (tools/terminals/fronts.py)
                lights(glow).save(base + "_glow.png", optimize=True)
                line = line.replace("/>", f' glow_image="{name}_glow.png" minimum_glow_intensity="0.7"/>')
            elif halos:            # light that is added to the picture
                glow_picture(halos).save(base + "_glow.png", optimize=True)
                line = line.replace("/>", f' glow_image="{name}_glow.png" glow_blend="1" minimum_glow_intensity="{GLOW_LEAST}"/>')
            text = re.sub(rf'<texture coll="{c}" bitmap="{b}" [^>]*/>', line, text)
        open(mml, "w").write(text)


COLOUR_QUALITY, RELIEF_SIZE, RELIEF_QUALITY = 72, 512, 78
GLOW_SIZE, GLOW_LEAST = 1024, .9      # GLOW_LEAST: how bright it stays in the dark

if __name__ == "__main__":
    main(sys.argv[1:])
