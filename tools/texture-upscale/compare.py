"""Side-by-side: original (nearest 4x, what the game shows up close) | model A | model B."""
import sys
from PIL import Image, ImageDraw
name, out = sys.argv[1], sys.argv[2]
dirs = [('Original (4x pixel zoom)', 'work/orig'), ('Real-ESRGAN x4plus', 'work/esrgan'), ('realesr-general-x4v3', 'work/general')]
ims = []
for label, d in dirs:
    im = Image.open(f'{d}/{name}.png').convert('RGBA')
    if d == 'work/orig': im = im.resize((im.width * 4, im.height * 4), Image.NEAREST)
    ims.append((label, im))
W = sum(i.width for _, i in ims) + 10 * (len(ims) + 1); H = max(i.height for _, i in ims) + 40
sheet = Image.new('RGB', (W, H), (30, 30, 30)); d = ImageDraw.Draw(sheet); x = 10
for label, im in ims:
    sheet.paste(im, (x, 34), im); d.text((x, 10), label, fill=(230, 230, 230)); x += im.width + 10
sheet.save(out)
