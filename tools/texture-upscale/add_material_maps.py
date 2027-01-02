"""Give a game's HD Textures plugin material maps for its walls, and list them
in its MML so the engine draws those walls with Shaders/bump.frag.

usage: add_material_maps.py PLUGIN_DIR COLL[,COLL...] [SKIP ...]

COLL: wall collections (Marathon: 2,8,17,18,19,24; Marathon 2: 17,18,19,21).
SKIP: textures to leave plain, as cNN_bNNN, such as liquids: the maps add
scratched metal. Walls with see-through parts (PNG) stay plain too.

Run tools/terminals/fronts.py after this: the terminal fronts come from there.
"""
import os
import re
import sys

import numpy as np
from PIL import Image, ImageFilter

import make_material_maps as maps

HERE = os.path.dirname(os.path.abspath(__file__))


# Switches and terminals: Marathon keeps them in their own collections, the
# other games in the first five textures of each wall collection.
PANELS = re.compile(r"c(08|24)_b\d\d\d|c(17|18|19|21)_b00[0-4]")


def keep_screens(textures, base):
    """Put a panel's lit screens back as drawn: glass is flat and unscratched,
    and its black must stay black for the display to read."""
    path = os.path.join(textures, base)
    big = Image.open(path + ".jpg").convert("RGB").resize((maps.SIZE, maps.SIZE), Image.LANCZOS)
    hsv = np.asarray(big.convert("HSV"), np.float32) / 255
    dark = hsv[..., 2] < 0.16
    lit = (hsv[..., 1] > 0.55) & (hsv[..., 2] > 0.3)
    mask = Image.fromarray(((dark | lit) * 255).astype(np.uint8))
    # Close the gaps between letters, then drop thin seams and shadows.
    for f in (ImageFilter.MaxFilter(9), ImageFilter.MinFilter(17), ImageFilter.MaxFilter(9),
              ImageFilter.GaussianBlur(2)):
        mask = mask.filter(f)
    m = np.asarray(mask, np.float32)[..., None] / 255
    for kind, target, quality in (("albedo", np.asarray(big, np.float32), 85),
                                  ("bump", np.array([127.5, 127.5, 110], np.float32), 82)):
        name = f"{path}_{kind}.jpg"
        a = np.asarray(Image.open(name).convert("RGB"), np.float32)
        Image.fromarray((a * (1 - m) + target * m).astype(np.uint8)).save(name, quality=quality)


def main(plugin, colls, skip):
    marathon1 = 8 in colls
    textures = os.path.join(plugin, "textures")
    for coll in colls:
        maps.main(textures, textures, f"c{coll:02d}_", os.path.join(HERE, "detail"))
    mml = os.path.join(plugin, "textures.mml")
    text = open(mml).read()
    count = 0

    def line(m):
        nonlocal count
        base = m.group(2)
        if int(base[1:3]) not in colls:
            return m.group(0)
        if base in skip:
            for kind in ("bump", "albedo"):
                os.remove(os.path.join(textures, f"{base}_{kind}.jpg"))
            return m.group(0)
        count += 1
        if PANELS.fullmatch(base) and (base[1:3] in ("08", "24")) == marathon1:
            keep_screens(textures, base)
        return f'{m.group(1)}offset_image="textures/{base}_bump.jpg" normal_image="textures/{base}_albedo.jpg"/>'

    text = re.sub(r'(<texture [^>]*?)normal_image="textures/(c\d\d_b\d\d\d)\.jpg"/>', line, text)
    open(mml, "w").write(text)
    print(f"{count} walls with material maps in {plugin}")


if __name__ == "__main__":
    main(sys.argv[1], [int(c) for c in sys.argv[2].split(",")], set(sys.argv[3:]))
