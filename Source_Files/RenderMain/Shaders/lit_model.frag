R"(

// Two programs: this draws what is solid, and all of a creature that is seen through
// night vision or is static or invisible. With CLEAR it draws the glass, light and gas.

uniform sampler2D texture0; // the skin
uniform sampler2D texture1; // red: glow, green: gloss (full: glass), blue: how high the surface stands
uniform float light;        // where the creature stands, 0 to 1
uniform float flare;        // what the player's shots light up, as on walls
uniform float selfLuminosity;
uniform float time;
uniform float effect;       // 0 none, 1 one flat colour, 2 static, 3 invisible, 4 the splash of a liquid: the surface's blue is then how cloudy it is
uniform vec4 tint;          // effect 0: green: how far its sequence has come, blue: how many world units the skin spans, alpha: is any of it clear? CLEAR: is it varied?; 1: colour; 2 and 3: strength
uniform vec4 flashAt;       // w: how far the creature's own shot reaches, 0 for none
uniform vec4 flashColor;
uniform vec4 woundThin;     // the colour of blood where it is thin
uniform vec4 woundThick;    // and where it is thick; w: how many wounds there are
uniform vec4 wounds[12];    // where on the model at rest; w: how far the splat reaches, and after the point how far it has run
uniform float fogMode;
varying vec3 roomLight;     // the colour and strength of what falls here from the room, against the light source's own
varying vec3 eyePos;
varying vec3 place;         // on the model
varying vec3 eyeFlash;
varying vec3 eyeNormal;
varying vec3 eyeUp;
varying vec3 rest;          // on the model at rest
varying float classicDepth;
#ifdef CLEAR
varying vec3 fromMiddle;    // of the model, as eyePos
#endif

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

// Soft random values that fill space, 0 to 1: at the four corners of a square,
// (x.x, y.x), (x.y, y.x), (x.x, y.y) and (x.y, y.y). x, y and z come from spread().
vec2 spread(float i) {
	return fract(vec2(i, i + 1.0) * 0.3183099 + 0.1) * 17.0;
}
vec4 scatter(vec2 x, vec2 y, float z) {
	vec4 a = x.xyxy, b = y.xxyy;
	return fract(a * b * z * (a + b + z));
}

float haze(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec2 x = spread(i.x), y = spread(i.y), z = spread(i.z);
	vec4 corner = mix(scatter(x, y, z.x), scatter(x, y, z.y), f.z);
	vec2 side = mix(corner.xz, corner.yw, f.x);
	return mix(side.x, side.y, f.y);
}

// How thick the blood of its wounds lies at a place on the model at rest, 0 to 1. A splat
// is flung out from its middle in fingers and drops, no two alike, and runs down from there.
float bled(vec3 p) {
	float most = 0.0;
	for (int i = 0; i < 12; ++i) {
		if (float(i) + 0.5 > woundThick.w) break;
		float reach = floor(wounds[i].w), runs = fract(wounds[i].w);
		vec3 d = (p - wounds[i].xyz) / reach, own = wounds[i].xyz * 0.37;
		if (max(max(abs(d.x), abs(d.y)), d.z) > 1.9 || d.z < -4.5) continue;
		float far = max(length(d), 0.001);
		float fine = haze(d * 6.0 + own.yzx);
		float finger = smoothstep(0.58, 0.85, haze(d / far * 5.6 + own)) * (0.25 + 1.1 * haze(d * 3.6 + own.zxy));
		float edge = 0.75 * haze(d * 2.3 + own) + 0.17 + 0.62 * finger + 0.40 * (fine - 0.5);
		float here = smoothstep(0.0, 0.40, edge - far);
		// The drops it threw lie apart, smaller the farther they came.
		float drop = haze(d * mix(5.5, 9.0, min(far * 0.6, 1.0)) + own.zxy);
		here = max(here, 0.6 * smoothstep(0.70 + 0.07 * far, 0.80 + 0.07 * far, drop));
		// It runs in a few lanes, each as far as its own blood lasts.
		float side = length(d.xy);
		float lane = haze(vec3(d.xy * 4.2, own.z)), long_ = runs * (0.8 + 3.2 * haze(vec3(d.xy * 1.6, own.x)));
		float down = -d.z / max(long_, 0.01);
		float lies = step(0.0, -d.z) * (1.0 - smoothstep(0.85, 1.0, down)) * (1.0 - smoothstep(0.55, 0.8, side));
		here = max(here, 0.75 * lies * smoothstep(0.59 + 0.10 * down, 0.66 + 0.10 * down, lane));
		most = max(most, here);
	}
	return most;
}

// Tilts the normal by the slope of the surface map's heights, across the screen
// (Mikkelsen's method, which needs no tangents). HEIGHT is in world units.
const float HEIGHT = 10.0;

#ifndef CLEAR
// What is too small for the skin's own texels: pores on what is dull, hairline
// scratches on what is polished. Places are counted in grains of GRAIN world units.
const float GRAIN = 7.0;
float speck(vec2 p) {
	vec2 i = floor(p), f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec4 corner = scatter(spread(i.x), spread(i.y), 0.4183099 * 17.0);
	vec2 side = mix(corner.xz, corner.yw, f.x);
	return mix(side.x, side.y, f.y);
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

// How much light a rough surface mirrors (GGX, as on the walls).
float mirrored(float cosine, float roughness) {
	float a2 = roughness * roughness * roughness * roughness;
	float d = cosine * cosine * (a2 - 1.0) + 1.0;
	return min(a2 / (3.14159 * d * d), 8.0);
}
#endif

// across, along: how eyePos changes to the next pixel; h: how much higher the surface stands there
vec3 rough(vec3 n, vec3 across, vec3 along, vec2 h) {
	vec3 r1 = cross(along, n), r2 = cross(n, across);
	float area = dot(across, r1);
	vec3 slope = sign(area) * (h.x * r1 + h.y * r2) * HEIGHT;
	return normalize(max(abs(area), 0.000001) * n - slope);
}

void show(vec4 color, float fog) { // fog: how much of it hides what lies behind
#ifdef GAMMA_CORRECTED_BLENDING
	color.rgb = color.rgb * color.rgb;
#endif
	gl_FragColor = vec4(mix(gl_Fog.color.rgb * fog, color.rgb, getFogFactor(length(eyePos))), color.a);
}

#ifdef CLEAR
float billows(vec3 p) {
	return 0.5 * haze(p) + 0.27 * haze(p * 2.1 + 3.7) + 0.15 * haze(p * 4.3 + 9.1) + 0.08 * haze(p * 8.9 + 5.3);
}

// The flames of what is varied, such as a flamethrower's stream: they lick upward,
// thinner the faster they rise, pale where it is hottest inside and red at the ragged
// edge. They hang from the middle of each ball and not from its skin, so that one ball
// after the other shows the same flames as they rise and flicker. level: how squarely
// the triangle itself faces the eye; those about to turn away fade first.
vec4 flames(vec3 skin, vec3 n, float facing, float level) {
	vec3 up = normalize(eyeUp), side = normalize(cross(up, vec3(0.0, 0.0, 1.0)));
	float far = length(fromMiddle), rise = time;
	vec3 way = fromMiddle / far;
	vec3 q = vec3(dot(way, side), dot(way, cross(side, up)), dot(way, up)) * 1.25;
	q.xy += log(far / 100.0) * vec2(1.9, 2.3);
	vec3 slow = q * vec3(1.3, 1.3, 0.9) - vec3(0.0, 0.0, 2.0 * rise);
	vec2 bend = vec2(haze(slow), haze(slow + 17.0)) - 0.5;
	vec3 a = q * vec3(2.4, 2.4, 1.0) - vec3(0.0, 0.0, 3.2 * rise), b = q * vec3(5.5, 5.5, 2.3) - vec3(0.0, 0.0, 6.4 * rise), c = q * vec3(12.0, 12.0, 5.0) - vec3(0.0, 0.0, 13.0 * rise);
	a.xy += 2.4 * bend;
	b.xy += 5.0 * bend + 5.3;
	c.xy += 10.0 * bend + 9.3;
	float tongues = 0.52 * haze(a) + 0.31 * haze(b) + 0.17 * haze(c);
	float top = max(dot(n, up), 0.0);
	float heat = 1.10 * facing + 2.8 * (tongues - 0.5) - 0.40 * top * top - 0.22 - 0.35 * tint.g * tint.g;
	// It starts at the eye of whoever fires it.
	float alpha = smoothstep(0.12, 0.5, heat) * smoothstep(0.15, 0.70, facing) * smoothstep(0.0, 0.4, level) * smoothstep(100.0, 480.0, -eyePos.z);
	if (alpha < 0.02) discard;
	// Hottest where it leaves the gun.
	heat = 0.55 * facing + 3.4 * (tongues - 0.5) + 0.42 - 0.55 * tint.g;
	heat = 1.0 - exp(-1.6 * max(heat, 0.0));
	vec3 hue = skin / max(max(skin.r, max(skin.g, skin.b)), 0.01);
	vec3 color = pow(hue, vec3(2.2 - 2.1 * heat)) * (0.45 + 0.65 * min(1.5 * heat, 1.0));
	// It shines, so thin flames add more light than they hide (the engine blends it as such).
	return vec4(min(color, 1.0) * pow(alpha, 0.6), alpha);
}

// A soft ball of light or gas: bright inside, fading to nothing at its edge
// and where its skin is black.
vec4 glowing(vec3 skin, vec3 surface, vec3 n, float facing, float amount) {
	float most = max(skin.r, max(skin.g, skin.b));
	float thick = min(most * 2.0, 1.0);
	float alpha = smoothstep(0.08, 0.75, facing) * thick;
	if (alpha < 0.04) discard;
	vec3 color = skin / thick * (0.35 + 0.85 * facing) + vec3(0.35) * pow(facing, 6.0) * skin.g;
	if (surface.b > 0.9) {
		// Smoke or fire: it billows, and thins out as it gets old. What is grey
		// needs light to be seen by. What glows a little less than fully (kit.LASTING)
		// keeps its age for as long as it is there.
		float age = surface.r > 0.965 ? tint.g : 0.42;
		vec3 q = place / 110.0;
		float grey = 1.0 - (most - min(skin.r, min(skin.g, skin.b))) / max(most, 0.01);
		grey = smoothstep(0.5, 0.8, grey);
		float eaten = mix(0.20 + 0.42 * age, 0.34 + 0.22 * age, grey);
		// The coarse half of the billows often tells that nothing is left here.
		vec3 c = q - vec3(0.0, 0.0, 1.5 * age);
		float cloud = 0.5 * haze(c) + 0.27 * haze(c * 2.1 + 3.7);
		if ((cloud + 0.23) * 0.8 + 0.28 * facing <= eaten) discard;
		cloud += 0.15 * haze(c * 4.3 + 9.1) + 0.08 * haze(c * 8.9 + 5.3);
		alpha *= smoothstep(eaten, eaten + 0.26, cloud * 0.8 + 0.28 * facing) * (1.0 - age * age * age);
		if (alpha < 0.02) discard;
		float roll = billows(q * 1.9 + 11.0);
		vec3 smoke = skin * (0.25 + 1.3 * roll) * (0.7 + 0.3 * dot(n, normalize(eyeUp))) * amount;
		float hot = smoothstep(0.35 + 0.5 * age, 0.85 + 0.4 * age, roll * 0.9 + 0.4 * facing);
		vec3 fire = skin * (0.1 + 1.7 * roll) + mix(skin / max(most, 0.1), vec3(1.0), 0.4 * skin.g / max(most, 0.1)) * hot * 0.8; // red stays red, not pink
		color = mix(fire, smoke, grey);
	}
	return vec4(clamp(color, 0.0, 1.0), alpha);
}

// Smoky glass: darker towards its edge, with a broad glare on top and a small glint
// beside it wherever you stand.
vec4 glazed(vec3 skin, vec3 n, vec3 v, float facing, float amount) {
	vec3 up = normalize(eyeUp);
	float above = dot(n, up) * 0.5 + 0.5;
	float glare = max(dot(n, normalize(up * 0.6 + v)), 0.0);
	float glint = max(dot(n, normalize(vec3(0.58, 0.0, 0.0) + v)), 0.0);
	float gleam = (0.75 * pow(glare, 14.0) + 0.7 * pow(glint, 260.0)) * amount;
	float smoke = mix(0.96, 0.25, smoothstep(0.15, 0.85, facing));
	float alpha = clamp(smoke + gleam, 0.0, 1.0);
	return vec4(clamp((skin * amount * (0.4 + 0.6 * above) * smoke + vec3(gleam)) / alpha, 0.0, 1.0), alpha);
}
#endif

void main(void) {
	// Seen edge-on a skin would be read from a small, blurred copy, which mixes in the
	// neighbours on the sheet: go by the short side of what a pixel covers instead.
	vec2 right = dFdx(gl_TexCoord[0].xy), down = dFdy(gl_TexCoord[0].xy);
	float widest = max(max(dot(right, right), dot(down, down)), 1e-12);
	float sharper = clamp(log2(max(abs(right.x * down.y - right.y * down.x) / widest, 0.001)), -6.0, 0.0);
	vec3 skin = texture2D(texture0, gl_TexCoord[0].xy, sharper).rgb;
	vec3 surface = texture2D(texture1, gl_TexCoord[0].xy, sharper).rgb;
	// What a spot is made of is read from the sharpest copy.
	vec3 made = texture2D(texture1, gl_TexCoord[0].xy, -8.0).rgb;
	float here = texture2D(texture1, gl_TexCoord[0].xy).b;
	vec2 h = vec2(texture2D(texture1, gl_TexCoord[0].xy + right).b, texture2D(texture1, gl_TexCoord[0].xy + down).b) - here;
	vec3 across = dFdx(eyePos), along = dFdy(eyePos);

	// Where the skin of a thin wisp runs out, its edge is mixed with what lies beside
	// it, and is still light.
	bool gas = made.r > 0.5 && (made.g > 0.94 || (surface.g > 0.4 && surface.b > 0.78));
	vec3 v = normalize(-eyePos);
	vec3 n = normalize(eyeNormal);
	float blood = bled(rest);
	vec3 restAcross = dFdx(rest), restAlong = dFdy(rest);
	float bloody = smoothstep(0.04, 0.22, blood);
	vec3 shed = mix(woundThin.rgb, woundThick.rgb, smoothstep(0.25, 1.0, blood));
#ifdef CLEAR
	if (!gas && surface.g <= 0.97) discard;
	if (dot(eyeNormal, eyePos) > 0.0) discard; // the far side
	n = rough(n, across, along, h);
	float facing = max(dot(n, v), 0.0);
	float ml = clamp(selfLuminosity + flare - classicDepth, 0.0, 1.0);
	float amount = clamp(light > ml ? light + ml * 0.5 : light * 0.5 + ml, 0.0, 1.0);
	if (gas && tint.a > 0.0) {
		vec4 fire = flames(skin, n, facing, abs(dot(normalize(cross(across, along)), v)));
		show(fire, fire.a);
	}
	else if (gas) show(glowing(skin, surface, n, facing, amount), 1.0);
	else show(mix(glazed(skin, n, v, facing, amount), vec4(shed * amount * (0.35 + 0.75 * facing), 1.0), bloody), 1.0);
}
#else
	if (effect < 0.5 && (surface.g > 0.97 || (gas && (tint.a > 0.5 || made.g > 0.94)))) discard;
	// Too far away to see, or on glass, gas and light: no grain.
	float span = tint.b / GRAIN;
	vec2 at = gl_TexCoord[0].xy * span;
	vec2 apart = max(abs(right), abs(down)) * abs(span);
	float wide = max(apart.x, apart.y), near = 0.0;
	if (effect < 0.5 && surface.g < 0.97) near = (1.0 - smoothstep(0.35, 1.1, wide)) * (1.0 - surface.r) * step(1.0, tint.b);
	// A trace of glow marks human skin, which would look like clay with all of that grain.
	float trace = effect < 0.5 ? smoothstep(0.02, 0.05, made.r) * (1.0 - smoothstep(0.10, 0.16, made.r)) : 0.0;
	float human = trace * smoothstep(0.10, 0.16, made.g) * (1.0 - smoothstep(0.38, 0.48, made.g));
	near *= 1.0 - 0.88 * human;
	h *= 1.0 - 0.8 * human;
	// On something polished it marks a visor or an eye: clean, and not dented by what lies beside it in the skin.
	float clean = trace * smoothstep(0.84, 0.90, made.g);
	near *= 1.0 - clean;
	h *= 1.0 - clean;
	surface.g = mix(surface.g, made.g, clean);
	if (near > 0.0) {
		float polish = smoothstep(0.25, 0.5, surface.g);
		float g = grained(at, polish, wide);
		h += 0.11 * near * vec2(grained(at + right * span, polish, wide) - g, grained(at + down * span, polish, wide) - g);
		g -= 0.5;
		float smudge = speck(at * 0.045 + 7.0) - 0.5;
		skin *= 1.0 + near * (0.34 * g + 0.10 * smudge);
		surface.g = clamp(surface.g + near * (0.25 * g + 0.22 * smudge), 0.0, 0.92);
	}
	skin = mix(skin, shed, bloody);
	surface = mix(surface, vec3(0.0, 0.62, surface.b), bloody);
	if (blood > 0.01) h = mix(h, 0.22 * (vec2(bled(rest + restAcross), bled(rest + restAlong)) - blood), bloody);
	n = rough(n, across, along, h);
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
	vec3 shape = light + ml > 0.0 ? (light * room * roomLight + ml * carried) / (light + ml) : vec3(0.0);
	vec3 hue = light + ml > 0.0 ? (light * roomLight + ml) / (light + ml) : vec3(1.0);
	amount = clamp(amount, 0.0, 1.0);

	vec3 halfway = normalize(mix(key, v, ml / max(light + ml, 0.001)) + v);
	float gloss = surface.g;
	float shine = mirrored(max(dot(n, halfway), 0.0), 0.85 - 0.6 * gloss) * (0.05 + 0.25 * gloss);
	float rim = pow(1.0 - facing, 3.0) * above * (0.12 + 0.5 * gloss);
	vec3 color = skin * amount * shape + (skin * 0.7 + 0.3) * amount * hue * (shine + rim);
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
	color = clamp(color, 0.0, 1.0);
	float alpha = 1.0;
	if (effect > 3.5) {
		// It mirrors the room in its own colour, most at its edges, and lets what lies behind it through.
		vec3 way = reflect(-v, n);
		float mirror = smoothstep(0.30, 0.95, dot(way, up) * 0.5 + 0.5 + 0.35 * (haze(way * 3.0 + eyePos * 0.01) - 0.5));
		float edge = 0.05 + 0.55 * pow(1.0 - facing, 2.5);
		float glint = pow(max(dot(n, halfway), 0.0), 110.0) * 1.3;
		edge *= 1.0 - surface.r;
		color = mix(skin * (amount * (0.45 + 0.65 * above) + 1.3 * surface.r), (0.14 + 0.86 * mirror) * mix(vec3(1.0), skin / max(max(skin.r, skin.g), max(skin.b, 0.01)), 0.65) * amount, edge) + vec3(glint * amount * (1.0 - surface.r));
		color = clamp(color, 0.0, 1.0);
		alpha = clamp(mix(0.40 + 0.95 * edge, 1.0, surface.b) + glint, 0.0, 1.0);
	} else if (effect > 2.5) {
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
	show(vec4(color, alpha), 1.0);
#ifdef FINISHED
	if (effect < 0.5) finish(n, 0.45 * gloss * gloss, skin * (1.0 - surface.r), 1.0);
#endif
}
#endif

)"
