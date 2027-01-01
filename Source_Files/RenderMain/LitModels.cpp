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

#include "blood.h"
#include "csmisc.h"
#include "lightsource.h"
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
#include "GLCapture.h" // browser: the three.js renderer records these draws

namespace {

// Moments kept from one frame of the sprite to the next. Bones turn between
// them; in between vertices move straight, which over so little doesn't show.
constexpr short STEPS = 2;

constexpr float BEFORE = 600; // how far before the spot where the game says it hits, a shot can meet the model

static_assert(MOST_WOUNDS == Shader::MOST_WOUNDS);

struct PosedVertex {
	GLshort position[3];
	GLshort normal[3];
};

const GLvoid* offset(size_t bytes)
{
	return reinterpret_cast<const GLvoid*>(bytes);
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

// The model has every triangle's corners apart; most share a vertex.
void ModelPoses::weld(Model3D& model)
{
	std::map<std::tuple<GLushort, GLfloat, GLfloat>, GLushort> vertices;
	std::vector<GLushort> indices;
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
}

bool ModelPoses::find_place(Model3D& model, short sequence, short frame, short next_frame, float mix, const float (&from)[3], const float (&way)[3], float reach, float (&place)[3], float (&behind)[3]) const
{
	if (!model.FindPositions_Sequence(true, sequence, frame, mix, next_frame)) model.FindPositions_Neutral(true);
	const auto& points = model.Positions;
	const auto hidden = [&](const GLfloat* p) { return std::max({std::fabs(p[0]), std::fabs(p[1]), std::fabs(p[2])}) >= extent(); };
	const auto dot = [](const float* a, const float* b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; };

	// The first triangle on its way, from well before the creature on.
	float first = 1e9f, share[3] = {1, 0, 0};
	size_t corners[3] = {0, 0, 0};
	for (size_t t = 0; t + 2 < model.VertIndices.size(); t += 3)
	{
		const GLfloat *a = &points[model.VertIndices[t] * 3], *b = &points[model.VertIndices[t + 1] * 3], *c = &points[model.VertIndices[t + 2] * 3];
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
		for (int k = 0; k < 3; ++k) corners[k] = model.VertIndices[t + k];
	}
	if (first == 1e9f)
	{
		float least = 1e18f;
		for (GLushort corner : _corners)
		{
			const GLfloat* p = &points[corner * 3];
			if (hidden(p)) continue;
			const float to[3] = {p[0] - from[0], p[1] - from[1], p[2] - from[2]};
			const float along = dot(to, way), apart = dot(to, to) - along * along + 0.1f * std::max(along, 0.f);
			if (apart < least) least = apart, corners[0] = corner;
		}
	}
	const auto middle = [&](float (&out)[3]) {
		for (int c = 0; c < 3; ++c)
			out[c] = share[0] * points[corners[0] * 3 + c] + share[1] * points[corners[1] * 3 + c] + share[2] * points[corners[2] * 3 + c];
	};
	const auto apart = [](const float* a, const float* b) { return std::hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };

	float hit[3];
	middle(hit);
	std::vector<std::pair<float, GLushort>> near_by;
	for (GLushort corner : _corners)
		if (const float far = apart(&points[corner * 3], hit); far < reach) near_by.push_back({far, corner});
	model.FindPositions_Neutral(true);
	middle(place);
	float least = reach;
	for (const auto& [far, corner] : near_by)
		if (far < least && apart(&points[corner * 3], place) > 2 * reach)
			least = far, std::copy_n(&points[corner * 3], 3, behind);
	return least < reach;
}

GLuint ModelPoses::pose(Model3D& model, Moment moment)
{
	auto it = _poses.find(moment);
	if (it != _poses.end())
	{
		it->second.used = machine_tick_count();
		return it->second.buffer;
	}
	forget_old_poses();

	const auto [sequence, frame, next_frame, step] = moment;
	if (!model.FindPositions_Sequence(true, sequence, frame, float(step) / STEPS, next_frame))
		model.FindPositions_Neutral(true);

	std::vector<PosedVertex> vertices(_corners.size());
	const bool normals = model.Normals.size() == model.Positions.size();
	for (size_t i = 0; i < _corners.size(); ++i)
		for (int c = 0; c < 3; ++c)
		{
			const size_t from = _corners[i] * 3 + c;
			vertices[i].position[c] = GLshort(std::clamp(model.Positions[from] / _scale, -32767.f, 32767.f));
			vertices[i].normal[c] = normals ? GLshort(std::clamp(model.Normals[from], -1.f, 1.f) * 32767) : 0;
		}
	const GLuint buffer = fill_buffer(GL_ARRAY_BUFFER_ARB, vertices.data(), vertices.size() * sizeof(PosedVertex));
	_poses[moment] = {buffer, machine_tick_count()};
	_all_bytes += pose_bytes();
	return buffer;
}

// A long fight goes through thousands of poses, more than a phone has room for.
void ModelPoses::forget_old_poses()
{
	const size_t most = (OGL_SavesMemory() ? 16 : 128) << 20; // bytes, of all models together
	constexpr uint64_t RECENT = MACHINE_TICKS_PER_SECOND / 4; // may still be on its way to the screen
	if (_all_bytes < most) return;
	std::vector<std::tuple<uint64_t, ModelPoses*, Moment>> by_age;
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
void ModelPoses::light_flash(Shader& shader, const Model3D& model, short sequence, short frame, short next_frame, float mix) const
{
	const auto here = flashes.find({sequence, frame}), next = flashes.find({sequence, next_frame});
	const float strength = (here != flashes.end() ? 1 - mix : 0) + (next != flashes.end() ? mix : 0);
	GLfloat at[4] = {0, 0, 0, 0}, color[4] = {0, 0, 0, 1};
	if (strength > 0)
	{
		const ModelFlash& flash = (here != flashes.end() ? here : next)->second;
		for (int r = 0; r < 3; ++r)
		{
			const GLfloat* row = model.TransformPos.M[r];
			at[r] = (row[0] * flash.at[0] + row[1] * flash.at[1] + row[2] * flash.at[2] + row[3]) / _scale;
			color[r] = flash.color[r] * strength;
		}
		at[3] = flash.reach;
	}
	shader.setVector4(Shader::U_FlashAt, at);
	shader.setVector4(Shader::U_FlashColor, color);
}

void ModelPoses::draw(Shader& shader, Model3D& model, short sequence, short frame, short next_frame, float mix)
{
	if (_corners.empty()) weld(model);

	const short frames = std::max<short>(model.NumSeqFrames(sequence), 1);
	frame = PIN(frame, 0, frames - 1);
	next_frame = PIN(next_frame, 0, frames - 1);
	if (frame == next_frame) mix = 0;
	light_flash(shader, model, sequence, frame, next_frame, std::clamp(mix, 0.f, 1.f));

	mix = std::clamp(mix, 0.f, 1.f) * STEPS;
	const short step = std::min<short>(short(mix), STEPS - 1);
	auto moment = [&](short s) {
		if (s == STEPS) return Moment(sequence, next_frame, next_frame, 0);
		if (s == 0) return Moment(sequence, frame, frame, 0);
		return Moment(sequence, frame, next_frame, s);
	};
	const GLuint from = pose(model, moment(step));
	const GLuint to = mix > step ? pose(model, moment(step + 1)) : from;

	glPushMatrix();
	glScalef(_scale, _scale, _scale);

	glBindBufferARB(GL_ARRAY_BUFFER_ARB, from);
	glVertexPointer(3, GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, position)));
	glEnableClientState(GL_NORMAL_ARRAY);
	glNormalPointer(GL_SHORT, sizeof(PosedVertex), offset(offsetof(PosedVertex, normal)));
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, to);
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

	shader.setFloat(Shader::U_PoseMix, mix - step);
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
	}
	_all_bytes -= _poses.size() * pose_bytes();
	_corners.clear();
	_poses.clear();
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
		LoadModelSkin(skin->GlowImg, collection, clut);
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
			if (model.Poses->find_place(model.Model, rect.ModelSequence, rect.ModelFrame, rect.NextModelFrame, rect.MixFrac, wound.from, wound.way, wound.reach, wound.place, second.place))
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
	const bool glass = model.Glass && effect == 0;
	if (effect == 0)
	{
		tint[1] = std::clamp((rect.ModelFrame + rect.MixFrac) / std::max(model.Model.NumSeqFrames(rect.ModelSequence) - 1, 1), 0.f, 1.f);
		tint[2] = model.SkinSpan * model.Scale;
	}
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
		show_wounds(*s, rect, model);
		model.Poses->draw(*s, model.Model, rect.ModelSequence, rect.ModelFrame, rect.NextModelFrame, rect.MixFrac);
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
	if (mesh.liquid && effect == 0) effect = 4;

	if (effect == 4)
	{
		glEnable(GL_BLEND);
		glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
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
