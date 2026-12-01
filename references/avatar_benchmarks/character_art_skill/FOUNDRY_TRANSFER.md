# Avatar Foundry transfer notes — implementation requirements

Status: design/skill handoff only. Do not activate these changes in the production Foundry until the experimental generator and review tests pass. No Blender executable, plugin, or online dependency required for the techniques below.

| Principle | Native Foundry implementation | Verification |
|---|---|---|
| Continuous form | Use connected, indexed deformable surfaces with authored feature landmarks and adjacency. Reuse validated template topology initially; generate new topology only with a coherent surface-building method. | Front, side, three-quarter silhouette and close-up; no unintended cracks or detached features. |
| Local angular changes | Allocate mesh samples where curvature, silhouette or deformation demand them; support regional subdivision/retopology as a future operator. Do not randomly add triangles. | Compare edge lengths, local curvature, shading and silhouette before/after; no forced global polygon budget. |
| Surface shading | Preserve source normals and correct them after deformation via inverse-transpose Jacobians or appropriate crease-aware recomputation. Preserve hard edges and UV splits. | Multi-angle directional-light review and normal visualization, unit-length finite normals, triangle orientation and area checks. |
| Complexion | Use semantic skin UV masks plus a perceptual baseline-color transformation that retains residual variation; exclude eyes, lips, hair and clothing. | Texture atlas and seam review, retained tonal variation, no clipped channels or recolored exclusions. |
| Stylized lighting | Expose optional material lighting ramps (Three.js MeshToonMaterial with nearest-filter gradient map) independently of the mesh generator. Preserve textures/alpha, and verify outlines under skinning. | Same geometry across original, painterly and comic render presets; review line weight and shadows in motion. |
| Facial articulation | Treat eye/lip adjustments as coherent local deformations, preserve compatible topology and weights. Later implement expression/viseme shapes on validated topology. | Close-up eyes/mouth from multiple angles and expression poses; no intersections, gaps, or shading breaks. |
| Body movement | Validate continuous skin weights at joints; retarget animation to the existing canonical skeleton. Do not replace limbs with crude solids. | Idle, walk, run, bend, gesture; actual browser/mobile runtime and foot contact review. |

## Foundry staging
1. Build reusable deformation operators in the lab using geometry/normal inputs and explicit landmark profiles, not hardcoded one-off feature centers for every mesh.
2. Build an art-review report with fixed cameras and lighting presets, textured stills, topology overlays, and animation contact sheets. Keep the diagnostic render separate from shipped character appearance.
3. Keep reference examples extensible via EXAMPLES.md; include distinct styles, not only the first benchmark. Separate construction quality, customization quality, runtime fitness and style preference.
4. Do not publish new defaults based on geometry metrics alone. Require user visual review plus actual browser/animation tests, and preserve source assets and attribution.

## What does not transfer directly
Blender-specific sculpt UI actions, modifiers, Shader-to-RGB nodes, Grease Pencil line art, and offline baking tools are not automatically available in the Foundry. Translate their outputs into native mesh operations, texture processing and WebGL materials only where the technique can be reproduced and tested. If an external authoring step is genuinely needed, mark it optional and do not pretend the Foundry can execute it.
