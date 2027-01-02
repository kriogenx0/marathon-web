R"(

uniform sampler2D texture0;
uniform sampler2D texture1;
uniform sampler2D texture2; // the light that falls here from elsewhere (TracedLight.cpp)
uniform float pulsate;
uniform float wobble;
uniform float glow;
uniform float flare;
uniform float selfLuminosity;
uniform float fogMode;
uniform float time;     // seconds, starting again every 64
uniform float repeat;   // how many bars of the glow picture rise and fall, if any
uniform vec4 tint;      // the box they fill: left, top, right, bottom

// 0 where a bar doesn't reach now.
float levels(vec2 at) {
	if (repeat < 0.5) { return 1.0; }
	vec2 p = (fract(at) - tint.xy) / (tint.zw - tint.xy);
	if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0) { return 1.0; }
	float bar = floor(p.x * repeat);
	float turn = time * 6.28318 / 64.0;     // whole turns in 64 seconds, so it never jumps
	float level = 0.56 + 0.24 * sin(turn * (19.0 + mod(bar * 5.0, 7.0)) + bar * 2.1)
		+ 0.18 * sin(turn * (43.0 + mod(bar * 3.0, 11.0)) + bar * 4.7);
	return step(1.0 - level, p.y);
}
varying vec3 place;
// The corners around (ContactShade.cpp). The names are other shaders', so that the
// browser's renderer needs no new ones.
uniform vec4 flashAt;    // the heights of the floor and the ceiling, how many edges follow, and how deep the shade is
uniform vec4 wounds[12]; // walls nearby, from xy to zw; what x has after the point is how much each counts

const float REACH = 460.8; // world units, as in ContactShade.cpp

float nearness(float away) {
	float part = clamp(1.0 - away / REACH, 0.0, 1.0);
	return part * part;
}

// How much of the room's light comes here: less in its corners.
float openness(void) {
	if (flashAt.w <= 0.0) return 1.0;
	float closed = nearness(place.z - flashAt.x) + nearness(flashAt.y - place.z);
	for (int i = 0; i < 12; ++i) {
		if (float(i) >= flashAt.z) break;
		vec4 edge = wounds[i];
		float x = floor(edge.x);
		vec2 a = vec2(x, edge.y) - place.xy, b = edge.zw - place.xy;
		// A wall counts by how far round it goes, so one in several pieces is as dark as one in one.
		float turned = abs(a.x * b.y - a.y * b.x);
		float away = turned / max(length(b - a), 1.0);
		if (away < REACH) closed += (edge.x - x) * nearness(away) * atan(max(turned, 0.01), dot(a, b)) * 0.63662;
	}
	return exp(-flashAt.w * closed);
}

varying vec4 traced;
const float OWN = 0.45; // how much of a surface's own light is left: the rest is BOUNCE in TracedLight.cpp

// What falls here from all around. Its own light source may be brighter or darker than usual now.
vec3 traced_light(float now) {
	vec4 kept = texture2D(texture2, traced.xy);
	float own = min(now / traced.z, 4.0);
	vec3 falls = kept.rgb * kept.rgb * 4.0;
	return falls * falls * mix(1.0, own * own, kept.a);
}

const float PAINTED = 0.65; // how much of the traced light follows the surface's own, so that shadows painted into a map stay

// Squares of brightness add up, as light does.
vec3 with_traced_light(vec3 own, float now) {
	vec3 falls = traced_light(now);
	float bright = dot(own, own) / 3.0 * (1.0 - OWN);
	return sqrt(own * own * OWN + falls * mix(1.0, bright / max(dot(falls, vec3(1.0 / 3.0)), 0.0001), PAINTED));
}

#ifdef FINISHED // for the browser's finish of the whole picture (web/marathon3d-finish.js)
varying vec3 eyeAcross;
varying vec3 eyeUpward;
varying vec3 eyeOut;
varying float level_;

// How deep the joints and dents in a wall are, in tiles.
const float DEEP = 0.015;

// Where the eye meets the wall, whose joints lie deeper than its face. The renderer puts the
// height in the map's alpha.
vec2 into_relief(vec2 at, vec3 toEye) {
	// How the picture lies on the wall, from one pixel to the next.
	vec3 across = dFdx(place), along = dFdy(place);
	vec2 acrossAt = dFdx(at), alongAt = dFdy(at);
	float turned = acrossAt.x * alongAt.y - acrossAt.y * alongAt.x;
	float far = length(toEye);
	float deep = DEEP * relief * (1.0 - smoothstep(3000.0, 7000.0, far));
	if (abs(turned) < 1e-12 || deep < 0.001) return at;
	vec3 x = (across * alongAt.y - along * acrossAt.y) / turned, y = (along * acrossAt.x - across * alongAt.x) / turned;
	vec3 look = normalize(place - eyeAt);
	float steep = max(abs(dot(look, normalize(cross(x, y)))), 0.22);
	vec2 move = vec2(dot(look, x) / dot(x, x), dot(look, y) / dot(y, y)) * length(x) * deep / steep;
	float lod = max(0.0, 0.5 * log2(max(dot(acrossAt, acrossAt), dot(alongAt, alongAt)) * 1048576.0));
	const int STEPS = 20;
	float before = 0.0, last = 1.0 - textureLod(texture1, at, lod).a;
	for (int i = 1; i <= STEPS; ++i) {
		float t = float(i) / float(STEPS), down = 1.0 - textureLod(texture1, at + move * t, lod).a;
		if (down <= t) {
			float a = last - before, b = t - down;
			return at + move * mix(before, t, a / max(a + b, 0.0001));
		}
		before = t, last = down;
	}
	return at + move;
}
#endif
#ifdef RAISED
float boxHeight(vec2 p, float lod) {
	// Mostly flat on top and at the bottom, as plates are, with steep sides in between.
	float high = textureLod(texture1, (uTexMat[0] * vec4(boxUv + boxUvAlong * p.x + boxUvUp * p.y, 0.0, 1.0)).xy, max(lod, 1.5)).a;
	return mix(high, smoothstep(0.22, 0.62, high), 0.85) * boxHigh;
}
// Where the ray from the eye meets the raised wall: along it, upward, out of it. Without that, nothing is drawn.
vec3 into_box(float lod) {
	vec3 from = place - boxAt, look = normalize(place - eyeAt);
	vec3 p = vec3(dot(from, boxAlong), from.z, dot(from, boxOut)), way = vec3(dot(look, boxAlong), look.z, dot(look, boxOut));
	p.z = min(p.z, boxHigh);
	float end = way.z < -1e-5 ? -p.z / way.z : 1e6;
	bool meets = way.z < -1e-5;
	vec2 leaves = vec2(abs(way.x) < 1e-6 ? 1e6 : ((way.x > 0.0 ? boxEnds.y : boxEnds.x) - p.x) / way.x,
		abs(way.y) < 1e-6 ? 1e6 : ((way.y > 0.0 ? boxEnds.w : boxEnds.z) - p.y) / way.y);
	float out_ = max(min(leaves.x, leaves.y), 0.0);
	if (out_ < end) { end = out_; meets = false; }
	float steps = clamp(ceil(end / 9.0), 12.0, 48.0), before = 0.0;
	for (float i = 0.0; i <= steps; ++i) {
		float t = end * i / steps;
		vec3 at = p + way * t;
		if (at.z <= boxHeight(at.xy, lod)) {
			float after = t;
			for (int k = 0; k < 6 && i > 0.0; ++k) {
				float middle = (before + after) * 0.5;
				at = p + way * middle;
				if (at.z <= boxHeight(at.xy, lod)) after = middle; else before = middle;
			}
			return p + way * after;
		}
		before = t;
	}
	if (!meets) discard;
	return p + way * end;
}
// How much of the light from above comes past the raised parts.
float box_shade(vec3 at, float lod) {
	vec3 way = normalize(vec3(0.25, 0.9, 0.75));
	float far = (boxHigh - at.z) / way.z, open = 1.0;
	for (int k = 1; k <= 10; ++k) {
		vec3 p = at + way * far * float(k) / 10.0;
		if (p.y > boxEnds.w) break;
		open = min(open, 1.0 - clamp((boxHeight(p.xy, lod) - p.z) / (boxHigh * 0.22), 0.0, 1.0));
	}
	return open;
}
#endif
varying vec3 viewXY;
varying vec3 viewDir;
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

// Smooth value noise over the wall's world-aligned texture coordinates,
// a few tiles across, to vary colour and roughness between repeats.
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float macroNoise(vec2 uv) {
	vec2 p = uv * 0.37;
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash(i), b = hash(i + vec2(1.0, 0.0));
	float c = hash(i + vec2(0.0, 1.0)), e = hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, e, f.x), f.y);
}

void main (void) {
	vec3 texCoords = vec3(gl_TexCoord[0].xy, 0.0);
	vec3 normXY = normalize(viewXY);
	texCoords += vec3(normXY.y * -pulsate, normXY.x * pulsate, 0.0);
	texCoords += vec3(normXY.y * -wobble * texCoords.y, wobble * texCoords.y, 0.0);
	float mlFactor = clamp(selfLuminosity + flare - (length(viewDir)/8192.0), 0.0, 1.0);
	vec3 intensity;
	if (vertexColor.r > mlFactor) {
		intensity = vertexColor.rgb + (mlFactor * 0.5); }
	else {
		intensity = (vertexColor.rgb * 0.5) + mlFactor; }
	vec3 viewv = normalize(viewDir);
	// No parallax: the material maps are JPEG, with no height channel,
	// and the scanned detail gives the surface its depth instead.
	// Material map (tools/texture-upscale/make_material_maps.py):
	// RG = tangent normal xy, B = roughness, A = height. Lit like a real
	// surface by the player's own light: diffuse falloff with angle plus a
	// rough-metal highlight, both scaled by the room's light so dark areas
	// stay dark, and a slow world-scale variation so tiles don't repeat.
#ifdef FINISHED
	// The size of a pixel is the flat wall's: at the edge of a joint the place jumps, which would
	// pick far too small a picture there and make the edge ragged.
	vec2 pixelX = dFdx(texCoords.xy), pixelY = dFdy(texCoords.xy);
#ifdef RAISED
	// The box's sides have no picture of their own to go by: a pixel is as large there as it is far away.
	float pixel = min(length(dFdx(place)), length(dFdy(place)));
	vec3 faces = normalize(cross(dFdx(place), dFdy(place)));
	if (abs(dot(faces, boxOut)) < 0.5) { pixelX = boxUvAlong * pixel; pixelY = boxUvUp * pixel; }
	float lod = max(0.0, 0.5 * log2(min(dot(pixelX, pixelX), dot(pixelY, pixelY)) * 1048576.0));
	vec3 inBox = into_box(lod);
	vec3 met = boxAt + boxAlong * inBox.x + vec3(0.0, 0.0, inBox.y) + boxOut * inBox.z;
	vec4 seen = uP * uMV * vec4(met, 1.0);
	gl_FragDepth = seen.z / seen.w * 0.5 + 0.5;
	texCoords.xy = (uTexMat[0] * vec4(boxUv + boxUvAlong * inBox.x + boxUvUp * inBox.y, 0.0, 1.0)).xy;
	float raisedShade = mix(0.35, 1.0, box_shade(inBox, lod)) * mix(0.72, 1.0, inBox.z / boxHigh);
#else
	if (relief > 0.0 && glow <= 0.001) { texCoords.xy = into_relief(texCoords.xy, viewDir); }
#endif
	vec4 mat = textureGrad(texture1, texCoords.xy, pixelX, pixelY);
#else
	vec4 mat = texture2D(texture1, texCoords.xy);
#endif
	vec2 nxy = mat.rg * 2.0 - 1.0;
	vec3 norm = vec3(nxy, sqrt(max(0.0, 1.0 - dot(nxy, nxy))));
	float macro = macroNoise(gl_TexCoord[0].xy);
	float rough = clamp(mat.b + (macro - 0.5) * 0.25, 0.08, 1.0);
	float ndv = max(dot(norm, viewv), 0.0);
	// Key light from above the wall (the textures' top, where the ceiling
	// fixtures are), in the normal map's own space: relief catches light
	// on its upper faces and falls into shadow below, as the painted
	// shading used to fake. Flat surfaces keep the room's brightness.
	vec3 key = vec3(0.0, 0.55, 0.835);
	float diffuse = 0.25 + 0.95 * max(dot(norm, key), 0.0);
#ifdef FINISHED
	vec4 color = textureGrad(texture0, texCoords.xy, pixelX, pixelY);
#else
	vec4 color = texture2D(texture0, texCoords.xy);
#endif
#ifdef RAISED
	diffuse *= raisedShade;
#endif
	if (glow > 0.001) { color.a *= levels(texCoords.xy); }
	color.rgb *= 0.92 + macro * 0.16;
	// GGX with the light at the eye: half vector = view vector.
	float a2 = rough * rough * rough * rough;
	float d = ndv * ndv * (a2 - 1.0) + 1.0;
	float ggx = a2 / (3.14159 * d * d);
	float metal = clamp(1.0 - 4.0 * (max(color.r, max(color.g, color.b)) - min(color.r, min(color.g, color.b))), 0.0, 1.0);
	vec3 f0 = mix(vec3(0.04), color.rgb, metal * 0.6);
	vec3 kh = normalize(key + viewv);
	float ndh = max(dot(norm, kh), 0.0);
	float dk = ndh * ndh * (a2 - 1.0) + 1.0;
	vec3 spec = f0 * (min(ggx, 8.0) * 0.12 + min(a2 / (3.14159 * dk * dk), 8.0) * 0.10 * max(dot(norm, key), 0.0));
	if (glow > 0.001) {
		diffuse = 1.0;
		spec = vec3(0.0);
	}
	else {
		// What shines itself is not darker in a corner.
		float shines = smoothstep(0.75, 1.0, max(color.r, max(color.g, color.b)));
		if (traced.z > 0.001) { intensity = mix(with_traced_light(intensity, vertexColor.r), intensity, shines); }
		intensity *= mix(openness(), 1.0, shines);
	}
	vec3 light = clamp(intensity, glow, 1.0);
	intensity = clamp(intensity * diffuse, glow, 1.0);
#ifdef GAMMA_CORRECTED_BLENDING
	intensity = intensity * intensity; // approximation of pow(intensity, 2.2)
#endif
	float fogFactor = getFogFactor(length(viewDir));
	vec3 lit = color.rgb * intensity + spec * light * light;
	gl_FragColor = vec4(mix(gl_Fog.color.rgb, lit, fogFactor), vertexColor.a * color.a);
#ifdef FINISHED
	if (glow <= 0.001) {
		vec3 out_ = normalize(eyeAcross) * norm.x + normalize(eyeUpward) * norm.y + normalize(eyeOut) * norm.z;
		// What is polished mirrors the room, and worn floors are smoother than walls.
		float polish = clamp(1.15 - rough, 0.0, 1.0);
		polish = min(polish * polish * (0.35 + 0.65 * metal), 0.35);
		// Feet have polished the floors, more in some places.
		if (level_ > 0.5) { polish = max(polish, (0.45 + 0.7 * macro) * smoothstep(1.1, 0.4, rough)); }
		// A lamp is brighter than white.
		float lamp = clamp(traced.w - 1.0, 0.0, 1.0) * smoothstep(0.12, 0.45, max(color.r, max(color.g, color.b)));
		gl_FragColor.rgb += color.rgb * light * lamp * 1.1 * fogFactor;
		polish *= 1.0 - lamp;
		finish(normalize(out_), polish, color.rgb * diffuse, gl_FragColor.a);
	}
#endif
}

)"
