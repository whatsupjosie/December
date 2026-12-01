# Lesson 01 — Construct a human surface, don't assemble a human

**Purpose:** make convincing, expressive, animated characters at or above the Walking Girl construction-quality floor. Her proportions, outfit and rendering style are examples, not PubCast's prescribed aesthetic. The desired artistic direction remains open to user-led review.

## 1. Think in connected surfaces

A nose is not a cone glued to a sphere. Start from the forehead, orbital region, bridge, tip, nostril wings, cheek and upper lip as related volumes. The bridge changes direction repeatedly as it transitions between those volumes. Place successive edges along changes of slope; each patch contributes a small change of direction. A single flat triangle cannot follow a compound curve. The transition matters as much as the protrusion.

![Actual Walking Girl facial topology](walking_girl_face_topology.svg)

This figure uses the actual rest-pose mesh. Orange marks 118 triangles whose centroids fall inside a coordinate neighborhood near the nose and adjacent face (x within 22 mm of 0.011 m; y between 1.563 and 1.610 m; z above 0.112 m). This includes nearby anatomy and potentially occluded triangles, **not** a nose-only count or a required budget. Painter-order orthographic projection is an educational approximation, not a production render.

Exercise: trace the bridge in profile; find the corresponding vertices from the front. Follow the tip outward and the wings back toward the cheeks. On a copy of a licensed mesh, move a few vertices with smooth falloff. Inspect the outline and adjoining planes from all three views. If a kink appears, improve the transition instead of attaching a primitive.

## 2. Spend geometry where the artwork demands it

Small patches serve changing contours, detailed features and deformations. Broad, gently curving surfaces can use larger patches. Plan edge flow around eyes, lips, shoulders, elbows, knees and hips; preserve useful loops for animation. Authoring in quads can help edge-flow design even if the export is triangulated. Do not infer original quad topology from the GLB index buffer alone.

The example's density is not a quota. Choose geometry according to silhouette, curvature, shot size, articulation and actual runtime cost. Smooth normals interpolate lighting, not silhouette geometry. A texture cannot repair an incorrect profile.

## 3. Shape and paint work together

![Original and modified Walking Girl stills](../../../static/avatar_art_lab/face_study_comparison.png)

Left is original; right is the eye and lip variation. On 2026-11-30 the user preferred the modified face in this static comparison. That is evidence for the technique, not approval of the overall style or proof of motion.

Study how neighboring facial planes receive light and how painted color supports the form. The actual atlas includes forehead highlights (RGB sample 215/181/173), cheeks (189/142/126), deeper jaw shades (146/88/80) and distinct lip coloration. These are examples of baked artwork, not universal complexion targets. Preserve local value differences, chroma, hue variation and fine detail when recoloring; separate skin from eyes, hair, garments and lips with authored UV masks. Avoid flat paint fills.

## 4. Angles, normals and shading

A surface normal describes the orientation at a point. Direct diffuse illumination depends on the angle between the normal and the direction toward the light; a simple teaching model is max(0, dot(N,L)). A small change in geometry or normal direction changes the apparent planes. Smooth vertex normals interpolate across triangles, which softens shading; they cannot change the actual outline. Preserve deliberate sharp edges, UV seam continuity and authored normals. After a deformation transform normals consistently with the local inverse-transpose Jacobian, then normalize; do not blindly average every seam.

Exercise: render the same head with normal shading, an untextured diagnostic material (diagnostic only, never a default avatar), wireframe and directional light from several angles. Inspect the forehead-to-bridge transition, nostril-to-cheek transition, lips and eyelids. If the problem moves with lighting, examine normals/materials. If the outline is wrong from a given view, examine shape/topology. If color creates the defect independent of lighting, inspect the atlas and UVs. Avoid baking a second layer of harsh shadows over already painted shading.

## 5. Shape for motion

An attractive rest pose is insufficient. Keep connected skin geometry and weights through bending regions; verify joint centers, foot contact and skinning during idle, walk, run, gestures and speech when supported. Track volume loss, pinching, clipping and seam separation from multiple angles. Moving the eyeballs without adjusting eyelids, or adjusting a lip without its nearby surface, risks gaps.

## 6. Style is separate from construction

Comic rendering can simplify light into discrete bands and use intentional contour lines. It does not excuse bad geometry. Other styles may use smooth painterly gradients, shape exaggeration or distinct texture treatments. Select a style by visual reference and user approval, not by a single global shader.

## 7. Practice and progression

A. Study the reference in three views and identify how transitions are built.
B. Modify one feature with continuous falloff while retaining the topology, atlas and rig.
C. Test geometry and render matching close-ups; record the visual outcome.
D. Repeat with a new face, complexion, body type or art style; use independent art references and maintain attribution.
E. Build a reusable generator only after the method is demonstrably repeatable. Verify motion and runtime, then seek user approval.

**Quality rule:** Walking Girl establishes a minimum construction-quality benchmark, not a compulsory body shape or artistic style. Keep a fully textured character throughout. No gray-slug base requirement. Clothing is a separate later workstream.

## Sources and transferability

Blender Studio's [Stylized Character Workflow](https://studio.blender.org/training/stylized-character-workflow/) and [retopology chapter](https://studio.blender.org/training/stylized-character-workflow/chapter/5d384edea5b8f5c2c32c8507/) establish the importance of facial planning and articulation. Full subscriber lessons have not been reviewed; do not claim completion. [Blender for Comics](https://grawlich.art/blog/blender-for-comics-3d-line-art-shadows) demonstrates banded lighting and generated line art for comic backgrounds; transfer the visual principles, not Blender-specific nodes or workflows. [Three.js MeshToonMaterial](https://threejs.org/docs/#api/en/materials/MeshToonMaterial) supports gradient-based toon shading directly. See FOUNDRY_TRANSFER.md for implementation implications.

Source model: Walking-girl by 7minutes, CC BY 4.0, https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c . PubCast re-rigged the model; topology projection and edited-face derivative are study materials. Preserve credits and note modifications.
