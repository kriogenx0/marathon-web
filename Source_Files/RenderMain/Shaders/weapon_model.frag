R"(

uniform float light;   // of the room, 0 to 1
uniform float fire;    // light from the muzzle flash, 0 to 1
uniform float glow;    // strength of glowing parts and flashes
uniform float yaw;     // of the player, radians, so reflections move
uniform float pitch;
uniform float time;    // seconds
uniform float effect;  // 0 none, 1 one flat colour, 2 static, 3 invisible
uniform float wobble;  // how hard the weapon glitches, 0 to 1
uniform float pulsate; // a number that changes each time the glitch jumps
uniform float pass;    // 0 draws the bands that stay in place, 1 those that jump sideways
uniform vec4 tint;     // flash or effect 1 colour; alpha is the opacity for 2 and 3
varying vec3 roomLight;
varying vec3 eyePos;
varying vec3 eyeNormal;
varying vec3 grain;
varying vec4 surface;
varying vec4 vertexColor;

float hash(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1130, 0.0973));
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

float noise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1.0, 0.0, 0.0)), f.x),
	               mix(hash(i + vec3(0.0, 1.0, 0.0)), hash(i + vec3(1.0, 1.0, 0.0)), f.x), f.y),
	           mix(mix(hash(i + vec3(0.0, 0.0, 1.0)), hash(i + vec3(1.0, 0.0, 1.0)), f.x),
	               mix(hash(i + vec3(0.0, 1.0, 1.0)), hash(i + vec3(1.0, 1.0, 1.0)), f.x), f.y), f.z);
}

// A made-up room for the metal to reflect: dark floor, lit ceiling with lamps.
vec3 room(vec3 d, float blur) {
	float c = cos(pitch), s = sin(pitch);
	d = vec3(d.x, c * d.y - s * d.z, s * d.y + c * d.z);
	float around = atan(d.x, -d.z) + yaw;
	float up = d.y;
	vec3 col = mix(vec3(0.05, 0.05, 0.06), vec3(0.34, 0.36, 0.40), smoothstep(-0.35 - blur, 0.55 + blur, up));
	float lamps = smoothstep(0.62 - blur, 0.80 + 0.6 * blur, cos(around * 3.0) * 0.5 + 0.5);
	lamps *= smoothstep(0.15 - blur, 0.45 + blur, up) * smoothstep(1.05 + blur, 0.80 - blur, up);
	return col + vec3(1.15, 1.10, 1.0) * lamps * (1.0 - 0.55 * blur);
}

// Whether this height on the screen belongs to a band that has jumped: a few
// broad ones and some thin tears.
bool jumped(float up) {
	return hash(vec3(floor(up * 27.0 + 40.0), pulsate, 1.0)) < 0.34 * wobble
	    || hash(vec3(floor(up * 130.0 + 90.0), pulsate, 2.0)) < 0.10 * wobble;
}

// Thin lines of static across the weapon, like a badly tuned television: some
// anywhere, more around one height that moves with each jump. Each runs the
// whole width, brighter and fainter along the way.
float snow(vec2 at) {
	float row = floor(at.y * 300.0 + 400.0);
	float near = 1.0 - smoothstep(0.02, 0.12, abs(at.y + 0.42 - 0.40 * hash(vec3(pulsate, 4.0, 7.0))));
	if (hash(vec3(row, pulsate, 6.0)) > 0.16 + 0.34 * near) return 0.0;
	float streaks = noise(vec3(at.x * 14.0 + 90.0, row * 7.0, pulsate * 3.0));
	float specks = noise(vec3(at.x * 420.0 + 900.0, row * 5.0, pulsate * 5.0));
	return smoothstep(0.15, 0.80, streaks) * (0.45 + 0.55 * specks);
}

void main(void) {
	vec2 seen = eyePos.xy / -eyePos.z;
	if (wobble > 0.0 && jumped(seen.y) != (pass > 0.5)) discard;
	float kind = surface.w;
	if (kind > 5.5) {
		// A glow around the gun: a slightly larger copy of it, drawn behind it,
		// so the gun covers all but a thin rim.
		float facing = dot(normalize(eyeNormal), normalize(-eyePos));
		if (facing < 0.0) discard;
		float strength = mix(0.45, 1.0, smoothstep(0.0, 0.4, facing)) * glow * tint.a;
		gl_FragColor = vec4(tint.rgb * strength, strength);
		return;
	}
	if (kind > 4.5) {
		float r = length(grain.xy);
		float a = atan(grain.y, grain.x);
		float n = noise(vec3(cos(a), sin(a), 0.0) * 1.7 + vec3(9.0, 9.0 + time * 7.0, r * 2.5 - time * 40.0));
		float spikes = 0.55 + 0.34 * n + 0.14 * cos(a * 4.0 + 0.8) * cos(a * 3.0 - 0.4);
		float body = clamp(1.0 - r / spikes, 0.0, 1.0);
		vec3 hot = mix(tint.rgb * vec3(1.0, body * 1.6 + 0.25, body + 0.4), vec3(1.0, 1.0, 0.92), smoothstep(0.30, 0.62, body));
		float strength = smoothstep(0.0, 0.30, body) * glow * tint.a;
		gl_FragColor = vec4(hot * strength, strength);
		return;
	}

	vec3 n = normalize(eyeNormal);
	vec3 v = normalize(-eyePos);
	vec3 base = vertexColor.rgb * vertexColor.rgb;
	float metal = surface.x;
	float gloss = surface.y;
	float ao = vertexColor.a;

	// Surface grain: brushed and scuffed metal, creased leather, cloth, wood.
	float wear = noise(grain * 0.035) * 0.6 + noise(grain * 0.13) * 0.4;
	float fine;
	vec3 rough;
	if (kind < 0.5) {
		fine = noise(grain * vec3(0.9, 0.9, 0.05));
		rough = vec3(fine - 0.5, noise(grain.yzx * vec3(0.9, 0.05, 0.9)) - 0.5, 0.0) * 0.05;
		base *= 0.82 + 0.28 * wear + 0.08 * fine;
		gloss *= 0.72 + 0.5 * wear;
		// Fine scratches in a few directions and soft handling smudges: the
		// finish wears through to brighter bare metal along them. Kept wider than
		// a pixel at the gun's usual size, or they break up into dots.
		float scratch = 0.0;
		for (int i = 0; i < 3; i++) {
			float fi = float(i);
			vec3 dir = normalize(vec3(cos(fi * 2.1 + 0.4), sin(fi * 1.7 + 1.1), cos(fi * 0.9 + 2.0)));
			float along = dot(grain, dir) * 0.16 + noise(grain * 0.02 + fi * 7.0) * 1.0;
			float line = 1.0 - smoothstep(0.0, 0.14, abs(fract(along) - 0.5));
			scratch = max(scratch, line * smoothstep(0.55, 0.8, noise(grain * 0.045 + fi * 13.0)));
		}
		float smudge = smoothstep(0.45, 0.85, noise(grain * 0.018 + 3.0));
		base = mix(base, base * 1.6 + 0.05, scratch * 0.22);
		gloss = clamp(gloss * (1.0 - 0.35 * smudge) + scratch * 0.15, 0.0, 1.0);
	} else if (kind < 1.5) {
		fine = noise(grain * 0.33);
		float pores = noise(grain * 0.9);
		rough = vec3(fine - 0.5, noise(grain * 0.33 + 31.0) - 0.5, pores - 0.5) * 0.22;
		base *= 0.62 + 0.5 * wear + 0.25 * fine;
	} else if (kind < 2.5) {
		float weave = sin(grain.x * 1.1 + grain.y * 0.9) * sin(grain.z * 1.3 - grain.y * 0.7);
		rough = vec3(noise(grain * 0.10) - 0.5, noise(grain * 0.10 + 17.0) - 0.5, weave * 0.16) * 0.4;
		base *= 0.84 + 0.20 * wear + 0.10 * weave;
		fine = weave;
	} else if (kind < 3.5) {
		float rings = noise(grain * vec3(0.10, 0.10, 0.012) + 5.0);
		fine = sin(rings * 26.0) * 0.5 + 0.5;
		rough = vec3(0.0);
		base *= 0.55 + 0.55 * fine * wear + 0.35 * wear;
	} else {
		fine = 0.5;
		rough = vec3(0.0);
	}
	n = normalize(n + rough);

	// A lamp over the left shoulder, a weak one from the right, and the ceiling.
	vec3 key = normalize(vec3(-0.45, 0.80, 0.42));
	vec3 rim = normalize(vec3(0.85, 0.25, -0.35));
	float kd = max(dot(n, key), 0.0);
	float rd = max(dot(n, rim), 0.0);
	vec3 diffuse = vec3(1.0, 0.97, 0.92) * kd * 1.25 + vec3(0.45, 0.55, 0.75) * rd * 0.55
	             + mix(vec3(0.09, 0.08, 0.08), vec3(0.34, 0.36, 0.40), n.y * 0.5 + 0.5) * ao;
	// Physically based highlights: GGX distribution, Schlick Fresnel and a
	// simple Smith visibility term, with roughness from the gloss.
	float rgh = clamp(1.0 - gloss, 0.06, 1.0);
	float a2 = rgh * rgh * rgh * rgh;
	float ndv = max(dot(n, v), 0.001);
	vec3 f0 = mix(vec3(0.04), base * 1.6 + 0.05, metal);
	// Living skin, without any gloss, shines in its own colour: no grey over it.
	f0 = mix(base, f0, smoothstep(0.0, 0.05, surface.y));
	vec3 spec = vec3(0.0);
	for (int i = 0; i < 2; i++) {
		vec3 l = i == 0 ? key : rim;
		vec3 lc = i == 0 ? vec3(1.0, 0.97, 0.92) * 1.25 : vec3(0.45, 0.55, 0.75) * 0.55;
		vec3 hv = normalize(l + v);
		float ndl = max(dot(n, l), 0.0);
		float ndh = max(dot(n, hv), 0.0);
		float dd = ndh * ndh * (a2 - 1.0) + 1.0;
		float D = a2 / (3.14159 * dd * dd);
		float k = (rgh + 1.0) * (rgh + 1.0) / 8.0;
		float G = ndl / (ndl * (1.0 - k) + k) / (ndv * (1.0 - k) + k);
		vec3 F = f0 + (1.0 - f0) * pow(1.0 - max(dot(hv, v), 0.0), 5.0);
		spec += lc * D * G * F * ndl * 0.25;
	}
	float fresnel = pow(1.0 - ndv, 5.0);
	vec3 envF = f0 + (max(vec3(1.0 - rgh), f0) - f0) * fresnel;
	vec3 mirror = room(reflect(-v, n), rgh) * mix(0.35, 1.0, ao);
	vec3 col = base * diffuse * (1.0 - metal) * mix(0.45, 1.0, ao) * (1.0 - fresnel * 0.5)
	         + mirror * envF * (0.55 + 0.6 * gloss)
	         + spec * mix(0.3, 1.0, ao);
	col *= light * roomLight;

	// The muzzle flash lights what faces forwards and up.
	col += (base * 1.6 + 0.10 * gloss) * vec3(1.0, 0.62, 0.22) * fire
	     * clamp(0.35 - 0.8 * n.z + 0.35 * n.y, 0.0, 1.0) * mix(0.4, 1.0, ao);
	col += vertexColor.rgb * vertexColor.rgb * surface.z * glow * 1.8;

	// Filmic curve (ACES fit) so bright highlights roll off like a camera.
	col = clamp((col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14), 0.0, 1.0);
	col = sqrt(col);
	if (wobble > 0.0) {
		col = mix(col, vec3(0.85, 0.98, 1.0), 0.85 * wobble * snow(seen));
	}
	float alpha = 1.0;
	if (effect > 2.5) {
		col *= 0.45;
		alpha = clamp(tint.a + 0.45 * fresnel, 0.0, 1.0);
	} else if (effect > 1.5) {
		float snow = hash(vec3(floor(gl_FragCoord.xy * 0.5), floor(time * 30.0)));
		col = mix(col, vec3(snow), tint.a);
	} else if (effect > 0.5) {
		col = tint.rgb * (0.25 + 0.9 * dot(col, vec3(0.33)) + 0.35 * fresnel);
	}
#ifdef GAMMA_CORRECTED_BLENDING
	col = col * col;
#endif
	gl_FragColor = vec4(col, alpha);
}

)"
