<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:b15bafb6fdc9. Edit rules/games.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Games

Rules for AI coding agents (and people) building games and the tools made alongside them. Read this file first: it says which of the other game rules apply.

## Which rules apply

| Rule | 2D game | 2D game with a realistic look | 3D game |
|---|---|---|---|
| [Play and feel](game-play.md): input, feedback, frame rate, saves, pause menu, accessibility | Yes | Yes | Yes |
| [Screen and touch](game-screen.md): full screen, safe areas, game UI, controls that don't overlap, no browser gestures | Yes | Yes | Yes |
| [Safe spawning](game-spawning.md): nothing can hurt the player where they spawn | Yes | Yes | Yes |
| [3D collision](game-collision.md): no clipping, invisible barriers or passing through objects | No | No | Yes |
| [Realistic 3D](game-realistic-3d.md): lighting, geometry, materials, textures, environment | No | No | Yes |
| [Realistic behavior](game-realistic-behavior.md): physics, animation, camera, audio, characters, world | No | Yes | Yes |

The game's own docs say whether it is 2D or 3D and its art style (see [Art style](#art-style)). If either isn't recorded there, ask before visual work; every game must have an answer.

## Guides

The game-rules repo also has longer guides, which a game can copy next to these rules. Two add detail to a rule above and are requirements where they apply: `realistic-3d.md` for 3D games and `mobile-controls.md` for touch controls in a browser. The rest are ideas and how-tos: game design, settings, building components, city zones and getting assets.

## Art style

- **Every game must have an art style the person chose, recorded in the game's own docs.** If none is recorded, ask the person before any visual work. This holds for new games, for existing games, and for games that copied these rules earlier; check at the start of each piece of work.
- Ask one question, with realism first as the suggested answer, since most games aim for it (if the game already has a clear look, suggest that instead):
  - **Realistic** (suggested): looks like the real world.
  - **Stylized**: painterly, toon-shaded or exaggerated shapes, still textured and lit.
  - **Pixel art, hand-drawn or another 2D style**: 2D games only.
  - Something else, in their own words.
- Write the answer in the game's own docs, not in these files: 2D or 3D, the art style, and any reference games or images they name.
- Never assume a style, not even realism, and never infer one from the existing assets, the genre or the engine. Until the person answers, do only work that doesn't depend on the look, such as logic, input, saves and tests, and ask again when visual work is next.
- Once chosen, the art style is strictly followed. Every model, texture, light, effect, animation, sound, font and piece of UI fits it, including placeholders that ship and assets found or bought elsewhere.
  - Don't mix styles or drift toward another one because an asset is easier to find or make. If nothing fits, adapt or make the asset, or ask; never ship one that breaks the style.
  - Check each visual change against the recorded style and its reference images, next to what is already in the game, and fix what doesn't match before calling the work done.
  - Only the person changes the style. When they do, update the game's docs and bring existing assets over to it.
- Every 3D game strictly follows [Realistic 3D](game-realistic-3d.md), whether it aims for photorealism or a stylized look. No 3D game is low poly.
- Every part of the game holds to one consistent look: models, textures, lighting, UI, effects, animation and sound all belong to the same world.
