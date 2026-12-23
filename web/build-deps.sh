#!/usr/bin/env bash
# Build the libraries Aleph One needs that Emscripten has no port for, as
# static wasm libraries in $DEPS (default build-web/deps):
#
#   OpenAL Soft 1.23.1  - audio mixer (Aleph One renders it through SDL audio
#                         with the ALC_SOFT_loopback extension)
#   libsndfile 1.2.2    - sound and music decoding, with Ogg Vorbis
#                         (plus FLAC 1.4.3 and Opus 1.5.2, which it requires for that)
#   Boost 1.86          - headers, plus the compiled Boost.Filesystem
#   asio 1.30.2         - headers (network code; no sockets in a browser)
#   gl4es               - desktop OpenGL 2.1 on top of WebGL, so Aleph One's
#                         OpenGL renderer (HD textures, smooth filtering) runs,
#                         plus the parts of its GLU the engine calls
#
# SDL2, SDL2_ttf, SDL2_image, zlib, libpng, ogg and vorbis come from
# Emscripten's own ports. Needs emcc, emcmake, cmake, git, curl, tar.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEPS="${DEPS:-$ROOT/build-web/deps}"
SRC="${DEPS_SRC:-$ROOT/build-web/deps-src}"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 2)}"

OPENAL_TAG=1.23.1
SNDFILE_TAG=1.2.2
FLAC_TAG=1.4.3
OPUS_TAG=v1.5.2
ASIO_TAG=asio-1-30-2
GL4ES_COMMIT=afa2a3466a91b6e84c284e95e7586107c4cbd869
GLU_COMMIT=2fed2bda2b725d2b9e32c435b48d5141cc95827f
BOOST_VERSION=1.86.0

# Everything links into one module built with JS exceptions (see web/Makefile).
COMMON_FLAGS="-O2 -fexceptions"

mkdir -p "$DEPS/include" "$DEPS/lib" "$SRC"

clone() { # repo tag dir
  [ -d "$SRC/$3/.git" ] || git -c advice.detachedHead=false clone -q --depth 1 --branch "$2" "https://github.com/$1.git" "$SRC/$3"
}

echo "== Emscripten ports (SDL2, ogg, vorbis, ...)"
# Compiling a tiny file with every port flag fetches and builds them once.
printf 'int main(){return 0;}\n' > "$SRC/ports.c"
emcc "$SRC/ports.c" -o "$SRC/ports.js" -sUSE_SDL=2 -sUSE_SDL_TTF=2 -sUSE_SDL_IMAGE=2 \
  '-sSDL2_IMAGE_FORMATS=["png","jpg"]' -sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sUSE_OGG=1 -sUSE_VORBIS=1
SYSROOT="$(em-config CACHE)/sysroot"

echo "== OpenAL Soft $OPENAL_TAG"
clone kcat/openal-soft "$OPENAL_TAG" openal-soft
# OpenAL Soft starts an event thread per context. Without pthreads a thread
# can't start, and Aleph One doesn't use AL events, so skip it in the browser.
if ! grep -q __EMSCRIPTEN__ "$SRC/openal-soft/al/event.cpp"; then
  sed -i 's|^\(\s*\)ctx->mEventThread = std::thread{EventThread, ctx};|#ifndef __EMSCRIPTEN__\n&\n#endif|' \
    "$SRC/openal-soft/al/event.cpp"
fi
emcmake cmake -S "$SRC/openal-soft" -B "$SRC/openal-soft/build-wasm" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$DEPS" \
  -DCMAKE_C_FLAGS="$COMMON_FLAGS" -DCMAKE_CXX_FLAGS="$COMMON_FLAGS" \
  -DLIBTYPE=STATIC -DALSOFT_UTILS=OFF -DALSOFT_EXAMPLES=OFF -DALSOFT_TESTS=OFF \
  -DALSOFT_INSTALL_CONFIG=OFF -DALSOFT_INSTALL_HRTF_DATA=OFF -DALSOFT_INSTALL_AMBDEC_PRESETS=OFF \
  -DALSOFT_EMBED_HRTF_DATA=OFF -DALSOFT_NO_CONFIG_UTIL=ON \
  -DALSOFT_BACKEND_SDL2=OFF -DALSOFT_BACKEND_WAVE=OFF -DALSOFT_BACKEND_OSS=OFF \
  -DALSOFT_BACKEND_PULSEAUDIO=OFF -DALSOFT_BACKEND_ALSA=OFF -DALSOFT_BACKEND_JACK=OFF \
  -DALSOFT_BACKEND_PIPEWIRE=OFF -DALSOFT_BACKEND_SNDIO=OFF -DALSOFT_BACKEND_PORTAUDIO=OFF \
  -DALSOFT_BACKEND_OPENSL=OFF -DALSOFT_BACKEND_SOLARIS=OFF \
  -DALSOFT_CPUEXT_SSE=OFF -DALSOFT_CPUEXT_SSE2=OFF -DALSOFT_CPUEXT_SSE3=OFF \
  -DALSOFT_CPUEXT_SSE4_1=OFF -DALSOFT_CPUEXT_NEON=OFF \
  -DHAVE_PTHREAD_SETSCHEDPARAM="" > /dev/null  # no real-time thread priorities in a browser
cmake --build "$SRC/openal-soft/build-wasm" -j "$JOBS"
cmake --install "$SRC/openal-soft/build-wasm" > /dev/null

# libsndfile only enables Ogg Vorbis when FLAC and Opus are present as well.
echo "== FLAC $FLAC_TAG"
clone xiph/flac "$FLAC_TAG" flac
emcmake cmake -S "$SRC/flac" -B "$SRC/flac/build-wasm" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_PREFIX_PATH="$DEPS" \
  -DCMAKE_C_FLAGS="$COMMON_FLAGS" -DBUILD_SHARED_LIBS=OFF -DBUILD_CXXLIBS=OFF \
  -DBUILD_PROGRAMS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF -DBUILD_DOCS=OFF \
  -DINSTALL_MANPAGES=OFF -DWITH_OGG=ON -DWITH_STACK_PROTECTOR=OFF -DWITH_FORTIFY_SOURCE=OFF \
  -DOGG_INCLUDE_DIR="$SYSROOT/include" -DOGG_LIBRARY="$SYSROOT/lib/wasm32-emscripten/libogg.a" \
  -DOgg_INCLUDE_DIR="$SYSROOT/include" -DOgg_LIBRARY="$SYSROOT/lib/wasm32-emscripten/libogg.a" > /dev/null
cmake --build "$SRC/flac/build-wasm" -j "$JOBS"
cmake --install "$SRC/flac/build-wasm" > /dev/null

echo "== Opus $OPUS_TAG"
clone xiph/opus "$OPUS_TAG" opus
emcmake cmake -S "$SRC/opus" -B "$SRC/opus/build-wasm" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$DEPS" \
  -DCMAKE_C_FLAGS="$COMMON_FLAGS" -DBUILD_SHARED_LIBS=OFF -DOPUS_BUILD_PROGRAMS=OFF \
  -DOPUS_BUILD_TESTING=OFF -DOPUS_STACK_PROTECTOR=OFF -DOPUS_FORTIFY_SOURCE=OFF > /dev/null
cmake --build "$SRC/opus/build-wasm" -j "$JOBS"
cmake --install "$SRC/opus/build-wasm" > /dev/null

echo "== libsndfile $SNDFILE_TAG (with Ogg Vorbis)"
clone libsndfile/libsndfile "$SNDFILE_TAG" libsndfile
# Emscripten's toolchain only searches its sysroot, so add $DEPS to the find root.
# The vorbis port is one library holding codec, encoder and file APIs.
VORBIS="$SYSROOT/lib/wasm32-emscripten/libvorbis.a"
emcmake cmake -S "$SRC/libsndfile" -B "$SRC/libsndfile/build-wasm" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$DEPS" \
  -DCMAKE_C_FLAGS="$COMMON_FLAGS" \
  -DCMAKE_FIND_ROOT_PATH="$DEPS;$SYSROOT" -DCMAKE_PREFIX_PATH="$DEPS" \
  -DBUILD_SHARED_LIBS=OFF -DBUILD_PROGRAMS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF \
  -DENABLE_CPACK=OFF -DENABLE_PACKAGE_CONFIG=OFF -DENABLE_MPEG=OFF -DENABLE_EXTERNAL_LIBS=ON \
  -DVorbis_Vorbis_INCLUDE_DIR="$SYSROOT/include" -DVorbis_Vorbis_LIBRARY="$VORBIS" \
  -DVorbis_Enc_INCLUDE_DIR="$SYSROOT/include" -DVorbis_Enc_LIBRARY="$VORBIS" \
  -DVorbis_File_INCLUDE_DIR="$SYSROOT/include" -DVorbis_File_LIBRARY="$VORBIS" \
  > /dev/null
cmake --build "$SRC/libsndfile/build-wasm" -j "$JOBS"
cmake --install "$SRC/libsndfile/build-wasm" > /dev/null
grep -q "HAVE_EXTERNAL_XIPH_LIBS 1" "$SRC/libsndfile/build-wasm/src/config.h" \
  || { echo "libsndfile was built without Ogg Vorbis support" >&2; exit 1; }

echo "== asio $ASIO_TAG"
clone chriskohlhoff/asio "$ASIO_TAG" asio
cp -R "$SRC/asio/asio/include/asio" "$SRC/asio/asio/include/asio.hpp" "$DEPS/include/"

echo "== Boost $BOOST_VERSION"
BOOST="$SRC/boost-$BOOST_VERSION"
if [ ! -d "$BOOST" ]; then
  curl -fsSL "https://github.com/boostorg/boost/releases/download/boost-$BOOST_VERSION/boost-$BOOST_VERSION-b2-nodocs.tar.xz" \
    | tar -xJ -C "$SRC"
fi
rm -rf "$DEPS/include/boost"
cp -R "$BOOST/boost" "$DEPS/include/boost"
mkdir -p "$SRC/boost-fs"
for f in codecvt_error_category directory exception operations path path_traits portability unique_path utf8_codecvt_facet; do
  em++ -std=c++17 $COMMON_FLAGS -I"$BOOST" -DBOOST_FILESYSTEM_STATIC_LINK=1 \
    -DBOOST_FILESYSTEM_NO_CXX20_ATOMIC_REF -DBOOST_FILESYSTEM_DISABLE_STATX \
    -DBOOST_FILESYSTEM_DISABLE_GETRANDOM -DBOOST_FILESYSTEM_DISABLE_ARC4RANDOM \
    -DBOOST_FILESYSTEM_DISABLE_SENDFILE -DBOOST_FILESYSTEM_DISABLE_COPY_FILE_RANGE \
    -c "$BOOST/libs/filesystem/src/$f.cpp" -o "$SRC/boost-fs/$f.o" &
done
wait
rm -f "$DEPS/lib/libboost_filesystem.a"
emar rcs "$DEPS/lib/libboost_filesystem.a" "$SRC"/boost-fs/*.o

echo "== gl4es ${GL4ES_COMMIT:0:12}"
if [ ! -d "$SRC/gl4es/.git" ]; then
  git init -q "$SRC/gl4es"
  git -C "$SRC/gl4es" fetch -q --depth 1 https://github.com/ptitSeb/gl4es.git "$GL4ES_COMMIT"
  git -C "$SRC/gl4es" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi
# It doesn't test what WebGL can do, and then fakes dFdx, which every WebGL has.
sed -i 's|^            hardext.maxteximage = 4;$|&\n            hardext.derivatives = 1;|' "$SRC/gl4es/src/glx/hardext.c"
grep -q "hardext.derivatives = 1;" "$SRC/gl4es/src/glx/hardext.c"
emcmake cmake -S "$SRC/gl4es" -B "$SRC/gl4es/build-wasm" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS="$COMMON_FLAGS" \
  -DNOX11=ON -DNOEGL=ON -DSTATICLIB=ON -DGL4ES_AS_LIB=ON -DDEFAULT_ES=2 > /dev/null  # WebGL is GLES 2
cmake --build "$SRC/gl4es/build-wasm" -j "$JOBS" --target GL
cp "$(find "$SRC/gl4es" -name libGL.a | head -1)" "$DEPS/lib/libgl4es.a"
rm -rf "$DEPS/include/gl4es"
mkdir -p "$DEPS/include/gl4es"
cp -R "$SRC/gl4es/include/GL" "$SRC/gl4es/include/KHR" "$SRC/gl4es/include/gl4esinit.h" "$DEPS/include/gl4es/"

# Aleph One calls gluPerspective, gluScaleImage and gluBuild2DMipmaps.
echo "== GLU ${GLU_COMMIT:0:12}"
if [ ! -d "$SRC/glu/.git" ]; then
  git init -q "$SRC/glu"
  git -C "$SRC/glu" fetch -q --depth 1 https://github.com/ptitSeb/GLU.git "$GLU_COMMIT"
  git -C "$SRC/glu" -c advice.detachedHead=false checkout -q FETCH_HEAD
fi
mkdir -p "$SRC/glu/build-wasm"
for f in mipmap project; do
  # gl4es's gl.h first, so GLU gets the same renamed (mglu*, gl4es_gl*) names the engine uses.
  emcc $COMMON_FLAGS -w -I"$DEPS/include/gl4es" -I"$SRC/glu/include" -I"$SRC/glu/src/include" -include GL/gl.h \
    -c "$SRC/glu/src/libutil/$f.c" -o "$SRC/glu/build-wasm/$f.o"
done
rm -f "$DEPS/lib/libglu.a"
emar rcs "$DEPS/lib/libglu.a" "$SRC"/glu/build-wasm/*.o

echo "Dependencies installed in $DEPS"
