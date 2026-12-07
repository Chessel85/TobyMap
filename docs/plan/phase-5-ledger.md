# Phase 5: progress ledger

The record of work on docs/plan/phase-5.md. The plan's tick boxes say what is done; this ledger says how, and where things stand.

## Current state

7 December 2026. P5-T0a to P5-T0f, P5-T1a and P5-T1b done. Next: P5-T1c (roads and paths, the network stage), and P5-T7 to P5-T9 (the work carried from Phase 4).

DP283 to DP287 are open; work follows their recommendations until the PO answers.

## Work items

(one line each: ID, status, model, date, notes)

* P5-T0a DONE, 7 December 2026: no new version check; PySide6 was checked in Phase 4 (the PO).
* P5-T0b DONE, 7 December 2026: DP283 to DP287 added to the discussion points file with the plan.
* P5-T0c DONE, Opus, 7 December 2026: requirements catalogue 0.21, user experience description 0.45, architecture 0.13.
* P5-T0d DONE, 7 December 2026: implementation plan 1.0 (section 8 from the Phase 5 plan; P6-T8 named long-distance routes; network mode in the browsers noted in P7-T4a; one-way driving, DP247 and shortest routes in Later); glossary: network, network type, stop point, scratch journey, tripoint, and road roaming's entry updated; roadRoaming.md marked as folded into the user experience description.
* P5-T0e DONE, 7 December 2026: docs/plan/p5-t0e-keys.md. Network mode N; scratch journeys Shift+Up and Shift+Down (new), Shift+Left and Shift+Right read as scratch moves in network mode, the Shift release a command with no key; driving Ctrl+Up, Ctrl+Down (driving back, a suggestion); speed Ctrl+Page Up and Ctrl+Page Down, Alt+Page Up and Alt+Page Down in the browsers (tab switching), checked by P5-T6e's browser test; distance along a line Shift+N; Mac: Cmd+Up, Cmd+Down, Cmd+Page Up, Cmd+Page Down. Keys go into the key maps with their commands, as in Phase 4.
* P5-T0f DONE, Opus, 7 December 2026: docs/plan/p5-t0f-shift-note.md. Read from NVDA 2026.2's source (keyboardHandler, inputCore, speech): Shift down pauses or resumes, Shift+arrow cancels and clears the pause, Shift up does nothing, speak() cancels a pause before speaking. P5-T2k sends the release at once, no waiting. Checklist step for P5-T12a and P5-T12b in the note.
* P5-T1a DONE, Opus, 7 December 2026: docs/plan/p5-t1-design.md. A point is known by its position in ten-millionths of a degree, as GeoDesk keeps no numbers for untagged points; one network for roads and paths with each link's class (road, service, path), so the paths setting only hides links; name change points; merging by a link under 20 m, never a dead end, at most 50 m across; dual carriageways paired, not drawn as one; roundabouts to 120 m across; optional records network and network/T/X/Y at tile level 13 (10 in the world pack), format number unchanged; edge points for joining packs. England estimated at 250 to 450 MB for the network, so possibly over DP285's 1,400 MB; the Hampshire trial measures it. World pack roads are motorways and trunk roads only (it has no primary roads, whatever DP287's text says). Glossary: name change point, edge point.
* P5-T1b DONE, Sonnet's item done by Opus, 7 December 2026: tools/make_network_samples.py writes tests/samples/network/network-west.geojson and network-east.geojson (made up, GPL-3.0, raw samples' form) and outlines/network-west.poly and network-east.poly; tests/tools/test_network_samples.py (14 tests) checks the files byte for byte and each case from the shared points. Sources and test packs for them come with P5-T1i.
