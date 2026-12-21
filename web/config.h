/* config.h for the WebAssembly (Emscripten) build. The native build generates
   this file with configure; the browser build has a fixed feature set. */
#ifndef ALEPHONE_WEB_CONFIG_H
#define ALEPHONE_WEB_CONFIG_H

#define PACKAGE "AlephOne"
#define VERSION "web"
#define TARGET_PLATFORM "emscripten wasm32"

#define HAVE_UNISTD_H 1
#define HAVE_PWD_H 1
#define HAVE_SNPRINTF 1
#define HAVE_VSNPRINTF 1
#define HAVE_SYSCONF 1
#define LUA_USE_MKSTEMP 1

#define HAVE_SDL_TTF 1
#define HAVE_SDL_IMAGE 1
#define HAVE_ZLIB 1
#define HAVE_SNDFILE 1
#define HAVE_OPENAL 1
#define HAVE_PNG 1

/* OpenGL renderer, running on WebGL through gl4es (web/build-deps.sh) */
#define HAVE_OPENGL 1

#endif
