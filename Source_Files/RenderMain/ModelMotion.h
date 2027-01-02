#ifndef MODEL_MOTION_H
#define MODEL_MOTION_H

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

	How a creature's model gets from one action to the next.

	The game switches a creature from one sprite sequence to another between two
	ticks, and turns it at once: a fighter that runs up with its staff on one side
	strikes with it on the other. Sprites jump. A body moves there instead, from how
	it was last seen, bone by bone. Only what is drawn: where the creature is, what it
	does and when stays the game's.
*/

#ifdef HAVE_OPENGL

#include <cstdint>
#include <tuple>
#include <vector>

class OGL_ModelData;
struct object_data;

// How a bone stands to the one that it hangs on.
struct BonePose {
	float turn[4] = {1, 0, 0, 0}; // a quaternion, w first
	float offset[3] = {0, 0, 0};
};

// A moment of a model's animation: sequence, frame, next frame, and how far it is from
// one to the other, in parts of WHOLE_STEP.
using PoseMoment = std::tuple<short, short, short, short>;
constexpr short WHOLE_STEP = 120;

struct ModelMotion {
	struct Shown {
		PoseMoment moment{0, 0, 0, 0};
		std::vector<BonePose> bones; // none if it is just as in that moment
		uint32_t id = 0;             // of the bones, of all that there have been
		float facing = 0;            // in the game's angles
	};
	Shown last, now;  // at the last tick and at this one
	float share = 1;  // how far the picture is from one to the other

	float facing() const;

	const OGL_ModelData* model = nullptr;
	uint16_t variety = 0;            // tells an object from the one that had its place before
	int32_t tick = 0;
	std::vector<BonePose> from;      // what it moves away from
	float passed = 0, takes = 0;     // ticks since it began to, and that it takes; 0 if it has arrived
};

// Once a frame for each creature in view, with what the game has it do. Null if it isn't
// one, such as a lamp. carried: by another object, as a player's legs carry the torso.
const ModelMotion* follow_motion(const object_data* object, OGL_ModelData& model, short sequence, short frame, short next_frame, float mix, short facing, bool carried, int away);

#endif

#endif
