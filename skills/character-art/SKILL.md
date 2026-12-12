---
name: character-art
description: Learn character construction, shading, articulation and visual review before building or modifying avatars.
---

# Character Art Skill

## Before building anything
Read [START_HERE/QUALITY_STANDARDS.md](../../START_HERE/QUALITY_STANDARDS.md) in full immediately before implementation. Consult the [shared component library](../../components/library/README.md). Compare existing implementations and proven methods; do not replace working code or misrepresent tests. Preserve source assets, credits and user work. Do not add Blender or online services as runtime requirements for techniques that can be reproduced natively.

## Required lessons
Open the [illustrated lesson](../../static/character_art/lesson.html), available from the Foundry and picture builder. Study actual [facial topology](../../static/character_art/walking_girl_face_topology.svg) and [original/modified face comparison](../../static/character_art/face_study_comparison.png). The user preferred the edited face in the static image; motion and runtime approval are pending. Walking Girl is the quality floor, not a compulsory style, body shape or polygon count.

1. **Continuous surface:** trace the nose from forehead through bridge, tip, nostrils and cheeks. Work with connected contours; distribute smaller faces where changes of angle require them, not randomly. Smooth shading cannot fix silhouette. Use authored normals, preserve creases and UV seams; transform normals consistently with local deformation.
2. **Complex color:** separate semantic UV masks for skin, lips, eyes, hair and garments. Transform complexion baseline while retaining local hue, saturation and lightness differences, painted shading and detail. Avoid flat fills, clipped colors and seam mismatch.
3. **Style:** coherent anatomy survives alternate art directions. For comic styling use optional native Three.js material gradients and selective line art; do not require Blender-specific UI actions or nodes. Review multiple styles; record sources and licenses.
4. **Shell and skeleton:** establish textured exterior; fit the adjustable canonical skeleton. Distinguish global, regional and individual bone resizing. Parent changes reposition descendants; dependent length changes occur only when specified by explicit proportional rules. Avoid cycles. Preserve unrelated dimensions. Update rest transforms, inverse binds, mesh skinning and retargeted motion consistently.
5. **Motion:** rigid bone lengths stay constant during animation; soft tissue compresses, stretches and folds. Use weights and corrective shapes. Inspect bending, walking, running, gestures and expressions for clipping, pinching, gaps and volume loss.
6. **Editing modes:** guided enforces anatomical dependencies; custom unlocks selected ones; unrestricted preview removes artistic rules and allows malformed experiments. Do not silently correct. Keep resource and crash isolation, undo and recoverability. AI diagnostics inspect actual geometry, skeleton, weights and edit history, explain causes, and offer optional repairs.
7. **Storage:** follow the [shared storage contract](../../components/library/STORAGE_RECOVERY.md); never overwrite the official file via autosave. No gray-slug base required. Clothing is a separate workstream.

## Practice and pre-promotion gate
Study a reference from multiple views; preserve the original. Deform one feature with smooth falloff; compare matching renders with fixed cameras and lighting. Verify topology orientation, nondegeneracy, finite normals, UV seams, skin weights, articulation and actual browser/mobile/desktop behavior. Review the artwork with the owner before promoting defaults. Geometry tests alone do not prove visual quality. Preserve a fully textured character. Add new independently attributed examples, distinct styles and results over time.

Detailed measured reference, first deformation study and experimental comic renderer remain in [shape lab](https://github.com/whatsupjosie/December/tree/walking-girl-shape-lab-2026-11-30/references/avatar_benchmarks/character_art_skill). The experimental runtime is not promoted by installing this lesson.

Sources: Walking-girl by 7minutes (CC BY 4.0), https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c ; [Blender Studio Stylized Character Workflow](https://studio.blender.org/training/stylized-character-workflow/) (outline reviewed, not full subscriber course); [Blender for Comics](https://www.grawlich.art/blog/blender-for-comics-3d-line-art-shadows); [Three.js MeshToonMaterial](https://threejs.org/docs/#api/en/materials/MeshToonMaterial). Translate principles into native code; do not claim tutorial completion or renderer validation that has not occurred.
