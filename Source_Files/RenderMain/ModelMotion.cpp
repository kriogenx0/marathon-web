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

	How a creature's model gets from one action to the next. See ModelMotion.h.
*/

#include "OGL_Headers.h"

#ifdef HAVE_OPENGL

#include "ModelMotion.h"

#include "interface.h"
#include "LitModels.h"
#include "map.h"
#include "monsters.h"
#include "OGL_Model_Def.h"
#include "OGL_Setup.h"
#include "player.h"

#include <algorithm>
#include <cmath>
#include <unordered_map>

namespace {

// In ticks.
constexpr int UNSEEN = 10;          // so long out of sight, it starts afresh
constexpr int AT_EASE = 6, HIT = 3, FALLING = 4, AT_LEAST = 2;

// In degrees.
constexpr float SAME = 4;           // less than this from one action to the next, and it needn't move there
constexpr float NEXT_STEP = 25;     // as much as it moves by itself from one tick to the next
constexpr float TURNS = 30;         // most in a tick

// Each that is on its way needs a pose of its own for every tick.
constexpr int FAR_AWAY = 12 * WORLD_ONE;
int most_at_once() { return OGL_SavesMemory() ? 6 : 16; }

std::unordered_map<const object_data*, ModelMotion> motions;

float around(float angle) // the short way, in the game's angles
{
	return angle - FULL_CIRCLE * std::floor(angle / FULL_CIRCLE + 0.5f);
}

// How long it may take to get to what it does now. An attack looks as it should when it lands.
float time_to(const object_data* object, const OGL_ModelData& model, short sequence)
{
	const auto until_shot = [&] {
		const shape_animation_data* animation = get_shape_animation_data(object->shape);
		if (!animation) return float(AT_EASE);
		const float whole = animation->frames_per_view * std::max<short>(animation->ticks_per_frame, 1);
		return std::clamp(std::min(animation->key_frame * whole / std::max<short>(animation->frames_per_view, 1), model.Poses->first_flash(model.Model, sequence) * whole), float(AT_LEAST), float(AT_EASE));
	};
	if (GET_OBJECT_OWNER(object) == _object_is_garbage) return FALLING;
	if (GET_OBJECT_OWNER(object) != _object_is_monster) return until_shot();
	const monster_data* monster = get_monster_data(object->permutation);
	if (MONSTER_IS_PLAYER(monster)) return until_shot();
	if (MONSTER_IS_DYING(monster)) return FALLING;
	if (monster->action == _monster_is_being_hit) return HIT;
	return MONSTER_IS_ATTACKING(monster) ? until_shot() : AT_EASE;
}

void forget_unseen(int32_t tick)
{
	static int32_t last = 0;
	if (tick >= last && tick - last < TICKS_PER_SECOND) return;
	last = tick;
	for (auto it = motions.begin(); it != motions.end();)
		if (tick < it->second.tick || tick - it->second.tick > TICKS_PER_SECOND) it = motions.erase(it);
		else ++it;
}

} // namespace

float ModelMotion::facing() const
{
	return last.facing + share * around(now.facing - last.facing);
}

const ModelMotion* follow_motion(const object_data* object, OGL_ModelData& model, short sequence, short frame, short next_frame, float mix, short facing, bool carried, int away)
{
	const int owner = GET_OBJECT_OWNER(object);
	if (!model.Lit || !model.Poses || (!carried && owner != _object_is_monster && owner != _object_is_garbage)) return nullptr;

	const int32_t tick = dynamic_world->tick_count;
	forget_unseen(tick);
	ModelPoses& poses = *model.Poses;
	ModelMotion& motion = motions[object];
	motion.share = std::clamp(get_heartbeat_fraction(), 0.f, 1.f);

	const PoseMoment moment = poses.moment_of(model.Model, sequence, frame, next_frame, mix);
	const int passed = tick - motion.tick;
	if (motion.model != &model || motion.variety != object->variety || passed < 0 || passed > UNSEEN)
	{
		motion.model = &model;
		motion.variety = object->variety;
		motion.tick = tick;
		motion.takes = 0;
		motion.now = {moment, {}, 0, float(facing)};
		motion.last = motion.now;
		return &motion;
	}
	if (!passed)
	{
		// In the picture that the game's menu covers, or from a film, it may still change.
		if (!motion.takes) motion.now.moment = moment;
		return &motion;
	}
	motion.tick = tick;
	motion.last = std::move(motion.now);
	motion.now = {moment, {}, 0, 0};

	// Does it go on with what it did, or start over, or do something else?
	static std::vector<BonePose> before, after;
	static int32_t counted = 0;
	static int on_their_way = 0;
	if (counted != tick) counted = tick, on_their_way = 0;
	const auto [old_sequence, old_frame, old_next, old_step] = motion.last.moment;
	const auto [new_sequence, new_frame, new_next, new_step] = moment;
	const bool goes_on = old_sequence == new_sequence && new_frame * WHOLE_STEP + new_step >= old_frame * WHOLE_STEP + old_step;
	poses.find_bones(model.Model, moment, after);
	if (!goes_on)
	{
		poses.find_bones(model.Model, motion.last.moment, before);
		if (poses.apart(before, after) > (old_sequence == new_sequence ? NEXT_STEP : SAME))
		{
			motion.from = motion.last.bones.empty() ? before : motion.last.bones;
			motion.passed = 0;
			motion.takes = time_to(object, model, new_sequence);
		}
	}
	if (motion.takes > 0)
	{
		motion.passed += passed;
		const float along = motion.passed / motion.takes;
		if (along >= 1 || away > FAR_AWAY || ++on_their_way > most_at_once())
			motion.takes = 0;
		else
		{
			static uint32_t ids = 0;
			motion.now.id = ++ids;
			poses.blend(motion.from, after, along * along * (3 - 2 * along), motion.now.bones);
		}
	}

	// It turns as a body can, but a player's goes where the player looks.
	const float turns = around(facing - motion.last.facing);
	const bool turns_itself = owner == _object_is_monster && !MONSTER_IS_PLAYER(get_monster_data(object->permutation));
	float turned = 0;
	if (turns_itself || owner == _object_is_garbage)
		for (int k = 0; k < passed; ++k) turned += std::clamp((turns - turned) * 0.4f, -TURNS * FULL_CIRCLE / 360, TURNS * FULL_CIRCLE / 360);
	else turned = turns;
	motion.now.facing = motion.last.facing + (std::fabs(turns - turned) < 0.5f ? turns : turned);
	motion.now.facing -= FULL_CIRCLE * std::floor(motion.now.facing / FULL_CIRCLE);
	return &motion;
}

#endif
