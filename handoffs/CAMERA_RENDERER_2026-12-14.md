# Camera renderer: debugged, improved, Windows program added (2026-12-14, Claude, main-assembly)

The owner's words: "Yes, but first troubleshoot and debug it, and make sure that it works flawlessly. And if there are
any issues with it, look up best practices and what comparable systems do ... not just simulate it, but do it, even if
there needs to be a workaround. Basically, I'm saying make it better."

## Faults found and what was done

| Fault | How it was found | Fix |
| --- | --- | --- |
| DirectX 12 was not compiled into the Windows build | Cargo.toml turned default features off; no d3d12 in the exe | `dx12` feature named |
| Two shots drawn at once could return the other camera's picture | New test fails on the old code | One frame at a time, off the async threads |
| A lost or reset graphics device was never reopened; driver errors killed the process | Code reading | Error handler, unwinding panics, reopen and retry once; tested with `device.destroy()` |
| A broken graphics system could hide the others | OpenGL start-up panicked on a host with no driver | Each system tried separately; each adapter must draw a test cube |
| PubCast threw the renderer's messages away | Code reading | Log file, and its last lines in the error |
| Start gave up after about 5 seconds | Code reading | 30 seconds |
| A crashed or frozen renderer stayed down | Code reading; tests | Restart (limit 5 a minute); a dropped link only reconnects |
| A killed host left the renderer holding the port | Code reading | Renderer exits when its input closes |
| Listened on every network address; motion needs no password | Code reading | 127.0.0.1 by default, `PUBCAST_WS_BIND` to override (**behaviour change**) |
| Two cameras could both be marked Program | Code reading | The newest replaces the old |
| Two camera tests used an out-of-date stand-in | Test run | Took the corrected versions from `parts-assembly`, `patches/recording-reconciliation-2026-12-09/source/tests/` (ChatGPT, 2026-12-09) |

A rejected camera command still leaves the link failed closed, as before (`test_rust_program_authority.py`).

Practices followed: request a fresh adapter after device loss
(https://toji.dev/webgpu-best-practices/device-loss.html); child exits when the parent's pipe closes
(https://devblogs.microsoft.com/oldnewthing/20131209-00?p=2433 and
https://github.com/input-output-hk/cardano-launcher/blob/master/docs/windows-clean-shutdown.md); bounded restarts, as
service supervisors do.

## Tested

- Linux: Rust tests on Vulkan, OpenGL and the default choice; the renderer-related Python tests (150 of 151 on the full
  run, the one failure then fixed and rerun alone); the new lifecycle tests.
- Windows build under Wine 11: all 19 Rust tests on the default choice and on DirectX 12 (with xvfb and vkd3d);
  lifecycle tests 7 passed, 1 skipped (no way to freeze a process there); the launcher test with the shipped exe.
- After the last edits to the restart code, at the owner's direction, only the affected tests were rerun, not the whole set.

## Not tested

Real Windows, any real graphics card, the owner's laptop, a browser.

## Open

The renderer is still off unless `PUBCAST_ENABLE_RUST_CAMERA_CONTROL=1` and a token are set. Nothing in PubCast sets
them. Making it switch itself on is the owner's decision.
