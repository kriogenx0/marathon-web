<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:5ec889244fed. Edit rules/game-spawning.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Safe spawning

Applies to every game, 2D or 3D.

- When the player spawns, respawns, loads a save or arrives through a teleport or level transition, no enemy or hazard that can hurt them is within range: not within its attack, weapon or detection range, and not able to reach them before they can see it and react.
- That covers ranged attackers with a line of sight, enemies that can close the gap in a few seconds, and environmental hazards such as fire, falls, traps and damaging terrain.
- Pick or move the spawn point so it is safe. If no safe spot exists, hold enemies back, keep them unaware, or give the player a short period of protection that is shown clearly and ends once they act.
- Enemies never spawn within range of the player either, and never in plain view.
- Tests check spawn and respawn points against enemy and hazard ranges, including after enemies have moved during play.
