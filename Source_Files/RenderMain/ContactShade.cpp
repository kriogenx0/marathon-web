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

	The shade where things meet. See ContactShade.h.
*/

#include "OGL_Headers.h"

#ifdef HAVE_OPENGL

#include "ContactShade.h"

#include "LitModels.h"
#include "media.h"
#include "OGL_Model_Def.h"
#include "OGL_Shader.h"
#include "player.h"
#include "RenderPlaceObjs.h"
#include "RenderSortPoly.h"

#include <algorithm>
#include <cmath>
#include <vector>
#include "GLCapture.h" // browser: the three.js renderer records these draws

namespace {

constexpr float REACH = 0.45f * WORLD_ONE; // as in bump.frag: how far from a corner its shade goes
constexpr float DEPTH = 0.5f;              // how much of the light is gone in it
constexpr float STEP = 0.5f * WORLD_ONE;   // a step at least this high shades as much as a wall
constexpr float FAR_OFF = 1e6f;
constexpr int MOST_EDGES = Shader::MOST_WOUNDS; // the uniform that they travel in

constexpr float DARKEST = 0.6f;            // of a shadow, right under what casts it
constexpr float FADED = 0.75f * WORLD_ONE; // so high above the floor nothing casts one
constexpr float SOFT = 0.07f * WORLD_ONE;  // how far one goes beyond what casts it

// A line of the map near a polygon, where something may stand beyond it.
struct Edge {
	float a[2], b[2];
	short line, polygon, beyond; // beyond: NONE if the line is solid
};

struct Near {
	uint32 frame = 0;
	std::vector<Edge> edges; // the polygon's own first
};

uint32 this_frame = 0;
std::vector<Near> near_polygons;
std::vector<Footprint> footprints;

float from_segment(const float (&p)[2], const float (&a)[2], const float (&b)[2])
{
	const float along[2] = {b[0] - a[0], b[1] - a[1]}, square = along[0] * along[0] + along[1] * along[1];
	const float share = square > 0 ? std::clamp(((p[0] - a[0]) * along[0] + (p[1] - a[1]) * along[1]) / square, 0.f, 1.f) : 0;
	return std::hypot(a[0] + share * along[0] - p[0], a[1] + share * along[1] - p[1]);
}

Edge edge_of(short polygon_index, int i)
{
	const polygon_data* polygon = get_polygon_data(polygon_index);
	const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
	const short line = polygon->line_indexes[i];
	return {{float(a.x), float(a.y)}, {float(b.x), float(b.y)}, line, polygon_index,
		LINE_IS_SOLID(get_line_data(line)) ? short(NONE) : polygon->adjacent_polygon_indexes[i]};
}

// The polygon's own lines, and those of its neighbours that are near enough to shade it:
// without them the shade of a wall would end where the map is cut into polygons.
const std::vector<Edge>& edges_near(short polygon_index)
{
	if (near_polygons.size() <= size_t(polygon_index)) near_polygons.resize(polygon_index + 1);
	Near& found = near_polygons[polygon_index];
	if (found.frame == this_frame) return found.edges;
	found.frame = this_frame;
	auto& edges = found.edges;
	edges.clear();

	const int own = get_polygon_data(polygon_index)->vertex_count;
	for (int i = 0; i < own; ++i) edges.push_back(edge_of(polygon_index, i));
	const auto away = [&](const Edge& edge) {
		float least = FAR_OFF;
		for (int i = 0; i < own; ++i)
			least = std::min({least, from_segment(edges[i].a, edge.a, edge.b), from_segment(edge.a, edges[i].a, edges[i].b), from_segment(edge.b, edges[i].a, edges[i].b)});
		return least;
	};
	static std::vector<short> polygons;
	polygons.assign(1, polygon_index);
	for (size_t k = 0; k < polygons.size() && polygons.size() < 24; ++k)
	{
		const int count = get_polygon_data(polygons[k])->vertex_count;
		for (int i = 0; i < count; ++i)
		{
			const Edge edge = k == 0 ? edges[i] : edge_of(polygons[k], i);
			if (k > 0)
			{
				if (std::any_of(edges.begin(), edges.end(), [&](const Edge& other) { return other.line == edge.line; })) continue;
				if (away(edge) >= REACH) continue;
				edges.push_back(edge);
			}
			if (edge.beyond != NONE && std::find(polygons.begin(), polygons.end(), edge.beyond) == polygons.end())
				polygons.push_back(edge.beyond);
		}
	}
	return edges;
}

bool is_sky(int16 transfer_mode)
{
	return transfer_mode == _xfer_landscape || transfer_mode == _xfer_big_landscape;
}

// The edges that shade one surface, as bump.frag wants them.
class Shading {
public:
	// strength: 0 to 1, of an endless wall
	void add(const Edge& edge, float strength)
	{
		if (strength < 0.02f || _count == MOST_EDGES) return;
		float* to = _edges[_count++];
		// Places on the map are whole numbers, so there is room for the strength after the point.
		to[0] = edge.a[0] + 0.98f * std::min(strength, 1.f);
		to[1] = edge.a[1];
		to[2] = edge.b[0];
		to[3] = edge.b[1];
	}
	void send(Shader& shader, float floor, float ceiling)
	{
		const float room[4] = {floor, ceiling, float(_count), DEPTH};
		shader.setVector4(Shader::U_FlashAt, room);
		if (_count) shader.setWounds(_edges[0]);
	}
private:
	float _edges[MOST_EDGES][4] = {};
	int _count = 0;
};

} // namespace

void BeginContactShade(const RenderSortPolyClass& sorted)
{
	++this_frame;
	footprints.clear();
	if (current_player->infravision_duration) return;
	for (const auto& node : sorted.SortedNodes)
		for (const render_object_data* object = node.exterior_objects; object; object = object->next_object)
		{
			const rectangle_definition& rect = object->rectangle;
			if (!rect.ModelPtr || !rect.ModelPtr->Lit || rect.transfer_mode != _textured_transfer) continue;
			if (!rect.Creature || rect.Creature != rect.Carrier) continue;
			const short owner = GET_OBJECT_OWNER(rect.Creature);
			if (owner == _object_is_projectile || owner == _object_is_effect) continue;
			Footprint print;
			if (FindFootprint(rect, print)) footprints.push_back(print);
		}
}

void ShadeNothing(Shader& shader)
{
	static const float none[4] = {0, 0, 0, 0};
	shader.setVector4(Shader::U_FlashAt, none);
}

void ShadeFloorOrCeiling(Shader& shader, short polygon_index, bool ceiling)
{
	const polygon_data* polygon = get_polygon_data(polygon_index);
	const float height = ceiling ? polygon->ceiling_height : polygon->floor_height;
	Shading shading;
	for (const Edge& edge : edges_near(polygon_index))
	{
		float stands = STEP;
		if (edge.beyond != NONE)
		{
			const polygon_data* beyond = get_polygon_data(edge.beyond);
			stands = ceiling ? height - beyond->ceiling_height : beyond->floor_height - height;
			if (beyond->ceiling_height <= beyond->floor_height) stands = STEP; // a closed door
		}
		if (stands <= 0) continue;
		const float middle = ceiling ? height - std::min(stands, STEP) / 2 : height + std::min(stands, STEP) / 2;
		if (line_is_landscaped(edge.polygon, edge.line, world_distance(middle))) continue;
		shading.add(edge, std::min(stands / STEP, 1.f) / 2);
	}
	shading.send(shader, -FAR_OFF, FAR_OFF);
}

void ShadeWall(Shader& shader, short polygon_index, const world_point2d& a, const world_point2d& b, float from, float up_to)
{
	const polygon_data* polygon = get_polygon_data(polygon_index);
	const float along[2] = {float(b.x - a.x), float(b.y - a.y)}, length = std::max(std::hypot(along[0], along[1]), 1.f);
	float out[2] = {-along[1] / length, along[0] / length};
	float middle[2] = {0, 0};
	for (int i = 0; i < polygon->vertex_count; ++i)
	{
		const world_point2d& vertex = get_endpoint_data(polygon->endpoint_indexes[i])->vertex;
		middle[0] += vertex.x / float(polygon->vertex_count), middle[1] += vertex.y / float(polygon->vertex_count);
	}
	if ((middle[0] - a.x) * out[0] + (middle[1] - a.y) * out[1] < 0) out[0] = -out[0], out[1] = -out[1];

	Shading shading;
	const float tall = std::max(up_to - from, 1.f);
	for (const Edge& edge : edges_near(polygon_index))
	{
		const auto before = [&](const float (&end)[2]) { return (end[0] - a.x) * out[0] + (end[1] - a.y) * out[1]; };
		if (std::max(before(edge.a), before(edge.b)) < WORLD_ONE / 64.f) continue; // it is this wall, or in line with it
		const float wall[2][2] = {{float(a.x), float(a.y)}, {float(b.x), float(b.y)}};
		if (std::min({from_segment(edge.a, wall[0], wall[1]), from_segment(edge.b, wall[0], wall[1]), from_segment(wall[0], edge.a, edge.b), from_segment(wall[1], edge.a, edge.b)}) >= REACH) continue;
		float covers = 1;
		if (edge.beyond != NONE)
		{
			const polygon_data* beyond = get_polygon_data(edge.beyond);
			covers = (std::clamp(beyond->floor_height - from, 0.f, tall) + std::clamp(up_to - beyond->ceiling_height, 0.f, tall)) / tall;
		}
		if (covers <= 0 || line_is_landscaped(edge.polygon, edge.line, world_distance((from + up_to) / 2))) continue;
		shading.add(edge, std::min(covers, 1.f));
	}
	shading.send(shader, is_sky(polygon->floor_transfer_mode) ? -FAR_OFF : polygon->floor_height,
		is_sky(polygon->ceiling_transfer_mode) ? FAR_OFF : polygon->ceiling_height);
}

void RenderShadows(short polygon_index)
{
	if (footprints.empty()) return;
	const polygon_data* polygon = get_polygon_data(polygon_index);
	if (is_sky(polygon->floor_transfer_mode)) return;
	if (polygon->media_index != NONE && get_media_data(polygon->media_index)->height > polygon->floor_height) return;

	float corners[MAXIMUM_VERTICES_PER_POLYGON][2], low[2] = {FAR_OFF, FAR_OFF}, high[2] = {-FAR_OFF, -FAR_OFF};
	for (int i = 0; i < polygon->vertex_count; ++i)
	{
		const world_point2d& vertex = get_endpoint_data(polygon->endpoint_indexes[i])->vertex;
		corners[i][0] = vertex.x, corners[i][1] = vertex.y;
		for (int c = 0; c < 2; ++c) low[c] = std::min(low[c], corners[i][c]), high[c] = std::max(high[c], corners[i][c]);
	}

	float winds = 0; // whether its corners go round one way or the other
	for (int i = 0; i < polygon->vertex_count; ++i)
	{
		const auto &a = corners[i], &b = corners[(i + 1) % polygon->vertex_count];
		winds += (a[0] - low[0]) * (b[1] - low[1]) - (b[0] - low[0]) * (a[1] - low[1]);
	}
	winds = winds < 0 ? -1 : 1;

	struct Corner { float at[3], across[3]; }; // across: from -1 to 1 over the shadow, and how dark it is
	static std::vector<Corner> triangles;
	triangles.clear();
	for (const Footprint& print : footprints)
	{
		const float above = print.bottom - polygon->floor_height;
		if (above > FADED || above < -WORLD_ONE / 16.f) continue;
		const float near_floor = 1 - std::max(above, 0.f) / FADED;
		const float dark = DARKEST * near_floor * near_floor;
		const float soft = SOFT + 0.35f * std::max(above, 0.f);
		const float half[2] = {1.15f * print.half[0] + soft, 1.15f * print.half[1] + soft};
		const float widest = std::hypot(half[0], half[1]);
		if (print.at[0] + widest < low[0] || print.at[0] - widest > high[0] || print.at[1] + widest < low[1] || print.at[1] - widest > high[1]) continue;

		// Only what lies on this polygon: its neighbours draw the rest, at their own height.
		std::vector<Corner> shape, rest;
		for (const auto& [x, y] : {std::pair{-1.f, -1.f}, {1.f, -1.f}, {1.f, 1.f}, {-1.f, 1.f}})
			shape.push_back({{print.at[0] + x * half[0] * print.ahead[0] - y * half[1] * print.ahead[1],
				print.at[1] + x * half[0] * print.ahead[1] + y * half[1] * print.ahead[0], float(polygon->floor_height)}, {x, y, dark}});
		for (int i = 0; i < polygon->vertex_count && !shape.empty(); ++i)
		{
			const auto &a = corners[i], &b = corners[(i + 1) % polygon->vertex_count];
			const auto inside = [&](const Corner& p) { return winds * ((b[0] - a[0]) * (p.at[1] - a[1]) - (b[1] - a[1]) * (p.at[0] - a[0])); };
			rest.clear();
			for (size_t k = 0; k < shape.size(); ++k)
			{
				const Corner &p = shape[k], &q = shape[(k + 1) % shape.size()];
				const float in = inside(p), then = inside(q);
				if (in >= 0) rest.push_back(p);
				if ((in >= 0) == (then >= 0)) continue;
				const float share = in / (in - then);
				Corner cut = p;
				for (int c = 0; c < 2; ++c) cut.at[c] += share * (q.at[c] - p.at[c]), cut.across[c] += share * (q.across[c] - p.across[c]);
				rest.push_back(cut);
			}
			shape.swap(rest);
		}
		for (size_t k = 2; k < shape.size(); ++k)
			for (const size_t corner : {size_t(0), k - 1, k}) triangles.push_back(shape[corner]);
	}
	if (triangles.empty()) return;

	glEnable(GL_BLEND);
	glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
	glDisable(GL_ALPHA_TEST);
	glDisable(GL_CULL_FACE);
	glDepthMask(GL_FALSE);
	Shader* s = Shader::get(Shader::S_Shadow);
	s->enable();
	s->setFloat(Shader::U_Depth, -2); // over the floor, and under the blood and holes in it
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glVertexPointer(3, GL_FLOAT, sizeof(Corner), triangles[0].at);
	glTexCoordPointer(3, GL_FLOAT, sizeof(Corner), triangles[0].across);
	glDrawArrays(GL_TRIANGLES, 0, GLsizei(triangles.size()));
	glDepthMask(GL_TRUE);
	glEnable(GL_ALPHA_TEST);
	glEnable(GL_CULL_FACE);
	Shader::disable();
}

#endif
