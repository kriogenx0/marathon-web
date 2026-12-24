R"(

varying vec3 eyePos;
varying vec3 eyeNormal;
varying vec3 grain;
varying vec4 surface;
varying vec4 vertexColor;
void main(void) {
	gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
	if (gl_MultiTexCoord0.w > 5.5) gl_Position.z = 0.999 * gl_Position.w; // a glow lies behind the whole gun
	eyePos = (gl_ModelViewMatrix * gl_Vertex).xyz;
	eyeNormal = gl_NormalMatrix * gl_Normal;
	// Muzzle flashes have the position within the flash as their normal.
	grain = gl_MultiTexCoord0.w > 4.5 ? gl_Normal : gl_Vertex.xyz;
	surface = gl_MultiTexCoord0; // metal, gloss, glow, material
	vertexColor = gl_Color;      // colour, ambient occlusion
}

)"
