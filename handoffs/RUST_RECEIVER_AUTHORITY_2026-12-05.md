# Task 01b — receiver authority checkpoint (2026-12-05)

Based on live main-assembly after task 01a. No new renderer or camera registry.

- 14c6c3dc6aa6f03d73afe5503bb438f7072eab68: existing CameraFleet set_mode now atomically demotes other holders of the selected Program or Preview role; rejects promotion older than current role holder; program_camera fails closed if more than one Program entry exists. Two regression tests added. Read-back blob 3407378262e9c00c5de69d1d2fa13cea9f986586 verified.
- 4b673dd2acc2e92a81d951c523c8e9ece33344ad: branch-scoped GitHub Actions locked receiver tests and build. Uses online crates in disposable checkout because current vendor tree is incomplete.
- Local cargo/rustc not on PATH; direct git clone/ls-remote blocked by DNS. No workflow run returned for the build-gate commit at time of checking. No Rust compile/test pass, GPU output, replacement binary, or merge claimed.

Remaining: verify CI and exact compiled binary; handle reconnect where canonical Program is external (no native promotion) with explicit negotiated reset/selection; assess implicit demotion revisions against host mirror state; coalesce host control events and bound frame scheduling. Then prove native continuous video and playable recording. Main-assembly remains unchanged by this substep; preserve existing packaged binary until verification.
