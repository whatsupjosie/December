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
