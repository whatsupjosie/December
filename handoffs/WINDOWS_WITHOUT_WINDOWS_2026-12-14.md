# Testing the Windows side without Windows (2026-12-14)

Written for an agent or person with no other context. Signed: Claude (session of 2026-12-13/14).

## Verified in this session
- **Wine 11.0** (Debian `sid` package, installed into a `debian:trixie-slim` container) imports and runs **numpy 2.5.5**.
  Wine 9 and 10 crash on `ucrtbase.crealf`; no numpy pin is needed on 11.
- **Folder lock**: under Wine, `msvcrt.locking` refuses a held lock with `errno 0`. Microsoft documents `EACCES`.
  Workaround is in the throwaway test Python only (`Lib/site-packages/sitecustomize.py`, below). Product code unchanged.
- **Renderer**: `ws_renderer.exe` cross-builds from `rust_crate` with `rustup target add x86_64-pc-windows-gnu` and
  `gcc-mingw-w64-x86-64` (build a copy of Cargo.toml, Cargo.lock and src/ outside the repo, so it fetches online).
  With `mesa-vulkan-drivers libvulkan1` in the container it starts and returns pixels under Wine.
  The exe is NOT committed.
- **PowerShell 5.1 check**: `mcr.microsoft.com/powershell` (7.4.2) + PSScriptAnalyzer 1.23.0 from the PowerShell
  Gallery, rules PSUseCompatibleSyntax/Commands/Types/BOM against the 5.1 Windows profile. All 12 `.ps1` files: no
  findings. A planted 7-only script produced 4 findings. This is static checking; no script was run on 5.1.

## The throwaway shim
```python
import errno, msvcrt
_real = msvcrt.locking
def locking(fd, mode, nbytes):
    try:
        return _real(fd, mode, nbytes)
    except OSError as exc:
        if exc.errno == 0 and mode in (msvcrt.LK_NBLCK, msvcrt.LK_NBRLCK):
            raise PermissionError(errno.EACCES, "locked by another process") from None
        raise
msvcrt.locking = locking
```

## Fixed in the program
- `modules/pubpartner_names.py`: the name-migration report and log used `\` on Windows; now `/` everywhere, and old
  log rows with `\` are read as the same path.
- `modules/credentials.py`: removing the scratch key file is retried when Windows says another worker has it open.
  Seen under Wine; expected on real Windows from its file-sharing rules, not observed there.
- Tests that assumed Linux: `signal.SIGKILL`, the renderer's file name, one path comparison.

## Results
The 25 tests still failing under Wine 10 on 2026-12-13: **7 fail on Wine 11** (rerun of all their files).
- 3 also fail on Linux, from before: two in `test_camera_fixes_2026_11_21.py`, one in `test_pubworld_doors.py`.
- 2 need Playwright and a browser on the Windows side (checkpoint host recovery, speech host acceptance).
- 1 is Linux-only and Wine fools its skip (`/proc/self/fd`, pubpartner memory debug).
- 1 unsolved: `test_avatar_rerig.py::test_the_shipped_file_is_what_the_tool_builds_today` (values differ).

Linux: the integrity, PubPartner memory, identity, memory debug, 2i standalone and PubPartner-alone files: 136
passed. PubPartner, identity, credential and provider files: 311 passed, 2 failed, 1 skipped;
`test_pubpartner_menus_browser` fails without this change too; `test_pubpartner_portable_2i` passed 3 of 3 alone.

## Not done
The whole suite was not rerun on Wine 11. No real Windows. Microsoft's free 90-day Windows 11 evaluation ISO exists,
but this workspace has no `/dev/kvm`, so it was not tried.
