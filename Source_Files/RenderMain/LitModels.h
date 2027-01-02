#ifndef LIT_MODELS_H
#define LIT_MODELS_H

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

	Animated models lit by their shape, drawn from vertex buffers.

	Aleph One poses a model's every vertex on the CPU and sends it to the
	graphics card, for each creature in each frame, and lights it evenly like a
	sprite. A model marked lit="true" in MML is posed once for each moment of its
	animation instead; the card keeps those and blends from one to the next.
	Their skin's glow_image holds the glow in red and the gloss in green. <flash>
	elements say in which frames the creature's own shot lights it, and from where.
*/

#ifdef HAVE_OPENGL

#include "OGL_Headers.h"
#include "ModelMotion.h"

#include <array>
#include <map>
#include <set>
#include <tuple>
#include <vector>

class Model3D;
class Shader;
class ImageDescriptor;
class OGL_ModelData;
struct rectangle_definition;

// The light of its own shot on a creature, in one frame of the model.
struct ModelFlash {
	float at[3] = {0, 0, 0}; // before the model's own scale and rotation, as its vertices
	float reach = 300;       // where it has half its strength
	float color[3] = {1, 1, 1};
};

// How far what is solid of a pose reaches to each side, at each height.
struct PoseReach {
	static constexpr int WAYS = 16, LEVELS = 8;
	static constexpr float NOTHING = -1e6f;
	float low = 0, high = 0;
	std::array<std::array<float, WAYS>, LEVELS> to;

	// Toward angle, in radians, by what is between two heights.
	float toward(float angle, float from, float up_to) const;
};

class ModelPoses {
public:
	ModelPoses() { all().insert(this); }
	ModelPoses(const ModelPoses&) = delete;
	ModelPoses& operator=(const ModelPoses&) = delete;
	~ModelPoses() { clear(false); all().erase(this); }

	// Draws the model with this shader, the current one, as the rectangle has it.
	void draw(Shader& shader, Model3D& model, const rectangle_definition& rect);

	// Where a shot meets the model in this pose, as a place on the model at rest. A shot
	// that passes it counts for what it comes nearest to. True if within reach of that is
	// something else, such as the chest behind a hand: behind is where on it.
	bool find_place(Model3D& model, const rectangle_definition& rect, const float (&from)[3], const float (&way)[3], float reach, float (&place)[3], float (&behind)[3]);

	// How far the pose reaches, as the two that it is between do.
	std::array<const PoseReach*, 2> reach(Model3D& model, const rectangle_definition& rect, float& share);

	// For what moves from one action to the next: see ModelMotion.h. The bones are as
	// many as the model has, and one more, for what the sequence does to all of it.
	PoseMoment moment_of(const Model3D& model, short sequence, short frame, short next_frame, float mix) const;
	void find_bones(const Model3D& model, PoseMoment moment, std::vector<BonePose>& bones);
	float apart(const std::vector<BonePose>& a, const std::vector<BonePose>& b) const; // at the bone that turns most, in degrees
	void blend(const std::vector<BonePose>& from, const std::vector<BonePose>& to, float share, std::vector<BonePose>& bones) const;
	float first_flash(const Model3D& model, short sequence) const; // 0 to 1 of the sequence; more if none

	// Gas and fire in the skin, from its glow image, don't count as solid.
	void find_gas(const Model3D& model, const ImageDescriptor& glow);

	// How many world units one of the numbers that the card gets stands for.
	float unit() const { return _scale; }

	// How far the places on the model at rest can reach.
	float extent() const { return _scale * 32767; }

	// Forgets the buffers; delete_buffers if the OpenGL context they are in lives.
	void clear(bool delete_buffers);

	std::map<std::pair<short, short>, ModelFlash> flashes; // of (sequence, frame)
	std::set<short> clear_only; // sequences that show nothing solid, such as fire
	std::set<short> varied;     // and those that are turned and sized differently for each object, whose gas is flames

	// Other deaths for the same sprites, and the bodies they leave. A body must be that
	// of its own death, also in a saved game, so an object's place in the game picks both.
	std::map<short, std::vector<short>> others;
	short way_to_show(short sequence, short object) const;

private:
	struct Pose {
		GLuint buffer = 0;
		uint64_t used = 0; // when it was last drawn
		PoseReach reach;
	};
	struct Shown { const Pose *from, *to; float share; };
	struct BentVertex { float position[3], normal[3]; };
	struct SkinVertex { float position[3] = {}, normal[3] = {}; uint16_t first = 0, second = 0; float blend = 0; }; // at rest, and its bones

	void weld(Model3D& model);
	// Where the bones take each vertex; where it is at rest without them.
	void bend(Model3D& model, const std::vector<BonePose>* bones, std::vector<BentVertex>& vertices) const;
	// quick: for a pose that is gone with the next tick, its reach is measured at some vertices only.
	void fill(Pose& pose, Model3D& model, const std::vector<BonePose>* bones, bool quick = false);
	const Pose& pose(Model3D& model, PoseMoment moment);
	const Pose& pose(Model3D& model, const ModelMotion::Shown& shown);
	Shown shown(Model3D& model, const rectangle_definition& rect);
	static void forget_old_poses();
	size_t pose_bytes() const; // the size of each
	static std::set<ModelPoses*>& all();
	void light_flash(Shader& shader, const Model3D& model, const rectangle_definition& rect) const;

	std::vector<GLushort> _indices;
	std::vector<short> _parents; // of each bone
	std::vector<GLushort> _corners; // of each vertex, one corner in the model that has it
	std::vector<SkinVertex> _skin; // none if the model has no bones
	GLsizei _index_count = 0;
	float _scale = 1;
	GLuint _index_buffer = 0, _texture_buffer = 0;
	std::map<PoseMoment, Pose> _poses;
	std::map<uint32_t, Pose> _moving; // from one action to the next, each for one creature and two ticks
	static size_t _all_bytes; // of every model's poses
	std::vector<bool> _gas; // of each corner in the model; none if it isn't known
};

// flare, self_luminosity: the light the player carries, as the walls get it.
bool RenderLitModel(const rectangle_definition& rect, OGL_ModelData& model, short collection,
	float flare, float self_luminosity, bool glow_pass);

// What a model covers of the floor under it: an ellipse. In world units.
struct Footprint {
	float at[2];    // its middle
	float ahead[2]; // which way the first half goes
	float half[2];
	float bottom;   // the height of the lowest part
};
bool FindFootprint(const rectangle_definition& rect, Footprint& print); // false if it has none, or not yet

// Blood in the skin of the model that it belongs to, higher than its mesh says by rises.
// The graphics card keeps each mesh for as long as it is in view.
struct BloodMesh;
void RenderHoles(const BloodMesh& mesh, float rises);
void RenderBlood(const BloodMesh& mesh, float rises, float flare, float self_luminosity, bool landed, bool glow_pass);
void ForgetUnseenBlood(); // once a frame
void ForgetBlood(bool delete_buffers);

#endif

#endif
