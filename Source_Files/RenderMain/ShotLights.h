#ifndef _SHOT_LIGHTS_H_
#define _SHOT_LIGHTS_H_

/*
	Light from shots, explosions and muzzle flashes, for the browser's renderer
	(web/marathon3d-finish.js), which lights what it has drawn with them.

	Each light also tells how far it is to the nearest wall all around it, at its
	own height, so that walls and door frames cast shadows.
*/

#include "world.h"

#include <vector>

namespace ShotLights {
	constexpr int MOST = 8;
	constexpr int AROUND = 128; // directions, evenly spread from the map's x axis towards its y axis

	struct Light {
		float at[3];     // on the map, in world units
		float reach;     // nothing farther away is lit
		float color[3];
		float walls[AROUND];
	};

	// Starts a picture seen from `eye` with the shots and explosions that are on the map.
	void Begin(const world_point3d& eye);
	// A flash that is part of a model.
	void Add(float x, float y, float z, short polygon, float reach, const float color[3]);
	const std::vector<Light>& All();
}

#endif
