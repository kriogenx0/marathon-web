/* ARB and EXT entry points for gl4es on Emscripten.
 *
 * On Emscripten gl4es's <GL/gl.h> renames every call glFoo to gl4es_glFoo,
 * but gl4es only implements the core names there: the ARB/EXT aliases it
 * provides on other platforms are linker aliases Emscripten doesn't have.
 * Aleph One calls the ARB/EXT names, so forward each one to the core name.
 */
#include <GL/gl.h>
#include <GL/glext.h>

/* gl4es's ARB shader-object functions, which have no core GL name. */
GLvoid gl4es_glAttachObject(GLhandleARB containerObj, GLhandleARB obj);
GLhandleARB gl4es_glCreateProgramObject(GLvoid);
GLhandleARB gl4es_glCreateShaderObject(GLenum shaderType);
GLvoid gl4es_glDeleteObject(GLhandleARB obj);
GLvoid gl4es_glGetObjectParameteriv(GLhandleARB obj, GLenum pname, GLint *params);
GLvoid gl4es_glUseProgramObject(GLhandleARB programObj);

void glActiveTextureARB(GLenum t) { gl4es_glActiveTexture(t); }
void glClientActiveTextureARB(GLenum t) { gl4es_glClientActiveTexture(t); }
void glMultiTexCoord4fARB(GLenum target, GLfloat s, GLfloat t, GLfloat r, GLfloat q) {
  gl4es_glMultiTexCoord4f(target, s, t, r, q);
}
void glCompressedTexImage2DARB(GLenum target, GLint level, GLenum internalformat, GLsizei width,
                               GLsizei height, GLint border, GLsizei imageSize, const GLvoid *data) {
  gl4es_glCompressedTexImage2D(target, level, internalformat, width, height, border, imageSize, data);
}

void glAttachObjectARB(GLhandleARB c, GLhandleARB o) { gl4es_glAttachObject(c, o); }
GLhandleARB glCreateProgramObjectARB(void) { return gl4es_glCreateProgramObject(); }
GLhandleARB glCreateShaderObjectARB(GLenum type) { return gl4es_glCreateShaderObject(type); }
void glDeleteObjectARB(GLhandleARB o) { gl4es_glDeleteObject(o); }
void glGetObjectParameterivARB(GLhandleARB o, GLenum pname, GLint *params) {
  gl4es_glGetObjectParameteriv(o, pname, params);
}
void glUseProgramObjectARB(GLhandleARB p) { gl4es_glUseProgramObject(p); }
void glCompileShaderARB(GLhandleARB s) { gl4es_glCompileShader(s); }
void glLinkProgramARB(GLhandleARB p) { gl4es_glLinkProgram(p); }
void glShaderSourceARB(GLhandleARB s, GLsizei count, const GLcharARB **string, const GLint *length) {
  gl4es_glShaderSource(s, count, (const GLchar *const *)string, length);
}
GLint glGetUniformLocationARB(GLhandleARB p, const GLcharARB *name) {
  return gl4es_glGetUniformLocation(p, name);
}
void glUniform1fARB(GLint location, GLfloat v0) { gl4es_glUniform1f(location, v0); }
void glUniform1iARB(GLint location, GLint v0) { gl4es_glUniform1i(location, v0); }
void glUniformMatrix4fvARB(GLint location, GLsizei count, GLboolean transpose, const GLfloat *value) {
  gl4es_glUniformMatrix4fv(location, count, transpose, value);
}

void glUniform4fvARB(GLint location, GLsizei count, const GLfloat *value) {
  gl4es_glUniform4fv(location, count, value);
}

void glGenBuffersARB(GLsizei n, GLuint *ids) { gl4es_glGenBuffers(n, ids); }
void glDeleteBuffersARB(GLsizei n, const GLuint *ids) { gl4es_glDeleteBuffers(n, ids); }
void glBindBufferARB(GLenum target, GLuint buffer) { gl4es_glBindBuffer(target, buffer); }
void glBufferDataARB(GLenum target, GLsizeiptrARB size, const GLvoid *data, GLenum usage) {
  gl4es_glBufferData(target, size, data, usage);
}

void glBlendColorEXT(GLclampf r, GLclampf g, GLclampf b, GLclampf a) { gl4es_glBlendColor(r, g, b, a); }
void glBlendEquationEXT(GLenum mode) { gl4es_glBlendEquation(mode); }

void glBindFramebufferEXT(GLenum target, GLuint fb) { gl4es_glBindFramebuffer(target, fb); }
void glBindRenderbufferEXT(GLenum target, GLuint rb) { gl4es_glBindRenderbuffer(target, rb); }
void glBlitFramebufferEXT(GLint sx0, GLint sy0, GLint sx1, GLint sy1, GLint dx0, GLint dy0,
                          GLint dx1, GLint dy1, GLbitfield mask, GLenum filter) {
  gl4es_glBlitFramebuffer(sx0, sy0, sx1, sy1, dx0, dy0, dx1, dy1, mask, filter);
}
GLenum glCheckFramebufferStatusEXT(GLenum target) { return gl4es_glCheckFramebufferStatus(target); }
void glDeleteFramebuffersEXT(GLsizei n, const GLuint *fbs) { gl4es_glDeleteFramebuffers(n, fbs); }
void glDeleteRenderbuffersEXT(GLsizei n, const GLuint *rbs) { gl4es_glDeleteRenderbuffers(n, rbs); }
void glFramebufferRenderbufferEXT(GLenum target, GLenum attachment, GLenum rbtarget, GLuint rb) {
  gl4es_glFramebufferRenderbuffer(target, attachment, rbtarget, rb);
}
void glFramebufferTexture2DEXT(GLenum target, GLenum attachment, GLenum textarget, GLuint texture,
                               GLint level) {
  gl4es_glFramebufferTexture2D(target, attachment, textarget, texture, level);
}
void glGenFramebuffersEXT(GLsizei n, GLuint *ids) { gl4es_glGenFramebuffers(n, ids); }
void glGenRenderbuffersEXT(GLsizei n, GLuint *ids) { gl4es_glGenRenderbuffers(n, ids); }
void glRenderbufferStorageEXT(GLenum target, GLenum format, GLsizei w, GLsizei h) {
  gl4es_glRenderbufferStorage(target, format, w, h);
}
