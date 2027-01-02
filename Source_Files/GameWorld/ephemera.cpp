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

#include "ephemera.h"

#include <algorithm>

#ifdef HAVE_OPENGL
#include "OGL_Render.h"
#include "OGL_Setup.h"
#endif

#include "blood.h"
#include "dynamic_limits.h"
#include "interface.h"
#include "lua_script.h"
#include "map.h"
#include "monsters.h"
#include "Random.h"

class ObjectDataPool {
public:
	ObjectDataPool() :
		pool_{get_dynamic_limit(_dynamic_limit_ephemera)},
		first_unused_{NONE} { }
	
	void init();
	void resize(int size) { pool_.resize(size); }

	object_data& get(int16_t object_index) {
		// TODO: settle on bounds checking
		return pool_.at(object_index);
	}

	int size() { return static_cast<int>(pool_.size()); }
	
	int16_t get_unused(); // marks as unused before returning
	void release(int16_t object_index);

private:
	std::vector<object_data> pool_;
	int16_t first_unused_;
};

std::vector<int16_t> polygon_ephemera;
static ObjectDataPool ephemera_pool;

void ObjectDataPool::init()
{
	int size = static_cast<int>(pool_.size());
	if (size)
	{
		for (auto i = 0; i < size - 1; ++i)
		{
			MARK_SLOT_AS_FREE(&pool_[i]);
			pool_[i].next_object = i + 1;
		}
		
		MARK_SLOT_AS_FREE(&pool_[size - 1]);
		pool_[size - 1].next_object = NONE;
		
		first_unused_ = 0;
	}
	else
	{
		first_unused_ = NONE;
	}
}

int16_t ObjectDataPool::get_unused()
{
	int16_t index = NONE;
	if (first_unused_ != NONE)
	{
		index = first_unused_;
		first_unused_ = pool_[index].next_object;
		MARK_SLOT_AS_USED(&pool_[index]);
	}

	return index;
}

void ObjectDataPool::release(int16_t index)
{
	pool_[index].next_object = first_unused_;
	MARK_SLOT_AS_FREE(&pool_[index]);
	first_unused_ = index;
}

void allocate_ephemera_storage(int max_ephemera)
{
	ephemera_pool.resize(max_ephemera);
}

void init_ephemera(int16_t polygon_count)
{
	polygon_ephemera.clear();
	polygon_ephemera.resize(polygon_count, NONE);

	ephemera_pool.init();
	init_blood();
}

int16_t new_ephemera(const world_point3d& location, int16_t polygon_index, shape_descriptor shape, angle facing)
{
	int16_t ephemera_index = NONE;
	
	if (polygon_index != NONE)
	{
		ephemera_index = ephemera_pool.get_unused();
		if (ephemera_index != NONE)
		{
			auto& object = ephemera_pool.get(ephemera_index);
			object.polygon = polygon_index;
			object.location = location;
			object.facing = facing;
			object.flags = 0x8000; // SLOT_IS_USED
			object.next_object = NONE;
			// the renderer does not know how to look up parasitic objects for
			// ephemera
			object.parasitic_object = NONE; 
			object.sound_pitch = FIXED_ONE;
			object.lingering = 0;

			set_ephemera_shape(ephemera_index, shape);

			add_ephemera_to_polygon(ephemera_index, polygon_index);
		}
	}

	return ephemera_index;
}

#ifdef HAVE_OPENGL
static const OGL_ModelData* get_shape_model(shape_descriptor shape)
{
	if (!OGL_IsActive()) return nullptr;	// then sprites are all there is
	short model_sequence;
	return OGL_GetModelData(GET_COLLECTION(GET_DESCRIPTOR_COLLECTION(shape)), GET_DESCRIPTOR_SHAPE(shape), model_sequence);
}
#endif

static int16_t new_lingering_ephemera(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape, angle facing, int16_t sequence, int16_t ticks)
{
	const auto index = new_ephemera(origin, polygon_index, shape, facing);
	if (index != NONE)
	{
		auto object = get_ephemera_data(index);
		object->lingering = 1;
		object->lingering_for = ticks;
		object->lingering_sequence = sequence;
	}
	return index;
}

bool shape_lingers(shape_descriptor shape)
{
#ifdef HAVE_OPENGL
	const auto model = get_shape_model(shape);
	return model && model->LingerTicks > 0;
#else
	return false;
#endif
}

int16_t new_lingering_ephemera(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape)
{
#ifdef HAVE_OPENGL
	if (const auto model = get_shape_model(shape))
	{
		return new_lingering_ephemera(origin, polygon_index, shape, local_random() % NUMBER_OF_ANGLES, model->LingerSequence, model->LingerTicks);
	}
#endif
	return NONE;
}

bool spill_splash(const world_point3d& at, int16_t polygon_index, shape_descriptor shape, bool large)
{
#ifdef HAVE_OPENGL
	const auto model = get_shape_model(shape);
	if (!model || polygon_index == NONE || !model->Blood.Hit) return false;
	splash_up(at, polygon_index, {shape, model->Scale, model->Blood.Stays, true}, large ? model->Blood.Kill : model->Blood.Hit, large);
	return true;
#else
	return false;
#endif
}

void trace_shot(int16_t projectile_index, const world_point3d& from, int16_t polygon_index, const world_point3d& to, shape_descriptor hit, bool own)
{
#ifdef HAVE_OPENGL
	if (const auto model = get_shape_model(hit); model && model->Tracer.Length)
		trace_bullet(projectile_index, from, polygon_index, to, hit, model->Tracer.Length, own);
#endif
}

bool spill_blood(const world_point3d& origin, int16_t polygon_index, shape_descriptor shape, angle facing, bool dying)
{
#ifdef HAVE_OPENGL
	const auto model = get_shape_model(shape);
	if (!model || polygon_index == NONE || !(model->Sparks.Ticks || model->Blood.Hit)) return false;

	if (!dying)
	{
		// The pellets of a shotgun all hit at once; a few of them are blood enough.
		static int32 tick = NONE, count = 0;
		if (tick != dynamic_world->tick_count) count = 0;
		tick = dynamic_world->tick_count;
		if (count++ >= 4) return true;
	}
	if (!dying && model->Tracer.Length) light_hit(origin, polygon_index, shape);
	if (!dying && model->Sparks.Ticks)
		new_lingering_ephemera(origin, polygon_index, shape, facing, model->Sparks.Sequence + local_random() % model->Sparks.Kinds, model->Sparks.Ticks);
	else if (const int strands = dying ? model->Blood.Kill : model->Blood.Hit)
		shed_blood(origin, polygon_index, {shape, model->Scale, model->Blood.Stays}, facing, strands, dying);
	return true;
#else
	return false;
#endif
}

void leave_wound(int16_t object_index, const world_point3d& at, shape_descriptor shape, angle facing, angle elevation)
{
#ifdef HAVE_OPENGL
	const auto object = get_object_data(object_index);
	if (GET_OBJECT_OWNER(object) != _object_is_monster) return;
	const auto monster = get_monster_data(object->permutation);
	const auto model = get_shape_model(shape);
	// Armour holds until the shot that kills.
	if (MONSTER_IS_PLAYER(monster) || !model || !model->Blood.Hit || (model->Sparks.Ticks && !MONSTER_IS_DYING(monster))) return;
	wound_creature(object, {shape, model->Scale, model->Blood.Stays}, at, facing, elevation);
#endif
}

void leave_hole(const world_point3d& from, int16_t polygon_index, const world_point3d& to)
{
#ifdef HAVE_OPENGL
	const auto& wanted = OGL_GetBulletHoles();
	pierce(from, polygon_index, to, wanted.Size, wanted.Most);
#endif
}

void remove_ephemera(int16_t ephemera_index)
{
	remove_ephemera_from_polygon(ephemera_index);
	L_Invalidate_Ephemera(ephemera_index);
	ephemera_pool.release(ephemera_index);
}

object_data* get_ephemera_data(int16_t ephemera_index)
{
	return &ephemera_pool.get(ephemera_index);
}

int16_t get_polygon_ephemera(int16_t polygon_index)
{
	// TODO: settle on bounds checking
	return polygon_ephemera.at(polygon_index);
}

void remove_ephemera_from_polygon(int16_t ephemera_index)
{
	auto& object = ephemera_pool.get(ephemera_index);

	int16_t* p = &polygon_ephemera.at(object.polygon);
	while (*p != ephemera_index) {
		p = &ephemera_pool.get(*p).next_object;
	}

	*p = object.next_object;
	object.polygon = NONE;
}

void add_ephemera_to_polygon(int16_t ephemera_index, int16_t polygon_index)
{
	auto ephemera = get_ephemera_data(ephemera_index);

	ephemera->next_object = polygon_ephemera.at(polygon_index);
	polygon_ephemera.at(polygon_index) = ephemera_index;
	
	ephemera->polygon = polygon_index;
}

extern bool shapes_file_is_m1();

void set_ephemera_shape(int16_t ephemera_index, shape_descriptor shape)
{
	auto ephemera = get_ephemera_data(ephemera_index);
	ephemera->shape = shape;

	auto animation = get_shape_animation_data(shape);
	if (!animation) return;

	if (shapes_file_is_m1() || animation->number_of_views == _unanimated)
	{
		ephemera->sequence = BUILD_SEQUENCE(local_random() % animation->frames_per_view, 0);
	}
	else
	{
		ephemera->sequence = BUILD_SEQUENCE(0, 1);
		ephemera->transfer_mode = _xfer_normal;
		ephemera->transfer_phase = 0;
	}
}

void update_ephemera()
{
	for (auto first_object : polygon_ephemera)
	{
		auto index = first_object;
		while (index != NONE)
		{
			auto object = get_ephemera_data(index);
			if (object->lingering)
			{
				const int16_t next_index = object->next_object;
				if (++object->lingering > object->lingering_for)
				{
					remove_ephemera(index);
				}
				index = next_index;
				continue;
			}
			animate_object(object, NONE);

			const uint16 flags = _obj_last_frame_animated | _ephemera_end_when_animation_loops;
			if ((object->flags & flags) == flags)
			{
				// remove the item
				int16_t next_index = object->next_object;
				remove_ephemera(index);
				index = next_index;
			}
			else
			{
				index = object->next_object;
			}
		}
	}
	update_blood();
}
