# Phase 5: progress ledger

The record of work on docs/plan/phase-5.md. The plan's tick boxes say what is done; this ledger says how, and where things stand.

## Current state

7 December 2026. P5-T0a to P5-T0f done. Next: P5-T7 to P5-T9 (the work carried from Phase 4) alongside P5-T1a (the network design).

DP283 to DP287 are open; work follows their recommendations until the PO answers.

## Work items

(one line each: ID, status, model, date, notes)

* P5-T0a DONE, 7 December 2026: no new version check; PySide6 was checked in Phase 4 (the PO).
* P5-T0b DONE, 7 December 2026: DP283 to DP287 added to the discussion points file with the plan.
* P5-T0c DONE, Opus, 7 December 2026: requirements catalogue 0.21, user experience description 0.45, architecture 0.13.
* P5-T0d DONE, 7 December 2026: implementation plan 1.0 (section 8 from the Phase 5 plan; P6-T8 named long-distance routes; network mode in the browsers noted in P7-T4a; one-way driving, DP247 and shortest routes in Later); glossary: network, network type, stop point, scratch journey, tripoint, and road roaming's entry updated; roadRoaming.md marked as folded into the user experience description.
* P5-T0e DONE, 7 December 2026: docs/plan/p5-t0e-keys.md. Network mode N; scratch journeys Shift+Up and Shift+Down (new), Shift+Left and Shift+Right read as scratch moves in network mode, the Shift release a command with no key; driving Ctrl+Up, Ctrl+Down (driving back, a suggestion); speed Ctrl+Page Up and Ctrl+Page Down, Alt+Page Up and Alt+Page Down in the browsers (tab switching), checked by P5-T6e's browser test; distance along a line Shift+N; Mac: Cmd+Up, Cmd+Down, Cmd+Page Up, Cmd+Page Down. Keys go into the key maps with their commands, as in Phase 4.
* P5-T0f DONE, Opus, 7 December 2026: docs/plan/p5-t0f-shift-note.md. Read from NVDA 2026.2's source (keyboardHandler, inputCore, speech): Shift down pauses or resumes, Shift+arrow cancels and clears the pause, Shift up does nothing, speak() cancels a pause before speaking. P5-T2k sends the release at once, no waiting. Checklist step for P5-T12a and P5-T12b in the note.
