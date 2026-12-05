## Original design and source provenance


### `handoffs/DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md`

Ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935` · blob: `a0aca730d0cad99d5c6600ac64d61944accc4e86` · terminal newline: yes

```markdown
# December 3 design handoff — Director, Set Grids and The Drone

Status: **design decisions captured; isolated camera prototype authored, not tested or installed**. This is a durable production-architecture handoff, not an installation certificate.

## Session decision log (in order)
1. Camera Engine v2, recovered from pre-dec 613792a in parts-assembly, is an optional automated camera operator, not a replacement for CameraManager, the director, switcher or capture. Manual human and automated operators coexist; automated supplemental coverage is useful even with a human primary camera.
2. Harden the recovered engine without losing its distinctive capabilities. Preserve independent shot intent, resolver, tracker, queue, scene awareness and fallback. Research cinematography and autonomous virtual cameras. Python orchestration and existing Rust geometry/renderer where profiling justifies it is a provisional engineering choice, not a mandated rewrite.
3. Stationary PTZ restraint: lock XYZ and roll; pan, tilt and zoom remain available. Separately authorize mobile virtual equipment. Creative styles: slow deliberate, smooth, whip, shaky; close/mid/wide framing lock; visible zoom on/off; rapid unexposed acquisition vs artful visible movement, including synchronized pan/tilt/zoom. Off Program does not necessarily mean off recording.
4. Teach camera shot vocabulary: framing size, singles, two-shots, three-shots and group arrangements; perspective, motion and cinematic purpose. Study aerial photography; The Drone is the proposed virtual mobile operator. Full 3D trajectories, composition and constraints must be solved together; 2.5D sets have restricted viewpoints.
5. Use authoritative performer timeline when available. Free roam/live performance uses observation and prediction; authored route grants future coordinate/pose lookup at matching production clock, with deviation fallback. Full rehearsal, not just short anticipation, is the desired destination.
6. Director assigns subjects and intended shots; Drone retrieves performer appearance, live state, dimensions, wardrobe, lighting/material data, set geometry, performance mode, timeline and crew assignments; proposes flight path, measured distance, timed required and extra coverage, unresolved compromises. Director approves exact revision, runs a pass, reviews footage, requests corrections, repeats. Retain plan/footage/review and feedback. Seconds-level proposal is a target, not measured. White balance follows illumination; skin and wardrobe inform faithful exposure and contrast.
7. No-go zones and permissions: distinguish no entry, no operate, no shoot from, no deliberate shooting of contents, strict exclusion from frame, and positive operating areas. Do-not-film register is scoped independently of role; director/crew not default subjects, special authorized BTS assignment possible. Camera crew shares routes, reservations, assignments, viewing angles and shot timing; avoid occlusion, collisions and redundant angles without banning complementary coverage.
8. Director owns the spatial editor; square grid, adjustable pie/sector grid and custom shapes can coexist. Arbitrary angular exclusions, 180-degree continuity line, 360-degree shoot with e.g. 40-degree crew wedge, configurable floor/ceiling and time. Apply individual and group rules to real/digital performers, cameras and crew. Real humans receive instructions, not physical enforcement; authorized digital movement controllers enforce virtual constraints. One world, separate departmental views.
9. Set Grids permanent Control Room tool: **Performers, Cameras, Crew, Set, Lighting, Special**. Lighting explicitly retained as first-class grid after discussion (dynamic illumination and technician workflow differ from set geometry). Overlay any layers; use canonical scene coordinates/timeline. Contextual menus on participant/equipment (including clicking Drone) surface those exact same settings, scoped by permission. Not competing stores.
10. Shooting day is explicitly activated, distinct from ordinary PubWorld, set testing, rehearsal and individual takes. Signed-in director of record has delegated on-set authority through between-take pauses; owner/host retain ultimate authority. On-set moderation, mute, boot/removal, security escalation, time-limited freeze and Ghost Control (virtual staging override/authorized avatar repositioning) are proposed. Visible reversible, audited, bounded, participant exit preserved; restore temporary control on wrap/revocation/expiry. No hidden impersonation or physical human control. Existing governance and host controls are foundation, not to be bypassed.
11. **Next design session: director's complete powers and abilities.** User noted ordinary user and director controls are similar; Control Room exposes considerably more buttons. Treat this as one common control vocabulary with role/scope-gated capabilities and presentation, not duplicated implementations. The full director authority matrix is not decided. Do not conflate the current speaker-driven AutonomousDirector with human director-of-record or assume an AI director receives every human power.

## Verified existing code anchors (read Dec 3; main and main-assembly main.py and director_engine.py blobs match, not proof entire branches match)
- `main.py`: mounts GovernanceEngine/router, HostControl router, PubWorld private room callbacks, stage service, switcher and AutonomousDirector; production state broadcasts, timeline handlers for camera, lighting and record; /director-console and /director-switcher pages. Inspect existing production state and timeline before adding any lifecycle/clock.
- `modules/director_engine.py`: AutonomousDirector speaker/activity-based switch decisions, manual_cut and sync from CameraManager. This is not a complete director authority system.
- `modules/cameras.py`: canonical source registry and update_pose, Program/Preview/take events. Keep canonical.
- `modules/host_control.py`: existing possess/release/drive/timeout methods and router; pending controls and room-change callbacks. Audit current role restrictions and notice/consent handling before delegated use. Do not copy or bypass.
- `modules/governance.py`: freeze/unfreeze, mute/unmute, bans, consent and audit; `modules/governance_routes.py`, `modules/route_security.py`, `modules/governance_waiting_room.py`: existing security/role/admission surfaces. Check actual server enforcement and room scoping.
- `modules/pubworld_stage/stage_service.py`: scene loading/saving, actor upsert/removal, state/events. Candidate source for live scene/actor state, not yet verified as complete canonical spatial geometry.
- `static/control.html`: Director Dock and stations; `static/director_switcher.html`: switcher; `static/world_walk.html`: on-set controls including possession notice references; `static/mini_console.html`, `static/mini_console.js`, `static/world_walk_miniconsole.js`: existing on-set mini console, documented in `handoffs/installed/MINI_CONSOLE_INSTALLED_2026-11-29.md`. Installed dock handoff: `handoffs/installed/DIRECTOR_DOCK_INSTALLED_2026-11-29.md`. Their historical browser test results are not evidence that new features work.
- `modules/capture.py`: recording/capture; never infer whether a camera's footage is unexposed from Program/Preview alone.

## Save/commit topology
This handoff lives under `handoffs/` on main-assembly so the production work is discoverable independently of the experimental camera branch. Documentation only; no runtime code, main promotion, merge, or ref movement requested.
Working branch: [camera-operator-hardening-2026-12-03](https://github.com/whatsupjosie/December/tree/camera-operator-hardening-2026-12-03), created from parts-assembly. Detailed records there:
- [CAMERA_OPERATOR_HARDENING.md](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/CAMERA_OPERATOR_HARDENING.md): implementation changes and outstanding gates.
- [CAMERA_CINEMATOGRAPHY_CURRICULUM.md](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/CAMERA_CINEMATOGRAPHY_CURRICULUM.md): vocabulary, research, training, virtual rig concepts.
- [DRONE_DIRECTOR_WORKFLOW.md](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/DRONE_DIRECTOR_WORKFLOW.md): detailed contracts, approvals, crew coordination, restrictions, Set Grids, shooting day, contextual menus.
- `modules/camera_engine.py`, `modules/autonomous_camera_operator.py`, `tests/test_autonomous_camera_operator_hardening.py`: prototype code and 20 authored regressions. None executed in this session. No startup mount. Do not merge whole parts-derived branch into main; selectively port reviewed changes to a branch based on current main-assembly/main as appropriate after confirming current tips and user integration intent. Keep original recovered files as provenance.
- parts-assembly PARTS.md should record decision resolved (supplemental operator) but status still parked/unverified; do not mark installed. Parts-Live-Archive only after verified install under established workflow.

## Proposed future ownership (not finalized file names)
- Production session / director-of-record: existing production state + governance/security/host control; scoped authorization and lifecycle. Audit first, build one server authority.
- Shared spatial data and policy: canonical scene/set and participant registry, with versioned regions, axes, routes, permissions and timeline. Director-owned editing and reusable participant contextual settings; individual consumers read the same data.
- UI: Control Room Set Grids and Director controls; PubWorld contextual menus and mini console for scoped on-set access. Common actions have one backend authorization and consistent UI semantics. Director can act in world or Control Room, not just from a separate page.
- Camera operator: opt-in adapter consumes canonical camera manager and scene/timeline snapshots, never owns Program/Preview, recording or actor playback. Virtual flight planner and approval separate from motion controller.
- Lighting: dedicated tab consumes canonical lighting controls/cues and renderer data; avoid new shadow lighting state.
- Review/training: recording references and plan revisions linked to existing production audit/Blackbox; preserve director corrections without claiming trained weights.

## Resume order
A. Discuss comprehensive director powers (creative, operational, interpersonal/on-set, equipment, production/recording, delegated security; proposed discussion buckets only). Identify what ordinary users already have, what owner/host retain, which powers are scoped to shooting day, what AI director may exercise and where approval is required. Audit existing control/action routes and UI before selecting exact additional modules.
B. Execute 20 focused camera tests, fix defects, prove adapter against real CameraManager and renderer; test manual takeover, exposure protection, authored track and 30-minute endurance on target Windows/offline. No claim of verified functionality yet.
C. Design/implement shared spatial policy and production authority using existing systems; editor and enforcement must be tested together. Add Drone full-horizon proposal/approval and virtual mobility only with verified geometry, route/exposure permissions and crew coordination.
D. Integration via isolated review branch and explicit validation; record installed handoff only once proven.

Open decisions: complete director capability matrix, precise authorization/consent rules, production lifecycle mapping, canonical data interfaces, UI placement beyond specified Set Grids and contextual menus, physical/virtual rig distinctions, and validation budgets. Avoid treating suggested implementation details as user-approved final design.

## Follow-on decision — production roles are permission bundles
User direction: treat director capabilities and other crew capabilities as individual permissions. A named role supplies a default permission bundle; a formal shooting day activates the appointed director's scoped production bundle. Owner/host retain higher studio authority. A social event need not have a director; a host may delegate individual capabilities to an event organizer without creating a permanent Party Planner role.

Required production roles: Director, Assistant Director, Control Room Crew, On-Set Crew, Standard Crew. Owner and Host retain their existing studio roles. Standard Crew may work in workshop/construction/preparation and does not automatically need access to the active set or Control Room. Crew types are functional assignments, not necessarily a single linear rank. Permit a person to hold multiple appropriate scoped assignments when authorized. Performers remain a separate participant assignment; do not equate performer status with crew permission.

Proposed authorization model for next discussion: named capabilities, default role bundles, explicit session/room/equipment scope, individual delegation, expiry/revocation, server-side authorization, and visible effective permissions. Keep access (enter set/control room), equipment operation, production decisions, editing spatial/lighting policy, and moderation as separate permissions. Director gets the approved default on appointment for shooting day; assistant director receives a separate default, not automatically all director powers. Existing owner/host authorization and participant consent/exit protections still apply. Delegation cannot exceed grantor authority or bypass hard exclusions. No grant of new live privileges until the default matrix is agreed, canonical security interfaces audited, and lifecycle/revocation tested. Exact bundles and inheritance remain open decisions.

UI principle: familiar user controls with extra role-authorized buttons in Control Room and contextual menus. UI visibility is not an authorization boundary. No separate security implementation for each role.

## Follow-on decision — Slate Control permission
User direction: Director and Assistant Director receive Slate Control by default; other participants do not unless specifically delegated (e.g. designated slate operator). Much of the slate should be automated; no requirement for a physical chalkboard. Proposed implementation: distinguish read-only slate display from authorized scene/shot/take edits, slate trigger and optional visible/audible sync marker. Populate production ID/date, authoritative timecode, recording/camera IDs and take duration automatically; manual override and take disposition/notes subject to permission. Action/cut, record start/stop and take acceptance may be separate capabilities; slate delegation must not implicitly grant all of them. Link canonical recording IDs, production timeline, editing and audit; never create competing clocks or overwrite prior take metadata silently. Inspect the existing slate launcher and recording integration before deciding module names or building replacement controls. Exact slate fields, defaults and UI remain proposed; no runtime permission changes.


## Follow-on clarification — mobility is selectable
User explicitly confirmed stationary PTZ is only a mode. The autonomous camera operator must be capable of ground travel and aerial virtual movement, with independent aiming/lens operation. Operator intelligence/specialization and rig mobility are separate settings. Stationary is not the final product scope; existing stationary adapter is a development limitation. Ground and aerial execution require canonical pose authority, verified spatial/renderer constraints and manual override before activation. See [Reality Operator roadmap](REALITY_OPERATOR_ROADMAP_2026-12-03.md).

## Cross-system handoff
The current December 3 architecture is consolidated in [PubCast Cross-System Design](PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). It links this subsystem to the Cricket Corps/Cadets, independent AI performers, the offline manual, Jeremy Cricket second-line operational coordination and Jeeves maintenance. Preserve this detailed subsystem record and consult the consolidated handoff for later clarifications and cross-system implementation dependencies. This reference does not change runtime behavior.
```

### `handoffs/PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md`

Ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935` · blob: `4162681764c803e4d1c63af5583ca6f9b9e5694c` · terminal newline: yes

```markdown
# PubCast — cross-system production intelligence handoff
**Date:** 2026-12-03. **Status:** consolidated design decisions and engineering handoff; not an installation or test certificate. Preserve existing programs and historical documentation. Earlier decisions remain valid except where later user clarifications explicitly supersede them. This is the cross-system entry point, not a replacement for the detailed subsystem records.

## 1. Shared architecture and authority

The studio should support a single human producing a film or show, a full human crew, or any authorized mix of humans and AI. Extend existing systems rather than duplicate them. Keep equipment, state, permissions, recording, clocks, and scene geometry canonical. Give intelligence access to the existing equipment interfaces and system knowledge instead of creating a second studio.

**Cricket Corps:** Conscience/Communicator Crickets assist independent human and AI participants. The participant or AI actor remains a distinct intelligence; its Cricket is the liaison. Preserve existing authorized requested-action capabilities. Background extras controlled by an independent AI do not each need a personal Cricket. **Cricket Cadet** is the operational designation for a deployed bot, not a replacement of the word bot or a separate mandatory model. Qualifications, assignments and permissions are distinct. AI performers have their own character appearance, role, voice, script/blocking, and Cricket; they share the consultation network with equipment Cadets. Optional visual Cricket squads are presentation only; logical plurality may share inference infrastructure.

**Authority and communication:** individual Crickets/Cadets report to Jeremy Cricket; Jeremy Cricket reports to Jeremy; Jeremy reports to Pub Manager; ultimately all serve the user. Do not turn this into a compulsory per-frame call chain. Preserve existing authorized direct channels, urgent bypasses, direct-to-Jeremy session authorization and owner/host access.

- Individual Crickets are first-line support: consult the manual, inspect permitted state, guide the participant, resolve routine matters within existing grants, raise maintenance flags and escalate unresolved problems.
- Jeremy Cricket is the collective interface, filter, funnel, prioritizer and first cross-Cricket pattern recognizer. **Later clarification supersedes dispatcher-only design:** he is also second-line operational support, using broader authorized observations and the same manual to select established remedies, coordinate authorized executors, redirect investigations and verify outcomes. He may develop theories for further investigation, but must distinguish hypothesis from verified cause. Do not give him blanket executive authority.
- Department heads and appropriate AI specialists handle specialized technical/creative questions; Jeremy handles executive, novel and cross-system decisions beyond established operational scope. Escalations should contain evidence, attempted remedies, outcomes and uncertainty, not merely an uninvestigated question.
- Pub Manager retains management authority accountable to the user. Director's creative, operational and on-set authority is separately delegated for the production; owner/host retain higher studio authority.

## 2. One manual, two offline representations

The plain-English human manual is canonical documentation. Its machine-optimized representation is a derived translation/index, not independently authoritative. Both are installed and usable offline. Every Cricket has baseline manual access. Routine lookup does not require a high-level model or internet. Proposed index: stable procedure IDs, aliases, subsystem/equipment, compatible versions, prerequisites, permission requirements, typed inputs, steps, verified action IDs, expected outputs, verification, errors, recovery and escalation, with source revision references. Human edition prioritizes plain language and may include examples, tutorials and screenshots.

The manual is itself a system, maintained using the same engineering cycle as everything else: study, investigate, propose, test, implement, use the established standard until evidence supports a better one. Discoveries may originate in either representation, from people, agents, tests or runtime observations. Verify actual behavior and intended requirements, correct all affected representations, synchronize, test and record evidence. Do not silently document a bug as intended behavior. Manual access is not execution authority. Exact data format, generation and indexing tools remain implementation choices.

## 3. Jeeves, maintenance, and incident coordination

Preserve original Jeeves housekeeping and communication-health intent, pending recovery of exact earlier implementation. Reuse existing health infrastructure (IRM, Switchblade Governor, relevant Twin Engine/bridge status, Blackbox archive policy) rather than introduce a competing monitor. Distinguish earlier analytical/creative AI twin pathways from the renderer/bridge Twin Engine Service; do not redefine Repeat's duties without source recovery.

A Cricket's maintenance flag is visible to Jeeves immediately; a corresponding report reaches Jeremy Cricket in parallel. Jeeves inspects symptoms, gathers evidence and performs already-authorized housekeeping/maintenance; Jeremy Cricket correlates reports, forms and tests theories via investigations, selects documented solutions where appropriate, and can redirect Jeeves to a suspected common dependency. Jeremy or authorized department heads can also redirect. Shared incident identifiers, correlated evidence, deduplicated flags, current assignment/priority and revision, safe handoff/checkpoints, and response correlation are proposed implementation contracts. Diagnostic routing is not unrestricted repair authority. Avoid concurrent duplicate repairs, restart storms, deletion of active/protected files, or exposure of private context. Respect retention policy, ownership/liveness checks, evidence holds, audit and recovery safeguards. Verify all original affected symptoms before closing the incident. Escalate when knowledge or authority is exhausted.

## 4. Cameras, cinematography and operator intelligence

Recovered Camera Engine v2 is a supplemental automated operator, not a replacement for canonical CameraManager, renderer, switcher, director, capture or manual camera operation. Manual and AI operators coexist. One operator intelligence can be assigned distinct rig mobility modes: stationary PTZ (XYZ and roll locked), ground-mobile and aerial are required; rail/track and locked-off are additional proposed configurations. Keep rig mobility independent of shooting assignment (coverage, authored/scripted, unscripted/reality, interviews). These are capabilities of the same Camera Cadet/operator, not separate products. Motion, aiming, zoom and framing coordinate through canonical pose authority; permission and manual takeover are separate from advice.

Preserve deliberate/slow, smooth, whip and bounded shaky creative styles; close/mid/wide locks; visible zoom on/off; rapid off-output acquisition vs coordinated visible movement. Off Program alone does not mean unexposed: other recording and output routes matter. Use actual projection, landmarks, occlusion and renderer truth rather than assume a metadata report proves the image. Teach composable shot sizes, singles, two-shots, three-shots/group compositions, continuity, camera movement, aerial vocabulary and creative intent. Preserve distinctive engine capabilities. Python coordination and existing Rust where profiling justifies it are provisional choices, not rewrite mandates.

For authored performances the operator can query exact authorized future track coordinates and revision/clock, plan full coverage and anticipate a cue (e.g., widen and maintain half-second lead before performer turns and runs). For free performance use live observation, prediction and replanning, with explicit fallback on stale/deviating tracks. High-level Jeremy consultation supplies strategic guidance and context when needed; continuous motion remains local/deterministic. Preserve offline operation.

**The Drone:** aerial configuration of the same Camera Cadet/operator, not a separate intelligence or product. Director assigns subject(s), shots, production restrictions and rig capabilities. Retrieve performer profile, bounds/landmarks, wardrobe, illumination/material data, authorized live state or authored timeline, set geometry and other camera assignments/routes. Propose timed required/extra coverage, path, distance, transitions, tradeoffs and unmet requirements; exact revision must be approved before a pass. Review actual footage with timecodes, record corrections, revise and repeat. Preserve plans, evidence and review. Seconds-level proposal is a goal, not a measured result. Exposure/white balance use actual illumination and rendered appearance. Verify virtual geometry and 2.5D viewpoint limits.

**Unscripted/reality cinematography:** a shooting assignment and professional knowledge domain for the same Camera Cadet, not a separately named operator or product. Use the shared operator/Cadet/Cricket infrastructure to cover unscripted authorized virtual performances and approved production feeds. Production briefing, assigned principal/cast, story context, conversational events, complementary coverage and editorial judgment. Follow/lead, establish, two-shot, reaction, insert, hold, transition; know when not to move. Production notebook links factual events and suggestions to verified media ranges; no fabricated dialogue, hidden-motive inference, manufactured conflict or private care/Cricket data repurposing. Continuous authorized capture and coverage, editing and rough assembly must survive missed cues. No real-world covert following or private surveillance. Human editorial acceptance remains separate.

### Camera Cadet professional knowledge and EQ consultation (user clarification)
The earlier Reality Operator label was an assistant-created roadmap title, not a user-approved separate product. Treat that roadmap and the cinematography curriculum as sources of Camera Cadet professional knowledge, including unscripted visual storytelling, performance context, composition, motion, editorial evidence and reaction shots. Camera operator and Drone are one system with selectable rig mobility. Every Camera Cadet needs the universal offline manual plus access to its specialist knowledge and the appropriate consultation pathways. Train/program the local operator for repeatable camera mechanics, shot grammar, and contextual selection; do not require an executive model in its motion loop.

The user explicitly identifies the EQ systems and ultimately Alex as a relevant consultation pathway for emotional judgment in camera work. A Cadet can request production-scoped interpretation of a scene or performance moment, directly through an authorized specialist route or via the Cricket consultation infrastructure when necessary. Alex/EQ supplies contextual emotional interpretation, with evidence and uncertainty; the Cadet translates that into a proposed or locally authorized framing, reaction shot, hold, movement or other cinematographic decision, subject to director intent, coverage, consent, spatial rules and camera authority. This is emotional storytelling guidance, not a grant to access private personal/therapy/Cricket memory or a claim to know unexpressed feelings. Use observable or explicitly authored/authorized performance signals; preserve human and AI performer boundaries. Advice is not a Program cut or an automatic execution grant. Fall back to ordinary camera coverage when EQ is unavailable or uncertain. Existing EQ/Alex interfaces and allowed production data need source audit; no new route, training corpus or runtime integration is established by this documentation.

## 5. Director, Set Grids and production permissions

Director owns common spatial policy/editor, not camera-specific duplicate data. Square grid, pie/sector grid and custom shapes; independently configurable positive operating areas, no entry, no operate, no shoot from, no shooting in/at a location and strict exclusion from frame. Adjustable continuity line/180-degree rule or 360-degree shoot with excluded wedge; scope to participants, groups, roles, altitude and time. Other camera paths, frusta, assignments, reserved space and shared coverage avoid physical/visual interference and redundant views. Consent and do-not-film rules independently enforced; special authorized BTS assignment is an exception, not default.

Set Grids tabs: **Performers, Cameras, Crew, Set, Lighting, Special.** Shared scene coordinates and timeline; overlay views. Lighting first-class (fixtures, direction, coverage, cues, intensity/color and shadows/spill where verified). Director's Control Room settings and scoped participant/equipment contextual menus, including Drone, address the same canonical state. Real humans receive instructions and cues, not physical enforcement; virtual movement is enforced only through authorized controllers.

Roles are bundles of individually assignable permissions, not inflexible ranks: Director, Assistant Director, Control Room Crew, On-Set Crew, Standard Crew. Performers separate. Standard Crew does not automatically receive access to active set/Control Room. Owner/host higher authority. Formal shooting-day appointment activates scoped director permissions, including between-take periods; ordinary social events need no director but can receive individually delegated capabilities. Director of record has delegated operational and on-set moderation authority: mute, remove/boot, security escalation, bounded visible reversible freeze/Ghost Control for authorized virtual staging/repositioning, audited and expiring with revocation/wrap; no hidden impersonation or forced retention. Participant exit remains available. AI director does not automatically inherit human authority. Common control vocabulary; Control Room exposes more permission-gated controls.

Slate Control by default belongs to Director and Assistant Director, others only by delegation. Automated digital take metadata and optional visible/audible sync. Read slate, edit/trigger slate, action/cut, recording and take disposition are distinct capabilities. Use canonical recording IDs and clocks, not competing authorities. Complete permission matrix and lifecycle enforcement remain open.

## 6. Existing infrastructure and actual gaps

Source-inspected anchors: CameraManager, production_routes, studio_console_actions, recording, recording_pipeline, performance_capture, timeline, studio_slate, director_engine, governance/host_control, stage, locomotion, VisionCameraBot, BotManager, RoomConductor, CricketKeeper, SystemMemory, InferenceManager, Pub Manager authority, IRM, Switchblade, Twin Engine and Blackbox. Preserve current audio/lighting/capture/performer services and native action registry. Use actual authorized studio action sink including recording lifecycle; do not grant model-generated prose execution authority. No new parallel registry, clock or memory store.

Known gaps from source audit: stage performance frames include normalized 2D positions rather than calibrated 3D; VisionCameraBot projection ignores camera rotation and reports zero occlusion; current EDL export repeats identical boundary timecodes; no verified continuous diarized transcript, full rendered coverage or integrated reactive mobile camera operation. Preserve existing speaker-switching behavior; add opt-in production-aware decision policy. Repair projection/occlusion and EDL against actual artifacts before depending on them. Recording reliability and AV sync need measured end-to-end proof on target hardware. Separate private personal, character and production contexts.

## 7. Implementation ledger and resume order

- Camera work: isolated parts-derived branch [camera-operator-hardening-2026-12-03](https://github.com/whatsupjosie/December/tree/camera-operator-hardening-2026-12-03). Authored stationary PTZ adapter, styles, ownership checks, authored lookahead and provisional virtual route geometry. Current adapter remains stationary-only: actual ground/aerial execution, full rig clearance, composition and approval integration are outstanding. 25 operator cases authored/unverified; planner document records 14/14 focused cases passed, not proof of renderer or studio integration. No new test run performed during this consolidation.
- Cricket work: isolated main-assembly-based branch [cricket-network-2026-12-03](https://github.com/whatsupjosie/December/tree/cricket-network-2026-12-03). Initial shared consultation/action-handoff facade and 15 authored tests, not verified or mounted. Complete manual/index, canonical binding and authorized dispatch, Jeremy Cricket priority/correlation/second-line resolution, incident flags, Jeeves maintenance integration and performer/Cadet wiring remain to implement. Keyword search returned no matches despite known files; imports and named source retrieval provided the audit, not an exhaustive historical repository recovery.
- Director/Camera Cadet (including Drone and unscripted coverage)/Set Grids: decisions and contracts documented; full policy, UI and execution integration not verified. Existing control and capture features are not to be removed.
- Resume: audit actual branch tips and recover pertinent existing Cricket/Jeeves/Repeat and control paths; prove canonical camera and Cricket unit tests; repair renderer projection and EDL; define shared session/permission, observation, incident and action contracts; implement offline manual and consultation; implement second-line coordination and Jeeves; integrate human/AI operator and performer assignments, director policy/Set Grids and authorized mobility; verify 30-minute actual media, offline behavior, permission revocation, manual takeover, recovery and editor usefulness. Sequence by dependencies, not arbitrary feature silos. No production merge/activation until explicit review and acceptance. Detailed source links below.

## 8. Detailed records — retain and consult

- [Director, Drone, Set Grids, roles and slate](DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md)
- [Camera Cadet unscripted-coverage knowledge and source gaps (historical Reality Operator filename)](REALITY_OPERATOR_ROADMAP_2026-12-03.md)
- [Cricket Corps network, manual, Jeremy Cricket and Jeeves decision history](https://github.com/whatsupjosie/December/blob/cricket-network-2026-12-03/handoffs/CRICKET_CORPS_NETWORK_2026-12-03.md)
- [Camera operator code and verification ledger](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/CAMERA_OPERATOR_HARDENING.md)
- [Drone workflow and production contracts](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/DRONE_DIRECTOR_WORKFLOW.md)
- [Cinematography curriculum](https://github.com/whatsupjosie/December/blob/camera-operator-hardening-2026-12-03/CAMERA_CINEMATOGRAPHY_CURRICULUM.md)
- Historical Cricket Library specifications dated September 22 remain unchanged; prior conceptual decisions and implementations must be reconciled rather than erased.

This handoff changes documentation only. It does not grant privileges, install a service, move runtime code between branches, or certify the studio ready.

## Integration principle and Alex's specialist boundary (user clarification)
Many required capabilities already exist but are not yet connected, either because integration remains unfinished or because new relationships between existing systems have only now become apparent. Inventory and verify each capability and connection separately: existing and connected, existing but disconnected, existing with newly recognized reuse potential, or genuinely missing. Do not equate source presence with working integration. Prefer exposing existing specialist capabilities through authorized native interfaces over expanding or duplicating the specialist's remit.
Alex is consulted on matters of the heart, consistent with her original EQ purpose. She is not a camera adviser, shot selector or cinematographer. She provides emotional understanding/teaching and appropriately scoped interpretation; the Camera Cadet independently applies cinematographic expertise to decide what that understanding means for its assignment. Preserve Alex's existing role and privacy boundaries, the director's creative authority, and the Cadet's authorized operational role. The new relationship is a consultation connection, not a new Alex specialty. No runtime changes or interface verification implied.
```

### `handoffs/REALITY_OPERATOR_ROADMAP_2026-12-03.md`

Ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935` · blob: `047cbfde26e801a844169d0b0816f6bdb70d2a1e` · terminal newline: yes

```markdown
# Reality Operator — gap audit and durable engineering roadmap (2026-12-03)

Status: proposed architecture, source-inspection findings, not a runtime implementation or test result. Scope: authorized PubWorld virtual production, consenting real performers through explicitly approved production feeds. No real-world covert following, private-room surveillance, or general-purpose personal monitoring. See [Director and Drone design handoff](DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md), and isolated camera prototype branch camera-operator-hardening-2026-12-03.

## Goal
Director assigns principal performer, cast, style, episode context, recording scope, and filming permissions. Reality Operator follows unscripted action in the authorized set, chooses useful shots, coordinates coverage and generates an evidence-linked editor notebook. Same CameraManager, renderer, capture and director controls as other operators; specialize decision policy, not registry. Drone is a rig/mobility capability, Reality Operator is a shooting/intelligence specialization; combinations possible. Manual human operators remain peers. Do not manufacture drama, infer hidden motives, or treat performer distress as a recording mandate.

## Source audit (main-assembly, inspected Dec 3)
- modules/performance_capture.py: PerformanceAuthority publishes latest stage and records changes; PerformerFrame position is normalized 2D stage picture, NOT calibrated 3D XYZ. runtime/spine/performers/locomotion.py and main.py PerformerRegistry/AnimationAuthority are possible 3D providers; verify actual source IDs/transforms and update clock before integration. No invented depth.
- modules/pubcast_vision_integration.py: VisionCameraBot world_to_screen uses raw world deltas and angular division without applying camera rotation; capture_visible_objects tests object centers and sets occlusion_factor=0.0; get_best_camera picks most visible avatars, or first camera if none marked good. Frame report is metadata, not proof of actual rendered footage. Fix common projection and visibility contract rather than add another incompatible approximation. Use renderer-matched camera matrices, near/far and aspect, projected bounds/landmarks and verified depth/object-ID coverage when available. Unknown visibility stays unknown.
- modules/director_engine.py: AutonomousDirector.evaluate uses hard-coded anchor_a/anchor_b/guest energy, hysteresis/minimum hold and wide on overlap. Useful stability baseline, not general multi-participant narrative decision engine. Preserve existing behavior; add opt-in production-aware candidate scoring, subject identity and event input.
- modules/speech_routes.py exposes STT/TTS request APIs; continuous diarized low-latency transcript integration not proved. Verify audio routing, timestamps, identity and permitted sources. Prefer known per-performer stems/identity over guessed diarization. Alex/EQ infrastructure exists (modules/eq_monitoring_recorder.py), but private care/EQ records must not be repurposed; only independently authorized production-specific cues with uncertainty. Do not optimize for distress or infer facts from affect estimates.
- modules/recording.py: RecordingService validates recording mode/source list, privacy policy, artifact metadata and markers (wall-clock timestamp). modules/recording_pipeline.py has event, chat, camera-switch and marker records. export_edl currently emits identical in/out timecodes for each switch (zero-duration edits), assumes 30fps; this is not an editor-ready timeline. Derive valid ranges from measured source clock mappings and available artifacts. Capture continuity, sync and recovery unproved for this workflow.
- modules/studio_slate.py has SlateStore and take/stem/edit interfaces; modules/timeline.py has clock and cue handlers. modules/blackbox_runtime.py append-only witness. Reuse canonical identity, timestamps and durable audit; avoid duplicate clock, separate hidden archive, or indiscriminate copying of transcripts.
- modules/pubcast_story_bible.py and character_profiles.py are existing structured character/beat facilities, not an observed real-person episode memory. Build separate production notebook with user-provided brief, factual event links, hypotheses clearly labeled, and director corrections. Avoid converting real people to fictional facts.
- isolated prototype has stationary PTZ operator/adapter and authored lookahead, plus drone_planning.py polygon/sector timed centerline validation and offset path candidates. Engineering log records 14 planner cases passed; 25 operator cases still unverified; full rig clearance, visibility, approval and integration outstanding. Do not mount or merge based on this roadmap.

## Pave the road: shared contracts first
1. Read-only production observation snapshot: scene/take/clock/revision, canonical stable performer and camera IDs, permitted source state, explicit 2D vs 3D space, pose/bounds/landmarks, timestamps/freshness, active dialogue/speaker IDs/confidence, shot/recording status, policy revision. Separate observed facts, inferred cues and unknowns. Reject stale or incompatible transforms. Offline local deterministic pipeline; optional model enriches semantic event notes but never owns control or permission.
2. Production authorization layer: explicit filming/room/participant consent, assignment scope and visible indicator; private spaces and stop-following override all creative priorities. Unknown permissions => no recording/targeting. Camera movement permission distinct from capture permission. Gate recording/preview/export at canonical sinks; stop/withhold affected output on revocation, record minimal audit, never retroactively promise privacy. No covert fallback buffering or private EQ feed.
3. Shared shot intent and observation quality: shot purpose (establish, single, two/group, reaction, insert, transition, hold), required subjects and framing, duration and urgency, camera candidates, actual projected visibility and quality, continuity, authorized regions and crew conflicts. Hard constraints filter before scoring. Finite deterministic scoring: principal coverage, conversational relevance, usable composition, novelty, continuity, movement cost; dwell and hysteresis to avoid frantic switching. Unknown quality cannot be promoted as verified. Separate editorial recommendation from Program/record authority.
4. Reliability and event contracts: producer/event IDs, take-clock intervals and sequence, bounded queues, dedupe, idempotent consumers, replay from authorized durable observations, stale input behavior, explicit degraded modes. Single writer for canonical pose, release immediately on manual input; shared assignment coordinator. Each operator can consume events but only assigned camera moves. No LLM in per-frame control loop.
5. Capture ledger: map source/time ranges to actual media or reproducible data-only artifacts; check audio/video health, dropped intervals, disk/backpressure, reconnect and recovery. Preserve allowed continuous coverage and safety wide when authorized, so reactive selection doesn't need to guess every moment in advance. Offline deterministic capture and timestamp validation; permitted short pre-roll only if explicitly authorized as recording, never buffer excluded/private footage. No claim media exists until artifact receipt.
6. Editorial event notebook: record verified arrival/departure/speech-turn/activity changes and user/director markers; event ID, timestamp, participants, evidence media ranges, summary, confidence, possible shot suggestions. Relationship and story context user-provided; no fabricated dialogue, emotional diagnosis, manufactured conflict or selective distortion. Editor can correct/reject; maintain provenance, not duplicate surveillance archive. Build actual nonzero EDL ranges only from verified artifacts and clock mappings.

## Ordered implementation gates
A. Foundation proof: execute camera regressions, use actual canonical manager, verify human takeover and renderer axes, use current source identity and real footage. Repair projection and EDL independently with regressions; choose one coordinate contract. No second camera registry.
B. Minimum usable Reality Operator: authorized single-subject virtual stage, fixed camera pool / PTZ, explicit assignment and stop, speaker/arrival/movement events, bounded deterministic shot policy and hold behavior, separate continuous capture and editorial markers. Run a 30-minute unscripted scene with actual media, not just telemetry. Mobile flight not a prerequisite.
C. Multi-camera coordination: role-specialized principal, interaction/reaction, wide and detail coverage; same subject may be covered from complementary views; no duplicate angles unless assigned. Shared timed reservations, tracking quality and current frame freshness; preserve manual operators and fallback. Real 3D mobile rigs only after verified geometry/continuity/constraints; no real-world drone control.
D. Editorial usefulness: link events to playable source footage, rough timeline/EDL, actual in/out, director notes and suggested confessional/pickup. Human review before publishing; never recreate missing footage as observed fact.
E. Production acceptance: 30-minute and later longer runs under deliberate speech loss, missing performer state, capture restart, disk stress, denied room entry, permission revoke, manual takeover, two cameras crossing and offline model loss. Report identity errors, subject-in-frame percentage, usable coverage, missed/duplicate events, actual AV gaps/sync, camera hunting, valid EDL coverage, and permission failures (zero unauthorized output in defined tests). Initial proposed budgets must be calibrated on target hardware with measured baselines, not fabricated achieved targets.

## Definition of done
An authorized director can appoint an operator, run an unscripted virtual scene without babysitting camera controls, stop/revoke at any time, and receive verified footage plus a usable evidence-linked editor notebook; regular manual cameras, existing talk-show switching and recording continue working. Verify target Windows/offline hardware and existing regression suite. Fail closed for privacy; degrade gracefully for missing creative intelligence. No broad merge before review. This roadmap records recommendations, not user approval of all specific scoring/retention policies.


## Mobility clarification — explicit user requirement
Stationary PTZ is only one selectable mobility mode, not a restriction on the overall autonomous operator architecture or final Reality Operator. Ground-mobile and aerial virtual camera rigs are core requirements. Proposed additional configurations include rail/track and locked-off. Separate operator specialization (reality, scripted, coverage) from rig mobility and camera ownership. Ground movement uses verified traversable surfaces, route constraints and independent camera orientation; aerial movement uses authorized 3D volumes and verified geometry. Both require actual continuous trajectory execution, live revisions, manual takeover and recording/renderer proof. A stationary-camera milestone is an incremental engineering gate only, not completion of the requested mobile system. Current adapter only writes rotation/FOV with stationary mount; do not pretend mobile execution is implemented. No unvalidated translation write or merge.

## Cricket families and the shared Jeremy consultation pathway (user direction)
Conscience/Communicator Cricket accompanies a person and coaches them on any studio equipment by consulting Jeremy/system knowledge, not by needing every manual memorized. Cricket Cadet is a deployable automated equipment operator, with qualifications, scoped permissions and current assignment; visual cricket squad is optional fiction, not engineering. Cadets use the same bidirectional advice pathway to ask Jeremy/system AI for help when their assignment, future performance cues or current conditions require interpretation. Example: authored performer turns and runs in two seconds; system advises a wide shot and half-second framing lead. Return structured, time-scoped shot intent, rationale, confidence, source revisions and expiry; validate against current track, rig, permissions and recording state locally before applying. Jeremy is an advisory/coordination layer, not a required per-frame remote dependency; deterministic motion/hold/fallback remains local when advice is late or offline. Consult production-authorized context only; do not reuse private conscience memory. Human takeover and canonical controls remain authoritative. Source check: main-assembly modules/jeremy_cricket.py contains per-character memory/CricketKeeper; main.py wires it to BotManager and RoomConductor and has Alex/Jeremy bridge. The complete equipment consultation request/reply protocol has not been verified in these files; inspect existing conductor/nudge/system knowledge paths before adding any new bus. No Cadet runtime or new permissions implemented here.

## Common agent foundation — AI performers (user direction)
AI performers also have an assigned Cricket and participate in the same Jeremy/system bidirectional consultation network as Conscience Crickets and Cricket Cadets. They need not be called Cadets; performer is a distinct operational role with an explicitly assigned visual character/avatar, costume, voice, script, blocking, direction and performance tools. Share consultation, authorized knowledge discovery, context, task interpretation, reviewed lessons and local execution/fallback interfaces rather than duplicating intelligence infrastructure. Keep private personal, production operational, and fictional character memory separate. A performer requests guidance on script intent, movement cues, interpretation and stage state; local performance/animation/speech controllers execute authorized actions. Camera Cadet requests cinematographic guidance and executes via its own equipment controller. Neither implicitly gains the other's permissions. Jeremy provides coordination/advice without becoming the required per-frame control loop. This is a shared architecture decision, not evidence that the full common consultation network or performer integration is implemented. Exact class/module ownership remains to be determined after inspecting existing agent, Cricket, and performer infrastructure.

## Cross-system handoff
The current December 3 architecture is consolidated in [PubCast Cross-System Design](PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). It links this subsystem to the Cricket Corps/Cadets, independent AI performers, the offline manual, Jeremy Cricket second-line operational coordination and Jeeves maintenance. Preserve this detailed subsystem record and consult the consolidated handoff for later clarifications and cross-system implementation dependencies. This reference does not change runtime behavior.

## Latest cross-system clarification (December 3)
The historical Reality Operator title was an assistant-created label, not a separate product. Retain this document as Camera Cadet professional knowledge and unscripted-coverage requirements. Drone is the aerial configuration of the same operator. Alex is consulted on matters of the heart, not for shot selection; the Cadet translates emotional understanding into cinematography within director authority.
See [consolidated architecture](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). Documentation only.
```

### `handoffs/installed/RUST_NATIVE_FRAME_INSTALLED_2026-12-04.md`

Ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935` · blob: `e1a88d45ff0a76ced01b1b8ca5dd75b05cd0ae9d` · terminal newline: yes

```markdown
# Rust native frame installed — 2026-12-04

## Source and scope

- donor repository: `whatsupjosie/pre-dec`
- donor branch: `claude/studio-line-missing-fixes-2026-11-24`
- donor commit: `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`
- reconciled donor files:
  - `run2_rust/pubcast_renderer_v5_5_ready.rs` (`d71a6126423624ce681dd83345fc0c8a608ec450`)
  - `run2_rust/voxel.wgsl` (`f502526ba30e6cb9b5e7d971c06f29e44223c286`)

The donor supplied useful native renderer intent, but its vertex/shader contract diverged and its fallback only logged a
draw. December keeps its newer scene manager, camera authority, live-mocap admission and render queue. This installation
adds the missing native GPU submission and readable result without importing the donor mismatch or a false fallback.

## Installed program path

1. Reach starts `RustCameraRuntime` during its real application lifespan.
2. When the enabled local socket is absent, the runtime starts the packaged `bin/ws_renderer`, passes the private camera
   token and port, waits for its authenticated hello, and owns shutdown.
3. canonical `CameraManager` Program/Preview and pose events remain authoritative and are mirrored to Rust.
4. live performer joints and admitted scene objects become GPU instances in `native_frame.rs`.
5. the authoritative Program camera builds the native view/projection matrix.
6. `wgpu` submits indexed draws into a 640×360 RGBA texture, copies the padded texture to a readable buffer, maps it,
   encodes PNG, and reports its SHA-256.
7. crew-authenticated `/api/camera/rust-control/frame` accepts only a Stage-3 response with valid base64, PNG signature,
   size and checksum.
8. the existing Director Switcher confidence monitor recognizes `rust_cam_*`, fetches only that verified route, decodes
   before display, and labels the result `NATIVE RUST GPU FRAME · PROGRAM CAMERA · LOW-RATE CONFIDENCE`.

This is an operator confidence frame, not a claim of full-rate Program capture or a completed endurance run.

## Verification

- Rust: 43 passed (28 library, 15 renderer), including real headless GPU readback and different pixel hashes after a
  Program camera cut.
- Python focused destination suite: 73 passed. This includes launcher-owned process startup/shutdown, a real packaged
  renderer, admitted `running_dog_proof` motion, 71 native instances, authenticated PNG validation, existing camera
  fixes, packaged bridge compatibility and shared switcher behavior.
- JavaScript confidence path: 4 passed, including exclusive use of the verified native frame route and rejection of
  unproved/stale content.
- Real source-built WebSocket proof: `rust_cam_1` and `rust_cam_2` produced distinct 640×360 PNG hashes around a Program
  cut while the admitted running-dog proof remained in the installed draw queue.
- Real Reach host proof: the application started and owned the checked-in renderer; authenticated switcher selection and
  the native frame route returned a verified `rust_cam_1` PNG. Browser execution was not available in this environment:
  the installed Chromium wrapper has no browser payload and Playwright's browser CDN returned HTTP 403. The committed
  browser test stops honestly at that boundary instead of claiming a page-level pass.

## Build and platform boundary

- checked-in binary: stripped GNU/Linux x86-64, dynamically loads the host Vulkan/OpenGL driver
- SHA-256: `3809cc88fe66195d5a04a7d66cdaab44129f163c2242b970217c59f83cbe1235`
- Windows binary/build: not run in this environment
- packaged Linux runtime: offline after checkout
- source rebuild: currently needs the locked new dependencies online because the old Stage-2 `vendor/` tree does not
  contain `wgpu` and the new encoding/hash crates; `rust_crate/VENDORED.md` now states that limitation instead of making
  the prior offline-source claim

## Preserved behavior

The change does not alter 2i, recording modes, show clocks, IndexedDB v3, browser 2.5D JPEG confidence, or camera
authority. Renderer initialization or frame failure returns an explicit error and never claims proven pixels.
```

### `handoffs/installed/RUST_SCENE_QUEUE_INSTALLED_2026-12-03.md`

Ref: `30f89c473ee594e6a2f4806d5bd8535c32e59935` · blob: `9004d0928091bc52b31fabac18dc31fb95a363c4` · terminal newline: yes

```markdown
# Rust scene queue installed

Source: `whatsupjosie/pre-dec`, `claude/studio-line-missing-fixes-2026-11-24`, commit `a4fafd1cf611cc1c77aad38c013c35a4f5e5ed35`.

December now compiles the recovered `run2_rust/scene.rs` inside the existing `rust_crate` instead of leaving it beside the program. The compatibility reconciliation keeps December's current skeleton and live-capture behavior. The running `ws_renderer` mirrors each accepted performer into the active `SceneManager`, applies the same mocap frame to that admitted scene avatar, and emits visible scene objects as a model-matrix draw queue.

The existing authenticated Rust camera connection now also accepts `pubcast.renderer.snapshot.v1`. A snapshot succeeds only with the configured camera token and an explicitly selected Program camera. It returns that Program camera, live avatar world matrices, and the active scene draw queue. It remains truthful: `stage` is 2 and `frame_path_proven` is false because this change does not claim GPU pixels. Crew can reach the same connection through `GET /api/camera/rust-control/snapshot`; disconnected or rejected native service requests return HTTP 503. The checked-in `bin/ws_renderer` was rebuilt from this source as a static x86-64 Linux executable, so the mounted launcher no longer points at the older service behavior.

Verification on the reconciled destination:

- Rust 1.85 `cargo test --locked --lib --bin ws_renderer`: 40 passed (28 library, 12 service).
- Python modules and focused regression file compile with `py_compile`.
- Focused Python socket contract passed with an authenticated Stage 2 response and retained `frame_path_proven: false`.
- The rebuilt packaged `bin/ws_renderer` started and returned the authenticated Studio snapshot. A real source-built service accepted camera register and Program selection, one performer mocap frame, and an authenticated snapshot. The returned Studio scene contained the performer with 71 finite joint matrices. Preview was not substituted for Program.

Not claimed: GPU draw submission, pixel readback, Studio monitor display, or Windows execution. Those remain the next native-renderer candidate. December's browser renderer, recording modes, clocks and IndexedDB v3 were not replaced.
```

### `CAMERA_OPERATOR_HARDENING.md`

Ref: `camera-operator-hardening-2026-12-03` · blob: `0ba38f5a1516036916fccb405b610a2a3c6c2524` · terminal newline: yes

```markdown
# Autonomous camera operator hardening — December 3, 2026

## Authority and scope
User decision: the recovered Camera Engine v2 is a supplemental operator, not a replacement camera registry, director, switcher, or recording path. A human and automated camera operator can work simultaneously. This branch preserves the legacy engine and its standalone API, adds a pose-only adapter, and has no application startup hook. Do not promote or mount until tests pass.

## Changes
- Manual, locked, and external sources cannot be moved by recovered autonomous ticks.
- Opt-in adapter consumes canonical CameraManager source IDs, writes only update_pose rotation/FOV, never selects Program/Preview, and fails closed on external edits, offline/replaced sources or errors. Manual command entry must explicitly release ownership before edits (including idempotent manual commands); serialize on host event loop.
- Use live scene data supplied by host; no default scene is created by adapter.
- Pitch sign explicitly supplied by caller; verify actual renderer yaw, pitch, roll, FOV and coordinate conventions against projected images before enabling.
- Preserve roll, shot target settings, and original intent during fallback; clear removed camera references. Copy shot queues to avoid shared mutation.
- Apply framing labels and valid explicit FOV overrides; framing currently uses approximate object extents, not projected image bounds. Adjustable angular dead zone, bounded lookahead, elapsed-time interpolation. Shot readiness requires settled orientation and FOV.
- Twenty focused unittest regressions authored. Not run: execution environment cannot clone private repository (DNS/network unavailable); GitHub connector provides content writes but no direct test runner.

## Stationary PTZ restraint (user request)
Explicit camera-level `MotionConstraint.STATIONARY_PTZ` anchors XYZ and roll at assignment. Both requested and interpolated transforms are constrained; fallback cannot bypass it. Pan, tilt and zoom remain available. Canonical adapter enables it by default; standalone legacy callers may explicitly select unrestricted mode (not a promise of implemented mobile rig motion). Repositioning requires release/reassignment or an explicit re-anchor; manual ownership remains separate. Tests cover attempted translation/roll and target-loss fallback.

## Creative shooting style (user request)
- Per-camera ShootingStyle with optional per-shot override: framing_lock (close, medium, wide and additional sizes), pan_style (deliberate, smooth, whip, shaky), acquisition (rapid or styled), visible_zoom toggle and bounded shake strength.
- Deliberate and smooth motions share progress across pan, tilt and FOV; whip mode is faster and capped; shake is an output-only angular offset, not feedback drift. Stationary PTZ remains enforced.
- Rapid acquisition is allowed only when host explicitly confirms camera absent from Program AND all recording/output paths; unknown exposure is treated as visible, Program and recording-only roles are always protected. Host must supply authoritative unexposed_sources on each tick; no inference from Preview or standby alone.
- Visible zoom off holds FOV during exposed footage, reports when reframing requires an off-air lens change, and cannot falsely mark a shot ready based on the frozen FOV. Visible zoom on permits style-coordinated zoom. Explicit framing lock takes precedence over shot FOV override.
- Style defaults in adapter: smooth, rapid acquisition when proven unexposed, visible zoom off, no framing lock. Legacy standalone nodes without style retain prior behavior. Six additional regressions authored, not executed. Motion rates and shake amplitude are provisional tuning values; real renderer footage, recording routing, shot-readiness/continuity, exposure transitions, and UI controls remain integration gates.

## Authored performance tracking (user request)
SceneGraph accepts a host-supplied snapshot of authoritative performance time and per-performer read-only timeline evaluators. Each evaluator samples the real performance animation at any valid time, returning XYZ and optional orientation. Camera targets select auto/reactive/predictive/choreographed tracking. Auto uses valid authored lookahead when available; explicit reactive ignores tracks. Compare the current authored position with observed scene position before trusting future samples; divergence, track end or missing data reverts to live tracking (velocity prediction only if requested). Configurable lookahead (currently capped at one second) and deviation tolerance (default 0.10 m). Host must refresh the snapshot each tick, clear it on pause/seek/free-roam, use the same take/revision and clock as the animator, and return None outside the valid track. No camera control of actor playback. Orientation samples are exposed for future composition planning, not yet used by the current single-target resolver.
Future: full-horizon rehearsal and synchronized trajectory generation, actual projected composition at current vs planned pose, multi-performer tracks, cue/beat alignment, track editing/revision invalidation, and canonical animation/renderer integration. Three new regressions authored, not executed.

## Research and next work
References: Unity Cinemachine composer https://docs.unity.cn/Packages/com.unity.cinemachine%402.10/manual/CinemachineAimComposer.html ; Unreal cinematic cameras https://dev.epicgames.com/documentation/en-us/unreal-engine/cinematic-cameras-in-unreal-engine ; intelligent cinematography review https://link.springer.com/article/10.1007/s10462-024-11089-3 ; real-time cinematography https://doi.org/10.2312/SCA/SCA10/139-148 ; CineMPC https://arxiv.org/abs/2401.05272 .
- Use named shot intents and hard geometric constraints with optional AI intent compilation. Keep Python orchestration; profile before moving hot geometry into existing Rust renderer. Offline deterministic operation required.
- Next: verify projected framing with live avatar skeleton landmarks, aspect ratio, bounds, focus, headroom, lead room; multi-target shots, true occlusion/depth tests, continuity/eyeline, screen direction, safe camera path constraints, explicit camera crew assignment/de-duplication, cue scheduling and reliable shot lifecycle with canonical switch events. Provide distinct operator profiles and record director corrections for later training. No claim that learning or natural-language interpretation already exists.
- Existing legacy tick-loop bus schedules independent publishing tasks; bound queues/backpressure and test shutdown. Existing role APIs are retained for legacy callers; adapter must not instantiate a second CameraEngine. Full canonical Program/Preview state tests and capture/recording regressions required.
- Integration acceptance: human + autonomous coverage, immediate manual override, target lost/reacquired, no duplicate registry, source deletion, shot readiness, simultaneous coverage, render/record consistency, 30-minute endurance and offline operation. Run real browser/renderer proof on Windows. Verify target branch after recent main promotion before porting. Do not merge into main automatically.

## December 3 follow-on audit and initial virtual flight planning
Source inspection of camera engine, adapter, focused tests and canonical main-assembly CameraManager identified concrete defects: resolver test omitted scene argument; exact vertical target produced level pitch; reloading shot queues could retain stale targets; completed shot retained target; legacy Program/Preview could point at same camera; legacy tick publishing could spawn unbounded tasks; adapter lookups outside per-camera exception boundary could stop all camera updates and reentrant source changes could overwrite assignment bookkeeping. Changes committed on isolated branch; no runtime mount.
- Engine: clamp interpolation consistently; preserve yaw at vertical singularity, correct pitch and mark coincident target invalid; clear targets/tracking when loading/completing shots; reject same Program/Preview and offline preview take; bound legacy periodic publishing to one in-flight task and cancel on stop; clear stale selection when source ID replaced.
- Adapter: online/finite pose and unique shot validation, explicit release before reassignment, per-camera exception containment, fresh switching state and ownership/identity checks before and after pose writes. Host still must serialize ticks/manual control and provide authoritative exposure. Focus ownership and complete shot lifecycle/event wiring remain open.
- New `modules/drone_planning.py`: offline deterministic virtual XYZ path primitives, convex or concave simple polygon (rectangular square-grid cell selection is polygon), arbitrary annular angular sectors, height/time/camera scope, continuous centerline intersection across segment including endpoints and tangencies, distinct no-entry/no-operate/no-shoot-from, timed pairwise linear crew separation, world-relative offset candidate from authored samples, path continuity/distance and revision-tagged review. No real aircraft control, no camera movement or authorization. Review is BLOCKED or PROVISIONAL, never approved. View exclusions, target permissions, set obstacles, body/swept clearance, positive allowed-area policy, full projected composition, coverage, rig motion/jerk, dynamic avoidance, holes/compound regions, interpolation/render truth and director approval remain explicit unresolved integration gates.
- `tests/test_autonomous_camera_operator_hardening.py`: 25 authored cases (corrected resolver invocation plus five additional regressions). `tests/test_drone_planning.py`: 14 authored tests. Initial checkout blocked by GitHub DNS; attempted one branch-scoped focused Actions job (run 47180744884) returned failure with no steps or retrievable logs, so it is inconclusive, not evidence of a unit-test failure. Removed the one-time workflow. Subsequently copied the new planner and its tests into local temporary workspace, verified exact Git blob hashes (planner 6961c69db26d31783af31b04d2d004ca1aaff20a, tests d9da414e20aaf4e28f774a801b3c2094aec3d711), and ran Python unittest discovery: **14/14 passed**. The 25 camera operator cases remain unverified. Do not infer installation or renderer integration. Next obtain actual source in target runner and execute both suites, then canonical manager adapter integration tests; no main merge or activation.


## Mobility scope clarification
User explicitly requires ground-mobile and aerial virtual operation in addition to selectable stationary PTZ. The adapter currently enforces stationary PTZ and writes only rotation/FOV; this is a prototype limitation, not a design mandate. Keep mobility mode independent of operator intelligence. Implement authorized ground and aerial pose execution through canonical CameraManager only after route, geometry, clearance, ownership and approval validation. Preserve stationary behavior and tests. See production roadmap on main-assembly; no translation activation in this documentation change.

## Latest cross-system clarification (December 3)
Camera operator and Drone are one system; stationary PTZ, ground and aerial are mobility configurations. Unscripted/reality coverage is a professional knowledge domain and shooting assignment, not a separately named operator. Camera Cadet consults Alex/EQ on matters of the heart; Alex does not select shots. Cadet applies cinematographic knowledge under director authority. Reuse existing specialist interfaces; verify actual connections. No runtime activation or new test result.
See [consolidated architecture](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). Documentation only.
```

### `CAMERA_CINEMATOGRAPHY_CURRICULUM.md`

Ref: `camera-operator-hardening-2026-12-03` · blob: `24fec953fe09a14ce8ab231fb1245dd838902916` · terminal newline: yes

```markdown
# PubCast camera operator: cinematography vocabulary and virtual drone curriculum

Research reference / implementation specification, not a claim of implemented flight or trained behavior.

## Composable shot grammar
A shot combines size, subject count, subject placement/relationship, viewing angle, purpose, motion path, lens/focus, style, exposure and rig constraints. No universal count of all shots. Use stable machine identifiers with aliases, and keep narrative purpose independent of size. First curriculum: 20 compositions below, eleven size terms, fourteen virtual aerial motions. Group means four or more for PubCast's UI; other sources sometimes use three or more.

Sizes: extreme_wide (setting dominates), wide (subject plus setting), full (head to toe), medium_wide (knees up), cowboy (mid-thigh up), medium (waist up), medium_close (chest up), close (face), choker (tight face), extreme_close (specific facial/body detail), macro (small object detail). Macro is an optical term; in virtual production treat extreme detail framing separately from physical magnification claims. Use projected skeletal landmarks and bounds, aspect ratio, safe margins and headroom rather than fixed FOV. Aliases must map to existing resolver labels or reject explicitly until implemented.

## Twenty starter compositions (proposed curriculum, not standardized exhaustive counts)
| ID | Meaning |
|---|---|
| clean_single | One primary performer, no other performer visible |
| dirty_single | Primary performer plus incidental foreground edge |
| frontal_single | Face oriented toward camera |
| three_quarter_single | Oblique facial view |
| profile_single | Side view |
| rear_single | From behind performer |
| pov | From character viewpoint |
| reaction_single | Listener's response |
| frontal_two | Both performers visible, facing camera or roughly forward |
| profile_two | Facing each other, side view |
| favored_two | One performer visually dominant |
| layered_two | Performers at different depths, both readable |
| over_shoulder | Primary performer seen past another's shoulder |
| french_over | Rear oblique view with partial views of multiple performers |
| over_hip | Primary performer viewed past foreground hip |
| balanced_three | Three readable performers, balanced screen weight |
| triangular_three | Three performers with triangular screen placement |
| favored_three | One performer emphasized, two remain legible |
| ensemble_group | Entire assigned group visible, blocked/staggered as needed |
| crowd_wide | Crowd/context dominates, individuals optional |

Other purpose tags: establishing, master, insert, cutaway, reaction, coverage. Angle tags: overhead, high, eye-level, shoulder, low, hip, knee, ground, worm's eye, Dutch. Composition modifiers: thirds, centered, negative space, lead room, headroom, symmetry, foreground/background separation. Coverage recipes: master + matching opposing OTS + singles + reaction + insert; preserve eyeline/screen direction across cuts unless expressly overridden.

## Virtual aerial rig (no real aircraft control)
Distinct from stationary PTZ. A director explicitly grants a mobile virtual rig capability; existing adapter stays stationary by default. Preserve existing camera manager as pose/recording authority and do not grant automated cuts.
| ID | Desired virtual motion |
|---|---|
| aerial_hover | Hold position and compose |
| pedestal | Rise/fall vertically |
| push_in | Approach subject on rail |
| pull_back | Retreat on rail |
| rising_reveal | Change height while revealing scene |
| tilt_reveal | Reveal by changing viewing angle |
| lateral_track | Travel alongside performer |
| follow | Follow behind subject |
| lead | Travel ahead of subject while looking back |
| orbit | Move around subject while maintaining composition |
| helix | Orbit plus elevation change |
| top_down_track | Overhead view with planar motion |
| fly_over | Pass over scene |
| fly_through | Travel through approved virtual opening/path |

Architecture: shot intent -> screen-space constraints -> candidate camera pose/path -> validate swept virtual volume and near plane against scene geometry, permitted stage bounds, target visibility, other camera views -> time-parameterized smooth trajectory -> renderer via canonical pose event. Separate XYZ from pan/tilt/roll/FOV/focus. Y is vertical in current engine; verify conventions. Prefer explicit 3D spline rails and rehearsable keyframes first; later constrained receding-horizon optimization/Toric-space candidate search. Minimize acceleration and jerk, maintain horizon by default, allow authored roll. Coordinate movement and lens, avoid duplicate coverage, retain editable paths and director override. If infeasible, hold/offer alternate composition; never silently violate mount restraint. Do not infer safe paths from bounding-box centers alone. PubCast's 2.5D sets may lack full geometry; disallow unvalidated viewpoints rather than inventing unseen backs of scenery.

## Training and verification
Curriculum: show operator reference framing, run repeatable avatar scene, project landmarks, score inclusion/occlusion, subject screen position/scale, headroom, composition continuity and shot duration. For moves additionally score trajectory clearance, angular stability, acceleration/jerk and synchronized endpoints; record director approvals/corrections. Include tests for differently sized performers, moving/overlapping subjects, aspect ratios, missed frames, loss/reacquisition, camera crossing line, stationary constraint, manual override, live/recorded exposure, multiple operators, 30-minute endurance. First drone proof: virtual set with verified geometry, one consenting fictional performer, preapproved rail, repeatable wide-to-medium rise/reveal with clean recording handles. No claim of actual learned model or rendered validation yet.

## Research
- MovieLabs Creative Vocabulary: https://cv-mc.movielabs.com/cinematography.html
- Adobe shot types: https://www.adobe.com/uk/creativecloud/video/production/cinematography/camera-shots-and-angles.html
- StudioBinder shot taxonomy: https://www.studiobinder.com/blog/ultimate-guide-to-camera-shots/
- DJI drone videography guide: https://app-store.dji.com/au/content/drone-videography-guide?set_region=AU
- Galvane et al., Directing Cinematographic Drones: https://doi.org/10.1145/3181975
- Lino and Christie, Toric Space: https://sites.google.com/site/christophelino/research/toric-space
- Naegeli et al., Real-time Planning for Automated Multi-View Drone Cinematography: https://people.csail.mit.edu/jalonsom/docs/17-naegeli-siggraph.pdf
- Autonomous UAV Cinematography taxonomy: https://doi.org/10.1145/3347713

## Latest cross-system clarification (December 3)
The Camera Cadet must access this professional knowledge alongside the universal offline manual and contextual consultation pathways. Emotional understanding is Alex/EQ's existing specialty; the Cadet consults Alex about emotional significance, then independently applies cinematographic knowledge. Alex does not choose shots. Unscripted/reality coverage and Drone are assignments/configurations of the same operator, not separate products.
See [consolidated architecture](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). Documentation only.
```

### `DRONE_DIRECTOR_WORKFLOW.md`

Ref: `camera-operator-hardening-2026-12-03` · blob: `18e052c3dbd5702116c8d47df321f27c77531821` · terminal newline: yes

```markdown
# The Drone — assignment, planning, director approval, pass, review

User direction, December 3, 2026. Design specification; not a claim of a functioning planner.

## Role
The Drone is a virtual cinematographic operator, not a director, renderer, camera registry, performance controller, or replacement for human crew. It can plan stationary PTZ or an explicitly authorized virtual mobile rig. Canonical PubCast systems retain their authority. A director assigns subjects and desired shots in creative language or structured form; The Drone gathers the rest of the information without requiring the director to manually supply coordinates.

## Required read-only data contracts
The host resolves stable subject and scene IDs; never guess which performer is meant.
- Performer appearance snapshot: avatar/performer ID, height and dimensions in scene units, world-space skeletal landmarks and bounding geometry, visual/material profile (skin reflectance, wardrobe colors/materials, reflective details if available), revision. Use rendering data, not inferred identity or ethnicity. Appearance is for composition, exposure and accurate color, not ranking people.
- Performer live state: scene/take ID, position, orientation, pose, velocity, sample timestamp and active performance mode (FREE_ROAM, FREE_PERFORMANCE, AUTHORED_TRACK, HYBRID). Include actual world-coordinate transform, not just animation-local coordinates.
- Authored track: stable track ID/revision, start/end time, playback clock, coordinate frame, interpolation/easing and callable sample(time) for world position/orientation and, when available, skeletal pose. Supply relevant track(s) immediately upon assignment; preferably immutable references to local data rather than duplicating large assets. Never infer future poses beyond authored extent. For hybrid performance only trust authored intervals/channels. Live divergence or changed track invalidates affected plan portions.
- Set snapshot: scene ID/revision, world bounds, geometry or verified visibility volumes, permitted viewpoints, obstacles, lights and color temperature, stage scale, world coordinate convention, 2.5D/3D restrictions and valid camera travel volumes.
- Rig capabilities: mount/rail/mobile mode, allowed axes, speed/acceleration/jerk limits, lens/focus/exposure bounds, visible zoom policy, style and exposure routing. No virtual mobile motion unless explicitly authorized.
- Production context: current take and timeline, other assignments, recording and Program/Preview exposure, shot continuity references. No duplicate registry or shadow production clock.
- Director assignment: scene/take, target IDs, required shot sizes/compositions and purpose, timing/duration/cues, style, priorities, allowed transitions/extra coverage, safety constraints and rig. Acknowledge ambiguity rather than inventing requirements.

## Planning
1. Resolve assignment, fetch relevant snapshots and authored track immediately; report missing data.
2. Build an ordered, timed shot plan: required shots first, coverage and travel between shots second. For authored movement, sample complete relevant horizon using the same clock as the performance engine; for free performance, plan feasible coverage policy and contingencies instead of pretending to know future coordinates.
3. Generate candidate poses and paths under rig constraints, calculate camera trajectory length and duration, project target landmarks and evaluate framing/visibility/continuity. Plan focus and exposure using scene lights, rendered luminance, material reflectance and clipping/highlight checks. White balance follows illuminant/creative intent, not skin tone; preserve actual garment and skin color. Avoid exposure pumping, including intentional retroreflective effects.
4. Validate virtual geometry, near plane, authorized views, path clearance and continuity; unavailable geometry means provisional/unvalidated, not safe. Coordinate translation, orientation, lens and exposure; don't silently change shot intent to hide infeasibility.
5. Return a reviewable draft promptly. Goal: seconds for an initial response and feasible short-scene plan on supported local hardware; not yet benchmarked. Cache static set/appearance geometry and authored samples by revision. If optimization cannot finish in the budget, provide explicit incomplete draft and never claim approved/feasible. Expensive geometry can be profiled for Rust; AI compiles creative intent, deterministic local solver handles trajectories.

## Set exclusion, filming permissions and camera crew coordination (user requirement)
- Canonical set policy supplies versioned, time-scoped 3D volumes with independent NO_ENTRY (including swept camera body and clearance), NO_TARGET, NO_VISIBILITY, altitude constraints, and reserved camera operating volumes. Include scene/take, coordinate frame, owner, active interval and applicable rigs. NO_ENTRY does not imply NO_VISIBILITY or vice versa. Validate all trajectory segments, including transit, interpolation, fallback and abort; checking endpoints is insufficient. No path is approved if the required geometry or permissions are unknown.
- Canonical production roster supplies stable identity, production role, filming permission and current/anticipated geometry. Distinguish ASSIGNED_SUBJECT, BACKGROUND_ALLOWED, DO_NOT_TARGET and EXCLUDE_FROM_FRAME. Default director/crew/visitors to DO_NOT_TARGET; stricter policy may exclude them entirely. Do not infer consent from role or physical presence. Authorized, explicitly scoped behind-the-scenes exception requires permission from the applicable authority and any required participant consent; bind to scene/take/camera/time and expiry. A shot assignment alone cannot override a stricter exclusion. Do not silently downgrade an exclusion to a soft preference.
- NO_VISIBILITY and EXCLUDE_FROM_FRAME require conservative projected geometry/occlusion validation, including frame edges, reflections where supported and relevant recorded views. Unknown visibility is unverified, not permission. If a forbidden subject/area unexpectedly enters the shot, immediately flag footage/pose invalid, notify canonical director/recording authority and request a verified alternate or withholding of affected output; no assumption that a request can prevent exposure already captured. Director/recording system must enforce any required pre-output privacy gate; do not claim a perfect guarantee from this planner.
- Read the canonical camera crew registry: each physical/virtual camera ID, rig and current pose/FOV, role, assigned targets, framing size/composition/view angle, time windows, intended coverage, route/trajectory and revision if authored, current exposure and recording status, operator ownership and control capabilities. Manual/free-roam cameras publish current state and uncertainty/reserved operating volume; never invent their future positions.
- Maintain shared time-indexed camera occupancy and coverage intent. Plan against swept volumes (including moving equipment and camera clearance), likely line of sight/frusta to subjects, permitted camera visibility, scene continuity, and other operators' working space. Avoid entering another camera's shot, occluding its subject, or obstructing its planned movement. For virtual rigs, geometry checks distinguish visible camera models from invisible render viewpoints; invisible camera viewpoints need not be treated as physical obstacles unless policy requires it.
- Coverage duplication is normally a soft cost, not a ban on multiple cameras filming one subject. Compare target IDs, time overlap, viewing angle around subject, projected framing and shot purpose; complementary angles, shot sizes and reaction coverage are encouraged. A director may deliberately assign redundant safety coverage or matched shots. Keep crew assignments authoritative; Drone proposes changes to director rather than moving other cameras or taking their assignments.
- Flight proposal must report policy revision, crew snapshot revisions, clearance/visibility/coverage conflict findings, and unresolved conflicts with time spans. Reserve approved virtual paths through the shared production coordinator; check changed assignments/permissions and live moving cameras on execution, invalidate or hold on hard conflict, request revised approval for material deviations. Where no compliant alternative exists, report missed coverage instead of violating a constraint. Offline and manual control remain available.
- Acceptance tests: forbidden volume intersected mid-segment with endpoints outside; camera path crossing another reserved path at same vs different time; exclusion near frame edge; director enters frame vs background allowed; authorized exception expires; two cameras on same subject with redundant vs complementary view; crew camera moves unexpectedly; permission/route revision invalidates proposal; fallback obeys restrictions; invisible virtual viewpoint vs visible rig; unknown data fails closed for hard restrictions. These are planner and host integration requirements, not implemented tests.

## Spatial restriction editor and continuity sectors (user requirement)
The set editor must support three interoperable selection methods: square grid, angular/pie grid and custom drawn shapes. All produce the same versioned spatial policy regions, which can be combined on one set. Policy is scoped by scene/take and optionally camera/rig/time; saved independently of flight plans.
- Square grid: adjustable origin, rotation, cell dimensions and spacing/scale; select individual cells, drag rectangular or multi-cell selections, paint or erase cells, and merge regions. Extrude selections to configurable vertical bounds or full height. Grid is a drawing aid, not a quantization requirement for camera coordinates.
- Pie grid: choose world-space anchor (set center, subject, or authored interaction axis), reference bearing, start bearing and sweep 0–360 degrees; optional inner/outer radius and vertical range. Support arbitrary and unequal angular widths, radial rings, split/merge, rotate and numeric entry. Example: a 40-degree crew wedge in a 360-degree shoot leaves 320 degrees nominally available. Handle wraparound and distinguish zero-width from full circle. Verify Y-up world-bearing conventions against renderer.
- Custom shapes: draw/edit closed polygons on top-down map; support concave regions, multiple disconnected shapes, optional holes, and floor/ceiling or full-height extrusion. Validate polygon geometry; do not silently fill holes or concavities. Show elevation/3D preview for overhead restrictions. Each region has stable ID, name and revision.
- Independent flags: NO_ENTRY = camera body/viewpoint cannot occupy or traverse the volume, even off-air; NO_OPERATE = cannot actively acquire/track/execute shots while inside (passive transit/parking only if entry allowed); NO_SHOOT_FROM = no usable footage may originate from a viewpoint inside the zone even if pointed outward; NO_SHOOT_IN = activities/subjects inside cannot be deliberately filmed from any viewpoint; NO_VISIBILITY = region/protected content must not appear incidentally anywhere in exposed footage. Allow combinations. NO_ENTRY is strongest for occupancy. Hard deny wins overlapping policies unless separately authorized scoped exception is expressly permitted. Distinguish target restriction from strict frame exclusion; no assumption that blocking a pose prevents already captured exposure.
- Positive operating zones: mark where selected camera/crew may operate; when allowlist enabled, valid space is its union minus hard exclusions. Default unmarked behavior must be visible/configurable. Distinguish transit from capture permission.
- Continuity axis: draw line between performers or along action direction, choose permitted side (180-degree default), display allowed hemisphere and reference screen direction. Support custom angular windows and multiple excluded wedges, including 360-degree coverage with a 40-degree crew exclusion. Continuity is separate from physical exclusions; intentional line crossing can be director-authorized but cannot override no-entry/filming restrictions. Scene-fixed or subject-relative anchors with explicit timing/revision; handle coincident subjects or reversed axes without unapproved flips. Flag incompatible shot/cut continuity.
- Editor: top-down map with toggleable square/pie/custom tools, live degree/cell labels, camera and actor paths, color and text/pattern legend for each restriction, camera scope, height controls, undo/redo, numerical precision, overlapping region inspection and visible allowed-space preview. Show full 3D validation separately; 2D outline alone is not an enforcement mechanism. Save and revise policies independently; approval binds exact policy revision.
- Enforcement: validate continuous swept paths and camera view/target geometry at planning and execution, including fallback and transitions. Unknown geometry or protected visibility blocks approval where hard constraints require verification. Editing policy invalidates affected proposals and triggers runtime hold/authorized contingency when necessary.
- Acceptance cases: arbitrary grid-cell groups, mixed grid and polygon zones, concave polygon/hole, 40-degree wedge crossing zero, 180-degree allowed side, overlapping allow and deny, no-shoot-from while aiming outside, no-shoot-in while aiming from outside, no-entry during off-air transit, altitude restriction, and invalidation after policy edits. These are specified, not implemented.

## Director-owned spatial control and blocking (user direction)
The square-grid, pie-grid and custom-region editor is a shared Director/Control Room capability, not a Drone-owned tool. The director establishes authoritative set policy, blocking, individual assignments and permissions; The Drone and other authorized participants consume versioned read-only snapshots. Avoid separate incompatible editors, spatial databases or coordinate systems.
- Apply regions and paths to any individually identified real performer, digital performer, human/automated camera operator, crew member or director. Support individual, role, group and production-wide scope; show effective rules and conflicts. Individual exceptions require explicit authorized scope and revision; do not silently override hard constraints.
- Generalize spatial rules beyond camera semantics: allowed/restricted presence, movement/operation, parking/holding marks, assigned route, entry/exit cue, timing windows and orientation/facing. Camera-only rules (no shoot from, no target, strict frame exclusion, coverage arcs) remain distinct and only apply to appropriate participants or footage.
- Director may draw blocking marks and paths, set waypoint timing/dwell and facing, designate free-performance areas, reserve crew operating areas, inspect current and planned locations, compare simultaneous paths on shared take timeline, and preview conflicts. Use same authoritative scene units and world transforms. Include time and elevation constraints; distinguish authored paths from observed or estimated movement.
- Real humans receive directions, maps and optional cues; tracking if authorized and available may produce deviations/warnings, never physical enforcement or coercion. Treat untracked positions and future free performance as unknown. Digital performers and automated rigs may enforce authorized constraints through their own canonical movement controllers; never use camera engine to move actors. Preserve performer agency, manual override and applicable filming permissions.
- Director can approve individual blocking, full scene plan or revised assignments; each approval binds exact policy/assignment revisions. Changing a rule invalidates affected plans and notifies responsible operators. The Drone incorporates the shared map and routes into its proposal, not the reverse. Real participants may acknowledge instructions; acknowledgments are not proof of compliance.
- UI: shared director map with participant/role selector, layers for movement/coverage/privacy/continuity, current vs authored trajectories, timeline scrub, conflict indicators, reusable scene presets and undo/redo. Camera controls can expose a scoped read-only or delegated editing view. Director remains authoritative; canonical set/performance/camera/recording systems enforce their own responsibilities.
- Acceptance: assign different permitted areas to two digital actors and a human camera operator; draw a timed real performer route without treating it as guaranteed position; update crew zone and invalidate Drone plan; simultaneous actor/camera crossing conflict; group policy with individual scoped exception; digital free-roam bounded by authorized region; no unintended changes to camera filming permissions when changing actor blocking. These are requirements, not implemented behavior.

## Shooting day authority and contextual participant menus (user direction)
- Spatial settings are director-owned but accessible from each applicable participant's contextual menu, including clicking the Drone in PubWorld. The menu exposes the same canonical spatial policy, rig restrictions, assigned subjects, coverage, shot styles, paths and approvals; authorized director edits write through the canonical controller, scoped views are read-only for unauthorized users. No duplicated settings, and menu placement does not confer permission.
- Distinguish OPEN_STUDIO, SET_PREPARATION, REHEARSAL, SHOOTING_DAY (between takes), ACTIVE_TAKE and WRAP. A formal shooting session/day is explicitly opened, with a designated signed-in director of record, production scope, session ID and authority lease. Recording state remains canonical and distinct from production state; stopping a take does not end the shooting day. Rehearsal and setup cannot silently activate elevated powers.
- Owner/host retain ultimate platform/room authority, including revoking or transferring director delegation. Director is operational authority on the designated set during the session: blocking, coverage, camera/performer assignments, action/cut, production-scoped mute, removal from set, and security escalation. Existing security/governance layer authorizes and logs actions; no bypass of role checks, bans, privacy permissions, or higher-level authority. No authority outside assigned production scope.
- Director can invoke a visible, reversible stage-hold/freeze of digital avatar movement, stop an automated performer or camera, or move/escort an avatar out of an active shooting area via authorized virtual-stage controls. For human-controlled avatars, use documented production moderation and pre-agreed session rules, clearly indicate restriction and reason, preserve participant's ability to leave/disconnect, do not take over their real device, private communications or identity. No hidden impersonation, no forced recording or physical human control. Automatic hold/removal must be opt-in at production-policy level, scoped to set, time-limited, reviewable and logged. Prefer cue/warning when feasible; immediately hold on clear active-take disruption only under preauthorized policy. Distinguish out-of-blocking from intentional acting, accessibility needs, tracking errors and legitimate crew duties. Unknown position must not itself trigger punishment. Human director can undo, exempt, release or escalate through security.
- Proposed 'ghost control' is a virtual staging override, not account possession: temporarily suspend avatar movement input, manipulate authorized virtual-stage pose/position or park avatar at approved off-set holding mark, then restore normal input. Require explicit authority, reason, UI indicator and audit trail. Separate from mute, boot, ban and recording permission. Never spoof participant speech/actions as genuine; annotate staged override events for recording/reconstruction. Respect owner/host and participant exit, and never override filming exclusions.
- During production, shared map displays director of record, authority scope, active take vs between-takes, current stage holds and exceptions, and emergency release. On wrap, director revocation, session expiration or disconnect, release temporary controls or transfer to explicitly authorized successor; do not leave participants frozen indefinitely. Existing capture/security/role systems must be inspected before wiring; no parallel governance subsystem.
- Acceptance cases: clicking Drone opens canonical settings with director-only edits; unauthorized participant cannot change scope; start rehearsal vs start shooting day; director remains authorized between takes; owner revokes authority; stage-hold on clear disruption, mistaken position warning, undo/release, participant exit, audit log, and wrap releases temporary restrictions. Specification only; no implemented moderation or avatar-control claim.

## Director's Set Grids — six primary tabs (user direction)
Permanent director-owned Set Grids tool, with six primary tabs on the same canonical scene map, coordinates, timeline and spatial policy:
1. Performers — individual/group blocking, marks, movement permissions, entrances/exits, authored routes and free-performance areas.
2. Cameras — camera/rig operating regions, pan/tilt/mobile constraints, coverage/continuity arcs, no-shoot-from and subject exclusions, planned camera paths.
3. Crew — crew-specific working and holding areas, reserved operating space, access and travel corridors.
4. Set — scene geometry, permanent or set-wide restrictions, obstacles, valid elevations and allowed viewpoints.
5. Lighting — fixture positions, height and orientation, light coverage/beam footprints, lighting zones, intensity/color temperature/color settings, shadow and spill constraints, lighting cues and timed transitions; distinguish authored settings from measured/rendered illumination. Allow selection of individual fixtures or groups, and link to canonical lighting controls. Use lighting data in Drone exposure/framing proposals; do not independently change lights without delegated permission. Visualize overlaps, shadows and dark areas only when renderer/lighting data supports them. Support rehearsal and cue preview.
6. Special — custom purpose-specific and temporary regions; proposed examples are effects, exceptional assignments and temporary restrictions, with director-defined labels and semantics.
All tabs support square grid, pie grid and custom shapes, adjustable altitude/time, participant/fixture/group scoping, and toggleable overlay layers for cross-department conflict review. Shared region geometry and versioned authoritative data; no competing lighting or set databases. Lighting remains a first-class layer, not a subsection of Set or Special. Menus on relevant equipment expose scoped views of the same settings. This is a UI and integration specification, not an implemented editor.

## Production permission bundles and slate (follow-on user decisions)
The authoritative production-wide decision log is [Director and Drone — December 3 design handoff](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/DIRECTOR_AND_DRONE_DESIGN_2026-12-03.md). The following decisions also govern Drone operation:
- Owner/Host retain ultimate studio authority. Director, Assistant Director, Control Room Crew, On-Set Crew and Standard Crew are production roles with default bundles of independently assignable permissions. Appointing a director for a shooting day grants the approved, production-scoped director default. Assistant Director receives its own default. Standard Crew (e.g. workshop) has no automatic need for active-set or Control Room access. Event hosts can delegate capabilities without inventing a Director or Party Planner role for social events. Exact permission matrix remains open.
- Use shared user/contextual controls with expanded authorized actions in the Control Room. Contextual Drone menus surface canonical settings; menu visibility never substitutes for server authorization. Do not assume a human director's entire permission bundle belongs to an AI director or camera operator.
- Slate Control defaults to Director and Assistant Director; it can be explicitly delegated to a slate operator. Digital automation supplies production/take identifiers and synchronized metadata; authorized edits and optional visible/audio sync markers are proposed. Read-only slate status, editing/triggering the slate, recording, action/cut and take acceptance are distinct capabilities, not implicitly granted together. Drone receives authoritative take/clock/recording references; it never owns the slate or invents take numbers.
- Consult the existing director, host-control, governance, stage, recording, timeline, lighting and slate infrastructure documented in the handoff before integration. These are recorded design decisions, not new live permissions or implemented controls.

## Proposal contract (versioned, machine-readable plus director summary)
proposal_id, revision, assignment_id, scene_id, take_id, source_revisions, rig_id, status, assumptions, validation_results, total_duration_seconds, path_length_world_units (and metres only if calibrated), timed_pose/lens/exposure trajectory, shot_segments, transitions, requested_shot_coverage, alternatives, unresolved_constraints.
Each segment: start/end time, subject IDs, shot size, composition, purpose, required/extra/transition classification, motion style, planned pose/trajectory reference, expected usable duration, feasibility, recording/exposure intent.
Show a set map with actor paths vs camera path and a synchronized timeline/preview where available; visually distinguish planned extra shots and travel. For every required shot, state covered, partial, or unmet; don't promise all covered if not validated. Report planned flight distance and duration separately from performer path distance. Explicitly flag any overhead/reposition footage that would be recorded or visible; don't imply a cut or record command.

## Approval and execution
DRAFT -> PROPOSED -> APPROVED -> EXECUTING -> REVIEW -> REVISED / ACCEPTED. BLOCKED/INVALIDATED may interrupt any pre-execution state. Director can approve, reject, request specific edits, cancel, or reclaim manual control. Approval binds exact plan revision, source revisions, rig and take. Changing approved path, required framing, timing or coverage materially requires reapproval; live minor corrections within director-approved tolerance are permitted and logged. On divergence, pause/hold or use authorized contingency, never take an unapproved new route. Existing Director/CameraManager owns Program/Preview; existing recording path owns recording. Drone executes only granted pose authority, synchronized to performance clock. No surprise live cuts or on-air rapid acquisition; unknown recording exposure is treated as visible. No automatic execution of a draft.

## Review and iteration
Record actual pose/lens/exposure, timeline sync, requested-vs-obtained framing, footage/recording references, missed shots, operator interventions and deviations. Director reviews actual footage and identifies edits with timecodes. Produce revised plan and rerun same authored take where possible; retain prior approved plan, footage and corrections. Log director feedback as training examples, not proof of model learning. Final acceptance is director's decision.

## Example proposal (illustrative, not a calculated result)
Scene 3, subject A: authored route detected. Requested medium tracking shot, close-up and wide reveal. Proposed virtual path: parallel tracking, controlled approach, then rising reveal. Include measured distance and timed segment estimates when solver has actual geometry. Additional overhead transition between positions B and C: explicitly ask director whether to keep it or use a concealed reposition. Director reviews path and shot coverage, approves exact revision, runs pass, reviews footage and requests revisions.

## Implementation gates
Current hardening branch has stationary PTZ, style control and short-horizon authored lookahead; these are not the full planner. Next: identify canonical avatar/animation/set/lighting data APIs; wire read-only snapshots; implement complete timeline sampler and deterministic rehearsal planner; generate proposal manifest and approval gate; integrate authorized virtual mobile pose paths; build review UI and feedback record. Verify actual scene/renderer/recording on Windows and offline. No claim of completed aerial flight, full-course planning, exposure automation, or seconds-level performance until measured.

## Latest cross-system clarification (December 3)
Drone is the aerial mobility configuration of the same Camera Cadet/operator, not a separate intelligence. Ground-mobile and stationary PTZ remain required selectable modes. The Cadet may consult Alex/EQ for emotional understanding; camera strategy remains the Cadet's professional responsibility under director authority. Preserve approved plan and native execution boundaries.
See [consolidated architecture](https://github.com/whatsupjosie/December/blob/main-assembly/handoffs/PUBCAST_CROSS_SYSTEM_DESIGN_2026-12-03.md). Documentation only.
```

### `modules/autonomous_camera_operator.py`

Ref: `camera-operator-hardening-2026-12-03` · blob: `cf174d68004afd231a5df7f12f000498c30b8bfd` · terminal newline: yes

```python
"""Opt-in operator of existing virtual camera sources, not a switcher.

Caller provides live scene data and verified rotation conventions.
No startup hook: the host must explicitly schedule tick and close it.
"""
from __future__ import annotations
import logging
import math

logger = logging.getLogger(__name__)
from .camera_engine import (
    CameraNode, CameraTransform, Euler, Vec3, OperatorMode,
    IntentMode, SceneGraph, ShotSpec, CameraRole, MotionConstraint, ShootingStyle,
)

class AutonomousCameraOperator:
    def __init__(self, manager, scene: SceneGraph, *, pitch_sign: int):
        if pitch_sign not in (-1, 1):
            raise ValueError("pitch_sign must be explicitly verified")
        self.manager = manager
        self.scene = scene
        self.pitch_sign = pitch_sign
        self.nodes = {}
        self._expected = {}
        self._sources = {}

    @staticmethod
    def _pose(source):
        return (tuple(source.position), tuple(source.rotation), source.fov)

    def assign(self, source_id: str, shots: list[ShotSpec], *,
               mode: OperatorMode = OperatorMode.AI_OPERATOR,
               shooting_style: ShootingStyle | None = None):
        source = self.manager.get(source_id)
        if source is None:
            raise KeyError(source_id)
        if source_id in self.nodes:
            raise ValueError("release existing operator assignment before reassigning")
        status = self.manager.status(source_id)
        if status is None or not status.online:
            raise ValueError("camera must be online")
        if source.transport.value not in ("virtual", "voxel_3d"):
            raise ValueError("external camera control requires a dedicated adapter")
        if mode not in (OperatorMode.AI_OPERATOR, OperatorMode.BOT_OPERATOR,
                        OperatorMode.SCRIPTED, OperatorMode.AUTONOMOUS_SAFE):
            raise ValueError("operator mode must be autonomous")
        if not shots:
            raise ValueError("explicit shot assignment required")
        p, r, f = self._pose(source)
        if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) for v in (*p, *r, f)) or not 1 <= f <= 179:
            raise ValueError("invalid canonical camera pose")
        if any(not isinstance(shot, ShotSpec) for shot in shots):
            raise TypeError("assignment must contain ShotSpec objects")
        if len({shot.shot_id for shot in shots}) != len(shots):
            raise ValueError("duplicate shot IDs")
        node = CameraNode(source_id, source.name, operator_mode=mode,
                          intent_mode=IntentMode.HOLD_COMPOSITION,
                          transform=CameraTransform(Vec3(*p),
                              Euler(r[0] * self.pitch_sign, r[1], r[2]), f),
                          motion_constraint=MotionConstraint.STATIONARY_PTZ,
                          shooting_style=shooting_style or ShootingStyle())
        node.load_shot_queue(shots)
        self.nodes[source_id] = node
        self._expected[source_id] = self._pose(source)
        self._sources[source_id] = source
        return node

    def release(self, source_id: str):
        self.nodes.pop(source_id, None)
        self._expected.pop(source_id, None)
        self._sources.pop(source_id, None)

    def close(self):
        self.nodes.clear()
        self._expected.clear()
        self._sources.clear()

    def tick(self, *, unexposed_sources=()):
        """Synchronously propose poses. Any external pose edit revokes ownership.

        Host must serialize ticks and manual controls on its event loop.
        Host must explicitly release before manual input, even if pose is unchanged.
        unexposed_sources must be confirmed absent from Program AND all recording/output paths.
        Omitted or uncertain exposure is treated as visible; Program is always protected.
        """
        frames = {}
        unexposed_sources = frozenset(unexposed_sources)
        for source_id, node in list(self.nodes.items()):
            try:
                if self.nodes.get(source_id) is not node:
                    continue
                source = self.manager.get(source_id)
                status = self.manager.status(source_id)
                if (source is None or source is not self._sources[source_id] or
                        source.transport.value not in ("virtual", "voxel_3d") or
                        status is None or not status.online or
                        self._pose(source) != self._expected[source_id]):
                    self.release(source_id)
                    continue
                # Read switching state for each camera, including synchronous callbacks.
                program = self.manager.get_program_source()
                preview = self.manager.get_preview_source()
                if program and program.source_id == source_id:
                    node.assign_role(CameraRole.PROGRAM)
                elif preview and preview.source_id == source_id:
                    node.assign_role(CameraRole.PREVIEW)
                else:
                    node.assign_role(CameraRole.STANDBY)
                frame = node.tick(self.scene, movement_visible=source_id not in unexposed_sources)
                t = frame.transform
                expected = (tuple(source.position),
                            (t.pitch * self.pitch_sign, t.yaw, source.rotation[2]), t.fov)
                if not all(math.isfinite(v) for v in (*expected[0], *expected[1], expected[2])) or not 1 <= t.fov <= 179:
                    raise ValueError("invalid operator output")
                # Recheck before any write: host callbacks may have reclaimed this source.
                if self.nodes.get(source_id) is not node:
                    continue
                if self.manager.get(source_id) is not source or self._pose(source) != self._expected[source_id]:
                    self.release(source_id)
                    continue
                if expected != self._expected[source_id]:
                    ok = self.manager.update_pose(source_id, rotation=expected[1], fov=t.fov)
                    if self.nodes.get(source_id) is not node:
                        continue
                    if not ok or self.manager.get(source_id) is not source or self._pose(source) != expected:
                        self.release(source_id)
                        continue
                    self._expected[source_id] = expected
                frames[source_id] = frame
            except Exception:
                if self.nodes.get(source_id) is node:
                    self.release(source_id)
                logger.exception("Camera operator released %s after failure", source_id)
        return frames
```
