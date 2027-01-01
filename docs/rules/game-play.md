<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:6b379c032cb2. Edit rules/game-play.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Play and feel

Applies to every game.

- Input feels immediate. The game responds to an input on the next frame it can, and input-to-screen latency stays under 100ms. Never drop or queue inputs so the player acts late.
- Every action gives feedback the player can see or hear: a hit, a pickup, damage, a blocked move, a failed action.
- Controls can be remapped, and the game supports keyboard and mouse, game controllers and touch where its platforms have them. On-screen prompts match the device the player is using.
- The frame rate stays steady at the target (at least 60 fps on the target hardware, or 30 fps for a deliberately cinematic game) with no stutters during play. Loading, streaming and shader compilation happen out of the player's way.
- Simulation runs on a fixed timestep, so speed, physics and difficulty don't change with frame rate.
- Progress is never lost: the game saves automatically at sensible points, saves are written so a crash or power loss mid-save can't corrupt them, and quitting keeps the player's place.
- Every game has a pause menu, opened with Escape on a keyboard, the Start or Menu button on a controller, and an on-screen pause button on touch screens.
  - In a single-player game, pausing stops the game: everything that moves or can hurt the player stops until they resume.
  - In a multiplayer game, the pause menu opens but the game keeps running for everyone, including the player who opened it. Make that clear in the menu.
  - The pause menu always lets the player quit the game, in single-player and multiplayer. Quitting saves first; if anything would still be lost, or leaving a match has a penalty, the menu says so and asks to confirm.
  - In a multiplayer game, quitting leaves the match and everyone else keeps playing. If the player is the host and leaving ends the match, the menu says so first.
  - Where a game can't close itself, such as in a browser or on a phone, quitting goes to the title screen.
  - The pause menu has a Controls button, unless the controls are too simple to need explaining. It opens the full list, where the player can also remap them; the pause menu itself doesn't spell them out.
  - The controls shown are the ones for the device the player is using: touch gestures and on-screen buttons on a phone or tablet, keys and mouse on a computer, and that controller's own button names and icons on a gamepad. If the player switches device, the list and any on-screen prompts switch too.
- Settings for graphics, audio, controls, subtitles and accessibility are reachable from the pause menu.
- Accessibility: subtitles with speaker names, adjustable text size, colorblind-safe cues (never color alone), options to reduce camera shake, flashing and motion blur, and difficulty or assist options where the game has challenge.
- The player always knows what to do next and why they failed. Teach mechanics by play rather than walls of text.
