R"(

uniform float depth;
varying vec3 viewXY;
varying vec3 viewDir;
varying vec4 vertexColor;
varying float classicDepth;
varying vec3 place; // on the map, for what is part of it
varying vec3 eyeAcross; // the surface as the eye sees it: across, up and out of it
varying vec3 eyeUpward;
varying vec3 eyeOut;
varying float level_; // 1 for a floor, -1 for a ceiling, 0 for a wall
varying vec4 traced; // where its light is in the picture of TracedLight.cpp, and how bright its own usually is
void main(void) {
	gl_Position  = gl_ModelViewProjectionMatrix * gl_Vertex;
	gl_Position.z = gl_Position.z + depth*gl_Position.z/65536.0;
	classicDepth = gl_Position.z / 8192.0;
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * gl_Vertex;
#endif
	gl_TexCoord[0] = gl_TextureMatrix[0] * gl_MultiTexCoord0;
	/* SETUP TBN MATRIX in normal matrix coords, gl_MultiTexCoord1 = tangent vector */
	vec3 n = normalize(gl_NormalMatrix * gl_Normal);
	vec3 t = normalize(gl_NormalMatrix * gl_MultiTexCoord1.xyz);
	vec3 b = normalize(cross(n, t) * gl_MultiTexCoord1.w);
	eyeAcross = t;
	eyeUpward = b;
	eyeOut = n;
	level_ = gl_Normal.z;
	/* (column wise) */
	mat3 tbnMatrix = mat3(t.x, b.x, n.x, t.y, b.y, n.y, t.z, b.z, n.z);

	/* SETUP VIEW DIRECTION in unprojected local coords */
	viewDir = tbnMatrix * (gl_ModelViewMatrix * gl_Vertex).xyz;
	viewXY = -(gl_TextureMatrix[0] * vec4(viewDir.xyz, 1.0)).xyz;
	viewDir = -viewDir;
	vertexColor = gl_Color;
	place = gl_Vertex.xyz;
	traced = gl_MultiTexCoord2;
}

)"
