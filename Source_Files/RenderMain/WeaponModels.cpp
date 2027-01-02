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

	3D models for the weapons in the player's hands. See WeaponModels.h, and
	"web/plugins/3D Weapons/weapons.mml" for the MML.
*/

#include "OGL_Headers.h"

#ifdef HAVE_OPENGL

#include "WeaponModels.h"
#include "TracedLight.h"

#include "InfoTree.h"
#include "Logging.h"
#include "OGL_Shader.h"
#include "OGL_Textures.h"
#include "csmisc.h"
#include "player.h"
#include "render.h"
#include "weapons.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#ifdef __EMSCRIPTEN__
#include "page.h"
#endif
#include "GLCapture.h" // browser: the three.js renderer records these draws

extern GLdouble Screen_2_Clip[16];
extern player_weapon_data* get_player_weapon_data(const short player_index); // weapons.cpp

namespace {

// Eye to weapon, in model units, of which the screen is 1024 high there.
// tools/weapons3d/preview.html uses the same.
constexpr double WEAPON_DISTANCE = 1200;
constexpr double NEAR_PLANE = 50;
constexpr double FAR_PLANE = 6000;

constexpr double RADIANS_PER_FIXED_ANGLE = 2 * 3.14159265358979 / (double(FIXED_ONE) * FULL_CIRCLE);
constexpr double DEGREES_PER_FIXED_ANGLE = 360.0 / (double(FIXED_ONE) * FULL_CIRCLE);

// ---- column-major 4x4 matrices ----

struct Matrix {
	double m[16] = {1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1};

	Matrix operator*(const Matrix& b) const
	{
		Matrix r;
		for (int col = 0; col < 4; ++col)
			for (int row = 0; row < 4; ++row)
			{
				double sum = 0;
				for (int k = 0; k < 4; ++k)
					sum += m[k * 4 + row] * b.m[col * 4 + k];
				r.m[col * 4 + row] = sum;
			}
		return r;
	}
};

Matrix translation(double x, double y, double z)
{
	Matrix r;
	r.m[12] = x; r.m[13] = y; r.m[14] = z;
	return r;
}

Matrix scaling(double x, double y, double z)
{
	Matrix r;
	r.m[0] = x; r.m[5] = y; r.m[10] = z;
	return r;
}

// axis: 0 x, 1 y, 2 z
Matrix rotation(double degrees, int axis)
{
	const double a = degrees * 3.14159265358979 / 180, c = std::cos(a), s = std::sin(a);
	const int i = (axis + 1) % 3, j = (axis + 2) % 3;
	Matrix r;
	r.m[i * 4 + i] = c; r.m[i * 4 + j] = s;
	r.m[j * 4 + i] = -s; r.m[j * 4 + j] = c;
	return r;
}

// ---- poses ----

struct Pose {
	enum { X, Y, Z, Pitch, Yaw, Roll, Scale, Glow, Glitch, Count };
	float v[Count] = {0, 0, 0, 0, 0, 0, 1, 1, 0};

	void read(const InfoTree& tree)
	{
		static const char* names[Count] = {"x", "y", "z", "pitch", "yaw", "roll", "scale", "glow", "glitch"};
		for (int i = 0; i < Count; ++i)
			tree.read_attr(names[i], v[i]);
	}

	Pose mix(const Pose& to, float t) const
	{
		Pose r;
		for (int i = 0; i < Count; ++i)
			r.v[i] = v[i] + (to.v[i] - v[i]) * t;
		return r;
	}
};

struct Point {
	float x = 0, y = 0, z = 0;
};

Matrix apply(const Matrix& m, const Pose& p, const Point& rest, const Point& pivot)
{
	return m * translation(p.v[Pose::X] + rest.x + pivot.x, p.v[Pose::Y] + rest.y + pivot.y, p.v[Pose::Z] + rest.z + pivot.z)
		* rotation(p.v[Pose::Yaw], 1) * rotation(p.v[Pose::Pitch], 0) * rotation(p.v[Pose::Roll], 2)
		* scaling(p.v[Pose::Scale], p.v[Pose::Scale], p.v[Pose::Scale])
		* translation(-pivot.x, -pivot.y, -pivot.z);
}

struct Key {
	float frame;
	Pose pose;
};

struct PartDefinition {
	Point rest, pivot;
	bool hidden = false;
	float ammo_roll = 0; // turned by this many degrees more when the magazine is full
	float charge_glow = 0, charge_from = 0, charge_to = 1; // glows this much more once the weapon's charge has gone from one to the other
	float tint[3] = {1.f, 0.72f, 0.2f}; // muzzle flash colour
	std::map<short, std::vector<Key>> tracks; // by sequence

	float last_frame(short sequence) const
	{
		auto it = tracks.find(sequence);
		return it == tracks.end() ? 0 : it->second.back().frame;
	}

	// False if the part isn't drawn at that moment.
	bool evaluate(short sequence, float frame, Pose& pose) const
	{
		pose = Pose();
		auto it = tracks.find(sequence);
		if (it == tracks.end())
			return !hidden;

		const auto& keys = it->second;
		if (hidden && (frame < keys.front().frame || frame > keys.back().frame))
			return false;

		size_t i = 0;
		while (i + 1 < keys.size() && keys[i + 1].frame <= frame) ++i;
		const Key& a = keys[i];
		const Key& b = keys[std::min(i + 1, keys.size() - 1)];
		float t = b.frame > a.frame ? std::clamp((frame - a.frame) / (b.frame - a.frame), 0.f, 1.f) : 0.f;
		pose = a.pose.mix(b.pose, t * t * (3 - 2 * t));
		return true;
	}
};

// ---- model files ----

// As the vertex arrays want it
struct Vertex {
	GLfloat position[3];
	GLfloat normal[3];
	GLfloat color[4];   // the alpha is the ambient occlusion
	GLfloat surface[4]; // metal, gloss, glow, material
};

struct Part {
	std::string name;
	bool additive = false; // a muzzle flash
	std::vector<Vertex> vertices;
	std::vector<GLushort> indices;
	GLuint vertex_buffer = 0, index_buffer = 0;
	const PartDefinition* definition = nullptr;
};

class Reader {
public:
	explicit Reader(const std::vector<uint8>& data) : _data(data) {}

	const uint8* bytes(size_t count)
	{
		if (count > _data.size() - _at)
			throw std::runtime_error("the file is cut short");
		const uint8* p = _data.data() + _at;
		_at += count;
		return p;
	}

	uint32 u32()
	{
		const uint8* p = bytes(4);
		return p[0] | (p[1] << 8) | (p[2] << 16) | (uint32(p[3]) << 24);
	}

private:
	const std::vector<uint8>& _data;
	size_t _at = 0;
};

// The layout is written by write_model() in tools/weapons3d/sdf.py.
std::vector<Part> read_parts(const std::vector<uint8>& data)
{
	constexpr size_t RECORD = 18;
	Reader in(data);
	if (memcmp(in.bytes(4), "A1W1", 4) != 0)
		throw std::runtime_error("not a weapon model");

	std::vector<Part> parts;
	for (uint32 left = in.u32(); left > 0; --left)
	{
		Part part;
		const char* name = reinterpret_cast<const char*>(in.bytes(16));
		part.name.assign(name, std::find(name, name + 16, '\0'));
		part.additive = in.u32() & 1;
		const uint32 vertex_count = in.u32();
		const uint32 index_count = in.u32();
		if (vertex_count > 65536 || index_count > (1u << 24) || index_count % 3)
			throw std::runtime_error("bad counts");

		const uint8* p = in.bytes(vertex_count * RECORD);
		part.vertices.resize(vertex_count);
		for (Vertex& v : part.vertices)
		{
			for (int i = 0; i < 3; ++i)
			{
				v.position[i] = int16(p[i * 2] | (p[i * 2 + 1] << 8)) / 16.f;
				v.normal[i] = int8(p[6 + i]) / 127.f;
			}
			for (int i = 0; i < 4; ++i)
				v.color[i] = p[10 + i] / 255.f;
			for (int i = 0; i < 3; ++i)
				v.surface[i] = p[14 + i] / 255.f;
			v.surface[3] = p[17];
			p += RECORD;
		}

		p = in.bytes(size_t(index_count) * 2);
		part.indices.resize(index_count);
		for (GLushort& index : part.indices)
		{
			index = p[0] | (p[1] << 8);
			if (index >= vertex_count)
				throw std::runtime_error("bad index");
			p += 2;
		}
		parts.push_back(std::move(part));
	}
	return parts;
}

struct Model {
	FileSpecifier file;
	Pose placement;
	std::map<std::string, PartDefinition> definitions; // by part name; "all" is the whole weapon
	std::vector<Part> parts;
	int16 finish = NONE; // the sequence whose keys play to their end, even when the game moves on sooner
	bool loaded = false;

	const PartDefinition& definition(const std::string& name)
	{
		return definitions[name];
	}

	// Reads the file the first time. False if it can't be used.
	bool load()
	{
		if (loaded) return !parts.empty();
#ifdef __EMSCRIPTEN__
		if (web_still_to_come(file.GetPath())) return false;	// its sprites show until then
#endif
		loaded = true;

		OpenedFile opened;
		int32 length = 0;
		if (!file.Open(opened) || !opened.GetLength(length) || length <= 0)
		{
			logError("Can't open weapon model %s", file.GetPath());
			return false;
		}
		std::vector<uint8> data(length);
		if (!opened.Read(length, data.data()))
		{
			logError("Can't read weapon model %s", file.GetPath());
			return false;
		}
		try {
			parts = read_parts(data);
		} catch (const std::runtime_error& e) {
			logError("Can't use weapon model %s: %s", file.GetPath(), e.what());
			return false;
		}
		for (Part& part : parts)
			part.definition = &definition(part.name);
		return !parts.empty();
	}

	void unload_buffers()
	{
		for (Part& part : parts)
		{
			if (part.vertex_buffer) glDeleteBuffersARB(1, &part.vertex_buffer);
			if (part.index_buffer) glDeleteBuffersARB(1, &part.index_buffer);
			part.vertex_buffer = part.index_buffer = 0;
		}
	}
};

std::vector<std::shared_ptr<Model>> models;
std::map<std::pair<short, short>, std::shared_ptr<Model>> models_by_sequence; // collection, sequence

// How full the magazine of the weapon in hand is, 0 to 1
float loaded_ammo()
{
	const short weapon = get_player_weapon_data(current_player_index)->current_weapon;
	if (weapon == NONE) return 0;
	const short maximum = get_player_weapon_ammo_maximum(current_player_index, weapon, _primary_weapon);
	if (maximum <= 0) return 0;
	return std::clamp(get_player_weapon_ammo_count(current_player_index, weapon, _primary_weapon) / float(maximum), 0.f, 1.f);
}

// ---- motion between frames ----

// The game steps 30 times a second and jumps between sequences; the drawn pose
// follows a moment behind, so it moves smoothly at any frame rate.
struct Follower {
	const Model* model = nullptr;
	uint64_t last = 0;
	short sequence = 0;
	double y = 0; // where the game held it
	short played = NONE; // the sequence whose keys were drawn last, how far, and the game's ticks a frame
	float frame = 0;
	int ticks = 1;
	Pose all;
	std::vector<Pose> parts;
	std::vector<char> visible;
};

constexpr int MAXIMUM_SLOTS = 32;
Follower followers[MAXIMUM_SLOTS];

// The weapon trails a little behind when the player turns.
struct Sway {
	uint64_t last = 0;
	double yaw = 0, pitch = 0;            // where the player looked, degrees
	double trail_yaw = 0, trail_pitch = 0; // how far the weapon is behind
} sway;

double wrap_degrees(double a)
{
	return a - 360 * std::floor((a + 180) / 360);
}

void update_sway(const view_data& view, uint64_t now)
{
	if (now == sway.last) return;
	const double yaw = view.virtual_yaw * DEGREES_PER_FIXED_ANGLE;
	const double pitch = wrap_degrees(view.virtual_pitch * DEGREES_PER_FIXED_ANGLE);
	const double seconds = (now - sway.last) / double(MACHINE_TICKS_PER_SECOND);
	double turned = wrap_degrees(yaw - sway.yaw), tilted = pitch - sway.pitch;
	if (seconds > 0.5 || std::fabs(turned) > 60)
	{
		// A new level, a teleport or a long pause
		sway.trail_yaw = sway.trail_pitch = turned = tilted = 0;
	}
	const double keep = std::exp(-seconds / 0.09);
	sway.trail_yaw = std::clamp((sway.trail_yaw + turned) * keep, -14., 14.);
	sway.trail_pitch = std::clamp((sway.trail_pitch + tilted) * keep, -10., 10.);
	sway.yaw = yaw;
	sway.pitch = pitch;
	sway.last = now;
}

// ---- drawing ----

const GLvoid* offset(size_t bytes)
{
	return reinterpret_cast<const GLvoid*>(bytes);
}

void draw_part(Part& part)
{
	if (!part.vertex_buffer)
	{
		glGenBuffersARB(1, &part.vertex_buffer);
		glBindBufferARB(GL_ARRAY_BUFFER_ARB, part.vertex_buffer);
		glBufferDataARB(GL_ARRAY_BUFFER_ARB, part.vertices.size() * sizeof(Vertex), part.vertices.data(), GL_STATIC_DRAW_ARB);
		glGenBuffersARB(1, &part.index_buffer);
		glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, part.index_buffer);
		glBufferDataARB(GL_ELEMENT_ARRAY_BUFFER_ARB, part.indices.size() * sizeof(GLushort), part.indices.data(), GL_STATIC_DRAW_ARB);
	}
	glBindBufferARB(GL_ARRAY_BUFFER_ARB, part.vertex_buffer);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, part.index_buffer);
	glVertexPointer(3, GL_FLOAT, sizeof(Vertex), offset(offsetof(Vertex, position)));
	glNormalPointer(GL_FLOAT, sizeof(Vertex), offset(offsetof(Vertex, normal)));
	glColorPointer(4, GL_FLOAT, sizeof(Vertex), offset(offsetof(Vertex, color)));
	glTexCoordPointer(4, GL_FLOAT, sizeof(Vertex), offset(offsetof(Vertex, surface)));
	glDrawElements(GL_TRIANGLES, GLsizei(part.indices.size()), GL_UNSIGNED_SHORT, nullptr);
}

// Perspective onto the game's view, whose middle is the eye's axis. Built on
// the renderer's own screen matrix, which knows the view's place and which way is up.
Matrix projection(const view_data& view)
{
	Matrix screen, eye;
	std::copy(Screen_2_Clip, Screen_2_Clip + 16, screen.m);
	const double focal = view.screen_height * WEAPON_DISTANCE / 1024;
	std::fill(eye.m, eye.m + 16, 0.);
	eye.m[0] = focal;
	eye.m[5] = -focal;
	eye.m[8] = -view.screen_width / 2.;
	eye.m[9] = -view.screen_height / 2.;
	eye.m[11] = -1;
	Matrix r = screen * eye;
	r.m[2] = r.m[6] = 0;
	r.m[10] = -(FAR_PLANE + NEAR_PLANE) / (FAR_PLANE - NEAR_PLANE);
	r.m[14] = -2 * FAR_PLANE * NEAR_PLANE / (FAR_PLANE - NEAR_PLANE);
	return r;
}

bool depth_cleared = false;

} // namespace

void BeginWeaponModels()
{
	depth_cleared = false;
}

bool RenderWeaponModel(const view_data& view, const weapon_display_information& display,
	const rectangle_definition& rect, short slot, const WeaponModelLighting& lighting)
{
	auto it = models_by_sequence.find({GET_COLLECTION(display.collection), display.shape_index});
	if (it == models_by_sequence.end() || slot < 0 || slot >= MAXIMUM_SLOTS) return false;
	Model& model = *it->second;
	if (!model.load()) return false;

	// Pose the weapon.
	const uint64_t now = machine_tick_count();
	short sequence = display.shape_index;
	float frame = display.Frame + (display.Ticks > 0 ? std::clamp(float(display.Phase) / display.Ticks, 0.f, 1.f) : 0.f);
	Follower& f = followers[slot];
	const bool restart = f.model != &model || now - f.last > MACHINE_TICKS_PER_SECOND / 4;
	const float follow = restart ? 1.f : 1.f - std::exp(-float(now - f.last) / (0.030f * MACHINE_TICKS_PER_SECOND));
	if (restart)
	{
		f.model = &model;
		f.parts.assign(model.parts.size(), Pose());
		f.visible.assign(model.parts.size(), false);
	}
	const uint64_t before = f.last;
	f.last = now;

	auto pursue = [follow](Pose& pose, const Pose& target) {
		// Whole turns end where they began; don't unwind them.
		for (int i : {Pose::Pitch, Pose::Yaw, Pose::Roll})
			pose.v[i] = target.v[i] + float(wrap_degrees(pose.v[i] - target.v[i]));
		pose = pose.mix(target, follow);
	};

	// Reloading can hold the weapon at quite another height than firing it. Its
	// pose starts from where it was seen last, so it eases there without a jump.
	const double y = (0.5 - display.vertical_position / double(FIXED_ONE)) * 1024;
	if (!restart && f.sequence != display.shape_index && std::fabs(f.y - y) > 1024 / 5.)
	{
		const Matrix turned = apply(Matrix(), model.placement, Point(), Point());
		const double size = model.placement.v[Pose::Scale];
		for (int i = 0; i < 3; ++i)
			f.all.v[Pose::X + i] += float(turned.m[i * 4 + 1] * (f.y - y) / (size * size));
	}
	f.sequence = display.shape_index;
	f.y = y;

	// The first Marathon shows a weapon at rest for the last part of its shot. If
	// the model asks for it, the shot's keys play on to their end by the clock.
	const PartDefinition& all = model.definition("all");
	if (sequence == model.finish)
		f.ticks = std::max<int>(display.Ticks, 1);
	else if (!restart && model.finish != NONE && f.played == model.finish)
	{
		const float next = f.frame + float(now - before) / MACHINE_TICKS_PER_SECOND * TICKS_PER_SECOND / f.ticks;
		if (next < all.last_frame(model.finish))
		{
			sequence = model.finish;
			frame = next;
		}
	}
	f.played = sequence;
	f.frame = frame;

	Pose target;
	all.evaluate(sequence, frame, target);
	const float glitched = restart ? 0 : f.all.v[Pose::Glitch] * std::exp(-float(now - before) / (0.15f * MACHINE_TICKS_PER_SECOND));
	pursue(f.all, target);
	f.all.v[Pose::Glitch] = std::max(target.v[Pose::Glitch], glitched); // starts at once and dies down

	const float charge = get_player_weapon_charge(current_player_index);
	float fire = 0;
	for (size_t i = 0; i < model.parts.size(); ++i)
	{
		const Part& part = model.parts[i];
		const bool visible = part.definition->evaluate(sequence, frame, target);
		if (part.definition->ammo_roll != 0)
			target.v[Pose::Roll] += part.definition->ammo_roll * loaded_ammo();
		if (part.definition->charge_glow != 0)
		{
			const float from = part.definition->charge_from, to = std::max(part.definition->charge_to, from + 0.001f);
			target.v[Pose::Glow] += part.definition->charge_glow * std::clamp((charge - from) / (to - from), 0.f, 1.f);
		}
		if (visible && f.visible[i] && !part.additive)
			pursue(f.parts[i], target);
		else
			f.parts[i] = target; // it has just appeared, or is a flash
		f.visible[i] = visible;
		if (visible && part.additive)
			fire = std::max(fire, f.parts[i].v[Pose::Glow]);
	}

	// Place it where the sprite's origin would be.
	update_sway(view, now);
	const double x = (display.horizontal_position / double(FIXED_ONE) - 0.5) * 1024 * view.screen_width / view.screen_height;
	Matrix place = translation(x, y, -WEAPON_DISTANCE)
		* scaling(display.flip_horizontal ? -1 : 1, display.flip_vertical ? -1 : 1, 1);
	Pose trail;
	// The player's yaw grows clockwise.
	trail.v[Pose::Yaw] = float(sway.trail_yaw * (display.flip_horizontal ? -0.45 : 0.45));
	trail.v[Pose::Pitch] = float(sway.trail_pitch * -0.45);
	place = apply(place, trail, Point(), Point());
	place = apply(place, model.placement, Point(), Point());
	place = apply(place, f.all, all.rest, all.pivot);

	// Light and special effects
	const float carried = std::clamp(lighting.self_luminosity + lighting.flare, 0.f, 1.f);
	float light = lighting.room > carried ? lighting.room + carried * 0.5f : lighting.room * 0.5f + carried;
	light = std::clamp(light, 0.05f, 1.f);
	if (rect.flags & _SHADELESS_BIT) light = 1;
	if (lighting.glow_pass) light = 0;

	GLfloat tint[4] = {1, 1, 1, 1};
	float effect = 0;
	if (rect.transfer_mode == _static_transfer)
	{
		effect = 2;
		tint[3] = 1.f - uint16(rect.transfer_data) / float(FIXED_ONE);
	}
	else if (current_player->infravision_duration)
	{
		effect = 1;
		light = 1;
		FindInfravisionVersionRGBA(GET_COLLECTION(display.collection), tint);
	}
	else if (rect.transfer_mode == _tinted_transfer)
	{
		effect = 3;
		tint[3] = 1.f - rect.transfer_data / 32.f;
	}

	Shader* s = Shader::get(Shader::S_WeaponModel);
	s->enable();
	s->setFloat(Shader::U_Light, light);
	s->setFloat(Shader::U_Fire, lighting.glow_pass ? 0.f : std::min(fire, 1.f));
	s->setFloat(Shader::U_Yaw, float(std::fmod(view.virtual_yaw * RADIANS_PER_FIXED_ANGLE, 2 * 3.14159265358979)));
	s->setFloat(Shader::U_Pitch, float(wrap_degrees(view.virtual_pitch * DEGREES_PER_FIXED_ANGLE) * 3.14159265358979 / 180));
	s->setFloat(Shader::U_Time, float(now % (64 * MACHINE_TICKS_PER_SECOND)) / MACHINE_TICKS_PER_SECOND);
	s->setFloat(Shader::U_Effect, effect);
	float around[24] = {};
	if (effect == 0 && !lighting.glow_pass && !(rect.flags & _SHADELESS_BIT))
	{
		TracedLight::Around(current_player, view.origin, view.origin_polygon_index, float(view.virtual_yaw * RADIANS_PER_FIXED_ANGLE), lighting.room, true, around);
		// What the player carries or fires keeps its own colour.
		const float share = lighting.room / std::max(lighting.room + carried, 0.01f);
		for (int i = 0; i < 24; ++i) if (i % 4 != 3) around[i] = 1 + (around[i] - 1) * share;
	}
	s->setAround(around);

	// Glitches jump some twenty times a second, at uneven strength.
	float glitch = std::clamp(f.all.v[Pose::Glitch], 0.f, 1.f);
	float jumps = 20;
#ifdef __EMSCRIPTEN__
	if (web_reduce_flashing())
	{
		glitch *= 0.4f;
		jumps = 2.5f;
	}
#endif
	if (glitch < 0.03f) glitch = 0;
	const float jump = std::floor(float(now % (64 * MACHINE_TICKS_PER_SECOND)) / MACHINE_TICKS_PER_SECOND * jumps);
	s->setFloat(Shader::U_Wobble, glitch * (0.45f + 0.55f * std::fabs(std::sin(jump * 2.4f))));
	s->setFloat(Shader::U_Pulsate, jump);

	// The weapon is in front of everything, but its own parts hide each other.
	glDepthMask(GL_TRUE);
	if (!depth_cleared)
	{
		glClear(GL_DEPTH_BUFFER_BIT);
		depth_cleared = true;
	}
	glEnable(GL_DEPTH_TEST);
	const GLboolean culling = glIsEnabled(GL_CULL_FACE);
	glDisable(GL_CULL_FACE); // a left hand is a mirrored right hand
	glDisable(GL_ALPHA_TEST);

	glMatrixMode(GL_PROJECTION);
	glPushMatrix();
	glLoadMatrixd(projection(view).m);
	glMatrixMode(GL_MODELVIEW);
	glPushMatrix();
	glEnableClientState(GL_VERTEX_ARRAY);
	glEnableClientState(GL_TEXTURE_COORD_ARRAY);
	glEnableClientState(GL_NORMAL_ARRAY);
	glEnableClientState(GL_COLOR_ARRAY);

	// A glitching weapon is drawn twice: the bands that stay in place, then
	// those that jump sideways.
	for (int jumped = 0; jumped <= (glitch > 0 ? 1 : 0); ++jumped)
	{
		s->setFloat(Shader::U_Pass, float(jumped));
		s->setVector4(Shader::U_Tint, tint);
		glDepthMask(GL_TRUE);

		for (bool additive : {false, true})
		{
			if (additive)
			{
				glEnable(GL_BLEND);
				glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_COLOR);
				glDepthMask(GL_FALSE);
			}
			else if (effect == 3)
			{
				glEnable(GL_BLEND);
				glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
			}
			else
				glDisable(GL_BLEND);

			for (size_t i = 0; i < model.parts.size(); ++i)
			{
				Part& part = model.parts[i];
				if (part.additive != additive || !f.visible[i]) continue;
				const PartDefinition& d = *part.definition;
				glLoadMatrixd(apply(place, f.parts[i], d.rest, d.pivot).m);
				s->setFloat(Shader::U_Glow, f.parts[i].v[Pose::Glow]);
				if (additive)
				{
					const GLfloat color[4] = {d.tint[0], d.tint[1], d.tint[2], tint[3]};
					s->setVector4(Shader::U_Tint, color);
				}
				draw_part(part);
			}
		}
	}

	glBindBufferARB(GL_ARRAY_BUFFER_ARB, 0);
	glBindBufferARB(GL_ELEMENT_ARRAY_BUFFER_ARB, 0);
	glDisableClientState(GL_COLOR_ARRAY);
	glDisableClientState(GL_NORMAL_ARRAY);
	glPopMatrix();
	glMatrixMode(GL_PROJECTION);
	glPopMatrix();
	glMatrixMode(GL_MODELVIEW);
	glDepthMask(GL_TRUE);
	glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
	glEnable(GL_ALPHA_TEST);
	if (culling) glEnable(GL_CULL_FACE);
	Shader::disable();
	return true;
}

void UnloadWeaponModels()
{
	for (auto& model : models)
		model->unload_buffers();
}

// ---- MML ----

void reset_mml_opengl_weapon_models()
{
	UnloadWeaponModels();
	models_by_sequence.clear();
	models.clear();
	for (Follower& f : followers)
		f = Follower();
}

void parse_mml_opengl_weapon_model(const InfoTree& root)
{
	auto model = std::make_shared<Model>();
	std::string sequences;
	int16 collection = 0;
	if (!root.read_path("file", model->file) || !root.read_attr("sequences", sequences)
		|| !root.read_indexed("collection", collection, MAXIMUM_COLLECTIONS))
	{
		logWarning("weapon_model needs a file that exists, a collection and sequences");
		return;
	}
	model->placement.read(root);
	root.read_attr("finish", model->finish);
	model->definitions["all"];

	for (const InfoTree& tree : root.children_named("part"))
	{
		std::string name;
		if (!tree.read_attr("name", name)) continue;
		PartDefinition& part = model->definitions[name];
		tree.read_attr("x", part.rest.x);
		tree.read_attr("y", part.rest.y);
		tree.read_attr("z", part.rest.z);
		tree.read_attr("pivot_x", part.pivot.x);
		tree.read_attr("pivot_y", part.pivot.y);
		tree.read_attr("pivot_z", part.pivot.z);
		tree.read_attr("hidden", part.hidden);
		tree.read_attr("ammo_roll", part.ammo_roll);
		tree.read_attr("charge_glow", part.charge_glow);
		tree.read_attr("charge_from", part.charge_from);
		tree.read_attr("charge_to", part.charge_to);
		tree.read_attr("red", part.tint[0]);
		tree.read_attr("green", part.tint[1]);
		tree.read_attr("blue", part.tint[2]);
	}

	for (const InfoTree& tree : root.children_named("key"))
	{
		std::string name;
		int16 sequence;
		Key key;
		if (!tree.read_attr("part", name) || !tree.read_attr("sequence", sequence) || !tree.read_attr("frame", key.frame))
			continue;
		key.pose.read(tree);
		model->definitions[name].tracks[sequence].push_back(key);
	}
	for (auto& part : model->definitions)
		for (auto& track : part.second.tracks)
			std::stable_sort(track.second.begin(), track.second.end(),
				[](const Key& a, const Key& b) { return a.frame < b.frame; });

	std::replace(sequences.begin(), sequences.end(), ',', ' ');
	std::istringstream list(sequences);
	for (short sequence; list >> sequence;)
		models_by_sequence[{collection, sequence}] = model;
	models.push_back(model);
}

#endif
