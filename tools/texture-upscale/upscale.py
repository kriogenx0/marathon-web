"""AI-upscale PNGs 4x with a Real-ESRGAN-family model (via spandrel), CPU.
Walls (opaque) are wrap-padded so the result still tiles seamlessly.
Sprites (with alpha) get colour bled into transparent pixels; alpha is
upscaled with bicubic and thresholded so edges stay crisp.
usage: upscale.py MODEL.pth OUTDIR IN.png..."""
import sys, os, numpy as np, torch
from PIL import Image, ImageFilter
from spandrel import ModelLoader

torch.set_num_threads(os.cpu_count())
model = ModelLoader().load_from_file(sys.argv[1]).eval()
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
S = model.scale

def run(rgb):  # HxWx3 uint8 -> (sH)x(sW)x3 uint8
    t = torch.from_numpy(rgb).permute(2, 0, 1)[None].float() / 255
    with torch.no_grad(): y = model(t)
    return (y[0].clamp(0, 1).permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)

for f in sys.argv[3:]:
    im = Image.open(f).convert('RGBA'); a = np.array(im)
    h, w = a.shape[:2]
    if a[..., 3].min() == 255:   # opaque tiling wall texture
        P = 16
        padded = np.pad(a[..., :3], ((P, P), (P, P), (0, 0)), mode='wrap')
        y = run(padded)[P * S:(P + h) * S, P * S:(P + w) * S]
        res = Image.fromarray(y, 'RGB')
    else:                         # sprite: bleed colour outward, keep alpha crisp
        rgb = im.convert('RGB'); mask = Image.fromarray(a[..., 3])
        bled = rgb
        for _ in range(4):
            bled = Image.composite(bled, bled.filter(ImageFilter.MaxFilter(3)), mask)
            mask = mask.filter(ImageFilter.MaxFilter(3))
        y = run(np.pad(np.array(bled), ((8, 8), (8, 8), (0, 0)), mode='edge'))[8 * S:(8 + h) * S, 8 * S:(8 + w) * S]
        alpha = Image.fromarray(a[..., 3]).resize((w * S, h * S), Image.BICUBIC).point(lambda v: 255 if v > 127 else 0)
        res = Image.fromarray(y, 'RGB'); res.putalpha(alpha)
    res.save(os.path.join(out, os.path.basename(f)), optimize=True)
    print(f, '->', res.size, flush=True)
