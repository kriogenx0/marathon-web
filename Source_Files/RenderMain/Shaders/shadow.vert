R"(

uniform float depth;
varying vec3 across;
varying vec3 eyePos;
void main(void) {
	gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
	gl_Position.z += depth * gl_Position.z / 65536.0;
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * gl_Vertex;
#endif
	eyePos = (gl_ModelViewMatrix * gl_Vertex).xyz;
	across = gl_MultiTexCoord0.xyz;
}

)"
