# Camera Cadet integration — 2026-12-04

User requirement: Camera Engine v2 is a parallel supplemental operator, not a replacement for CameraManager, existing AutonomousDirector, Program/Preview, capture or recording. Human and automated operators may coexist.

Source: camera-operator-hardening-2026-12-03. Recovered camera engine, adapter, virtual drone planner and original tests selectively ported into a branch based on main-assembly 43c348f5955c9af31c534305b0dc7921ee73216a. No second CameraEngine is instantiated by Reach. The runtime has explicit startup/shutdown including lifespan re-entry, uses existing CameraManager pose writes, and revokes assignment on manual commands even when the value is unchanged. Existing switcher and recording paths remain authoritative. Native Rust yaw/pitch are converted at the operator boundary based on native_frame.rs source; rendered framing remains unverified.

## Mounted first gate
- Disabled by default; set PUBCAST_ENABLE_CAMERA_CADET_REHEARSAL=1 only for explicit virtual rehearsal after build verification. Existing Rust renderer must be connected separately.
- Owner-only GET /api/camera-cadet/status, POST /api/camera-cadet/assign/{source_id} (scene_id, mark_id, optional framing, pan_style, visible_zoom), POST /api/camera-cadet/release/{source_id}.
- Assign an existing public native Rust camera and an authored blocking mark in the loaded metre-calibrated stage. No automated Program cuts, capture start or stop, participant tracking, or aerial/ground movement. Camera assignment does not grant recording consent. No inferred exposure; the runtime treats all output as potentially visible. Scene replacement, private source, manual pose command or disconnected renderer releases ownership. Bounded tick rate with existing bridge backlog check.
- Ground/aerial geometry planner is ported but not wired to movement. Real performer observation, calibrated scene/render mapping, permissions, shared spatial policy, projected composition, operator UI, footage and Windows/offline acceptance remain required.

## Verification state
Branch gate attempts 47490434208 and 47490887736 report failure with no executable steps shown; first job log retrieval returned BlobNotFound. Local GitHub checkout fails DNS. These are not passing tests or evidence of a specific code failure. New canonical and runtime tests and a compileall workflow are committed. Do not label the whole system fully installed or enable production use before actual compile, focused tests, rendered frames and 30-minute manual/parallel acceptance. No Rust binary was changed.
