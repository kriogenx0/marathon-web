/*
	GL_CAPTURE.CPP

	Copyright (C) 2026 and the "Aleph One" developers.

	This program is free software; you can redistribute it and/or modify
	it under the terms of the GNU General Public License as published by
	the Free Software Foundation; either version 3 of the License, or
	(at your option) any later version.

	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY; without even the implied warranty of
	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
	GNU General Public License for more details.

	This license is contained in the file "COPYING",
	which is included with this source code; it is available online at
	http://www.gnu.org/licenses/gpl.html

	Browser build only: records the 3D view's draws for the three.js
	renderer. See GLCapture.h.

	Each frame is one array of 32-bit words. A draw is a fixed header (the
	layout is mirrored in web/marathon3d.js, keep the two in step) followed
	either by its triangles, written out vertex by vertex, or, for models
	whose data lives in buffer objects, by a description of those buffers;
	their contents were handed over once, when the engine filled them.
*/

#include "cseries.h"

#if defined(__EMSCRIPTEN__) && defined(HAVE_OPENGL)

#define GL_CAPTURE_IMPLEMENTATION
#include "GLCapture.h"
#include "OGL_Shader.h"
#include "ShotLights.h"

#include <emscripten.h>
#include <cstring>
#include <map>
#include <string>
#include <vector>

extern "C" void gl4es_glGetClipPlanef(GLenum plane, GLfloat *equation);

namespace {

enum { kCmdDraw = 1, kCmdClear = 2, kCmdWorld = 3 };
enum { kKindTriangles = 0, kKindBuffers = 1 };
enum { kHeaderWords = 229, kVertexFloats = 22 };
enum { kArrayVertex, kArrayNormal, kArrayColor, kArrayTex0, kArrayTex1, kArrayTex2, kArrayCount };

struct ArrayState {
	bool enabled = false;
	GLint size = 4;
	GLenum type = GL_FLOAT;
	GLsizei stride = 0;
	const GLvoid *pointer = nullptr;
	GLuint buffer = 0;
};

int enabled_state = -1;
bool active = false;
std::vector<uint32> frame;
ArrayState arrays[kArrayCount];
int client_texture = 0;
GLuint array_buffer = 0;
GLuint element_buffer = 0;
std::map<GLuint, std::vector<uint8>> buffers;
std::map<int, std::string> sent_shaders;
GLfloat current_normal[3] = {0, 0, 1};
GLfloat current_tex1[4] = {0, 0, 0, 1};
bool logic_xor = false;
// Testing aid: also draw with OpenGL, so both renderers show the same frame.
bool also_opengl = false;

void put(uint32 w) { frame.push_back(w); }
void putf(float f) { uint32 w; std::memcpy(&w, &f, 4); frame.push_back(w); }
void putfs(const float *f, int n) { for (int i = 0; i < n; ++i) putf(f[i]); }

float world[35]; // see GLCapture::World
bool world_seen = false;

int sizeof_type(GLenum type) {
	switch (type) {
		case GL_BYTE: case GL_UNSIGNED_BYTE: return 1;
		case GL_SHORT: case GL_UNSIGNED_SHORT: return 2;
		case GL_DOUBLE: return 8;
		default: return 4;
	}
}

const uint8 *array_base(const ArrayState& a) {
	if (!a.buffer)
		return static_cast<const uint8 *>(a.pointer);
	auto it = buffers.find(a.buffer);
	if (it == buffers.end()) return nullptr;
	return it->second.data() + reinterpret_cast<uintptr_t>(a.pointer);
}

// One attribute of one vertex as four floats; colours in bytes are
// normalized, everything else is converted as OpenGL does for float inputs.
void read_attribute(const ArrayState& a, const uint8 *base, int index, float out[4], bool normalize) {
	int elem = sizeof_type(a.type);
	int stride = a.stride ? a.stride : elem * a.size;
	const uint8 *p = base + size_t(index) * stride;
	for (int i = 0; i < a.size && i < 4; ++i) {
		const uint8 *q = p + i * elem;
		float v = 0;
		switch (a.type) {
			case GL_FLOAT: std::memcpy(&v, q, 4); break;
			case GL_DOUBLE: { double d; std::memcpy(&d, q, 8); v = float(d); break; }
			case GL_SHORT: { int16 s; std::memcpy(&s, q, 2); v = normalize ? s / 32767.0f : s; break; }
			case GL_UNSIGNED_SHORT: { uint16 s; std::memcpy(&s, q, 2); v = normalize ? s / 65535.0f : s; break; }
			case GL_BYTE: v = normalize ? int8(*q) / 127.0f : int8(*q); break;
			case GL_UNSIGNED_BYTE: v = normalize ? *q / 255.0f : *q; break;
			case GL_INT: { int32 s; std::memcpy(&s, q, 4); v = float(s); break; }
			case GL_UNSIGNED_INT: { uint32 s; std::memcpy(&s, q, 4); v = float(s); break; }
		}
		out[i] = v;
	}
}

void send_shader(Shader *s) {
	int type = s->type();
	const std::string& key = s->sourceVert();
	auto it = sent_shaders.find(type);
	if (it != sent_shaders.end() && it->second == key + s->sourceFrag())
		return;
	sent_shaders[type] = key + s->sourceFrag();
	EM_ASM({
		const m = Module.marathon3d;
		if (m) m.shader($0, UTF8ToString($1), UTF8ToString($2));
	}, type, s->sourceVert().c_str(), s->sourceFrag().c_str());
}

GLint get_int(GLenum pname) { GLint v = 0; glGetIntegerv(pname, &v); return v; }
// As the engine last set them (see GLCapture_Fogf).
static GLfloat fog_color[4] = {0, 0, 0, 0};
static GLfloat fog_start = 0, fog_end = 1, fog_density = 1;

float get_float(GLenum pname) { GLfloat v = 0; glGetFloatv(pname, &v); return v; }

// The header every draw starts with: the OpenGL state it would have used.
void put_header(int kind, GLenum mode, int count) {
	Shader *s = Shader::current();
	if (s) send_shader(s);

	put(kCmdDraw);
	put(0); // length, filled in by the caller
	put(kind);
	put(s ? s->type() : uint32(-1));

	put(glIsEnabled(GL_BLEND));
	put(get_int(GL_BLEND_SRC));
	put(get_int(GL_BLEND_DST));
	put(glIsEnabled(GL_ALPHA_TEST));
	put(get_int(GL_ALPHA_TEST_FUNC));
	putf(get_float(GL_ALPHA_TEST_REF));
	put(glIsEnabled(GL_DEPTH_TEST));
	put(get_int(GL_DEPTH_WRITEMASK));
	put(get_int(GL_DEPTH_FUNC));
	put(glIsEnabled(GL_CULL_FACE));
	put(get_int(GL_CULL_FACE_MODE));
	put(get_int(GL_FRONT_FACE));

	GLfloat plane[4];
	put(glIsEnabled(GL_CLIP_PLANE0));
	put(glIsEnabled(GL_CLIP_PLANE1));
	gl4es_glGetClipPlanef(GL_CLIP_PLANE0, plane); putfs(plane, 4);
	gl4es_glGetClipPlanef(GL_CLIP_PLANE1, plane); putfs(plane, 4);

	GLint unit = get_int(GL_ACTIVE_TEXTURE);
	glActiveTexture(GL_TEXTURE0);
	put(get_int(GL_TEXTURE_BINDING_2D));
	put(glIsEnabled(GL_TEXTURE_2D));
	glActiveTexture(GL_TEXTURE1);
	put(get_int(GL_TEXTURE_BINDING_2D));
	glActiveTexture(GL_TEXTURE0);
	GLfloat m[16];
	glGetFloatv(GL_TEXTURE_MATRIX, m);
	glActiveTexture(unit);
	put(logic_xor && glIsEnabled(GL_COLOR_LOGIC_OP));

	GLfloat mv[16], p[16];
	glGetFloatv(GL_MODELVIEW_MATRIX, mv);
	glGetFloatv(GL_PROJECTION_MATRIX, p);
	putfs(mv, 16);
	putfs(p, 16);
	putfs(m, 16);

	GLfloat color[4];
	glGetFloatv(GL_CURRENT_COLOR, color);
	putfs(color, 4);
	putfs(current_normal, 3);
	putfs(current_tex1, 4);

	putfs(fog_color, 4);
	putf(fog_start);
	putf(fog_end);
	putf(fog_density);

	static const float zeros[4 * Shader::MOST_WOUNDS] = {0};
	putfs(s ? s->cachedFloats() : zeros, Shader::NUMBER_OF_UNIFORM_LOCATIONS);
	putfs(s ? s->cachedMat4() : zeros, 16);
	putfs(s ? s->cachedVec4(Shader::U_Tint) : zeros, 4);
	putfs(s ? s->cachedVec4(Shader::U_FlashAt) : zeros, 4);
	putfs(s ? s->cachedVec4(Shader::U_FlashColor) : zeros, 4);
	putfs(s ? s->cachedVec4(Shader::U_WoundThin) : zeros, 4);
	putfs(s ? s->cachedVec4(Shader::U_WoundThick) : zeros, 4);
	putfs(s ? s->cachedWounds() : zeros, 4 * Shader::MOST_WOUNDS);
	putfs(s ? s->cachedWalls() : zeros, 8 * Shader::MOST_WALLS);

	put(mode);
	put(count);
	put(arrays[kArrayColor].enabled);
	GLint viewport[4];
	glGetIntegerv(GL_VIEWPORT, viewport);
	for (int i = 0; i < 4; ++i) put(viewport[i]);

	unit = get_int(GL_ACTIVE_TEXTURE);
	glActiveTexture(GL_TEXTURE2);
	put(get_int(GL_TEXTURE_BINDING_2D));
	glActiveTexture(unit);
	putfs(s ? s->cachedAround() : zeros, 24);
}

void finish_record(size_t start) {
	frame[start + 1] = uint32(frame.size() - start);
}

// Triangles out of any polygon mode, as indices into the vertex list.
void triangulate(GLenum mode, const std::vector<uint32>& in, std::vector<uint32>& out) {
	size_t n = in.size();
	switch (mode) {
		case GL_TRIANGLES:
			for (size_t i = 0; i + 2 < n; i += 3) { out.push_back(in[i]); out.push_back(in[i + 1]); out.push_back(in[i + 2]); }
			break;
		case GL_TRIANGLE_STRIP:
			for (size_t i = 0; i + 2 < n; ++i) {
				if (i & 1) { out.push_back(in[i + 1]); out.push_back(in[i]); out.push_back(in[i + 2]); }
				else { out.push_back(in[i]); out.push_back(in[i + 1]); out.push_back(in[i + 2]); }
			}
			break;
		case GL_TRIANGLE_FAN:
		case GL_POLYGON:
			for (size_t i = 1; i + 1 < n; ++i) { out.push_back(in[0]); out.push_back(in[i]); out.push_back(in[i + 1]); }
			break;
		case GL_QUADS:
			for (size_t i = 0; i + 3 < n; i += 4) {
				out.push_back(in[i]); out.push_back(in[i + 1]); out.push_back(in[i + 2]);
				out.push_back(in[i]); out.push_back(in[i + 2]); out.push_back(in[i + 3]);
			}
			break;
		case GL_QUAD_STRIP:
			for (size_t i = 0; i + 3 < n; i += 2) {
				out.push_back(in[i]); out.push_back(in[i + 1]); out.push_back(in[i + 3]);
				out.push_back(in[i]); out.push_back(in[i + 3]); out.push_back(in[i + 2]);
			}
			break;
		default:
			break; // points and lines aren't used by the 3D view
	}
}

void record_triangles(GLenum mode, const std::vector<uint32>& indices) {
	std::vector<uint32> tris;
	triangulate(mode, indices, tris);
	if (tris.empty()) return;

	const uint8 *bases[kArrayCount];
	for (int a = 0; a < kArrayCount; ++a)
		bases[a] = arrays[a].enabled ? array_base(arrays[a]) : nullptr;
	if (!bases[kArrayVertex]) return;

	size_t start = frame.size();
	put_header(kKindTriangles, GL_TRIANGLES, int(tris.size()));
	frame.reserve(frame.size() + tris.size() * kVertexFloats);
	for (uint32 index : tris) {
		float pos[4] = {0, 0, 0, 1};
		read_attribute(arrays[kArrayVertex], bases[kArrayVertex], index, pos, false);
		putfs(pos, 3);
		for (int a : {kArrayTex0, kArrayTex1, kArrayTex2}) {
			float t[4] = {0, 0, 0, 1};
			if (bases[a]) read_attribute(arrays[a], bases[a], index, t, false);
			else if (a == kArrayTex1) std::memcpy(t, current_tex1, sizeof t);
			putfs(t, 4);
		}
		float n[4] = {current_normal[0], current_normal[1], current_normal[2], 0};
		if (bases[kArrayNormal]) read_attribute(arrays[kArrayNormal], bases[kArrayNormal], index, n, arrays[kArrayNormal].type != GL_FLOAT && arrays[kArrayNormal].type != GL_SHORT);
		putfs(n, 3);
		float c[4] = {1, 1, 1, 1};
		if (bases[kArrayColor]) read_attribute(arrays[kArrayColor], bases[kArrayColor], index, c, arrays[kArrayColor].type != GL_FLOAT);
		putfs(c, 4);
	}
	finish_record(start);
}

bool all_in_buffers() {
	for (int a = 0; a < kArrayCount; ++a)
		if (arrays[a].enabled && !arrays[a].buffer) return false;
	return arrays[kArrayVertex].enabled;
}

// Files that don't include GLCapture.h switch vertex arrays on and off too, so
// a frame starts from what OpenGL has, not from what the capture last saw.
void sync_arrays() {
	GLint texture = GL_TEXTURE0;
	glGetIntegerv(GL_CLIENT_ACTIVE_TEXTURE, &texture);
	client_texture = texture - GL_TEXTURE0;
	arrays[kArrayVertex].enabled = glIsEnabled(GL_VERTEX_ARRAY);
	arrays[kArrayNormal].enabled = glIsEnabled(GL_NORMAL_ARRAY);
	arrays[kArrayColor].enabled = glIsEnabled(GL_COLOR_ARRAY);
	for (int unit = 0; unit <= kArrayTex2 - kArrayTex0; ++unit) {
		glClientActiveTextureARB(GL_TEXTURE0 + unit);
		arrays[kArrayTex0 + unit].enabled = glIsEnabled(GL_TEXTURE_COORD_ARRAY);
	}
	glClientActiveTextureARB(texture);
}

} // namespace

bool GLCapture::Enabled() {
	if (enabled_state < 0)
		enabled_state = EM_ASM_INT({ return Module.marathon3d && Module.marathon3d.enabled ? 1 : 0; });
	return enabled_state == 1;
}

bool GLCapture::Active() { return active; }

void GLCapture::BeginFrame(const float void_color[3]) {
	if (!Enabled()) return;
	active = true;
	sync_arrays();
	also_opengl = EM_ASM_INT({ return Module.marathon3d && Module.marathon3d.alsoOpenGL ? 1 : 0; });
	frame.clear();
	put(kCmdClear);
	put(7);
	put(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
	putfs(void_color, 3);
	putf(1);
}

void GLCapture::World(bool plain, bool liquid, int pictures_a_second) {
	if (!active) return;
	glGetFloatv(GL_MODELVIEW_MATRIX, world);
	glGetFloatv(GL_PROJECTION_MATRIX, world + 16);
	world[32] = plain, world[33] = liquid, world[34] = pictures_a_second;
	world_seen = true;
}

// kCmdWorld, length, what World() was told, how many lights, each of them, how many fires, and each of those (ShotLights.h).
static void put_world() {
	const auto& lights = ShotLights::All();
	constexpr int SIZE = sizeof(ShotLights::Light) / sizeof(float);
	put(kCmdWorld);
	const auto& fires = ShotLights::Fires();
	constexpr int FIRE = sizeof(ShotLights::Fire) / sizeof(float);
	put(39 + lights.size() * SIZE + fires.size() * FIRE);
	putfs(world, 35);
	put(lights.size());
	for (const auto& light : lights) putfs(reinterpret_cast<const float*>(&light), SIZE);
	put(fires.size());
	for (const auto& fire : fires) putfs(reinterpret_cast<const float*>(&fire), FIRE);
}

void GLCapture::EndFrame() {
	if (!active) return;
	if (world_seen) put_world();
	world_seen = false;
	active = false;
	EM_ASM({
		const m = Module.marathon3d;
		if (m) m.frame(HEAPU32.subarray($0 >> 2, ($0 >> 2) + $1), GL);
	}, frame.data(), int(frame.size()));
}

void GLCapture_VertexPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer) {
	arrays[kArrayVertex] = {arrays[kArrayVertex].enabled, size, type, stride, pointer, array_buffer};
	glVertexPointer(size, type, stride, pointer);
}

void GLCapture_NormalPointer(GLenum type, GLsizei stride, const GLvoid *pointer) {
	arrays[kArrayNormal] = {arrays[kArrayNormal].enabled, 3, type, stride, pointer, array_buffer};
	glNormalPointer(type, stride, pointer);
}

void GLCapture_ColorPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer) {
	arrays[kArrayColor] = {arrays[kArrayColor].enabled, size, type, stride, pointer, array_buffer};
	glColorPointer(size, type, stride, pointer);
}

void GLCapture_TexCoordPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer) {
	int a = kArrayTex0 + client_texture;
	if (a <= kArrayTex2)
		arrays[a] = {arrays[a].enabled, size, type, stride, pointer, array_buffer};
	glTexCoordPointer(size, type, stride, pointer);
}

static ArrayState *array_for(GLenum array) {
	switch (array) {
		case GL_VERTEX_ARRAY: return &arrays[kArrayVertex];
		case GL_NORMAL_ARRAY: return &arrays[kArrayNormal];
		case GL_COLOR_ARRAY: return &arrays[kArrayColor];
		case GL_TEXTURE_COORD_ARRAY: return client_texture <= 2 ? &arrays[kArrayTex0 + client_texture] : nullptr;
		default: return nullptr;
	}
}

void GLCapture_EnableClientState(GLenum array) {
	if (ArrayState *a = array_for(array)) a->enabled = true;
	glEnableClientState(array);
}

void GLCapture_DisableClientState(GLenum array) {
	if (ArrayState *a = array_for(array)) a->enabled = false;
	glDisableClientState(array);
}

void GLCapture_ClientActiveTexture(GLenum texture) {
	client_texture = texture - GL_TEXTURE0;
	glClientActiveTextureARB(texture);
}

void GLCapture_BindBuffer(GLenum target, GLuint buffer) {
	if (target == GL_ARRAY_BUFFER) array_buffer = buffer;
	else if (target == GL_ELEMENT_ARRAY_BUFFER) element_buffer = buffer;
	glBindBufferARB(target, buffer);
}

void GLCapture_BufferData(GLenum target, GLsizeiptr size, const GLvoid *data, GLenum usage) {
	GLuint id = target == GL_ARRAY_BUFFER ? array_buffer : target == GL_ELEMENT_ARRAY_BUFFER ? element_buffer : 0;
	if (id && GLCapture::Enabled()) {
		auto& copy = buffers[id];
		copy.assign(static_cast<const uint8 *>(data), static_cast<const uint8 *>(data) + (data ? size : 0));
		if (!data) copy.resize(size);
		EM_ASM({
			const m = Module.marathon3d;
			if (m) m.buffer($0, HEAPU8.slice($1, $1 + $2));
		}, id, copy.data(), int(copy.size()));
		// OpenGL would keep two more copies, and only draws from buffers as a testing aid.
		if (!EM_ASM_INT({ return Module.marathon3d && Module.marathon3d.alsoOpenGL ? 1 : 0; })) return;
	}
	glBufferDataARB(target, size, data, usage);
}

void GLCapture_DeleteBuffers(GLsizei n, const GLuint *ids) {
	for (GLsizei i = 0; i < n; ++i) {
		if (buffers.erase(ids[i]))
			EM_ASM({ const m = Module.marathon3d; if (m) m.buffer($0, null); }, ids[i]);
		if (array_buffer == ids[i]) array_buffer = 0;
		if (element_buffer == ids[i]) element_buffer = 0;
	}
	glDeleteBuffersARB(n, ids);
}

void GLCapture_Normal3f(GLfloat x, GLfloat y, GLfloat z) {
	current_normal[0] = x; current_normal[1] = y; current_normal[2] = z;
	glNormal3f(x, y, z);
}

void GLCapture_MultiTexCoord4f(GLenum target, GLfloat s, GLfloat t, GLfloat r, GLfloat q) {
	if (target == GL_TEXTURE1) { current_tex1[0] = s; current_tex1[1] = t; current_tex1[2] = r; current_tex1[3] = q; }
	glMultiTexCoord4fARB(target, s, t, r, q);
}

void GLCapture_DrawArrays(GLenum mode, GLint first, GLsizei count) {
	if (!active) { glDrawArrays(mode, first, count); return; }
	std::vector<uint32> indices(count);
	for (GLsizei i = 0; i < count; ++i) indices[i] = first + i;
	record_triangles(mode, indices);
	if (also_opengl) glDrawArrays(mode, first, count);
}

void GLCapture_DrawElements(GLenum mode, GLsizei count, GLenum type, const GLvoid *indices) {
	if (!active) { glDrawElements(mode, count, type, indices); return; }
	if (also_opengl) glDrawElements(mode, count, type, indices);

	if (mode == GL_TRIANGLES && element_buffer && all_in_buffers() && buffers.count(element_buffer)) {
		size_t start = frame.size();
		put_header(kKindBuffers, mode, count);
		for (int a = 0; a < kArrayCount; ++a) {
			put(arrays[a].enabled);
			put(arrays[a].buffer);
			put(arrays[a].size);
			put(arrays[a].type);
			put(arrays[a].stride);
			put(uint32(reinterpret_cast<uintptr_t>(arrays[a].pointer)));
		}
		put(element_buffer);
		put(type);
		put(count);
		put(uint32(reinterpret_cast<uintptr_t>(indices)));
		finish_record(start);
		return;
	}

	const uint8 *base = static_cast<const uint8 *>(indices);
	if (element_buffer) {
		auto it = buffers.find(element_buffer);
		if (it == buffers.end()) return;
		base = it->second.data() + reinterpret_cast<uintptr_t>(indices);
	}
	std::vector<uint32> list(count);
	for (GLsizei i = 0; i < count; ++i) {
		switch (type) {
			case GL_UNSIGNED_BYTE: list[i] = base[i]; break;
			case GL_UNSIGNED_SHORT: { uint16 v; std::memcpy(&v, base + 2 * i, 2); list[i] = v; break; }
			default: { uint32 v; std::memcpy(&v, base + 4 * i, 4); list[i] = v; break; }
		}
	}
	record_triangles(mode, list);
}

void GLCapture_Clear(GLbitfield mask) {
	if (!active || also_opengl) glClear(mask);
	if (!active) return;
	put(kCmdClear);
	put(7);
	put(mask);
	static const float black[4] = {0, 0, 0, 1};
	putfs(black, 4);
}

void GLCapture_LogicOp(GLenum opcode) {
	logic_xor = opcode == GL_XOR;
	glLogicOp(opcode);
}


void GLCapture_Fogf(GLenum pname, GLfloat param) {
	if (pname == GL_FOG_START) fog_start = param;
	else if (pname == GL_FOG_END) fog_end = param;
	else if (pname == GL_FOG_DENSITY) fog_density = param;
	glFogf(pname, param);
}

void GLCapture_Fogfv(GLenum pname, const GLfloat *params) {
	if (pname != GL_FOG_COLOR) return GLCapture_Fogf(pname, params[0]);
	std::memcpy(fog_color, params, sizeof fog_color);
	glFogfv(pname, params);
}

#endif
