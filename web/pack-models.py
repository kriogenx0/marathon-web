#!/usr/bin/env python3
"""Take the 3D models out of a game's data package, for the page to fetch while
the game can already be played (web/models.js).

    web/pack-models.py <game> <its files, as they will be in /game> <models dir>

Each .mml in "Plugins/3D Enemies" names one model's files. They go end to end
into <models dir>/<model>-<hash of its contents>.pack, so a browser keeps a pack
until its model changes, and the games share the packs that are the same. The
plugin gets packs.json instead: what is in each pack, in the order to fetch them.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

# The collections of the first level, where most players start: its models come
# first. On any level the engine asks for its own (OGL_AskForModels).
FIRST_LEVEL = {
    "infinity": [4, 6, 7, 9, 16, 25],
    "marathon2": [4, 6, 7, 9, 12, 15, 22],
    "marathon": [1, 4, 6, 7, 9, 12, 16, 23],
}
# Then creatures and people, whose names have no kind in front, and the rest.
KINDS = ["", "shot", "item", "scenery"]


def size_of(jpeg):
    """Height and width of a JPEG picture, from its frame header."""
    at = 2
    while not 0xC0 <= jpeg[at + 1] <= 0xC3:
        at += 2 + int.from_bytes(jpeg[at + 2:at + 4], "big")
    return jpeg[at + 5:at + 9]


def main(game, stage, out):
    plugin = stage / "Plugins" / "3D Enemies"
    if not plugin.is_dir():
        return
    out.mkdir(parents=True, exist_ok=True)
    packs = []
    for mml in plugin.glob("*.mml"):
        text = mml.read_text()
        names = set(re.findall(r'"(models/[^"]+)"', text))
        for name in list(names):
            if name.endswith(".dim3"):
                shapes = re.findall(r'<Packed file="([^"]+)"', (plugin / name).read_text())
                names.update("models/" + shape for shape in shapes)
        files = [(name, (plugin / name).read_bytes()) for name in sorted(names)]
        contents_of = dict(files)
        for skin, surface in set(re.findall(r'normal_image="([^"]+)" glow_image="([^"]+)"', text)):
            # The engine would drop the surface picture without a word.
            if size_of(contents_of[skin]) != size_of(contents_of[surface]):
                sys.exit(f"{mml.name}: {surface} is not as large as {skin}")
        data = b"".join(contents for _, contents in files)
        pack = f"{mml.stem}-{hashlib.sha256(data).hexdigest()[:16]}.pack"
        (out / pack).write_bytes(data)
        packs.append({
            "pack": pack,
            "collections": sorted({int(c) for c in re.findall(r'\bcoll="(\d+)"', text)}),
            "files": [[name, len(contents)] for name, contents in files],
        })
        for name in names:
            (plugin / name).unlink()

    left = [str(f) for f in (plugin / "models").iterdir()]
    if left:
        sys.exit(f"No .mml of {plugin} uses {', '.join(left)}")

    first = set(FIRST_LEVEL[game])

    def order(pack):
        kind = pack["pack"].split("-")[0]
        kind = KINDS.index(kind) if kind in KINDS else 0
        return (first.isdisjoint(pack["collections"]), kind, pack["pack"])

    packs.sort(key=order)
    (plugin / "packs.json").write_text(json.dumps(packs, separators=(",", ":")))
    size = sum(length for pack in packs for _, length in pack["files"])
    print(f"Packed {len(packs)} models, {size / 1e6:.0f} MB, into {out}")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
