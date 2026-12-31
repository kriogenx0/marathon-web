R"(

uniform float depth; // 1 puts it as far away as can be; below 0 brings it nearer, as wall.vert does
uniform float poseMix; // from the pose in gl_Vertex to the one in gl_MultiTexCoord1
uniform vec4 flashAt; // where the creature's own shot flashes; w: how far it reaches, 0 for none
uniform vec4 woundThin; // w: how far the model reaches at rest
varying vec3 eyePos;
varying vec3 place;
varying vec3 eyeFlash;
varying vec3 eyeNormal;
varying vec3 eyeUp;
varying vec3 rest;
varying float classicDepth;
#ifdef CLEAR
varying vec3 fromMiddle;
#endif
void main(void) {
	// A part that one of the two poses hides is held at the limit of its numbers.
	// It appears or goes at once instead of flying there.
	vec3 far = max(abs(gl_Vertex.xyz), abs(gl_MultiTexCoord1.xyz));
	float blend = max(far.x, max(far.y, far.z)) > 32766.0 ? step(0.5, poseMix) : poseMix;
	vec4 vertex = vec4(mix(gl_Vertex.xyz, gl_MultiTexCoord1.xyz, blend), 1.0);
	gl_Position = gl_ModelViewProjectionMatrix * vertex;
	classicDepth = gl_Position.z / 8192.0;
	if (depth > 0.5) gl_Position.z = gl_Position.w * 0.99999;
	else gl_Position.z += depth * gl_Position.z / 65536.0;
	place = vertex.xyz * length(gl_ModelViewMatrix[0].xyz);
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * vertex;
#endif
	// Where the vertex is on the model at rest: x and y share a number.
	float shared = floor(gl_MultiTexCoord0.z / 4096.0);
	rest = (vec3(shared, gl_MultiTexCoord0.z - 4096.0 * shared, gl_MultiTexCoord0.w) / 2047.5 - 1.0) * woundThin.w;
	gl_TexCoord[0] = vec4(gl_MultiTexCoord0.xy, 0.0, 1.0);
	eyePos = (gl_ModelViewMatrix * vertex).xyz;
#ifdef CLEAR
	fromMiddle = eyePos - gl_ModelViewMatrix[3].xyz;
#endif
	eyeFlash = (gl_ModelViewMatrix * vec4(flashAt.xyz, 1.0)).xyz;
	eyeNormal = gl_NormalMatrix * mix(normalize(gl_Normal), normalize(gl_MultiTexCoord2.xyz), poseMix);
	eyeUp = gl_NormalMatrix * vec3(0.0, 0.0, 1.0);
}

)"
