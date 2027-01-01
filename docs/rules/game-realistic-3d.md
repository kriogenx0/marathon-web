<!-- agent-rules:synced from game-rules@1.8.1 via agent-rules@6.0.0 (9f3f0d7) sha256:9d7c3de9c109. Edit rules/game-realistic-3d.md in github.com/kriogenx0/game-rules, then update agent-rules and run `make rules`; local edits here are not kept. -->
# Realistic 3D

Applies to every 3D game, whether it aims for photorealism or a stylized look. Only 2D games skip it.

The goal is to turn a visibly computer-generated 3D environment into a photorealistic, physically believable representation of reality.

The guide `realistic-3d.md` (Realistic 3D in detail) is required for every 3D game too. It spells this rule out as checks: textures on nearly every surface, what each material must show, real-world sizes, lighting and shadows, and the scene audit and screenshot review to pass before shipping. Read it before any visual work. This rule wins where the two disagree.

## Lighting and illumination

- Replace flat, evenly distributed illumination with physically accurate, environment-driven lighting. Most of the illumination comes from actual, physically plausible light sources, such as windows, lamps, ceiling fixtures or sunlight.
- Use motivated lighting with realistic direction, intensity, color temperature, diffusion and falloff.
- Simulate global illumination, indirect light bouncing, ambient occlusion and contact shadows. Let naturally unlit areas stay darker.
- Avoid arbitrary light sources and excessive ambient illumination.

## Geometry and shapes

- Eliminate visibly polygonal, blocky, overly square or geometrically simplistic forms. Increase geometric resolution where necessary and add smooth curvature, refined silhouettes, rounded transitions and subtle edge beveling.
- Avoid perfectly sharp 90-degree edges unless physically appropriate. Add realistic edge radii, minor geometric irregularities, organic asymmetry and subtle surface deformation.
- Even manufactured objects show realistic construction details, seams, joints and material thickness.
- Humans are anatomically correct and proportionate.
- Preserve the intended proportions and structural integrity of objects while eliminating the artificial look of primitive 3D geometry.

## Textures and materials

- Replace flat colors and uniform materials with detailed, physically based textures, with nuanced variation in color, roughness, reflectivity and surface depth.
- Use high-resolution, multiscale textures with fine grain, microgeometry, normal mapping and displacement mapping where appropriate. Materials respond differently to light according to their physical properties.
- Add material-specific characteristics such as wood grain, fabric fibers, skin pores, paint irregularities, metal imperfections and subtle surface abrasions.
- Avoid visibly repetitive texture patterns, stretched textures and unnaturally smooth surfaces.

## Texture scale, repetition and surface variation

- Textured surfaces never show easily recognizable repeating patterns, visible texture tiling, identical markings or predictable procedural noise.
- Keep texture scale physically accurate relative to each object's dimensions. Wood grain, stone formations, fabric fibers, concrete pores and other material characteristics appear at their natural real-world size. Avoid oversized, undersized, stretched or disproportionately scaled textures.
- Add surface variation across multiple spatial scales:
  - Macro-scale: broad, subtle variations in coloration, weathering and material composition.
  - Medium-scale: irregular grain, markings, imperfections and surface characteristics.
  - Micro-scale: fine pores, fibers, scratches and microscopic roughness.
- Use stochastic texture sampling, randomized UV offsets, texture blending and non-repeating material variations to eliminate recognizable patterns and visible texture boundaries.
- Large, flat surfaces never look visually uniform or artificially featureless. Add subtle variations in roughness, reflectivity, coloration and surface normals without compromising their intended material characteristics.
- Natural lighting, indirect illumination, shadow gradients, reflections and environmental occlusion further break up visual uniformity. Lighting interacts with the texture rather than simply lighting it evenly.
- Don't bake artificial shadows or highlights into base-color textures. Surface shading responds dynamically to actual environmental light sources.
- The viewer should perceive a continuous, naturally varied physical material rather than a repeating image applied to a geometric surface. All variations stay subtle, physically plausible and free of obvious procedural patterns.

## Nuance and imperfections

- Add subtle, naturally occurring imperfections throughout the scene where they fit the context: minor discoloration, unevenness, creases, wrinkles, scratches, edge wear, fingerprints, dust and other signs of physical existence.
- Avoid excessive symmetry, perfectly aligned objects, identical repeated elements, uniform surface finishes and mathematically perfect shapes. Add small, believable variations in position, orientation, scale and material appearance.
- Keep imperfections subtle and contextually appropriate rather than making everything look dirty, damaged or aged.

## Environment and spatial depth

- Eliminate any visible empty space, exposed 3D viewport, artificial void or unfinished background geometry. The environment extends naturally beyond the camera's field of view, with no visible scene boundaries.
- Create a continuous, spatially believable environment with realistic perspective, depth, occlusion and atmospheric separation.
- All objects share consistent environmental lighting, reflections and shadows.

## Final visual quality

- Avoid the look of a video game, low poly model, architectural mockup, plastic figurine or artificially rendered scene.
- Prioritize subtlety, physical accuracy, organic variation, material richness and photographic realism. Every surface and object has the visual complexity and nuanced imperfections found in the physical world.
- The final result should be visually indistinguishable from a photograph captured in a real, physically existing environment.
