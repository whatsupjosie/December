# Walking Girl — approved visual benchmark (2026-11-30)

Status: reference captured from Claude's selectable-avatar branch; **not** a claim that the Foundry can yet generate equivalent characters. User selected the model for appearance and testing. Keep the source immutable; create variants from copies.

## Reference and provenance
- `WalkingGirl.glb`: byte-identical copy of `static/world/test_avatars/WalkingGirl.glb`, Git blob f66958287cefb5c11b0eb8dc1e3f6044281b4576 (963,248 bytes).
- `girl_rerig.png`: original render contact sheet (T-pose, idle, walk, agree, run, sad pose).
- Original artwork: Walking-girl by 7minutes, https://sketchfab.com/3d-models/walking-girl-2f9e0425e4c24166a15bf8c5f7326d6c ; CC BY 4.0 https://creativecommons.org/licenses/by/4.0/. PubCast re-rigged, rescaled and retargeted motion. Preserve attribution and record derivative changes. Use original wardrobe and hair designs for distinct public characters; do not deliberately imitate recognizable third-party character branding.

## Verified from decoded GLB
- Y-up, +Z facing (documented by rerig tests); T-pose mesh bounds x=-0.778187..0.790217 m, y=0..1.727200 m, z=-0.147305..0.201909 m. Height 68 inches **including footwear/hair** as modeled. Total T-pose span 1.5684 m.
- One indexed mesh, 2,418 vertices, 11,328 indices (3,776 triangles); POSITION, NORMAL, TEXCOORD_0, JOINTS_0, WEIGHTS_0.
- One embedded PNG texture atlas (598,093 bytes); one material, base-color texture, metallic=0, roughness=1, double-sided, alpha mask cutoff .5. The texture, silhouette, facial sculpt and normals work together; polygon count alone is not a quality measure.
- 25 canonical joints; ten clips: Idle, Walk, Mocap_agree, Mocap_headShake, Mocap_idle, Mocap_run, Mocap_sad_pose, Mocap_sneak_pose, Mocap_walk, Mocap_Wave.
- No morph targets. Fingers folded into hands. Facial speech and independent fingers are separate future work.

## Rig landmarks (metres, rest pose)
| Landmark | Measurement |
|---|---:|
| Pelvis joint above ground | 1.10933 |
| Hip joint separation | 0.16029 |
| Upper-arm joint separation | 0.27208 |
| Left upper arm length | 0.21740 |
| Left forearm length | 0.21233 |
| Left thigh length | 0.51497 |
| Left shin length | 0.51804 |
| Head joint above ground | 1.53291 |
These are rig pivots and segment lengths, NOT anatomical surface measurements. The unusually high pelvis is part of this stylized, heeled character. Do not impose these ratios on all people.

## Mesh silhouette samples
Computed directly from rest-pose POSITION vertices. For each band, keep vertices at the indicated fraction of total height and within the stated absolute X cutoff; report maximum minus minimum X and Z. This is a coarse vertex-band envelope, not a cross section, circumference, unclothed anatomy or a universal body standard. Hair, garments and accessories affect it.
| Band | Height fraction | X cutoff (m) | Width (cm) | Depth (cm) | Vertices |
|---|---|---:|---:|---:|---:|
| Head/hair | .91–1.00 | .25 | 15.0 | 26.3 | 353 |
| Upper torso | .78–.82 | .22 | 39.1 | 24.7 | 111 |
| Waist | .67–.70 | .22 | 18.9 | 15.1 | 30 |
| Hip/shorts | .59–.65 | .25 | 38.2 | 21.4 | 116 |
| Thigh/straps | .46–.52 | .25 | 37.2 | 15.6 | 50 |
| Knees | .33–.36 | .25 | 24.9 | 10.1 | 44 |

## Visual reading from the actual contact sheet
- Stylized realism, rather than a primitive or untextured mannequin: coherent human silhouette, a sculpted face, defined eyes/nose/mouth, believable hair mass, shaped shoulders, waist, hips and tapered limbs.
- Long-legged silhouette, small-looking head relative to body, distinct waist-to-hip transition, strong contour continuity. These are design observations, not anatomical requirements.
- Texture has skin color variation, facial details, hair and clothing details, apparent shading; no separate normal map is declared. Preserve texture coordinates when adapting.
- Blonde ponytail, dark cropped top, shorts, gloves, boots and thigh accessories are identity/wardrobe, not mandatory Foundry defaults.
- Keep proportions coherent from front, side, three-quarter and during movement. Avoid oversized hands, floating features, rigid tubular limbs and distorted shoulders at joints.

## Foundry engineering plan
1. Make an independent visual-reference profile and configurable shape/style generator; never change the reference mesh in place.
2. Separate skeleton/animation interface, base mesh topology, body proportions, facial geometry, hair, clothing and material atlas. Preserve skin weights/UVs where reusing a licensed template; for original meshes, author topology and weights appropriate for that mesh.
3. Use this benchmark as one style target, not a mandatory shape. Generate at least three distinct adults with varied face shapes, heights, builds, hair, clothing and skin appearance, with consistent quality. Keep user-provided references as identity guides only with permission.
4. Start with licensed template variants and validated re-rigging instead of pretending procedural primitives are finished human art. Add independent face/viseme and finger controls without regressing body animation.
5. Render matching front, profile, three-quarter, close-up, idle, walk and run shots; use identical camera, lighting, scale and neutral background across comparisons. Check texture seams, normal discontinuities, eye placement, mesh deformation, foot contact, silhouettes, and mobile performance. Do not judge by unit tests alone.
6. Require user visual approval before promoting a new generated default. Automated checks validate rig and geometry, not attractiveness.

## Acceptance and limitations
The copied asset and numerical profile are the baseline. This commit does not implement a new generator, prove reproduction of the aesthetic, verify browser/mobile runtime, or change existing default avatars. Claude's original handoff reports targeted tests and identifies the remaining face/finger limitations. No changes to main-assembly or Claude's working branch.
