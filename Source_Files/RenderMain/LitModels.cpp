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

#include "csmisc.h"
#include "OGL_Model_Def.h"
#include "OGL_Setup.h"
#include "OGL_Shader.h"
#include "OGL_Textures.h"
#include "player.h"
#include "render.h"
#include "scottish_textures.h"

#include <algorithm>
#include <cmath>
#include "GLCapture.h" // browser: the three.js renderer records these draws

namespace {

// Moments kept from one frame of the sprite to the next. Bones turn between
// them; in between vertices move straight, which over so little doesn't show.
constexpr short STEPS = 2;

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
void ModelPoses::weld(const Model3D& model)
{
	std::map<std::tuple<GLushort, GLfloat, GLfloat>, GLushort> vertices;
	std::vector<GLushort> indices;
	std::vector<GLfloat> coordinates;
	_corners.clear();
	for (GLushort corner : model.VertIndices)
	{
		const GLfloat u = model.TxtrCoords[corner * 2], v = model.TxtrCoords[corner * 2 + 1];
		auto added = vertices.insert({{model.VtxSrcIndices[corner], u, v}, GLushort(_corners.size())});
		if (added.second)
		{
			_corners.push_back(corner);
			coordinates.push_back(u);
			coordinates.push_back(v);
		}
		indices.push_back(added.first->second);
	}
	_index_count = GLsizei(indices.size());
	_index_buffer = fill_buffer(GL_ELEMENT_ARRAY_BUFFER_ARB, indices.data(), indices.size() * sizeof(GLushort));
	_texture_buffer = fill_buffer(GL_ARRAY_BUFFER_ARB, coordinates.data(), coordinates.size() * sizeof(GLfloat));

	// Positions are kept in 16 bits. Limbs can reach past the box around the model.
	float furthest = 1;
	for (int i = 0; i < 2; ++i)
		for (int c = 0; c < 3; ++c)
			furthest = std::max(furthest, std::fabs(model.BoundingBox[i][c]));
	_scale = furthest * 2 / 32767;
}

GLuint ModelPoses::pose(Model3D& model, Moment moment)
{
	auto it = _poses.find(moment);
	if (it != _poses.end()) return it->second;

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
	return _poses[moment] = fill_buffer(GL_ARRAY_BUFFER_ARB, vertices.data(), vertices.size() * sizeof(PosedVertex));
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
	glTexCoordPointer(2, GL_FLOAT, 0, nullptr);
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
			glDeleteBuffersARB(1, &pose.second);
	}
	_corners.clear();
	_poses.clear();
}

// Turns and sizes one of many alike in its own way. It rolls on as its sequence plays,
// but never so far that what burns brightest, its top, comes to lie below.
static void turn_and_size(float variety, float age)
{
	const auto pick = [&](float k) { const float x = variety * k; return x - std::floor(x); };
	const float way = 2 * float(M_PI) * pick(29), size = 0.86f + 0.26f * pick(97);
	glRotatef(24 * pick(13) - 12 + 2 * age, std::cos(way), std::sin(way), 0);
	glRotatef(360 * pick(53), 0, 0, 1);
	glScalef(size, size, size);
}

bool RenderLitModel(const rectangle_definition& rect, OGL_ModelData& model, short collection,
	float flare, float self_luminosity, bool glow_pass)
{
	// The creature's own colours: the shader does night vision and invisibility.
	const short clut = GET_COLLECTION_CLUT(GET_DESCRIPTOR_COLLECTION(rect.ShapeDesc));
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
		turn_and_size(rect.Variety, rect.ModelFrame + rect.MixFrac);
	}
	const bool glass = model.Glass && effect == 0;
	if (effect == 0)
	{
		tint[1] = std::clamp((rect.ModelFrame + rect.MixFrac) / std::max(model.Model.NumSeqFrames(rect.ModelSequence) - 1, 1), 0.f, 1.f);
		tint[2] = model.SkinSpan * model.Scale;
	}
	const auto draw = [&](Shader::ShaderType type, float depth) {
		if (effect == 0) tint[3] = type == Shader::S_LitModel ? float(glass) : varied ? std::max(rect.Variety, 0.001f) : 0.f;
		Shader* s = Shader::get(type);
		s->enable();
		s->setFloat(Shader::U_Light, light);
		s->setFloat(Shader::U_Flare, flare);
		s->setFloat(Shader::U_SelfLuminosity, self_luminosity);
		s->setFloat(Shader::U_Effect, effect);
		s->setVector4(Shader::U_Tint, tint);
		s->setFloat(Shader::U_Time, float(machine_tick_count() % (64 * MACHINE_TICKS_PER_SECOND)) / MACHINE_TICKS_PER_SECOND);
		s->setFloat(Shader::U_Depth, depth);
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
			// Many fly at once, so leave out their far sides early.
			glEnable(GL_CULL_FACE);
			glFrontFace(GL_CW);
		}
		draw(Shader::S_LitClear, 0);
		glDepthMask(GL_TRUE);
	}
	if (varied) glPopMatrix();

	glEnable(GL_ALPHA_TEST);
	glEnable(GL_CULL_FACE);
	glFrontFace(GL_CW);
	Shader::disable();
	return true;
}

#endif
