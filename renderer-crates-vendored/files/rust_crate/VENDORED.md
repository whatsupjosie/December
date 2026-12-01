# Renderer crates, vendored (installed 2026-11-30)

`rust_crate/vendor/` holds the 95 Rust crates the renderer (`bin/ws_renderer`) depends on, and `.cargo/config.toml` tells
Cargo to use them instead of the internet. The renderer can therefore be rebuilt offline, from this repository alone, at
the exact versions in `Cargo.lock`. This fits the offline-first rule in CLAUDE.md.

Source: parts-assembly item 4, from pre-dec branch `claude/renderer-crates-vendored-2026-11-24`. These are the same crates
used for the locked offline December build at 75b2e33, which produced the `bin/ws_renderer` in this branch
(musl target, Cargo 1.100.0, blob df4556efe76c29c45332c1e121cc00b81c6812f7; see parts-assembly `REPOSITORY_SWEEP.md`).

Build (PowerShell 5 or bash, from `rust_crate`):

    cargo build --release --offline --locked
    cargo test --release --offline --locked

Checked 2026-11-30 on Linux (x86_64-unknown-linux-gnu, Cargo 1.97.0): the offline locked build succeeded and the Rust tests
passed (23 and 11). Not checked: a byte-for-byte rebuild of `bin/ws_renderer` (that needs the musl target and Cargo 1.100.0,
neither of which is on this machine) and a Windows build (the Windows crates, `windows-sys` and `windows-link`, are
present, but no Windows build was run).

Adding or upgrading a dependency: change `Cargo.toml`, then run `cargo vendor` from `rust_crate` (online once) and commit
`vendor/` and `Cargo.lock` together. With this setting in place, a dependency missing from `vendor/` fails the build
instead of being downloaded.
