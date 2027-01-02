#!/usr/bin/env bash
# Package the engine's own data files plus one game into Emscripten's preload
# format, mounted at /game in the browser. Bungie released the trilogy's data
# for free distribution, and Aleph One ships it as the data/Scenarios
# submodules.
#
#   web/package-data.sh [game] [out dir]
#
#   game       scenario           package (.data and .data.js)
#   infinity   Marathon Infinity  game
#   marathon2  Marathon 2         marathon2
#   marathon   Marathon           marathon
#
# The names are the ones web/shell.html loads. Each package needs its own,
# because the browser caches packages by name.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="${1:-infinity}"
OUT="${2:-$ROOT/build-web}"
STAGE="$OUT/$GAME-stage"
PACKAGE="$GAME"
SKIP=()

case "$GAME" in
  infinity)  SCENARIO="Marathon Infinity"; MAP=Map.sceA; PACKAGE=game ;;
  # The same creatures and weapons as Infinity, with other walls and skies.
  marathon2) SCENARIO="Marathon 2"; MAP=Map.sceA; SKIP=("HD Textures") ;;
  # Its art is all its own, so nothing made from Infinity's fits.
  marathon)  SCENARIO="Marathon"; MAP=Map.scen; SKIP=("HD Textures" "3D Weapons" "3D Enemies") ;;
  *) echo "No game '$GAME': use infinity, marathon2 or marathon" >&2; exit 1 ;;
esac
SCENARIO_DIR="$ROOT/data/Scenarios/$SCENARIO"

if [ ! -f "$SCENARIO_DIR/$MAP" ]; then
  echo "No game data at '$SCENARIO_DIR'. Run: git submodule update --init 'data/Scenarios/$SCENARIO'" >&2
  exit 1
fi

rm -rf "$STAGE"
mkdir -p "$STAGE"

# Engine data (fonts, default theme, MML) as a native install puts it in pkgdatadir.
for f in "$ROOT"/data/*; do
  case "$(basename "$f")" in
    Scenarios|icons|Makefile.am|README|powered-by-alephone.svg) ;;
    *) cp -R "$f" "$STAGE/" ;;
  esac
done

# The terminals' typeface (JetBrains Mono, SIL Open Font License; see
# web/fonts/OFL.txt), which the engine loads from Fonts/ in the browser.
mkdir -p "$STAGE/Fonts"
cp "$ROOT"/web/fonts/* "$STAGE/Fonts/"

# Scenario files on top, without the submodule's git metadata.
tar -C "$SCENARIO_DIR" --exclude=.git --exclude=.github -cf - . | tar -C "$STAGE" -xf -

# Browser-only plugins go in the Plugins folder the engine scans in each data
# directory: web/plugins, except those made from another game's art, and the
# game's own from web/plugins-<game>.
mkdir -p "$STAGE/Plugins"
for plugin in "$ROOT"/web/plugins/*; do
  for skipped in ${SKIP[@]+"${SKIP[@]}"}; do
    [ "$(basename "$plugin")" = "$skipped" ] && continue 2
  done
  cp -R "$plugin" "$STAGE/Plugins/"
done
if [ -d "$ROOT/web/plugins-$GAME" ]; then
  cp -R "$ROOT/web/plugins-$GAME"/* "$STAGE/Plugins/"
fi

# The light in each level (tools/light).
if [ -d "$ROOT/web/light/$GAME" ]; then
  mkdir -p "$STAGE/Light"
  cp "$ROOT/web/light/$GAME"/* "$STAGE/Light/"
fi

# What the first level doesn't need is fetched while the game can already be played.
python3 "$ROOT/web/pack-later.py" "$GAME" "$STAGE" "$OUT/packs"

# Emscripten's file packager: on PATH in emsdk, or next to emcc.
if command -v file_packager >/dev/null 2>&1; then
  PACKAGER=(file_packager)
else
  EMDIR="$(dirname "$(readlink -f "$(command -v emcc)")")"
  PY="$EMDIR/tools/file_packager.py"
  [ -f "$PY" ] || { echo "Can't find Emscripten's file_packager next to emcc" >&2; exit 1; }
  PACKAGER=(python3 "$PY")
fi

(cd "$OUT" && "${PACKAGER[@]}" "$PACKAGE.data" --preload "$GAME-stage@/game" --js-output="$PACKAGE.data.js" --no-node 2>&1 | grep -v "Remember to build the main file" || true)

# Which package this is, for web/packages.js, which downloads and keeps it.
SIZE="$(wc -c < "$OUT/$PACKAGE.data" | tr -d ' ')"
HASH="$(python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:16])' "$OUT/$PACKAGE.data")"
echo "window.marathonPackage = { size: $SIZE, hash: '$HASH' };" | cat - "$OUT/$PACKAGE.data.js" > "$OUT/$PACKAGE.data.js.new"
mv "$OUT/$PACKAGE.data.js.new" "$OUT/$PACKAGE.data.js"

echo "Packaged $(du -sh "$OUT/$PACKAGE.data" | cut -f1) into $OUT/$PACKAGE.data"
