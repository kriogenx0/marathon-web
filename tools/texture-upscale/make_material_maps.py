"""Derive a bump map from each wall texture so the engine's bump shader
(Shaders/bump.frag) can light the game's own art with depth.
usage: make_material_maps.py IN_DIR OUT_DIR [NAME_PREFIX] [DETAIL_DIR]
DETAIL_DIR (optional) holds photo-scanned CC0 materials from ambientCG
(see tools/texture-upscale/detail/README.md). Their fine detail (grain, wear,
scratches) is blended over each wall at 2x the HD size, while the wall's own
colours and layout stay as Bungie drew them.
Writes NAME_bump.jpg per image, packed for Shaders/bump.frag:
R, G = tangent-space normal x, y (z is rebuilt in the shader),
B = roughness (JPEG keeps the download small, so there is no height channel),
and NAME_albedo.jpg: the texture with its painted-in shading damped, so the
shader's own lighting (through the normal map) supplies the relief."""
import os, sys, numpy as np
from PIL import Image, ImageFilter

def bump(rgb, strength=3.0):
    lum = Image.fromarray(rgb).convert('L')
    # Height: dark seams and panel gaps sit lower than bright plates.
    h = np.asarray(lum.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
    # Wrap-around gradients so tiling walls stay seamless.
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    # Green points up the wall, as in the scanned detail and as bump.frag reads it;
    # the picture's rows count down it.
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    # Roughness: worn, detailed or dark areas are rough; broad bright
    # plates are smoother. Never one value across the texture.
    l = np.asarray(lum, np.float32) / 255
    soft = np.asarray(lum.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    detail = np.abs(l - soft)
    rough = np.clip(0.85 - 0.45 * l + 4.0 * detail, 0.25, 1.0)
    rgba = np.dstack([(n[..., 0] * 0.5 + 0.5) * 255, (n[..., 1] * 0.5 + 0.5) * 255,
                      rough * 255, h * 255]).astype(np.uint8)
    return rgba

def blur(rgb, r):
    return np.dstack([np.asarray(Image.fromarray(rgb[..., i]).filter(ImageFilter.GaussianBlur(r)), np.float32)
                      for i in range(3)])


def albedo(rgb, keep=0.45, blur_scale=1):
    """The painted shading sits in the middle band (bevel highlights and soft
    shadows). Keep the broad colour and the fine detail, damp the band between."""
    a = rgb.astype(np.float32)
    low, mid = blur(rgb, 8 * blur_scale), blur(rgb, 1.5 * blur_scale)
    return np.clip(low + keep * (mid - low) + (a - mid), 0, 255).astype(np.uint8)


SIZE = 512


def load_detail(d):
    """Fine-scale layers from the scanned metal, each high-passed so only
    detail (not the scan's own colour or lighting) is added."""
    if not d:
        return None
    def img(name, mode):
        return Image.open(os.path.join(d, name)).convert(mode).resize((1024, 1024), Image.LANCZOS)
    col = np.asarray(img('Metal046A_1K-JPG_Color.jpg', 'L'), np.float32)
    col_hp = col - np.asarray(Image.fromarray(col.astype(np.uint8)).filter(ImageFilter.GaussianBlur(24)), np.float32)
    nrm = np.asarray(img('Metal046A_1K-JPG_NormalGL.jpg', 'RGB'), np.float32) / 127.5 - 1
    rgh = np.asarray(img('Metal046A_1K-JPG_Roughness.jpg', 'L'), np.float32) / 255
    rgh_hp = rgh - np.asarray(Image.fromarray((rgh * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(24)), np.float32) / 255
    scr = np.asarray(img('Scratches002_1K-JPG_Opacity.jpg', 'L'), np.float32) / 255
    return col_hp, nrm, rgh_hp, scr


def detail_tile(layers, seed):
    """A SIZE x SIZE window of the detail at a per-texture random offset and
    quarter turn, so neighbouring walls never show the same marks."""
    rng = np.random.default_rng(seed)
    ox, oy = rng.integers(0, 1024, 2)
    k = int(rng.integers(0, 4))
    out = []
    for a in layers:
        a = np.roll(np.roll(a, -oy, 0), -ox, 1)[:SIZE, :SIZE]
        a = np.rot90(a, k)
        if a.ndim == 3 and k % 2:  # rotate the normal's xy with the image
            a = np.dstack([a[..., 1] * (1 if k == 1 else -1), a[..., 0] * (-1 if k == 1 else 1), a[..., 2]])
        elif a.ndim == 3 and k == 2:
            a = np.dstack([-a[..., 0], -a[..., 1], a[..., 2]])
        out.append(np.ascontiguousarray(a))
    return out


def with_detail(rgb, layers, seed):
    """Upsize the wall to SIZE, then add scanned grain, wear and scratches:
    colour by luminance only (so hues stay Bungie's), normals combined with
    the wall's own relief, roughness varied and scratches polished."""
    big = np.asarray(Image.fromarray(rgb).resize((SIZE, SIZE), Image.LANCZOS))
    rgba = bump(big, strength=1.6)
    if layers is None:
        return albedo(big, blur_scale=2), rgba
    col_hp, nrm, rgh_hp, scr = detail_tile(layers, seed)
    a = albedo(big, blur_scale=2).astype(np.float32)
    # Grime settles in recesses (the wall's own seams and panel gaps); edges
    # that stand out are worn bright; the scan adds grain and scuffs.
    h = rgba[..., 3].astype(np.float32) / 255
    cavity = np.clip((blur(np.dstack([h * 255] * 3).astype(np.uint8), 6)[..., 0] / 255 - h) * 6, 0, 1)
    gy, gx = np.gradient(h)
    edge = np.clip(np.hypot(gx, gy) * 40, 0, 1) * (1 - cavity)
    # Lit screens, lamps and vivid paint get less wear, so displays and
    # warning colours stay readable.
    hsv = np.asarray(Image.fromarray(big).convert('HSV'), np.float32) / 255
    w = (1 - np.clip((hsv[..., 2] - 0.7) * 4, 0, 1) * np.clip((hsv[..., 1] - 0.3) * 3, 0.4, 1))[..., None]
    a = a * (1 + (col_hp[..., None] / 255) * 2.2 * w) * (1 - 0.4 * cavity[..., None] * w)
    a = a + (edge[..., None] * 26 + scr[..., None] * 30) * w
    n = rgba[..., :2].astype(np.float32) / 127.5 - 1
    n = n + nrm[..., :2] * 0.8
    n /= np.maximum(1, np.linalg.norm(n, axis=2, keepdims=True))
    rough = rgba[..., 2].astype(np.float32) / 255 + rgh_hp * 0.8 - scr * 0.3 - edge * 0.25 + cavity * 0.2
    rgba[..., 0] = np.clip((n[..., 0] + 1) * 127.5, 0, 255)
    rgba[..., 1] = np.clip((n[..., 1] + 1) * 127.5, 0, 255)
    rgba[..., 2] = np.clip(rough * 255, 20, 255)
    return np.clip(a, 0, 255).astype(np.uint8), rgba


def main(src, out, prefix='', detail=''):
    os.makedirs(out, exist_ok=True)
    layers = load_detail(detail)
    for name in sorted(os.listdir(src)):
        base, ext = os.path.splitext(name)
        # PNG walls have see-through parts, which JPEG maps would lose.
        if (ext.lower() != '.jpg' or not base.startswith(prefix)
                or base.endswith('_bump') or base.endswith('_albedo')):
            continue
        rgb = np.asarray(Image.open(os.path.join(src, name)).convert('RGB'))
        col, mat = with_detail(rgb, layers, seed=sum(map(ord, base)))
        Image.fromarray(mat[..., :3], 'RGB').save(os.path.join(out, base + '_bump.jpg'), quality=82)
        Image.fromarray(col).save(os.path.join(out, base + '_albedo.jpg'), quality=85)

if __name__ == '__main__':
    main(*sys.argv[1:5])
