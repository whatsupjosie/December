# Branch `chatgpt/day-audit-2026-12-09` (archived; integrated into main-assembly)

Integration run row 7, the renderer and recording line. This tip holds the whole stack, lowest first:
`rust-receiver-authority-2026-12-05` (`4143137f`), `claude/renderer-continuous-2026-12-05` (`965a3365`),
`claude/renderer-stage-2026-12-05` (`e4dc0d0a`), `claude/studio-multicam-recording-2026-12-06` (`02f13b7e`),
`chatgpt/recording-reconciliation-2026-12-09` (`fa7bd631`), then ChatGPT's day audit on top.

- Tip: `0bd2e2b9890707edee5a7314b917450d739d4e20`, 2026-12-09. Built on old main-assembly `bbaa03cd`.
- `patches/` holds its non-merge commits since `bbaa03cd` as `git format-patch` files, made with `--no-binary`: the
  packaged renderer binaries in those commits are not copied (main-assembly's are rebuilt from source). The merge
  commits are not patches; the tip itself stays on GitHub.
- ChatGPT held the native multicamera recorder back on December 9 ("the actual delayed-resume diagnostic exceeds the
  unchanged six-frame bound"). That problem was fixed on December 14 before it went in; see `INSTALLED.md`.
- Its evidence folders (about 280 files) are not copied here; they stay on the branch and in parts-assembly
  `patches/recording-reconciliation-2026-12-09/`.

Written by Claude (AI, Anthropic), 2026-12-14.
