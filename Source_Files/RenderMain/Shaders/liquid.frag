R"(

// The surface of water, lava, goo, sewage and Jjaro goo: moving waves, rings
// where something broke the surface, and the ceiling or sky reflected in it.
// Only the look: the level, the current and the swimming are the engine's.
//
// Set by RenderRasterize_Shader::setupLiquid, under names other shaders use:
uniform sampler2D texture0;    // the liquid's own pattern
uniform sampler2D texture1;    // the ceiling or sky above it
uniform float time;            // seconds, starting again every 64
uniform float effect;          // media type: 0 water, 1 lava, 2 goo, 3 sewage, 4 Jjaro
uniform float visibility;      // how deep the liquid is here, in world units
uniform float repeat;          // height of the ceiling above it; negative: sky
uniform float light;           // the ceiling's light
uniform float scalex;          // ceiling texture (negative: turned sideways) or sky
uniform float scaley;
uniform float offsetx;
uniform float offsety;
uniform vec4 tint;             // current: direction x, y, and strength 0 to 1
uniform mat4 landscapeInverseMatrix; // four rings: x, y, age in seconds, strength
uniform float flare;
uniform float selfLuminosity;
uniform float fogMode;
varying vec3 worldPos;
varying vec3 worldEye;
varying float facing;
#ifdef FINISHED
varying vec3 eyeEast;
varying vec3 eyeSouth;
varying vec3 eyeUp;
#endif
varying vec4 vertexColor;

float getFogFactor(float distance) {
	if (fogMode == 0.0) {
		return clamp((gl_Fog.end - distance) / (gl_Fog.end - gl_Fog.start), 0.0, 1.0);
	} else if (fogMode == 1.0) {
		return clamp(exp(-gl_Fog.density * distance), 0.0, 1.0);
	} else if (fogMode == 2.0) {
		return clamp(exp(-gl_Fog.density * gl_Fog.density * distance * distance), 0.0, 1.0);
	} else {
		return 1.0;
	}
}

// Slope (xy) and height (z) of the waves at p. Each wave is sharper at its
// crest than in its trough and pushes the next, smaller one along, which keeps
// the pattern from looking like a sum of sines. Real waves' speeds, rounded so
// that all of them come round together when the time starts again. Waves too
// small for a pixel at this distance (footprint) fade out instead of flickering.
vec3 waves(vec2 p, float speed, float footprint) {
	vec3 sum = vec3(0.0);
	float k = 3.6, a = 1.0, angle = 0.7, total = 0.0;
	float along = atan(tint.y, tint.x);
	for (int i = 0; i < 13; i++) {
		// in a current, waves run with it; in still water, every way
		float turn = mod(angle, 6.2832) - 3.1416;
		float way = along + turn * mix(1.0, 0.4, tint.z);
		vec2 d = vec2(cos(way), sin(way));
		float w = floor(sqrt(k * 4.9) * speed * (1.0 + tint.z) * 10.186 + 0.5) / 10.186;
		float x = dot(d, p) * k - w * time + angle * 3.0;
		float h = exp(sin(x) - 1.0);
		float g = h * cos(x);
		float seen = a * clamp(1.6 - k * footprint, 0.0, 1.0);
		sum += vec3(d * g * k * seen, h * seen);
		total += a;
		p -= d * g * a * 0.045;
		a *= 0.78;
		k *= 1.27;
		angle += 2.3999;
	}
	return sum / total;
}

vec2 rings(vec2 p, float footprint) {
	vec2 slope = vec2(0.0);
	for (int i = 0; i < 4; i++) {
		vec4 r = landscapeInverseMatrix[i];
		if (r.w > 0.0) {
			vec2 to = p - r.xy;
			float d = length(to) + 0.0001;
			float k = 24.0 / (1.0 + r.z * 0.6);
			float off = d - r.z * 0.75;
			float width = 0.12 + r.z * 0.16;
			float h = r.w * exp(-off * off / (width * width) - r.z * 0.8) / (1.0 + d);
			slope += to / d * h * cos(off * k) * clamp(1.6 - k * footprint, 0.0, 1.0);
		}
	}
	return slope;
}

vec3 above(vec3 from, vec3 r, float blur) {
	if (repeat < 0.0) {
		float x = atan(r.x, r.y);
		float y = -asin(clamp(r.z, -1.0, 1.0)); // up is negative, as in landscape.frag
		return texture2D(texture1, vec2(offsetx - x * scalex, offsety - y * scaley), blur).rgb;
	}
	// Where the reflected line of sight meets the ceiling. Far away it would
	// have met a wall first: there, a blurred, darker ceiling stands in for it.
	float far = repeat / max(r.z, 0.02);
	vec2 at = (from.xy + r.xy * min(far, 12.0)) * abs(scalex) + vec2(offsetx, offsety);
	if (scalex < 0.0) at = at.yx;
	float wall = smoothstep(2.0, 9.0, far);
	return texture2D(texture1, at, blur + wall * 5.0).rgb * light * mix(1.0, 0.45, wall);
}

void main (void) {
	vec3 look = worldPos - worldEye;
	float distance = length(look);
	look /= distance;
	float side = facing < 0.0 ? -1.0 : 1.0; // -1: seen from below
	float slant = max(abs(look.z), 0.03);
	float footprint = distance * 0.0016 / sqrt(slant);

	// How each liquid moves and shines.
	float height = 0.17, speed = 0.55, shine = 1.0, clear = 0.9, bend = 0.16;
	vec3 body = vec3(0.62, 0.80, 0.88);
	if (effect > 3.5) { height = 0.15; speed = 0.45; clear = 1.6; body = vec3(1.0); }
	else if (effect > 2.5) { height = 0.12; speed = 0.38; shine = 0.7; clear = 3.5; body = vec3(0.9, 0.92, 0.8); }
	else if (effect > 1.5) { height = 0.14; speed = 0.22; shine = 0.9; clear = 4.0; body = vec3(1.0); }
	else if (effect > 0.5) { height = 0.16; speed = 0.12; shine = 0.25; clear = 9.0; bend = 0.05; body = vec3(1.0); } // plates of crust ride the swell whole
	height *= 1.0 + tint.z * 0.6;
	// Shallow water has no room for tall waves.
	height *= mix(0.45, 1.0, clamp(visibility * 1.5, 0.0, 1.0));

	vec3 wave = waves(worldPos.xy, speed, footprint);
	vec2 slope = wave.xy * height + rings(worldPos.xy, footprint);
	vec3 n = normalize(vec3(-slope, 1.0));
	float ndv = clamp(dot(n, -look * side), 0.0, 1.0);

	// The room's light on the surface, as on the walls (bump.frag).
	float near = clamp(selfLuminosity + flare - distance / 8.0, 0.0, 1.0);
	vec3 lit = vertexColor.r > near ? vertexColor.rgb + near * 0.5 : vertexColor.rgb * 0.5 + near;
	lit = clamp(lit, 0.0, 1.0);

	// The liquid's own pattern, bent by the waves, crests brighter than troughs.
	vec4 pattern = texture2D(texture0, gl_TexCoord[0].xy + n.yx * bend);
	float crest = clamp(wave.z * 1.9, 0.0, 1.4);
	vec3 color = pattern.rgb * body * lit * (0.62 + 0.6 * crest);

	// Straight down one sees into it, along it one sees its surface.
	float through = 1.0 - exp(-max(visibility, 0.05) / max(ndv, 0.15) * clear);
	float alpha = mix(0.42, 0.96, through);

	if (effect > 0.5 && effect < 1.5) {
		// Lava glows by itself, brightest in the cracks between slow swells.
		float hot = smoothstep(0.35, 0.85, pattern.r);
		vec3 glowing = pattern.rgb * hot * (1.35 - 0.35 * crest);
		color = pattern.rgb * lit * (0.55 + 0.6 * crest) * (1.0 - hot) + glowing;
	}

	float fresnel = 0.02 + 0.98 * pow(1.0 - ndv, 5.0);
	vec3 bounced = reflect(look, n * side);
	if (side > 0.0) {
		bounced.z = abs(bounced.z);
		vec3 image = above(worldPos, bounced, 0.5 + min(3.0, footprint * 60.0)); // fine detail would flicker
		// A bright sky or lamp is toned down, so the liquid's own colour stays in front.
		float shone = dot(image, vec3(0.3, 0.5, 0.2));
		image = mix(image, body * body * 1.35 * shone, 0.7) / (1.0 + 0.45 * shone);
		// Far off, the waves inside one pixel tilt every way and dull the mirror.
		float amount = clamp(fresnel * 1.35 + 0.04, 0.0, mix(0.72, 0.58, clamp(footprint * 25.0, 0.0, 1.0))) * shine;
		amount *= mix(0.45, 1.15, smoothstep(0.25, 0.95, crest)); // the crests catch it, the troughs stay dark
		color = mix(color, image, amount);
		alpha = max(alpha, amount);
		// Glints of the lamps overhead, or of the sun.
		vec3 lamp = normalize(vec3(0.35, 0.25, 0.9));
		vec3 half_ = normalize(lamp - look);
		float glint = pow(max(dot(n, half_), 0.0), 260.0);
		float bright = repeat < 0.0 ? 1.0 : max(light, lit.r);
		color += vec3(1.0, 0.97, 0.9) * glint * bright * bright * shine * 0.4;
		alpha = clamp(alpha + glint * 0.5, 0.0, 1.0);
	} else {
		// From below, the surface is a window overhead and a mirror beyond it.
		// The engine draws nothing up there, so the ceiling or sky stands in.
		float mirror = smoothstep(0.75, 0.5, ndv);
		vec3 up = refract(look, -n, 1.33);
		up.z = max(up.z, 0.05);
		vec3 image = above(worldPos, normalize(up), 1.0) * body;
		color = mix(image * 0.9 + color * 0.45, color * 0.9, mirror);
		alpha = max(alpha, 0.97);
	}
#ifdef GAMMA_CORRECTED_BLENDING
	color = color * color;
#endif
	gl_FragColor = vec4(mix(gl_Fog.color.rgb, color, getFogFactor(distance * 1024.0)), vertexColor.a * alpha);
#ifdef FINISHED
	// Flatter than it is, as its mirror image comes from a few rays. Lava mirrors little.
	vec3 calm = normalize(vec3(n.xy * 0.35, n.z * side));
	finish(normalize(eyeEast * calm.x + eyeSouth * calm.y + eyeUp * calm.z), side > 0.0 ? 0.3 * shine : 0.0, pattern.rgb * body, 1.0);
#endif
}

)"
