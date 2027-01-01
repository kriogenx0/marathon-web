/*

	Copyright (C) 1991-2001 and beyond by Bungie Studios, Inc.
	and the "Aleph One" developers.
 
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

*/

/*
 *  mouse_sdl.cpp - Mouse handling, SDL specific implementation
 *
 *  May 16, 2002 (Woody Zenfell):
 *      Configurable mouse sensitivity
 *      Semi-hacky scheme to let mouse buttons simulate keypresses
 */

#include "cseries.h"
#include <math.h>

#include "mouse.h"
#include "player.h"
#include "shell.h"
#include "preferences.h"
#include "screen.h"

#ifdef __EMSCRIPTEN__
#include <emscripten/em_asm.h>
#include <emscripten/emscripten.h>
#include <emscripten/html5.h>
#include "interface.h"
#include "interface_menus.h"
#include "sdl_dialogs.h"
#include "FileHandler.h"
#include "page.h"
#endif

// Global variables
static bool mouse_active = false;
static uint8 button_mask = 0;		// Mask of enabled buttons
static fixed_yaw_pitch mouselook_delta = {0, 0};
static _fixed snapshot_delta_scrollwheel;
static int snapshot_delta_x, snapshot_delta_y;


/*
 *  Initialize in-game mouse handling
 */

void enter_mouse(short type)
{
	if (type != _keyboard_or_game_pad) {
		MainScreenCenterMouse();
		
#ifdef __EMSCRIPTEN__
		// Browsers can't warp the cursor, so SDL's warp emulation of relative
		// mode never captures it: use pointer lock, which SDL requests here.
		SDL_SetHint(SDL_HINT_MOUSE_RELATIVE_MODE_WARP, "0");
#else
		SDL_SetHint(SDL_HINT_MOUSE_RELATIVE_MODE_WARP, input_preferences->raw_mouse_input ? "0" : "1");
#endif
		SDL_SetRelativeMouseMode(SDL_TRUE);
		mouse_active = true;
		mouselook_delta = {0, 0};
		snapshot_delta_scrollwheel = 0;
		snapshot_delta_x = snapshot_delta_y = 0;
		button_mask = 0;	// Disable all buttons (so a shot won't be fired if we enter the game with a mouse button down from clicking a GUI widget)
	}
}


/*
 *  Shutdown in-game mouse handling
 */

void exit_mouse(short type)
{
	if (type != _keyboard_or_game_pad) {
		SDL_SetRelativeMouseMode(SDL_FALSE);
		mouse_active = false;
	}
}


/*
 *  Calculate new center mouse position when screen size has changed
 */

void recenter_mouse(void)
{
	if (mouse_active) {
		MainScreenCenterMouse();
	}
}

static inline float MIX(float start, float end, float factor)
{
	return (start * (1.f - factor)) + (end * factor);
}

/*
 *  The turn that a motion of the mouse asks for
 */

static fixed_yaw_pitch mouselook_from_motion(float dx, float dy)
{
	// Mouse inversion
	if (TEST_FLAG(input_preferences->modifiers, _inputmod_invert_mouse))
		dy = -dy;
	
	// Delta sensitivities
	const float angle_per_scaled_delta = 128/66.f; // assuming _mouse_accel_none
	float sx = angle_per_scaled_delta * (input_preferences->sens_horizontal / float{FIXED_ONE});
	float sy = angle_per_scaled_delta * (input_preferences->sens_vertical / float{FIXED_ONE}) * (input_preferences->classic_vertical_aim ? 0.25f : 1.f);
	switch (input_preferences->mouse_accel_type)
	{
		case _mouse_accel_classic:
			sx *= MIX(1.f, (1/32.f) * fabs(dx * sx), input_preferences->mouse_accel_scale);
			sy *= MIX(1.f, (1/(input_preferences->classic_vertical_aim ? 8.f : 32.f)) * fabs(dy * sy), input_preferences->mouse_accel_scale);
			break;
		case _mouse_accel_none:
		default:
			break;
	}
	
	// Angular deltas
	const fixed_angle dyaw = static_cast<fixed_angle>(sx * dx * FIXED_ONE);
	const fixed_angle dpitch = static_cast<fixed_angle>(sy * dy * FIXED_ONE);

	return {dyaw, dpitch};
}

/*
 *  Take a snapshot of the current mouse state
 */

void mouse_idle(short type)
{
	if (mouse_active) {
		mouselook_delta = mouselook_from_motion(snapshot_delta_x, -snapshot_delta_y);
		snapshot_delta_x = 0;
		snapshot_delta_y = 0;
	}
}

fixed_yaw_pitch peek_mouselook_delta()
{
	if (!mouse_active)
		return {0, 0};
	const auto moved = mouselook_from_motion(snapshot_delta_x, -snapshot_delta_y);
	return {mouselook_delta.yaw + moved.yaw, mouselook_delta.pitch + moved.pitch};
}

fixed_yaw_pitch pull_mouselook_delta()
{
	auto delta = mouselook_delta;
	mouselook_delta = {0, 0};
	return delta;
}


void
mouse_buttons_become_keypresses(Uint8* ioKeyMap)
{
		uint8 buttons = SDL_GetMouseState(NULL, NULL);
		uint8 orig_buttons = buttons;
		buttons &= button_mask;				// Mask out disabled buttons

        for(int i = 0; i < NUM_SDL_REAL_MOUSE_BUTTONS; i++) {
            ioKeyMap[AO_SCANCODE_BASE_MOUSE_BUTTON + i] =
                (buttons & SDL_BUTTON(i+1)) ? SDL_PRESSED : SDL_RELEASED;
        }
		ioKeyMap[AO_SCANCODE_MOUSESCROLL_UP] = (snapshot_delta_scrollwheel > 0) ? SDL_PRESSED : SDL_RELEASED;
		ioKeyMap[AO_SCANCODE_MOUSESCROLL_DOWN] = (snapshot_delta_scrollwheel < 0) ? SDL_PRESSED : SDL_RELEASED;
		snapshot_delta_scrollwheel = 0;

        button_mask |= ~orig_buttons;		// A button must be released at least once to become enabled
}

/*
 *  Hide/show mouse pointer
 */

void hide_cursor(void)
{
	SDL_ShowCursor(0);
}

void show_cursor(void)
{
	SDL_ShowCursor(1);
}


void mouse_scroll(bool up)
{
	if (up)
		snapshot_delta_scrollwheel += 1;
	else
		snapshot_delta_scrollwheel -= 1;
}

#ifdef __EMSCRIPTEN__
/*
 *  Touch controls (web/shell.html). The page reports held buttons as a mask
 *  of the bits below and finger drags as look motion; both act like the
 *  keyboard and mouse but don't depend on key bindings or pointer lock.
 */

enum {
	_touch_forward = 1 << 0,
	_touch_backward = 1 << 1,
	_touch_sidestep_left = 1 << 2,
	_touch_sidestep_right = 1 << 3,
	_touch_run = 1 << 4,
	_touch_fire = 1 << 5,
	_touch_fire2 = 1 << 6,
	_touch_action = 1 << 7,
	_touch_next_weapon = 1 << 8,
	_touch_previous_weapon = 1 << 9,
	_touch_map = 1 << 10,
};

static uint32 touch_buttons = 0;
static bool touch_menu_requested = false;
static int main_menu_request = 0;	// iNewGame... from the page's main menu

// Not one of the engine's menu items: New Game with the level chooser, which
// on the desktop needs keys held down while choosing New Game.
static const int web_new_game_at_level = 20;
// Nor these: continue the game the page kept, and load one from its list.
static const int web_continue_game = 21;
static const int web_load_saved_game = 22;
static std::string web_saved_game;

extern void handle_load_web_game(FileSpecifier& file);	// Misc/interface.cpp

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_touch_buttons(uint32 buttons)
{
	touch_buttons = buttons;
}

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_touch_look(int delta_x, int delta_y)
{
	if (!mouse_active)
		return;
	snapshot_delta_x += delta_x;
	snapshot_delta_y += delta_y;
}

// Pauses, which opens the page's menu, as Escape does, from the main
// loop: a dialog can't start inside a browser event handler.
extern "C" EMSCRIPTEN_KEEPALIVE void marathon_touch_menu()
{
	touch_menu_requested = true;
}

// Runs a main menu item (iNewGame, iLoadGame...) chosen on the page's main
// menu, from the main loop like marathon_touch_menu.
extern "C" EMSCRIPTEN_KEEPALIVE void marathon_menu_command(int item)
{
	main_menu_request = item;
}

extern "C" EMSCRIPTEN_KEEPALIVE void marathon_load_saved_game(int index)
{
	web_saved_game = web_saved_game_path(index);
	main_menu_request = web_load_saved_game;
}

// Tells the page which main menu items work: a mask of 1 << item while the
// main menu shows, 0 otherwise. Runs the item the page asked for.
static void update_web_main_menu()
{
	static int shown_items = -1;
	int items = 0;
	if (get_game_state() == _display_main_menu)
	{
		for (int item = iNewGame; item <= iAbout; ++item)
			if (item != iCenterButton && item != iPlaySingletonLevel && enabled_item(item))
				items |= 1 << item;
		// A browser can't host or join network games.
		items &= ~(1 << iGatherGame | 1 << iJoinGame);
		items |= 1 << web_new_game_at_level | 1 << web_continue_game | 1 << web_load_saved_game;
	}
	const int request = main_menu_request;
	main_menu_request = 0;
	const bool run = items && request > 0 && request < 31 && (items & (1 << request));
	// Hide the page's menu while the item runs: dialogs draw on the game.
	if (run)
		items = 0;
	if (items != shown_items)
	{
		shown_items = items;
		EM_ASM({ if (window.marathonMainMenu) window.marathonMainMenu($0); }, items);
	}
	if (run)
	{
		if (request == web_new_game_at_level)
			do_menu_item_command(mInterface, iNewGame, true);
		else if (request == web_continue_game || request == web_load_saved_game)
		{
			FileSpecifier file(request == web_continue_game ? "/resume/game.sgaA" : web_saved_game);
			handle_load_web_game(file);
		}
		else
			do_menu_item_command(mInterface, request, false);
		shown_items = -1;
	}
}

uint32 mouse_web_touch_flags()
{
	static const struct { uint32 button, flag; } map[] = {
		{_touch_forward, _moving_forward},
		{_touch_backward, _moving_backward},
		{_touch_sidestep_left, _sidestepping_left},
		{_touch_sidestep_right, _sidestepping_right},
		{_touch_run, _run_dont_walk},
		{_touch_fire, _left_trigger_state},
		{_touch_fire2, _right_trigger_state},
		{_touch_action, _action_trigger_state},
		{_touch_next_weapon, _cycle_weapons_forward},
		{_touch_previous_weapon, _cycle_weapons_backward},
		{_touch_map, _toggle_map},
	};
	uint32 flags = 0;
	for (const auto& m : map)
		if (touch_buttons & m.button)
			flags |= m.flag;
	return flags;
}

static bool pointer_locked()
{
	EmscriptenPointerlockChangeEvent status;
	return emscripten_get_pointerlock_status(&status) == EMSCRIPTEN_RESULT_SUCCESS && status.isActive;
}

/*
 *  Browser pointer lock. Without it, motion is the cursor's position on the
 *  canvas, so the view would follow the cursor and stop at the canvas edge
 *  instead of turning the player. The browser releases the lock on Escape
 *  (the page never sees that key), so losing it pauses the game and the page
 *  shows the controls; clicking the game resumes it and locks again.
 */

void mouse_web_idle()
{
	static bool was_locked = false;
	static int shown = -1;

	update_web_main_menu();
	web_page_idle();

	// Not mouse_active: pausing turns mouse control off until the game resumes.
	const bool in_game = input_preferences->input_device == _mouse_yaw_pitch && get_game_state() == _game_in_progress;
	const bool locked = in_game && pointer_locked();

	if (in_game && locked != was_locked)
	{
		if (locked)
		{
			if (!get_keyboard_controller_status() && !ingame_dialog_active())
				resume_game();
		}
		else if (get_keyboard_controller_status())
		{
			pause_game();
		}
	}
	was_locked = locked;

	// Touch controls show only while the player is in control; menus, dialogs
	// and pauses take taps on the game itself.
	const bool playing = get_game_state() == _game_in_progress && get_keyboard_controller_status() && !ingame_dialog_active();
	static int shown_playing = -1;
	if (playing != shown_playing)
	{
		shown_playing = playing;
		EM_ASM({ if (window.marathonPlaying) window.marathonPlaying(!!$0); }, playing);
	}
	if (!playing)
		touch_buttons = 0;
	if (touch_menu_requested)
	{
		touch_menu_requested = false;
		if (playing)
			do_menu_item_command(mGame, iGameMenu, false);
	}

	// 0: nothing, 1: "click to aim" hint, 2: paused, with the page's menu
	int show = 0;
	if (get_game_state() == _game_in_progress && !get_keyboard_controller_status() && !ingame_dialog_active())
		show = 2;
	else if (in_game && !locked && !ingame_dialog_active())
		show = 1;
	if (show != shown)
	{
		shown = show;
		EM_ASM({ if (window.marathonMouseState) window.marathonMouseState($0); }, show);
	}
}
#endif

void mouse_moved(int delta_x, int delta_y)
{
#ifdef __EMSCRIPTEN__
	if (!pointer_locked())
		return;
#endif
	snapshot_delta_x += delta_x;
	snapshot_delta_y += delta_y;
}
