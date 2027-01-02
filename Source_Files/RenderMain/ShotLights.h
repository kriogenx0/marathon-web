#ifndef _SHOT_LIGHTS_H_
#define _SHOT_LIGHTS_H_

/*
	Light from shots, explosions and muzzle flashes, for the browser's renderer
	(web/marathon3d-finish.js), which lights what it has drawn with them.

	Each light also tells how far it is to the nearest wall all around it, at its
	own height, so that walls and door frames cast shadows.
*/

#include "world.h"
#include "shape_descriptors.h"

#include <vector>

namespace ShotLights {
	constexpr int MOST = 8;
	constexpr int MOST_FIRES = 12;
	constexpr int AROUND = 128; // directions, evenly spread from the map's x axis towards its y axis

	struct Light {
		float at[3];     // on the map, in world units
		float reach;     // nothing farther away is lit
		float color[3];
		float walls[AROUND];
	};

	// Fire that the browser's finish draws as burning gas, in place of its model.
	enum Kind { kNone, kExplosion, kGrenade, kFlame, kBody };
	struct Fire {
		float at[3];  // the middle, or where a burning body's feet are
		float size;
		float age;    // seconds
		float kind;
		float seed;   // 0 to 1
		float fresh;  // 0: its model is gone, and its smoke drifts away
	};
	Kind KindOf(shape_descriptor shape);
	// True if the browser draws it. age: in ticks.
	bool Burn(const world_point3d& at, Kind kind, float age, float variety);
	const std::vector<Fire>& Fires();

	// Starts a picture seen from `eye` with the shots and explosions that are on the map. now: in ticks.
	void Begin(const world_point3d& eye, float now);
	// A flash that is part of a model.
	void Add(float x, float y, float z, short polygon, float reach, const float color[3]);
	const std::vector<Light>& All();
}

#endif
