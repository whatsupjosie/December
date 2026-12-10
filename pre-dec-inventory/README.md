# Pre-dec searchable source index

This index covers all 44 advertised pre-dec branches at 43 distinct tips. Recursive tree reads covered 8,680 paths and 9,173 distinct tip path/version pairs, plus 468 historical-only path/version pairs across 320 commits beyond the pinned main baseline. File purposes identify their evidence basis. Exact matches describe stored bytes. See the [sweep ledger](../PRE_DEC_HARVEST_LEDGER.md) for live verification and [Parts](../PARTS.md) for integration blockers.

- [Branch pins](branches.csv) and [branch groups](branch-groups.csv) resolve each file's donor location.
- [Archive guide](archives.csv) identifies what each package contains, where it lives and which work it can inform. All 38 distinct top-level containers and one nested ZIP opened. All 639 member occurrences were read and CRC-checked. [Member index](archive-members.csv) gives exact internal paths and hashes.
- [Beyond-October file and archive index](../beyond-october-inventory/README.md) covers the earlier donor.

## Search all file records

Search the CSVs in this directory by filename, purpose, or SHA. Each row includes a donor commit and any exact loose-file match on main-assembly or parts-assembly. An empty match column can also mean the source is retained inside an archive or superseded by newer behavior.

| File index | First path | Last path | Rows |
|---|---|---|---:|
| [files-01.csv](files-01.csv) | `.cspell.json` | `companion_support/acceptance_engine.py` | 420 |
| [files-02.csv](files-02.csv) | `companion_support/advisory.py` | `evidence/recording-integration-2026-11-05/camera-budget-recheck.xml` | 420 |
| [files-03.csv](files-03.csv) | `evidence/recording-integration-2026-11-05/environment.txt` | `handoffs/five-round-review-2026-10-25/restored-baseline-records.json` | 420 |
| [files-04.csv](files-04.csv) | `handoffs/five-round-review-2026-10-25/round2-final-host.log` | `modules/capture.py` | 420 |
| [files-05.csv](files-05.csv) | `modules/capture.py` | `modules/split_llm.py` | 420 |
| [files-06.csv](files-06.csv) | `modules/stage_compat_routes.py` | `recovery/2026-11-23/donors/alex_prime_core_v0_10/source_locked/uploaded_pubcast_sources/evo___init___3.py` | 420 |
| [files-07.csv](files-07.csv) | `recovery/2026-11-23/donors/alex_prime_core_v0_10/source_locked/uploaded_pubcast_sources/evo_integration.py` | `recovery/2026-11-23/rediscovery/pubpartner_horizon_prebeta12/docs/reconciliation/raw_test_output/RC7_LOCAL_SMOKE.txt` | 420 |
| [files-08.csv](files-08.csv) | `recovery/2026-11-23/rediscovery/pubpartner_horizon_prebeta12/docs/reconciliation/raw_test_output/RC7_PACKAGED_CONTROL_PLANE_PROBE.txt` | `recovery/beyond_october/main-debug-original-2026-11-19/static/program_audio_runtime.js` | 420 |
| [files-09.csv](files-09.csv) | `recovery/beyond_october/main-debug-original-2026-11-19/static/world_walk.html` | `rust_crate/vendor/bytemuck/tests/wrapper_forgets.rs` | 420 |
| [files-10.csv](files-10.csv) | `rust_crate/vendor/byteorder/.cargo-checksum.json` | `rust_crate/vendor/getrandom/Cargo.toml.orig` | 420 |
| [files-11.csv](files-11.csv) | `rust_crate/vendor/getrandom/LICENSE-APACHE` | `rust_crate/vendor/libc/src/unix/linux_like/linux/musl/b32/arm/mod.rs` | 420 |
| [files-12.csv](files-12.csv) | `rust_crate/vendor/libc/src/unix/linux_like/linux/musl/b32/hexagon.rs` | `rust_crate/vendor/nalgebra/src/geometry/scale_simba.rs` | 420 |
| [files-13.csv](files-13.csv) | `rust_crate/vendor/nalgebra/src/geometry/similarity.rs` | `rust_crate/vendor/paste/tests/test_doc.rs` | 420 |
| [files-14.csv](files-14.csv) | `rust_crate/vendor/paste/tests/test_expr.rs` | `rust_crate/vendor/regex-syntax/src/hir/interval.rs` | 420 |
| [files-15.csv](files-15.csv) | `rust_crate/vendor/regex-syntax/src/hir/literal.rs` | `rust_crate/vendor/socket2/src/sockref.rs` | 420 |
| [files-16.csv](files-16.csv) | `rust_crate/vendor/socket2/src/sys/unix.rs` | `rust_crate/vendor/tokio/src/net/unix/split.rs` | 420 |
| [files-17.csv](files-17.csv) | `rust_crate/vendor/tokio/src/net/unix/split_owned.rs` | `rust_crate/vendor/tracing-attributes/tests/ui/fail/const_instrument.rs` | 420 |
| [files-18.csv](files-18.csv) | `rust_crate/vendor/tracing-attributes/tests/ui/fail/const_instrument.stderr` | `rust_crate/vendor/wide/tests/all_tests/t_i32x4.rs` | 420 |
| [files-19.csv](files-19.csv) | `rust_crate/vendor/wide/tests/all_tests/t_i32x8.rs` | `rust_crate/vendor/zerocopy/CONTRIBUTING.md` | 420 |
| [files-20.csv](files-20.csv) | `rust_crate/vendor/zerocopy/Cargo.lock` | `static/ethereal_skin_shader_system_CORRECTED.js` | 420 |
| [files-21.csv](files-21.csv) | `static/foley_engine.js` | `tests/fixtures/formats/MANIFEST.json` | 420 |
| [files-22.csv](files-22.csv) | `tests/fixtures/formats/sample.bin` | `tests/test_host_control_end_to_end.py` | 420 |
| [files-23.csv](files-23.csv) | `tests/test_hosted_adapters_audit.py` | `tools/world_src/vp.py` | 401 |
