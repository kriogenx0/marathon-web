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
// Above and below a picture that doesn't repeat, its edge goes on, smoothed
// sideways so that stars there don't become streaks, and soon fades into the
// edge's average colour, so that clouds don't either.
vec4 picture(float u, float v) {
	float low = floor(offsety);
	float inside = clamp(v, low + 0.001, low + 0.999);
	float past = abs(v - inside);
	vec4 edge = texture2D(texture0, vec2(u, repeat > 0.5 ? v : inside));
	if (repeat > 0.5 || past == 0.0)
		return edge;
	float spread = min(past, 0.04) * 0.25;
	vec4 sum = vec4(0.0);
	for (int i = -6; i <= 6; i++)
		sum += texture2D(texture0, vec2(u + float(i) * spread, inside));
	vec4 even = vec4(0.0);
	for (int i = 0; i < 16; i++)
		even += texture2D(texture0, vec2((float(i) + 0.5) / 16.0, inside));
	// Right at the edge these may come from too coarse a copy of the picture,
	// as a pixel beside them takes the other way: a thin line.
	return mix(edge, mix(sum / 13.0, even / 16.0, smoothstep(0.0, 0.2, past)), smoothstep(0.004, 0.02, past));
}
// How far the sky moves down as the player looks up. Past 30 degrees it keeps
// up with the walls.
float rise() {
	return abs(sin(pitch)) < 0.5 ? sin(pitch) * pitch_adjust : tan(pitch) / zoom;
}
void main(void) {
	vec3 facev = vec3(cos(yaw), sin(yaw), sin(pitch));
	vec3 relv  = normalize(relDir);
	float x = relv.x / (relv.z * zoom) + atan(facev.x, facev.y);
	float y = relv.y / (relv.z * zoom) - rise();
	vec4 color = picture(offsetx - x * scalex, offsety - y * scaley);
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
