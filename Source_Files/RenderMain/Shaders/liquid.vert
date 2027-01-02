R"(

uniform float depth;
varying vec3 worldPos;
varying vec3 worldEye;
varying float facing;
varying vec4 vertexColor;
varying vec3 eyeEast; // the map's axes as the eye sees them
varying vec3 eyeSouth;
varying vec3 eyeUp;
void main(void) {
	gl_Position  = gl_ModelViewProjectionMatrix * gl_Vertex;
	gl_Position.z = gl_Position.z + depth*gl_Position.z/65536.0;
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * gl_Vertex;
#endif
	gl_TexCoord[0] = gl_TextureMatrix[0] * gl_MultiTexCoord0;
	/* in world units, so that the waves stay put while the texture drifts */
	worldPos = gl_Vertex.xyz / 1024.0;
	worldEye = (gl_ModelViewMatrixInverse * vec4(0.0, 0.0, 0.0, 1.0)).xyz / 1024.0;
	facing = gl_Normal.z;
	vertexColor = gl_Color;
	eyeEast = gl_NormalMatrix * vec3(1.0, 0.0, 0.0);
	eyeSouth = gl_NormalMatrix * vec3(0.0, 1.0, 0.0);
	eyeUp = gl_NormalMatrix * vec3(0.0, 0.0, 1.0);
}

)"
