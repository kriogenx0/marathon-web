---
priority: p3
components: [Source_Files/RenderMain/ModelMotion.cpp, web/test/enemies.mjs]
---

# Find the rare jump of a falling enemy

## Objective

Find out whether a falling 3D creature can be drawn far from its place for a
moment, or whether only the test measures it wrongly.

On 2027-01-02 `web/test/enemies.mjs` failed once against the live 1.7.0 with
"it falls, and lies still, without a jump (at most 65.48)", on a busy machine.
The next 3 runs against the live site and 16 against the 1.8.0 build passed,
four at a time. 65 world units is about the whole range of a model's corners
(16-bit numbers), so a pose's hidden part or a pose that isn't ready is likely.

## Requirements

- Log what moved (which corners, from where to where) when a move is over 0.25.
- Fix the cause in the engine if a player could see it, otherwise in the test.

## Acceptance criteria

- The cause is known and written down.
- `enemies.mjs` passes 30 times in a row, four at a time.
