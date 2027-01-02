#ifndef _OGL_SHADER_
#define _OGL_SHADER_
/*
 OGL_SHADER.H
 
 Copyright (C) 2009 by Clemens Unterkofler and the Aleph One developers
 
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
 
 Implements OpenGL vertex/fragment shader class
 */

#include <string>
#include <map>
#include "OGL_Headers.h"
#include "FileHandler.h"

#ifdef HAVE_OPENGL

class Shader {

friend class XML_ShaderParser;
friend class Shader_MML_Parser;
public:
	enum UniformName {
		U_Texture0,
		U_Texture1,
		U_Texture2,
		U_Texture3,
		U_Time,
		U_Pulsate,
		U_Wobble,
		U_Flare,
		U_BloomScale,
		U_BloomShift,
		U_Repeat,
		U_OffsetX,
		U_OffsetY,
		U_Pass,
		U_FogMix,
		U_Visibility,
        U_TransferFadeOut,
		U_Depth,
		U_StrictDepthMode,
		U_Glow,
		U_LandscapeInverseMatrix,
		U_ScaleX,
		U_ScaleY,
		U_Yaw,
		U_Pitch,
		U_SelfLuminosity,
		U_GammaAdjust,
		U_LogicalWidth,
		U_LogicalHeight,
		U_PixelWidth,
		U_PixelHeight,
		U_FogMode,
		U_Light,
		U_Fire,
		U_Effect,
		U_Tint,
		U_PoseMix,
		U_FlashAt,
		U_FlashColor,
		U_WoundThin,
		U_WoundThick,
		U_Wounds,
		U_Walls,
		U_Around,
		NUMBER_OF_UNIFORM_LOCATIONS
	};

	enum ShaderType {
		S_Error,
        S_Blur,
		S_Bloom,
		S_Landscape,
		S_LandscapeBloom,
		S_LandscapeInfravision,
		S_Sprite,
		S_SpriteBloom,
		S_SpriteInfravision,
		S_Invincible,
		S_InvincibleBloom,
		S_Invisible,
		S_InvisibleBloom,
		S_Wall,
		S_WallBloom,
		S_WallInfravision,
		S_Bump,
		S_BumpBloom,
		S_Gamma,
		S_LandscapeSphere,
		S_LandscapeSphereBloom,
		S_LandscapeSphereInfravision,
		S_WeaponModel,
		S_LitModel,
		S_LitClear,
		S_Liquid,
		S_BulletHole,
		S_Shadow,
		NUMBER_OF_SHADER_TYPES
	};

	static constexpr int MOST_WOUNDS = 12; // that show on one creature, as in lit_model.frag
	static constexpr int MOST_WALLS = 3; // that keep one creature off, as in lit_model.vert
private:

	GLhandleARB _programObj;
	std::string _vert;
	std::string _frag;
	int16 _passes;
	bool _loaded;

	static const char* _shader_names[NUMBER_OF_SHADER_TYPES];
	static std::vector<Shader> _shaders;

	static const char* _uniform_names[NUMBER_OF_UNIFORM_LOCATIONS];
	GLint _uniform_locations[NUMBER_OF_UNIFORM_LOCATIONS];
	float _cached_floats[NUMBER_OF_UNIFORM_LOCATIONS];
#ifdef __EMSCRIPTEN__
	// The browser's three.js renderer (GLCapture.cpp) draws the world with
	// these same shaders, so it needs their source and every uniform value,
	// not only the ones sent to OpenGL.
	float _cached_vec4s[NUMBER_OF_UNIFORM_LOCATIONS][4];
	float _cached_mat4[16];
	float _cached_wounds[4 * MOST_WOUNDS];
	float _cached_walls[8 * MOST_WALLS];
	float _cached_around[24];
	std::string _source_vert;
	std::string _source_frag;
	static Shader* _current;
#endif

	GLint getUniformLocation(UniformName name) { 
		if (_uniform_locations[name] == -1) {
			_uniform_locations[name] = glGetUniformLocationARB(_programObj, _uniform_names[name]);
		}
		return _uniform_locations[name];
	}
	
public:

	static Shader* get(ShaderType type) { return &_shaders[type]; }
	static void loadAll();
	static void unloadAll();
	
	Shader() : _programObj(0), _passes(-1), _loaded(false) {}
	Shader(const std::string& name);
	Shader(const std::string& name, FileSpecifier& vert, FileSpecifier& frag, int16& passes);
	~Shader();

	void load();
	void init();
	void enable();
	void unload();
	void setFloat(UniformName name, float); // shader must be enabled
	void setMatrix4(UniformName name, float *f);
	void setVector4(UniformName name, const float *f);
	void setWounds(const float *f); // that many vectors of 4
	void setWalls(const float *f); // two vectors of 4 for each
	void setAround(const float *f); // six vectors of 4

	int16 passes();

	static void disable();

#ifdef __EMSCRIPTEN__
	static Shader* current() { return _current; }
	int type() const { return static_cast<int>(this - &_shaders[0]); }
	const float* cachedFloats() const { return _cached_floats; }
	const float* cachedVec4(UniformName name) const { return _cached_vec4s[name]; }
	const float* cachedMat4() const { return _cached_mat4; }
	const float* cachedWounds() const { return _cached_wounds; }
	const float* cachedWalls() const { return _cached_walls; }
	const float* cachedAround() const { return _cached_around; }
	const std::string& sourceVert() const { return _source_vert; }
	const std::string& sourceFrag() const { return _source_frag; }
	static const char* uniformName(int i) { return _uniform_names[i]; }
#endif
};


class InfoTree;
void parse_mml_opengl_shader(const InfoTree& root);
void reset_mml_opengl_shader();

#endif

#endif
