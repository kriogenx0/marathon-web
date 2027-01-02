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

	Light that falls from one surface of a level on another. See TracedLight.h.
*/

#include "OGL_Headers.h"

#ifdef HAVE_OPENGL

#include "TracedLight.h"

#include "collection_definition.h"
#include "interface.h"
#include "lightsource.h"
#include "map.h"
#include "media.h"
#include "platforms.h"
#include "render.h"
#include "textures.h"

#include <SDL_image.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <map>
#include <string>
#include <vector>
#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#include "page.h"
#endif
#include "GLCapture.h" // browser: the three.js renderer records these draws

extern rgb_color_value* get_collection_colors(short collection_index, short clut_number, int& num_colors);

namespace {

constexpr float TEXEL = WORLD_ONE / 8.f; // how far apart the points are
constexpr int WIDE = 1024;               // of the picture
constexpr int TALLEST = 4096;
constexpr int MOST_ACROSS = 256;         // of one surface; larger ones have their points farther apart
constexpr int RAYS = 192;                // from each point
constexpr float USUAL = 0.13f;           // the share of light that Marathon's surfaces give back, on average
constexpr float LAMP = 20.f;             // how much light a lamp sheds, for how bright its picture is
constexpr float SKY = 3.5f;
constexpr float LIQUID = 2.5f;           // how much more than a wall a liquid sheds
constexpr float BOUNCE = 0.55f;          // and everything else: as much as bump.frag takes off a surface's own
constexpr float GREY = 0.15f;            // how much of the colour is lost
constexpr float BRIGHTEST = 4.f;         // what the picture can hold

// A rectangle of the picture, and the part of the level it shows: from..to, along x and y for
// floors and ceilings, and along the wall and up for walls.
struct Patch {
	short x = 0, y = 0, across = 0, down = 0;
	float from[2] = {0, 0}, to[2] = {0, 0};
};

struct Rgb {
	float r = 0, g = 0, b = 0;
	void add(const Rgb& c, float k) { r += c.r * k, g += c.g * k, b += c.b * k; }
};

int level = NONE;
int tall = 0;
std::vector<Patch> floors, ceilings, walls; // by polygon, polygon and side
GLuint texture = 0;

bool is_sky(int16 mode) { return mode == _xfer_landscape || mode == _xfer_big_landscape; }

bool by_now = false; // go by what the lights do now

// How bright a light is when the level starts, whatever it does just now.
float usual_intensity(short index)
{
	if (by_now && index != NONE) return std::clamp(get_light_intensity(index) / float(FIXED_ONE), 0.f, 1.f);
	const light_data* light = index == NONE ? nullptr : get_light_data(index);
	if (!light) return 1;
	const static_light_data& data = light->static_data;
	const bool on = LIGHT_IS_INITIALLY_ACTIVE(&data);
	const _fixed sum = on ? data.primary_active.intensity + data.secondary_active.intensity : data.primary_inactive.intensity + data.secondary_inactive.intensity;
	return std::clamp(sum / 2.f / FIXED_ONE, 0.f, 1.f);
}

float usual_intensity(short index, int32 delta)
{
	return std::clamp(usual_intensity(index) + delta / float(FIXED_ONE), 0.02f, 1.f);
}

// The lowest floor and the highest ceiling that a polygon ever has.
void reach_of(const polygon_data* polygon, float& low, float& high)
{
	low = polygon->floor_height, high = polygon->ceiling_height;
	if (polygon->type != _polygon_is_platform) return;
	const platform_data* platform = get_platform_data(polygon->permutation);
	if (!platform) return;
	low = std::min({low, float(platform->minimum_floor_height), float(platform->minimum_ceiling_height)});
	high = std::max({high, float(platform->maximum_ceiling_height), float(platform->maximum_floor_height)});
}

// Gives every surface its place in the picture. Depends on the map alone, so that the file
// holds nothing but the picture.
void lay_out()
{
	floors.assign(dynamic_world->polygon_count, {});
	ceilings.assign(dynamic_world->polygon_count, {});
	walls.assign(dynamic_world->side_count, {});
	std::vector<Patch*> all;
	const auto sized = [&](Patch& patch) {
		const auto points = [](float length) { return short(std::clamp(int(std::ceil(length / TEXEL)) + 1, 2, MOST_ACROSS)); };
		patch.across = points(patch.to[0] - patch.from[0]);
		patch.down = points(patch.to[1] - patch.from[1]);
		all.push_back(&patch);
	};
	for (short p = 0; p < dynamic_world->polygon_count; ++p)
	{
		const polygon_data* polygon = get_polygon_data(p);
		if (POLYGON_IS_DETACHED(polygon) || polygon->vertex_count < 3) continue;
		Patch flat;
		flat.from[0] = flat.from[1] = 1e6f, flat.to[0] = flat.to[1] = -1e6f;
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			const world_point2d& v = get_endpoint_data(polygon->endpoint_indexes[i])->vertex;
			flat.from[0] = std::min(flat.from[0], float(v.x)), flat.to[0] = std::max(flat.to[0], float(v.x));
			flat.from[1] = std::min(flat.from[1], float(v.y)), flat.to[1] = std::max(flat.to[1], float(v.y));
		}
		if (!is_sky(polygon->floor_transfer_mode)) sized(floors[p] = flat);
		if (!is_sky(polygon->ceiling_transfer_mode)) sized(ceilings[p] = flat);
		float low, high;
		reach_of(polygon, low, high);
		if (high <= low) continue;
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			const short side = polygon->side_indexes[i];
			if (side == NONE) continue;
			walls[side].to[0] = std::max<float>(get_line_data(polygon->line_indexes[i])->length, 1);
			walls[side].from[1] = low, walls[side].to[1] = high;
			sized(walls[side]);
		}
	}
	std::stable_sort(all.begin(), all.end(), [](const Patch* a, const Patch* b) { return a->down > b->down; });
	int x = 0, y = 0, row = 0;
	for (Patch* patch : all)
	{
		if (x + patch->across + 1 > WIDE) x = 0, y += row, row = 0;
		if (y + patch->down + 1 > TALLEST) { patch->across = 0; continue; }
		patch->x = x, patch->y = y;
		x += patch->across + 1;
		row = std::max(row, patch->down + 1);
	}
	tall = 64;
	while (tall < y + row) tall *= 2;
}

std::string file_name()
{
	char name[32];
	snprintf(name, sizeof name, "%02d", level);
	return std::string("/game/Light/") + name;
}

void show(const std::vector<uint8>& picture)
{
	glActiveTextureARB(GL_TEXTURE2_ARB);
	if (!texture) glGenTextures(1, &texture);
	glBindTexture(GL_TEXTURE_2D, texture);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, WIDE, tall, 0, GL_RGBA, GL_UNSIGNED_BYTE, picture.data());
	glActiveTextureARB(GL_TEXTURE0_ARB);
}

// --- Tracing ---

// What a picture on a wall does to light.
struct Surface {
	Rgb gives;       // of the light that falls on it, or of what it sends out itself
	float open = 0;  // how much of it one sees through
	float lamp = 0;  // 1 for a lamp, less for a weaker one
};

// How bright a picture is doesn't tell whether it is a lamp, as Marathon 2 has stone that is
// brighter than its lamps. So tools/light/trace.mjs lists them for each game, in lamps.txt.
std::map<int, float> lamps;

float lamp(int collection, int shape)
{
	const auto found = lamps.find(collection * 256 + shape);
	return found == lamps.end() ? 0 : found->second;
}

void read_lamps()
{
	if (!lamps.empty()) return;
	if (FILE* file = fopen("/game/Light/lamps.txt", "r"))
	{
		int collection, shape;
		float strength;
		while (fscanf(file, "%d %d %f", &collection, &shape, &strength) == 3) lamps[collection * 256 + shape] = strength;
		fclose(file);
	}
}

float linear(float c) { return c * c; } // near enough, and bump.frag undoes it the same way

const Surface& surface_of(shape_descriptor shape)
{
	static std::map<shape_descriptor, Surface> known;
	const auto found = known.find(shape);
	if (found != known.end()) return found->second;
	Surface& surface = known[shape];
	surface.gives = {USUAL, USUAL, USUAL};
	if (shape == UNONE) { surface.open = 1; return surface; }
	bitmap_definition* bitmap = nullptr;
	void* tables = nullptr;
	get_shape_bitmap_and_shading_table(shape, &bitmap, &tables, _shading_normal);
	const short code = GET_DESCRIPTOR_COLLECTION(shape);
	int count = 0;
	const rgb_color_value* colors = get_collection_colors(GET_COLLECTION(code), GET_COLLECTION_CLUT(code), count);
	if (!bitmap || !colors || bitmap->bytes_per_row == NONE) return surface;
	Rgb table[256];
	for (int i = 0; i < count; ++i)
		table[colors[i].value & 255] = {linear(colors[i].red / 65535.f), linear(colors[i].green / 65535.f), linear(colors[i].blue / 65535.f)};
	const int rows = (bitmap->flags & 0x8000) ? bitmap->width : bitmap->height;
	Rgb sum;
	int holes = 0, bright = 0, all = 0;
	for (int r = 0; r < rows; ++r)
		for (int c = 0; c < bitmap->bytes_per_row; ++c, ++all)
		{
			const pixel8 pixel = bitmap->row_addresses[r][c];
			if (!pixel) { ++holes; continue; }
			const Rgb& color = table[pixel];
			sum.add(color, 1);
			if (std::max({color.r, color.g, color.b}) > 0.6f) ++bright;
		}
	if (!all) return surface;
	surface.gives = {sum.r / all, sum.g / all, sum.b / all};
	surface.open = holes / float(all);
	surface.lamp = lamp(GET_COLLECTION(code), GET_DESCRIPTOR_SHAPE(shape));
	return surface;
}

struct Hit {
	Rgb light;         // what comes from there
	short source = NONE; // the light it is lit by
};

class Random {
public:
	float next() { _state ^= _state << 13, _state ^= _state >> 17, _state ^= _state << 5; return (_state >> 8) / 16777216.f; }
private:
	uint32 _state = 0x9E3779B9;
};

Random dice;

Hit seen(shape_descriptor shape, int16 mode, short light, int32 delta)
{
	Hit hit;
	const Surface& surface = surface_of(shape);
	if (is_sky(mode)) { hit.light.add(surface.gives, SKY); return hit; }
	const float bright = usual_intensity(light, delta);
	hit.light.add(surface.gives, bright * bright * (BOUNCE / USUAL + (LAMP - BOUNCE / USUAL) * surface.lamp));
	hit.source = light;
	return hit;
}

struct Place { float x, y, z; short polygon; };

// What lies in one direction.
Hit look(Place at, const float (&way)[3])
{
	short from = NONE;
	for (int step = 0; step < 96; ++step)
	{
		const polygon_data* polygon = get_polygon_data(at.polygon);
		int out = NONE;
		float nearest = 1e9f;
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			if (polygon->line_indexes[i] == from) continue;
			const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
			const float ex = b.x - a.x, ey = b.y - a.y;
			// Corners go round clockwise on a map whose y points down: the inside is to one side of each edge.
			const float leaving = way[0] * ey - way[1] * ex;
			if (leaving <= 1e-6f) continue;
			const float away = ((a.x - at.x) * ey - (a.y - at.y) * ex) / leaving;
			if (away < nearest) nearest = std::max(away, 0.f), out = i;
		}
		float floor = polygon->floor_height, ceiling = polygon->ceiling_height;
		bool wet = false;
		if (polygon->media_index != NONE)
		{
			const media_data* media = get_media_data(polygon->media_index);
			if (media && media->height > floor && at.z >= media->height) floor = media->height, wet = true;
		}
		const float z = out == NONE ? (way[2] < 0 ? -1e9f : 1e9f) : at.z + nearest * way[2];
		if (z <= floor)
		{
			if (wet)
			{
				const media_data* media = get_media_data(polygon->media_index);
				Hit hit = seen(media->texture, _xfer_normal, polygon->media_lightsource_index, 0);
				hit.light = {hit.light.r * LIQUID, hit.light.g * LIQUID, hit.light.b * LIQUID};
				return hit;
			}
			return seen(polygon->floor_texture, polygon->floor_transfer_mode, polygon->floor_lightsource_index, 0);
		}
		if (z >= ceiling) return seen(polygon->ceiling_texture, polygon->ceiling_transfer_mode, polygon->ceiling_lightsource_index, 0);

		const short line_index = polygon->line_indexes[out], beyond = polygon->adjacent_polygon_indexes[out];
		const side_data* side = polygon->side_indexes[out] == NONE ? nullptr : get_side_data(polygon->side_indexes[out]);
		const auto primary = [&] { return side ? seen(side->primary_texture.texture, side->primary_transfer_mode, side->primary_lightsource_index, side->ambient_delta) : Hit(); };
		if (beyond == NONE) return primary();
		const polygon_data* next = get_polygon_data(beyond);
		if (z <= next->floor_height)
		{
			if (side && side->type == _split_side) return seen(side->secondary_texture.texture, side->secondary_transfer_mode, side->secondary_lightsource_index, side->ambient_delta);
			return primary();
		}
		if (z >= next->ceiling_height) return primary();
		if (side && side->type == _full_side) return primary();
		if (side && side->transparent_texture.texture != UNONE && dice.next() > surface_of(side->transparent_texture.texture).open)
			return seen(side->transparent_texture.texture, side->transparent_transfer_mode, side->transparent_lightsource_index, side->ambient_delta);
		at = {at.x + nearest * way[0], at.y + nearest * way[1], z, beyond};
		from = line_index;
	}
	return {};
}

// The light that falls on a place that faces `out`: how bright it makes a surface there, and
// how much of that is from the surface's own light source.
void gather(const Place& at, const float (&out)[3], short light, float (&result)[4])
{
	constexpr int ROUND = 16, RINGS = RAYS / ROUND;
	const float side[3] = {std::fabs(out[2]) > 0.5f ? 1.f : -out[1], std::fabs(out[2]) > 0.5f ? 0.f : out[0], 0};
	const float up[3] = {out[1] * side[2] - out[2] * side[1], out[2] * side[0] - out[0] * side[2], out[0] * side[1] - out[1] * side[0]};
	Rgb sum;
	float own = 0, total = 0;
	for (int ring = 0; ring < RINGS; ++ring)
		for (int i = 0; i < ROUND; ++i)
		{
			const float share = (ring + dice.next()) / RINGS, turn = (i + dice.next()) * 6.2831853f / ROUND;
			const float flat = std::sqrt(share), straight = std::sqrt(1 - share), c = flat * std::cos(turn), s = flat * std::sin(turn);
			float way[3];
			for (int k = 0; k < 3; ++k) way[k] = straight * out[k] + c * side[k] + s * up[k];
			const Hit hit = look(at, way);
			sum.add(hit.light, 1.f / RAYS);
			const float amount = hit.light.r + hit.light.g + hit.light.b;
			total += amount;
			if (hit.source == light && light != NONE) own += amount;
		}
	const float grey = (sum.r + sum.g + sum.b) / 3 * GREY;
	result[0] = sum.r * (1 - GREY) + grey, result[1] = sum.g * (1 - GREY) + grey, result[2] = sum.b * (1 - GREY) + grey;
	result[3] = total > 0 ? own / total : 1;
}

bool inside(const polygon_data* polygon, float x, float y)
{
	for (int i = 0; i < polygon->vertex_count; ++i)
	{
		const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
		if ((x - a.x) * (b.y - a.y) - (y - a.y) * (b.x - a.x) > 0) return false;
	}
	return true;
}

class Tracer {
public:
	std::vector<uint8> run()
	{
		_raw.assign(size_t(WIDE) * tall * 4, 0);
		for (short p = 0; p < dynamic_world->polygon_count; ++p)
		{
			const polygon_data* polygon = get_polygon_data(p);
			if (floors[p].across) flat(p, polygon, floors[p], false);
			if (ceilings[p].across) flat(p, polygon, ceilings[p], true);
			for (int i = 0; i < polygon->vertex_count; ++i)
				if (polygon->side_indexes[i] != NONE && walls[polygon->side_indexes[i]].across) wall(p, polygon, i);
		}
		// Some levels have dark walls all over and some bright ones: none gets darker or brighter for it.
		const float even = _traced > 0 ? std::clamp(float(_own / _traced), 0.5f, 2.5f) : 1;
		std::vector<uint8> picture(_raw.size());
		for (size_t i = 0; i < _raw.size(); ++i)
		{
			const float value = i % 4 == 3 ? _raw[i] : std::sqrt(std::sqrt(_raw[i] * even) / BRIGHTEST);
			picture[i] = uint8(std::clamp(value, 0.f, 1.f) * 255 + 0.5f);
		}
		return picture;
	}
private:
	void flat(short p, const polygon_data* polygon, const Patch& patch, bool ceiling)
	{
		const float out[3] = {0, 0, ceiling ? -1.f : 1.f};
		const bool closed = polygon->ceiling_height <= polygon->floor_height;
		const short light = ceiling ? polygon->ceiling_lightsource_index : polygon->floor_lightsource_index;
		const float z = ceiling ? polygon->ceiling_height - 1.f : polygon->floor_height + 1.f;
		float middle[2] = {0, 0};
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			const world_point2d& v = get_endpoint_data(polygon->endpoint_indexes[i])->vertex;
			middle[0] += v.x / float(polygon->vertex_count), middle[1] += v.y / float(polygon->vertex_count);
		}
		fill(patch, [&](float x, float y, float (&result)[4]) {
			if (closed) return plain(usual_intensity(light), result);
			// A point that is outside goes to the edge, and one at the edge a little inside.
			float from = 0.004f, to = 1;
			if (!inside(polygon, x, y))
			{
				for (int k = 0; k < 12; ++k)
				{
					const float half = (from + to) / 2;
					(inside(polygon, x + (middle[0] - x) * half, y + (middle[1] - y) * half) ? to : from) = half;
				}
				from = std::min(to + 0.004f, 1.f);
			}
			gather({x + (middle[0] - x) * from, y + (middle[1] - y) * from, z, p}, out, light, result);
			count(usual_intensity(light), result);
		});
	}
	void wall(short p, const polygon_data* polygon, int i)
	{
		const short index = polygon->side_indexes[i], beyond = polygon->adjacent_polygon_indexes[i];
		const side_data* side = get_side_data(index);
		const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
		const float length = std::max(std::hypot(float(b.x - a.x), float(b.y - a.y)), 1.f), along[2] = {(b.x - a.x) / length, (b.y - a.y) / length};
		const float out[3] = {-along[1], along[0], 0};
		const float low = polygon->floor_height + 2.f, high = polygon->ceiling_height - 2.f;
		const polygon_data* next = beyond == NONE ? nullptr : get_polygon_data(beyond);
		fill(walls[index], [&](float t, float z, float (&result)[4]) {
			short light = side->primary_lightsource_index;
			if (next && side->type == _split_side && z < next->floor_height) light = side->secondary_lightsource_index;
			else if (next && side->type != _full_side && side->transparent_texture.texture != UNONE && z > next->floor_height && z < next->ceiling_height) light = side->transparent_lightsource_index;
			if (high <= low) return plain(usual_intensity(light, side->ambient_delta), result);
			t = std::clamp(t, std::min(4.f, length / 2), std::max(length - 4, length / 2));
			gather({a.x + along[0] * t + out[0] * 2, a.y + along[1] * t + out[1] * 2, std::clamp(z, low, high), p}, out, light, result);
			count(usual_intensity(light, side->ambient_delta), result);
		});
	}
	// What lamps add is left out, so that they do brighten a place.
	void count(float bright, const float (&result)[4])
	{
		const float own = BOUNCE * bright * bright;
		_own += own, _traced += std::min((result[0] + result[1] + result[2]) / 3, own * 1.5f);
	}
	static void plain(float bright, float (&result)[4])
	{
		result[0] = result[1] = result[2] = BOUNCE * bright * bright, result[3] = 1;
	}
	template <class Get> void fill(const Patch& patch, Get get)
	{
		const int across = patch.across, down = patch.down;
		std::vector<float> rough(size_t(across) * down * 4);
		for (int j = 0; j < down; ++j)
			for (int i = 0; i < across; ++i)
			{
				float result[4];
				get(patch.from[0] + (patch.to[0] - patch.from[0]) * i / (across - 1), patch.from[1] + (patch.to[1] - patch.from[1]) * j / (down - 1), result);
				std::copy(result, result + 4, &rough[(size_t(j) * across + i) * 4]);
			}
		// The rays leave some grain, which goes when neighbours are mixed.
		for (int j = 0; j <= down; ++j)
			for (int i = 0; i <= across; ++i) // one more, for what the graphics card mixes in at the edge
			{
				float* to = &_raw[(size_t(patch.y + j) * WIDE + patch.x + i) * 4];
				float weights = 0, sum[4] = {0, 0, 0, 0};
				const int cj = std::min(j, down - 1), ci = std::min(i, across - 1);
				for (int dj = -1; dj <= 1; ++dj)
					for (int di = -1; di <= 1; ++di)
					{
						const int y = cj + dj, x = ci + di;
						if (y < 0 || x < 0 || y >= down || x >= across) continue;
						const float weight = (dj ? 1.f : 2.f) * (di ? 1.f : 2.f);
						for (int k = 0; k < 4; ++k) sum[k] += weight * rough[(size_t(y) * across + x) * 4 + k];
						weights += weight;
					}
				for (int k = 0; k < 4; ++k) to[k] = sum[k] / weights;
			}
	}
	std::vector<float> _raw;
	double _own = 0, _traced = 0;
};

bool wanted()
{
#ifdef __EMSCRIPTEN__
	return EM_ASM_INT({ return Module.marathonTraceLight ? 1 : 0; });
#else
	return false;
#endif
}

bool ready = false;

// Where the vertices are in the picture, how bright their light usually is, and whether they shine.
bool use(const Patch& patch, shape_descriptor picture, float usual, const std::vector<float>& at)
{
	static std::vector<float> places;
	places.clear();
	const float shines = lamp(GET_COLLECTION(GET_DESCRIPTOR_COLLECTION(picture)), GET_DESCRIPTOR_SHAPE(picture));
	for (size_t i = 0; i < at.size(); i += 2)
	{
		const float s = (at[i] - patch.from[0]) / (patch.to[0] - patch.from[0]), t = (at[i + 1] - patch.from[1]) / (patch.to[1] - patch.from[1]);
		places.push_back((patch.x + 0.5f + s * (patch.across - 1)) / WIDE);
		places.push_back((patch.y + 0.5f + t * (patch.down - 1)) / tall);
		places.push_back(usual);
		places.push_back(1 + shines);
	}
	glActiveTextureARB(GL_TEXTURE2_ARB);
	glBindTexture(GL_TEXTURE_2D, texture);
	glActiveTextureARB(GL_TEXTURE0_ARB);
	glClientActiveTextureARB(GL_TEXTURE2_ARB);
	glEnableClientState(GL_TEXTURE_COORD_ARRAY);
	glTexCoordPointer(4, GL_FLOAT, 0, places.data());
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	return true;
}

std::vector<float> flat_places;

float scale = 1; // from light as it is traced to light as the picture has it: see Tracer::run

// The file doesn't tell, so trace a few places again.
void find_scale(const std::vector<uint8>& picture)
{
	double kept = 0, traced = 0;
	const float up[3] = {0, 0, 1};
	const int step = std::max(dynamic_world->polygon_count / 150, 1);
	for (short p = 0; p < dynamic_world->polygon_count; p += step)
	{
		const polygon_data* polygon = get_polygon_data(p);
		const Patch& patch = floors[p];
		if (!patch.across || polygon->type == _polygon_is_platform || polygon->ceiling_height - polygon->floor_height < WORLD_ONE / 2) continue;
		const float x = polygon->center.x, y = polygon->center.y;
		if (!inside(polygon, x, y)) continue;
		float result[4];
		gather({x, y, polygon->floor_height + 1.f, p}, up, NONE, result);
		const int i = int((x - patch.from[0]) / (patch.to[0] - patch.from[0]) * (patch.across - 1) + 0.5f), j = int((y - patch.from[1]) / (patch.to[1] - patch.from[1]) * (patch.down - 1) + 0.5f);
		const uint8* texel = &picture[(size_t(patch.y + j) * WIDE + patch.x + i) * 4];
		for (int k = 0; k < 3; ++k)
		{
			const float c = texel[k] / 255.f, falls = c * c * BRIGHTEST;
			kept += falls * falls, traced += result[k];
		}
	}
	scale = traced > 0 ? std::clamp(float(kept / traced), 0.5f, 2.5f) : 1;
}

// What is known of the light around a creature, from both ways along x, y and z.
struct Being {
	Rgb sides[6];
	world_point3d at = {0, 0, 0};
	int seen = NONE;
};
std::map<const void*, Being> beings;

constexpr int FIRST_RAYS = 96, MORE_RAYS = 12; // at once, and each frame after that
constexpr float OWN_SHARE = 0.45f, PAINTED = 0.3f; // as in bump.frag, where more of it is PAINTED: creatures have no shadows painted on

void look_around(Being& being, const Place& from, int rays, float share)
{
	Rgb fresh[6];
	for (int i = 0; i < rays; ++i)
	{
		const float z = 2 * (i + dice.next()) / rays - 1, flat = std::sqrt(1 - z * z), turn = dice.next() * 6.2831853f;
		const float way[3] = {flat * std::cos(turn), flat * std::sin(turn), z};
		const Hit hit = look(from, way);
		for (int k = 0; k < 3; ++k) fresh[2 * k + (way[k] < 0)].add(hit.light, 4 * std::fabs(way[k]) / rays);
	}
	for (int k = 0; k < 6; ++k)
	{
		Rgb& side = being.sides[k];
		side = {side.r * (1 - share), side.g * (1 - share), side.b * (1 - share)};
		side.add(fresh[k], share);
	}
}

// The file is a JPEG with the colours above and the share of a surface's own light below.
bool read(const std::string& name, std::vector<uint8>& picture)
{
	SDL_Surface* file = IMG_Load(name.c_str());
	if (!file) return false;
	SDL_Surface* image = SDL_ConvertSurfaceFormat(file, SDL_PIXELFORMAT_RGBA32, 0);
	SDL_FreeSurface(file);
	if (!image) return false;
	const bool fits = image->w == WIDE && image->h == 2 * tall;
	if (fits)
	{
		const auto row = [&](int y) { return static_cast<const uint8*>(image->pixels) + size_t(y) * image->pitch; };
		for (int y = 0; y < tall; ++y)
		{
			uint8* to = &picture[size_t(y) * WIDE * 4];
			const uint8 *color = row(y), *own = row(tall + y);
			for (int x = 0; x < WIDE * 4; x += 4) to[x] = color[x], to[x + 1] = color[x + 1], to[x + 2] = color[x + 2], to[x + 3] = own[x];
		}
	}
	SDL_FreeSurface(image);
	return fits;
}

} // namespace

void TracedLight::Begin()
{
	static bool looking = false;
	static int frames = 0;
	if (level != dynamic_world->current_level_number)
	{
		level = dynamic_world->current_level_number;
		ready = false, looking = true, frames = 0;
	}
	if (!looking || frames++ % 30) return;
#ifdef __EMSCRIPTEN__
	if (web_still_to_come((file_name() + ".jpg").c_str())) return; // the level looks as it did until then
#endif
	looking = false;
	lay_out();
	read_lamps();
	beings.clear();
	std::vector<uint8> picture(size_t(WIDE) * tall * 4);
	if (wanted())
	{
		picture = Tracer().run();
		if (FILE* to = fopen((file_name() + ".light").c_str(), "wb"))
		{
			fwrite(picture.data(), 1, picture.size(), to);
			fclose(to);
		}
		ready = true;
	}
	else ready = read(file_name() + ".jpg", picture);
	if (ready) show(picture), find_scale(picture);
}

bool TracedLight::FloorOrCeiling(short polygon_index, bool ceiling, shape_descriptor picture, short light, const float* vertices, int count)
{
	if (!ready) return false;
	const Patch& patch = (ceiling ? ceilings : floors)[polygon_index];
	if (!patch.across) return false;
	flat_places.clear();
	for (int i = 0; i < count; ++i) flat_places.push_back(vertices[3 * i]), flat_places.push_back(vertices[3 * i + 1]);
	return use(patch, picture, usual_intensity(light, 0), flat_places);
}

bool TracedLight::Wall(short side_index, shape_descriptor picture, short light, int32 delta, const float* vertices, int count)
{
	if (!ready || side_index == NONE) return false;
	const Patch& patch = walls[side_index];
	if (!patch.across) return false;
	flat_places.clear();
	for (int i = 0; i < count; ++i)
	{
		// They go round from the wall's start: see render_node_side.
		flat_places.push_back(i == 1 || i == 2 ? patch.to[0] : patch.from[0]);
		flat_places.push_back(vertices[3 * i + 2]);
	}
	return use(patch, picture, usual_intensity(light, delta), flat_places);
}

void TracedLight::End()
{
	glClientActiveTextureARB(GL_TEXTURE2_ARB);
	glDisableClientState(GL_TEXTURE_COORD_ARRAY);
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
}

void TracedLight::Around(const void* who, const world_point3d& at, short polygon_index, float yaw, float own, bool eye, float* around)
{
	if (!ready || polygon_index == NONE) return;
	const polygon_data* polygon = get_polygon_data(polygon_index);
	if (polygon->ceiling_height - polygon->floor_height < WORLD_ONE / 8) return;
	const int now = machine_tick_count();
	if (beings.size() > 300) beings.clear(); // those that are long gone
	Being& being = beings[who];
	const int apart = std::abs(at.x - being.at.x) + std::abs(at.y - being.at.y);
	if (now != being.seen) // it may be drawn more than once in a frame
	{
		const float z = std::clamp(at.z + (eye ? 0.f : WORLD_ONE * 0.3f), polygon->floor_height + 8.f, polygon->ceiling_height - 8.f);
		const bool anew = being.seen == NONE || now - being.seen > MACHINE_TICKS_PER_SECOND || apart > WORLD_ONE;
		by_now = true;
		look_around(being, {float(at.x), float(at.y), z, polygon_index}, anew ? FIRST_RAYS : MORE_RAYS, anew ? 1.f : 0.07f);
		by_now = false;
		being.seen = now, being.at = at;
	}
	const float c = std::cos(yaw), s = std::sin(yaw), bright = std::max(own * own, 0.01f);
	const float model[3][3] = {{c, s, 0}, {-s, c, 0}, {0, 0, 1}}, seen[3][3] = {{-s, c, 0}, {0, 0, 1}, {-c, -s, 0}};
	for (int k = 0; k < 6; ++k)
	{
		const float* axis = (eye ? seen : model)[k / 2];
		Rgb falls;
		for (int i = 0; i < 3; ++i)
		{
			const float part = k % 2 ? -axis[i] : axis[i];
			falls.add(being.sides[2 * i + (part < 0)], part * part * scale);
		}
		const float much = std::max((falls.r + falls.g + falls.b) / 3, 0.0001f);
		const float follows = 1 - PAINTED + PAINTED * bright * (1 - OWN_SHARE) / much;
		const auto against = [&](float color) { return std::min(std::sqrt(OWN_SHARE + color * follows / bright), 5.f); };
		around[4 * k] = against(falls.r), around[4 * k + 1] = against(falls.g), around[4 * k + 2] = against(falls.b);
	}
	around[3] = 1;
}

#endif
