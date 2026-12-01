# Skill: character art from a real animated reference

**Experimental; not a Foundry feature.** Study, reproduce, render, inspect, revise. Never substitute primitives for a finished anatomical surface.

## Required learning sequence
Read [Lesson 01](LESSON_01.md), study its real topology and comparison images, and apply the [Foundry transfer notes](FOUNDRY_TRANSFER.md). Add independent examples to [EXAMPLES.md](EXAMPLES.md) after evidence and review. Walking Girl is the quality floor, not the final style. No Blender dependency is required for native implementations; no Foundry production changes until validation.

## Tutorial sources
- Blender Studio, Julien Kaspar, Stylized Character Workflow: https://studio.blender.org/training/stylized-character-workflow/ (course outline includes facial retopology, edge flow and articulation; full lessons not retrieved).
- Kevin Grawlich, Blender For Comics! 3D Line Art & Shadows: https://www.grawlich.art/blog/blender-for-comics-3d-line-art-shadows (read the accessible tutorial). Adapt its constant ramp and line-art principle to Three.js using a nearest-filter gradient and an inverted hull rather than Blender's EEVEE nodes/Grease Pencil. This is a runtime approximation, not an identical Blender render.
- Blender manual Shader To RGB: https://docs.blender.org/manual/en/3.1/render/shader_nodes/converter/shader_to_rgb.html (search excerpt only).

## Reference study (measured from the GLB)
See ../walking_girl/PROFILE.md and source texture. Triangle counts by approximate centroid region (not mesh segmentation): head/neck 1114, arms/hands 867, torso 641, legs 518, hips/upper thighs 325, feet/boots 311. No degenerate triangles at area threshold 1e-10 m². Median edge length 28.17 mm; 10th/90th percentiles 9.28/58.31 mm. Vertex skin influences: 1019 single-bone, 1059 two, 258 three, 82 four; max weight sum error 4.47e-8. Study joint rings, face loops, UV seams, and weight gradients before designing new topology. Small triangles support detailed features; longer ones follow broad contours.
Actual painted texture samples (RGB means): forehead 215/181/173; cheek 189/142/126; ear 172/114/106; jaw shadow 146/88/80; neck 194/152/136; upper arm 204/163/150; arm edge 155/108/91; lower torso 170/127/112; upper chest 211/175/161; lips 119/54/62. These are atlas pixel samples, not intrinsic measured skin reflectance.
Motion data: Idle 4 s, Walk 1.232 s, Mocap_walk .967 s, Mocap_run .7 s; walk calf excursions about 38 degrees from first frame and foot excursion up to 39.5 degrees; not proof of natural gait. Validate actual video, foot contact and deformation.

## Workflow
1. Keep licensed reference immutable, preserve attribution and note changes.
2. Choose design intent and reference from multiple views. Model anatomy in coherent volumes; use edge loops around articulations and face. Preserve existing topology for template derivatives; design original geometry for new independent characters.
3. Use local continuous deformations of existing vertices (eye and lip regions must include associated geometry), not replacement primitive parts. Keep UVs and skin weights; transform authored normals with inverse-transpose Jacobian. Audit triangle orientation/area, seam continuity, self-intersections and animated poses.
4. For complexion, hand-author semantic UV masks for skin vs hair, eyes, lips, garments, nails. Transform baseline color and the residual hue/lightness variation in a perceptual color space; preserve freckles, blush, warm/cool shadows, shading and alpha. Avoid clipping and inspect every seam. No uniform fill or generic skin-color classifier alone. Do not claim recoloring complete before masks and renders pass.
5. For comics, separate shape stylization from lighting: use a few discrete lighting bands and selective dark contours. Retain texture detail; evaluate whether the style calls for new hand-painted colors, not only a shader. Do not outline every internal triangle. Preserve rig/animations.
6. Compare front, side, three-quarter, facial close-up and idle/walk/run. Visual approval required. Design garments separately later, no gray mannequin requirement.
7. Only integrate into Foundry after repeatable generation, browser/mobile/Windows testing, user visual approval and regression checks.

## First experiment
Static asset: static/avatar_art_lab/WalkingGirl_FaceStudy.glb, derivative of original, same topology, rig, UV and atlas. Existing eye geometry and nearby skin scaled subtly with smooth falloff (4.5% horizontal, 8.5% vertical maximum coefficient); lips 3.5% horizontal, 7% vertical and up to .65 mm projection. 226 vertices changed; max displacement .86 mm. Zero flipped triangles; minimum original/deformed triangle-normal dot .996810; triangle area ratios .915732–1.130014. Texture, weights, joints, indices, and animation bytes left unchanged. These geometry checks were run in the tool session; static still comparison subsequently preferred by user (modified face only); browser and motion acceptance remain pending.
Open /static/avatar_art_lab/index.html on a PubCast host for original vs comic shading, rotate, facial close-up and animation selection. The comic appearance is a renderer material, not embedded in the GLB. The avatar is still a derivative of Walking Girl, not an independently sculpted new person. No skin recolor, separate clothing or new body topology implemented.
