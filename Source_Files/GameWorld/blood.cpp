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

	Blood as drops that each fly on their own. See blood.h.
*/

#include "blood.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <unordered_map>

#include "map.h"
#include "media.h"

namespace {

constexpr float TICK = 1.f / TICKS_PER_SECOND;
constexpr float GRAVITY = 3800;    // world units per second, each second
constexpr size_t MOST_DROPS = 900;
constexpr size_t MOST_SPLATS = 800; // then the oldest dry
constexpr int32_t STAY = 40 * TICKS_PER_SECOND, DRY = 2 * TICKS_PER_SECOND;
constexpr float LIFT = 2;          // off the surface that a splat lies on
constexpr float LARGEST = 95;      // that a splat grows when more falls into it
constexpr float WIDEST = 110;      // that the splat of a wound grows
constexpr float SKIN_ROW = 0.9f;   // where a skin has its strip of blood, from dark to light (tools/enemies3d/blood.py)
constexpr float TAU = 6.2831853f;

struct Vec {
	float x = 0, y = 0, z = 0;
	Vec operator+(const Vec& o) const { return {x + o.x, y + o.y, z + o.z}; }
	Vec operator-(const Vec& o) const { return {x - o.x, y - o.y, z - o.z}; }
	Vec operator*(float k) const { return {x * k, y * k, z * k}; }
	float dot(const Vec& o) const { return x * o.x + y * o.y + z * o.z; }
	Vec cross(const Vec& o) const { return {y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x}; }
	float length() const { return std::sqrt(dot(*this)); }
	Vec unit() const { const float l = length(); return l > 1e-4f ? *this * (1 / l) : Vec{0, 0, 1}; }
};

// The same throws again for the same seed: a splat keeps its outline while it grows.
class Dice {
public:
	explicit Dice(uint32_t seed) : _state(seed * 2654435761u + 1013904223u) {}
	float operator()(float low = 0, float high = 1)
	{
		_state = _state * 1664525u + 1013904223u;
		return low + (high - low) * ((_state >> 8) / 16777215.f);
	}
	float bell() { return ((*this)() + (*this)() + (*this)() + (*this)() - 2) * 1.7f; }
	Vec cloud() { const float x = bell(), y = bell(); return {x, y, bell()}; }

private:
	uint32_t _state;
};

uint32_t new_seed()
{
	const uint32_t high = local_random();
	return high << 16 | local_random();
}

struct Drop {
	Vec at, was, speed;  // was: a tick ago
	int16_t polygon, was_in;
	float fat;           // its radius
	float shade;
	float wait;          // seconds until it leaves the wound
	float thread;        // how thick the thread to the next drop is, 0 for none
	uint8_t kind;
	bool spray;          // thrown up by a drop that landed
	bool landed;
};

struct Splat {
	enum Surface : uint8_t { floor, ceiling, wall } on;
	uint8_t kind;
	int16_t polygon, light;
	Vec at, normal, along, across; // along: the way it was flying
	float radius, stretch;
	int spikes;
	float grown, run, run_to, sunk;
	uint32_t seed;
	int32_t born, dries;
	int16_t edge = NONE;           // of the polygon, if it is a wall,
	float left = 0, right = 0;     // and how far that goes to both sides of it,
	float low = 0, high = 0;       // from where to where
	std::vector<int16_t> rooms;    // the polygons it lies in
	std::vector<BloodVertex> vertices;
	std::vector<uint16_t> triangles;
};

// The wall of liquid around the hole that something makes as it falls in.
struct Crown {
	struct Point { Vec at, speed; int16_t polygon; Vec was = at; };
	static constexpr int part = 6; // points from one peak of its rim to the next
	std::vector<Point> rim;
	Vec middle;
	float surface, thick, shade;
	int16_t polygon;
	uint8_t kind;
};

// The trail of light of a bullet: on a straight line, behind where it is by now.
struct Tracer {
	struct Piece { int16_t polygon; float from, to; }; // of the line
	int16_t projectile;
	uint8_t kind;
	bool own;            // fired by whoever looks
	Vec begun, way;
	float was, at;       // how far it came, a tick ago and now
	float length;
	int32_t moved;       // the last tick in which it did
	static constexpr int FADES = 9; // in so many ticks once the bullet has hit, or it would be gone before one sees it
	std::vector<Piece> pieces;
};

// The light of a bullet's hit.
struct Glow {
	int16_t polygon;
	uint8_t kind;
	Vec at;
	int32_t born;
	static constexpr int FADES = 8;
};

// What lies in a polygon.
struct Room {
	std::vector<uint32_t> splats;
	std::vector<BloodMesh> meshes;
	bool stale = true;
};

// Where a bullet went into a wall, floor or ceiling.
struct Hole {
	int16_t polygon, edge;   // edge: NONE if it is no wall
	Vec at, normal, up;
	float size, low, high;   // low, high: from where to where the wall goes
	uint8_t shape;
};
struct Pierced {
	std::vector<uint32_t> holes;
	std::vector<BloodMesh> meshes;
	bool stale = true;
};

std::vector<BloodKind> kinds;
std::map<uint32_t, Hole> holes; // the oldest first
uint32_t next_hole;
std::unordered_map<int16_t, Pierced> pierced; // by polygon
std::vector<Drop> drops, sprayed;
std::vector<Crown> crowns;
std::vector<Tracer> tracers;
std::vector<Glow> glows;
std::map<uint32_t, Splat> splats; // the oldest first
uint32_t next_splat;
std::unordered_map<int16_t, Room> rooms;
std::unordered_map<int16_t, std::vector<size_t>> flying, standing; // the drops and the crowns in a polygon
int32_t now;

uint8_t find_kind(const BloodKind& kind)
{
	const auto same = [&](const BloodKind& k) {
		return GET_DESCRIPTOR_COLLECTION(k.shape) == GET_DESCRIPTOR_COLLECTION(kind.shape) && k.size == kind.size && k.stays == kind.stays && k.shines == kind.shines;
	};
	auto it = std::find_if(kinds.begin(), kinds.end(), same);
	if (it == kinds.end() && kinds.size() < 255) it = kinds.insert(it, kind);
	return uint8_t(std::min<size_t>(it - kinds.begin(), kinds.size() - 1));
}

// ---- where drops go ----

bool is_sky(shape_descriptor texture, int16_t transfer_mode)
{
	return texture == UNONE || transfer_mode == _xfer_landscape || transfer_mode == _xfer_big_landscape;
}

Vec corner(const polygon_data& polygon, int i)
{
	const auto& v = get_endpoint_data(polygon.endpoint_indexes[i % polygon.vertex_count])->vertex;
	return {float(v.x), float(v.y), 0};
}

// The edge through which one leaves the polygon on the way from here to there, or NONE. part: how much of the way it takes.
int way_out(const polygon_data& polygon, const Vec& from, const Vec& to, float& part)
{
	int edge = NONE;
	bool sure = false;
	part = 1;
	for (int i = 0; i < polygon.vertex_count; ++i)
	{
		const Vec a = corner(polygon, i), side = corner(polygon, i + 1) - a;
		const float before = (from.x - a.x) * side.y - (from.y - a.y) * side.x; // above 0 outside
		const float after = (to.x - a.x) * side.y - (to.y - a.y) * side.x;
		if (after <= 0 || after <= before) continue;
		const float at = before >= 0 ? 0 : before / (before - after);
		// Two edges can lie in one line: it has to be the one that is really there.
		Vec there = from + (to - from) * at - a;
		there.z = 0;
		const float along = there.dot(side) / std::max(side.dot(side), 1.f);
		const bool on = along > -0.001f && along < 1.001f;
		if (on < sure) continue;
		if (edge == NONE || on > sure || at < part)
		{
			edge = i;
			part = at;
			sure = on;
		}
	}
	return edge;
}

// The part of a wall that is at this height: a step below an opening, what is above it, or all of it.
struct Section { float low, high; int16_t light; };

bool find_section(const polygon_data& polygon, int edge, float z, Section& section)
{
	if (polygon.side_indexes[edge] == NONE) return false;
	const auto& side = *get_side_data(polygon.side_indexes[edge]);
	const auto& line = *get_line_data(polygon.line_indexes[edge]);
	const float floor = polygon.floor_height, ceiling = polygon.ceiling_height;
	const float step = std::clamp<float>(line.highest_adjacent_floor, floor, ceiling), lintel = std::clamp<float>(line.lowest_adjacent_ceiling, floor, ceiling);

	const bool lower = side.type == _low_side || (side.type == _split_side && z <= step);
	const bool second = lower && side.type == _split_side;
	if (side.type == _full_side) section = {floor, ceiling, side.primary_lightsource_index};
	else if (lower) section = {floor, step, second ? side.secondary_lightsource_index : side.primary_lightsource_index};
	else section = {lintel, ceiling, side.primary_lightsource_index};

	const bool sky = second ? is_sky(side.secondary_texture.texture, side.secondary_transfer_mode) : is_sky(side.primary_texture.texture, side.primary_transfer_mode);
	return !sky && section.high - section.low > 1 && z >= section.low - 1 && z <= section.high + 1;
}

struct Hit {
	enum { air, floor, ceiling, wall, gone } what;
	Vec at;
	int16_t polygon;
	int edge;
};

Hit fly(int16_t index, Vec from, const Vec& to)
{
	for (int crossed = 0; crossed < 32; ++crossed)
	{
		const auto& polygon = *get_polygon_data(index);
		float part;
		const int edge = way_out(polygon, from, to, part);
		const Vec way = to - from;

		const auto media = polygon.media_index != NONE ? get_media_data(polygon.media_index) : nullptr;
		const bool flooded = media && media->height > polygon.floor_height;
		const float floor = flooded ? media->height : polygon.floor_height;
		if (from.z + way.z * part <= floor)
		{
			const float at = way.z < 0 ? std::clamp((floor - from.z) / way.z, 0.f, part) : 0;
			const bool lost = flooded || is_sky(polygon.floor_texture, polygon.floor_transfer_mode);
			Vec there = from + way * at;
			there.z = floor;
			return {lost ? Hit::gone : Hit::floor, there, index, NONE};
		}
		if (from.z + way.z * part >= polygon.ceiling_height)
		{
			const float at = way.z > 0 ? std::clamp((polygon.ceiling_height - from.z) / way.z, 0.f, part) : 0;
			const bool lost = is_sky(polygon.ceiling_texture, polygon.ceiling_transfer_mode);
			Vec there = from + way * at;
			there.z = polygon.ceiling_height;
			return {lost ? Hit::gone : Hit::ceiling, there, index, NONE};
		}
		if (edge == NONE) return {Hit::air, to, index, NONE};

		from = from + way * part;
		const int16_t beyond = polygon.adjacent_polygon_indexes[edge];
		if (beyond != NONE)
		{
			const auto& next = *get_polygon_data(beyond);
			// Some walls have a room behind them, and through some of those one can even walk.
			const int16_t side = polygon.side_indexes[edge];
			const bool closed = side != NONE && get_side_data(side)->type == _full_side && get_side_data(side)->primary_texture.texture != UNONE;
			if (!closed && from.z > next.floor_height && from.z < next.ceiling_height)
			{
				if (LINE_IS_SOLID(get_line_data(polygon.line_indexes[edge]))) return {Hit::gone, from, index, NONE}; // glass
				index = beyond;
				continue;
			}
		}
		return {Hit::wall, from, index, edge};
	}
	return {Hit::gone, from, index, NONE};
}

// ---- splats ----

void mark_stale(const Splat& splat)
{
	for (int16_t room : splat.rooms) rooms[room].stale = true;
}

void add_room(Splat& splat, int16_t polygon)
{
	if (std::find(splat.rooms.begin(), splat.rooms.end(), polygon) == splat.rooms.end()) splat.rooms.push_back(polygon);
}

// How far along the way from its middle a splat on the floor or ceiling can reach: up to a wall or a step.
float level_part(Splat& splat, const Vec& way)
{
	const bool below = splat.on == Splat::floor;
	int16_t index = splat.polygon;
	const auto height = [&](const polygon_data& p) { return below ? p.floor_height : p.ceiling_height; };
	const auto& first = *get_polygon_data(index);
	Vec from = splat.at;
	const Vec to = from + way;
	for (int crossed = 0; crossed < 16; ++crossed)
	{
		const auto& polygon = *get_polygon_data(index);
		float part;
		const int edge = way_out(polygon, from, to, part);
		if (edge == NONE)
		{
			add_room(splat, index);
			return 1;
		}
		from = from + (to - from) * part;
		const int16_t beyond = polygon.adjacent_polygon_indexes[edge];
		bool level = beyond != NONE && polygon.type != _polygon_is_platform && !LINE_IS_SOLID(get_line_data(polygon.line_indexes[edge]));
		if (level)
		{
			const auto& next = *get_polygon_data(beyond);
			level = next.type != _polygon_is_platform && height(next) == height(first) && next.floor_height < next.ceiling_height &&
				!(below ? is_sky(next.floor_texture, next.floor_transfer_mode) : is_sky(next.ceiling_texture, next.ceiling_transfer_mode));
			if (level && below && next.media_index != NONE) level = get_media_data(next.media_index)->height <= next.floor_height;
		}
		if (!level) break;
		add_room(splat, index);
		index = beyond;
	}
	const float all = way.length();
	return all > 0.01f ? std::clamp((from - splat.at).length() / all, 0.f, 1.f) : 0;
}

// Walls are cut up into many sides. Does this one go on straight past its end? then in which polygon, and how far.
bool wall_beyond(int16_t& index, int& edge, bool forward, float z, const Section& same, float& length)
{
	const auto step = [&](const polygon_data& p, int e) { return (e + (forward ? 1 : p.vertex_count - 1)) % p.vertex_count; };
	const auto start = get_polygon_data(index);
	const Vec way = (corner(*start, edge + 1) - corner(*start, edge)).unit();
	int16_t here = index;
	int next = step(*start, edge);
	for (int turned = 0; turned < 5; ++turned)
	{
		const auto& polygon = *get_polygon_data(here);
		const Vec side = corner(polygon, next + 1) - corner(polygon, next);
		Section section;
		if (side.unit().dot(way) > 0.9995f && find_section(polygon, next, z, section) && section.low <= same.low + 1 && section.high >= same.high - 1)
		{
			index = here;
			edge = next;
			length = side.length();
			return true;
		}
		const int16_t beyond = polygon.adjacent_polygon_indexes[next];
		if (beyond == NONE) return false;
		const auto& other = *get_polygon_data(beyond);
		int back = 0;
		while (back < other.vertex_count && other.line_indexes[back] != polygon.line_indexes[next]) ++back;
		if (back == other.vertex_count) return false;
		here = beyond;
		next = step(other, back);
	}
	return false;
}

// Finds how far the wall goes around a new splat on it.
bool measure_wall(Splat& splat)
{
	const auto& polygon = *get_polygon_data(splat.polygon);
	Section section;
	if (!find_section(polygon, splat.edge, splat.at.z, section)) return false;
	splat.light = section.light;
	splat.low = section.low;
	splat.high = section.high;
	const Vec a = corner(polygon, splat.edge), side = corner(polygon, splat.edge + 1) - a;
	const float at = Vec{splat.at.x - a.x, splat.at.y - a.y, 0}.dot(side.unit());
	const float reach = LARGEST * 2;
	for (bool forward : {false, true})
	{
		float& far = forward ? splat.right : splat.left;
		far = forward ? side.length() - at : at;
		int16_t index = splat.polygon;
		int edge = splat.edge;
		for (float length; far < reach && wall_beyond(index, edge, forward, splat.at.z, section, length); far += length)
			if (far < splat.radius * 2) add_room(splat, index);
	}
	return true;
}

struct Outline { float along, across; };

BloodVertex vertex(const Vec& at, const Vec& normal, float shade)
{
	return {{at.x, at.y, at.z}, {normal.x, normal.y, normal.z}, {std::clamp(shade, 0.02f, 0.98f), SKIN_ROW}};
}

// A run down the wall, from inside the splat to a bead at its end.
void build_run(Splat& splat, const Vec& side, float x, float wide, float length, float shade)
{
	static const struct { float down, wide, high; } rows[] = {{0, 1.3f, 0.4f}, {0.3f, 0.75f, 0.7f}, {0.75f, 0.8f, 0.9f}, {0.93f, 1.25f, 1.4f}, {1, 0.5f, 0.5f}};
	const auto first = uint16_t(splat.vertices.size());
	const float top = splat.at.z - splat.radius * 0.35f;
	x = std::clamp(x, wide - splat.left, splat.right - wide);
	for (const auto& row : rows)
	{
		const float z = std::max(top - length * row.down, splat.low);
		const Vec middle = Vec{splat.at.x, splat.at.y, 0} + side * x + Vec{0, 0, z};
		for (int c = -1; c <= 1; ++c)
		{
			const float high = LIFT + (c ? 0.2f : row.high * std::min(wide * 0.6f, 2.5f)) - splat.sunk;
			const Vec normal = (splat.normal + side * (c * 0.9f) + Vec{0, 0, row.down > 0.95f ? -0.8f : 0}).unit();
			splat.vertices.push_back(vertex(middle + side * (c * wide * row.wide) + splat.normal * high, normal, shade + (c ? 0.1f : 0)));
		}
	}
	for (uint16_t r = 0; r < 4; ++r)
		for (uint16_t c = 0; c < 2; ++c)
		{
			const uint16_t v = first + r * 3 + c;
			for (int k : {0, 3, 1, 1, 3, 4}) splat.triangles.push_back(v + k);
		}
}

// Its shape: thickest in the middle, torn at the edge, drawn out the way it flew, with specks thrown ahead of it.
void build(Splat& splat)
{
	Dice dice(splat.seed);
	splat.vertices.clear();
	splat.triangles.clear();
	add_room(splat, splat.polygon);

	const bool wall = splat.on == Splat::wall;
	const Vec side = wall ? Vec{splat.normal.y, -splat.normal.x, 0} : Vec{};
	// Where a point of it really lies: it can't reach past the end of what it lies on.
	const auto place = [&](const Vec& middle, float part, const Vec& off, float& limit) {
		if (wall)
		{
			const Vec p = middle + off * part;
			const float x = std::clamp((p - splat.at).dot(side), -splat.left, splat.right);
			Vec q = splat.at + side * x;
			q.z = std::clamp(p.z, splat.low, splat.high);
			return q;
		}
		if (limit < 0) limit = level_part(splat, (middle - splat.at) + off);
		return splat.at + ((middle - splat.at) + off * part) * limit;
	};

	const auto blob = [&](const Vec& middle, const Vec& along, const Vec& across, float radius, float stretch, int spikes, float thick) {
		const int n = radius < 6 ? 6 : radius < 13 ? 9 : radius < 30 ? 16 : 26;
		const float longer = std::sqrt(stretch);
		std::vector<float> rim(n, 1.f);
		for (int k = 2; k < 6; ++k)
		{
			const float much = dice(0.03f, 0.12f), turned = dice(0, TAU);
			for (int i = 0; i < n; ++i) rim[i] += much * std::cos(k * i * TAU / n + turned);
		}
		for (int s = 0; s < spikes; ++s)
		{
			// More of them the way it flew
			const float a = (dice() - 0.5f) * (stretch > 1.3f ? 0.6f : 1.f);
			const int i = int((a + 1) * n) % n;
			const float out = dice(0.2f, 0.75f);
			rim[i] += out;
			rim[(i + n - 1) % n] += out * 0.25f;
		}

		const float high = std::min(0.8f + radius * 0.08f, 4.5f) * thick;
		static const struct { float part, high, lean, shade; } fine[] = {{0.5f, 0.92f, 0.12f, 0.03f}, {0.86f, 0.62f, 0.45f, 0.09f}, {1, 0, 1.1f, 0.2f}}, coarse[] = {{1, 0, 0.8f, 0.14f}};
		const auto rings = radius < 13 ? coarse : fine;
		const int count = radius < 13 ? 1 : 3;
		const float shade = 0.62f - 0.2f * std::min(radius / 60, 1.f) * thick + dice(-0.05f, 0.05f);

		const auto first = uint16_t(splat.vertices.size());
		const auto off_surface = [&](float h) { return splat.normal * (LIFT + h - splat.sunk); };
		float centre_limit = -1;
		splat.vertices.push_back(vertex(place(middle, 0, {}, centre_limit) + off_surface(high), splat.normal, shade));
		std::vector<float> limits(n, -1.f);
		for (int r = 0; r < count; ++r)
			for (int i = 0; i < n; ++i)
			{
				const float a = i * TAU / n, c = std::cos(a), s = std::sin(a);
				// A drop that skids is narrower in front
				const float narrow = 1 - 0.32f * c * std::min(stretch - 1, 1.f);
				const Vec out = (along * (c * longer) + across * (s / longer * narrow)) * (radius * rim[i]);
				const Vec normal = (splat.normal + out.unit() * (rings[r].lean + dice(-0.08f, 0.08f))).unit();
				splat.vertices.push_back(vertex(place(middle, rings[r].part, out, limits[i]) + off_surface(high * rings[r].high), normal, shade + rings[r].shade));
			}
		for (int i = 0; i < n; ++i)
		{
			const uint16_t j = uint16_t((i + 1) % n);
			splat.triangles.insert(splat.triangles.end(), {first, uint16_t(first + 1 + i), uint16_t(first + 1 + j)});
			for (int r = 0; r + 1 < count; ++r)
			{
				const uint16_t a = first + 1 + r * n + i, b = first + 1 + r * n + j;
				splat.triangles.insert(splat.triangles.end(), {a, uint16_t(a + n), b, b, uint16_t(a + n), uint16_t(b + n)});
			}
		}
	};

	const float radius = splat.radius * splat.grown;
	blob(splat.at, splat.along, splat.across, radius, splat.stretch, splat.spikes, 1);

	// Specks thrown off where it burst
	const int specks = splat.radius < 9 ? 0 : std::min(2 + int(splat.radius / 9), 7);
	for (int s = 0; s < specks; ++s)
	{
		const float a = (dice() - 0.5f) * (splat.stretch > 1.3f ? 0.45f : 1.f) * TAU;
		const float longer = std::sqrt(splat.stretch);
		const Vec way = (splat.along * std::cos(a) + splat.across * std::sin(a)).unit();
		const float far = radius * dice(1.35f, 2.6f) * (std::cos(a) > 0 ? longer : 1);
		const float size = splat.radius * dice(0.07f, 0.2f), stretch = dice(1.2f, 2.6f);
		Vec there = splat.at + way * far;
		if (wall)
		{
			const float x = (there - splat.at).dot(side);
			if (x < size - splat.left || x > splat.right - size || there.z < splat.low + size || there.z > splat.high - size) continue;
		}
		else if (level_part(splat, way * (far + size)) < 1) continue;
		blob(there, way, splat.normal.cross(way), size, stretch, 0, 0.7f);
	}

	if (wall && splat.run > 0)
	{
		const int runs = 1 + int(dice(0, std::min(splat.radius / 16, 3.f)));
		const float wide = std::clamp(splat.radius * 0.09f, 1.3f, 3.6f);
		for (int r = 0; r < runs; ++r)
		{
			const float x = splat.radius * dice(-0.45f, 0.45f), far = r ? dice(0.3f, 0.85f) : 1.f;
			build_run(splat, side, x, wide * dice(0.75f, 1.2f), splat.radius * 0.35f + splat.run * far, 0.55f);
		}
	}
}

void rebuild(uint32_t id, Splat& splat)
{
	build(splat);
	for (int16_t room : splat.rooms)
	{
		auto& in = rooms[room];
		if (std::find(in.splats.begin(), in.splats.end(), id) == in.splats.end()) in.splats.push_back(id);
	}
	mark_stale(splat);
}

void remove_splat(std::map<uint32_t, Splat>::iterator it)
{
	for (int16_t room : it->second.rooms)
	{
		auto& in = rooms[room];
		in.splats.erase(std::remove(in.splats.begin(), in.splats.end(), it->first), in.splats.end());
		in.stale = true;
		if (in.splats.empty()) rooms.erase(room);
	}
	splats.erase(it);
}

// More blood falls into a splat that is there already.
bool feed(const Splat& more)
{
	const auto room = rooms.find(more.polygon);
	if (room == rooms.end()) return false;
	for (uint32_t id : room->second.splats)
	{
		auto& splat = splats.at(id);
		if (splat.on != more.on || splat.kind != more.kind || splat.sunk > 0 || splat.radius < more.radius * 1.15f || splat.polygon != more.polygon || splat.edge != more.edge) continue;
		if ((splat.at - more.at).length() > splat.radius * 0.6f) continue;
		const float before = splat.radius;
		splat.radius = std::min(std::sqrt(before * before + 0.6f * more.radius * more.radius), std::max(LARGEST, before));
		splat.grown *= before / splat.radius;
		if (splat.on == Splat::wall && splat.radius > 13) splat.run_to = std::max(splat.run_to, more.run_to) + more.radius * 0.5f;
		return true;
	}
	return false;
}

void splatter(const Drop& drop, const Hit& hit)
{
	Dice dice(new_seed());
	const auto& polygon = *get_polygon_data(hit.polygon);
	Splat splat;
	splat.kind = drop.kind;
	splat.polygon = hit.polygon;
	splat.at = hit.at;
	switch (hit.what)
	{
		case Hit::floor:
			splat.on = Splat::floor;
			splat.normal = {0, 0, 1};
			splat.light = polygon.floor_lightsource_index;
			break;
		case Hit::ceiling:
			splat.on = Splat::ceiling;
			splat.normal = {0, 0, -1};
			splat.light = polygon.ceiling_lightsource_index;
			break;
		default:
		{
			const Vec along = (corner(polygon, hit.edge + 1) - corner(polygon, hit.edge)).unit();
			splat.on = Splat::wall;
			splat.normal = {-along.y, along.x, 0};
			splat.edge = int16_t(hit.edge);
		}
	}

	const float fast = drop.speed.length(), straight = -drop.speed.dot(splat.normal);
	splat.radius = drop.fat * (2.3f + 0.9f * std::min(fast / 1500, 1.f)) * dice(0.85f, 1.15f);
	splat.stretch = std::clamp(fast / std::max(straight, 1.f), 1.f, 3.4f);
	const Vec skid = drop.speed + splat.normal * straight;
	const Vec any = std::fabs(splat.normal.z) > 0.5f ? Vec{std::cos(dice(0, TAU)), std::sin(dice(0, TAU)), 0} : Vec{0, 0, 1};
	splat.along = skid.length() > 40 ? skid.unit() : any.unit();
	splat.across = splat.normal.cross(splat.along);
	splat.spikes = splat.radius < 8 ? 0 : int(dice(1, 3 + std::min(fast / 500, 4.f)));
	splat.grown = 0;
	splat.run = splat.sunk = 0;
	splat.run_to = splat.on == Splat::wall && splat.radius > 13 ? splat.radius * dice(0.6f, 4.5f) : 0;
	splat.seed = new_seed();
	splat.born = now;
	splat.dries = now + STAY + int32_t(dice(0, 8 * TICKS_PER_SECOND));
	if (splat.on == Splat::wall && !measure_wall(splat)) return;

	if (!feed(splat))
	{
		add_room(splat, splat.polygon);
		splats.emplace(next_splat++, std::move(splat));
	}

	// It bursts into a finer spray.
	if (!drop.spray && drop.fat > 3 && straight > 550 && drops.size() + sprayed.size() < MOST_DROPS)
	{
		const Vec normal = hit.what == Hit::floor ? Vec{0, 0, 1} : hit.what == Hit::ceiling ? Vec{0, 0, -1} : splat.normal;
		for (int s = int(dice(1, std::min(drop.fat, 9.f) * 0.55f)); s > 0; --s)
		{
			Drop speck = drop;
			speck.at = speck.was = hit.at + normal * 3;
			speck.polygon = speck.was_in = hit.polygon;
			speck.speed = skid * dice(0.15f, 0.55f) + normal * (straight * dice(0.1f, 0.3f)) + dice.cloud() * (straight * 0.13f);
			if (speck.speed.dot(normal) < 60) speck.speed = speck.speed + normal * 120;
			speck.fat = drop.fat * dice(0.18f, 0.36f);
			speck.wait = speck.thread = 0;
			speck.spray = true;
			speck.landed = false;
			sprayed.push_back(speck);
		}
	}
}

void update_splats()
{
	size_t too_many = splats.size() > MOST_SPLATS ? splats.size() - MOST_SPLATS : 0;
	for (auto it = splats.begin(); it != splats.end();)
	{
		auto here = it++;
		auto& splat = here->second;
		const auto& polygon = *get_polygon_data(splat.polygon);
		if (polygon.floor_height >= polygon.ceiling_height) // a door or a crusher closed on it
		{
			remove_splat(here);
			continue;
		}

		bool changed = false;
		if (splat.on == Splat::wall && LINE_IS_VARIABLE_ELEVATION(get_line_data(polygon.line_indexes[splat.edge])))
		{
			Section section;
			if (!find_section(polygon, splat.edge, splat.at.z, section))
			{
				remove_splat(here);
				continue;
			}
			changed = section.low != splat.low || section.high != splat.high;
			splat.low = section.low;
			splat.high = section.high;
		}

		if (too_many)
		{
			--too_many;
			splat.dries = std::min(splat.dries, now);
		}
		if (now >= splat.dries + DRY)
		{
			remove_splat(here);
			continue;
		}
		// What takes long needn't take shape again each tick.
		const bool turn = (now + here->first) % 3 == 0;
		if (now > splat.dries && turn)
		{
			splat.sunk = 7.5f * (now - splat.dries) / DRY;
			changed = true;
		}
		if (splat.grown < 1 && now > splat.born)
		{
			splat.grown = splat.grown > 0.97f ? 1 : splat.grown + (1 - splat.grown) * 0.55f;
			changed = true;
		}
		if (splat.run_to - splat.run > 1 && turn)
		{
			splat.run += std::min((splat.run_to - splat.run) * 0.14f, 9.f);
			changed = true;
		}
		if (changed) rebuild(here->first, splat);
	}
}

// ---- bullet holes ----

// Moves the middle of a hole so that all of it lies within its polygon. A few units are too little to notice.
bool fit_in(const polygon_data& polygon, Vec& at, float size)
{
	for (int tries = 0; tries < 4; ++tries)
	{
		bool fits = true;
		for (int i = 0; i < polygon.vertex_count; ++i)
		{
			const Vec a = corner(polygon, i), side = (corner(polygon, i + 1) - a).unit(), in{-side.y, side.x, 0};
			const float far = Vec{at.x - a.x, at.y - a.y, 0}.dot(in);
			if (far >= size - 0.5f) continue;
			at = at + in * (size - far);
			fits = false;
		}
		if (fits) return true;
	}
	return false;
}

void remove_hole(std::map<uint32_t, Hole>::iterator it)
{
	const auto in = pierced.find(it->second.polygon);
	auto& ids = in->second.holes;
	ids.erase(std::remove(ids.begin(), ids.end(), it->first), ids.end());
	in->second.stale = true;
	if (ids.empty()) pierced.erase(in);
	holes.erase(it);
}

// A hole in a door, a lift or what stands on one moves along, as their pictures do, and goes where they go.
void update_holes()
{
	for (auto it = holes.begin(); it != holes.end();)
	{
		const auto here = it++;
		auto& hole = here->second;
		const auto& polygon = *get_polygon_data(hole.polygon);
		if (hole.edge == NONE)
		{
			if (polygon.floor_height >= polygon.ceiling_height) remove_hole(here);
			continue;
		}
		const auto& line = *get_line_data(polygon.line_indexes[hole.edge]);
		if (!LINE_IS_VARIABLE_ELEVATION(&line) && polygon.type != _polygon_is_platform) continue;

		// What hangs down ends at its lower edge, and what stands up at its upper one.
		const float floor = polygon.floor_height, ceiling = polygon.ceiling_height;
		const float step = std::clamp<float>(line.highest_adjacent_floor, floor, ceiling), lintel = std::clamp<float>(line.lowest_adjacent_ceiling, floor, ceiling);
		const bool hangs = hole.low > floor + 1 || (hole.high >= ceiling - 1 && hole.low != step && lintel < ceiling);
		float moved = 0;
		if (hangs && lintel != hole.low)
		{
			moved = lintel - hole.low;
			hole.low = lintel;
		}
		else if (!hangs && hole.high < ceiling - 1 && step != hole.high)
		{
			moved = step - hole.high;
			hole.high = step;
		}
		if (moved == 0) continue;
		hole.at.z += moved;
		pierced[hole.polygon].stale = true;
	}
}

// ---- shapes in the air ----

BloodMesh& mesh_for(std::vector<BloodMesh>& meshes, uint8_t kind, int16_t light, BloodMesh::Follows follows = BloodMesh::nothing, float height = 0)
{
	const auto shape = kind < kinds.size() ? kinds[kind].shape : shape_descriptor(UNONE); // a hole is of no kind
	const bool liquid = kind < kinds.size() && kinds[kind].liquid;
	for (auto& mesh : meshes)
		if (mesh.shape == shape && mesh.light == light && mesh.follows == follows && mesh.height == height && mesh.vertices.size() < 60000) return mesh;
	static uint32_t last_id = 0;
	meshes.push_back({++last_id, shape, light, liquid, kind < kinds.size() && kinds[kind].shines, follows, height, {}, {}});
	return meshes.back();
}

struct Ring { Vec at; float radius, lean; }; // lean: how much its surface faces ahead

// A round body through rings, closed at both ends.
void add_body(BloodMesh& mesh, const Vec& along, const Vec& tail, const Ring* rings, int count, int sides, const Vec& tip, float shade)
{
	const Vec one = (std::fabs(along.z) < 0.9f ? along.cross({0, 0, 1}) : along.cross({1, 0, 0})).unit(), two = along.cross(one);
	const auto first = uint16_t(mesh.vertices.size());
	mesh.vertices.push_back(vertex(tail, along * -1, shade));
	for (int r = 0; r < count; ++r)
		for (int s = 0; s < sides; ++s)
		{
			const float a = (s + 0.5f * (r & 1)) * TAU / sides;
			const Vec out = one * std::cos(a) + two * std::sin(a);
			mesh.vertices.push_back(vertex(rings[r].at + out * rings[r].radius, (out + along * rings[r].lean).unit(), shade));
		}
	mesh.vertices.push_back(vertex(tip, along, shade));

	const auto last = uint16_t(first + 1 + count * sides);
	for (int s = 0; s < sides; ++s)
	{
		const int t = (s + 1) % sides;
		const auto at = [&](int r, int k) { return uint16_t(first + 1 + r * sides + k); };
		mesh.triangles.insert(mesh.triangles.end(), {first, at(0, t), at(0, s), last, at(count - 1, s), at(count - 1, t)});
		for (int r = 0; r + 1 < count; ++r)
			mesh.triangles.insert(mesh.triangles.end(), {at(r, s), at(r, t), at(r + 1, s), at(r + 1, s), at(r, t), at(r + 1, t)});
	}
}

// strand: the way the strand runs that it hangs in, if it does.
void add_drop(BloodMesh& mesh, const Vec& at, const Vec& speed, const Vec& strand, float fat, float shade)
{
	const float fast = speed.length();
	const bool tied = strand.length() > 1;
	const Vec along = tied ? strand.unit() : fast > 60 ? speed.unit() : Vec{0, 0, 1};
	const float pull = tied ? 1.35f : 1 + std::min(fast / 1500, 1.1f), thin = fat / std::sqrt(pull);
	const Vec tail = at - along * (fat * (0.4f + 1.5f * pull)), tip = at + along * (fat * 1.05f * pull);
	if (fat < 2.2f)
	{
		const Ring ring[] = {{at + along * (fat * 0.2f), thin, 0}};
		add_body(mesh, along, tail, ring, 1, 4, tip, shade);
		return;
	}
	const Ring round[] = {{at - along * (fat * 0.75f * pull), thin * 0.55f, -0.45f}, {at + along * (fat * 0.1f), thin, 0}, {at + along * (fat * 0.72f * pull), thin * 0.72f, 0.9f}};
	add_body(mesh, along, tail, round, 3, fat < 7 ? 6 : 9, tip, shade);
}

// What is drawn out between two drops: thinnest in the middle, and bent the way the strand bends.
// before, after: the drops next to these two on the strand, or the same again.
void add_thread(BloodMesh& mesh, const Vec& before, const Vec& from, float from_fat, const Vec& to, float to_fat, const Vec& after, float thick, float shade)
{
	const Vec leaving = (to - before) * 0.5f, coming = (after - from) * 0.5f;
	constexpr int count = 7;
	Ring rings[count];
	for (int r = 0; r < count; ++r)
	{
		const float t = 0.02f + 0.96f * r / (count - 1), u = 1 - t, end = std::pow(std::fabs(2 * t - 1), 1.6f);
		rings[r].at = from * (u * u * (1 + 2 * t)) + leaving * (t * u * u) + to * (t * t * (3 - 2 * t)) - coming * (t * t * u);
		rings[r].radius = thick + std::max((t < 0.5f ? from_fat : to_fat) * 0.85f - thick, 0.f) * end;
		rings[r].lean = 0;
	}
	add_body(mesh, (to - from).unit(), from, rings, count, thick > 1.2f ? 5 : 4, to, shade);
}

float drag(float fat) { return 0.35f + 4.2f / std::max(fat, 0.8f); } // the air holds fine spray up soonest

void update_drops()
{
	for (size_t i = 0; i < drops.size(); ++i)
	{
		Drop& drop = drops[i];
		if (drop.landed) continue;
		float time = TICK;
		drop.was = drop.at;
		drop.was_in = drop.polygon;
		if (drop.wait > 0)
		{
			drop.wait -= TICK;
			if (drop.wait > 0) continue;
			time = std::max(-drop.wait, 0.001f);
			drop.wait = 0;
		}
		drop.speed = drop.speed * std::exp(-drag(drop.fat) * time);
		drop.speed.z -= GRAVITY * time;
		const Hit hit = fly(drop.polygon, drop.at, drop.at + drop.speed * time);
		drop.at = hit.at;
		drop.polygon = hit.polygon;
		if (hit.what == Hit::air) continue;
		drop.landed = true; // but it is on its way there until the next tick
		if (hit.what != Hit::gone && kinds[drop.kind].stays) splatter(drop, hit);
	}
}

// Takes away what had landed before this tick. The drops of a strand stay next to each other.
void clear_landed()
{
	size_t kept = 0;
	for (size_t i = 0; i < drops.size(); ++i)
	{
		if (drops[i].landed)
		{
			if (kept) drops[kept - 1].thread = 0;
			continue;
		}
		drops[kept++] = drops[i];
	}
	drops.resize(kept);
}

void tear_threads()
{
	for (size_t i = 0; i < drops.size(); ++i)
	{
		Drop& drop = drops[i];
		if (!drop.thread) continue;
		if (i + 1 == drops.size()) { drop.thread = 0; continue; }
		const Drop& next = drops[i + 1];
		if (drop.wait > 0 || next.wait > 0) continue;
		if ((next.at - drop.at).length() > 14 + 13 * drop.thread) drop.thread = 0;
	}
}

void update_crowns()
{
	for (auto& crown : crowns)
		for (auto& point : crown.rim)
		{
			point.was = point.at;
			if (point.at.z <= crown.surface) continue;
			point.speed = point.speed * std::exp(-drag(8) * TICK);
			point.speed.z -= GRAVITY * TICK;
			const Hit hit = fly(point.polygon, point.at, point.at + point.speed * TICK);
			point.at = hit.at;
			point.polygon = hit.polygon;
			if (hit.what == Hit::wall || hit.what == Hit::ceiling) point.speed = {0, 0, std::min(point.speed.z, 0.f)};
			else if (hit.what != Hit::air) point.at.z = crown.surface; // it is back
		}
	crowns.erase(std::remove_if(crowns.begin(), crowns.end(), [](const Crown& crown) {
		return std::all_of(crown.rim.begin(), crown.rim.end(), [&](const Crown::Point& p) { return p.was.z <= crown.surface; });
	}), crowns.end());
}

// The wall, from its foot up over the rim and down inside.
void add_crown(BloodMesh& mesh, const Crown& crown, float fraction)
{
	constexpr int rows = 7;
	static const struct { float high, in, side; } row[rows] = {{0, 0.5f, 1}, {0.45f, 0.62f, 0.7f}, {0.93f, 0.97f, 1.1f}, {1, 1, 0}, {0.93f, 0.97f, -1.1f}, {0.45f, 0.62f, -0.7f}, {0, 0.5f, -1}};
	const auto first = uint16_t(mesh.vertices.size());
	const int count = int(crown.rim.size());
	std::vector<Vec> top(count);
	for (int i = 0; i < count; ++i) top[i] = crown.rim[i].was + (crown.rim[i].at - crown.rim[i].was) * fraction;
	const auto point = [&](int i, int r) {
		const Vec& peak = top[(i + count) % count];
		const Vec away = Vec{peak.x - crown.middle.x, peak.y - crown.middle.y, 0};
		const float high = std::max(peak.z - crown.surface, 0.f), thick = crown.thick * std::min(high / 30, 1.f);
		const Vec out = away.unit();
		// The foot stays behind, so that the wall leans out and is bent.
		const Vec at = crown.middle + away * (0.72f + 0.28f * row[r].in * row[r].in);
		return Vec{at.x, at.y, crown.surface - 1 + high * row[r].high} + out * (thick * row[r].side);
	};
	for (int i = 0; i < count; ++i)
		for (int r = 0; r < rows; ++r)
		{
			const Vec here = point(i, r), along = point(i + 1, r) - point(i - 1, r), over = point(i, std::min(r + 1, rows - 1)) - point(i, std::max(r - 1, 0));
			mesh.vertices.push_back(vertex(here, along.cross(over).unit(), crown.shade + 0.25f * row[r].high));
		}
	for (int i = 0; i < count; ++i)
		for (int r = 0; r + 1 < rows; ++r)
		{
			const auto v = [&](int across, int down) { return uint16_t(first + (i + across) % count * rows + r + down); };
			for (uint16_t k : {v(0, 0), v(1, 0), v(0, 1), v(0, 1), v(1, 0), v(1, 1)}) mesh.triangles.push_back(k);
		}
}

// A round light that faces the eye.
void add_light(BloodMesh& mesh, const Vec& at, float size, float bright, const Vec& eye)
{
	constexpr int sides = 14;
	const Vec toward = (eye - at).unit();
	const Vec across = (std::fabs(toward.z) < 0.9f ? toward.cross({0, 0, 1}) : toward.cross({1, 0, 0})).unit(), up = across.cross(toward);
	const auto first = uint16_t(mesh.vertices.size());
	mesh.vertices.push_back(vertex(at, toward, bright));
	for (const auto& [far, dim] : {std::pair{0.4f, 0.62f}, std::pair{1.f, 0.f}})
		for (int s = 0; s < sides; ++s)
			mesh.vertices.push_back(vertex(at + (across * std::cos(s * TAU / sides) + up * std::sin(s * TAU / sides)) * (size * far), toward, bright * dim));
	for (int s = 0; s < sides; ++s)
	{
		const auto in = uint16_t(first + 1 + s), next = uint16_t(first + 1 + (s + 1) % sides), out = uint16_t(in + sides), last = uint16_t(next + sides);
		mesh.triangles.insert(mesh.triangles.end(), {first, in, next, in, out, next, next, out, last});
	}
}

// The part of the trail that lies in a polygon. It is brightest and widest at its head.
void add_tracer(BloodMesh& mesh, const Tracer& tracer, const Tracer::Piece& piece, float fraction, const Vec& eye)
{
	// One's own shots start at the eye. They are drawn from the gun below it, and soon fly where they really do.
	constexpr float GUN = 260, BELOW = 62, JOINS = 1500;
	const float head = tracer.was + (tracer.at - tracer.was) * fraction, tail = head - tracer.length;
	const float from = std::max({tail, piece.from, tracer.own ? GUN : 60.f}), to = std::min(head, piece.to);
	if (to - from < 1) return;
	const float fade = tracer.moved == now ? 1 : std::max(1 - (now - tracer.moved - 1 + fraction) / (Tracer::FADES - 1), 0.f);

	const auto where = [&](float far) {
		Vec at = tracer.begun + tracer.way * far;
		if (tracer.own) at.z -= BELOW * std::clamp((JOINS - far) / (JOINS - GUN), 0.f, 1.f);
		return at;
	};
	// A ribbon that faces the eye, and is dark at its edges.
	constexpr int rows = 9;
	const auto first = uint16_t(mesh.vertices.size());
	for (int r = 0; r < rows; ++r)
	{
		const float far = from + (to - from) * r / (rows - 1), bright = (far - tail) / tracer.length * fade;
		const Vec middle = where(far), toward = (eye - middle).unit();
		// Never thinner than a few pixels: seen from behind the gun it is short, and has to stand out.
		const Vec out = (where(far + 8) - middle).cross(toward).unit() * std::max(5.f, 0.011f * (middle - eye).length());
		mesh.vertices.push_back(vertex(middle - out, toward, 0));
		mesh.vertices.push_back(vertex(middle, toward, bright));
		mesh.vertices.push_back(vertex(middle + out, toward, 0));
	}
	for (int r = 0; r + 1 < rows; ++r)
		for (int side = 0; side < 2; ++side)
		{
			const auto at = [&](int down, int over) { return uint16_t(first + (r + down) * 3 + side + over); };
			mesh.triangles.insert(mesh.triangles.end(), {at(0, 0), at(0, 1), at(1, 0), at(1, 0), at(0, 1), at(1, 1)});
		}
	// Seen from right behind, all there is of it is its head.
	if (tracer.moved == now && head <= piece.to) add_light(mesh, where(head), std::max(9.f, 0.016f * (where(head) - eye).length()), 1, eye);
}

std::unordered_map<const object_data*, std::vector<Wound>> wounds;

} // namespace

void wound_creature(const object_data* creature, const BloodKind& kind, const world_point3d& at, angle facing, angle elevation)
{
	auto& all = wounds[creature];
	if (all.size() >= MOST_WOUNDS * 2) return; // it is out of sight, or its wounds would have become one

	const float turned = creature->facing * TAU / FULL_CIRCLE, ahead = std::cos(turned), aside = std::sin(turned);
	const auto seen = [&](float (&out)[3], float x, float y, float z) {
		out[0] = x * ahead + y * aside;
		out[1] = y * ahead - x * aside;
		out[2] = z;
	};
	const float yaw = facing * TAU / FULL_CIRCLE, pitch = elevation * TAU / FULL_CIRCLE;
	const auto& stands = creature->location;
	Dice dice(new_seed());
	Wound wound{};
	wound.blood = kind.shape;
	seen(wound.from, at.x - stands.x, at.y - stands.y, at.z - stands.z);
	seen(wound.way, std::cos(yaw) * std::cos(pitch), std::sin(yaw) * std::cos(pitch), std::sin(pitch));
	wound.reach = dice(32, 54) * kind.size;
	wound.born = now;
	all.push_back(wound);
}

std::vector<Wound>* wounds_of(const object_data* creature)
{
	const auto it = wounds.find(creature);
	return it != wounds.end() ? &it->second : nullptr;
}

void settle_wound(std::vector<Wound>& all, size_t index)
{
	const Wound& wound = all[index];
	size_t settled = 0, nearest = index;
	float least = 0;
	for (size_t i = 0; i < all.size(); ++i)
	{
		if (i == index || all[i].model != wound.model) continue;
		++settled;
		const Vec apart{all[i].place[0] - wound.place[0], all[i].place[1] - wound.place[1], all[i].place[2] - wound.place[2]};
		const float far = apart.length() / all[i].reach;
		if (nearest == index || far < least) nearest = i, least = far;
	}
	if (nearest == index || (least > 0.6f && settled < MOST_WOUNDS)) return;
	all[nearest].reach = std::max(all[nearest].reach, std::min(std::hypot(all[nearest].reach, wound.reach * 0.7f), WIDEST));
	all.erase(all.begin() + index);
}

float wound_age(const Wound& wound)
{
	return (now - wound.born) * TICK;
}

void forget_wounds(const object_data* creature)
{
	wounds.erase(creature);
}

void init_blood()
{
	wounds.clear();
	kinds.clear();
	drops.clear();
	sprayed.clear();
	splats.clear();
	rooms.clear();
	holes.clear();
	pierced.clear();
	flying.clear();
	crowns.clear();
	tracers.clear();
	glows.clear();
	standing.clear();
	next_splat = 0;
	now = 0;
}

void shed_blood(const world_point3d& wound, int16_t polygon_index, const BloodKind& kind, angle facing, int strands, bool dying)
{
	if (polygon_index == NONE || drops.size() >= MOST_DROPS) return;
	Dice dice(new_seed());
	const float turned = facing * TAU / FULL_CIRCLE;
	const Vec forward{std::cos(turned), std::sin(turned), 0}, side{-forward.y, forward.x, 0}, middle{float(wound.x), float(wound.y), float(wound.z)};
	const float size = kind.size, stronger = std::sqrt(size);

	Drop drop{};
	drop.kind = find_kind(kind);
	drop.polygon = drop.was_in = polygon_index;

	const auto any_way = [&](float wide, float back) {
		const float a = dice(0, TAU), off = std::sqrt(dice()) * wide;
		const float ahead = std::sqrt(std::max(1 - off * off, 0.02f)) * (dice() < back ? -1 : 1);
		return (side * (std::cos(a) * off) + forward * ahead + Vec{0, 0, std::sin(a) * off * 0.8f + 0.26f}).unit();
	};
	const auto shed = [&](const Vec& from, const Vec& speed, float fat, float wait, float thread) {
		if (drops.size() >= MOST_DROPS) return;
		drop.at = drop.was = middle;
		// The wound can be next to a wall.
		const Hit start = fly(polygon_index, middle, from);
		if (start.what == Hit::air) drop.at = drop.was = start.at;
		drop.polygon = drop.was_in = start.what == Hit::air ? start.polygon : polygon_index;
		drop.speed = speed;
		drop.fat = fat;
		drop.shade = dice(0.66f, 0.8f);
		drop.wait = wait;
		drop.thread = thread;
		drops.push_back(drop);
	};

	const float speed = (dying ? 2150 : 1400) * stronger, opening = (dying ? 24 : 7) * size, lasts = dying ? 0.12f : 0.035f;
	for (int s = 0; s < strands; ++s)
	{
		const Vec way = any_way(0.9f, dying ? 0.5f : 0.7f), from = middle + dice.cloud() * (opening * 0.5f);
		const float fast = speed * std::exp(0.42f * dice.bell()), begin = lasts * std::pow(dice(), 1.6f) + 0.002f;
		const float fat = dice(2.8f, dying ? 7.5f : 5.5f) * size;
		const int count = 4 + int(dice(0, 4.99f));
		for (int k = 0; k < count; ++k)
		{
			const float back = float(k) / (count - 1);
			const Vec apart = (way + dice.cloud() * 0.045f).unit();
			shed(from, apart * (fast * (1 - 0.5f * back)), fat * (1 - 0.35f * back) * (dice() < 0.2f ? dice(1.2f, 1.7f) : dice(0.5f, 1)), begin + back * 0.045f, k + 1 < count ? fat * 0.62f : 0);
		}
	}
	for (int s = strands * 2; s > 0; --s)
		shed(middle, any_way(1, dying ? 0.5f : 0.75f) * (speed * dice(0.5f, 1.7f)), dice(1.4f, 3.2f) * size, lasts * dice() + 0.002f, 0);
	if (dying)
		for (int s = 0; s < 7; ++s)
			shed(middle, any_way(1, 0.5f) * dice(150, 900), dice(8, 17) * size, lasts * dice() + 0.002f, 0);
}

void splash_up(const world_point3d& at, int16_t polygon_index, const BloodKind& kind, int strands, bool large)
{
	if (polygon_index == NONE || drops.size() >= MOST_DROPS) return;
	Dice dice(new_seed());
	const Vec middle{float(at.x), float(at.y), at.z + 4.f}; // just above it: what comes back to the surface is gone
	const float turned = dice(0, TAU), hole = large ? 105 : 26;

	Drop drop{};
	drop.kind = find_kind(kind);
	const auto throw_up = [&](const Vec& off, const Vec& speed, float fat, float wait, float thread) {
		if (drops.size() >= MOST_DROPS) return;
		const Hit start = fly(polygon_index, middle, middle + off);
		drop.at = drop.was = start.what == Hit::air ? start.at : middle;
		drop.polygon = drop.was_in = start.what == Hit::air ? start.polygon : polygon_index;
		drop.speed = speed;
		drop.fat = fat;
		drop.shade = dice(0.6f, 0.8f);
		drop.wait = wait;
		drop.thread = thread;
		drops.push_back(drop);
	};
	const auto leaning = [&](float around, float out) { return Vec{std::cos(around) * out, std::sin(around) * out, 1}.unit(); };
	// It rises out of what it hangs on, which moves like foot; its head is fastest.
	const auto strand = [&](const Vec& off, const Vec& head, const Vec& foot, float fat, float wait, int count) {
		for (int k = 0; k < count; ++k)
		{
			const float back = float(k) / (count - 1);
			const Vec speed = head * (1 - back) + foot * back;
			throw_up(off, speed + dice.cloud() * (speed.length() * 0.012f * (1 - back)), fat * (k ? 0.45f + 0.8f * back : 0.75f), wait, k + 1 < count ? fat * (0.5f + 0.7f * back) : 0);
		}
	};

	// The hole throws up a wall all around it, with a strand at every peak of its rim.
	Crown crown;
	crown.surface = at.z;
	crown.polygon = polygon_index;
	crown.kind = drop.kind;
	crown.shade = dice(0.5f, 0.6f);
	crown.thick = large ? 6.5f : 3.2f;
	crown.middle = middle;
	const float out = large ? 330 : 190, up = (large ? 870 : 560) * dice(0.9f, 1.1f);
	std::vector<float> peaks, highs;
	for (int s = 0; s < strands; ++s)
	{
		peaks.push_back(turned + (s + dice(-0.3f, 0.3f)) * TAU / strands);
		highs.push_back(dice(0.85f, 1.15f));
	}
	for (int s = 0; s < strands; ++s)
	{
		const bool last = s + 1 == strands;
		const float around = peaks[s], next = last ? peaks[0] + TAU : peaks[s + 1];
		for (int k = 0; k < Crown::part; ++k)
		{
			const float t = float(k) / Crown::part, a = around + (next - around) * t, peak = std::fabs(2 * t - 1);
			const float high = highs[s] + (highs[last ? 0 : s + 1] - highs[s]) * t;
			const Vec way{std::cos(a), std::sin(a), 0};
			crown.rim.push_back({middle + way * hole, way * out + Vec{0, 0, up * high * (0.90f + 0.10f * peak * peak)}, polygon_index});
		}
		const Vec way{std::cos(around), std::sin(around), 0}, foot = crown.rim[crown.rim.size() - Crown::part].speed;
		strand(way * hole, foot * dice(1.1f, 1.6f) + way * dice(0, 130), foot, dice(3.4f, 5) * (large ? 1.6f : 1), 0.002f, 5);
	}
	crowns.push_back(crown);

	// What closes over the hole shoots up in the middle.
	for (int s = large ? 2 : 1; s > 0; --s)
	{
		const Vec way = leaning(dice(0, TAU), dice(0, 0.2f));
		strand(dice.cloud() * (hole * 0.12f), way * ((large ? 1560 : 1360) * dice(0.8f, 1.1f)), way * 260, dice(7, 9) * (large ? 1.7f : 1), large ? dice(0.07f, 0.13f) : 0.04f, 8);
	}
	for (int s = strands * 3; s > 0; --s)
	{
		const float around = dice(0, TAU);
		throw_up(Vec{std::cos(around), std::sin(around), 0} * hole, leaning(around, dice(0.1f, 1)) * ((large ? 1500 : 1050) * dice(0.5f, 1.2f)), dice(1.5f, 4) * (large ? 1.4f : 1), dice(0, 0.05f) + 0.002f, 0);
	}
}

void trace_bullet(int16_t projectile_index, const world_point3d& from, int16_t polygon_index, const world_point3d& to, shape_descriptor hit, float length, bool own)
{
	if (polygon_index == NONE) return;
	const Vec start{float(from.x), float(from.y), float(from.z)}, end{float(to.x), float(to.y), float(to.z)};
	const float far = (end - start).length();
	if (far < 1) return;

	// The number can belong to another bullet by now.
	auto it = std::find_if(tracers.begin(), tracers.end(), [&](const Tracer& t) {
		return t.projectile == projectile_index && t.moved == now && (t.begun + t.way * t.at - start).length() <= 8;
	});
	if (it == tracers.end())
	{
		if (tracers.size() >= 64) tracers.erase(tracers.begin());
		BloodKind kind{hit};
		kind.shines = true;
		it = tracers.insert(tracers.end(), {projectile_index, find_kind(kind), own, start, (end - start).unit(), 0, 0, length, now, {}});
	}
	Tracer& tracer = *it;
	tracer.was = tracer.at;
	tracer.at += far;
	tracer.moved = now + 1; // this tick's update_blood() is still to come
	auto& pieces = tracer.pieces;
	pieces.erase(std::remove_if(pieces.begin(), pieces.end(), [&](const Tracer::Piece& p) { return p.to < tracer.was - length; }), pieces.end());

	Vec here = start;
	for (float done = tracer.was; done < tracer.at && polygon_index != NONE && pieces.size() < 64;)
	{
		const auto& polygon = *get_polygon_data(polygon_index);
		float part;
		const int edge = way_out(polygon, here, end, part);
		const float next = edge == NONE ? tracer.at : done + (tracer.at - done) * part;
		pieces.push_back({polygon_index, done, next});
		if (edge == NONE) break;
		here = here + (end - here) * part;
		done = next;
		polygon_index = polygon.adjacent_polygon_indexes[edge];
	}
}

void light_hit(const world_point3d& at, int16_t polygon_index, shape_descriptor hit)
{
	if (polygon_index == NONE) return;
	if (glows.size() >= 32) glows.erase(glows.begin());
	BloodKind kind{hit};
	kind.shines = true;
	glows.push_back({polygon_index, find_kind(kind), {float(at.x), float(at.y), float(at.z)}, now});
}

void pierce(const world_point3d& from, int16_t polygon_index, const world_point3d& to, float size, size_t most)
{
	if (polygon_index == NONE || !most) return;
	const Vec start{float(from.x), float(from.y), float(from.z)}, end{float(to.x), float(to.y), float(to.z)};
	const Vec way = end - start;
	if (way.length() < 1) return;
	const Hit hit = fly(polygon_index, start, end + way.unit() * 40);
	if (hit.what == Hit::air || hit.what == Hit::gone || (hit.at - end).length() > 80) return;

	const auto& polygon = *get_polygon_data(hit.polygon);
	Dice dice(new_seed());
	Hole hole{hit.polygon, NONE, hit.at, {0, 0, hit.what == Hit::floor ? 1.f : -1.f}, {}, size * dice(0.8f, 1.2f), 0, 0, uint8_t(dice(0, 63.99f))};
	if (hit.what == Hit::wall)
	{
		const int16_t side = polygon.side_indexes[hit.edge];
		Section section;
		// Screens and switches stay readable.
		if (side == NONE || SIDE_IS_CONTROL_PANEL(get_side_data(side)) || !find_section(polygon, hit.edge, hit.at.z, section)) return;
		const Vec a = corner(polygon, hit.edge), along = corner(polygon, hit.edge + 1) - a, one = along.unit();
		if (along.length() < 2 * hole.size || section.high - section.low < 2 * hole.size) return;
		const float at = std::clamp(Vec{hit.at.x - a.x, hit.at.y - a.y, 0}.dot(one), hole.size, along.length() - hole.size);
		hole.at = a + one * at;
		hole.at.z = std::clamp(hit.at.z, section.low + hole.size, section.high - hole.size);
		hole.edge = int16_t(hit.edge);
		hole.normal = {-one.y, one.x, 0};
		hole.up = {0, 0, 1};
		hole.low = section.low;
		hole.high = section.high;
	}
	else
	{
		const float a = dice(0, TAU);
		hole.up = {std::cos(a), std::sin(a), 0};
		if (!fit_in(polygon, hole.at, hole.size)) return;
	}

	auto& in = pierced[hit.polygon];
	// Right in another one there is nothing left to break.
	for (uint32_t id : in.holes)
		if (const auto& other = holes.at(id); other.edge == hole.edge && (other.at - hole.at).length() < size * 0.2f) return;
	in.holes.push_back(next_hole);
	in.stale = true;
	holes.emplace(next_hole++, hole);
	while (holes.size() > most) remove_hole(holes.begin());
}

const std::vector<BloodMesh>& bullet_holes(int16_t polygon_index)
{
	static const std::vector<BloodMesh> none;
	const auto it = pierced.find(polygon_index);
	if (it == pierced.end()) return none;
	auto& in = it->second;
	if (!in.stale) return in.meshes;

	in.stale = false;
	in.meshes.clear();
	const auto& polygon = *get_polygon_data(polygon_index);
	for (uint32_t id : in.holes)
	{
		const auto& hole = holes.at(id);
		const bool rides = polygon.type == _polygon_is_platform && hole.edge == NONE;
		auto& mesh = mesh_for(in.meshes, 0, 0, !rides ? BloodMesh::nothing : hole.normal.z > 0 ? BloodMesh::floor : BloodMesh::ceiling, rides ? hole.at.z : 0);
		const Vec across = hole.up.cross(hole.normal);
		const auto first = uint16_t(mesh.vertices.size());
		static const float corners[4][2] = {{-1, -1}, {1, -1}, {1, 1}, {-1, 1}};
		for (const auto& c : corners)
		{
			const Vec p = hole.at + hole.normal + (across * c[0] + hole.up * c[1]) * hole.size;
			mesh.vertices.push_back({{p.x, p.y, p.z}, {hole.normal.x, hole.normal.y, hole.normal.z}, {c[0] + 4 * (hole.shape % 8), c[1] + 4 * (hole.shape / 8)}});
		}
		for (int v : {0, 1, 2, 0, 2, 3}) mesh.triangles.push_back(uint16_t(first + v));
	}
	return in.meshes;
}

void update_blood()
{
	++now;
	tracers.erase(std::remove_if(tracers.begin(), tracers.end(), [](const Tracer& t) { return now - t.moved >= Tracer::FADES; }), tracers.end());
	glows.erase(std::remove_if(glows.begin(), glows.end(), [](const Glow& g) { return now - g.born >= Glow::FADES; }), glows.end());
	for (auto& tracer : tracers)
		if (tracer.moved != now) tracer.was = tracer.at;
	if (!holes.empty()) update_holes();
	standing.clear();
	if (drops.empty() && splats.empty() && crowns.empty()) return;
	clear_landed();
	update_drops();
	update_crowns();
	drops.insert(drops.end(), sprayed.begin(), sprayed.end());
	sprayed.clear();
	tear_threads();
	update_splats();

	flying.clear();
	for (size_t i = 0; i < drops.size(); ++i)
	{
		const Drop& drop = drops[i];
		if (drop.wait > 0) continue;
		flying[drop.polygon].push_back(i);
		if (drop.was_in != drop.polygon) flying[drop.was_in].push_back(i);
	}
	for (size_t i = 0; i < crowns.size(); ++i)
	{
		const auto add = [&](int16_t polygon) {
			auto& here = standing[polygon];
			if (here.empty() || here.back() != i) here.push_back(i);
		};
		add(crowns[i].polygon);
		for (const auto& point : crowns[i].rim) add(point.polygon);
	}
}

bool blood_in_polygon(int16_t polygon_index)
{
	return flying.count(polygon_index) || pierced.count(polygon_index) || rooms.count(polygon_index);
}

bool splash_in_polygon(int16_t polygon_index)
{
	if (standing.count(polygon_index)) return true;
	for (const auto& tracer : tracers)
		for (const auto& piece : tracer.pieces)
			if (piece.polygon == polygon_index) return true;
	for (const auto& glow : glows)
		if (glow.polygon == polygon_index) return true;
	const auto it = flying.find(polygon_index);
	return it != flying.end() && std::any_of(it->second.begin(), it->second.end(), [](size_t i) { return kinds[drops[i].kind].liquid; });
}

const std::vector<BloodMesh>& landed_blood(int16_t polygon_index)
{
	static const std::vector<BloodMesh> none;
	const auto it = rooms.find(polygon_index);
	if (it == rooms.end()) return none;
	auto& room = it->second;
	if (!room.stale) return room.meshes;

	room.stale = false;
	room.meshes.clear();
	for (uint32_t id : room.splats)
	{
		const auto& splat = splats.at(id);
		const bool rides = get_polygon_data(splat.polygon)->type == _polygon_is_platform && splat.on != Splat::wall;
		auto& mesh = rides
			? mesh_for(room.meshes, splat.kind, splat.light, splat.on == Splat::floor ? BloodMesh::floor : BloodMesh::ceiling, splat.at.z)
			: mesh_for(room.meshes, splat.kind, splat.light);
		const auto first = uint16_t(mesh.vertices.size());
		mesh.vertices.insert(mesh.vertices.end(), splat.vertices.begin(), splat.vertices.end());
		for (uint16_t v : splat.triangles) mesh.triangles.push_back(first + v);
	}
	return room.meshes;
}

const std::vector<BloodMesh>& flying_blood(int16_t polygon_index, float fraction, const world_point3d& eye, bool liquid)
{
	static std::vector<BloodMesh> meshes;
	meshes.clear();
	fraction = std::clamp(fraction, 0.f, 1.f);
	const int16_t light = get_polygon_data(polygon_index)->floor_lightsource_index;
	if (const auto here = standing.find(polygon_index); liquid && here != standing.end())
		for (size_t i : here->second) add_crown(mesh_for(meshes, crowns[i].kind, light), crowns[i], fraction);
	const Vec viewer{float(eye.x), float(eye.y), float(eye.z)};
	if (liquid)
		for (const auto& tracer : tracers)
			for (const auto& piece : tracer.pieces)
				if (piece.polygon == polygon_index) add_tracer(mesh_for(meshes, tracer.kind, light), tracer, piece, fraction, viewer);
	if (liquid)
		for (const auto& glow : glows)
			if (glow.polygon == polygon_index)
			{
				// Off the wall a little, or half of it would be in there.
				const Vec toward = viewer - glow.at;
				const float far = toward.length(), fade = std::clamp(1 - (now - glow.born - 1 + fraction) / (Glow::FADES - 1), 0.f, 1.f);
				add_light(mesh_for(meshes, glow.kind, light), glow.at + toward.unit() * std::min(40.f, far / 2), std::max(70.f, 0.045f * far) * (0.6f + 0.4f * fade), fade, viewer);
			}

	const auto it = flying.find(polygon_index);
	if (it == flying.end()) return meshes;
	const auto where = [&](const Drop& d) { return d.was + (d.at - d.was) * fraction; };
	for (size_t i : it->second)
	{
		const Drop& drop = drops[i];
		if (kinds[drop.kind].liquid != liquid) continue;
		const Vec at = where(drop);
		if ((at - viewer).length() < 150 + 8 * drop.fat) continue;
		auto& mesh = mesh_for(meshes, drop.kind, light);
		const Vec last = i && drops[i - 1].thread && drops[i - 1].wait <= 0 ? where(drops[i - 1]) : at;
		const Vec coming = drop.thread && drops[i + 1].wait <= 0 ? where(drops[i + 1]) : at;
		add_drop(mesh, at, drop.speed, coming - last, drop.fat, drop.shade);
		if (!drop.thread || drops[i + 1].wait > 0) continue;
		const Drop& next = drops[i + 1];
		const Vec end = where(next);
		const float far = (end - at).length();
		if (far < 2) continue;
		// The longer it is drawn, the thinner it gets.
		const float thick = drop.thread * std::sqrt(9 / (9 + far * 0.7f));
		const Vec before = i && drops[i - 1].thread ? where(drops[i - 1]) : at;
		const Vec after = next.thread && drops[i + 2].wait <= 0 ? where(drops[i + 2]) : end;
		add_thread(mesh, before, at, drop.fat, end, next.fat, after, thick, drop.shade);
	}
	return meshes;
}
