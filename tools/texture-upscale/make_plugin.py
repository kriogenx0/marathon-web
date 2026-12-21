"""Turn upscaled textures into an Aleph One high-res texture plugin.

usage: make_plugin.py UPSCALED_DIR PLUGIN_DIR [SCALE [ORIGINALS_DIR]]

UPSCALED_DIR holds cNN_bNNN.png files from upscale.py (4x). They are resized
to SCALE times the original size (default 2, which keeps the download small)
and listed in an MML file that the OpenGL renderer loads. Opaque textures are
saved as JPEG (about a quarter the size of PNG); ones with transparency stay
PNG with a 256-colour palette. Landscapes
(collections 27-30) are stored sideways in the Shapes file, so they are
turned upright here.
"""
import glob
import os
import re
import sys

from PIL import Image

LANDSCAPES = {27, 28, 29, 30}
WALLS = {17, 18, 19, 20, 21}
# Star fields: one-pixel stars on black. AI upscaling and smooth resizing
# wash them out, so these are scaled from the original with nearest-neighbour.
STARFIELDS = {30}
MODEL_SCALE = 4


def pow2(n):
    """Nearest power of two to n."""
    p = 1
    while p * 2 <= n:
        p *= 2
    return p * 2 if n - p > p * 2 - n else p


def main(src, plugin, scale=2, orig=None):
    tex_dir = os.path.join(plugin, "textures")
    os.makedirs(tex_dir, exist_ok=True)
    entries = []
    for path in sorted(glob.glob(os.path.join(src, "c*_b*.png"))):
        name = os.path.basename(path)
        m = re.match(r"c(\d+)_b(\d+)\.png$", name)
        if not m:
            continue
        coll, bitmap = int(m.group(1)), int(m.group(2))
        im = Image.open(path)
        if coll in STARFIELDS and orig:
            im = Image.open(os.path.join(orig, name))
            im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        elif scale != MODEL_SCALE:
            size = (im.width * scale // MODEL_SCALE, im.height * scale // MODEL_SCALE)
            im = im.resize(size, Image.LANCZOS)
        if coll in LANDSCAPES:
            im = im.transpose(Image.Transpose.ROTATE_90)
            # WebGL 1 can't repeat (wrap) a texture whose sides aren't powers
            # of two and draws it black, so stretch the panorama to one.
            resample = Image.NEAREST if coll in STARFIELDS else Image.LANCZOS
            im = im.resize((pow2(im.width), pow2(im.height)), resample)
        if coll in STARFIELDS:
            im.convert("RGB").save(os.path.join(tex_dir, name), optimize=True)  # JPEG blurs the stars away
        elif im.mode != "RGBA" or im.getchannel("A").getextrema()[0] == 255:
            name = name[:-4] + ".jpg"
            im.convert("RGB").save(os.path.join(tex_dir, name), quality=90, subsampling=0)
        else:
            # 256-colour palette (the originals had fewer): about a quarter the size.
            im = im.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE,
                                             dither=Image.Dither.NONE)
            im.save(os.path.join(tex_dir, name), optimize=True)
        # Sprites were upscaled from their first colour table; other tables
        # (recoloured enemy variants, team colours) keep the original art.
        clut = "" if coll in WALLS or coll in LANDSCAPES else ' clut="0"'
        entries.append(f'    <texture coll="{coll}"{clut} bitmap="{bitmap}" '
                       f'normal_image="textures/{name}"/>')

    with open(os.path.join(plugin, "textures.mml"), "w") as f:
        f.write("<marathon>\n  <opengl>\n")
        f.write("\n".join(entries))
        f.write("\n  </opengl>\n</marathon>\n")
    with open(os.path.join(plugin, "Plugin.xml"), "w") as f:
        f.write(f'<plugin name="HD Textures" version="1.0"\n'
                f'        description="AI-upscaled ({scale}x) walls, skies and sprites for the OpenGL renderer"\n'
                f'        minimum_version="20150620">\n'
                f'  <mml file="textures.mml"/>\n'
                f'</plugin>\n')
    print(f"{len(entries)} textures -> {plugin}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2,
         sys.argv[4] if len(sys.argv) > 4 else None)
