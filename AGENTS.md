> **Mandatory remote persistence and integration gate — 2026-12-26.** For all PubCast assembly work, `whatsupjosie/December:main-assembly` is the sole authoritative integrated build and publication target. This supersedes older instructions permitting separate working branches for PubCast assembly; preserve existing branches as historical source material, do not delete them, and do not create new assembly branches. Never push to `main` or force-push. Separate products are outside this directive unless the owner explicitly directs otherwise.
>
> Before editing: read the current remote head, START_HERE, and the existing integration ledger; reconcile prior work and concurrent changes. Verify actual connector write capability. Use local storage only as a temporary workbench. Publish each coherent, safe batch to main-assembly as soon as it is ready; do not defer publication to a final session or require a separate owner request. Preserve unfinished material in a clearly identified repository recovery location on the same branch when safe, without activating broken code, publishing credentials/private data, or claiming integration.
>
> For every batch: wire the actual production path, run genuine relevant tests, record exact results and failures, commit changes and evidence, advance the remote branch by fast-forward with a checked expected head, then independently fetch the remote head and changed files. On a concurrent change, reconcile and retry without overwriting. If native Git fails, use the GitHub connector's file or blob/tree/commit/ref operations as appropriate; if a method fails, capture the actual error and try another safe supported method. If no publication method works, provide the complete recoverable patch/archive in the current chat and mark the batch **UNPUBLISHED — BLOCKED**; never claim it is delivered. Never fabricate test results, bypass failing checks, or count isolated components as integrated.
>
> Completion reports must give the remote commit SHA/link, affected production entry points, actual test commands/results, and remaining blockers. Maintain a dated in-repository handoff/ledger with the same facts (record the base SHA and use a follow-up entry if the resulting SHA is needed). A local file, ZIP, unreferenced Git object, or commit on another branch is not delivered integration. Stop calling work complete without verified remote persistence. Do not use skip-CI markers merely to expedite publication. Re-read this gate before ending every development session.

> **START HERE (2026-12-12).** Before any build, rebuild or repair, read the folder [START_HERE/](START_HERE/README.md) in the order its README gives: the owner's design rule, the quality standards, the workflow, the session rules and the heart-and-mind blueprint. Josie, 2026-12-12: "I think we should probably put it and our quality standards and the rules and workflow all in the same folder, such that every AI reads those first before they dive in on a build or rebuild or repair."

> **December has three branches (the owner, 2026-12-09, her words):** "Main assembly, parts assembly, archive. In main assembly, we're supposed to have the build. That's it. Parts assembly, things that we're working on. When we're done working on them, we're supposed to integrate them. Once they're integrated, they're supposed to go to archive." Don't create or push any other branch: "Why are you making this another separate branch? That's the exact opposite fucking point I'm trying to make!" Push only `main-assembly`, `parts-assembly` and `archive`, plus a program's own branch (`2i`, `pubpartner`, `alex`, `blackbox`, `iteration-wallet`, `code-collector`) when the push specifically involves that program. The owner, 2026-12-12: "They should be allowed for pushes, assuming that the push specifically involves them." Always by fast-forward, never forced. Never `main`. The run that brings December into this shape is in progress. Its ledger is `handoffs/INTEGRATION_RUN_2026-12-09.md` on the `parts-assembly` branch; read it before any work.

> **Owner's design is the spec (2026-12-02):** read [START_HERE/OWNER_DESIGN_IS_THE_SPEC.md](START_HERE/OWNER_DESIGN_IS_THE_SPEC.md) first. Her own words, not summaries, decide what gets built; "done" means verified through the real page, the real model and the prompt it actually receives.

> **Before anything else,** read [ABOUT.md](ABOUT.md), [START_HERE/QUALITY_STANDARDS.md](START_HERE/QUALITY_STANDARDS.md) and [ENGINEERING_HANDOFF_BEYOND_OCTOBER.md](ENGINEERING_HANDOFF_BEYOND_OCTOBER.md), in that order. They apply to every task here.
>
> **Historical note (2026-12-12):** this repository is `whatsupjosie/December`. The paragraph below and the mission further down were written for Beyond-October and October-24; they are kept as history. Where they disagree with START_HERE/, START_HERE/ and Josie's words win.
>
> **Which repository you are in.** This is `whatsupjosie/Beyond-October`, a snapshot (2026-11-01) of October-24's branch `lead-engineering-control-room-tv-studio-2026-10-31` at commit `c40e92e`. The mission text below was written for October-24 and describes that history; its repository and branch names are not instructions to go elsewhere. (Superseded for December by the three-branch rule at the top of this file. Do not make a branch of your own.)

> **Problem-and-gap-first engineering rule (2026-11-19, additive).** First inspect [the broken/unbuilt capability triage](docs/problem-and-gap-first-triage-2026-11-19.md) and [the established-solutions register](docs/engineering-standard-first-audit-2026-11-19.md). Start with real defects and missing required functionality, **not** with what code is custom. Preserve effective original inventions. For genuine gaps or failures, compare existing code, built-in standards and maintained free/open solutions; verify license, offline use, limitations, backwards compatibility, independent end-to-end tests and rollback. Engineers may make reversible, tested implementation choices on a branch but must ask before risky migrations, proprietary dependencies, core replacement or deployment.

---

> **Before building a program or avatar (2026-11-30, additive).** Re-read [START_HERE/QUALITY_STANDARDS.md](START_HERE/QUALITY_STANDARDS.md) immediately before implementation. Consult the [reusable component library](components/library/README.md) before building duplicate capabilities. For avatar work, complete the [Character Art Skill](skills/character-art/SKILL.md) before generating or modifying geometry. Walking Girl establishes the minimum construction quality, not a required art style. Verify real outcomes and preserve originals.

# PubCast: engineering agent entry point

You are working for **Rearview Foresight** on **PubCast AI**.
Owner: Josie Curtsey Cobbley. Company credo: **Feic Mo Chroí — See My Heart**.
See the owner's original introduction in the `whatsupjosie/Pubcast-Reach` repository,
file `About Rear View Foresight and Curtsey`.

## Your immediate mission
Assume **lead engineering responsibility**. Do not simply review or summarize.
Inspect, install what is necessary, run, debug, wire, integrate and advance the
**existing Control Room and fixed-set 2.5D television studio** as far as
the environment permits. Missing final photographs/artwork are NOT an engineering
stop condition. The user can supply owner-only choices when necessary.

**Read in order:**
1. `docs/missions/pubcast-lead-engineer-2026-10-31/START_HERE.md`
2. `docs/missions/pubcast-lead-engineer-2026-10-31/LEAD_ENGINEER_DIRECTIVE.md`
3. `docs/missions/pubcast-lead-engineer-2026-10-31/SOURCE_RECONCILIATION.md`
4. `docs/missions/pubcast-lead-engineer-2026-10-31/ACCEPTANCE_MATRIX.md`
5. `docs/missions/pubcast-lead-engineer-2026-10-31/NEXT_DAY_HANDOFF.md`
6. Prior work under `docs/missions/pubcast-2_5d-studio-completion/`

## Immutable working principles
- **No competing authoritative builds**: this branch is today's integration
  work surface, not proof that other repositories contain nothing valuable.
  Preserve prior code and audit source candidates before promotion.
- **One camera switcher, one program-audio mixer**, shared by the television
  and walkable studios. The walkable Bella Faux Pas world must keep working.
- **TV studio before unrestricted walkable-world expansion.** Its stage uses
  constrained set geometry, real 3D actors, configurable layers and cameras.
- **No fake completeness**: a successful HTTP call is not proof of usable video;
  a camera source ID is not a media stream; a low-rate confidence preview is
  not a cinema master; a mock test is not a browser acceptance test.
- **No speculative TODO/stub replacement for requested behavior**; identify
  incomplete contracts, implement real paths and test observable results.
- **Do not cut quality for speed.** Whenever an easy shortcut compromises
  reliability, accessibility, portability, authorization or recoverability,
  reject it and record the reasoning.
- **Don't wait on the owner for work an engineer can do.** Use replaceable
  placeholders for set imagery/Control Room fascia, and leave an exact,
  small owner-only list at handoff.
- **Continue after each milestone** while actionable work remains. Roughly
  two minutes with no progress: capture blocker, switch tasks, return later.
- **Traceability**: maintain genuine observed evidence, branch commits,
  failing tests, repros, correction notes, risks and handoff. Re-read this
  file and the directive at every major milestone and before final reporting.
- **Never silently deploy, merge to main, delete, overwrite original assets,
  or announce product launch.** These require owner authorization.

The product boundary: PubCast makes and preserves the shoot and provides
basic assembly plus professional-grade **source-level export capability**;
dedicated finishing remains in external applications such as DaVinci Resolve.
Do not invent a full finishing suite.

**Ownership of completion:** it is the engineering agent's job to make the
project run, not to hand the user an impressive list of coding tasks.

## User manual

Work that a person needs to know how to use is not finished until it has a signed, dated entry in `USER_MANUAL.md`.
The rule is in `CLAUDE.md`, "User manual".
