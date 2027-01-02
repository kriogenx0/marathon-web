R"(

// The soft shadow under what stands on a floor (ContactShade.cpp).

varying vec3 across; // from -1 to 1 over the shadow, and how dark it is in the middle
varying vec3 eyePos;
uniform float fogMode;

float getFogFactor(float distance) {
	if (fogMode == 0.0) return clamp((gl_Fog.end - distance) / (gl_Fog.end - gl_Fog.start), 0.0, 1.0);
	if (fogMode == 1.0) return clamp(exp(-gl_Fog.density * distance), 0.0, 1.0);
	if (fogMode == 2.0) return clamp(exp(-gl_Fog.density * gl_Fog.density * distance * distance), 0.0, 1.0);
	return 1.0;
}

void main(void) {
	float shade = across.z * (1.0 - smoothstep(0.15, 1.0, length(across.xy)));
	gl_FragColor = vec4(0.0, 0.0, 0.0, shade * getFogFactor(length(eyePos)));
}

)"
