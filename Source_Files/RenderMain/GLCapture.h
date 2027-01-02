#ifndef _GL_CAPTURE_H_
#define _GL_CAPTURE_H_
/*
	GL_CAPTURE.H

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

	Browser build only: hands the 3D view to a three.js renderer.

	The shader renderer's own code decides what to draw, exactly as it does
	for OpenGL. Between OGL_StartMain() and OGL_EndMain(), the files that
	draw the 3D view (walls, floors, sprites, models, weapons in hand and
	screen fades) include this header after OGL_Headers.h. It routes their
	draw calls and vertex-array setup through the capture below, which
	records each draw with the OpenGL state it would have used (matrices,
	shader and uniforms, textures, blending, clip planes) instead of drawing
	it. At the end of the frame the page's three.js renderer (web/marathon3d.js)
	draws the recording with the same shaders. Everything else (HUD, menus,
	terminals, the overhead map) is still drawn by OpenGL, over a transparent
	view area, on the canvas above.
*/

#if defined(__EMSCRIPTEN__) && defined(HAVE_OPENGL)

#include "OGL_Headers.h"

namespace GLCapture {
	// The page chose the three.js renderer (fixed when the game starts).
	bool Enabled();
	// Recording the 3D view right now.
	bool Active();
	// Start recording a frame whose empty parts show this colour.
	void BeginFrame(const float void_color[3]);
	void EndFrame();
	// How the world is seen (as OpenGL has it now), for what web/marathon3d-finish.js does to the
	// whole picture. `plain`: seen through night vision, which it leaves alone. `liquid`: from
	// inside one.
	void World(bool plain, bool liquid, int pictures_a_second);
}

void GLCapture_VertexPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer);
void GLCapture_NormalPointer(GLenum type, GLsizei stride, const GLvoid *pointer);
void GLCapture_ColorPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer);
void GLCapture_TexCoordPointer(GLint size, GLenum type, GLsizei stride, const GLvoid *pointer);
void GLCapture_EnableClientState(GLenum array);
void GLCapture_DisableClientState(GLenum array);
void GLCapture_ClientActiveTexture(GLenum texture);
void GLCapture_BindBuffer(GLenum target, GLuint buffer);
void GLCapture_BufferData(GLenum target, GLsizeiptr size, const GLvoid *data, GLenum usage);
void GLCapture_DeleteBuffers(GLsizei n, const GLuint *buffers);
void GLCapture_Normal3f(GLfloat x, GLfloat y, GLfloat z);
void GLCapture_MultiTexCoord4f(GLenum target, GLfloat s, GLfloat t, GLfloat r, GLfloat q);
void GLCapture_DrawArrays(GLenum mode, GLint first, GLsizei count);
void GLCapture_DrawElements(GLenum mode, GLsizei count, GLenum type, const GLvoid *indices);
void GLCapture_Clear(GLbitfield mask);
void GLCapture_LogicOp(GLenum opcode);
// Fog settings are kept as they are set: gl4es doesn't answer glGet for them.
void GLCapture_Fogf(GLenum pname, GLfloat param);
void GLCapture_Fogfv(GLenum pname, const GLfloat *params);

#ifndef GL_CAPTURE_IMPLEMENTATION
#undef glVertexPointer
#undef glNormalPointer
#undef glColorPointer
#undef glTexCoordPointer
#undef glEnableClientState
#undef glDisableClientState
#undef glClientActiveTextureARB
#undef glBindBufferARB
#undef glBufferDataARB
#undef glDeleteBuffersARB
#undef glNormal3f
#undef glMultiTexCoord4fARB
#undef glDrawArrays
#undef glDrawElements
#undef glClear
#undef glLogicOp
#define glVertexPointer GLCapture_VertexPointer
#define glNormalPointer GLCapture_NormalPointer
#define glColorPointer GLCapture_ColorPointer
#define glTexCoordPointer GLCapture_TexCoordPointer
#define glEnableClientState GLCapture_EnableClientState
#define glDisableClientState GLCapture_DisableClientState
#define glClientActiveTextureARB GLCapture_ClientActiveTexture
#define glBindBufferARB GLCapture_BindBuffer
#define glBufferDataARB GLCapture_BufferData
#define glDeleteBuffersARB GLCapture_DeleteBuffers
#define glNormal3f GLCapture_Normal3f
#define glMultiTexCoord4fARB GLCapture_MultiTexCoord4f
#define glDrawArrays GLCapture_DrawArrays
#define glDrawElements GLCapture_DrawElements
#define glClear GLCapture_Clear
#define glLogicOp GLCapture_LogicOp
#endif

#endif

#endif
