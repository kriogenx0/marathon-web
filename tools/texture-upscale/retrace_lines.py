"""Retrace the HUD's green 1-px weapon pictures (Shapes collection 0) as uniform,
anti-aliased vector-style strokes.
usage: retrace_lines.py IN.png OUT.png [SCALE]   (raster)
       retrace_lines.py --svg IN.png OUT.svg       (vector)
Needs scikit-image. Input comes from extract_shapes.py SHAPES OUT 0."""
import collections, sys, numpy as np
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


# ---- vector (SVG) output -------------------------------------------------

def rdp(pts, eps):
    """Ramer-Douglas-Peucker simplification, so paths stay small."""
    if len(pts) < 3: return pts
    a, b = pts[0], pts[-1]
    ab = b - a; n = np.hypot(*ab)
    v = pts - a
    d = (np.abs(ab[0]*v[:, 1] - ab[1]*v[:, 0]) / n) if n else np.hypot(v[:, 0], v[:, 1])
    i = int(np.argmax(d))
    if d[i] <= eps: return np.vstack([a, b])
    return np.vstack([rdp(pts[:i+1], eps)[:-1], rdp(pts[i:], eps)])

def prune(paths, min_len=4):
    """Drop short spurs (a loose end hanging off a junction): skeleton noise
    from doubled or anti-aliased pixel lines."""
    ends = collections.Counter(p for path in paths for p in (path[0], path[-1]))
    keep = []
    for path in paths:
        a, b = ends[path[0]], ends[path[-1]]
        if len(path) < min_len and path[0] != path[-1] and min(a, b) == 1 and max(a, b) >= 2:
            continue
        keep.append(path)
    return keep

def path_data(mask, drop_solids=False):
    """Centreline paths of the mask's lines. With drop_solids, filled areas
    (4x4 pixels or more) and their edges are left out instead of traced."""
    thick = binary_opening(mask, np.ones((4, 4), bool)) if drop_solids else np.zeros_like(mask)
    lines = mask & ~binary_dilation(thick, np.ones((5, 5), bool))
    d = []
    for path in prune(chains(skeletonize(lines))):
        pts = rdp(smooth(path), 0.08)
        d.append('M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in pts))
    return ' '.join(d), thick

def solid_rects(mask):
    res, open_ = [], {}
    for y in range(mask.shape[0] + 1):
        runs = set()
        if y < mask.shape[0]:
            row = np.concatenate([[0], mask[y].astype(int), [0]])
            e = np.flatnonzero(np.diff(row))
            runs = set(zip(e[0::2].tolist(), e[1::2].tolist()))
        for r in list(open_):
            if r not in runs:
                y0 = open_.pop(r); res.append((r[0], y0, r[1] - r[0], y - y0))
        for r in runs:
            open_.setdefault(r, y)
    return res

def svg(src):
    g = np.array(Image.open(src).convert('RGB'))[:, :, 1].astype(int)
    h, w = g.shape
    # No background: only the line art sits over the game view.
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" overflow="visible">']
    # Dim layer: ghost outlines and stippled detail stay as thin dim lines; its
    # solid blocks are the empty ammo slots of the old panel, which the HUD
    # already shows beside the round count, so they are left out.
    # Bright layer: line art only (doubled lines become one centreline).
    for mask, colour, glow in (((g > 30) & (g <= 100), '#00460a', False), (g > 100, '#78ff96', True)):
        d, _ = path_data(mask, drop_solids=not glow)
        blocks = ''
        lines = f'<path d="{d}" fill="none" stroke-width="1.15" stroke-linecap="round" stroke-linejoin="round"/>' if d else ''
        attrs = f' stroke="{colour}" fill="{colour}"'
        if glow:
            parts.append(f'<g{attrs} opacity=".55" style="filter:blur(.9px)">{lines}{blocks}</g>')
        parts.append(f'<g{attrs}>{lines}{blocks}</g>')
    parts.append('</svg>')
    return ''.join(parts)


if __name__ == '__main__':
    if sys.argv[1] == '--svg':  # retrace_lines.py --svg IN.png OUT.svg
        open(sys.argv[3], 'w').write(svg(sys.argv[2]))
    else:
        main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
