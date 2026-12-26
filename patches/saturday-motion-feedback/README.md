# Saturday motion feedback

Checkpoint from Codex, 2026-12-26. December queue item 08 calls for live skeleton binding, retargeting, scoped feedback, and rendered motion. This package is an isolated recovery candidate. PubCast does not load it.

## Source

The ten files under `source/` are byte-for-byte ZIP members of `handoff_package_visual_patch_adaptive_props_20260610_210745.zip`, recovered from `whatsupjosie/Saturday` at `813e925`. The ZIP hashes to `25a5b4c5a6e5013590706785e16fc1549a00ecb99b8f813ddd056185279b1e1e` (SHA-256). The loose archived `motion_feedback.py` is identical to the nested copy. `SHA256SUMS` covers the ten staged source files. The package still uses December's existing `modules/avatar_skeleton_system.py` for the standard skeleton. The archive's June 10 handoff and `docs/SPINE_README.md` describe the isolated spine and reserve actual UI and renderer hookup for later.

## Verification

From the package directory, pass the path to the December checkout. This runs the candidate in a separate Python process and needs no model, network, or renderer.

```powershell
python -B verify.py --pubcast-root C:\path\to\December
```

Three checks passed on Linux with Python 3.12. The original `AnimationRuntime` sampled its preset and calculated an actual retarget report. A standard rig applied the pose without emitting guidance. Applying the same preset to a rig with locked axes generated clamped-channel evidence and a temporary visual-patch request. An absent rig generated scoped diagnostic guidance, and stopping the coordinator ended its subscription. These checks observed events and updated performer state. No rendered frame or live mocap capture was tested by this candidate.

The entire original nested spine suite was also run from an isolated extraction with December's modules on its import path. Sixty-three of the sixty-four tests passed. The remaining test expected `AvatarManifest.pack_by_id`, which is absent from December's current `modules/avatar_assets.py`. That module is outside the motion-feedback path and is not in this candidate.

## Boundary in the current host

- `POST /api/performance/avatar/{avatar_id}/frame` uses the crew role guard and `AvatarPerformanceAdapter`. `AvatarPerformer.feed_frame()` calls the active `MocapRetargeter.retarget()` and gives `PerformedFrame` bone transforms and confidence to the renderer. The live path produces neither the Saturday `RetargetReport` nor its `performer:animated` report event.
- December's spine registry emits a state-only `performer:animated` event. Its `RuntimeState` is imported by the host capability diagnostic. The host does not use it to bind the live performer or feed frames to Saturday's `AnimationRuntime`. December's spine bus uses `MappingProxyType`, and the original coordinator imports Saturday's `FrozenDict`.
- Saturday's coordinator can emit avatar, visual-overlay and Jeremy guidance events on its own bus. These events did not reach the renderer, live avatar AI, or Jeremy in this checkpoint. The original optional async sink emits `motion:feedback_sink_pending` without awaiting or scheduling the coroutine. Wiring a sink directly to an async host service would therefore give a pending marker without delivering guidance.

A live port needs a verified report from the active retargeter, bound by the host to the selected performer's rig and authorized session. The current animation authority and renderer then need to consume that report without changing the participant's scope. Proof for item 08 still needs that producer-to-consumer path, scoped delivery, and actual rendered motion.
