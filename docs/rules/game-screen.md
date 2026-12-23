<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:1c8d5f53f751. Edit rules/game-screen.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Screen and touch

Applies to every game. The browser rules apply to games that run in a web browser, including web views inside apps.

## Full screen and safe areas

- The game runs full screen, using the whole display or window, with no page scrolling, margins or browser chrome where the platform allows hiding it.
- Nothing the player needs sits under a device's notch, camera cutout, rounded corners, status bar or home indicator. Keep controls, text and HUD inside the safe area (in a browser, `env(safe-area-inset-*)` with `viewport-fit=cover`), while the game's world still fills the screen behind them.
- Expect the visible area to differ from the screen size: some devices and browsers leave space at the top or bottom, or change it as toolbars show and hide. Lay out from the size actually visible, and update on resize, rotation and toolbar changes.

## Game UI

- Menus, HUD, settings, inventory and every other piece of game UI follow the UI rules in [agent-rules](https://github.com/kriogenx0/agent-rules): its design principles (`design-principles.md`) for every game, and its frontend rules (`frontend.md`) for UI built with web technology.
- Where they differ from these game rules, the game rules win. For example, text in a game can't be selected, though agent-rules keeps content text selectable.
- The game's art style decides how the UI looks (see Art style in [Games](games.md)); agent-rules decides how it behaves and how clear it is.
- Messages to the player use as few words as possible: "Game saved", not "Your game has been saved successfully". Keep the words the player needs to act, such as what went wrong and what to do next. Story and dialogue are not messages.
- Every button reacts the moment it is pressed. If the result takes longer than about 300 ms (loading, saving, joining a match, buying), show a loader on or next to the button until it is done, and ignore repeat presses meanwhile.
- The game never looks frozen. Loaders keep moving while work runs, long loads show real progress where it is known, and a wait that gets stuck times out with a short message and a way to retry or go back.

## Controls

- On-screen controls never overlap each other, the HUD or the safe-area edges, at any screen size, aspect ratio or orientation the game supports.
- Each touch control is large enough to hit reliably (at least 44 by 44 points) with space between neighbors, so a thumb on one doesn't press another.
- Touch controls prefer icons to words, such as a crosshair for fire or two bars for pause. Use a short word when no familiar icon exists or when a wrong tap costs something ("Quit", "Delete save"). Icons share one style, are never emoji, and have a name for screen readers.

## No browser gestures

In a game, the browser's own gestures and selection only get in the way, so all of them are turned off:

- No text or image selection, and no selection highlight or callout on long press (`user-select: none`, `-webkit-touch-callout: none`, and no image dragging).
- No zooming: not by pinch, double tap, Ctrl or Cmd with + or −, or Ctrl or Cmd with the mouse wheel.
- No double-tap zoom or delay (`touch-action: none` on the game area).
- No scrolling, rubber-band bounce, pull to refresh or swipe navigation (`overscroll-behavior: none`, and no page that can scroll).
- No context menu on right click or long press in the game area, unless the game uses it.
- Keys the game uses (arrows, Space, Tab, Backspace) don't also scroll the page or move browser focus.
- Text the player types into, such as a name or chat field, still works normally.
