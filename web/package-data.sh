#!/usr/bin/env bash
# Package the engine's own data files plus the Marathon Infinity scenario into
# Emscripten's preload format (build-web/game.data + game.data.js), mounted at
# /game in the browser. Bungie released the trilogy's data for free
# distribution, and Aleph One ships it as the data/Scenarios submodules.
#
#   web/package-data.sh [scenario dir] [out dir]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SCENARIO="${1:-$ROOT/data/Scenarios/Marathon Infinity}"
OUT="${2:-$ROOT/build-web}"
STAGE="$OUT/game-stage"

if [ ! -f "$SCENARIO/Map.sceA" ]; then
  echo "No scenario at '$SCENARIO'. Run: git submodule update --init 'data/Scenarios/Marathon Infinity'" >&2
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

# Scenario files on top, without the submodule's git metadata.
tar -C "$SCENARIO" --exclude=.git --exclude=.github -cf - . | tar -C "$STAGE" -xf -

# Browser-only plugins (the full-screen overlay HUD) go in the Plugins folder
# the engine scans in each data directory.
mkdir -p "$STAGE/Plugins"
cp -R "$ROOT"/web/plugins/* "$STAGE/Plugins/"

# Emscripten's file packager: on PATH in emsdk, or next to emcc.
if command -v file_packager >/dev/null 2>&1; then
  PACKAGER=(file_packager)
else
  EMDIR="$(dirname "$(readlink -f "$(command -v emcc)")")"
  PY="$EMDIR/tools/file_packager.py"
  [ -f "$PY" ] || { echo "Can't find Emscripten's file_packager next to emcc" >&2; exit 1; }
  PACKAGER=(python3 "$PY")
fi

(cd "$OUT" && "${PACKAGER[@]}" game.data --preload "game-stage@/game" --js-output=game.data.js --use-preload-cache --no-node 2>&1 | grep -v "Remember to build the main file" || true)

echo "Packaged $(du -sh "$OUT/game.data" | cut -f1) into $OUT/game.data"
