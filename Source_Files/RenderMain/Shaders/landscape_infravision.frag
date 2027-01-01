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
// Above and below a picture that doesn't repeat, its edge goes on, smoothed
// sideways so that stars there don't become streaks.
vec4 picture(float u, float v) {
	float low = floor(offsety);
	float inside = clamp(v, low + 0.001, low + 0.999);
	float past = abs(v - inside);
	if (repeat > 0.5 || past == 0.0)
		return texture2D(texture0, vec2(u, v));
	float spread = min(past, 0.04) * 0.25;
	vec4 sum = vec4(0.0);
	for (int i = -6; i <= 6; i++)
		sum += texture2D(texture0, vec2(u + float(i) * spread, inside));
	return sum / 13.0;
}
void main(void) {
	vec3 facev = vec3(cos(yaw), sin(yaw), sin(pitch));
	vec3 relv  = (relDir);
	float x = relv.x / (relv.z * zoom) + atan(facev.x, facev.y);
	float y = relv.y / (relv.z * zoom) - (facev.z * pitch_adjust);
	vec4 color = picture(offsetx - x * scalex, offsety - y * scaley);
	float avg = (color.r + color.g + color.b) / 3.0;
	vec3 intensity = mix(vertexColor.rgb * avg, gl_Fog.color.rgb, fogMix);
	gl_FragColor = vec4(intensity, 1.0);
}


)"
