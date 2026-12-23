"""Derive a bump map from each wall texture so the engine's bump shader
(Shaders/bump.frag) can light the game's own art with depth.
usage: make_material_maps.py IN_DIR OUT_DIR [NAME_PREFIX]
Writes NAME_bump.png per image, packed for Shaders/bump.frag:
R, G = tangent-space normal x, y (z is rebuilt in the shader),
B = roughness, A = height (parallax),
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
    n = np.dstack([-dx, -dy, np.ones_like(h)])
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


def albedo(rgb, keep=0.45):
    """The painted shading sits in the middle band (bevel highlights and soft
    shadows). Keep the broad colour and the fine detail, damp the band between."""
    a = rgb.astype(np.float32)
    low, mid = blur(rgb, 8), blur(rgb, 1.5)
    return np.clip(low + keep * (mid - low) + (a - mid), 0, 255).astype(np.uint8)


def main(src, out, prefix=''):
    os.makedirs(out, exist_ok=True)
    for name in sorted(os.listdir(src)):
        base, ext = os.path.splitext(name)
        if (ext.lower() not in ('.png', '.jpg') or not base.startswith(prefix)
                or base.endswith('_bump') or base.endswith('_albedo')):
            continue
        rgb = np.asarray(Image.open(os.path.join(src, name)).convert('RGB'))
        Image.fromarray(bump(rgb), 'RGBA').save(os.path.join(out, base + '_bump.png'))
        Image.fromarray(albedo(rgb)).save(os.path.join(out, base + '_albedo.jpg'), quality=90)

if __name__ == '__main__':
    main(*sys.argv[1:4])
