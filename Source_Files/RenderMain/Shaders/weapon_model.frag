R"(

uniform float light;   // of the room, 0 to 1
uniform float fire;    // light from the muzzle flash, 0 to 1
uniform float glow;    // strength of glowing parts and flashes
uniform float yaw;     // of the player, radians, so reflections move
uniform float pitch;
uniform float time;    // seconds
uniform float effect;  // 0 none, 1 one flat colour, 2 static, 3 invisible
uniform vec4 tint;     // flash or effect 1 colour; alpha is the opacity for 2 and 3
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

void main(void) {
	float kind = surface.w;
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
	} else if (kind < 1.5) {
		fine = noise(grain * 0.33);
		float pores = noise(grain * 0.9);
		rough = vec3(fine - 0.5, noise(grain * 0.33 + 31.0) - 0.5, pores - 0.5) * 0.22;
		base *= 0.62 + 0.5 * wear + 0.25 * fine;
	} else if (kind < 2.5) {
		float weave = sin(grain.x * 1.1 + grain.y * 0.9) * sin(grain.z * 1.3 - grain.y * 0.7);
		rough = vec3(noise(grain * 0.10) - 0.5, noise(grain * 0.10 + 17.0) - 0.5, weave * 0.16) * 0.7;
		base *= 0.70 + 0.45 * wear + 0.10 * weave;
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
	float shininess = exp2(2.0 + 7.0 * gloss);
	float spec = pow(max(dot(n, normalize(key + v)), 0.0), shininess) * (0.25 + 2.2 * gloss * gloss);
	float fresnel = pow(1.0 - max(dot(n, v), 0.0), 4.0);
	vec3 mirror = room(reflect(-v, n), 1.0 - gloss) * mix(0.35, 1.0, ao);
	vec3 f0 = mix(vec3(0.04), base * 1.6 + 0.05, metal);
	vec3 col = base * diffuse * (1.0 - 0.65 * metal) * mix(0.45, 1.0, ao)
	         + mirror * (f0 + (0.35 * gloss) * fresnel) * (0.35 + 1.5 * gloss)
	         + spec * mix(vec3(0.5), base * 3.0 + 0.25, metal) * mix(0.3, 1.0, ao);
	col *= light;

	// The muzzle flash lights what faces forwards and up.
	col += (base * 1.6 + 0.10 * gloss) * vec3(1.0, 0.62, 0.22) * fire
	     * clamp(0.35 - 0.8 * n.z + 0.35 * n.y, 0.0, 1.0) * mix(0.4, 1.0, ao);
	col += vertexColor.rgb * vertexColor.rgb * surface.z * glow * 1.8;

	col = sqrt(clamp(col, 0.0, 1.0));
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
