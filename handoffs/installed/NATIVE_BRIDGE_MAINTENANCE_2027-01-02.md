# Native renderer bridge in Cricket maintenance · 2027-01-02

Codex (OpenAI), PubCast workflow integration on `main-assembly` base `1c3c0d1095e458b267560445a5c26c7e919012c6`.

Cricket offers **Native renderer camera-control bridge is down**. It enters the existing Jeeves investigation and Jeremy Cricket incident log. In Jeremy’s Maintenance desk, diagnosis records what the native receiver says. Verification closes an incident after a fresh authenticated acknowledgement for that check. The existing incident revision guard still applies when a report or assignment changes mid-check.

`RustCameraRuntime` sends the packaged renderer’s existing `pubcast.camera.control.v1` `status` request to the runtime’s configured receiver with a new request ID. The check uses a short-lived socket and the runtime’s camera-control token. A mismatched reply, a refusal, or a missing reply keeps the incident open. The check leaves the active camera socket, stage and recorder alone. The checkpoint records the bounded outcome and timestamp. The acknowledgement establishes camera-control communication. Program pictures and selected stage revisions have their own checks.

Legacy Twin Engine reports still use the original `twin_engine_bridge` investigation, covering the Windows C++ shared-memory path and its TCP and filesystem fallbacks. The legacy receiver is `engine_host.exe`, built from `twin_engine_src/src/engine_host.cpp` per [the original Windows handoff](../SESSION_HANDOFF_2026-08-19_20.md). Local Git history, the available archive, GitHub code search and targeted searches of both connected Drive libraries found the Python clients and references to the receiver. The receiver source and a matching running peer were unavailable. The published Rust `ws_renderer` implements a distinct WebSocket protocol. The legacy queue and file transport can be available without a receiving engine, so those observations stay unverified. Completing a legacy round trip requires the actual C++ peer and its response contract.

## Verification

- **RAN before:** The authenticated PubCast host rejected the native symptom with HTTP 400, “Choose a supported system symptom.”
- **RAN after:** Nine focused pytest checks passed against Python 3.12. The signed-in host and the actual packaged Linux renderer used a nondefault WebSocket port with llvmpipe/OpenGL. A renderer with the wrong token refused the check. A successful diagnosis left the native incident open. Stopping the renderer made verification fail even after an earlier success. Restarting it enabled fresh verification and closure. The separate legacy filesystem incident stayed open. The stale request-ID check used an isolated receiver fixture.
- **RAN after:** Chromium 156.0.8078.79 on Linux. A signed-in guest used Cricket to flag the native symptom. The signed-in owner opened Jeremy’s Maintenance desk, verified the original symptom and saw “Verified closed” with the native acknowledgement in Investigation history. The private report text was absent from the owner’s card.
- **UNKNOWN:** Windows execution and legacy receiver acknowledgements. The bridge check does not exercise camera media or stage rendering.

The user steps are in [the Cricket maintenance instructions](../../USER_MANUAL.md).
