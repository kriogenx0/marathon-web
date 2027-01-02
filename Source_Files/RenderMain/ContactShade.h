#ifndef CONTACT_SHADE_H
#define CONTACT_SHADE_H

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

	The shade where things meet: in the corners of a room, where less of its light
	comes, and under what stands on its floor.

	The game lights each wall, floor and ceiling evenly. That stays; this only takes a
	little light away near where they touch. Nothing in the game knows of it.
*/

#ifdef HAVE_OPENGL

#include "map.h"

class Shader;
class RenderSortPolyClass;

// Once a frame, before anything is drawn.
void BeginContactShade(const RenderSortPolyClass& sorted);

// What bump.frag needs for the corners around a polygon's floor or ceiling, or around a
// wall of it that goes from a to b and stands between two heights.
void ShadeFloorOrCeiling(Shader& shader, short polygon_index, bool ceiling);
void ShadeWall(Shader& shader, short polygon_index, const world_point2d& a, const world_point2d& b, float from, float up_to);
void ShadeNothing(Shader& shader);

// The shadows of what stands on or a little above a polygon's floor, over that.
void RenderShadows(short polygon_index);

#endif

#endif
