R"(

uniform sampler2D texture0; // the skin
uniform sampler2D texture1; // red: glow, green: gloss (full: glass), blue: how high the surface stands
uniform float light;        // where the creature stands, 0 to 1
uniform float flare;        // what the player's shots light up, as on walls
uniform float selfLuminosity;
uniform float time;
uniform float effect;       // 0 none, 1 one flat colour, 2 static, 3 invisible
uniform vec4 tint;          // effect 0: red 0 draws what is solid, 1 the glass, green: how far its sequence has come, blue: how many world units the skin spans; 1: colour; 2 and 3: strength
uniform vec4 flashAt;       // w: how far the creature's own shot reaches, 0 for none
uniform vec4 flashColor;
uniform float fogMode;
varying vec3 eyePos;
varying vec3 place;         // on the model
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

// Soft random values that fill space, 0 to 1.
float scatter(vec3 p) {
	p = fract(p * 0.3183099 + 0.1) * 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

// Tilts the normal by the slope of the surface map's heights, across the screen
// (Mikkelsen's method, which needs no tangents). HEIGHT is in world units.
const float HEIGHT = 10.0;

// What is too small for the skin's own texels: pores on what is dull, hairline
// scratches on what is polished. Places are counted in grains of GRAIN world units.
const float GRAIN = 7.0;
float speck(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec2 o = vec2(0.0, 1.0);
	return mix(mix(scatter(vec3(i, 1.0)), scatter(vec3(i + o.yx, 1.0)), f.x),
		mix(scatter(vec3(i + o.xy, 1.0)), scatter(vec3(i + o.yy, 1.0)), f.x), f.y);
}
// wide: grains to a pixel. A scratch thinner than a pixel is drawn wider and fainter,
// else it falls apart into rows of glinting dots.
float grained(vec2 p, float polish, float wide) {
	float pores = 0.6 * speck(p) + 0.4 * speck(p * 2.3 + 5.0);
	float line = abs(speck(vec2(p.x * 0.09 + p.y * 0.05, p.y * 1.1 - p.x * 0.3)) - 0.5);
	float soft = max(0.05, wide);
	float scratch = (1.0 - smoothstep(0.0, soft, line)) * (0.05 / soft) * smoothstep(0.45, 0.75, speck(p * 0.13 + 2.0));
	return mix(pores, 0.55 - 0.5 * scratch, polish);
}

// grain: x how strong, y how polished, zw where on the skin, in grains
vec3 rough(vec3 n, vec2 uv, vec4 grain, float wide) {
	vec3 across = dFdx(eyePos), along = dFdy(eyePos);
	vec2 h;
	float here = texture2D(texture1, uv).b;
	h.x = texture2D(texture1, uv + dFdx(uv)).b - here;
	h.y = texture2D(texture1, uv + dFdy(uv)).b - here;
	if (grain.x > 0.0) {
		float g = grained(grain.zw, grain.y, wide);
		h += 0.11 * grain.x * vec2(grained(grain.zw + dFdx(grain.zw), grain.y, wide) - g, grained(grain.zw + dFdy(grain.zw), grain.y, wide) - g);
	}
	vec3 r1 = cross(along, n), r2 = cross(n, across);
	float area = dot(across, r1);
	vec3 slope = sign(area) * (h.x * r1 + h.y * r2) * HEIGHT;
	return normalize(max(abs(area), 0.000001) * n - slope);
}

float haze(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec2 o = vec2(0.0, 1.0);
	return mix(mix(mix(scatter(i), scatter(i + o.yxx), f.x), mix(scatter(i + o.xyx), scatter(i + o.yyx), f.x), f.y),
		mix(mix(scatter(i + o.xxy), scatter(i + o.yxy), f.x), mix(scatter(i + o.xyy), scatter(i + o.yyy), f.x), f.y), f.z);
}
float billows(vec3 p) {
	return 0.5 * haze(p) + 0.27 * haze(p * 2.1 + 3.7) + 0.15 * haze(p * 4.3 + 9.1) + 0.08 * haze(p * 8.9 + 5.3);
}

// How much light a rough surface mirrors (GGX, as on the walls).
float mirrored(float cosine, float roughness) {
	float a2 = roughness * roughness * roughness * roughness;
	float d = cosine * cosine * (a2 - 1.0) + 1.0;
	return min(a2 / (3.14159 * d * d), 8.0);
}

void main(void) {
	// Seen edge-on a skin would be read from a small, blurred copy, which mixes in the
	// neighbours on the sheet: go by the short side of what a pixel covers instead.
	vec2 right = dFdx(gl_TexCoord[0].xy), down = dFdy(gl_TexCoord[0].xy);
	float widest = max(max(dot(right, right), dot(down, down)), 1e-12);
	float sharper = clamp(log2(max(abs(right.x * down.y - right.y * down.x) / widest, 0.001)), -6.0, 0.0);
	vec3 skin = texture2D(texture0, gl_TexCoord[0].xy, sharper).rgb;
	vec3 surface = texture2D(texture1, gl_TexCoord[0].xy, sharper).rgb;
	vec3 v = normalize(-eyePos);
	// Too far away to see, or on glass, gas and light: no grain.
	vec2 at = gl_TexCoord[0].xy * tint.b / GRAIN;
	vec2 apart = max(abs(dFdx(at)), abs(dFdy(at)));
	float wide = max(apart.x, apart.y), near = 0.0;
	if (effect < 0.5 && surface.g < 0.97) near = (1.0 - smoothstep(0.35, 1.1, wide)) * (1.0 - surface.r) * step(1.0, tint.b);
	float polish = smoothstep(0.25, 0.5, surface.g);
	vec3 n = rough(normalize(eyeNormal), gl_TexCoord[0].xy, vec4(near, polish, at), wide);
	if (near > 0.0) {
		float g = grained(at, polish, wide) - 0.5;
		float smudge = speck(at * 0.045 + 7.0) - 0.5;
		skin *= 1.0 + near * (0.34 * g + 0.10 * smudge);
		surface.g = clamp(surface.g + near * (0.25 * g + 0.22 * smudge), 0.0, 0.92);
	}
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
	// Glass, light and gas are drawn last. Where the skin of a thin wisp runs out,
	// its edge is mixed with what lies beside it, and is still light.
	// What a spot is made of is read from the sharpest copy.
	vec3 made = texture2D(texture1, gl_TexCoord[0].xy, -8.0).rgb;
	bool gas = made.r > 0.5 && (made.g > 0.94 || (tint.a > 0.5 && gloss > 0.4 && surface.b > 0.78));
	if (effect < 0.5 && (gas || gloss > 0.97) != (tint.r > 0.5)) discard;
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
	if (gas && effect < 0.5) {
		// A soft ball of light or gas: bright inside, fading to nothing at its edge
		// and where its skin is black.
		if (dot(eyeNormal, eyePos) > 0.0) discard;
		float thick = min(max(skin.r, max(skin.g, skin.b)) * 2.0, 1.0);
		alpha = smoothstep(0.08, 0.75, facing) * thick;
		if (alpha < 0.04) discard;
		color = skin / thick * (0.35 + 0.85 * facing) + vec3(0.35) * pow(facing, 6.0) * skin.g;
		if (surface.b > 0.9) {
			// Smoke or fire: it billows, and thins out as it gets old. What is grey
			// needs light to be seen by. What glows a little less than fully (kit.LASTING)
			// keeps its age for as long as it is there.
			float age = surface.r > 0.965 ? tint.g : 0.42;
			vec3 q = place / 110.0;
			float cloud = billows(q - vec3(0.0, 0.0, 1.5 * age));
			float roll = billows(q * 1.9 + 11.0);
			float most = max(skin.r, max(skin.g, skin.b));
			float grey = 1.0 - (most - min(skin.r, min(skin.g, skin.b))) / max(most, 0.01);
			grey = smoothstep(0.5, 0.8, grey);
			float eaten = mix(0.20 + 0.42 * age, 0.34 + 0.22 * age, grey);
			alpha *= smoothstep(eaten, eaten + 0.26, cloud * 0.8 + 0.28 * facing) * (1.0 - age * age * age);
			if (alpha < 0.02) discard;
			vec3 smoke = skin * (0.25 + 1.3 * roll) * (0.7 + 0.3 * dot(n, up)) * amount;
			float hot = smoothstep(0.35 + 0.5 * age, 0.85 + 0.4 * age, roll * 0.9 + 0.4 * facing);
			vec3 fire = skin * (0.1 + 1.7 * roll) + mix(skin / max(most, 0.1), vec3(1.0), 0.4 * skin.g / max(most, 0.1)) * hot * 0.8; // red stays red, not pink
			color = mix(fire, smoke, grey);
		}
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
		// Coloured static that thins out to nothing, as on the sprites (invincible.frag).
		vec2 at = fract((floor(gl_FragCoord.xy * 0.5) + floor(time * 30.0) * 7.0) / 641.0) * 641.0;
		color = fract(sin(vec3(dot(at, vec2(12.9898, 78.233)), dot(at, vec2(39.346, 11.135)), dot(at, vec2(73.156, 52.235)))) * 43758.5453);
		float peak = max(color.r, max(color.g, color.b));
		if (peak * peak * peak < 1.0 - tint.a) discard;
	} else if (effect > 0.5) {
		color = tint.rgb * (0.12 + 1.1 * room * dot(skin, vec3(0.33)) + 0.3 * rim);
	}
#ifdef GAMMA_CORRECTED_BLENDING
	color = color * color;
#endif
	gl_FragColor = vec4(mix(gl_Fog.color.rgb, color, getFogFactor(length(eyePos))), alpha);
}

)"
