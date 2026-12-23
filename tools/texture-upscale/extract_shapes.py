"""Extract 8-bit bitmaps from a Marathon, Marathon 2 or Infinity Shapes file as PNGs.
usage: extract_shapes.py SHAPES OUTDIR COLL[,COLL...]"""
import struct, sys, os
from PIL import Image

def be16(b, o): return struct.unpack_from('>h', b, o)[0]
def be32(b, o): return struct.unpack_from('>i', b, o)[0]

def m1_collections(data):
    """The collections of a Marathon 1 Shapes file, by number: '.256' resources
    128 and up in the resource fork of a MacBinary file. None if it isn't one."""
    if data[0] != 0 or not 1 <= data[1] <= 63: return None
    data_length, fork_length = be32(data, 83), be32(data, 87)
    fork = data[128 + (data_length + 127) // 128 * 128:][:fork_length]
    if not fork: return None
    contents, table = be32(fork, 0), be32(fork, 4)
    types = table + be16(fork, table + 24)
    found = {}
    for t in range(be16(fork, types) + 1):
        kind = fork[types + 2 + t * 8:][:4]
        count, refs = be16(fork, types + 6 + t * 8) + 1, types + be16(fork, types + 8 + t * 8)
        if kind != b'.256': continue
        for r in range(count):
            at = contents + (be32(fork, refs + r * 12 + 4) & 0xffffff)
            found[be16(fork, refs + r * 12) - 128] = fork[at + 4:at + 4 + be32(fork, at)]
    return found

def collections(path):
    """Every collection in a Shapes file, by number, and whether it's Marathon 1's."""
    data = open(path, 'rb').read()
    m1 = m1_collections(data)
    if m1 is not None: return m1, True
    found = {}
    for ci in range(32):
        # The skies and the weapons in hand have a second version for screens
        # with more than 256 colours, which is the one the engine shows.
        for at in (12, 4):
            off, length = be32(data, ci * 32 + at), be32(data, ci * 32 + at + 4)
            if off > 0:
                found[ci] = data[off:off + length]
                break
    return found, False

def main(path, out, colls):
    found, m1 = collections(path)
    os.makedirs(out, exist_ok=True)
    for ci in colls:
        if ci not in found: continue
        c = found[ci]
        color_count, clut_count = be16(c, 6), be16(c, 8)
        ct_off = be32(c, 10)
        bm_count, bm_tab = be16(c, 26), be32(c, 28)
        cluts = []
        for k in range(clut_count):
            pal = []
            for i in range(color_count):
                p = ct_off + (k * color_count + i) * 8
                _, val, r, g, b = struct.unpack_from('>BBHHH', c, p)
                pal.append((val, r >> 8, g >> 8, b >> 8))
            cluts.append(pal)
        for bi in range(bm_count):
            bo = be32(c, bm_tab + bi * 4)
            w, hgt, bpr, flags, depth = struct.unpack_from('>hhhhh', c, bo)
            col_order = flags & 0x8000
            rows, rowlen = (w, hgt) if col_order else (hgt, w)
            p = bo + 26 + (rows + 1) * 4
            pix = [[None] * rowlen for _ in range(rows)]
            for r in range(rows):
                if bpr == -1 and m1:
                    # Runs: n > 0 is n pixels, n < 0 skips -n, 0 ends the row.
                    x = 0
                    while True:
                        n = be16(c, p); p += 2
                        if n == 0: break
                        if n > 0:
                            pix[r][x:x + n] = c[p:p + n]; p += n
                        x += abs(n)
                elif bpr == -1:
                    first, last = be16(c, p), be16(c, p + 2); p += 4
                    for x in range(first, last): pix[r][x] = c[p + x - first]
                    p += last - first
                else:
                    for x in range(rowlen): pix[r][x] = c[p + x]
                    p += bpr
            pal = cluts[0]
            # map palette index -> RGBA; index 0 / missing pixels transparent for RLE sprites
            lut = {v: (r, g, b) for v, r, g, b in pal}
            img = Image.new('RGBA', (w, hgt))
            px = img.load()
            for r in range(rows):
                for x in range(rowlen):
                    v = pix[r][x]
                    X, Y = (r, x) if col_order else (x, r)
                    if v is None or v == 0:  # index 0 is Marathon's transparent colour
                        px[X, Y] = (0, 0, 0, 0)
                    else:
                        rgb = lut.get(v, pal[v][1:] if v < len(pal) else (255, 0, 255))
                        px[X, Y] = (*rgb, 255)
            img.save(f'{out}/c{ci:02d}_b{bi:03d}.png')
        print(f'collection {ci}: {bm_count} bitmaps, {clut_count} cluts x {color_count} colors')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(',')])
