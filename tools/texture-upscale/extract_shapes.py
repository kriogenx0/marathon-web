"""Extract 8-bit bitmaps from a Marathon 2/Infinity Shapes file as PNGs.
usage: extract_shapes.py SHAPES OUTDIR COLL[,COLL...]"""
import struct, sys, os
from PIL import Image

def be16(b, o): return struct.unpack_from('>h', b, o)[0]
def be32(b, o): return struct.unpack_from('>i', b, o)[0]

def main(path, out, colls):
    data = open(path, 'rb').read()
    os.makedirs(out, exist_ok=True)
    for ci in colls:
        h = ci * 32
        off, length = be32(data, h + 4), be32(data, h + 8)
        if off == -1: continue
        c = data[off:off + length]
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
                if bpr == -1:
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
