"""Retrace the HUD's green 1-px weapon pictures (Shapes collection 0) as uniform,
anti-aliased vector-style strokes. usage: retrace_lines.py IN.png OUT.png [SCALE]
Needs scikit-image. Input comes from extract_shapes.py SHAPES OUT 0."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter
from skimage.morphology import skeletonize, opening as binary_opening, dilation as binary_dilation

SS = 4  # supersampling for anti-aliasing
N8 = [(-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)]

def chains(sk):
    h, w = sk.shape
    pts = set(zip(*np.nonzero(sk)))
    nb = lambda p: [(p[0]+dy, p[1]+dx) for dy, dx in N8 if (p[0]+dy, p[1]+dx) in pts]
    deg = {p: len(nb(p)) for p in pts}
    used = set()
    out = []
    def walk(a, b):
        path = [a, b]; used.add(frozenset((a, b)))
        while deg[path[-1]] == 2:
            nxt = [q for q in nb(path[-1]) if frozenset((path[-1], q)) not in used]
            if not nxt: break
            used.add(frozenset((path[-1], nxt[0]))); path.append(nxt[0])
        return path
    for p in sorted(pts, key=lambda p: deg[p] == 2):  # start at ends/junctions first
        for q in nb(p):
            if frozenset((p, q)) not in used:
                out.append(walk(p, q))
    return out

def smooth(path, it=3):
    pts = np.array([(x + .5, y + .5) for y, x in path], float)
    closed = len(path) > 3 and path[0] == path[-1]
    if len(pts) >= 7:  # moving average irons out pixel stair-steps; corners stay close
        k = np.ones(5)/5
        if closed:
            ext = np.vstack([pts[-3:-1], pts, pts[1:3]])
            pts = np.column_stack([np.convolve(ext[:, i], k, 'valid') for i in range(2)])
        else:
            inner = np.column_stack([np.convolve(pts[:, i], k, 'valid') for i in range(2)])
            pts = np.vstack([pts[:2], inner, pts[-2:]])
    for _ in range(it):  # Chaikin corner cutting
        if len(pts) < 3: break
        q = 0.75*pts[:-1] + 0.25*pts[1:]; r = 0.25*pts[:-1] + 0.75*pts[1:]
        mid = np.empty((2*len(q), 2)); mid[0::2] = q; mid[1::2] = r
        pts = mid if closed else np.vstack([pts[:1], mid, pts[-1:]])
    return pts

def solids(mask, k):
    # thick filled areas (ammo blocks) stay filled shapes with clean edges
    im = Image.fromarray(mask.astype(np.uint8)*255).resize((mask.shape[1]*k, mask.shape[0]*k), Image.NEAREST)
    return im.filter(ImageFilter.GaussianBlur(k*0.3)).point(lambda v: 255 if v > 127 else 0)

def strokes(mask, k, width):
    thick = binary_opening(mask, np.ones((7, 7), bool))
    mask = mask & ~binary_dilation(thick, np.ones((3, 3), bool))
    sk = skeletonize(mask)
    im = Image.new('L', (mask.shape[1]*k, mask.shape[0]*k), 0)
    d = ImageDraw.Draw(im)
    r = width/2
    for path in chains(sk):
        pts = smooth(path) * k
        d.line([tuple(p) for p in pts], fill=255, width=max(1, round(width)), joint='curve')
        for x, y in (pts[0], pts[-1]):
            d.ellipse((x-r, y-r, x+r, y+r), fill=255)
    if thick.any():
        im = Image.fromarray(np.maximum(np.array(im), np.array(solids(thick, k))))
    return im

def main(src, dst, scale=4):
    rgb = np.array(Image.open(src).convert('RGB'))
    g = rgb[:, :, 1].astype(int)
    h, w = g.shape
    k = scale*SS
    out = (w*scale, h*scale)
    bright = strokes(g > 100, k, 1.15*k).resize(out, Image.LANCZOS)
    dim = strokes((g > 30) & (g <= 100), k, 1.15*k).resize(out, Image.LANCZOS)
    base = np.zeros((out[1], out[0], 3), np.float32); base[:, :, 1] = 20
    a = np.array(dim, np.float32)[:, :, None]/255
    base = base*(1-a) + np.array([0, 70, 10])*a
    glow = np.array(bright.filter(ImageFilter.GaussianBlur(scale*1.2)), np.float32)[:, :, None]/255
    base += np.array([0, 120, 40])*glow*0.7
    a = np.array(bright, np.float32)[:, :, None]/255
    base = base*(1-a) + np.array([120, 255, 150])*a
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).save(dst)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
