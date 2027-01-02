R"(

uniform float depth; // 1 puts it as far away as can be; below 0 brings it nearer, as wall.vert does
uniform float poseMix; // from the pose in gl_Vertex to the one in gl_MultiTexCoord1
uniform vec4 flashAt; // where the creature's own shot flashes; w: how far it reaches, 0 for none
uniform vec4 woundThin; // w: how far the model reaches at rest
// Walls that the model would reach into, two vectors for each. The first: which way the
// wall is, from where on the model gives way, and how much. The second: between which
// heights the wall stands, and over how much more it fades. The next has no wall if the
// first gives way by nothing.
uniform vec4 walls[6];
// The traced light around it (TracedLight.cpp) against what its own light source gives, from
// ahead, behind, both sides, above and below; w of the first: whether there is any.
uniform vec4 around[6];
varying vec3 roomLight;
vec3 light_from(vec3 n) {
	if (around[0].w < 0.5) return vec3(1.0);
	vec3 share = n * n;
	return share.x * (n.x > 0.0 ? around[0].rgb : around[1].rgb) + share.y * (n.y > 0.0 ? around[2].rgb : around[3].rgb)
		+ share.z * (n.z > 0.0 ? around[4].rgb : around[5].rgb);
}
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

// Limbs that would reach into a wall are held closer to the body, the more the farther out.
vec3 keptOff(vec3 p) {
	for (int i = 0; i < 3; ++i) {
		vec4 way = walls[2 * i], stands = walls[2 * i + 1];
		if (way.w <= 0.0) break;
		float past = max(dot(p.xy, way.xy) - way.z, 0.0);
		float there = smoothstep(stands.x - stands.z, stands.x, p.z) * (1.0 - smoothstep(stands.y, stands.y + stands.z, p.z));
		p.xy -= way.xy * there * (past - past / (1.0 + way.w * past));
	}
	return p;
}

void main(void) {
	// A part that one of the two poses hides is held at the limit of its numbers.
	// It appears or goes at once instead of flying there.
	vec3 far = max(abs(gl_Vertex.xyz), abs(gl_MultiTexCoord1.xyz));
	float blend = max(far.x, max(far.y, far.z)) > 32766.0 ? step(0.5, poseMix) : poseMix;
	vec4 vertex = vec4(mix(gl_Vertex.xyz, gl_MultiTexCoord1.xyz, blend), 1.0);
	place = vertex.xyz * length(gl_ModelViewMatrix[0].xyz);
	if (max(max(abs(vertex.x), abs(vertex.y)), abs(vertex.z)) < 32766.0) vertex.xyz = keptOff(vertex.xyz);
	gl_Position = gl_ModelViewProjectionMatrix * vertex;
	classicDepth = gl_Position.z / 8192.0;
	if (depth > 0.5) gl_Position.z = gl_Position.w * 0.99999;
	else gl_Position.z += depth * gl_Position.z / 65536.0;
	// What is on a wall is not hidden by the wall's raised parts (RAISED in bump.frag).
	if (depth < -3.5 && abs(gl_Normal.z) < 0.5) {
		vec4 lifted = gl_ModelViewMatrix * vertex;
		lifted.z = min(lifted.z + 76.0, -32.0);
		lifted = gl_ProjectionMatrix * lifted;
		gl_Position.z = min(gl_Position.z, lifted.z / lifted.w * gl_Position.w);
	}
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
	vec3 normal = mix(normalize(gl_Normal), normalize(gl_MultiTexCoord2.xyz), poseMix);
	eyeNormal = gl_NormalMatrix * normal;
	roomLight = light_from(normalize(normal + vec3(0.0, 0.0, 0.0001)));
	eyeUp = gl_NormalMatrix * vec3(0.0, 0.0, 1.0);
}

)"
