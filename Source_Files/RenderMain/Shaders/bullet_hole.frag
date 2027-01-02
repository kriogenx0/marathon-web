R"(

// What a bullet does to a wall: a dark hole in a chipped hollow, with soot around it.
// It is multiplied with the wall twice over, so that half leaves that as it is, less
// darkens it and more brightens it, whatever its picture and light.

varying vec2 place; // from -1 to 1 across the hole, plus 4 for each step to another of the 64 shapes
varying vec3 eyePos;
uniform float fogMode;

float getFogFactor(float distance) {
	if (fogMode == 0.0) return clamp((gl_Fog.end - distance) / (gl_Fog.end - gl_Fog.start), 0.0, 1.0);
	if (fogMode == 1.0) return clamp(exp(-gl_Fog.density * distance), 0.0, 1.0);
	if (fogMode == 2.0) return clamp(exp(-gl_Fog.density * gl_Fog.density * distance * distance), 0.0, 1.0);
	return 1.0;
}

// Soft random values, 0 to 1.
float speck(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec2 x = fract(vec2(i.x, i.x + 1.0) * 0.3183099 + 0.1) * 17.0, y = fract(vec2(i.y, i.y + 1.0) * 0.3183099 + 0.1) * 17.0;
	vec4 a = x.xyxy, b = y.xxyy, corner = fract(a * b * 7.11 * (a + b));
	vec2 side = mix(corner.xz, corner.yw, f.x);
	return mix(side.x, side.y, f.y);
}

void main(void) {
	vec2 shape = floor((place + 2.0) / 4.0), p = place - 4.0 * shape, own = shape * 9.7 + 31.0;
	float far = length(p), pixel = max(fwidth(place.x), fwidth(place.y));
	vec2 way = p / max(far, 0.001);

	// The same way round has the same edge. Small pieces broke out of it here and there.
	float ragged = speck(way * 1.9 + own) - 0.5, fine = speck(p * 6.0 + own.yx) - 0.5;
	float edge = 0.43 + 0.24 * ragged + 0.16 * fine;
	float hole = 0.17 + 0.05 * (speck(way * 1.3 + own.yx) - 0.5) + 0.05 * fine;
	float soft = max(0.05, pixel);
	float hollow = 1.0 - smoothstep(edge - soft, edge + soft, far);
	float deep = 1.0 - smoothstep(hole - soft, hole + soft, far);

	// Light falls from above and the left: on the lower side of the hollow, and on the upper side of its lip.
	float faces = dot(way, vec2(0.45, -0.89));
	float grain = speck(p * 11.0 + own) - 0.5;
	float lip = smoothstep(edge - soft, edge + soft, far) * (1.0 - smoothstep(edge + 0.03, edge + 0.16, far));
	float shade = mix(1.0, 0.88 + 0.7 * faces + 0.5 * grain, hollow) - 0.22 * faces * lip;
	shade *= 1.0 - 0.42 * (1.0 - smoothstep(0.15, 0.95, far + 0.25 * ragged));
	shade = mix(shade, 0.05, deep);

	// Smaller than a few pixels it has no more detail to show, and would flicker.
	shade = mix(shade, 1.0 - 0.45 * (1.0 - smoothstep(0.2, 0.8, far)), smoothstep(0.35, 0.9, pixel));
	shade = mix(1.0, shade, getFogFactor(length(eyePos)) * (1.0 - smoothstep(0.9, 1.0, far)));
#ifdef GAMMA_CORRECTED_BLENDING
	shade *= shade;
#endif
	gl_FragColor = vec4(vec3(0.5 * shade), 0.5);
}

)"
