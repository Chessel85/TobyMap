# Phase 6: progress ledger

The record of work on docs/plan/phase-6.md. The plan's tick boxes say what is done; this ledger says how, and where things stand.

## Current state

19 December 2026, afternoon: P6-T13e done, at the PO's word: Louisville built again and put in the PO's desktop packs folder. Not published.

* Built in 2 minutes 33 seconds: named-centres 2 seconds, write 2 minutes 6 seconds, checks 6 seconds; every other stage kept. 22.90 MB, sha256 7ccd6090...829679.
* named-centres' first real run on the planet file worked unchanged: 462 areas from relations, 32 named centres, 14 admin centres. Jefferson County: named centre "Jefferson" (38.1787, -85.6645) and admin centre Louisville (38.2542, -85.7594). Louisville the city: named centre Louisville, the same downtown point; no admin centre.
* Details for Jefferson County, from downtown: "Named centre: Jefferson, 12 kilometres south-east." and "Admin centre: Louisville, 190 metres north-west." Louisville: "Named centre: Louisville, 190 metres north-west." Louisville's own centre is its centroid, close to the county's named centre, 12 km from downtown, as the centroid is inside it; P at the county's named centre says "At the centre of Louisville."
* Areas whose centre is outside them: 294, every one with no named or admin centre, so none was put right by rule 2. By layer: 195 land use, 55 lakes (many ponds and two creeks mapped as water areas), 26 parks and public spaces, 10 schools and colleges, 4 cities (Crestwood, Hillview, Indian Hills, Watterson Park) and their 4 "Area with no neighbourhood" parts. Full list: louisville quality areas whose centre is outside them.csv in the output folder.
* The PO's old copy is kept beside the new one as louisville.pack.18dec-old in the desktop packs folder, which TobyMap does not open.

19 December 2026, later: the batch 1 checklist written, docs/checklists/phase-6-batch-1.md, with the words the core said with the rebuilt Louisville, World and England packs. One possible fault in it: 9.2, the quality report's "For 0, the named or admin centre..." reads awkwardly when the count is nothing. The PO's results go in docs/checklists/phase-6-batch-1-results.md.

19 December 2026, evening: the PO's batch 1 results read (docs/checklists/phase-6-batch-1-results.md): every step passed. Planned from them, in the plan's "Batch 1 results": P6-T13f ("the size of" after every fraction), P6-T13g (the quality report's section in plain words, with counts by layer and by distance outside), P6-T13h (explanation.md, "The centre of an area"), and DP330 (a last step for the centre rule: the nearest point inside). Checked first: Crestwood is one part with no holes, filling 59 percent of its convex hull, its centroid 58 metres outside; of the 294, 173 fill under half their hull and 263 are within 50 metres of the edge. Not a fault.

19 December 2026, late: P6-T13f, P6-T13g, P6-T13h and DP330 done.

* DP330 (PO: "Yes, move to the nearest point inside. Inside, not on the perimeter."): pack_write._nearest_inside, the nearest point of the largest part's inner buffer to the centroid, on the equal-area map; in by 25 metres, or a twentieth of the square root of the part's area for a small part, halved up to 6 times where the part is too thin, then a point on its surface. centre_from is now "nearest inside" or "nearest inside, outside too"; old packs' "neither" and "outside too" are still read. The record keeps "centroid" beside centre_from.
* Louisville built again (write 1 minute 27 seconds, checks 7 seconds; sha256 03d01649...d0db9f) and copied into the PO's packs folder, replacing the trial pack of the afternoon; louisville.pack.18dec-old is still there. All 294 centres checked inside their own area by Store.at. After Enter, P: "At the centre of Crestwood. Nearest edge 25 metres south-west."; "At the centre of Hillview. Nearest edge 25 metres north."
* Report: "Areas whose centroid is outside them: 294. None takes a named or admin centre; all 294 the nearest point inside." Centre to centroid: 225 within 50 metres, 60 from 50 to 200 metres, 9 from 200 metres to 1 kilometre (Hillview 896 metres, as it narrows near its centroid). The CSV file is now "areas whose centroid is outside them", with "metres from the centroid"; the old-named CSV removed from the output folder.
* P6-T13f: templates' reference ratios, fraction and fraction_least end "the size of".
* Glossary ("Centre (of an area)", new "Nearest point inside"), AD-21 (architecture 0.15), user experience description 0.78, pack-format.md, the data manager's guide.
* Tests: tests/mapcore and tests/mapdata, 3,740 passed.

Next:

1. Check continuous integration is green.
2. Part 4: the next batch, chosen with the PO. On 19 December the run for b44f218 (P6-T13e) passed; two runs each failed one different test that the commit did not touch: on the Mac runner, tests/desktop/test_window.py::test_tab_from_the_tabs_goes_straight_to_the_first_setting ("seek of closed file" in the Qt event loop, so probably something an earlier test left open), and in Chromium, tests/web/test_driving_page.py::test_a_slow_move_never_piles_up_and_never_keeps_a_key_waiting (a timing test). Both to be looked into if they fail again. The P6-T10 to P6-T12 runs failed on two test faults, fixed in a27e7a4: the browser pack manager tests pressed P (now position), and a desktop test expected Ctrl+Shift+P on the Mac runner, where it is Shift+Cmd+P.
   Also on the Mac runner, a different pack manager space test failed in two runs (the packs folder line read empty): the folder is filled in after the catalogue, so on a slow machine the line can still be empty. The two space tests now wait for the line, for up to 10 seconds.

19 December 2026: P6-T13a to P6-T13d done.

* The stage "named-centres" (mapdata/stages/named_centres.py), just before write in louisville, england, san-diego and world: for each area whose identifier is an OpenStreetMap relation, its first "label" and "admin_centre" node members, with name:en or name. Read from the planet file in its own process, by reading box, with the queries a[boundary] and a[place]; only the pack's own relations kept. Its GeoDesk part (relation members, their role, lon, lat and tags) is tested on a stand-in only: GeoDesk's member API is used as documented and has not yet run on the planet file. P6-T13e is its first real run.
* The test pack reads a sample file instead, tests/samples/named-centres.json (Hampshire with both, Kent with an admin centre and a nameless named centre), as the raw samples hold no relation members. Source sample-named-centres.
* The writing stage's rule (pack_write.centre_and_rule): the centroid of the largest part; if outside, the named centre, then the admin centre, each only if inside the area; else the centroid. The old "move it inside" (_inside_near) is gone. Each area whose centroid is outside is marked centre_from: named centre, admin centre, outside too, or neither. The pack keeps named_centre and admin_centre in the feature record (docs/developer/pack-format.md); no format number change yet, as the core does without them (format 6 is Part 2's).
* In the test pack 7 areas now keep a centroid outside them, all from coarse outlines: Natural Earth's Croatia, Haiti, Israel, Norway and Vietnam, and Fiji's Eastern region and Kadavu. Enter on them goes just outside, by the PO's rule.
* Details: "Named centre: Hampshire, 4.4 kilometres east." and "Admin centre: Winchester, 400 metres north-west.", after the width and height and the reference comparison; coordinates where there is no name; "here" within a metre.
* The quality report's new section, "Areas whose centre is outside them", with its CSV file; the short line counts those whose named or admin centre was used.
* AD-21 in the architecture (version 0.14).

19 December 2026: P6-T12 done: reference areas.

* Kept in Settings.reference_areas, saved with the settings as "reference_areas" ([{"id", "name", "km2"}]); a damaged entry is left out. Reset all settings keeps them, as it keeps bookmarks (decided by Claude Code: they are your own work, like bookmarks).
* Shift+R adds the area P is about (_position_area), so P and Shift+R always mean the same area.
* The comparison picks the reference area nearest in size by how many times one is the other (the log of the ratio). Its words are in templates.yaml, reference: the plan's list from a tenth to one and a half; "twice" for 2 (the plan said whole numbers; "twice" reads better than "2 times"); whole numbers above, rounded as distances are (14, 40, 120, 1,200); below a tenth, ordinals in words rounded to the ten and then the hundred ("a fiftieth", "an eighteenth", "a two hundredth", "a thousandth"), and "less than a thousandth of" below that. "Half" is "half of", and the larger ones end "the size of", so each reads as a sentence: "About 3 times the size of Hampshire."
* Keys: Shift+R everywhere; Ctrl+Shift+R on the desktop (Cmd+Shift+R on a Mac); Alt+Shift+R in browsers on Windows, Control+Shift+R in Mac browsers, as browsers reload on Ctrl+Shift+R (Cmd+Shift+R). Not tried whether a page can stop the reload: the safe choice was a key no browser uses. The key maps' guard on how many keys a derived key map lists went from 16 to 20.
* The dialog: kind "reference_areas", like the map views dialog: the core keeps a draft; reference.remove changes it and returns the list (Response.reference_areas); reference.apply keeps it; Cancel runs nothing. Desktop ReferenceAreasDialog, web openReferenceAreas. Tests: tests/mapcore/test_reference_areas.py (43), tests/desktop/test_reference_areas_desktop.py (5), and one browser test in tests/web/test_shell_page.py, passed in Chromium and Firefox on this laptop.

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
