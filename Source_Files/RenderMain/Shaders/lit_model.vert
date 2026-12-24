R"(

uniform float poseMix; // from the pose in gl_Vertex to the one in gl_MultiTexCoord1
uniform vec4 flashAt; // where the creature's own shot flashes; w: how far it reaches, 0 for none
varying vec3 eyePos;
varying vec3 eyeFlash;
varying vec3 eyeNormal;
varying vec3 eyeUp;
varying float classicDepth;
void main(void) {
	vec4 vertex = vec4(mix(gl_Vertex.xyz, gl_MultiTexCoord1.xyz, poseMix), 1.0);
	gl_Position = gl_ModelViewProjectionMatrix * vertex;
	classicDepth = gl_Position.z / 8192.0;
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * vertex;
#endif
	gl_TexCoord[0] = vec4(gl_MultiTexCoord0.xy, 0.0, 1.0);
	eyePos = (gl_ModelViewMatrix * vertex).xyz;
	eyeFlash = (gl_ModelViewMatrix * vec4(flashAt.xyz, 1.0)).xyz;
	eyeNormal = gl_NormalMatrix * mix(normalize(gl_Normal), normalize(gl_MultiTexCoord2.xyz), poseMix);
	eyeUp = gl_NormalMatrix * vec3(0.0, 0.0, 1.0);
}

)"
