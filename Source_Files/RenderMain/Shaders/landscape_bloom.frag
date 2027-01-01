R"(

uniform sampler2D texture0;
uniform float fogMix;
uniform float scalex;
uniform float scaley;
uniform float offsetx;
uniform float offsety;
uniform float yaw;
uniform float pitch;
uniform float repeat;	// 1 if the picture repeats up and down
uniform float bloomScale;
varying vec3 relDir;
varying vec4 vertexColor;
const float zoom = 1.205;
const float pitch_adjust = 0.955;
void main(void) {
	vec3 facev = vec3(cos(yaw), sin(yaw), sin(pitch));
	vec3 relv  = normalize(relDir);
	float x = relv.x / (relv.z * zoom) + atan(facev.x, facev.y);
	float y = relv.y / (relv.z * zoom) - (facev.z * pitch_adjust);
	float v = offsety - y * scaley;
	if (repeat < 0.5) {
		// past the picture's top or bottom edge, go back into it: the
		// browser's OpenGL has no mirrored wrapping
		v = abs(v - floor(offsety));
		v = clamp(1.0 - abs(1.0 - v), 0.001, 0.999);
	}
	vec4 color = texture2D(texture0, vec2(offsetx - x * scalex, v));
	float intensity = clamp(bloomScale, 0.0, 1.0);

#ifdef GAMMA_CORRECTED_BLENDING
	//intensity = intensity * intensity;
	color.rgb = (color.rgb - 0.01) * 1.01;
#else
	color.rgb = (color.rgb - 0.1) * 1.11;
#endif
	gl_FragColor = vec4(color.rgb * intensity * (1.0 - fogMix), 1.0);
}

)"
