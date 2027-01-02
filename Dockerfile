# Marathon, Marathon 2 and Marathon Infinity in the browser: builds Aleph One to
# WebAssembly, packages each game's data, and serves them as a static site with
# nginx.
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
COPY web/Makefile web/sources.py web/config.h web/confpaths.h web/gl4es_arb.c web/page.cpp web/page.h web/
COPY Source_Files Source_Files
RUN make -f web/Makefile DEPS=/deps -j"$(nproc)" && rm -rf build-web/obj

COPY . .
RUN for game in marathon marathon2 infinity; do web/package-data.sh "$game" || exit 1; done \
 && mkdir -p /out \
 && cp web/shell.html /out/index.html \
 && cp Resources/Windows/marathon-infinity.ico /out/favicon.ico \
 && cp web/hud-weapons.js web/hub.js web/games.js web/analytics.js web/packages.js web/later.js web/menus.js web/terminal-voice.js web/marathon3d.js web/marathon3d-renderer.js web/marathon3d-finish.js /out/ \
 && cp -R web/vendor /out/vendor \
 && cp -R web/dpg /out/dpg \
 && mkdir -p web/voice && cp -R web/voice /out/voice \
 && cp web/icons/* /out/ \
 && cp -R build-web/packs /out/packs \
 && cp build-web/alephone.js build-web/alephone.wasm build-web/*.data build-web/*.data.js /out/ \
 && gzip -9 -k /out/*.js /out/vendor/*.js /out/alephone.wasm /out/*.data /out/packs/* \
 && ln -s packs /out/models && ln -s later.js /out/models.js && ln -s later.js.gz /out/models.js.gz

FROM nginx:1.27-alpine
COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /out/ /usr/share/nginx/html/
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s CMD wget -qO /dev/null http://127.0.0.1/healthz || exit 1
