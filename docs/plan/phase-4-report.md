# Phase 4 report: street detail, combined packs and bookmarks

Written on 7 December 2026, when you closed Phase 4 after the web checklist in Firefox. It follows section 1.5 of the implementation plan.

## Where the phase stands

* You closed the phase on 7 December 2026, from your results in docs/checklists/phase-4-web results.txt and docs/checklists/phase-4-tidy-up-desktop results.txt. Most steps passed.
* You asked for the faults the web checklist found to be put right in Phase 5. They are listed below, under "Carried to Phase 5".
* You chose not to run the web checklist in Chrome or Edge (its section 13), and the sighted checklist was not written.
* The version is 0.1.1. No release: you want walking along streets and roads (network mode) in first.
* The detail of what was done is in docs/plan/phase-4.md, docs/plan/phase-4-plan.md, the tidy-up plan docs/plan/phase-4-tidy-up.md, and the ledger docs/plan/phase-4-ledger.md.

## What was built

* The regional pipeline and the England pack, and the Hampshire and Isle of Wight pack, with streets, paths, land use and named buildings (P4-T1, P4-T2, P4-T17aw).
* Packs opened together: one map, one search and one set of relationships over the world pack and a regional pack (P4-T3).
* The pack manager, in the desktop and the browser (P4-T6).
* Bookmarks, bookmark lists, the bookmark manager, and bookmark files as GPX and text (P4-T8, P4-T9).
* Measuring from any feature, item or bookmark (P4-T9a, P4-T17x).
* Territorial waters, and groups of islands (P4-T12, P4-T13).
* The tidy-up (P4-T17): faster start-up, Nearby and Passed over limited to the map window, the "shown from" scale for each kind of feature, Run report with its report dialog, Crossed by on the Hampshire pack, Draw the map, and the fixes from your desktop checklists.
* England built twice, identical, with the rebuild of 5 and 6 December 2026 (P4-T2e, done in P4-T17at).
* Memory: the desktop with the world and England packs together levels off at about 1.8 GB, under the 2 GB limit (P4-T7b).

## The automatic checks

* Continuous integration was green on 6 December 2026 (run 47689605620): the Python tests on Windows and macOS, the browser tests in Chromium and Firefox, and the installer. Since then only documents and checklists have changed.

## Carried to Phase 5

### Faults found in the web checklist, 7 December 2026

Each is in the web version only. The desktop does these correctly.

* Step 12.4, Earcons tab of Settings: when an earcon is switched off, its volume and file controls can still be changed. They should stay in the Tab order, be said "unavailable", and do nothing, as on the desktop (P4-T17p was done for the desktop only). The code is earconsPage in web/js/main.js.
* Step 11.2, the pack manager: "Space left in this browser:" is never heard. The browser works the amount out, but shows it in a line of text that nothing points to, so NVDA does not read it in focus mode. The fix is to link that line, and the note under the list, to the list with aria-describedby, in the pack manager code of web/js/main.js.
* Step 12.1, Draw the map from the Map menu: "Map not drawn." is not heard when switching it off, though "Map drawn." is heard when switching it on. The core does say it. The likely cause is that the focus going back to the map as the menu closes cuts the announcement off in Firefox. To be shown first with a browser test, then fixed.

### Checklist steps to correct

These were mistakes in the checklist, not faults. Correct them in the next web checklist.

* Step 3.6: a town is one point, so going to it keeps your scale. The step must make sure you are at 25 kilometres first. Whether a town should instead set a scale of its own would be a new discussion point.
* Step 4.4: Guernsey is said "crown dependency of the British Crown", the wording chosen in P3-T24d, not "country".
* Step 3.10: say why it repeats 3.9 (Escape rather than Cancel), and that in Firefox the first Escape leaves focus mode and the second closes the dialog.

### Not tested

* The web checklist in Chrome or Edge (section 13) and its overall questions (section 14).
* Step 9.9 of the web checklist (Ctrl+X on a bookmark) has no result.
* The sighted checklist was not written.

### Other work still open

* P4-T17ba6: the documents brought into line with Run report and the report dialog. (P4-T17ba3, the web report dialog, passed in your web checklist, section 6.)
* Speed in the browsers: a step at 25 kilometres over southern England with the world and England packs is 1.25 seconds in Chromium and 1.5 seconds in Firefox, and 0.55 seconds on the desktop, all over the 150 millisecond limit (NFR-1).
* The slow moment in the problems log (DP259).
* Your notes for Phase 5 in docs/checklists/phase-4-tidy-up-desktop results.txt: leaving out "Unparished area", the "Unnamed lake" entries, the labels of the scale buttons for sighted users, and a way to quickly find the direction and distance to places you know, which you want to discuss before the Phase 5 plan is written.
* P4-T6h and P4-T11b, the test release and the publish command: after network mode.
* P4-T10, the NVDA language harness: on hold.
