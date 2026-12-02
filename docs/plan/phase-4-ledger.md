# Phase 4: progress ledger

The orchestrator's record of work on docs/plan/phase-4-plan.md. Only the orchestrator edits this file. Subagents never read or edit it.

Finished work items and old hand-over notes are in docs/plan/phase-4-ledger-archive.md. Read the archive only to answer a question about earlier work.

## How the work is run

* The PO's instructions are in toOrchestrate.txt (20 November 2026): one work item at a time, each by a fresh subagent, Sonnet or Opus as the plan labels it, told which files it may change; the orchestrator checks the diff and runs that area's tests, then commits under the work item's ID and pushes.
* The working tree must be clean before a subagent starts (apart from toOrchestrate.txt, the PO's). Subagents do not commit and never edit this ledger, the task list or the discussion points file unless told.
* Each subagent runs only its own area's tests. The full Python suite and the browser tests run at the end, or after a task whose changes reach widely.
* Overnight, nothing that needs the PO is started. Choices the orchestrator makes are listed under "Overnight choices for the PO".
* When the code changes are done, the world pack is rebuilt (P4-T15). The build runs from a snapshot copy of the repository (a detached git worktree, C:\Users\chess\github\Mapping-build, with paths.yaml copied in and MAPDATA_SWITCH pointing at the main folder's continue.txt), so work in the core can carry on without changing the code under the running build. mapdata imports mapcore.geo, packs, store and names, which is why.

## P4-T17 tidy-up (orchestrated from 30 November 2026)

Plan: docs/plan/phase-4-tidy-up.md. Order: T17a, T17b, other faults, bookmarks and measuring, islands and centres, smaller changes, answers in writing, data changes, rehearsal, rebuilds, checklists. Orchestrator runs on the session model; subagents on the plan's labels. Builds (T17as, T17at) and anything heavy wait for the PO's warning rules.

**Stop point (the PO, 1 December 2026):** stop before the Hampshire rehearsal, the Western Europe trial and the England and world rebuilds (P4-T17as, P4-T17at). The PO wants a conversation first about the Information panel, from informationPanelReview.txt at the repository top folder.

**Held back (the PO, 1 December 2026):** nothing that depends on a pack rebuild, and not P4-T17aa to P4-T17ae (islands, borders and centres). So held: P4-T17aa, ab, ac, ad, ae, aw (buildings), as, at, au, av. Everything else is done: P4-T17w to z, af to an, ao to aq, ax, ay, P4-T0a, ar.

### Tasks

(one line each: ID, status, model, commit, notes)

* P4-T17bi DONE, Opus, in one session the PO started directly ("CI is failing in phase 4. fix this."), so P4-T17bi1 to bi5 were not run as loop tasks. Causes and fixes, each checked by its own tests: (1) acceptance scripts where-am-i and zoom-and-step held "Zoom", which P4-T17an made "Scale": test wording updated. (2) test_contains_view.py, Seas, bays and straits 1 for 2: since P4-T17q, Contains takes each candidate's layer from the feature table, but the test made Brockenhurst a bay in its record only: the fixture now changes its layer in the table too; the code is right. (3) the two Alt key tests failed on macOS only: QKeySequence.mnemonic is always empty there, so the test reads the "&" in the label. (4) web bookmarks page: make_current waited for focus on the Bookmarks group, but P4-T17u puts it on the list's heading; the reset test waited for "All settings are reset", which P4-T17af took out, and now checks that A goes to Detailed; P4-T17w's rewrite had lost the click on Delete list in test_new_list_and_delete_asks_first. (5) a real fault, web only: Escape in the bookmark manager or bookmark list dialog sent the core's Cancel from the close event, which comes later, so a manager opened again at once still held the dropped changes; Cancel is now sent from the cancel event, at once. tests/web/test_bookmarks_page.py: 40 passed in Chromium and Firefox.
* P4-T17ba SPLIT into P4-T17ba1 to ba6 (plan section 11; the PO asked on 2 December 2026 for it to be finished, choice 1 taken), was PARKED, Opus, self, b594730. Timed first, as the task says: the Baltic's report (30,285 shores in the world pack now) builds in 1.07 s cold on the desktop, over 1 s; sorting 0.003 to 0.11 s, filtering 0.003 s. 0.82 s is reading every name, as the islands are spread across all 2,394 feature groups. Browsers not timed (slower). Kept and committed the subagent's core after review (report.py, Pack.features_of, Store.names_and_boxes, tools/time_report.py; test read count and a run-on line fixed); no shell work, panel limit of 500 unchanged. Options in docs/plan/p4-t17ba-timing-report.md: 1, names read only when needed, in the background (recommended); 2, a names record in the pack (build change, rebuild); 3, both.
* P4-T17bc SKIPPED (waits for P4-T17ba), Sonnet.
* P4-T17bg SKIPPED (waits for P4-T17ba), Sonnet.
* P4-T17am DONE, Opus, self, 330e53d. A step (and a held key's release) says the town you are near when it changes, as any other part of the place (R2): the session keeps self.near, set by _here() wherever the areas are; describer.announcement takes old_near and new_near. "Near Southampton. Hampshire", or "Near Southampton" (new template place.near_alone) when nothing else changed; nothing when you stay near it or leave its reach. A scale still never says the town. Tests in test_near_town.py; UX description 0.40, explanation.md, checklist 6.2 (steps not checked on the packs). tests/mapcore: see Current state. Could be Sonnet.
* P4-T17o PARKED (needs the PO's steps), Sonnet. Not reproduced: with the world pack at the Baltic Sea every group heading, Bordering among them, reports collapsed, unopened, opened and closed. Possibly the 10 s wait for Bordering's 29,972 islands (P4-T17q): to be retried after T17q.
* P4-T17ak DONE, Sonnet, tool uses 17. panel.next_group and panel.previous_group: Ctrl+Down and Ctrl+Up on Windows; Alt+Down and Alt+Up on both Mac maps (Control with an arrow is Mission Control). At the first or last group the heading is said again. test_keymaps cap of own keys raised 12 to 14. Checklist 9.7a, UX description, keymap.csv. 88 targeted tests passed. NVDA's own keys and real-Qt Ctrl+Down not checked; web not run.
* P4-T17aq DONE, Sonnet, tool uses 26. New section 'How the map is drawn: a jump, a step, and why the first drawing is slower' in explanation.md: jump and step draw the same way; a held key rate-limits drawings, leaves names out, lets a newer drawing replace an older; pack tile cache 256 MB desktop, 96 MB web; first drawing slower from reading and decoding pack tiles. Not checked: what else the scene builder keeps, Store.prefetch has no caller found, current timings. Docs only.
* P4-T17ap DONE, Sonnet, tool uses 6. New section 'How east works along a line of latitude' in explanation.md: the shortest way arches towards the nearer pole; 51N 0E to 51N 1E starts 89.6 degrees, 51N 0E to 51N 60E starts 65.8, arrives 114.2, peaks 55.0N; TobyMap keeps saying the setting-off direction (R8). Fixed vs cardinal mode question not answered (not verified).
* P4-T17ao DONE, Sonnet, tool uses 6. New section 'How the centre of an area is found' in explanation.md: today's bounding-box centre, France's territorial waters, Gibraltar (Enter uses the stored point on land, Within the box centre), and the centroid of the largest part (P4-T17ad) written as agreed, not built. Docs only.
* P4-T17al DONE, Sonnet, tool uses 9. Checklist phase-4-desktop.md: 2.2 lists what the PO heard, nearest first; 9.3 keeps the name Twyford and 9.4 expects Twyford_1 (10.4, 10.5 follow); 6.1 and 11.x already right, unchanged. 6.1: if the PO still hears no 'Near', that is a code fault (not checked). Docs only, no tests.

### Decisions for review

* P4-T17am: with the Speech setting "smallest", a changed town is said alone ("Near Southampton"), as the most exact part of the place; with "whole", the whole place with the town, as Space says it. A scale updates the town silently.
* P4-T17ba (answered 2 December 2026: finish it, choice 1, split into ba1 to ba6): how to meet the 1 second rule for Run report, docs/plan/p4-t17ba-timing-report.md. Recommended: names read only when needed and in the background, so opening and distance or bearing order are under 1 s, and name order and the filter under 1 s once the names are read; a names record in the pack later, with the rebuilds.
* P4-T17a: the PO chose limit plus zoom ranges (1 December 2026). Limit 500 chosen by the orchestrator; 'About N more' is an estimate (Devon about 400 high). Hierarchy Down from a county still 3 to 10 s: to be looked at with P4-T17q.
* P4-T17c: the street join covers any two of the three street layers, not only road and path (subagent's choice).
* P4-T17e: for the PO to read: docs/plan/p4-t17e-search-order.md (before and after orders). An older rule changed: from Paris, Texas, the Texas town now comes before Paris, France (France still first from 600 km away).
* P4-T17g: an exception to AD-8 (relationships worked out by the build): across packs, Contains works by shape in the core, as the build cannot store relationships between packs. Not yet written into architecture.md.
* P4-T17g: Contains on the South Downs (13 to 16 s cold) and New Forest (7.7 s cold) is still slow, and at 10 km 500 land-use areas fill Contains before any village. Both handed to P4-T17q (any group under 1 second).
* P4-T17j: Tasmania and Victoria keep their 80 m border, as it is real (Boundary Islet in Bass Strait). The PO may want to hear it said differently.
* P4-T17i: an exception to the view-limited Contains (DP188): the World list's children wholly inside are always listed. The user experience description is not yet updated for it.
* P4-T17k: 'less than 0.1 square kilometres', not the plan's 'less than 1', as 0.1 is the smallest the rounding says (an area of 0.4 is said '0.4 square kilometres').
* P4-T17q: what Contains lists at 10 km (land use crowding out villages) and the remaining slow first-time groups are left for the PO's Information panel conversation (informationPanelReview.txt).
* P4-T17s: the PO to choose: keep Moved and Something added together, switch Something added off, or raise a discussion point on ANN-2 (docs/plan/p4-t17s-two-clicks-report.md).
* P4-T17t: Ctrl+C (copy) also acts on the focused bookmark, for consistency with Delete and Cut.
* P4-T17z: pole and equator beacons still fade to silence within 100 km (SON-10, as designed); only bookmarks changed.
* P4-T17an: the bookmark manager's Scale range button is Alt+C (Alt+S is Save to a file; no Z in 'Scale range').
* P4-T17ag: with --pack, the manager shows that folder, but Install, Remove and Move still act on the settings packs folder.
* Orchestrator's lesson, 1 December 2026: never 'git commit -a' while a subagent is working; add only the ledger file by name.

## Current state

Loop run, 2 December 2026 (the PO's order: P4-T17ba, bc, bg, am): P4-T17ba PARKED after its timing failed (1.07 s cold on the desktop, over 1 s); its report core is committed (b594730) and the choices are in docs/plan/p4-t17ba-timing-report.md. P4-T17bc and P4-T17bg SKIPPED, as they wait for P4-T17ba. P4-T17am DONE. The four tasks are done. Found, not this run's: tests/mapcore/test_contains_view.py has 2 failures already on c81f9f6 ("Seas, bays and straits 1" where 2 is expected), likely from P4-T17bb; tests/mapcore after P4-T17am: 1851 passed, those 2 failed, 1 skipped. Still waiting: P4-T17ae (held), P4-T17av (after P4-T17au), P4-T17o (parked), P4-T17ba (the PO's choice). Older hand-overs are in the archive.

The PO, 2 December 2026: one bat file only, orchestrate.bat at the repository top folder, listing its tasks, at most five while this way of working is new. This run: P4-T17bi1 (Opus), then the fixes it adds, P4-T17bi2 to bi5, so continuous integration is green; any fix beyond bi5 waits. Later runs: P4-T17ba1 to ba6 (P4-T17ba split, choice 1 of its timing report taken: names read only when needed, in the background); then P4-T17bc and P4-T17bg (Sonnet). The test_contains_view.py failures were already listed in this ledger before P4-T17bb, so they are older than it; P4-T17bi1 finds their cause. Model review written in docs/plan/phase-4-tidy-up.md section 11: P4-T17ac, ax, ay and P4-T0a now Sonnet.

P4-T17bi done directly, 2 December 2026 (see its task line); continuous integration green on 4913f93 (run 46957988387: Python tests on Windows and macOS, browser tests in Chromium and Firefox, the Windows installer). The PO, 2 December 2026: orchestrate.bat now lists P4-T17ba1 to ba6, one task on each line with its model in quotes, and gives each session that one task only, never a list; a session ends Current state with Loop: go - next <the task after it>, or Loop: stop with the reason if the task does not finish, and the bat then stops before the next task.

Loop: go - next P4-T17ba1, Opus
