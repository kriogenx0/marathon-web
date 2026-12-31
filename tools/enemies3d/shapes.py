"""Reads creatures' sprites from the game's Shapes file: their colours, and the
pictures to compare the models with."""
import os
import struct

from PIL import Image

SHAPES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                      "data", "Scenarios", "Marathon Infinity", "Shapes.shpA")
MARATHON = os.path.join(os.path.dirname(SHAPES), "..", "Marathon", "Shapes.shps")  # the first game's
# Type of a sequence to the views it is drawn from.
VIEWS = {1: 1, 2: 1, 3: 4, 4: 4, 5: 8, 8: 8, 9: 5, 10: 1, 11: 5}


def resource(path, kind, number):
    """A resource of an old Mac file wrapped in MacBinary: the first game keeps its collections so."""
    with open(path, "rb") as fh:
        data = fh.read()
    fork, size = struct.unpack_from(">II", data, 83)
    fork = data[128 + (fork + 127) // 128 * 128:][:size]
    start, index = struct.unpack_from(">II", fork)
    types = index + struct.unpack_from(">H", fork, index + 24)[0]
    for i in range(struct.unpack_from(">h", fork, types)[0] + 1):
        name, count, at = struct.unpack_from(">4sHH", fork, types + 2 + 8 * i)
        for k in range(count + 1):
            which, _, place = struct.unpack_from(">hhI", fork, types + at + 12 * k)
            if (name, which) == (kind, number):
                place = start + (place & 0xffffff)
                return fork[place + 4:place + 4 + struct.unpack_from(">I", fork, place)[0]]
    raise SystemExit(f"no resource {kind} {number} in {path}")


class Collection:
    def __init__(self, index, path=SHAPES):
        self.first = path == MARATHON
        if self.first:
            self.data = resource(path, b".256", 128 + index)
        else:
            with open(path, "rb") as fh:
                data = fh.read()
            offset, length = struct.unpack_from(">ii", data, index * 32 + 4)
            self.data = data[offset:offset + length]
        colours, cluts, table = self._read("hhi", 6)
        _, high_table, low_count, low_table, _, self.bitmaps, self.unit = self._read("hihihih", 14)
        self.cluts = [[tuple(v >> 8 for v in self._read("HHH", table + (c * colours + i) * 8 + 2))
                       for i in range(colours)] for c in range(cluts)]
        self.frames = []
        for i in range(low_count):
            at = self._read("i", low_table + 4 * i)[0]
            flags, _, bitmap = self._read("Hih", at)
            left, right, top, bottom = self._read("hhhh", at + 16)
            self.frames.append((bitmap, bool(flags & 0x8000), bool(flags & 0x4000), left, right, top, bottom))
        self.high_table = high_table

    def _read(self, form, at):
        return struct.unpack_from(">" + form, self.data, at)

    def sequence(self, index):
        """[view][frame] -> index into frames."""
        at = self._read("i", self.high_table + 4 * index)[0]
        kind, count = self._read("hh", at + 38)
        views = VIEWS.get(kind, 1)
        return [[self._read("h", at + 88 + 2 * (v * count + f))[0] for f in range(count)] for v in range(views)]

    def picture(self, frame, clut=0):
        """An RGBA picture of a frame, with its left and top edge in world units."""
        bitmap, flip_x, flip_y, left, _, top, _ = self.frames[frame]
        at = self._read("i", self.bitmaps + 4 * bitmap)[0]
        w, h, row_bytes, flags = self._read("hhhh", at)
        by_column = bool(flags & 0x8000)
        rows, length = (w, h) if by_column else (h, w)
        p = at + 26 + (rows + 1) * 4
        image = Image.new("RGBA", (w, h))
        pixels = image.load()
        for r in range(rows):
            if self.first and row_bytes == -1:  # runs of pixels, and of nothing
                x = 0
                while run := self._read("h", p)[0]:
                    for value in self.data[p + 2:p + 2 + max(run, 0)]:
                        if value:
                            pixels[(r, x) if by_column else (x, r)] = self.cluts[clut][value] + (255,)
                        x += 1
                    x -= min(run, 0)
                    p += 2 + max(run, 0)
                p += 2
                continue
            first, last = 0, length
            if row_bytes == -1:
                first, last = self._read("hh", p)
                p += 4
            for x in range(first, last):
                value = self.data[p + x - first]
                if value:
                    pixels[(r, x) if by_column else (x, r)] = self.cluts[clut][value] + (255,)
            p += last - first
        if flip_x:
            image = image.transpose(Image.FLIP_LEFT_RIGHT)
        if flip_y:
            image = image.transpose(Image.FLIP_TOP_BOTTOM)
        return image, left, top

    def ramps(self, clut=0):
        """The palette's ramps, each from dark to light. All colour variants
        have the same ramps in other colours."""
        def light(c):
            return .3 * c[0] + .59 * c[1] + .11 * c[2]
        first, out = self.cluts[0], []
        start = 3
        for i in range(4, len(first) + 1):
            if i == len(first) or light(first[i]) > light(first[i - 1]) + 12:
                out.append([self.cluts[clut][k] for k in range(start, i)][::-1])
                start = i
        return out
