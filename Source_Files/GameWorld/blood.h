#ifndef BLOOD_H
#define BLOOD_H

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

	Blood as drops that each fly on their own.

	They leave a wound in strands that draw out and tear, fall, and splatter on
	the wall, floor or ceiling they come to: longer the flatter they hit it. On a
	wall the larger ones run down. A splat stays on the creature where the shot went
	in, for as long as its body is there. All of it is only there to be seen: nothing in
	the game knows of it, it is not saved, and it draws from local_random alone, so
	films and network games stay the same.
*/

#include <cstdint>
#include <vector>

#include "shape_descriptors.h"
#include "world.h"

// Whose blood it is, and how much of it a wound sheds.
struct BloodKind {
	shape_descriptor shape; // of the sprite whose 3D model has this blood in its skin
	float size = 1;         // of the creature
	bool stays = true;      // or is gone when it lands
	bool liquid = false;    // it is no blood but the splash of a liquid, which light comes through
	bool shines = false;    // or the trail of light of a bullet
};

struct BloodVertex {
	float position[3];
	float normal[3];
	float texture[2]; // across: from thick, dark blood to thin, light blood
};

// Blood of one kind in one light.
struct BloodMesh {
	enum Follows : int16_t { nothing, floor, ceiling };

	uint32_t id; // another one as soon as anything in it changes
	shape_descriptor shape;
	int16_t light;
	bool liquid, shines;
	Follows follows;  // what it lies on when that is a platform,
	float height = 0; // which was this high then
	std::vector<BloodVertex> vertices;
	std::vector<uint16_t> triangles;
};

// Where a shot opened a creature's skin. The renderer finds the place on its 3D model
// when it first draws the wound, and paints the blood there.
struct Wound {
	shape_descriptor blood; // as in BloodKind
	float from[3], way[3];  // the shot, as the creature sees it: ahead, to its side and up
	float reach;            // of the splat, in world units
	int32_t born;
	const void* model;      // that the place is on; null until it is found
	float place[3];         // on that model at rest
};
constexpr size_t MOST_WOUNDS = 12; // on one creature; then they grow

struct object_data;
void wound_creature(const object_data* creature, const BloodKind& kind, const world_point3d& at, angle facing, angle elevation);
std::vector<Wound>* wounds_of(const object_data* creature); // null for none
void settle_wound(std::vector<Wound>& wounds, size_t index); // once its place is found: one next to another becomes part of it
float wound_age(const Wound& wound); // in seconds
void forget_wounds(const object_data* creature);

void init_blood();
void update_blood(); // once a tick

// The shot flew towards facing; most blood comes back at whoever fired it. strands: how many leave the wound.
void shed_blood(const world_point3d& wound, int16_t polygon_index, const BloodKind& kind, angle facing, int strands, bool dying);

// Something fell into a liquid: a jet of it, and a crown of strands around that. at: on its surface.
void splash_up(const world_point3d& at, int16_t polygon_index, const BloodKind& kind, int strands, bool large);

// A bullet that the game has no picture of flew this far in this tick, and draws a trail of light. hit: whose skin
// has the light's strip. own: fired by whoever looks, so it comes from the gun and not from the eye.
void trace_bullet(int16_t projectile_index, const world_point3d& from, int16_t polygon_index, const world_point3d& to, shape_descriptor hit, float length, bool own);
// A bullet that flew from here to there left a hole in what it hit. It stays until there are more than most of them.
// size: how far the soot around it reaches. Like blood it is only there to be seen.
void pierce(const world_point3d& from, int16_t polygon_index, const world_point3d& to, float size, size_t most);
const std::vector<BloodMesh>& bullet_holes(int16_t polygon_index); // their texture coordinates are as bullet_hole.frag wants them

// It hit something hard here, and that lights up for a moment.
void light_hit(const world_point3d& at, int16_t polygon_index, shape_descriptor hit);

// What there is to draw in a polygon. fraction: how much of the current tick has passed. What flies right before the eye is left out.
bool blood_in_polygon(int16_t polygon_index);
bool splash_in_polygon(int16_t polygon_index);
const std::vector<BloodMesh>& landed_blood(int16_t polygon_index);
const std::vector<BloodMesh>& flying_blood(int16_t polygon_index, float fraction, const world_point3d& eye, bool liquid); // either the blood or the splashes and trails of light

#endif
