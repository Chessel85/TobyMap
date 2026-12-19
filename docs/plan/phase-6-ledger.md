# Phase 6: progress ledger

The record of work on docs/plan/phase-6.md. The plan's tick boxes say what is done; this ledger says how, and where things stand.

## Current state

19 December 2026: P6-T11 done: Details' width and height, the line after the area line, from geodesy.box_size_m. Tests in tests/mapcore/test_width_height.py: a box at the equator, one at 60 to 62 north, Fiji's across the 180 degree line, and in Details Hampshire, Uganda, Norway, Fiji, Chukotka and in miles. Every test that reads Details still passes (13 files, 406 tests).

19 December 2026: P6-T10 done: P says where you are within an area.

* The command where.position, on P on the map, in the Orientation aids menu. Tests in tests/mapcore/test_position.py (not test_session.py, to keep that file to its own subjects).
* The area: the current feature when it is an area, otherwise the smallest area here (land in no parish left out, as Within does). The centre is centre_of, the one Enter goes to. Inside or outside is decided by Store.at, the exact test Space uses: Store.measure's own "inside" comes from the nearest part of the shape, which can be another pack tile's, and said "outside" at 51.3, -1.0 in Hampshire. Measure to (Shift+M) has the same quirk, so it can say "nearest point" where it should say "its border"; not changed here.
* "At the centre": within 2 percent of the larger of the area's width and height, and never more than 500 metres. Hampshire (86 km wide) gets 500 metres. To be tried on more sizes of area in the batch 1 checklist.
* The direction from the centre is always a compass direction, as it says where you are, not which way to go; the nearest edge's direction follows the relative directions setting, as Nearby's does.
* "the" before Ocean, Sea and Channel in names said after "of" (details.the_words): "the centre of the North Atlantic Ocean". It also changes the query builder's headings, such as "near the North Sea".
* Keys: the pack manager moved to Ctrl+Shift+P (Cmd+Shift+P on the Mac desktop). In browsers on Windows, Alt+Shift+P, as Firefox's private window is Ctrl+Shift+P and a page cannot stop it; on a Mac browser, Control+Shift+P, as Option+Shift+P types a character and Cmd+Shift+P is a private window in Firefox and Safari. Not tried in real browsers: chosen from the browsers' published key lists. The three first-start messages that said "press P" now say the key of the version in use.
* geodesy.box_size_m: a bounding box's width at its middle latitude and its height, for P now and Details' width and height (P6-T11).

19 December 2026: Part 1, batch 1 started. P6-T9 done: the five glossary words (Centre of an area, Named centre, Admin centre, Edge of an area, Reference area) are in docs/design/glossary.md under Places and shapes.
