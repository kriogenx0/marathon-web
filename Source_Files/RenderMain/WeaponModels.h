#ifndef _WEAPON_MODELS_
#define _WEAPON_MODELS_
/*

	This program is free software; you can redistribute it and/or modify
	it under the terms of the GNU General Public License as published by
	the Free Software Foundation; either version 3 of the License, or
	(at your option) any later version.

	This program is distributed in the hope that it will be useful,
	but WITHOUT ANY WARRANTY; without even the implied warranty of
	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
	GNU General Public License for more details.

	This license is contained in the file "COPYING",
	which is included with this source code; it is available online at
	http://www.gnu.org/licenses/gpl.html

	3D models for the weapons in the player's hands (shader renderer only).
	MML <opengl><weapon_model> elements say which weapon sequences have a model
	and how its parts move; the others keep their sprites. The model files are
	built by tools/weapons3d.
*/

#ifdef HAVE_OPENGL

class InfoTree;
struct rectangle_definition;
struct view_data;
struct weapon_display_information;

// How the renderer wants a weapon lit
struct WeaponModelLighting {
	float room;            // light in the player's polygon, 0 to 1
	float flare;           // extra light from firing, 0 to 1
	float self_luminosity; // light the player always has, 0 to 1
	bool glow_pass;        // only what glows
};

// Call before drawing the weapons of a frame.
void BeginWeaponModels();

// Draws one of the weapons (or shell casings) from get_weapon_display_information();
// slot is its number there. False if it has no model: draw the sprite.
bool RenderWeaponModel(const view_data& view, const weapon_display_information& display,
	const rectangle_definition& rect, short slot, const WeaponModelLighting& lighting);

// Forget what lives in the OpenGL context.
void UnloadWeaponModels();

void parse_mml_opengl_weapon_model(const InfoTree& root);
void reset_mml_opengl_weapon_models();

#endif

#endif
