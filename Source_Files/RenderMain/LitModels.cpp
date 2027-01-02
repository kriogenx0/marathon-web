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

	Animated models lit by their shape. See LitModels.h.
*/

#include "OGL_Headers.h"

#ifdef HAVE_OPENGL

#include "LitModels.h"
#include "TracedLight.h"
#include "ShotLights.h"

#include "blood.h"
#include "csmisc.h"
#include "lightsource.h"
#include "map.h"
#include "monsters.h"
#include "OGL_Model_Def.h"
#include "OGL_Setup.h"
#include "OGL_Shader.h"
#include "OGL_Textures.h"
#include "player.h"
#include "render.h"
#include "scottish_textures.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <unordered_map>
#include "GLCapture.h" // browser: the three.js renderer records these draws

namespace {

// Moments kept from one frame of the sprite to the next. Bones turn between
// them; in between vertices move straight, which over so little doesn't show.
constexpr short STEPS = 2;
constexpr uint64_t RECENT = MACHINE_TICKS_PER_SECOND / 4; // a pose drawn so lately may still be on its way to the screen

constexpr float BEFORE = 600; // how far before the spot where the game says it hits, a shot can meet the model

static_assert(MOST_WOUNDS == Shader::MOST_WOUNDS);

// So far away is a bone whose part of the body doesn't show.
constexpr float HIDDEN = 1e5f;

struct PosedVertex {
	GLshort position[3];
	GLshort normal[3];
};

const GLvoid* offset(size_t bytes)
{
	return reinterpret_cast<const GLvoid*>(bytes);
}

// To the nearest whole number, for up to 32767. Each model in motion takes tens of
// thousands of these, which a check of the range for each would make twice as slow.
GLshort to_short(float number)
{
	number += 3 << 22; // from there on, the lowest bits of a float are whole numbers
	int32_t bits;
	std::memcpy(&bits, &number, sizeof(bits));
	return GLshort(bits);
}

GLuint fill_buffer(GLenum target, const void* data, size_t bytes)
{
	GLuint buffer = 0;
	glGenBuffersARB(1, &buffer);
	glBindBufferARB(target, buffer);
	glBufferDataARB(target, bytes, data, GL_STATIC_DRAW_ARB);
	return buffer;
}

} // namespace

// The bones come in the order in which the model's tree is walked.
static std::vector<short> parents_of(const Model3D& model)
{
	std::vector<short> parents, stack;
	short parent = NONE;
	for (const auto& bone : model.Bones)
	{
		if (TEST_FLAG(bone.Flags, Model3D_Bone::Pop))
		{
			parent = stack.empty() ? NONE : stack.back();
			if (!stack.empty()) stack.pop_back();
		}
		if (TEST_FLAG(bone.Flags, Model3D_Bone::Push)) stack.push_back(parent);
		parents.push_back(parent);
		parent = short(parents.size()) - 1;
	}
	return parents;
}

// The model has every triangle's corners apart; most share a vertex.
void ModelPoses::weld(Model3D& model)
{
	std::map<std::tuple<GLushort, GLfloat, GLfloat>, GLushort> vertices;
	std::vector<GLushort> indices;
	_parents = parents_of(model);
	std::vector<std::array<GLfloat, 4>> coordinates; // and where the vertex is at rest
	_corners.clear();
	for (GLushort corner : model.VertIndices)
	{
		const GLfloat u = model.TxtrCoords[corner * 2], v = model.TxtrCoords[corner * 2 + 1];
		auto added = vertices.insert({{model.VtxSrcIndices[corner], u, v}, GLushort(_corners.size())});
		if (added.second)
		{
			_corners.push_back(corner);
			coordinates.push_back({u, v});
		}
		indices.push_back(added.first->second);
	}
	_index_count = GLsizei(indices.size());
	_indices = indices;
	_index_buffer = fill_buffer(GL_ELEMENT_ARRAY_BUFFER_ARB, indices.data(), indices.size() * sizeof(GLushort));
	// Positions are kept in 16 bits. Limbs can reach past the box around the model.
	float furthest = 1;
	for (int i = 0; i < 2; ++i)
		for (int c = 0; c < 3; ++c)
			furthest = std::max(furthest, std::fabs(model.BoundingBox[i][c]));
	_scale = furthest * 2 / 32767;

	// Two of the numbers share one, 12 bits each.
	model.FindPositions_Neutral(true);
	const auto share = [&](size_t i, int c) { return std::clamp(model.Positions[_corners[i] * 3 + c] / extent(), -1.f, 1.f) * 2047.5f + 2047.5f; };
	for (size_t i = 0; i < _corners.size(); ++i)
	{
		coordinates[i][2] = std::round(share(i, 0)) * 4096 + std::round(share(i, 1));
		coordinates[i][3] = share(i, 2);
	}
	_texture_buffer = fill_buffer(GL_ARRAY_BUFFER_ARB, coordinates.data(), coordinates.size() * sizeof(coordinates[0]));

	_skin.clear();
	if (model.VtxSrcIndices.empty()) return;
	const size_t bones = model.Bones.size();
	_skin.resize(_corners.size());
	for (size_t i = 0; i < _corners.size(); ++i)
	{
		SkinVertex& vertex = _skin[i];
		vertex.first = vertex.second = bones;
		const size_t index = model.VtxSrcIndices[_corners[i]];
		if (index >= model.VtxSources.size()) continue;
		const auto& source = model.VtxSources[index];
		std::copy_n(source.Position, 3, vertex.position);
		if (!model.NormSources.empty()) std::copy_n(&model.NormSources[_corners[i] * 3], 3, vertex.normal);
		if (source.Bone0 < 0 || size_t(source.Bone0) >= bones) continue;
		vertex.first = vertex.second = source.Bone0;
		if (source.Bone1 < 0 || size_t(source.Bone1) >= bones || source.Blend == 0) continue;
		vertex.second = source.Bone1;
		vertex.blend = source.Blend;
	}
}

static void find_turn(const GLshort (&angles)[3], float (&turn)[4])
{
	// Around z, then x, then y.
	const auto half = [](GLshort angle) { return angle * float(M_PI) / FULL_CIRCLE; };
	const float cx = std::cos(half(angles[0])), sx = std::sin(half(angles[0])), cy = std::cos(half(angles[1])), sy = std::sin(half(angles[1])), cz = std::cos(half(angles[2])), sz = std::sin(half(angles[2]));
	const float w = cx * cz, x = sx * cz, y = -sx * sz, z = cx * sz;
	turn[0] = cy * w - sy * y;
	turn[1] = cy * x + sy * z;
	turn[2] = cy * y + sy * w;
	turn[3] = cy * z - sy * x;
}

static float between_turns(const BonePose& a, const BonePose& b) // the cosine of half the angle
{
	return a.turn[0] * b.turn[0] + a.turn[1] * b.turn[1] + a.turn[2] * b.turn[2] + a.turn[3] * b.turn[3];
}

static bool is_hidden(const BonePose& bone)
{
	return std::max({std::fabs(bone.offset[0]), std::fabs(bone.offset[1]), std::fabs(bone.offset[2])}) > HIDDEN;
}

static BonePose mix_bones(const BonePose& a, const BonePose& b, float share)
{
	BonePose bone;
	const float cosine = between_turns(a, b), angle = std::acos(std::min(std::fabs(cosine), 1.f));
	float first = 1 - share, second = share;
	if (angle > 0.01f) first = std::sin(first * angle) / std::sin(angle), second = std::sin(second * angle) / std::sin(angle);
	if (cosine < 0) second = -second;
	float length = 0;
	for (int c = 0; c < 4; ++c) bone.turn[c] = first * a.turn[c] + second * b.turn[c], length += bone.turn[c] * bone.turn[c];
	for (float& c : bone.turn) c /= std::sqrt(length);
	for (int c = 0; c < 3; ++c) bone.offset[c] = a.offset[c] + (b.offset[c] - a.offset[c]) * share;
	return bone;
}

short ModelPoses::way_to_show(short sequence, short object) const
{
	const auto found = others.find(sequence);
	if (found == others.end() || object < 0) return sequence;
	// The golden ratio: neighbours, which often are of one troop, each get another.
	const uint32_t spread = uint16_t((uint32_t(object) * 2654435769u) >> 16);
	const size_t way = spread * (found->second.size() + 1) >> 16;
	return way ? found->second[way - 1] : sequence;
}

PoseMoment ModelPoses::moment_of(const Model3D& model, short sequence, short frame, short next_frame, float mix) const
{
	const short frames = std::max<short>(const_cast<Model3D&>(model).NumSeqFrames(sequence), 1);
	frame = PIN(frame, 0, frames - 1);
	next_frame = PIN(next_frame, 0, frames - 1);
	short step = short(std::lround(std::clamp(mix, 0.f, 1.f) * WHOLE_STEP));
	if (step == WHOLE_STEP) frame = next_frame;
	if (step == WHOLE_STEP || frame == next_frame) step = 0;
	if (!step) next_frame = frame;
	return {sequence, frame, next_frame, step};
}

void ModelPoses::find_bones(const Model3D& model, PoseMoment moment, std::vector<BonePose>& bones)
{
	const auto [sequence, frame, next_frame, step] = moment;
	const size_t count = model.Bones.size();
	bones.assign(count + 1, BonePose());
	if (const_cast<Model3D&>(model).NumSeqFrames(sequence) <= 0) return;
	const auto &here = model.SeqFrames[model.SeqFrmPointers[sequence] + frame], &next = model.SeqFrames[model.SeqFrmPointers[sequence] + next_frame];
	const float mix = float(step) / WHOLE_STEP;
	const auto set = [&](BonePose& bone, const Model3D_Frame& a, const Model3D_Frame& b) {
		BonePose first, second;
		find_turn(a.Angles, first.turn);
		std::copy_n(a.Offset, 3, first.offset);
		if (!step) { bone = first; return; }
		find_turn(b.Angles, second.turn);
		std::copy_n(b.Offset, 3, second.offset);
		if (is_hidden(first) == is_hidden(second)) bone = mix_bones(first, second, mix);
		// What shows in one of them only, as a flash does, shows close to that one.
		else if (is_hidden(second)) bone = mix < 0.25f ? first : second;
		else bone = mix > 0.75f ? second : first;
	};
	if ((here.Frame + 1) * count > model.Frames.size() || (next.Frame + 1) * count > model.Frames.size()) return;
	for (size_t k = 0; k < count; ++k) set(bones[k], model.Frames[here.Frame * count + k], model.Frames[next.Frame * count + k]);
	set(bones[count], here, next);
}

float ModelPoses::apart(const std::vector<BonePose>& a, const std::vector<BonePose>& b) const
{
	float most = 0;
	for (size_t k = 0; k < std::min(a.size(), b.size()); ++k)
	{
		if (is_hidden(a[k]) || is_hidden(b[k])) continue;
		most = std::max(most, 2 * std::acos(std::min(std::fabs(between_turns(a[k], b[k])), 1.f)) * 180 / float(M_PI));
		// A fist's width counts as much as a quarter of a right angle.
		most = std::max(most, std::hypot(a[k].offset[0] - b[k].offset[0], a[k].offset[1] - b[k].offset[1], a[k].offset[2] - b[k].offset[2]) / 5);
	}
	return most;
}

void ModelPoses::blend(const std::vector<BonePose>& from, const std::vector<BonePose>& to, float share, std::vector<BonePose>& bones) const
{
	// What didn't show before, such as another gun, is at once where it belongs.
	bones = to;
	if (from.size() != to.size()) return;
	std::vector<bool> at_once(to.size());
	for (size_t k = 0; k < to.size(); ++k)
	{
		const short parent = k < _parents.size() ? _parents[k] : short(NONE);
		at_once[k] = is_hidden(from[k]) || is_hidden(to[k]) || (parent != NONE && at_once[parent]);
		if (!at_once[k]) bones[k] = mix_bones(from[k], to[k], share);
	}
}

float ModelPoses::first_flash(const Model3D& model, short sequence) const
{
	const auto first = flashes.lower_bound({sequence, 0});
	if (first == flashes.end() || first->first.first != sequence) return 1e3f;
	return float(first->first.second) / std::max(const_cast<Model3D&>(model).NumSeqFrames(sequence) - 1, 1);
}

void ModelPoses::bend(Model3D& model, const std::vector<BonePose>* bones, std::vector<BentVertex>& vertices) const
{
	vertices.resize(_corners.size());
	if (_skin.empty())
	{
		// It has nothing that could bend.
		const bool normals = model.Normals.size() == model.Positions.size();
		for (size_t i = 0; i < _corners.size(); ++i)
		{
			std::copy_n(&model.Positions[_corners[i] * 3], 3, vertices[i].position);
			if (normals) std::copy_n(&model.Normals[_corners[i] * 3], 3, vertices[i].normal);
			else std::fill_n(vertices[i].normal, 3, 0.f);
		}
		return;
	}

	using Matrix = Model3D_Transform;
	const auto multiply = [](const Matrix& a, const Matrix& b) {
		Matrix product;
		for (int i = 0; i < 3; ++i)
			for (int j = 0; j < 4; ++j)
				product.M[i][j] = a.M[i][0] * b.M[0][j] + a.M[i][1] * b.M[1][j] + a.M[i][2] * b.M[2][j] + (j == 3 ? a.M[i][3] : 0);
		return product;
	};
	const auto matrix = [](const BonePose& bone, const GLfloat* around) {
		const auto [w, x, y, z] = bone.turn;
		Matrix m;
		const float turn[3][3] = {
			{1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)},
			{2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)},
			{2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)}};
		for (int i = 0; i < 3; ++i)
		{
			std::copy_n(turn[i], 3, m.M[i]);
			m.M[i][3] = bone.offset[i] + (around ? around[i] - turn[i][0] * around[0] - turn[i][1] * around[1] - turn[i][2] * around[2] : 0);
		}
		return m;
	};
	static std::vector<Matrix> places, turns; // of each bone; the last is for what has none
	const size_t count = model.Bones.size();
	places.assign(count + 1, model.TransformPos);
	turns.assign(count + 1, model.TransformNorm);
	if (bones && bones->size() == count + 1)
	{
		places[count] = multiply(model.TransformPos, matrix((*bones)[count], nullptr));
		turns[count] = multiply(model.TransformNorm, matrix((*bones)[count], nullptr));
		static std::vector<Matrix> world;
		world.resize(count);
		for (size_t k = 0; k < count; ++k)
		{
			world[k] = matrix((*bones)[k], model.Bones[k].Position);
			if (_parents[k] != NONE) world[k] = multiply(world[_parents[k]], world[k]);
			places[k] = multiply(places[count], world[k]);
			turns[k] = multiply(turns[count], world[k]);
		}
	}

	for (size_t i = 0; i < _skin.size(); ++i)
	{
		const auto& [p, n, first, second, blend] = _skin[i];
		const auto &a = places[first].M, &na = turns[first].M;
		auto& [at, way] = vertices[i];
		for (int c = 0; c < 3; ++c)
		{
			at[c] = a[c][0] * p[0] + a[c][1] * p[1] + a[c][2] * p[2] + a[c][3];
			way[c] = na[c][0] * n[0] + na[c][1] * n[1] + na[c][2] * n[2];
		}
		if (first == second) continue;
		const auto &b = places[second].M, &nb = turns[second].M;
		for (int c = 0; c < 3; ++c)
		{
			at[c] += (b[c][0] * p[0] + b[c][1] * p[1] + b[c][2] * p[2] + b[c][3] - at[c]) * blend;
			way[c] += (nb[c][0] * n[0] + nb[c][1] * n[1] + nb[c][2] * n[2] - way[c]) * blend;
		}
	}
}

bool ModelPoses::find_place(Model3D& model, const rectangle_definition& rect, const float (&from)[3], const float (&way)[3], float reach, float (&place)[3], float (&behind)[3])
{
	if (_corners.empty()) weld(model);
	static std::vector<BonePose> bones;
	static std::vector<BentVertex> points, at_rest;
	if (rect.Motion && !rect.Motion->now.bones.empty()) bones = rect.Motion->now.bones;
	else find_bones(model, moment_of(model, rect.ModelSequence, rect.ModelFrame, rect.NextModelFrame, rect.MixFrac), bones);
	bend(model, &bones, points);
	const auto hidden = [&](const GLfloat* p) { return std::max({std::fabs(p[0]), std::fabs(p[1]), std::fabs(p[2])}) >= extent(); };
	const auto dot = [](const float* a, const float* b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; };

	// The first triangle on its way, from well before the creature on.
	float first = 1e9f, share[3] = {1, 0, 0};
	size_t corners[3] = {0, 0, 0};
	for (size_t t = 0; t + 2 < _indices.size(); t += 3)
	{
		const GLfloat *a = points[_indices[t]].position, *b = points[_indices[t + 1]].position, *c = points[_indices[t + 2]].position;
		const float ab[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]}, ac[3] = {c[0] - a[0], c[1] - a[1], c[2] - a[2]};
		const float across[3] = {way[1] * ac[2] - way[2] * ac[1], way[2] * ac[0] - way[0] * ac[2], way[0] * ac[1] - way[1] * ac[0]};
		const float area = dot(ab, across);
		if (std::fabs(area) < 1e-6f || hidden(a) || hidden(b) || hidden(c)) continue;
		const float to[3] = {from[0] - a[0], from[1] - a[1], from[2] - a[2]};
		const float v = dot(to, across) / area;
		const float turned[3] = {to[1] * ab[2] - to[2] * ab[1], to[2] * ab[0] - to[0] * ab[2], to[0] * ab[1] - to[1] * ab[0]};
		const float w = dot(way, turned) / area, far = dot(ac, turned) / area;
		if (v < 0 || w < 0 || v + w > 1 || far < -BEFORE || far >= first) continue;
		first = far;
		share[0] = 1 - v - w, share[1] = v, share[2] = w;
		for (int k = 0; k < 3; ++k) corners[k] = _indices[t + k];
	}
	if (first == 1e9f)
	{
		float least = 1e18f;
		for (size_t corner = 0; corner < points.size(); ++corner)
		{
			const GLfloat* p = points[corner].position;
			if (hidden(p)) continue;
			const float to[3] = {p[0] - from[0], p[1] - from[1], p[2] - from[2]};
			const float along = dot(to, way), apart = dot(to, to) - along * along + 0.1f * std::max(along, 0.f);
			if (apart < least) least = apart, corners[0] = corner;
		}
	}
	const auto middle = [&](const std::vector<BentVertex>& at, float (&out)[3]) {
		for (int c = 0; c < 3; ++c)
			out[c] = share[0] * at[corners[0]].position[c] + share[1] * at[corners[1]].position[c] + share[2] * at[corners[2]].position[c];
	};
	const auto apart = [](const float* a, const float* b) { return std::hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };

	float hit[3];
	middle(points, hit);
	bend(model, nullptr, at_rest);
	middle(at_rest, place);
	float least = reach;
	for (size_t corner = 0; corner < points.size(); ++corner)
		if (const float far = apart(points[corner].position, hit); far < least && apart(at_rest[corner].position, place) > 2 * reach)
			least = far, std::copy_n(at_rest[corner].position, 3, behind);
	return least < reach;
}

float PoseReach::toward(float angle, float from, float up_to) const
{
	// Between two of the ways, what both allow is farther out than either.
	const float apart = 2 * float(M_PI) / WAYS, way = angle / apart, before = std::floor(way);
	const float past = (way - before) * apart;
	const int first = ((int(before) % WAYS) + WAYS) % WAYS, second = (first + 1) % WAYS;
	const float a = std::sin(apart - past) / std::sin(apart), b = std::sin(past) / std::sin(apart);
	const float tall = std::max(high - low, 1.f) / LEVELS;
	float most = NOTHING;
	for (int level = 0; level < LEVELS; ++level)
	{
		if (low + (level + 1) * tall < from || low + level * tall > up_to || to[level][first] == NOTHING) continue;
		most = std::max(most, a * to[level][first] + b * to[level][second]);
	}
	return most;
}

void ModelPoses::find_gas(const Model3D& model, const ImageDescriptor& glow)
{
	if (!_gas.empty() || !glow.IsPresent() || glow.GetFormat() != ImageDescriptor::RGBA8) return;
	const uint32* pixels = glow.GetBuffer();
	const int width = glow.GetWidth(), height = glow.GetHeight();
	_gas.resize(model.TxtrCoords.size() / 2);
	for (size_t i = 0; i < _gas.size(); ++i)
	{
		const int x = std::clamp(int(model.TxtrCoords[i * 2] * width), 0, width - 1), y = std::clamp(int(model.TxtrCoords[i * 2 + 1] * height), 0, height - 1);
		const auto at = reinterpret_cast<const uint8*>(pixels + y * width + x);
		_gas[i] = at[0] > 127 && (at[1] > 240 || (at[1] > 102 && at[2] > 199)); // as lit_model.frag tells it
	}
}

const ModelPoses::Pose& ModelPoses::pose(Model3D& model, PoseMoment moment)
{
	const auto known = _poses.find(moment);
	if (known == _poses.end()) forget_old_poses();
	Pose& pose = known == _poses.end() ? _poses[moment] : known->second;
	if (known == _poses.end())
	{
		static std::vector<BonePose> bones;
		find_bones(model, moment, bones);
		fill(pose, model, &bones);
	}
	pose.used = machine_tick_count();
	return pose;
}

const ModelPoses::Pose& ModelPoses::pose(Model3D& model, const ModelMotion::Shown& shown)
{
	if (shown.bones.empty()) return pose(model, shown.moment);
	const auto known = _moving.find(shown.id);
	if (known == _moving.end())
		for (auto it = _moving.begin(); it != _moving.end();)
		{
			if (it->second.used + RECENT >= machine_tick_count()) { ++it; continue; }
			glDeleteBuffersARB(1, &it->second.buffer);
			_all_bytes -= pose_bytes();
			it = _moving.erase(it);
		}
	Pose& pose = known == _moving.end() ? _moving[shown.id] : known->second;
	if (known == _moving.end()) fill(pose, model, &shown.bones, true);
	pose.used = machine_tick_count();
	return pose;
}

void ModelPoses::fill(Pose& pose, Model3D& model, const std::vector<BonePose>* bones, bool quick)
{
	static std::vector<BentVertex> bent;
	static std::vector<PosedVertex> vertices;
	bend(model, bones, bent);
	vertices.resize(bent.size());
	const float size = 1 / _scale;
	for (size_t i = 0; i < bent.size(); ++i)
	{
		const auto& [at, way] = bent[i];
		const bool hidden = std::fabs(at[0]) + std::fabs(at[1]) + std::fabs(at[2]) >= extent();
		for (int c = 0; c < 3; ++c)
		{
			vertices[i].position[c] = to_short(hidden ? std::clamp(at[c] * size, -32767.f, 32767.f) : at[c] * size);
			vertices[i].normal[c] = to_short(way[c] * 32000);
		}
	}
	pose.buffer = fill_buffer(GL_ARRAY_BUFFER_ARB, vertices.data(), vertices.size() * sizeof(PosedVertex));
	_all_bytes += pose_bytes();

	PoseReach& reach = pose.reach;
	for (auto& level : reach.to) level.fill(PoseReach::NOTHING);
	static std::vector<const GLfloat*> solid;
	solid.clear();
	for (size_t i = 0; i < bent.size(); i += quick ? 4 : 1)
	{
		const GLfloat* p = bent[i].position;
		if (std::max({std::fabs(p[0]), std::fabs(p[1]), std::fabs(p[2])}) >= extent() || (_corners[i] < _gas.size() && _gas[_corners[i]])) continue;
		if (solid.empty()) reach.low = reach.high = p[2];
		reach.low = std::min(reach.low, p[2]);
		reach.high = std::max(reach.high, p[2]);
		solid.push_back(p);
	}
	const float levels = PoseReach::LEVELS / std::max(reach.high - reach.low, 1.f);
	float way[PoseReach::WAYS][2];
	for (int k = 0; k < PoseReach::WAYS; ++k)
		way[k][0] = std::cos(2 * float(M_PI) * k / PoseReach::WAYS), way[k][1] = std::sin(2 * float(M_PI) * k / PoseReach::WAYS);
	for (const GLfloat* p : solid)
	{
		auto& to = reach.to[std::min(int((p[2] - reach.low) * levels), PoseReach::LEVELS - 1)];
		for (int k = 0; k < PoseReach::WAYS; ++k) to[k] = std::max(to[k], p[0] * way[k][0] + p[1] * way[k][1]);
	}
}

// The poses kept before and after what the rectangle has, and how far it is from one to the other.
ModelPoses::Shown ModelPoses::shown(Model3D& model, const rectangle_definition& rect)
{
	if (_corners.empty()) weld(model);
	if (const ModelMotion* motion = rect.Motion)
	{
		const Pose& now = pose(model, motion->now);
		if (motion->share >= 1 || (motion->now.bones.empty() && motion->last.bones.empty() && motion->now.moment == motion->last.moment)) return {&now, &now, 0};
		return {&pose(model, motion->last), &now, motion->share};
	}
	const auto [sequence, frame, next_frame, step] = moment_of(model, rect.ModelSequence, rect.ModelFrame, rect.NextModelFrame, rect.MixFrac);
	const auto at = [&, sequence = sequence, frame = frame, next_frame = next_frame](short k) -> const Pose& {
		if (k == 0 || k == STEPS) return pose(model, {sequence, k ? next_frame : frame, k ? next_frame : frame, 0});
		return pose(model, {sequence, frame, next_frame, short(k * WHOLE_STEP / STEPS)});
	};
	const float along = float(step) * STEPS / WHOLE_STEP;
	const short before = std::min<short>(short(along), STEPS - 1);
	const Pose& from = at(before);
	return {&from, along > before ? &at(before + 1) : &from, along - before};
}

std::array<const PoseReach*, 2> ModelPoses::reach(Model3D& model, const rectangle_definition& rect, float& share)
{
	const Shown poses = shown(model, rect);
	share = poses.share;
	return {&poses.from->reach, &poses.to->reach};
}

// A long fight goes through thousands of poses, more than a phone has room for.
void ModelPoses::forget_old_poses()
{
	const size_t most = (OGL_SavesMemory() ? 32 : 128) << 20; // bytes, of all models together
	if (_all_bytes < most) return;
	std::vector<std::tuple<uint64_t, ModelPoses*, PoseMoment>> by_age;
	for (ModelPoses* model : all())
		for (const auto& pose : model->_poses) by_age.push_back({pose.second.used, model, pose.first});
	std::sort(by_age.begin(), by_age.end());
	const uint64_t now = machine_tick_count();
	for (const auto& [used, model, moment] : by_age)
	{
		if (_all_bytes < most / 4 * 3 || used + RECENT > now) break;
		const auto old = model->_poses.find(moment);
		glDeleteBuffersARB(1, &old->second.buffer);
		_all_bytes -= model->pose_bytes();
		model->_poses.erase(old);
	}
}

size_t ModelPoses::pose_bytes() const { return _corners.size() * sizeof(PosedVertex); }

size_t ModelPoses::_all_bytes = 0;

std::set<ModelPoses*>& ModelPoses::all()
{
	static auto& models = *new std::set<ModelPoses*>; // outlives the models, some of which are static
	return models;
}

// Tells the shader where the shot flashes. Its strength fades between frames.
void ModelPoses::light_flash(Shader& shader, const Model3D& model, const rectangle_definition& rect) const
{
	GLfloat at[4] = {0, 0, 0, 0}, color[4] = {0, 0, 0, 1};
	float strength = 0;
	const ModelFlash* flash = nullptr;
	const auto add = [&](const PoseMoment& moment, float share) {
		const auto [sequence, frame, next_frame, step] = moment;
		const float mix = float(step) / WHOLE_STEP;
		const auto here = flashes.find({sequence, frame}), next = flashes.find({sequence, next_frame});
		if (here != flashes.end()) strength += share * (1 - mix), flash = &here->second;
		if (next != flashes.end()) strength += share * mix, flash = flash ? flash : &next->second;
	};
	if (flashes.empty());
	else if (rect.Motion) add(rect.Motion->last.moment, 1 - rect.Motion->share), add(rect.Motion->now.moment, rect.Motion->share);
	else add(moment_of(model, rect.ModelSequence, rect.ModelFrame, rect.NextModelFrame, rect.MixFrac), 1);
	if (flash && strength > 0)
	{
		for (int r = 0; r < 3; ++r)
		{
			const GLfloat* row = model.TransformPos.M[r];
			at[r] = (row[0] * flash->at[0] + row[1] * flash->at[1] + row[2] * flash->at[2] + row[3]) / _scale;
			color[r] = flash->color[r] * strength;
		}
		at[3] = flash->reach;
		if (rect.Creature && strength > 0.05f)
		{
			// The room gets it too.
			const float turn = rect.Azimuth * 2 * float(M_PI) / FULL_CIRCLE, c = std::cos(turn), s = std::sin(turn);
			const float x = at[0] * _scale, y = at[1] * _scale, much = 1.4f * std::min(strength, 1.f);
			const float light[3] = {flash->color[0] * much, flash->color[1] * much, flash->color[2] * much};
			ShotLights::Add(rect.Position.x + x * c - y * s, rect.Position.y + x * s + y * c, rect.Position.z + at[2] * _scale, rect.Creature->polygon, 3072, light);
		}
	}
	shader.setVector4(Shader::U_FlashAt, at);
	shader.setVector4(Shader::U_FlashColor, color);
}

void ModelPoses::draw(Shader& shader, Model3D& model, const rectangle_definition& rect)
{
	const Shown poses = shown(model, rect);
	light_flash(shader, model, rect);

	glPushMatrix();
	glScalef(_scale, _scale, _scale);

	glBindBufferARB(GL_ARRAY_BUFFER_ARB, poses.from->buffer);
	glVertexPointer(3, GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, position)));
	glEnableClientState(GL_NORMAL_ARRAY);
	glNormalPointer(GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, normal)));
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, poses.to->buffer);
	glClientActiveTextureARB(GL_TEXTURE1_ARB);
	glEnableClientState(GL_TEXTURE_COORD_ARRAY);
	glTexCoordPointer(3, GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, position)));
	glClientActiveTextureARB(GL_TEXTURE2_ARB);
	glEnableClientState(GL_TEXTURE_COORD_ARRAY);
	glTexCoordPointer(3, GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, normal)));
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, _texture_buffer);
	glTexCoordPointer(4, GL_FLOAT, 0, nullptr);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, _index_buffer);

	shader.setFloat(Shader::U_PoseMix, poses.share);
	glDrawElements(GL_TRIANGLES, _index_count, GL_UNSIGNED_SHORT, nullptr);

	glBindBufferARB(GL_ARRAY_BUFFER_ARB, 0);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, 0);
	glClientActiveTextureARB(GL_TEXTURE2_ARB);
	glDisableClientState(GL_TEXTURE_COORD_ARRAY);
	glClientActiveTextureARB(GL_TEXTURE1_ARB);
	glDisableClientState(GL_TEXTURE_COORD_ARRAY);
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glDisableClientState(GL_NORMAL_ARRAY);
	glPopMatrix();
}

void ModelPoses::clear(bool delete_buffers)
{
	if (delete_buffers && !_corners.empty())
	{
		glDeleteBuffersARB(1, &_index_buffer);
		glDeleteBuffersARB(1, &_texture_buffer);
		for (auto& pose : _poses)
			glDeleteBuffersARB(1, &pose.second.buffer);
		for (auto& pose : _moving)
			glDeleteBuffersARB(1, &pose.second.buffer);
	}
	_all_bytes -= (_poses.size() + _moving.size()) * pose_bytes();
	_corners.clear();
	_poses.clear();
	_moving.clear();
}

// Turns and sizes one of many alike in its own way, but keeps its top up.
static void turn_and_size(float variety)
{
	const auto pick = [&](float k) { const float x = variety * k; return x - std::floor(x); };
	const float way = 2 * float(M_PI) * pick(29), size = 0.92f + 0.16f * pick(97);
	glRotatef(8 * pick(13), std::cos(way), std::sin(way), 0);
	glRotatef(360 * pick(53), 0, 0, 1);
	glScalef(size, size, size);
}

// clut: the creature's own colours; the shader does night vision and invisibility.
static bool use_skin(OGL_ModelData& model, short collection, short clut)
{
	OGL_SkinData* skin = model.GetSkin(clut);
	if (!skin) return false;

	// Read from the file only when a creature with this skin first shows, and
	// not kept once the graphics card has it.
	glEnable(GL_TEXTURE_2D);
	const bool load = model.Use(clut, OGL_SkinManager::Normal);
	if (load)
	{
		skin->Load();
		LoadModelSkin(skin->NormalImg, collection, clut);
	}
	glActiveTextureARB(GL_TEXTURE1_ARB);
	if (model.Use(clut, OGL_SkinManager::Glowing) && skin->GlowImg.IsPresent())
	{
		if (model.Poses) model.Poses->find_gas(model.Model, skin->GlowImg);
		LoadModelSkin(skin->GlowImg, collection, clut);
	}
	glActiveTextureARB(GL_TEXTURE0_ARB);
	if (load) skin->Unload();
	return true;
}

namespace {

using Color = std::array<GLfloat, 3>;
std::map<std::pair<OGL_ModelData*, short>, std::array<Color, 2>> blood_colors; // thin and thick, of a model and one of its colour sets

const std::array<Color, 2>& blood_of(OGL_ModelData& model, short clut)
{
	const auto known = blood_colors.find({&model, clut});
	if (known != blood_colors.end()) return known->second;
	std::array<Color, 2> colors{};
	if (OGL_SkinData* skin = model.GetSkin(clut))
	{
		// The skin has them in a strip, from thick, dark blood to thin, light blood (tools/enemies3d/blood.py).
		skin->Load();
		auto& image = skin->NormalImg;
		if (image.IsPresent() && image.GetFormat() == ImageDescriptor::RGBA8)
			for (int k = 0; k < 2; ++k)
			{
				const auto pixel = reinterpret_cast<const uint8*>(&image.GetPixel(int(image.GetWidth() * (k ? 0.12f : 0.74f)), int(image.GetHeight() * 0.9f)));
				for (int c = 0; c < 3; ++c) colors[k][c] = pixel[c] / 255.f;
			}
		skin->Unload();
	}
	return blood_colors[{&model, clut}] = colors;
}

// Tells the shader where the creature's wounds are on its skin, and the colour of its blood.
void show_wounds(Shader& shader, const rectangle_definition& rect, OGL_ModelData& model)
{
	GLfloat thin[4] = {0, 0, 0, 0}, thick[4] = {0, 0, 0, 0}, places[MOST_WOUNDS][4] = {};
	if (auto wounds = rect.Creature ? wounds_of(rect.Creature) : nullptr)
	{
		for (size_t i = 0; i < wounds->size(); ++i)
		{
			Wound& wound = (*wounds)[i];
			if (wound.model == &model) continue;
			wound.model = &model;
			Wound second = wound;
			if (model.Poses->find_place(model.Model, rect, wound.from, wound.way, wound.reach, wound.place, second.place))
				wounds->push_back(second), settle_wound(*wounds, wounds->size() - 1);
			const size_t before = wounds->size();
			settle_wound(*wounds, i);
			if (wounds->size() < before) --i;
		}
		size_t count = 0;
		for (const auto& wound : *wounds)
		{
			if (count == MOST_WOUNDS) break;
			// It wells up at once, and then runs down ever more slowly.
			const float age = wound_age(wound), wells = 1 - 0.6f * std::exp(-14 * age), runs = 1 - std::exp(-0.9f * age);
			std::copy(wound.place, wound.place + 3, places[count]);
			places[count++][3] = std::floor(wound.reach * wells) + 0.99f * runs;
		}
		const short full = GET_DESCRIPTOR_COLLECTION(wounds->front().blood);
		short sequence;
		if (const auto blood = OGL_GetModelData(GET_COLLECTION(full), GET_DESCRIPTOR_SHAPE(wounds->front().blood), sequence))
		{
			const auto& colors = blood_of(*blood, GET_COLLECTION_CLUT(full));
			std::copy(colors[0].begin(), colors[0].end(), thin);
			std::copy(colors[1].begin(), colors[1].end(), thick);
			thin[3] = model.Poses->extent();
			thick[3] = count;
		}
	}
	shader.setVector4(Shader::U_WoundThin, thin);
	shader.setVector4(Shader::U_WoundThick, thick);
	if (thick[3] > 0) shader.setWounds(places[0]);
}

} // namespace

namespace {

// The game keeps a creature's middle a little way off a wall, whatever its size. Its
// sprite was drawn over the wall. A body has to stay in front of it: first it is drawn a
// little farther from the wall than the game has it, as far as shots at it can still
// hit, and then its limbs are held closer to it. Where the game has it doesn't change.
struct NearWall {
	float way[2];           // to it, from the creature
	float away;
	float from, up_to;      // the heights between which it stands, from the creature's feet
	float ends[2][2];       // from the creature
	bool edge;              // of the floor: only the creature's middle stays on this side
	float counts;           // 0 to 1: less if most of it is behind a nearer one
};
constexpr float WHOLE = 1e5f, STEP_UP = WORLD_ONE / 3, CLEARANCE = 10;

void find_walls(const world_point3d& at, short start, float range, float tall, std::vector<NearWall>& walls)
{
	static std::vector<short> polygons;
	polygons.assign(1, start);
	walls.clear();
	const float ground = get_polygon_data(start)->floor_height;
	for (size_t k = 0; k < polygons.size() && k < 64; ++k)
	{
		const polygon_data* polygon = get_polygon_data(polygons[k]);
		for (int i = 0; i < polygon->vertex_count; ++i)
		{
			const world_point2d &a = get_endpoint_data(polygon->endpoint_indexes[i])->vertex, &b = get_endpoint_data(polygon->endpoint_indexes[(i + 1) % polygon->vertex_count])->vertex;
			NearWall wall{{0, 0}, 0, -WHOLE, WHOLE, {{float(a.x - at.x), float(a.y - at.y)}, {float(b.x - at.x), float(b.y - at.y)}}, false, 1};
			const auto &e = wall.ends[0], &f = wall.ends[1];
			const float along[2] = {f[0] - e[0], f[1] - e[1]}, square = along[0] * along[0] + along[1] * along[1];
			const float share = square > 0 ? std::clamp(-(e[0] * along[0] + e[1] * along[1]) / square, 0.f, 1.f) : 0;
			wall.way[0] = e[0] + share * along[0];
			wall.way[1] = e[1] + share * along[1];
			wall.away = std::hypot(wall.way[0], wall.way[1]);
			if (wall.away > range || wall.away < 1) continue;
			for (float& w : wall.way) w /= wall.away;

			const short next = polygon->adjacent_polygon_indexes[i];
			if (next == NONE || LINE_IS_SOLID(get_line_data(polygon->line_indexes[i])))
			{
				walls.push_back(wall);
				continue;
			}
			const polygon_data* beyond = get_polygon_data(next);
			const float floor = beyond->floor_height - at.z, ceiling = beyond->ceiling_height - at.z;
			if (ceiling - std::max(floor, 0.f) < tall / 2)
				walls.push_back(wall);
			else
			{
				NearWall part = wall;
				if (floor > STEP_UP) part.up_to = floor, walls.push_back(part);
				if (ceiling < tall) part = wall, part.from = ceiling, walls.push_back(part);
				if (floor <= STEP_UP && std::fabs(beyond->floor_height - ground) > WORLD_ONE / 32) part = wall, part.edge = true, walls.push_back(part);
			}
			if (std::find(polygons.begin(), polygons.end(), next) == polygons.end()) polygons.push_back(next);
		}
	}

	// A wall behind a nearer one, or in line with it, is kept off with that.
	std::sort(walls.begin(), walls.end(), [](const NearWall& a, const NearWall& b) { return a.away < b.away; });
	for (size_t i = 1; i < walls.size(); ++i)
	{
		NearWall& wall = walls[i];
		if (wall.edge) continue;
		float shows = 1e6f;
		for (size_t k = 0; k < i; ++k)
		{
			const NearWall& before = walls[k];
			if (before.edge || before.counts < 1 || before.from > wall.from || before.up_to < wall.up_to) continue;
			const auto front = [&](const float (&end)[2]) { return before.away - end[0] * before.way[0] - end[1] * before.way[1]; };
			shows = std::min(shows, std::max(front(wall.ends[0]), front(wall.ends[1])));
		}
		wall.counts = std::clamp((shows - 4) / 100, 0.f, 1.f);
	}
}

// What keeps the model of a creature out of the walls: how far it is moved, in world
// units along its own axes, and what the shader needs to hold its limbs back.
struct KeptOff {
	float moved[2] = {0, 0};
	GLfloat walls[Shader::MOST_WALLS][2][4] = {};
};

KeptOff keep_off_walls(const rectangle_definition& rect, OGL_ModelData& model)
{
	KeptOff kept;
	const object_data* creature = rect.Carrier;
	if (!creature || creature->polygon == NONE || model.Poses->clear_only.count(rect.ModelSequence)) return kept;

	// Once it is dead there is nothing left to hit, so it can fall where there is room.
	float falls = 1;
	world_distance radius = 0, height = 0;
	if (GET_OBJECT_OWNER(creature) == _object_is_monster)
	{
		get_monster_dimensions(creature->permutation, &radius, &height);
		falls = 0;
		if (MONSTER_IS_DYING(get_monster_data(creature->permutation)))
			falls = std::clamp((rect.ModelFrame + rect.MixFrac) / std::max(model.Model.NumSeqFrames(rect.ModelSequence) - 1, 1) * 2, 0.f, 1.f);
		falls *= falls * (3 - 2 * falls);
	}
	else if (GET_OBJECT_OWNER(creature) != _object_is_garbage) return kept;

	const float wide = rect.Scale * rect.HorizScale, tall = rect.Scale;
	if (wide <= 0) return kept;
	float share;
	const auto poses = model.Poses->reach(model.Model, rect, share);
	const float turned = rect.Azimuth * 2 * float(M_PI) / FULL_CIRCLE;
	const auto reach = [&](const float (&way)[2], float from, float up_to) {
		const float angle = std::atan2(way[1], way[0]) - turned;
		const float first = poses[0]->toward(angle, from / tall, up_to / tall), second = poses[1]->toward(angle, from / tall, up_to / tall);
		if (first == PoseReach::NOTHING || second == PoseReach::NOTHING) return std::max(first, second) * wide;
		return (first + (second - first) * share) * wide;
	};
	float furthest = 0;
	for (int k = 0; k < PoseReach::WAYS; ++k)
	{
		const float angle = 2 * float(M_PI) * k / PoseReach::WAYS;
		furthest = std::max(furthest, reach({std::cos(angle), std::sin(angle)}, -WHOLE, WHOLE));
	}

	static std::vector<NearWall> walls;
	static std::vector<float> reaches;
	find_walls(rect.Position, creature->polygon, 2 * furthest + CLEARANCE, falls > 0 ? std::min<float>(height, std::max(poses[0]->high, poses[1]->high) * tall) : height, walls);
	reaches.clear();
	float nearest = MINIMUM_SEPARATION_FROM_WALL, most = 0;
	for (const NearWall& wall : walls)
	{
		const float gap = wall.away - CLEARANCE;
		const float far = wall.edge ? 0 : reach(wall.way, wall.from, wall.up_to);
		reaches.push_back(wall.edge ? 0 : gap + wall.counts * (std::max(far, 0.f) - gap));
		if (wall.edge) continue;
		most = std::max(most, reaches.back() - gap);
		if (wall.counts == 1) nearest = std::min(nearest, wall.away);
	}

	// Where it was last drawn. It is moved within a few frames, and drifts back slowly, so
	// that it neither jumps nor sways with each step or beat of its wings.
	struct Seen { world_point3d at; float off[2]; uint32 when; };
	static std::unordered_map<const object_data*, Seen> seen;
	const uint32 now = machine_tick_count();
	const auto before = seen.find(creature);
	const bool known = before != seen.end() && now - before->second.when < 250 &&
		std::hypot(rect.Position.x - before->second.at.x, rect.Position.y - before->second.at.y) < WORLD_ONE / 2;
	const float last[2] = {known ? before->second.off[0] : 0, known ? before->second.off[1] : 0};
	const float passed = known ? float(now - before->second.when) : 0;
	if (most <= 0 && std::hypot(last[0], last[1]) < 1)
	{
		if (known) seen.erase(before);
		return kept;
	}

	const float stays = std::exp(-passed / 1500);
	float off[2] = {last[0] * stays, last[1] * stays};
	const auto gap = [&](const NearWall& wall) { return wall.away - CLEARANCE - off[0] * wall.way[0] - off[1] * wall.way[1]; };
	if (creature->parasitic_object == NONE && creature == rect.Creature)
	{
		for (int turn = 0; turn < 12; ++turn)
		{
			float sum[2] = {0, 0};
			int count = 0;
			for (size_t i = 0; i < walls.size(); ++i)
				if (const float lacks = reaches[i] - gap(walls[i]); lacks > 0.5f)
				{
					for (int c = 0; c < 2; ++c) sum[c] -= lacks * walls[i].way[c];
					++count;
				}
			if (!count) break;
			for (int c = 0; c < 2; ++c) off[c] += sum[c] / count;
		}
		const float far = std::hypot(off[0], off[1]);
		const float may = 0.3f * radius + std::max(radius - MINIMUM_SEPARATION_FROM_WALL, 0) + (MINIMUM_SEPARATION_FROM_WALL - nearest) + falls * WORLD_ONE;
		if (far > may) for (float& o : off) o *= may / far;
		if (known) for (int c = 0; c < 2; ++c) off[c] = last[c] + (off[c] - last[c]) * (1 - std::exp(-passed / 150));
		seen[creature] = {rect.Position, {off[0], off[1]}, now};
	}

	const float c = std::cos(turned), s = std::sin(turned);
	kept.moved[0] = (off[0] * c + off[1] * s) / wide;
	kept.moved[1] = (off[1] * c - off[0] * s) / wide;

	// Those that it still reaches into, the worst first.
	std::array<size_t, Shader::MOST_WALLS> worst;
	int count = 0;
	for (size_t i = 0; i < walls.size(); ++i)
	{
		const auto into = [&](size_t k) { return reaches[k] - gap(walls[k]); };
		if (walls[i].edge || into(i) < 0.5f) continue;
		int at = count < Shader::MOST_WALLS ? count++ : Shader::MOST_WALLS;
		for (; at > 0 && into(worst[at - 1]) < into(i); --at)
			if (at < Shader::MOST_WALLS) worst[at] = worst[at - 1];
		if (at < Shader::MOST_WALLS) worst[at] = i;
	}
	const float unit = model.Poses->unit();
	for (int k = 0; k < count; ++k)
	{
		const NearWall& wall = walls[worst[k]];
		const float room = std::max(gap(wall), WORLD_ONE / 20.f), far = std::max(reaches[worst[k]], room + 1), from = 0.4f * room;
		// past / (1 + gives * past) is as far out as there is room for what reaches farthest.
		const float gives = (far - from) / (room - from) - 1;
		GLfloat (&way)[4] = kept.walls[k][0], (&stands)[4] = kept.walls[k][1];
		way[0] = wall.way[0] * c + wall.way[1] * s;
		way[1] = wall.way[1] * c - wall.way[0] * s;
		way[2] = from / wide / unit;
		way[3] = gives / (far - from) * wide * unit;
		stands[0] = wall.from / tall / unit;
		stands[1] = wall.up_to / tall / unit;
		stands[2] = 0.05f * WORLD_ONE / tall / unit;
	}
	return kept;
}

} // namespace

namespace {

// What each creature and object covered of the floor when it was last drawn, from its
// own place. Its shadow is drawn before it is, so it has the shape of the frame before.
struct Print { Footprint from_it; uint32 when; };
std::unordered_map<const object_data*, Print> prints;

void leave_footprint(const rectangle_definition& rect, OGL_ModelData& model, const KeptOff& kept)
{
	const float wide = rect.Scale * rect.HorizScale, tall = rect.Scale;
	if (!rect.Creature || rect.Creature != rect.Carrier || wide <= 0) return;
	float share;
	const auto poses = model.Poses->reach(model.Model, rect, share);
	const auto between = [&](float first, float second) { return first + (second - first) * share; };
	const float low = between(poses[0]->low, poses[1]->low), high = between(poses[0]->high, poses[1]->high);
	if (high <= low) return;
	// Of what stands, the lower part: a gun held out shades the floor far less than the feet.
	const float up_to = low + 0.45f * (high - low);
	const auto reach = [&](float angle) {
		const float first = poses[0]->toward(angle, low, up_to), second = poses[1]->toward(angle, low, up_to);
		return first == PoseReach::NOTHING || second == PoseReach::NOTHING ? std::max(first, second) : between(first, second);
	};
	const float turn = float(M_PI) / 2, ahead = reach(0), left = reach(turn), back = reach(2 * turn), right = reach(3 * turn);
	if (std::min({ahead, left, back, right}) == PoseReach::NOTHING) return;

	Footprint print;
	const float turned = rect.Azimuth * 2 * float(M_PI) / FULL_CIRCLE;
	print.ahead[0] = std::cos(turned);
	print.ahead[1] = std::sin(turned);
	print.half[0] = std::max((ahead + back) / 2 * wide, 1.f);
	print.half[1] = std::max((left + right) / 2 * wide, 1.f);
	const float x = ((ahead - back) / 2 + kept.moved[0]) * wide, y = ((left - right) / 2 + kept.moved[1]) * wide;
	print.at[0] = x * print.ahead[0] - y * print.ahead[1];
	print.at[1] = x * print.ahead[1] + y * print.ahead[0];
	print.bottom = low * tall;
	prints[rect.Creature] = {print, machine_tick_count()};
}

} // namespace

bool FindFootprint(const rectangle_definition& rect, Footprint& print)
{
	const auto found = prints.find(rect.Creature);
	if (found == prints.end()) return false;
	if (machine_tick_count() - found->second.when > MACHINE_TICKS_PER_SECOND / 4)
	{
		prints.erase(found);
		return false;
	}
	print = found->second.from_it;
	print.at[0] += rect.Position.x;
	print.at[1] += rect.Position.y;
	print.bottom += rect.Position.z;
	return true;
}

bool RenderLitModel(const rectangle_definition& rect, OGL_ModelData& model, short collection,
	float flare, float self_luminosity, bool glow_pass)
{
	if (!use_skin(model, collection, GET_COLLECTION_CLUT(GET_DESCRIPTOR_COLLECTION(rect.ShapeDesc)))) return false;

	float light = std::clamp(rect.ambient_shade / float(FIXED_ONE), 0.f, 1.f);
	float effect = 0;
	GLfloat tint[4] = {1, 1, 1, 1};
	if (rect.transfer_mode == _static_transfer)
	{
		effect = 2;
		tint[3] = 1.f - uint16(rect.transfer_data) / float(FIXED_ONE);
	}
	else if (current_player->infravision_duration)
	{
		effect = 1;
		light = 1;
		FindInfravisionVersionRGBA(collection, tint);
	}
	else if (rect.transfer_mode == _tinted_transfer)
	{
		effect = 3;
		tint[3] = 1.f - rect.transfer_data / 32.f;
	}
	else if (rect.flags & _SHADELESS_BIT)
		light = 1;
	if (glow_pass) light = flare = self_luminosity = 0;

	if (effect == 3 || model.Glass)
	{
		glEnable(GL_BLEND);
		glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
	}
	else
		glDisable(GL_BLEND);
	glDisable(GL_ALPHA_TEST);
	if (model.Sidedness == 0)
		glDisable(GL_CULL_FACE);
	else
	{
		glEnable(GL_CULL_FACE);
		glFrontFace(model.Sidedness > 0 ? GL_CW : GL_CCW);
	}

	const bool varied = model.Poses->varied.count(rect.ModelSequence);
	if (varied)
	{
		glPushMatrix();
		turn_and_size(rect.Variety);
	}
	const KeptOff kept = varied || model.Backdrop ? KeptOff() : keep_off_walls(rect, model);
	if (!glow_pass && !varied && !model.Backdrop && !model.Poses->clear_only.count(rect.ModelSequence)) leave_footprint(rect, model, kept);
	glPushMatrix();
	glTranslatef(kept.moved[0], kept.moved[1], 0);
	const bool glass = model.Glass && effect == 0;
	if (effect == 0)
	{
		tint[1] = std::clamp((rect.ModelFrame + rect.MixFrac) / std::max(model.Model.NumSeqFrames(rect.ModelSequence) - 1, 1), 0.f, 1.f);
		tint[2] = model.SkinSpan * model.Scale;
	}
	float around[24] = {};
	if (effect == 0 && !glow_pass && !model.Backdrop && !(rect.flags & _SHADELESS_BIT) && rect.Carrier)
		TracedLight::Around(rect.Carrier, rect.Position, rect.Carrier->polygon, rect.Azimuth * 2 * float(M_PI) / FULL_CIRCLE, light, false, around);
	const auto draw = [&](Shader::ShaderType type, float depth) {
		if (effect == 0) tint[3] = type == Shader::S_LitModel ? float(glass) : float(varied);
		Shader* s = Shader::get(type);
		s->enable();
		s->setFloat(Shader::U_Light, light);
		s->setFloat(Shader::U_Flare, flare);
		s->setFloat(Shader::U_SelfLuminosity, self_luminosity);
		s->setFloat(Shader::U_Effect, effect);
		s->setVector4(Shader::U_Tint, tint);
		s->setFloat(Shader::U_Time, float(machine_tick_count() % (64 * MACHINE_TICKS_PER_SECOND)) / MACHINE_TICKS_PER_SECOND);
		s->setFloat(Shader::U_Depth, depth);
		s->setWalls(kept.walls[0][0]);
		s->setAround(around);
		show_wounds(*s, rect, model);
		model.Poses->draw(*s, model.Model, rect);
	};
	if (model.Backdrop)
	{
		// It covers what was drawn before it, near or far, as a sprite does: walls of
		// its own room would cut it otherwise. First its glow, which is behind the rest,
		// then what is solid, each as if it were as far away as can be.
		glDepthFunc(GL_ALWAYS);
		if (glass) draw(Shader::S_LitClear, 1);
		draw(Shader::S_LitModel, 1);
		glDepthFunc(GL_LEQUAL);
	}
	if (!glass || !model.Poses->clear_only.count(rect.ModelSequence)) draw(Shader::S_LitModel, 0);
	if (glass && !model.Backdrop)
	{
		// Then what is see-through, which must not hide what is drawn behind it later.
		glDepthMask(GL_FALSE);
		if (varied)
		{
			// Many fly at once, so leave out their far sides early. Their colour is
			// already as strong as they shine.
			glEnable(GL_CULL_FACE);
			glFrontFace(GL_CW);
			glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
		}
		draw(Shader::S_LitClear, 0);
		if (varied) glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
		glDepthMask(GL_TRUE);
	}
	glPopMatrix();
	if (varied) glPopMatrix();

	glEnable(GL_ALPHA_TEST);
	glEnable(GL_CULL_FACE);
	glFrontFace(GL_CW);
	Shader::disable();
	return true;
}

namespace {

struct BloodOnCard {
	GLuint vertices = 0, triangles = 0;
	bool seen = false; // since ForgetUnseenBlood()
};
std::map<uint32_t, BloodOnCard> blood_on_card; // by the mesh's id

void take_off_card(const BloodOnCard& card)
{
	glDeleteBuffersARB(1, &card.vertices);
	glDeleteBuffersARB(1, &card.triangles);
}

} // namespace

void ForgetUnseenBlood()
{
	for (auto it = blood_on_card.begin(); it != blood_on_card.end();)
	{
		if (it->second.seen)
		{
			it->second.seen = false;
			++it;
			continue;
		}
		take_off_card(it->second);
		it = blood_on_card.erase(it);
	}
}

void ForgetBlood(bool delete_buffers)
{
	if (delete_buffers)
		for (const auto& kept : blood_on_card) take_off_card(kept.second);
	blood_on_card.clear();
	blood_colors.clear();
}

// Bullet holes, which darken and brighten what lies behind them.
void RenderHoles(const BloodMesh& mesh, float rises)
{
	glEnable(GL_BLEND);
	glBlendFunc(GL_DST_COLOR, GL_SRC_COLOR);
	glDisable(GL_ALPHA_TEST);
	glDisable(GL_CULL_FACE);
	glDepthMask(GL_FALSE);
	Shader* s = Shader::get(Shader::S_BulletHole);
	s->enable();
	s->setFloat(Shader::U_Depth, -4); // as RenderBlood() does, for what has landed

	glPushMatrix();
	glTranslatef(0, 0, rises);
	auto& card = blood_on_card[mesh.id];
	if (!card.vertices)
	{
		card.vertices = fill_buffer(GL_ARRAY_BUFFER_ARB, mesh.vertices.data(), mesh.vertices.size() * sizeof(BloodVertex));
		card.triangles = fill_buffer(GL_ELEMENT_ARRAY_BUFFER_ARB, mesh.triangles.data(), mesh.triangles.size() * sizeof(GLushort));
	}
	card.seen = true;
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, card.vertices);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, card.triangles);
	glVertexPointer(3, GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, position)));
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glTexCoordPointer(2, GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, texture)));
	glEnableClientState(GL_NORMAL_ARRAY);
	glNormalPointer(GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, normal)));
	glDrawElements(GL_TRIANGLES, GLsizei(mesh.triangles.size()), GL_UNSIGNED_SHORT, nullptr);
	glDisableClientState(GL_NORMAL_ARRAY);
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, 0);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, 0);
	glPopMatrix();

	glDepthMask(GL_TRUE);
	glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
	glEnable(GL_ALPHA_TEST);
	glEnable(GL_CULL_FACE);
	Shader::disable();
}

void RenderBlood(const BloodMesh& mesh, float rises, float flare, float self_luminosity, bool landed, bool glow_pass)
{
	const short full = GET_DESCRIPTOR_COLLECTION(mesh.shape), collection = GET_COLLECTION(full);
	short sequence;
	OGL_ModelData* model = OGL_GetModelData(collection, GET_DESCRIPTOR_SHAPE(mesh.shape), sequence);
	if (!model || mesh.triangles.empty() || !use_skin(*model, collection, GET_COLLECTION_CLUT(full))) return;

	float light = std::clamp(get_light_intensity(mesh.light) / float(FIXED_ONE), 0.f, 1.f), effect = 0;
	GLfloat tint[4] = {0, 0, 0, 0}, nothing[4] = {0, 0, 0, 0};
	if (current_player->infravision_duration)
	{
		effect = light = 1;
		std::fill_n(tint, 3, 1.f);
		FindInfravisionVersionRGBA(collection, tint);
	}
	if (glow_pass) light = flare = self_luminosity = 0;
	if ((mesh.liquid || mesh.shines) && effect == 0) effect = 4;

	if (effect == 4)
	{
		glEnable(GL_BLEND);
		// Light only adds to what lies behind it.
		if (mesh.shines) glDepthMask(GL_FALSE); // and hides nothing
		glBlendFunc(mesh.shines ? GL_ONE : GL_SRC_ALPHA, mesh.shines ? GL_ONE : GL_ONE_MINUS_SRC_ALPHA);
	}
	else glDisable(GL_BLEND);
	glDisable(GL_ALPHA_TEST);
	glDisable(GL_CULL_FACE);
	Shader* s = Shader::get(Shader::S_LitModel);
	s->enable();
	s->setFloat(Shader::U_Light, light);
	s->setFloat(Shader::U_Flare, flare);
	s->setFloat(Shader::U_SelfLuminosity, self_luminosity);
	s->setFloat(Shader::U_Effect, effect);
	s->setVector4(Shader::U_Tint, tint);
	s->setFloat(Shader::U_Depth, landed ? -4 : 0); // walls with a room behind them, and their glow, are drawn up to 3 nearer
	s->setFloat(Shader::U_PoseMix, 0);
	s->setVector4(Shader::U_FlashAt, nothing);
	s->setVector4(Shader::U_FlashColor, nothing);
	s->setVector4(Shader::U_WoundThick, nothing);
	s->setWalls(KeptOff().walls[0][0]);
	const float around[24] = {};
	s->setAround(around);

	glPushMatrix();
	glTranslatef(0, 0, rises);
	auto& card = blood_on_card[mesh.id];
	if (!card.vertices)
	{
		card.vertices = fill_buffer(GL_ARRAY_BUFFER_ARB, mesh.vertices.data(), mesh.vertices.size() * sizeof(BloodVertex));
		card.triangles = fill_buffer(GL_ELEMENT_ARRAY_BUFFER_ARB, mesh.triangles.data(), mesh.triangles.size() * sizeof(GLushort));
	}
	card.seen = true;
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, card.vertices);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, card.triangles);
	const auto points = [&](GLenum texture, size_t from) { // the pose to come, which is the same here
		glClientActiveTextureARB(texture);
		glEnableClientState(GL_TEXTURE_COORD_ARRAY);
		glTexCoordPointer(3, GL_FLOAT, sizeof(BloodVertex), offset(from));
	};
	glVertexPointer(3, GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, position)));
	glEnableClientState(GL_NORMAL_ARRAY);
	glNormalPointer(GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, normal)));
	points(GL_TEXTURE1_ARB, offsetof(BloodVertex, position));
	points(GL_TEXTURE2_ARB, offsetof(BloodVertex, normal));
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glTexCoordPointer(2, GL_FLOAT, sizeof(BloodVertex), offset(offsetof(BloodVertex, texture)));
	glDrawElements(GL_TRIANGLES, GLsizei(mesh.triangles.size()), GL_UNSIGNED_SHORT, nullptr);
	if (mesh.shines) glDepthMask(GL_TRUE);
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, 0);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, 0);

	for (GLenum texture : {GL_TEXTURE2_ARB, GL_TEXTURE1_ARB})
	{
		glClientActiveTextureARB(texture);
		glDisableClientState(GL_TEXTURE_COORD_ARRAY);
	}
	glClientActiveTextureARB(GL_TEXTURE0_ARB);
	glDisableClientState(GL_NORMAL_ARRAY);
	glPopMatrix();

	glEnable(GL_ALPHA_TEST);
	glEnable(GL_CULL_FACE);
	Shader::disable();
}

#endif
