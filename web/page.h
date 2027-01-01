/*
 *  Browser build: what the engine and the page (web/shell.html) tell each
 *  other beyond input, which is in Input/mouse_sdl.cpp. See page.cpp.
 */

#ifndef WEB_PAGE_H
#define WEB_PAGE_H

#include "cstypes.h"
#include <string>

// Runs what the page asked for. Called from the main loop, where dialogs may
// open and the screen may change, unlike in a browser event handler.
void web_page_idle();

// What the player uses now, so that hints name the right buttons.
enum {
	_web_device_keys,
	_web_device_touch,
	_web_device_xbox,
	_web_device_playstation,
	_web_device_nintendo
};
int web_input_device();

// What the page asked of the terminal being read since the last call.
enum {
	_web_terminal_next = 1 << 0,
	_web_terminal_back = 1 << 1,
	_web_terminal_leave = 1 << 2
};
uint32 web_terminal_requests();

// The level picked on the page, once; NONE if it wasn't picked there.
short web_take_chosen_level();

// A saved game in the list the page last read.
std::string web_saved_game_path(int index);

// Screen flashes are toned down when the player asks for it.
bool web_reduce_flashing();

// Shows a caption for something said out loud.
void web_caption(const char* text);

// The terminal text group on screen, and which part of it (byte offsets in
// the group) the page shows; more_text if the next group is more to read.
void web_terminal_page(const char* group, int length, int page_start, int page_end, bool more_text);

#endif
