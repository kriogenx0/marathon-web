"""Turn upscaled textures into an Aleph One high-res texture plugin.

usage: make_plugin.py [--marathon1] UPSCALED_DIR PLUGIN_DIR [SCALE]

UPSCALED_DIR holds cNN_bNNN.png files from upscale.py (4x). They are resized
to SCALE times the original size (default 2, which keeps the download small)
and listed in an MML file that the OpenGL renderer loads. Opaque textures are
saved as JPEG (about a quarter the size of PNG); ones with transparency stay
PNG with a 256-colour palette.

Leave the skies of Marathon 2 and Infinity (collections 27-30) out: the Shapes
files have a 1024-pixel version of them in their true colours, and the engine
shows that when nothing replaces it.

--marathon1: the art is from the first Marathon, which numbers its collections
differently.
"""
import glob
import os
import re
import sys

from PIL import Image

WALLS = {17, 18, 19, 20, 21}
M1_WALLS = {2, 8, 17, 18, 19, 24}   # 8 and 24 are control panels
MODEL_SCALE = 4


def main(src, plugin, scale=2, walls=WALLS):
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
        if scale != MODEL_SCALE:
            size = (im.width * scale // MODEL_SCALE, im.height * scale // MODEL_SCALE)
            im = im.resize(size, Image.LANCZOS)
        if im.mode != "RGBA" or im.getchannel("A").getextrema()[0] == 255:
            name = name[:-4] + ".jpg"
            im.convert("RGB").save(os.path.join(tex_dir, name), quality=90, subsampling=0)
        else:
            # 256-colour palette (the originals had fewer): about a quarter the size.
            im = im.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE,
                                             dither=Image.Dither.NONE)
            im.save(os.path.join(tex_dir, name), optimize=True)
        # Sprites were upscaled from their first colour table; other tables
        # (recoloured enemy variants, team colours) keep the original art.
        clut = "" if coll in walls else ' clut="0"'
        entries.append(f'    <texture coll="{coll}"{clut} bitmap="{bitmap}" '
                       f'normal_image="textures/{name}"/>')

    with open(os.path.join(plugin, "textures.mml"), "w") as f:
        f.write("<marathon>\n  <opengl>\n")
        f.write("\n".join(entries))
        f.write("\n  </opengl>\n</marathon>\n")
    with open(os.path.join(plugin, "Plugin.xml"), "w") as f:
        f.write(f'<plugin name="HD Textures" version="1.0"\n'
                f'        description="AI-upscaled ({scale}x) walls and sprites for the OpenGL renderer"\n'
                f'        minimum_version="20150620">\n'
                f'  <mml file="textures.mml"/>\n'
                f'</plugin>\n')
    print(f"{len(entries)} textures -> {plugin}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--marathon1"]
    main(args[0], args[1], int(args[2]) if len(args) > 2 else 2,
         M1_WALLS if "--marathon1" in sys.argv else WALLS)
