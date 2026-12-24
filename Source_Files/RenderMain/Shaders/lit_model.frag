R"(

uniform sampler2D texture0; // the skin
uniform sampler2D texture1; // red: glow, green: gloss (full: glass), blue: how high the surface stands
uniform float light;        // where the creature stands, 0 to 1
uniform float flare;        // what the player's shots light up, as on walls
uniform float selfLuminosity;
uniform float time;
uniform float effect;       // 0 none, 1 one flat colour, 2 static, 3 invisible
uniform vec4 tint;          // effect 0: red 0 draws what is solid, 1 the glass; 1: colour; 2 and 3: strength
uniform vec4 flashAt;       // w: how far the creature's own shot reaches, 0 for none
uniform vec4 flashColor;
uniform float fogMode;
varying vec3 eyePos;
varying vec3 eyeFlash;
varying vec3 eyeNormal;
varying vec3 eyeUp;
varying float classicDepth;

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

// Tilts the normal by the slope of the surface map's heights, across the screen
// (Mikkelsen's method, which needs no tangents). HEIGHT is in world units.
const float HEIGHT = 10.0;
vec3 rough(vec3 n, vec2 uv) {
	vec3 across = dFdx(eyePos), along = dFdy(eyePos);
	vec2 h;
	float here = texture2D(texture1, uv).b;
	h.x = texture2D(texture1, uv + dFdx(uv)).b - here;
	h.y = texture2D(texture1, uv + dFdy(uv)).b - here;
	vec3 r1 = cross(along, n), r2 = cross(n, across);
	float area = dot(across, r1);
	vec3 slope = sign(area) * (h.x * r1 + h.y * r2) * HEIGHT;
	return normalize(max(abs(area), 0.000001) * n - slope);
}

// How much light a rough surface mirrors (GGX, as on the walls).
float mirrored(float cosine, float roughness) {
	float a2 = roughness * roughness * roughness * roughness;
	float d = cosine * cosine * (a2 - 1.0) + 1.0;
	return min(a2 / (3.14159 * d * d), 8.0);
}

void main(void) {
	vec3 skin = texture2D(texture0, gl_TexCoord[0].xy).rgb;
	vec2 surface = texture2D(texture1, gl_TexCoord[0].xy).rg;
	vec3 v = normalize(-eyePos);
	vec3 n = rough(normalize(eyeNormal), gl_TexCoord[0].xy);
	vec3 up = normalize(eyeUp);

	// The room's light falls from above and the left; the player's comes from the eye.
	float facing = max(dot(n, v), 0.0);
	vec3 key = normalize(up * 0.80 + vec3(-0.50, 0.0, 0.0) + v * 0.45);
	float above = dot(n, up) * 0.5 + 0.5;
	float room = 0.22 + 0.32 * above + 1.15 * max(dot(n, key), 0.0);
	float carried = 0.15 + 1.15 * facing * facing;

	// The same sum of the two as on walls and sprites, each with its own shading.
	float ml = clamp(selfLuminosity + flare - classicDepth, 0.0, 1.0);
	float amount = light > ml ? light + ml * 0.5 : light * 0.5 + ml;
	float shape = light + ml > 0.0 ? (light * room + ml * carried) / (light + ml) : 0.0;
	amount = clamp(amount, 0.0, 1.0);

	vec3 halfway = normalize(mix(key, v, ml / max(light + ml, 0.001)) + v);
	float gloss = surface.g;
	if (effect < 0.5 && (gloss > 0.97) != (tint.r > 0.5)) discard;
	float shine = mirrored(max(dot(n, halfway), 0.0), 0.85 - 0.6 * gloss) * (0.05 + 0.25 * gloss);
	float rim = pow(1.0 - facing, 3.0) * above * (0.12 + 0.5 * gloss);
	vec3 color = skin * amount * shape + (skin * 0.7 + 0.3) * amount * (shine + rim);
	color += skin * surface.r * 1.3;
	if (flashAt.w > 0.0 && effect < 0.5) {
		// The creature's own shot lights the side of it that faces the barrel.
		vec3 way = eyeFlash - eyePos;
		float far = length(way) / flashAt.w;
		way = normalize(way);
		float strength = max(dot(n, way) * 0.8 + 0.2, 0.0) / (1.0 + far * far);
		float glint = mirrored(max(dot(n, normalize(way + v)), 0.0), 0.85 - 0.6 * gloss) * (0.05 + 0.25 * gloss);
		vec3 bright = mix(skin, vec3(dot(skin, vec3(0.3, 0.6, 0.1))), 0.8);
		color += flashColor.rgb * (bright * 2.4 + 0.3 * glint) * strength;
	}
	float alpha = 1.0;
	if (gloss > 0.97 && surface.r > 0.9 && effect < 0.5) {
		// A soft ball of light or gas: bright inside, fading to nothing at its edge
		// and where its skin is black.
		if (dot(eyeNormal, eyePos) > 0.0) discard;
		float thick = min(max(skin.r, max(skin.g, skin.b)) * 2.0, 1.0);
		alpha = smoothstep(0.08, 0.75, facing) * thick;
		if (alpha < 0.04) discard;
		color = skin / thick * (0.35 + 0.85 * facing) + vec3(0.35) * pow(facing, 6.0) * skin.g;
	} else if (gloss > 0.97 && effect < 0.5) {
		// Smoky glass: darker towards its edge, with a broad glare on top and a
		// small glint beside it wherever you stand. Only models that say they have
		// glass are blended.
		if (dot(eyeNormal, eyePos) > 0.0) discard; // the far side
		float glare = max(dot(n, normalize(up * 0.6 + v)), 0.0);
		float glint = max(dot(n, normalize(vec3(0.58, 0.0, 0.0) + v)), 0.0);
		float gleam = (0.75 * pow(glare, 14.0) + 0.7 * pow(glint, 260.0)) * amount;
		float smoke = mix(0.96, 0.25, smoothstep(0.15, 0.85, facing));
		alpha = clamp(smoke + gleam, 0.0, 1.0);
		color = (skin * amount * (0.4 + 0.6 * above) * smoke + vec3(gleam)) / alpha;
	}
	color = clamp(color, 0.0, 1.0);

	if (effect > 2.5) {
		color *= 0.15;
		alpha = clamp(tint.a + 0.35 * rim, 0.0, 1.0);
	} else if (effect > 1.5) {
		vec2 at = floor(gl_FragCoord.xy * 0.5) + floor(time * 30.0) * 7.0;
		float snow = fract(sin(dot(fract(at / 641.0) * 641.0, vec2(12.9898, 78.233))) * 43758.5453);
		color = mix(color, vec3(snow), tint.a);
	} else if (effect > 0.5) {
		color = tint.rgb * (0.12 + 1.1 * room * dot(skin, vec3(0.33)) + 0.3 * rim);
	}
#ifdef GAMMA_CORRECTED_BLENDING
	color = color * color;
#endif
	gl_FragColor = vec4(mix(gl_Fog.color.rgb, color, getFogFactor(length(eyePos))), alpha);
}

)"
