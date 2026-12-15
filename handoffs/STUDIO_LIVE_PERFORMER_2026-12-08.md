# Live webcam performance in the 2.5D Studio

The Studio now binds the host webcam to the selected performer slot. The host
serves recent tracked joints and face weights to the signed-in operator who
opened the camera. The Studio applies those signals to the actor's GLB during
its existing Program and Preview render. The normal MediaRecorder captures
that Program canvas with the existing Program audio mix. There is no raw
webcam video in the take.

December `main-assembly` at `bbaa03cd5868a32bbfd37edcd8dcd55de59f3505` is the
base. The capture engine was reconciled from
`capture/performance-fidelity-2026-12-06` at
`4b3df0a9f5e9009c40e91a6a5c08e5d731c687cc`. That branch's tracker provides
low-light preprocessing, confidence filtering, and calibrated face weights.
The Studio keeps the existing bundled rigs and cast controls.

The existing UDP and WebSocket input is useful for external trackers. Its
current application route has no mounted actor sink. The native renderer
recording branch has a separate camera-video path. The 2.5D compositor already
draws the selected GLB and records its Program and audio in the same Studio UI,
so this feature attaches there.

## Executed evidence

- Linux, Chromium 158.0.8127.0, real PubCast server, software WebGL and real
  MediaPipe Holistic CPU inference. A controlled camera source supplied the
  sample frames. No physical webcam or microphone was attached.
- Selected Pete in the Studio, started webcam tracking, observed two body
  joints and seven facial targets applied in an upper-body sample, and made a
  real Program camera cut while recording. After a reload, the saved take
  played in Studio and FFmpeg decoded the 440 Hz input from Program audio.
- The mounted route checks verified owner fencing, stale pose clearing,
  webcam stop and the existing external mocap transport.
- Existing Chromium checks for gesture, switching and saved take playback
  also passed. Hardware tracking, human speech sync, Windows, and the separate
  native and distributed camera outputs still need their own verification.

Rollback is the branch base above. See the signed user-manual entry for setup
and operation.
