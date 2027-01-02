R"(

// A weapon that glitches is drawn in two passes, see the fragment shader.
uniform float wobble;  // how hard it glitches, 0 to 1
uniform float pulsate; // a number that changes each time the glitch jumps
uniform float pass;    // 0 the bands that stay in place, 1 those that jump sideways
// The traced light around it (TracedLight.cpp) against what its own light source gives, from
// the right, left, above, below, behind and ahead; w of the first: whether there is any.
uniform vec4 around[6];
varying vec3 roomLight;
vec3 light_from(vec3 n) {
	if (around[0].w < 0.5) return vec3(1.0);
	vec3 share = n * n;
	return share.x * (n.x > 0.0 ? around[0].rgb : around[1].rgb) + share.y * (n.y > 0.0 ? around[2].rgb : around[3].rgb)
		+ share.z * (n.z > 0.0 ? around[4].rgb : around[5].rgb);
}
varying vec3 eyePos;
varying vec3 eyeNormal;
varying vec3 grain;
varying vec4 surface;
varying vec4 vertexColor;

float random(float n) {
	return fract(sin(n * 12.9898) * 43758.5453);
}

void main(void) {
	gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
	if (gl_MultiTexCoord0.w > 5.5) gl_Position.z = 0.999 * gl_Position.w; // a glow lies behind the whole gun
	if (wobble > 0.0 && pass > 0.5) {
		float shift = (random(pulsate + 0.6) < 0.5 ? -1.0 : 1.0) * (0.02 + 0.07 * random(pulsate + 0.8));
		gl_Position += gl_ProjectionMatrix[0] * shift * wobble * gl_Position.w;
	}
	eyePos = (gl_ModelViewMatrix * gl_Vertex).xyz;
	eyeNormal = gl_NormalMatrix * gl_Normal;
	roomLight = light_from(normalize(eyeNormal + vec3(0.0, 0.0, 0.0001)));
	// Muzzle flashes have the position within the flash as their normal.
	grain = gl_MultiTexCoord0.w > 4.5 ? gl_Normal : gl_Vertex.xyz;
	surface = gl_MultiTexCoord0; // metal, gloss, glow, material
	vertexColor = gl_Color;      // colour, ambient occlusion
}

)"
