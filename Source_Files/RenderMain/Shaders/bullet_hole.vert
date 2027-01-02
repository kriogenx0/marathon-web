R"(

#define LIES_ON_RAISED_WALLS // the renderer bends it around their shape (holesOn in web/marathon3d-renderer.js)
uniform float depth;
varying vec2 place;
varying vec3 eyePos;
void main(void) {
	gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
	gl_Position.z += depth * gl_Position.z / 65536.0;
	// Bent around a wall's raised parts, it still cuts their edges a little. They don't hide it.
	if (abs(gl_Normal.z) < 0.5) {
		vec4 lifted = gl_ModelViewMatrix * gl_Vertex;
		lifted.z = min(lifted.z + 20.0, -32.0);
		lifted = gl_ProjectionMatrix * lifted;
		gl_Position.z = min(gl_Position.z, lifted.z / lifted.w * gl_Position.w);
	}
#ifndef DISABLE_CLIP_VERTEX
	gl_ClipVertex = gl_ModelViewMatrix * gl_Vertex;
#endif
	eyePos = (gl_ModelViewMatrix * gl_Vertex).xyz;
	place = gl_MultiTexCoord0.xy;
}

)"
