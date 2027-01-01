# WebAssembly build of Aleph One (run from the repository root):
#
#   web/build-deps.sh            # once: OpenAL Soft, libsndfile, Boost.Filesystem, asio -> $(DEPS)
#   make -f web/Makefile -j4     # -> build-web/alephone.{js,wasm}
#
# Needs emcc/em++ on PATH (Emscripten 4.x).
#
# OpenAL Soft is linked by path: -lopenal would select Emscripten's built-in
# JavaScript OpenAL, which lacks the ALC_SOFT_loopback extension Aleph One mixes with.

DEPS ?= $(CURDIR)/build-web/deps
OUT ?= build-web
OBJ := $(OUT)/obj
OPT ?= -O2

CC := emcc
CXX := em++

# gl4es_arb.c: ARB/EXT GL names forwarded to gl4es; page.cpp: the page's menus
# (see those files).
SRCS := $(shell python3 web/sources.py) web/gl4es_arb.c web/page.cpp
OBJS := $(patsubst %,$(OBJ)/%.o,$(SRCS))

SRC_DIRS := CSeries Files GameWorld Input Lua Misc ModelView Network \
            Network/Metaserver Videos RenderMain RenderOther Sound XML TCPMess
# gl4es's desktop GL headers come before Emscripten's GLES-only <GL/gl.h>.
INCLUDES := -I web -I $(DEPS)/include/gl4es -I Source_Files $(addprefix -I Source_Files/,$(SRC_DIRS)) -I $(DEPS)/include

PORTS := -sUSE_SDL=2 -sUSE_SDL_TTF=2 -sUSE_SDL_IMAGE=2 '-sSDL2_IMAGE_FORMATS=["png","jpg"]' \
         -sUSE_ZLIB=1 -sUSE_LIBPNG=1 -sUSE_OGG=1 -sUSE_VORBIS=1

DEFS := -DHAVE_CONFIG_H -DASIO_DISABLE_THREADS -DBOOST_FILESYSTEM_STATIC_LINK=1
WARN := -Wno-deprecated-declarations -Wno-c++11-narrowing -Wno-register \
        -Wno-unused-command-line-argument -Wno-vla-cxx-extension

# The engine uses C++ exceptions for error handling. JS-based exceptions,
# because Asyncify can't unwind through native wasm exception handling.
EXCEPTIONS := -fexceptions

CFLAGS := $(OPT) $(EXCEPTIONS) $(DEFS) $(INCLUDES) $(PORTS) $(WARN)
CXXFLAGS := $(CFLAGS) -std=c++17

# ASYNCIFY lets the engine's blocking loops (menus, dialogs, the game loop)
# yield to the browser each frame instead of being rewritten around
# emscripten_set_main_loop.
#
# Safari optimizes each function that runs often, and for one of 40 KB or more
# of WebAssembly takes hundreds of megabytes while it does: enough for an iPhone
# to close the page. So nothing large is put inside its only caller, and large
# functions that never yield go without Asyncify's additions.
ASYNCIFY_NOT := draw_renderlist,realize_glenv,ConvertShader,gl4es_*,parse_dim3*,set_theme_defaults*,_ParseAllMML*,parse_mml_*,PluginLoader::ParsePlugin*
LDFLAGS := $(OPT) $(EXCEPTIONS) $(PORTS) \
  -sASYNCIFY=1 -sASYNCIFY_STACK_SIZE=131072 '-sASYNCIFY_REMOVE=$(ASYNCIFY_NOT)' \
  -sBINARYEN_EXTRA_PASSES=--one-caller-inline-max-function-size=200 \
  -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=256MB -sSTACK_SIZE=2MB \
  -sFORCE_FILESYSTEM=1 -sEXIT_RUNTIME=0 -sINVOKE_RUN=0 \
  -sEXPORTED_RUNTIME_METHODS=FS,callMain,UTF8ToString \
  -sENVIRONMENT=web -lidbfs.js \
  $(DEPS)/lib/libopenal.a $(DEPS)/lib/libsndfile.a $(DEPS)/lib/libFLAC.a \
  $(DEPS)/lib/libopus.a $(DEPS)/lib/libboost_filesystem.a \
  $(DEPS)/lib/libglu.a $(DEPS)/lib/libgl4es.a -sFULL_ES2=1 -lGL

$(OUT)/alephone.js: $(OBJS)
	@echo "Linking $@"
	@$(CXX) $(OBJS) $(LDFLAGS) -o $@

$(OBJ)/%.cpp.o: %.cpp web/config.h
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -MMD -MP -c $< -o $@

$(OBJ)/%.c.o: %.c web/config.h
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

.PHONY: clean
clean:
	rm -rf $(OUT)/obj $(OUT)/alephone.js $(OUT)/alephone.wasm

-include $(OBJS:.o=.d)
