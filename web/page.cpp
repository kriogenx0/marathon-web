/*
 *  Browser build: the engine's side of the page's own menus (web/shell.html):
 *  the pause screen, settings, level and saved-game lists, terminals and
 *  captions. Requests from the page wait for the main loop (web_page_idle).
 */

#include "cseries.h"
#include "page.h"

#include "FileHandler.h"
#include "InfoTree.h"
#include "OpenALManager.h"
#include "QuickSave.h"
#include "SoundManager.h"
#include "ViewControl.h"
#include "computer_interface.h"
#include "csstrings.h"
#include "fades.h"
#include "interface.h"
#include "interpolated_world.h"
#include "map.h"
#include "player.h"
#include "preferences.h"
#include "screen.h"
#include "sdl_dialogs.h"
#include "vbl.h"

#include <emscripten/em_asm.h>
#include <emscripten/emscripten.h>

#include <algorithm>
#include <cmath>
#include <functional>
#include <string>
#include <utility>
#include <vector>

extern void UpdateFieldOfView();	// RenderOther/screen.cpp
extern void web_follow_canvas_shape();	// RenderOther/screen.cpp
extern void show_quit_without_saving(std::function<void()> accept_callback);	// Misc/interface.cpp

/* ---------- settings */

// Numbers shared with SETTINGS in shell.html.
enum {
	_setting_volume,	// 0-20
	_setting_music,		// 0-40
	_setting_brightness,	// 0-7
	_setting_fps,		// 30, 60, 120, or 0 for no limit
	_setting_look_speed,	// percent of the default
	_setting_invert_look,
	_setting_difficulty,	// 0-4
	_setting_field_of_view,	// degrees across a 16:9 screen
	_setting_quick_looks,
	NUMBER_OF_WEB_SETTINGS
};

static const float default_look_speed = FIXED_ONE / 4;	// as in default_input_preferences

static std::vector<std::pair<int, int>> changed_settings;
static bool reduce_flashing = false;

extern "C" EMSCRIPTEN_KEEPALIVE int marathon_get_setting(int setting)
{
	switch (setting)
	{
		case _setting_volume: return static_cast<int>(sound_preferences->volume_db / 2 + 20);
		case _setting_music: return static_cast<int>(sound_preferences->music_db + 20);
		case _setting_brightness: return graphics_preferences->screen_mode.gamma_level;
		case _setting_fps: return graphics_preferences->fps_target;
		case _setting_look_speed: return static_cast<int>(std::lround(100 * input_preferences->sens_horizontal / default_look_speed));
		case _setting_invert_look: return TEST_FLAG(input_preferences->modifiers, _inputmod_invert_mouse) ? 1 : 0;
		case _setting_difficulty: return player_preferences->difficulty_level;
		case _setting_field_of_view: return static_cast<int>(std::lround(View_FOV_Normal()));
		case _setting_quick_looks: return input_preferences->quick_looks ? 1 : 0;
		default: return 0;
	}
}

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_set_setting(int setting, int value)
{
	changed_settings.emplace_back(setting, value);
}

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_reduce_flashing(int reduce)
{
	reduce_flashing = reduce != 0;
}

bool web_reduce_flashing()
{
	return reduce_flashing;
}

static void apply_setting(int setting, int value)
{
	switch (setting)
	{
		case _setting_volume:
			sound_preferences->volume_db = (std::clamp(value, 0, 20) - 20) * 2;
			if (OpenALManager::Get())
				OpenALManager::Get()->SetMasterVolume(SoundManager::From_db(sound_preferences->volume_db));
			break;
		case _setting_music:
			sound_preferences->music_db = std::clamp(value, 0, 40) - 20;
			if (OpenALManager::Get())
				OpenALManager::Get()->SetMusicVolume(SoundManager::From_db(sound_preferences->music_db, true));
			break;
		case _setting_brightness:
			graphics_preferences->screen_mode.gamma_level = std::clamp(value, 0, NUMBER_OF_GAMMA_LEVELS - 1);
			if (get_game_state() == _game_in_progress)
				change_gamma_level(graphics_preferences->screen_mode.gamma_level);
			break;
		case _setting_fps:
			if (value != 0 && value != 30 && value != 60 && value != 120)
				break;
			graphics_preferences->fps_target = value;
			if (get_game_state() == _game_in_progress)
				init_interpolated_world();
			break;
		case _setting_look_speed:
		{
			// Both directions, keeping any difference set in the engine's own dialog.
			const float scale = std::clamp(value, 10, 1000) * default_look_speed / 100 / std::max(1, static_cast<int>(input_preferences->sens_horizontal));
			input_preferences->sens_horizontal = static_cast<_fixed>(std::lround(input_preferences->sens_horizontal * scale));
			input_preferences->sens_vertical = static_cast<_fixed>(std::lround(input_preferences->sens_vertical * scale));
			break;
		}
		case _setting_invert_look:
			SET_FLAG(input_preferences->modifiers, _inputmod_invert_mouse, value != 0);
			break;
		case _setting_difficulty:
			// For the next new game, as in the engine's preferences.
			player_preferences->difficulty_level = std::clamp(value, 0, static_cast<int>(NUMBER_OF_GAME_DIFFICULTY_LEVELS) - 1);
			break;
		case _setting_field_of_view:
			graphics_preferences->screen_mode.fov = std::clamp(value, 60, 120);
			if (get_game_state() == _game_in_progress)
				UpdateFieldOfView();
			break;
		case _setting_quick_looks:
			input_preferences->quick_looks = value != 0;
			break;
	}
}

/* ---------- pause screen */

enum {
	_pause_resume = 1,
	_pause_graphics,
	_pause_controls,
	_pause_sound,
	_pause_exit
};

static int pause_request = 0;

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_pause_command(int command)
{
	pause_request = command;
}

static void close_game()
{
	if (OpenALManager::Get())
		OpenALManager::Get()->Pause(false);
	set_game_state(_close_game);
}

static void run_pause_command(int command)
{
	if (get_game_state() != _game_in_progress || ingame_dialog_active() || get_keyboard_controller_status())
		return;
	switch (command)
	{
		case _pause_resume:
			resume_game();
			break;
		case _pause_graphics:
			graphics_dialog_ingame();
			break;
		case _pause_controls:
			controls_dialog(true);
			break;
		case _pause_sound:
			sound_dialog(true);
			break;
		case _pause_exit:
			// The page keeps the game, so that the main menu can continue it.
			// Ask first only if it couldn't.
			if (EM_ASM_INT({ return window.marathonKeepGame && window.marathonKeepGame() ? 1 : 0; }))
				close_game();
			else
				show_quit_without_saving(close_game);
			break;
	}
}

/* ---------- level and saved-game lists */

static std::string json;	// what the page is reading

static void append_json_string(const std::string& text)
{
	json += '"';
	for (const char c : text)
	{
		if (c == '"' || c == '\\')
			json += '\\';
		if (static_cast<unsigned char>(c) >= ' ')
			json += c;
	}
	json += '"';
}

extern "C" EMSCRIPTEN_KEEPALIVE const char* marathon_levels()
{
	std::vector<entry_point> levels;
	get_entry_points(levels, _single_player_entry_point);
	json = "[";
	for (const auto& level : levels)
	{
		if (json.size() > 1)
			json += ',';
		json += "{\"number\":" + std::to_string(level.level_number) + ",\"name\":";
		append_json_string(mac_roman_to_utf8(level.level_name));
		json += '}';
	}
	json += ']';
	return json.c_str();
}

static std::vector<std::string> saved_game_paths;	// by index in the list

extern "C" EMSCRIPTEN_KEEPALIVE const char* marathon_saved_games()
{
	QuickSaves::instance()->enumerate();
	json = "[";
	saved_game_paths.clear();
	for (const auto& save : *QuickSaves::instance())
	{
		if (json.size() > 1)
			json += ',';
		json += "{\"index\":" + std::to_string(saved_game_paths.size()) + ",\"name\":";
		saved_game_paths.push_back(save.save_file.GetPath());
		append_json_string(save.name.empty() ? save.level_name : save.name);
		json += ",\"time\":" + std::to_string(static_cast<long long>(save.save_time)) + ",\"played\":";
		append_json_string(save.formatted_ticks);
		json += '}';
	}
	json += ']';
	QuickSaves::instance()->clear();
	return json.c_str();
}

std::string web_saved_game_path(int index)
{
	return index >= 0 && index < static_cast<int>(saved_game_paths.size()) ? saved_game_paths[index] : std::string();
}

static short chosen_level = NONE;

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_choose_level(int level)
{
	chosen_level = static_cast<short>(level);
}

short web_take_chosen_level()
{
	const short level = chosen_level;
	chosen_level = NONE;
	return level;
}

/* ---------- terminals */

static uint32 terminal_requests = 0;

// 1: read on, as Return does; -1: page back; 0: leave the terminal.
extern "C" EMSCRIPTEN_KEEPALIVE void marathon_terminal_turn(int direction)
{
	terminal_requests |= direction > 0 ? _web_terminal_next : direction < 0 ? _web_terminal_back : _web_terminal_leave;
}

uint32 web_terminal_requests()
{
	return std::exchange(terminal_requests, 0);
}

int web_input_device()
{
	return EM_ASM_INT({ return window.marathonInputDevice | 0; });
}

/* ---------- save terminals */

void web_game_saved(bool success)
{
	EM_ASM({ if (window.marathonGameSaved) window.marathonGameSaved($0 !== 0); }, success ? 1 : 0);
}

/* ---------- captions */

void web_caption(const char* text)
{
	EM_ASM({ if (window.marathonCaption) window.marathonCaption(UTF8ToString($0)); }, text);
}

/* ---------- terminal voice */

void web_terminal_page(const char* group, int length, int page_start, int page_end, bool more_text)
{
	// The terminal can be drawn every frame: only news goes to the page.
	static const char* shown_group = nullptr;
	static int shown[3] = { -1, -1, -1 };
	if (group == shown_group && shown[0] == length && shown[1] == page_start && shown[2] == page_end)
		return;
	shown_group = group;
	shown[0] = length; shown[1] = page_start; shown[2] = page_end;

	// Mac Roman, read as Latin-1: the voice only matches letters and digits.
	EM_ASM({
		if (!window.marathonVoice) return;
		let text = '';
		for (let i = 0; i < $1; i++) text += String.fromCharCode(HEAPU8[$0 + i]);
		window.marathonVoice.page(text, $2, $3, !!$4);
	}, group, length, page_start, page_end, more_text);
}

/* ---------- main loop */

void web_page_idle()
{
	if (!changed_settings.empty())
	{
		for (const auto& [setting, value] : std::exchange(changed_settings, {}))
			apply_setting(setting, value);
		write_preferences();
	}

	web_follow_canvas_shape();

	if (const int command = std::exchange(pause_request, 0))
		run_pause_command(command);

	const bool reading = get_game_state() == _game_in_progress && get_keyboard_controller_status() &&
		player_in_terminal_mode(local_player_index);
	static int shown_reading = -1;
	if (reading != shown_reading)
	{
		shown_reading = reading;
		terminal_requests = 0;
		if (!reading) web_terminal_page(nullptr, 0, -1, -1, false);
		EM_ASM({ if (window.marathonTerminal) window.marathonTerminal(!!$0); }, reading);
	}
}

/* ---------- files fetched while the game runs (later.js) */

static bool files_arrived = false;

// The page has put more files, or parts of them, in their places.
extern "C" EMSCRIPTEN_KEEPALIVE void marathon_files_arrived()
{
	files_arrived = true;
}

bool web_files_arrived()
{
	return std::exchange(files_arrived, false);
}

bool web_still_to_come(const char* path)
{
	return EM_ASM_INT({ return window.marathonLater.wantFile(UTF8ToString($0)); }, path);
}

bool web_sound_still_to_come(int group_offset)
{
	return EM_ASM_INT({ return window.marathonLater.wantSound($0); }, group_offset);
}

void web_entering_level()
{
	EM_ASM({ window.marathonLater.enterLevel(); });
}

void web_wait_for_level(short level)
{
	while (EM_ASM_INT({ return window.marathonLater.wantLevel($0); }, level))
		emscripten_sleep(50);
}

// Lets the browser work until missing() is false, for this many milliseconds at most.
template <typename Missing> static bool wait_while(Missing missing, double longest)
{
	for (const double start = emscripten_get_now(); missing(); emscripten_sleep(20))
		if (emscripten_get_now() - start > longest) return false;
	return true;
}

bool web_wait_for_file(const char* path)
{
	return wait_while([&] { return web_still_to_come(path); }, 8000);
}

bool web_wait_for_resource(const char* type, int id)
{
	return wait_while([&] { return EM_ASM_INT({ return window.marathonLater.wantResource(UTF8ToString($0), $1); }, type, id); }, 8000);
}

void web_wait_for_art()
{
	wait_while([] { return EM_ASM_INT({ return window.marathonLater.artOnItsWay(); }); }, 1500);
}
