# PubCast / Blackbox — additions, fixes and next iterations

Prepared 2026-11-09 (America/Los_Angeles). This is an editorial handoff, not a
verbatim transcript and not a claim that proposed features already exist.

## Exact source checkpoint

Repository: `whatsupjosie/Beyond-October`.
Branch: `gpt/live-studio-setup-2026-11-09`.
Current source commit: `45fde90` — Make Blackbox archive allowance and retention
owner-configurable. The source snapshot is the committed tree at that revision.
No source changes were made while preparing this package.

## Implemented in this source

- Durable BBX1 event recording with checksums/hash chains, sequence checks,
  guarded writer state, full-chain validation at reopen, and corruption checks.
- Exact chat data and typed/nested event details; comma escaping fix; event
  identity cannot be replaced by similarly named payload fields.
- Hub chat/system announcements, Alex/Jeremy audit bridge, bot turn/generation
  lifecycle events and PubPartner dispatch failure/interruption observations.
  This is coverage of named paths, not proof of every subsystem's participation.
- Durable canonical-chat outbox/reconciliation. Startup and periodic recovery
  handle retained unwitnessed chat, lost acknowledgements, abrupt process exits
  and cooperating workers without repeating chat broadcasts or bot work.
- PCM capture packet receipts, final WAV checksums, explicit interrupted capture
  recovery, recording artifact receipts and canonical camera event observations.
- Offline audit comparing room archives with BBX receipts and checking media
  packet ranges/checksums. It distinguishes intact chains from complete coverage.
- Owner-configurable event-archive allowance and retention duration. Defaults
  are provisional 5,000,000,000 bytes and six calendar months. Owner may select
  days, weeks, months or years. Revision checks prevent lost settings edits.
- Owner-only operator policy endpoints, durable change history, retried audit
  delivery and host-volume capacity reporting. Policy audit observations are
  at least once with stable change IDs; chat delivery has separate deduplication.
- Prior live-studio setup: reachable profile Save/Skip at small viewports,
  opt-in remote drag-scroll fallback, arbitrary nonempty passwords, camera-image
  sign-in background, preview launcher and tested recording/guest paths.

## Tested experiments, not installed product behavior

### Storage

80 offline benchmark cases compared gzip, Zstd variants and reversible columnar
MessagePack + Zstd. All recovered exact bytes and valid chains. Zstd level 3
with record-aligned 64 KiB block targets is the recommended routine option.
The generated mixed fixture saved about 85.1%; this is not an app-wide storage
or real-user daily-volume claim. Whole-file binary packing achieved 88.6% on
that fixture with higher cost and worse corruption isolation.

The archive format under `tools/experiments/` is a trusted-fixture experiment,
not a production reader for arbitrary untrusted files. Live BBX files have not
been automatically compressed or replaced. Optional experiment dependencies
are separate from the main runtime requirements.

### Creation stamp / encryption

17 real cryptographic scenarios exercised Argon2id, AES-GCM authenticated headers
and independent Ed25519 signatures. Correct passwords including `A` and `cat`
restored exact generated data; edited/removed dates and damaged ciphertext were
rejected. Password knowledge permitted valid re-encryption with a new asserted
date; a separately trusted signing key blocked a different signer.

The single-envelope test is not a production encryption format. Production key
management, signature trust storage and block-level authenticated encryption are
not integrated. A signature authenticates the recorder's assertion; it cannot
prove the computer's clock was correct. The date is handled automatically, not
typed by the human as another authentication factor.

## Agreed design decisions to carry forward

1. Functionality, stability and truthful evidence come before cosmetic polish.
2. Useful local protections are worth building despite limited guarantees. Do
   not postpone everything until enterprise infrastructure is available.
3. Preserve independent products: PubCast records; Iteration Wallet owns its
   existing custody workflow. Reuse through a contract/adapter, not a competing
   authoritative vault or silent rewrite of frozen Wallet internals.
4. A dedicated **Blackbox vault** may reuse Wallet technologies with an explicit
   rollover/expiration policy. This must not weaken Wallet's no-delete law.
5. Blackbox archives have owner-variable capacity and age limits. 5 GB/six
   months are starting defaults, not proven optimal numbers. Expire eligible
   oldest completed archives when either bound requires it.
6. Flagged dates/date ranges protect the actual associated records in a
   **Never Delete** area. Store protection in custody metadata too. Compression,
   copying, relocation or settings changes must not silently unprotect them.
7. Explicit human action, with audit evidence, is required to remove protection.
8. Protected archives count toward the Blackbox allowance. If they fill it,
   expose the capacity problem and offer export or an increased allowance.
   Never silently delete protected records to make room.
9. Preserve original creation time separately from sealing, compression, import
   and export times. Changing packaging must not reset retention age.
10. Keep archive review outside the player menu. No ordinary gameplay route may
    browse, decode, delete or edit protected Blackbox records.
11. Preserve exact source messages and distinguish published bot coordination
    from inaccessible private model reasoning. Do not claim thoughts were read.
12. Owner authority differs from Host/guest authority. Preserve existing scopes,
    classifications, origins, custody and audit requirements.

## Suggested implementation sequence

### 1. Archive-aware readers and a versioned catalog

- Define a production segment header/manifest: format/key version, stable
  archive and origin IDs, original creation time, record/sequence range, first
  previous hash, last record hash, checksums, compression parameters and protection.
- Read both existing BBX and new segments in the offline decoder/inspector and
  replay delivery verification. Preserve old formats; avoid invalidating queued
  `ledger_sid` references or falsely declaring acknowledged evidence missing.
- Keep independent blocks individually verifiable/recoverable. Do not use the
  whole-payload encryption experiment as an undocumented substitute.
- Provide honest usage accounting separating active recording, completed event
  archives, protected archives, indexes and other stores.

### 2. Safe compression publication

- Close/rotate source segments without touching the live append journal.
- Write a temporary compressed artifact, flush/fsync, restore exact bytes,
  verify source SHA-256 and chain boundaries, and atomically publish catalog state.
- Resolve crashes before/after every publication stage; do not discard source
  while readers or recovery still depend on it. Old+compressed copies alone
  consume more storage, so net savings require a verified retention transition.
- Measure write latency, peak RAM and disk headroom on realistic workloads and
  actual target hardware before promising any default retention capacity.

### 3. Dedicated Blackbox vault policy and preservation

- Design an explicit adapter to existing Wallet custody mechanisms, keeping
  the Wallet product's no-delete/no-execute/human-gate rules unchanged.
- Add durable flagged-date/range metadata and a Never Delete workflow. Preserve
  whole relevant records, including boundary records when date ranges cross segments.
- Define trusted custody receipts for deliberate saves into Wallet or external
  exports. Verify the destination before marking preservation complete.
- Persist human-ceremony state before depending on it across restarts; the
  inspected Wallet ceremony ledger is currently in memory.

### 4. Retention, quota and replay as one lifecycle

- Implement eligibility previews before enabling deletion: age, protection,
  pending delivery, active recording, custody state and available space.
- Record durable compact expiration receipts with reason, policy revision,
  archive identity, dates/ranges, byte counts and integrity boundaries.
- Make replay understand intentional expiration so it neither recreates expired
  archives from retained chat nor misreports scheduled expiry as corruption.
- Retire related search entries and obsolete delivery snapshots consistently;
  retain the minimal deduplication/expiration evidence needed for truthful recovery.
- Do not delete original user chat merely because an event archive expires.
- Implement the owner settings UI outside ordinary player-menu review surfaces.

### 5. Practical signing, verification, search and backup

- Use one ordinary password for the human-facing unlock, with automatic header
  verification. Keep signing authority separate from that password.
- Sign locally at sealing; verify on open/export/retention decisions; run bounded
  periodic checks. Flag clock anomalies rather than treating local time as proof.
- Keep optional independently stored checkpoints for stronger detection when
  another device/storage location becomes available; recording remains local-first.
- Build a rebuildable SQLite contentless search index with record/archive
  references. A minimal capability test succeeded; full integration is pending.
- Use consistent SQLite backups and verify actual restores. No external sync,
  third-party messaging, account access or publishing is authorized by this package.

## Other confirmed or unverified limits

- Production studio 2.5D/director mix is not established as always-on PCM capture;
  legacy Control's capture path is not proof of every studio source being recorded.
- The recorded test clip verified generated audio/video durability. The user
  observed avatars did not move. Avatar animation was not certified by that test.
- A new source ZIP is not an executable installer. Installed Python/Node packages,
  Chromium binaries, live services, user accounts and optional model/render
  capabilities must be provided on the receiving machine.
- No physical power-loss/disk-full hardware test, long-duration production load
  trial, full Android device acceptance or complete repository-suite certification
  is implied by the selected test results.
- Existing Wallet implementation is not automatically an independent external
  trust anchor. Its inspected code/structural tests are not end-to-end custody
  or cryptographic-sealing certification.

## Evidence map

All referenced files are under `Program_Source/docs/testing/` in the ZIP:

- `LIVE_STUDIO_SETUP_2026-11-09.md`
- `BLACKBOX_INFRASTRUCTURE_2026-11-09.md`
- `BLACKBOX_BACKGROUND_EVENTS_2026-11-09.md`
- `BLACKBOX_FIVE_ROUNDS_2026-11-09.md`
- `BLACKBOX_CHAT_REPLAY_2026-11-09.md`
- `BLACKBOX_STORAGE_THREE_SOLUTIONS_2026-11-09.md`
- `blackbox-storage-three-way-results-2026-11-09.json`
- `BLACKBOX_DATE_BINDING_TEST_2026-11-09.md`
- `blackbox-date-binding-results-2026-11-09.json`
- `BLACKBOX_CONFIGURABLE_RETENTION_2026-11-09.md`

Historical selected runs (overlapping counts; do not add them): 76 foundation
regressions; 87 background-event tests; 112 five-round regressions plus 30 focused
recovery checks; 139 replay regressions plus 26 focused checks; 80 compression
benchmark cases and 63 selected tests; 17 date-binding scenarios and 42 selected
tests; 98 policy regressions plus 26 focused policy checks. Eight Wallet
structural checks passed. Full results and limitations live beside each claim.

The source package is pinned to its commit. Recent iterations are provided as
patches for provenance/review, not extra copies of private runtime state.
