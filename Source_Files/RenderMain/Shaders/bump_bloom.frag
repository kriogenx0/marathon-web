R"(

uniform sampler2D texture0;
uniform sampler2D texture1;
uniform float pulsate;
uniform float wobble;
uniform float glow;
uniform float flare;
uniform float bloomScale;
uniform float bloomShift;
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

void main (void) {
	vec3 texCoords = vec3(gl_TexCoord[0].xy, 0.0);
	vec3 normXY = normalize(viewXY);
	texCoords += vec3(normXY.y * -pulsate, normXY.x * pulsate, 0.0);
	texCoords += vec3(normXY.y * -wobble * texCoords.y, wobble * texCoords.y, 0.0);
	vec3 viewv = normalize(viewDir);
	// No parallax: the material maps are JPEG, with no height channel,
	// and the scanned detail gives the surface its depth instead.
	// Same packing as bump.frag: RG = normal xy, z rebuilt.
	vec2 nxy = texture2D(texture1, texCoords.xy).rg * 2.0 - 1.0;
	vec3 norm = vec3(nxy, sqrt(max(0.0, 1.0 - dot(nxy, nxy))));
	float diffuse = 0.5 + abs(dot(norm, viewv))*0.5;
	if (glow > 0.001) {
		diffuse = 1.0;
	}
	vec4 color = texture2D(texture0, texCoords.xy);
	if (glow > 0.001) { color.a *= levels(texCoords.xy); }
	vec3 intensity = clamp(vertexColor.rgb, glow, 1.0);
	intensity = clamp(intensity * bloomScale + bloomShift, 0.0, 1.0);
#ifdef GAMMA_CORRECTED_BLENDING
	intensity = intensity * intensity; // approximation of pow(intensity, 2.2)
#endif
	float fogFactor = getFogFactor(length(viewDir));
	gl_FragColor = vec4(mix(vec3(0.0, 0.0, 0.0), color.rgb * intensity, fogFactor), vertexColor.a * color.a);
}

)"
