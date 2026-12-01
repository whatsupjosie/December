# Installed: the renderer's vendored crates (2026-11-30)

**Status: installed in main-assembly (commit 91f8e1a on `claude/parts-finish-2026-11-30`) and checked by an offline build and the Rust tests.**

Her go (Nov 30): "I want everything finished installed, except for the one or two items where there's a conflict you need to talk to me about."

## What it is

The 95 Rust crates the renderer (`bin/ws_renderer`) depends on, in `rust_crate/vendor/`, plus `rust_crate/.cargo/config.toml`
telling Cargo to use them instead of the internet. main-assembly can now rebuild its renderer offline from the repository alone,
at the exact versions in `Cargo.lock`.

## Where it came from

parts-assembly item 4, `rust_crate/vendor/` (parts-assembly 7e5b6d0), from pre-dec `claude/renderer-crates-vendored-2026-11-24`.
These are the crates that built main-assembly's `bin/ws_renderer` at 75b2e33 (musl, Cargo 1.100.0, blob df4556ef).
The vendor tree is the same Git tree in all three places: 0a881e65ed2b25f243158f4454b5ecd7b3ceb709.

## How it was proven (Nov 30, Linux x86_64-unknown-linux-gnu, Cargo 1.97.0)

- `cargo build --release --offline --locked` from `rust_crate`: built.
- `cargo test --release --offline --locked`: 23 and 11 Rust tests passed.

## Not tested

- A byte-for-byte rebuild of `bin/ws_renderer`: needs the musl target and Cargo 1.100.0, neither on this machine.
- A Windows build. The Windows crates (`windows-sys`, `windows-link`) are in the vendor tree.

## Where it plugs in

`rust_crate/.cargo/config.toml` (source replacement) and `rust_crate/VENDORED.md` (how to build and how to add a dependency).
`INSTALL.patch` holds those two files' change. The vendor tree itself is in `files/rust_crate/vendor/`, whole, rather than as
a 1.5-million-line patch.
