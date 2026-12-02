# Audit scripts, 2026-12-01 (scratch tools, read-only)

Written to answer: which built modules does the running host actually load?

- reachable_from_main.py <repo root>: follows imports from main.py (static). Over-counts, because it also follows imports inside functions that may never run.
- who_references.py <repo root> <module names...>: lists which files mention each module (code, tools, tests, docs).
- loaded_at_boot.py: boots the real host in-process and writes the modules actually loaded to a json file. This is the one to trust. It hard-codes /tmp/peqwork paths for its output and needs editing for other machines.

Result on main-assembly cacba21 plus the PEQ watcher: 319 top-level modules, 248 loaded at boot, 49 not loaded (the rest the static count wrongly included).
