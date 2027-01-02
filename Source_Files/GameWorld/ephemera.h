#ifndef EPHEMERA_H
#define EPHEMERA_H

/*
	Copyright (C) 2020 and beyond by Gregory Smith
 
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
*/

#include <cstdint>

#include "map.h"
#include "shape_descriptors.h"
#include "world.h"

// object owner flags are unused, so we can re-use them to specify behavior
enum {
	_ephemera_end_when_animation_loops = 0x0004
};

void allocate_ephemera_storage(int max_ephemera);
void init_ephemera(int16_t polygon_count);
int16_t new_ephemera(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape, angle facing);
// Whether the shape's 3D model has something to leave behind, such as smoke.
bool shape_lingers(shape_descriptor shape);
int16_t new_lingering_ephemera(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape);

// What goes up from a liquid in place of a splash's sprite. False if that has no 3D model, for it to show.
bool spill_splash(const world_point3d& at, int16_t polygon_index, shape_descriptor shape, bool large);

// The blood or sparks of a hit, or the blood of the one that kills, if the 3D model of the hit's
// effect has any. facing: the way the shot flew. False if it has none, for the sprite to show.
bool spill_blood(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape, angle facing, bool dying);
// And its splat on the creature that was hit, if that bleeds.
void leave_wound(int16_t object_index, const world_point3d& at, shape_descriptor shape, angle facing, angle elevation);
// A bullet without a picture of its own has flown this far, if the 3D model of its hit has a trail for it.
void trace_shot(int16_t projectile_index, const world_point3d& from, int16_t polygon_index, const world_point3d& to, shape_descriptor hit, bool own);
// A bullet flew this far and hit a wall, floor or ceiling: the hole it left, if there are any.
void leave_hole(const world_point3d& from, int16_t polygon_index, const world_point3d& to);
void remove_ephemera(int16_t ephemera_index);

object_data* get_ephemera_data(int16_t ephemera_index);
int16_t get_polygon_ephemera(int16_t polygon_index);

void remove_ephemera_from_polygon(int16_t ephemera_index);
void add_ephemera_to_polygon(int16_t ephemera_index, int16_t polygon_index);

void set_ephemera_shape(int16_t ephemera_index, shape_descriptor shape);

void note_ephemera_polygon_rendered(int16_t polygon_index);

void update_ephemera();

#endif
