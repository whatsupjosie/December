# Rust renderer task 01a — canonical Program authority, 2026-12-05

## Scope and user direction

User: “We are out of work seZions for now. Do it in chat”. This bounded substep was performed directly in chat, starting at main-assembly 773ba77b6f0809275aedcfd8789d22fa3fa785f3. No new automation or work-session execution was used. Camera Engine v2 remains supplemental; no replacement renderer or camera registry was introduced.

## Defect and corrective implementation

The v1 Rust receiver stores per-camera modes; its Program selection chooses a Program entry from the fleet. Previously the Python bridge mirrored the destination of a switch event without demoting the previous native Program, ignored cuts to non-native sources, and trusted successful snapshot metadata without matching the current Program. This can deliver a different camera from the canonical host switcher.

- Reconcile native role and pose state from the canonical CameraManager, not historical event destinations. Serialize reconciliation with snapshot readback; demote old known Program/Preview slots before promoting new ones. Program wins if both host buses select the same native camera.
- Reconcile initial and reconnect selection, native-to-external cuts, and removal on the next reconciliation. Track acknowledged mode, pose, source identity and revision. Require matching camera ID, mode and revision in native response and frame metadata.
- Reject a frame when a newer Program cut occurs during readback, even when the director switches away and back to the same ID. Invalidate current proof on cut, removal, pose change or unhealthy control; retain no stale success as current frame proof.
- Preserve the existing v1 WebSocket receiver, packaged native binary, PNG confidence route, CameraManager and manual camera controls. This is a host-side correctness change, not continuous video implementation.

## Progress and exact execution evidence

1. Reviewed the native installation report, current queue, CameraManager, existing Rust runtime, receiver, native frame structure and HTTP routes. Local git checkout failed DNS; rustc and cargo are absent.
2. Created rust-program-authority-2026-12-05 from the live baseline. Initial implementation 5120bb06e56c524b298fe724f4953556ca39167d; self-review correction for stale status and unrelated pose events 8195386b4afe5996224ed5de3ac8c4fd110aee93.
3. Reconstructed the complete runtime and CameraManager from exact retrieved GitHub text in an isolated local directory. Git blob hashes verified:
   - modules/rust_camera_runtime.py e9521ba742629b95357b2ed4054f2ec1a4590652
   - modules/cameras.py 636fff4af65ac7a6ddb982ff5291d68c6d874774
   - tests/test_rust_program_authority.py f2230eac4a9766155676a88f9800d9611615ceda
   - tests/test_camera_cadet_renderer_gate.py 842c39dac41448f816af4ba873f136ce5145655c
4. Ran python -m compileall -q modules tests successfully on these four exact files. Ran python -m unittest discover -s tests -v: 17 passed, 0 failed, 0.058 seconds. Twelve new tests and five previous renderer control tests exercise the actual Python classes against a simulated v1 socket. The test socket produces synthetic metadata, not GPU pixels.
5. Uploaded the exact regression suite e14433947fbb1a125bfe726d06c9332ce240dbfc, verified the remote blob against the local hash, and added it to the existing CI gate e31be5092910108033cd52c257e672a3ad226069.

## Unfinished acceptance and next cursor

Task 01 is still ACTIVE. This pass does not establish an actual GPU frame, full application compilation, continuous delivery, real recording, or packaged Rust binary verification. The current receiver cannot enumerate unknown residual IDs after a remote reconnect; host reconciliation demotes known slots and refuses mismatched returned frames, but cannot establish uniqueness across unknown receiver entries. The receiver itself needs an atomic authoritative selection/reset protocol or equivalent verified design. A removed camera without an event is demoted on subsequent reconciliation. Existing per-event mirror tasks and a lock held during readback still require bounded/coalesced control and continuous-frame transport design. Next substep 01b: verify/strengthen receiver-side role authority and bounded control/frame scheduling; recover a real Rust build/test runner, then prove continuous frames and playable recording. Do not replace the native renderer or repeat task 01a.
