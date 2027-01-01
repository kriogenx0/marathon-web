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
varying vec3 relDir;
varying vec4 vertexColor;
const float zoom = 1.2;
const float pitch_adjust = 0.96;
void main(void) {
	vec3 facev = vec3(cos(yaw), sin(yaw), sin(pitch));
	vec3 relv  = (relDir);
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
	float avg = (color.r + color.g + color.b) / 3.0;
	vec3 intensity = mix(vertexColor.rgb * avg, gl_Fog.color.rgb, fogMix);
	gl_FragColor = vec4(intensity, 1.0);
}


)"
