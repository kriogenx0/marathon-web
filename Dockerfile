# Marathon Infinity in the browser: builds Aleph One to WebAssembly, packages the
# Marathon Infinity scenario, and serves both as a static site with nginx.
# Used by the GitHub Actions workflow (.github/workflows/web.yml), which pushes
# the image to GHCR for Coolify; the server never builds anything.

# Same Emscripten version the port is developed and tested with.
FROM emscripten/emsdk:4.0.9 AS build
WORKDIR /src
RUN apt-get update && apt-get install -y --no-install-recommends cmake xz-utils curl \
 && rm -rf /var/lib/apt/lists/*

# Dependencies first, so source changes reuse this layer.
COPY web/build-deps.sh web/build-deps.sh
RUN DEPS=/deps DEPS_SRC=/deps-src web/build-deps.sh && rm -rf /deps-src

# Then only what the engine is compiled from, so changes to the page, the
# plugins or the tests reuse this layer too.
COPY web/Makefile web/sources.py web/config.h web/confpaths.h web/gl4es_arb.c web/
COPY Source_Files Source_Files
RUN make -f web/Makefile DEPS=/deps -j"$(nproc)" && rm -rf build-web/obj

COPY . .
RUN test -f "data/Scenarios/Marathon Infinity/Map.sceA" \
      || { echo "Missing the Marathon Infinity data: check out the submodule first" >&2; exit 1; } \
 && web/package-data.sh \
 && mkdir -p /out \
 && cp web/shell.html /out/index.html \
 && cp Resources/Windows/marathon-infinity.ico /out/favicon.ico \
 && cp web/hud-weapons.js web/hub.js web/marathon3d.js web/marathon3d-renderer.js /out/ \
 && cp -R web/vendor /out/vendor \
 && cp -R web/dpg /out/dpg \
 && cp build-web/alephone.js build-web/alephone.wasm build-web/game.data build-web/game.data.js /out/ \
 && gzip -9 -k /out/hud-weapons.js /out/marathon3d-renderer.js /out/vendor/three.module.min.js /out/alephone.js /out/alephone.wasm /out/game.data /out/game.data.js

FROM nginx:1.27-alpine
COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /out/ /usr/share/nginx/html/
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s CMD wget -qO /dev/null http://127.0.0.1/healthz || exit 1
