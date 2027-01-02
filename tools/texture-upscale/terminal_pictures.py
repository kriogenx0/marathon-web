"""Remastered terminal pictures for Marathon 2 and Infinity.

Terminal pictures live as PICT resources in the map file's resource fork
(MacBinary). This pulls out the picture each terminal really shows (the
32-bit version where there is one, as the engine picks), upscales it 4x with
Real-ESRGAN and resizes it to exactly 2x, the browser's terminal render scale
(terminal_render_scale in computer_interface.h), and writes a plugin that
swaps them in by map checksum (<map_patch>). The engine reads the JPEGs
directly (picture_to_surface).

  python3 terminal_pictures.py extract MAP OUT          # OUT/<id>.png, originals
  python3 terminal_pictures.py upscale MODEL.pth OUT IN.png...
  python3 terminal_pictures.py plugin MAP UPSCALED_DIR PLUGIN_DIR

A PNG already in the plugin is kept instead of the upscaled picture: the
logos that tools/terminals/logos.py redraws.

Model: realesr-general-x4v3.pth (github.com/xinntao/Real-ESRGAN releases
v0.2.5.0); RealESRGAN_x4plus blurred line drawings and small numbers. Needs
torch, spandrel, pillow, numpy (see README.md).
"""
import os, struct, sys
from PIL import Image


def resource_fork(path):
    d = open(path, 'rb').read()
    data_len, rsrc_len = struct.unpack('>II', d[83:91])
    start = 128 + (data_len + 127) // 128 * 128
    return d[start:start + rsrc_len]


def map_checksum(path):  # the wad header's checksum, after the MacBinary header
    return struct.unpack('>I', open(path, 'rb').read(128 + 72)[128 + 68:])[0]


def picts(path):
    r = resource_fork(path)
    data_off, map_off, _, map_len = struct.unpack('>IIII', r[:16])
    m = r[map_off:map_off + map_len]
    types = struct.unpack('>H', m[24:26])[0]
    out = {}
    for i in range(struct.unpack('>H', m[types:types + 2])[0] + 1):
        kind, count, ref = struct.unpack('>4sHH', m[types + 2 + 8 * i:types + 10 + 8 * i])
        if kind != b'PICT':
            continue
        for j in range(count + 1):
            rid, _, attrs = struct.unpack('>hHI', m[types + ref + 12 * j:types + ref + 12 * j + 8])
            off = data_off + (attrs & 0xffffff)
            out[rid] = r[off + 4:off + 4 + struct.unpack('>I', r[off:off + 4])[0]]
    return out


def shown(ids):
    """Base id -> the id the engine shows: base+20000 (32-bit), else
    base+10000 (16-bit), else base. Without the chapter pictures (1500 to
    1599): they aren't in terminals, and the engine draws them pixel by pixel
    on a 640x480 screen and scrolls what is larger."""
    best = {}
    for i in ids:
        base = i % 10000 if i >= 10000 else i
        if 1500 <= base < 1600:
            continue
        best[base] = max(best.get(base, 0), i)
    return sorted(best.values())


def unpackbits(b, n, word=1):
    out, i = bytearray(), 0
    while len(out) < n and i < len(b):
        c = b[i]; i += 1
        if c < 128:
            out += b[i:i + (c + 1) * word]; i += (c + 1) * word
        elif c > 128:
            out += b[i:i + word] * (257 - c); i += word
    return bytes(out)


def decode(d):
    """A version 2 PICT made of PackBitsRect (8-bit) and DirectBitsRect
    (16- and 32-bit) bands, which is all Bungie's terminal pictures use."""
    top, left, bottom, right = struct.unpack('>hhhh', d[2:10])
    img, p = Image.new('RGB', (right - left, bottom - top)), 10
    while p < len(d):
        p += p % 2
        op = struct.unpack('>H', d[p:p + 2])[0]; p += 2
        if op in (0x00, 0x1e): continue
        if op == 0x11: p += 2; continue
        if op == 0xc00: p += 24; continue
        if op == 0x01: p += struct.unpack('>H', d[p:p + 2])[0]; continue
        if op == 0xa0: p += 2; continue
        if op == 0xa1: p += 4 + struct.unpack('>H', d[p + 2:p + 4])[0]; continue
        if op == 0xff: break
        if op not in (0x98, 0x9a):
            raise ValueError('PICT opcode %04x' % op)
        if op == 0x9a: p += 4
        row_bytes, bt, bl, bb, br = struct.unpack('>Hhhhh', d[p:p + 10]); row_bytes &= 0x3fff
        _, pack, _, _, _, _, depth, comps, _ = struct.unpack('>hhiiihhhh', d[p + 10:p + 34])
        p += 46
        palette = None
        if op == 0x98:
            _, flags, n = struct.unpack('>ihh', d[p:p + 8]); p += 8
            palette = [0] * 768
            for k in range(n + 1):
                v, r, g, b = struct.unpack('>HHHH', d[p:p + 8]); p += 8
                i = k if flags & 0x8000 else v
                palette[3 * i:3 * i + 3] = [r >> 8, g >> 8, b >> 8]
        dst = struct.unpack('>hhhh', d[p + 8:p + 16]); p += 18
        w, h, rows = br - bl, bb - bt, []
        for _ in range(h):
            if row_bytes < 8 or pack == 1:
                rows.append(d[p:p + row_bytes]); p += row_bytes; continue
            if row_bytes > 250: n = struct.unpack('>H', d[p:p + 2])[0]; p += 2
            else: n = d[p]; p += 1
            raw = d[p:p + n]; p += n
            rows.append(unpackbits(raw, 2 * w, 2) if depth == 16 and pack == 3 else unpackbits(raw, row_bytes))
        if depth == 8:
            band = Image.frombytes('P', (w, h), b''.join(r[:w] for r in rows)); band.putpalette(palette)
        elif depth == 16:
            px = bytearray()
            for r in rows:
                for x in range(w):
                    v = r[2 * x] << 8 | r[2 * x + 1]
                    px += bytes(((v >> s & 31) * 255 // 31) for s in (10, 5, 0))
            band = Image.frombytes('RGB', (w, h), bytes(px))
        else:
            px = bytearray()
            for r in rows:
                if pack == 4:  # one plane per component, the last three are RGB
                    px += bytes(v for t in zip(*[r[c * w:(c + 1) * w] for c in range(comps)][-3:]) for v in t)
                else:
                    px += bytes(v for x in range(w) for v in r[4 * x + 1:4 * x + 4])
            band = Image.frombytes('RGB', (w, h), bytes(px))
        img.paste(band.convert('RGB'), (dst[1] - left, dst[0] - top))
    return img


def upscale(model_path, out, files):
    import numpy as np, torch
    from spandrel import ModelLoader
    torch.set_num_threads(os.cpu_count())
    model = ModelLoader().load_from_file(model_path).eval(); s = model.scale
    tile, pad = 192, 12  # tiles keep memory low on the big chapter pictures
    os.makedirs(out, exist_ok=True)
    for f in files:
        dest = os.path.join(out, os.path.basename(f))
        if os.path.exists(dest): continue
        a = np.array(Image.open(f).convert('RGB')); h, w = a.shape[:2]
        padded = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode='edge')
        res = np.zeros((h * s, w * s, 3), np.uint8)
        for y in range(0, h, tile):
            for x in range(0, w, tile):
                th, tw = min(tile, h - y), min(tile, w - x)
                t = torch.from_numpy(np.ascontiguousarray(padded[y:y + th + 2 * pad, x:x + tw + 2 * pad]))
                with torch.no_grad():
                    r = model(t.permute(2, 0, 1)[None].float() / 255)
                r = (r[0].clamp(0, 1).permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)
                res[y * s:(y + th) * s, x * s:(x + tw) * s] = r[pad * s:(pad + th) * s, pad * s:(pad + tw) * s]
        Image.fromarray(res).resize((w * 2, h * 2), Image.LANCZOS).save(dest)
        print(f, '->', (w * 2, h * 2), flush=True)


def plugin(map_path, upscaled, out):
    os.makedirs(os.path.join(out, 'pictures'), exist_ok=True)
    entries = []
    for i in shown(picts(map_path)):
        if os.path.exists(os.path.join(out, 'pictures', '%d.png' % i)):
            entries.append('    <resource type="PICT" id="%d" data="pictures/%d.png"/>' % (i, i))
            continue
        src = os.path.join(upscaled, '%d.png' % i)
        if not os.path.exists(src):
            print('missing', src); continue
        Image.open(src).convert('RGB').save(os.path.join(out, 'pictures', '%d.jpg' % i), quality=88, optimize=True, progressive=True)
        entries.append('    <resource type="PICT" id="%d" data="pictures/%d.jpg"/>' % (i, i))
    open(os.path.join(out, 'Plugin.xml'), 'w').write(
        '<plugin name="HD Terminal Pictures" version="1.0" minimum_version="20150620"\n'
        '        description="Terminal pictures upscaled to twice their size, for the sharper terminals">\n'
        '  <map_patch>\n    <checksum>%d</checksum>\n%s\n  </map_patch>\n</plugin>\n'
        % (map_checksum(map_path), '\n'.join(entries)))
    print(len(entries), 'pictures')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'extract':
        all_picts = picts(sys.argv[2]); os.makedirs(sys.argv[3], exist_ok=True)
        for i in shown(all_picts):
            decode(all_picts[i]).save(os.path.join(sys.argv[3], '%d.png' % i))
    elif cmd == 'upscale':
        upscale(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif cmd == 'plugin':
        plugin(*sys.argv[2:5])
