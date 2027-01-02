#ifndef __TRACED_LIGHT_H
#define __TRACED_LIGHT_H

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

	Light that falls from one surface of a level on another.

	Marathon gives each surface one brightness of its own. Here rays go out from
	points all over a level's walls, floors and ceilings, and what they meet says
	how much light comes in there, and of which colour: lamps and bright rooms
	shed light around them, and what stands in the way casts a shadow.

	That takes too long for the player to wait for, so it is done ahead of time
	(Trace) and kept in a file for each level, a picture of all its surfaces.
	Without that file a level looks as it did.
*/

#include "cseries.h"
#include "world.h"
#include "shape_descriptors.h"

class Shader;

namespace TracedLight {

// Once a frame: gets the light of the level that is being played, if there is any.
void Begin();

// Ready for the surface that is drawn next, whose vertices are at `vertices`, three numbers
// each. `light` and `delta` are its light source and what is added to that. False if nothing
// is known about it. End after it has been drawn.
bool FloorOrCeiling(short polygon_index, bool ceiling, shape_descriptor picture, short light, const float* vertices, int count);
bool Wall(short side_index, shape_descriptor picture, short light, int32 delta, const float* vertices, int count);
void End();

// The light around something that moves, for the shaders' `around`: against how bright its own
// light source makes it (`own`), from six sides, turned by `yaw`; as the eye sees them if `eye`.
// `who` tells it from others, so that the light changes smoothly as it moves. Leaves it as it
// is if nothing is known.
void Around(const void* who, const world_point3d& at, short polygon, float yaw, float own, bool eye, float* around);

}

#endif
