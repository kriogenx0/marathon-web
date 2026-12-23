<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:58452912ac38. Edit rules/game-realistic-behavior.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Realistic behavior

Applies to every 3D game and to 2D games that aim for a realistic look, alongside [Realistic 3D](game-realistic-3d.md). Realistic visuals with floaty physics, robotic movement or flat sound still look fake, so how things move, sound and behave must match how they look.

## Physics

- Objects have plausible mass, weight and inertia. Heavy things are slow to start and stop; light things are easily moved and settle quickly.
- Gravity, friction, bounce and drag match the material: wood thuds, metal rings and rebounds, cloth folds and drapes, liquids splash and pool.
- Momentum carries through: vehicles skid, lean and roll with weight transfer; characters can't stop or turn instantly at speed.
- Objects come to rest naturally. No jittering, endless sliding, sinking or objects balanced in impossible positions.
- Destruction and deformation follow the material: glass shatters, wood splinters, metal dents and bends, fabric tears.
- Cloth, hair, foliage and water react to movement, wind and contact.

## Animation and movement

- Characters move with real weight: anticipation before an action, follow-through after it, and natural acceleration and deceleration.
- Feet plant on the ground without sliding, and adapt to slopes, stairs and uneven terrain. Hands reach and grip what they hold.
- Transitions between animations blend smoothly, never snapping from one pose to another.
- Movement speed matches the animation: stride length and footfalls line up with ground speed.
- Avoid perfectly repeated cycles. Idle motion includes breathing, weight shifts and small variations, and repeated actions vary slightly each time.
- Faces show emotion with believable eye movement, blinking and lip sync matched to speech.
- Turning, starting and stopping follow the body's limits rather than rotating on the spot.

## Camera

- The camera behaves like a real camera or a real person's view: plausible lens focal length, depth of field, exposure that adapts to bright and dark areas, and motion blur at natural shutter speeds.
- Camera movement has weight and smoothing. It never snaps, jitters or clips into geometry.
- Lens effects (flare, chromatic aberration, grain, vignetting) stay subtle and physically motivated, and can be turned down in settings.

## Audio

- Every visible event that would make a sound makes one: footsteps on each surface type, impacts by material, cloth movement, and machinery.
- Sound is positioned in 3D space, falls off with distance, and is muffled or reflected by walls, rooms and obstacles. Indoor spaces have reverb that fits their size and materials.
- Ambient sound fills the world: wind, distant traffic, birds, room tone. Silence is used only on purpose.
- Repeated sounds use several variations with slight pitch and volume changes so they never sound identical.
- Sound and picture stay in sync.

## Characters and behavior

- Characters act with believable motivation: they react to what they see and hear, remember recent events and pursue goals instead of standing in place.
- They navigate naturally: avoid each other and obstacles, take sensible paths, open doors, and never walk into walls or get stuck.
- Crowds vary in appearance, clothing, height, build, speed and behavior. No identical twins standing side by side.
- Characters react to the player and the world: they look toward sounds, flinch at danger, shelter from rain and respond to changes in lighting or weather.
- Enemies and opponents make human-like mistakes and use cover, flanking and retreat rather than perfect aim or charging blindly.

## World

- Time of day and weather, where the game has them, change lighting, shadows, surfaces (wet, snowy, dusty), sound and character behavior together.
- The world shows that people live in it: wear on frequently used paths, objects placed by use rather than in neat rows, and signs of recent activity.
- Scale is real-world accurate: doorways, stairs, furniture, vehicles and people share consistent proportions.
- Physical changes persist: broken objects stay broken, footprints and tire tracks fade gradually, and moved objects stay where they were left, within the game's performance budget.
