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

* P4-T17o PARKED (needs the PO's steps), Sonnet. Not reproduced: with the world pack at the Baltic Sea every group heading, Bordering among them, reports collapsed, unopened, opened and closed. Possibly the 10 s wait for Bordering's 29,972 islands (P4-T17q): to be retried after T17q.
* P4-T17ak DONE, Sonnet, tool uses 17. panel.next_group and panel.previous_group: Ctrl+Down and Ctrl+Up on Windows; Alt+Down and Alt+Up on both Mac maps (Control with an arrow is Mission Control). At the first or last group the heading is said again. test_keymaps cap of own keys raised 12 to 14. Checklist 9.7a, UX description, keymap.csv. 88 targeted tests passed. NVDA's own keys and real-Qt Ctrl+Down not checked; web not run.
* P4-T17aq DONE, Sonnet, tool uses 26. New section 'How the map is drawn: a jump, a step, and why the first drawing is slower' in explanation.md: jump and step draw the same way; a held key rate-limits drawings, leaves names out, lets a newer drawing replace an older; pack tile cache 256 MB desktop, 96 MB web; first drawing slower from reading and decoding pack tiles. Not checked: what else the scene builder keeps, Store.prefetch has no caller found, current timings. Docs only.
* P4-T17ap DONE, Sonnet, tool uses 6. New section 'How east works along a line of latitude' in explanation.md: the shortest way arches towards the nearer pole; 51N 0E to 51N 1E starts 89.6 degrees, 51N 0E to 51N 60E starts 65.8, arrives 114.2, peaks 55.0N; TobyMap keeps saying the setting-off direction (R8). Fixed vs cardinal mode question not answered (not verified).
* P4-T17ao DONE, Sonnet, tool uses 6. New section 'How the centre of an area is found' in explanation.md: today's bounding-box centre, France's territorial waters, Gibraltar (Enter uses the stored point on land, Within the box centre), and the centroid of the largest part (P4-T17ad) written as agreed, not built. Docs only.
* P4-T17al DONE, Sonnet, tool uses 9. Checklist phase-4-desktop.md: 2.2 lists what the PO heard, nearest first; 9.3 keeps the name Twyford and 9.4 expects Twyford_1 (10.4, 10.5 follow); 6.1 and 11.x already right, unchanged. 6.1: if the PO still hears no 'Near', that is a code fault (not checked). Docs only, no tests.
* P4-T17an DONE, Sonnet (same subagent as af), eb9451b. Labels in templates, registry, settings.yaml say scale; ids, settings keys, code names unchanged; glossary Scale entry; UX description and checklists. 584 targeted tests passed; tests/web/test_shell_page.py changed, not run. ValueError texts in bookmarks.py and catalogue.py still say zoom (never spoken); web ids like bm-zoom kept.
* P4-T17ag DONE, Sonnet, 5831809. desktop/storage.py folder_in_use() (--pack folder, or a pack file's parent, else the packs folder); folder line a read-only field 'Packs folder and free space' in the Tab order; checklist 15.2, UX description. 42 tests passed. Web unchanged.
* P4-T17aj DONE, Sonnet (same subagent as ag), 48783c9. Core gives dialog value 'lat, lon' to 5 decimals (parses back); desktop selectAll, web select(). 2 tests fail before; 13 pass. Plain decimal, not the coordinate style setting. Web not run.
* P4-T17ah DONE, Sonnet (same subagent as ag), 2878b34. search.open saves the Search group; new search.cancel restores it (desktop reject, web Cancel and Escape); search.go drops the copy. 2 tests fail before; 102 search tests pass. keymap.csv regenerated by the orchestrator (subagent missed it). Checklist 8.5 rewritten. Web not run.
* P4-T17ai DONE, Sonnet, bfa2ab0. catalogue.groups() puts the Graticule group just after Physical features; layers() (drawing order) unchanged. Test fails before; 92 layer tests pass. Checklist 13.4. Phase 3 checklist left as history.

### Decisions for review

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

### P4-T17 resume point, 1 December 2026 (the PO clearing the session)

Read the "## P4-T17 tidy-up" section above: its stop point and held-back list. Done: P4-T17a to z, af to aj, an (o parked, v folded into w). Stopped here at the PO's word, 1 December 2026. Next: P4-T17ak, then al, am, ao to aq, ax, ay, P4-T0a, ar. Held: aa to ae, aw, as to av. The PO wants a conversation on the Information panel (informationPanelReview.txt) before any rebuild. Information panel conversation, 2 December 2026: the PO is happy with Bordering's land and water (DP226) and decided on DP227 to DP229. New tasks, after the ones above: P4-T17ba (report dialog, first 25 then Run report; timed before the shells are written), P4-T17bb (layers named First-level divisions and so on), then P4-T17bc (checklist steps for speed, after ba). The rest of informationPanelReview.txt (Contains, Overlapping, Passed over, Search results, and the scales at which each layer shows) is covered by P4-T17ba for long lists; the layer scales are still to discuss. Contains renamed "Contained by" in every case (the PO, 2 December 2026; templates panel.contains), done by the orchestrator; DP230 (Contained by: first 25 per layer in the sort order, map window, report holds all) folded into P4-T17ba; test_contains_view.py has 2 failures that were there before it (Seas, bays and straits 1, not 2), to look at. The ledger helper is a scratch script (ledger_t17.py); recreate it if the scratchpad is gone.

Loop run, 2 December 2026 (the PO): the five Sonnet tasks P4-T17ak, al, ao, ap, aq are all done. Every other task waits for the PO.

Loop: stop - the five Sonnet tasks are done

Loop run prepared, 2 December 2026 (the PO): orchestrate-next-5.bat runs five tasks, one per session, in this order: P4-T17bb (Sonnet), P4-T17ba (Opus), P4-T17bc (Sonnet), P4-T17bg (Sonnet), P4-T17am (Opus). P4-T17bc and P4-T17bg need P4-T17ba first. Still waiting: P4-T17ae (held), P4-T17av (after P4-T17au), P4-T17o (parked).

Loop run, 2 December 2026: P4-T17bb DONE (Sonnet, self, b83cf1f): layer names by level set in mapcore/layers/catalogue.py (LEVEL_LAYERS, templates layers.level_names); wording tests, glossary, explanation, UX description and the Phase 4 checklist updated. Light tests only: 106 passed in the files touched, and the mapcore and desktop suites passed apart from the 10 wording failures now fixed. Next: P4-T17ba (Opus), then bc, bg, am.

Session 2, 2 December 2026: P4-T17ba not done. The Sonnet session handed it to an Opus subagent in the background, and claude -p stopped the subagent after 10 minutes (80 tool uses, 7.3 million tokens). The loop then stopped, as the ledger had not changed. From now on each loop session runs on the model its Loop line names and never starts a subagent (orchestrate skill, section 7).

Hand-over for P4-T17ba (not checked, not committed): the stopped subagent left new files mapcore/report.py (the report's items as arrays, rows asked for by the shells, sort by nearest, bearing or name, filter) and tools/time_report.py, and changes to mapcore/packs/pack.py (71 lines), mapcore/store/store.py (26 lines) and tests/mapcore/test_feature_table.py (13 lines). No shell work. Next step: review these against the task's text, run their tests, then keep, finish or replace them.

Loop: go - next P4-T17ba, Opus
