/*
	Light from shots, explosions and muzzle flashes. See ShotLights.h.
*/

#include "ShotLights.h"

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#endif

#include "effects.h"
#include "map.h"
#include "player.h"
#include "projectiles.h"
#include "shape_descriptors.h"
#include "interface.h"

#include <algorithm>
#include <cmath>
#include <map>

namespace {

struct Glow { float reach, r, g, b; };

// How far they light, in world units, and in which colour. What isn't listed gives no light.
const std::map<short, Glow> flying = {
	{_projectile_rocket, {3072, 1.3f, .75f, .3f}},
	{_projectile_juggernaut_rocket, {3072, 1.3f, .75f, .3f}},
	{_projectile_juggernaut_missile, {3072, 1.3f, .75f, .3f}},
	{_projectile_staff_bolt, {2048, .5f, .8f, 1.2f}},
	{_projectile_flamethrower_burst, {2560, .5f, .22f, .06f}},
	{_projectile_compiler_bolt_minor, {2560, .5f, .6f, 1.3f}},
	{_projectile_compiler_bolt_major, {2560, 1.1f, .4f, .9f}},
	{_projectile_alien_weapon, {2048, 1.1f, .55f, .2f}},
	{_projectile_fusion_bolt_minor, {2560, .5f, .7f, 1.3f}},
	{_projectile_fusion_bolt_major, {3584, .7f, .9f, 1.7f}},
	{_projectile_hunter, {2560, .4f, 1.2f, .4f}},
	{_projectile_armageddon_sphere, {3072, 1.2f, .6f, 1.2f}},
	{_projectile_armageddon_electricity, {3072, .7f, .8f, 1.5f}},
	{_projectile_minor_defender, {2048, 1.0f, .8f, .3f}},
	{_projectile_major_defender, {2048, .4f, .7f, 1.2f}},
	{_projectile_minor_hummer, {2048, .4f, 1.0f, .4f}},
	{_projectile_major_hummer, {2048, 1.0f, .5f, .2f}},
	{_projectile_durandal_hummer, {2048, .4f, .6f, 1.1f}},
	{_projectile_lava_yeti, {2560, 1.2f, .45f, .1f}},
};
const std::map<short, Glow> bursting = {
	{_effect_rocket_explosion, {6144, 3.2f, 1.9f, .8f}},
	{_effect_grenade_explosion, {5120, 2.6f, 1.5f, .6f}},
	{_effect_alien_weapon_ricochet, {2048, 1.0f, .5f, .2f}},
	{_effect_flamethrower_burst, {2560, 1.1f, .5f, .15f}},
	{_effect_compiler_bolt_minor_detonation, {3072, .7f, .9f, 1.8f}},
	{_effect_compiler_bolt_major_detonation, {3072, 1.6f, .6f, 1.3f}},
	{_effect_fighter_projectile_detonation, {2560, .7f, 1.0f, 1.6f}},
	{_effect_hunter_projectile_detonation, {3072, .6f, 1.7f, .6f}},
	{_effect_minor_fusion_detonation, {3072, .7f, .9f, 1.8f}},
	{_effect_major_fusion_detonation, {5120, 1.4f, 1.7f, 2.8f}},
	{_effect_minor_defender_detonation, {2560, 1.3f, 1.0f, .4f}},
	{_effect_major_defender_detonation, {2560, .5f, .9f, 1.5f}},
	{_effect_minor_hummer_projectile_detonation, {2560, .5f, 1.3f, .5f}},
	{_effect_major_hummer_projectile_detonation, {2560, 1.3f, .7f, .3f}},
	{_effect_durandal_hummer_projectile_detonation, {2560, .5f, .8f, 1.4f}},
	{_effect_cyborg_projectile_detonation, {4096, 2.0f, 1.2f, .5f}},
	{_effect_minor_fusion_dispersal, {3072, .7f, .9f, 1.8f}},
	{_effect_major_fusion_dispersal, {4096, 1.0f, 1.3f, 2.2f}},
	{_effect_overloaded_fusion_dispersal, {5120, 1.4f, 1.7f, 2.8f}},
	{_effect_lava_yeti_projectile_detonation, {3072, 1.6f, .6f, .15f}},
};

std::vector<ShotLights::Light> lights;
world_point3d eye;

// How far it is to a wall from there, no farther than `reach`.
float to_wall(float x, float y, float z, short polygon_index, float way_x, float way_y, float reach)
{
	short from = NONE;
	for (int step = 0; step < 48; ++step)
	{
		const polygon_data* polygon = get_polygon_data(polygon_index);
		int out = NONE;
		float nearest = reach;
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			if (polygon->line_indexes[i] == from) continue;
			const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
			const float ex = b.x - a.x, ey = b.y - a.y, leaving = way_x * ey - way_y * ex;
			if (leaving <= 1e-6f) continue; // as in TracedLight.cpp
			const float away = ((a.x - x) * ey - (a.y - y) * ex) / leaving;
			if (away < nearest) nearest = std::max(away, 0.f), out = i;
		}
		if (out == NONE) return reach;
		const short beyond = polygon->adjacent_polygon_indexes[out];
		if (beyond == NONE) return nearest;
		const polygon_data* next = get_polygon_data(beyond);
		if (z <= next->floor_height || z >= next->ceiling_height) return nearest;
		from = polygon->line_indexes[out];
		polygon_index = beyond;
	}
	return reach;
}

// How much of a burst is left: its pictures run out as it does.
float left_of(const object_data* object)
{
	const shape_animation_data* animation = get_shape_animation_data(object->shape);
	if (!animation || animation->frames_per_view < 2) return 1;
	const float part = GET_SEQUENCE_FRAME(object->sequence) / float(animation->frames_per_view);
	return (1 - part) * (1 - part);
}

void add(const object_data* object, const Glow& glow, float strength)
{
	if (object->polygon == NONE || OBJECT_IS_INVISIBLE(object) || strength < 0.02f) return;
	const float color[3] = {glow.r * strength, glow.g * strength, glow.b * strength};
	ShotLights::Add(object->location.x, object->location.y, object->location.z, object->polygon, glow.reach, color);
}

// How large they get, in world units, and for how long they and their smoke last, in seconds.
struct Burning { float size, lasts; };
const Burning burning[] = {{0, 0}, {820, 2.2f}, {500, 1.7f}, {0, 0}, {760, 0}};

struct Burst { world_point3d at; ShotLights::Kind kind; float born, seed, seen; };
std::vector<Burst> bursts;            // explosions, until their smoke is gone
std::vector<ShotLights::Fire> fires;  // of this picture
float now = 0;
short level = NONE;
bool gas = false;                     // does the browser draw them?

} // namespace

ShotLights::Kind ShotLights::KindOf(shape_descriptor shape)
{
	if (GET_COLLECTION(GET_DESCRIPTOR_COLLECTION(shape)) != _collection_rocket) return kNone;
	switch (GET_DESCRIPTOR_SHAPE(shape))
	{
		case 1: return kExplosion;
		case 9: return kGrenade;
		case 6: return kFlame;
		case 8: return kBody;
		default: return kNone;
	}
}

bool ShotLights::Burn(const world_point3d& at, Kind kind, float age, float variety)
{
	if (!gas || kind == kNone) return false;
	if (kind == kExplosion || kind == kGrenade)
	{
		for (Burst& burst : bursts)
			if (burst.kind == kind && burst.at.x == at.x && burst.at.y == at.y && burst.at.z == at.z && std::abs(now - age - burst.born) < 4)
			{
				burst.seen = now;
				return true;
			}
		bursts.push_back({at, kind, now - age, std::fmod(at.x * .013f + at.y * .037f + now * .11f, 1.f), now});
		return true;
	}
	// It can be seen through more than one opening.
	for (const Fire& fire : fires)
		if (fire.kind == kind && fire.at[0] == at.x && fire.at[1] == at.y && fire.at[2] == at.z) return true;
	if (kind == kBody)
	{
		const float flicker = 1 + .2f * std::sin(now * 1.7f + variety * 40) * std::sin(now * .9f), light[3] = {1.1f * flicker, .5f * flicker, .15f * flicker};
		world_point2d place = {at.x, at.y};
		const short polygon = world_point_to_polygon_index(&place);
		if (polygon != NONE) Add(at.x, at.y, at.z + 400, polygon, 2800, light);
	}
	// The thrown flame swells as it flies.
	const float size = kind == kFlame ? std::min(95 + 46 * age, 430.f) : burning[kind].size;
	fires.push_back({{float(at.x), float(at.y), float(at.z)}, size, age / TICKS_PER_SECOND, float(kind), variety, 1});
	return true;
}

const std::vector<ShotLights::Fire>& ShotLights::Fires()
{
	for (const Burst& burst : bursts)
		fires.push_back({{float(burst.at.x), float(burst.at.y), float(burst.at.z)}, burning[burst.kind].size, std::max(now - burst.born, 0.f) / TICKS_PER_SECOND, float(burst.kind), std::abs(burst.seed), now - burst.seen < 2 ? 1.f : 0.f});
	const auto far = [](const Fire& fire) { const float x = fire.at[0] - eye.x, y = fire.at[1] - eye.y, z = fire.at[2] - eye.z; return x * x + y * y + z * z; };
	if (fires.size() > size_t(MOST_FIRES))
	{
		std::sort(fires.begin(), fires.end(), [&](const Fire& a, const Fire& b) { return far(a) < far(b); });
		fires.resize(MOST_FIRES);
	}
	return fires;
}

void ShotLights::Begin(const world_point3d& from, float tick)
{
	lights.clear();
	fires.clear();
	eye = from;
	if (level != dynamic_world->current_level_number || tick < now) bursts.clear();
	level = dynamic_world->current_level_number;
	now = tick;
	bursts.erase(std::remove_if(bursts.begin(), bursts.end(), [](const Burst& burst) { return now - burst.born > burning[burst.kind].lasts * TICKS_PER_SECOND; }), bursts.end());
#ifdef __EMSCRIPTEN__
	gas = !current_player->infravision_duration && EM_ASM_INT({ return Module.marathonFire ? 1 : 0; });
#endif
	for (const effect_data& effect : EffectList)
	{
		if (!SLOT_IS_USED(&effect) || effect.delay) continue;
		const auto glow = bursting.find(effect.type);
		if (glow == bursting.end()) continue;
		const object_data* object = get_object_data(effect.object_index);
		add(object, glow->second, left_of(object));
	}
	for (const projectile_data& projectile : ProjectileList)
	{
		if (!SLOT_IS_USED(&projectile)) continue;
		const auto glow = flying.find(projectile.type);
		if (glow != flying.end()) add(get_object_data(projectile.object_index), glow->second, 1);
	}
}

void ShotLights::Add(float x, float y, float z, short polygon_index, float reach, const float color[3])
{
	if (polygon_index == NONE) return;
	const auto much = [](const Light& light) {
		const float dx = light.at[0] - eye.x, dy = light.at[1] - eye.y, far = std::sqrt(dx * dx + dy * dy) + 1024;
		return (light.color[0] + light.color[1] + light.color[2]) * light.reach / far;
	};
	const polygon_data* polygon = get_polygon_data(polygon_index);
	if (polygon->ceiling_height - polygon->floor_height < 64) return;
	// A burst on a surface is a little off it, or it would light nothing of it.
	z = std::clamp(z, polygon->floor_height + 30.f, polygon->ceiling_height - 30.f);
	Light light = {{x, y, z}, reach, {color[0], color[1], color[2]}, {}};
	if (lights.size() >= size_t(MOST))
	{
		const auto least = std::min_element(lights.begin(), lights.end(), [&](const Light& a, const Light& b) { return much(a) < much(b); });
		if (much(*least) >= much(light)) return;
		lights.erase(least);
	}
	for (int i = 0; i < AROUND; ++i)
	{
		const float turn = i * 6.2831853f / AROUND;
		light.walls[i] = to_wall(x, y, z, polygon_index, std::cos(turn), std::sin(turn), reach);
	}
	lights.push_back(light);
}

const std::vector<ShotLights::Light>& ShotLights::All() { return lights; }
