# Shared storage and recovery standard

Status: binding design requirements; not a replacement engine installed by this commit.

- Dirty work autosaves about every five minutes by default (configurable); do not write unchanged work. Recovery is always separate from the official file. Atomic snapshot writes preserve the previous valid recovery if a write fails.
- Scope recovery by document/destination, verified user and editing session; prevent concurrent edits from silently overwriting one another.
- Explicit Save flushes pending edits, validates recovery and atomically promotes a copy to the official destination. Mark saved only on success. Detect external revision conflicts; edits occurring during a save remain dirty.
- Save As creates a separate file/avatar only when filename or destination changes. Same destination is ordinary explicit save with conflict/overwrite handling. Display name does not itself establish file identity.
- Restore recovers into working copy, never directly over official data. Offer recover, discard or continue from official. Retain undo/redo. Support malformed experiments with crash isolation and explicit retention.
- Expire abandoned temporary recovery under configurable policy; never expire active or explicitly retained work. Cleanup must not touch official files. Make recovery discoverable.
- Offline-first, with explicit disk-full, permission, write and conflict errors. Continuous recording, conversation history and memory databases may need immediate durability, not the five-minute editable-work cadence.
- Audit existing storage owners before adoption. Require actual crash/restart, failure, concurrency, save/save-as, retention, offline and application-specific tests. Do not create a second authority.
