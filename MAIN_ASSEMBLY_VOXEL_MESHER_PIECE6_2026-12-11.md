# Piece 6: voxel mesher wired into the engine's voxel step (2026-12-11)

## What was wired

`modules/evo/distributed_engine.py` `_do_voxel_render` returned the placeholder
`b"rendered"` for every input. It now calls
`modules/wired/voxel_renderer.render_voxel_work`, the only real voxel mesher in the
build: MagicaVoxel (.vox) loading, faces hidden by a neighbour culled, four levels
of detail, per-face lighting, compressed mesh bytes. It runs in the thread pool.

The host starts the EVO worker without a render engine attached
(main.py step 11: "Render/camera attachments remain explicit"). The mesher runs
whenever a DistributedEngineNode is running; attaching one at boot was not changed.

## Fixed before wiring

- The far-distance (LOD 3) quad reported 1 vertex instead of 4: the packer counted
  rows of a (4, 3) array with `len() // 3`.
- Once the triangle budget was reached, the outer loop kept adding one face per
  remaining x row (a budget of 10 gave 24 triangles).

## Previous versions kept here

`main-assembly-previous-versions/2026-12-11/` holds voxel_renderer.py,
distributed_engine.py and tools/probe_camera_compute.py as they were at
main-assembly 76bb121, before these edits.

## Moved out of main-assembly

`modules/wired/pubcast_voxel_hollow_patch.py`: a script that rewrote main.py and
voxel_set_contract.py by text replacement. Its target text no longer exists in
main.py, nothing in the build produces the `exposed_faces` fields it passes through,
and the hidden-face culling it was meant to enable is now done by the wired mesher.

## Tests

New `tests/test_voxel_mesher_wiring.py` (6 tests). On the old build: 3 failed
(billboard, budget, engine step returns b"rendered"), 3 passed. After: 6 passed.
