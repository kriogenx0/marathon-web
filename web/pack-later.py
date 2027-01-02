#!/usr/bin/env python3
"""Take what the first level doesn't need out of a game's data package, for the
page to fetch while the game can already be played (web/later.js).

    web/pack-later.py <game> <its files, as they will be in /game> <packs dir>

Each pack is a few files end to end, in <packs dir>/<name>-<hash of its
contents>.pack, so a browser keeps a pack until what is in it changes, and the
games share the packs that are the same. The game's files get later.json
instead, which lists the packs in the order to fetch them:

    pack      its file name
    kind      model, art (pictures of walls, skies and sprites), light (of a
              level, traced by tools/light), gun, music,
              terminal (pictures in terminals), sound,
              level or picture (of chapters, and terminals' originals)
    size      in bytes
    files     [path in /game, length], in the order they are in the pack
    pieces    instead of files: [place, length] in the file `into`, which the
              package has with zeroes there
    sound     where the engine looks for that sound
    level     the level's number in the map file
    resource  a picture or sound in the map file: its type and number
    hold      fetched only when the engine asks for it

web/first-level.json says what each first level needs (the package keeps that).
web/test/first-level.mjs writes it; FIRST_LEVEL=none leaves it out.
"""
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOUND_HEADER, SOUND_DEFINITION = 260, 64
# Sample data follows a header of this many bytes, by its encoding.
SAMPLE_HEADERS = {0x00: 22, 0xFF: 64}


def size_of(jpeg):
    """Height and width of a JPEG picture, from its frame header."""
    at = 2
    while not 0xC0 <= jpeg[at + 1] <= 0xC3:
        at += 2 + int.from_bytes(jpeg[at + 2:at + 4], "big")
    return jpeg[at + 5:at + 9]


class Packer:
    def __init__(self, stage, out, first):
        self.stage, self.out, self.first = stage, out, first
        self.packs = []
        out.mkdir(parents=True, exist_ok=True)

    def add(self, name, kind, data, **more):
        name = re.sub(r"[^\w.-]+", "-", name)
        pack = f"{name}-{hashlib.sha256(data).hexdigest()[:16]}.pack"
        (self.out / pack).write_bytes(data)
        self.packs.append({"pack": pack, "kind": kind, "size": len(data), **more})

    def files(self, name, kind, paths, **more):
        """Moves files into a pack."""
        paths = sorted(paths)
        contents = [path.read_bytes() for path in paths]
        self.add(name, kind, b"".join(contents),
                 files=[[str(path.relative_to(self.stage)), len(data)] for path, data in zip(paths, contents)], **more)
        for path in paths:
            path.unlink()

    def models(self):
        """Each .mml in "3D Enemies" names one model's files."""
        plugin = self.stage / "Plugins" / "3D Enemies"
        if not plugin.is_dir():
            return
        for mml in sorted(plugin.glob("*.mml")):
            text = mml.read_text()
            names = set(re.findall(r'"(models/[^"]+)"', text))
            for name in list(names):
                if name.endswith(".dim3"):
                    shapes = re.findall(r'<Packed file="([^"]+)"', (plugin / name).read_text())
                    names.update("models/" + shape for shape in shapes)
            for skin, surface in set(re.findall(r'normal_image="([^"]+)" glow_image="([^"]+)"', text)):
                # The engine would drop the surface picture without a word.
                if size_of((plugin / skin).read_bytes()) != size_of((plugin / surface).read_bytes()):
                    sys.exit(f"{mml.name}: {surface} is not as large as {skin}")
            collections = {int(c) for c in re.findall(r'\bcoll="(\d+)"', text)}
            self.files(mml.stem, "model", [plugin / name for name in names],
                       first=not collections.isdisjoint(self.first["collections"]))
        left = [str(f) for f in (plugin / "models").iterdir()]
        if left:
            sys.exit(f"No .mml of {plugin} uses {', '.join(left)}")

    def art(self):
        """The pictures of walls, skies and sprites, a pack for each collection."""
        plugin = self.stage / "Plugins" / "HD Textures"
        by_collection = {}
        for texture in re.findall(r"<texture ([^>]*)/?>", (plugin / "textures.mml").read_text()):
            collection = int(re.search(r'\bcoll="(\d+)"', texture)[1])
            by_collection.setdefault(collection, set()).update(re.findall(r'"(textures/[^"]+)"', texture))
        there = {f"textures/{path.name}" for path in (plugin / "textures").iterdir()}
        # Kept in the repository to make the others from, but never shown.
        for name in there.difference(*by_collection.values()):
            (plugin / name).unlink()
        seen = set()
        for collection, names in sorted(by_collection.items()):
            if names - there:
                print(f"{plugin.name}: no {', '.join(sorted(names - there))}", file=sys.stderr)
                names &= there
            if seen & names:
                sys.exit(f"{plugin}: two collections use {sorted(seen & names)[0]}")
            seen |= names
            if collection not in self.first["collections"]:
                self.files(f"art-{collection:02}", "art", [plugin / name for name in names])

    def one_by_one(self, kind, folder, keep=()):
        folder = self.stage / folder
        for path in sorted(folder.iterdir()) if folder.is_dir() else []:
            if path.name not in keep:
                self.files(path.stem, kind, [path], first=path.name in self.first.get(kind, []))

    def terminals(self):
        folder = self.stage / "Plugins" / "HD Terminal Pictures" / "pictures"
        self.terminal_ids = set()
        for path in sorted(folder.iterdir()) if folder.is_dir() else []:
            self.terminal_ids.add(path.stem)
            self.files(f"terminal-{path.stem}", "terminal", [path])

    def punch(self, name, kind, into, data, pieces, **more):
        """Moves pieces of a file, [place, length], into a pack."""
        pieces = [[at, length] for at, length in pieces if length > 0]
        if not pieces:
            return
        self.add(name, kind, b"".join(data[at:at + length] for at, length in pieces), into=into, pieces=pieces, **more)
        for at, length in pieces:
            data[at:at + length] = bytes(length)

    def sounds(self, name):
        """Each sound's samples; the headers stay, which the engine reads first."""
        path = self.stage / name
        if not path.is_file():
            return  # Marathon 1's are small, and in another format
        data = bytearray(path.read_bytes())
        version, tag, sources, count = struct.unpack_from(">I4shh", data)
        if tag != b"snd2" or count <= 0:
            sys.exit(f"{path} is not a sound file")
        seen = {}
        for source in range(sources):
            for sound in range(count):
                at = SOUND_HEADER + (source * count + sound) * SOUND_DEFINITION
                code, permutations = struct.unpack_from(">h", data, at)[0], struct.unpack_from(">h", data, at + 16)[0]
                group = struct.unpack_from(">i", data, at + 20)[0]
                offsets = struct.unpack_from(">5i", data, at + 32)
                if code == -1 or permutations <= 0:
                    continue
                if group in seen or group in self.first["sounds"]:
                    continue
                seen[group] = True
                pieces = []
                for offset in offsets[:permutations]:
                    start = group + offset
                    encoding = data[start + 20]
                    frames = struct.unpack_from(">i", data, start + 4)[0]
                    if encoding not in SAMPLE_HEADERS:
                        sys.exit(f"{path}: sound {sound} has an unknown header")
                    length = frames
                    if encoding != 0x00:
                        channels, frames = frames, struct.unpack_from(">i", data, start + 22)[0]
                        bits = struct.unpack_from(">h", data, start + 48)[0]
                        length = frames * channels * (2 if bits == 16 else 1)
                    begin = start + SAMPLE_HEADERS[encoding]
                    if length < 0 or begin + length > len(data):
                        sys.exit(f"{path}: sound {sound} is cut short")
                    pieces.append([begin, length])
                # The 8-bit sounds are only for those who turn 16-bit sound off.
                spare = {"hold": True} if source == 0 and sources > 1 and self.has_16_bit(data, count, sound) else {}
                self.punch(f"sound-{source}-{sound:03}", "sound", name, data, pieces, sound=group, **spare)
        path.write_bytes(data)

    @staticmethod
    def has_16_bit(data, count, sound):
        at = SOUND_HEADER + (count + sound) * SOUND_DEFINITION
        return struct.unpack_from(">h", data, at + 16)[0] > 0

    def map(self, name):
        """Each level but the first: everything except the directory, the
        headers of its chunks and its name, which lists of levels read. And the
        pictures and sounds in the map's resource fork."""
        path = self.stage / name
        data = bytearray(path.read_bytes())
        # A MacBinary file has a header of its own before the map's.
        base = 128 if data[0] == 0 and data[1] > 0 else 0
        if struct.unpack_from(">h", data, base)[0] < 2:
            return  # Marathon 1's is small, and of an older kind
        directory, count, extra, entry, record = struct.unpack_from(">ihhhh", data, base + 72)
        if entry != 16:
            sys.exit(f"{path} has chunk headers of {entry} bytes")
        record += extra
        for i in range(count):
            start, length, index = struct.unpack_from(">iih", data, base + directory + i * record)
            start += base
            if index == 0 or length <= 0:
                continue
            pieces, following = [], 0
            while True:
                tag, after, size = struct.unpack_from(">4sii", data, start + following)
                if tag != b"Minf":
                    pieces.append([start + following + 16, size])
                if after <= following:
                    break
                following = after
            self.punch(f"level-{index:02}", "level", name, data, pieces, level=index)
        if base:
            self.resources(name, data)
        path.write_bytes(data)

    def resources(self, name, data):
        length, = struct.unpack_from(">I", data, 83)
        fork = 128 + (length + 127) // 128 * 128
        contents, index = (fork + at for at in struct.unpack_from(">II", data, fork))
        types = index + struct.unpack_from(">H", data, index + 24)[0]
        for i in range(struct.unpack_from(">H", data, types)[0] + 1):
            kind, count, listed = struct.unpack_from(">4sHH", data, types + 2 + 8 * i)
            if kind not in (b"PICT", b"snd "):
                continue
            kind = kind.decode()
            for j in range(count + 1):
                number, _, at = struct.unpack_from(">hHI", data, types + listed + 12 * j)
                number &= 0xFFFF
                if [kind, number] in self.first["resources"]:
                    continue
                at = contents + (at & 0xFFFFFF)
                size, = struct.unpack_from(">I", data, at)
                # Of those that are there sharper too, only if that one can't be had.
                spare = {"hold": True} if kind == "PICT" and str(number) in self.terminal_ids else {}
                self.punch(f"{kind.strip()}-{number}", "picture", name, data, [[at + 4, size]], resource=[kind, number], **spare)

    def finish(self):
        # What the first level can use comes first, then the small things any level can.
        kinds = ["terminal", "gun", "level", "picture", "art", "light", "model", "sound", "music"]
        creatures = ("shot", "item", "scenery")     # models of these come after creatures and people

        def order(pack):
            stem = pack["pack"].split("-")[0]
            return (not pack.pop("first", False), pack.get("hold", False), kinds.index(pack["kind"]),
                    creatures.index(stem) + 1 if pack["kind"] == "model" and stem in creatures else 0, pack["pack"])

        self.packs.sort(key=order)
        (self.stage / "later.json").write_text(json.dumps(self.packs, separators=(",", ":")))
        size = {}
        for pack in self.packs:
            size[pack["kind"]] = size.get(pack["kind"], 0) + pack["size"]
        print(f"Packed for later, into {self.out}: " +
              ", ".join(f"{kind} {bytes_ / 1e6:.1f} MB" for kind, bytes_ in size.items()))


def main(game, stage, out):
    first = json.loads((HERE / "first-level.json").read_text())[game]
    if os.environ.get("FIRST_LEVEL") == "none":
        first = {key: [] for key in first}
    packer = Packer(stage, out, first)
    packer.models()
    packer.art()
    packer.one_by_one("gun", "Plugins/3D Weapons/models", first["guns"])
    packer.one_by_one("light", "Light", ["lamps.txt", "00.jpg"] if os.environ.get("FIRST_LEVEL") != "none" else ["lamps.txt"])
    packer.one_by_one("music", "Music")
    packer.terminals()
    packer.sounds("Sounds.sndA")
    packer.map("Map.scen" if game == "marathon" else "Map.sceA")
    packer.finish()


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
