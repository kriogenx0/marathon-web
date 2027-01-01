<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:0c1f04c5315c. Edit rules/game-collision.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# 3D collision

Applies to every 3D game, realistic or stylized.

## No clipping

- Characters, objects and the camera never pass partly into walls, floors, ceilings, terrain or each other.
- Collision shapes match the visible geometry closely enough that nothing visibly sinks in or floats above a surface. Feet rest on the ground, held items stay in hands, and objects resting on a table sit on its top.
- Animations, equipment and clothing don't poke through a character's own body or through what it touches. Long items (weapons, capes, hair) collide with or are shaped to avoid the body and nearby walls.
- The camera never shows the inside of a wall or a character. It pulls in, slides along the obstacle or fades what's in the way instead.
- Fast-moving objects use continuous collision detection so they can't tunnel through thin walls between frames.

## No invisible barriers

- Anything that blocks movement looks like it would: a wall, fence, cliff, railing, deep water, dense foliage or a closed door.
- A region the player can see but can't enter is bounded by something visible and believable, not an invisible wall in open space.
- Collision covers what's visible and nothing more. A small rock, a low step or a gap that looks passable is passable; a doorway that looks open is open.
- Level edges are hidden by the world itself (terrain, buildings, water), never by an unexplained stop.

## No traveling through objects

- Characters, projectiles, vehicles and physics objects never pass through solid objects, including thin ones such as doors, fences and floors.
- Passing through is allowed only when the design intends it, such as a ghost, a portal or a scripted transition, and then it is shown clearly as intended.
- Spawning, teleporting and respawning never place anything inside another object. If a spot is blocked, move to the nearest clear spot.
- Physics objects that end up overlapping are pushed apart smoothly, never launched or left stuck.
- Tests cover collision at the edges where it usually fails: corners, slopes, stairs, moving platforms, high speeds and low frame rates.
