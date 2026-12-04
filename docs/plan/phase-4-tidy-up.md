# Phase 4 tidy-up plan

Written on 30 November 2026, from your Phase 4 desktop checklist results (docs/checklists/phase-4-results.txt) and the notes you wrote the same day in toDo.txt. The work is task P4-T17. Its record of progress will be docs/plan/phase-4-ledger.md, as for the rest of Phase 4.

You answered the questions R1 to R10 on 30 November 2026, in this file, and commented on Church Lane, centres and the bookmark dialogs. The tasks are written to match.

## The plan

The plan has ten parts:

1. Faults: the hang, crashes, wrong items, wrong words and speed, P4-T17a to P4-T17s.
2. Bookmarks and measuring, P4-T17t to P4-T17z.
3. Islands, borders and centres, P4-T17aa to P4-T17ae.
4. Smaller changes you asked for, including zoom becoming scale, P4-T17af to P4-T17an.
5. Answers in writing, P4-T17ao to P4-T17aq.
6. New work from your answers: buildings, "Draw the map", Accessible Atlas, Nearby matching the map window, newer versions, the report dialog, layers named by level, checklist steps for speed, Overlapping in the window, lines crossing lines, Passed over by layer, bookmark lists as routes and a "shown from" scale for each feature, P4-T17aw to P4-T17bh and P4-T0a.
7. Your answers to R1 to R10.
8. For later phases, and the data manager's tutorial, P4-T17ar.
9. Carried from Phase 4.
10. Builds and testing again, P4-T17as to P4-T17av.

In all: 60 tasks, 36 for Opus and 24 for Sonnet.

The order of work:

1. The Somerset hang and the crash and hang log first (P4-T17a, P4-T17b), as they lose your place.
2. The other faults, the bookmark changes and the new settings, all in the core and the shells, no build needed.
3. The answers in writing, and the Accessible Atlas note.
4. The data changes, buildings among them, rehearsed on Hampshire and the Western Europe trial. Buildings are points; the outlines' size is only estimated.
5. One England rebuild and one world rebuild at the end, with everything that changes a pack. I tell you before the laptop gets sluggish.
6. A short desktop checklist, then the web and sighted checklists.

## Who does each task

As before: Opus does anything that changes what is stored in a pack, design choices, speed work, crashes whose cause is not known, and the builds. Sonnet does changes in the core and the shells that follow a clear definition, such as wording, dialogs, keys and sorting. Opus checks each Sonnet task and runs its tests before it is committed.

## 1. Faults

### Crashes and hangs

* P4-T17a, Opus: Windows said TobyMap was not responding when you pressed Enter on Somerset in the World list (Europe, United Kingdom, England, Somerset). "Not responding" means the window's thread was busy too long, a hang rather than a crash. Reproduce with both packs, time what Enter does, find the cause, and fix it with a test that fails before. Somerset is held by both packs, so the merging of the two packs (P4-T3b) and the wide reading fixed in P4-T3h are the first suspects. (Checklist 17.11.)
* P4-T17b, Opus: The other crash, of which you have no details, and the times the map seemed to hang so you restarted it. TobyMap gets a crash and hang log, in a file in the settings folder: any error, with what was being done; and, if the window's thread is busy for more than 5 seconds, where it is busy. Then the next one can be found without your having to remember anything. (19.1; toDo.txt.)

### Wrong or repeated items

* P4-T17c, Opus: One thing listed once. Nearby at the Buttercross had "telephone, 52 metres north-west" twice; at Twyford, "Church Lane" twice; search for winchester cathedral listed "Swift's Lake" three times. (2.2, 3.4, 8.7.)
  * Church Lane, as you asked: OpenStreetMap draws a street as a chain of short lines. Most of Church Lane is marked as a road; its last part is marked as a path, perhaps because it narrows to a footway. The England pack puts roads in the Streets layer and paths in the Paths layer, and joins the parts of a street only within one layer. So Twyford's one Church Lane became two features, one in each layer, and Nearby listed both.
  * The fix, as you decided on 30 November 2026: when a road part and a path part have the same name and touch, they are one feature, Church Lane, listed once in Nearby, search and Passed over. Each part keeps its kind, so where you are on the path part you hear "Church Lane, path", and on the road part "Church Lane, road". The point where the two parts meet is kept, so in network mode (Phase 5) you can go to it and travel down either. This is only for parts with the same name; a road and a path are not joined as a general rule. Needs the England pack rebuilt.
  * The telephones and Swift's Lake are found the same way: either two features in OpenStreetMap at one place (such as a phone box drawn as a point and as a building), or one feature held twice. If two at one place, they are listed once in Nearby.
* P4-T17d, Opus: Search for jewry street does not find Winchester's Jewry Street, only a bus stop, a post box and a car park named after it. The street is stored under its number, the B3040, and its name is not in the search index. A road with a number and a name is found by both. Needs the England pack rebuilt. (8.8.)
* P4-T17e, Opus: Search order. For twyford, the village of Twyford near you came about sixth, below Twyfords farther away. For a name with several matches equally good, a place you are near, or a town or village, comes before one farther away or a lesser kind. Tried on twyford, winchester, newport and richmond, with the orders written for you before it is kept. (8.6.)
* P4-T17f, Opus: The Channel Islands' Contains lists 101 seas, bays and straits and 24 counties, which is too many. I check every one, as you asked, and write what I find: which belong, which do not, and why the others got in. The likely cause is that the group's outline reaches 3 kilometres out to sea, so everything along its edge counts as inside. Fixed in the core if the rule is wrong, or in the build if the outline is. (14.7.)
* P4-T17g, Opus: Exmoor contains nothing. Villages, farms and streets lie inside Exmoor, so its Contains should list them. Exmoor comes from the world pack and the villages from the England pack, and Contains may only look in the pack Exmoor came from. Found and fixed, and the same checked for the South Downs and the New Forest. Your question on whether Exmoor is like a Swiss cheese, with holes where the villages are, is answered in the same work, from its stored outline. (16.4.)
* P4-T17h, Opus: Bordering England lists about 30 stretches with Wales and as many with Scotland, where you expected one or two. Found out what they are, probably each place the border leaves and rejoins a river or the coast, and joined into one shared border for each neighbour, with its ends. (16.3.)
* P4-T17i, Opus: Malaysia is in Asia in the World list and search, but Asia's Bordering, Contains and Overlapping do not list it. Found out why for Malaysia, then checked for every country against its continent, with a list of every country that differs. (toDo.txt.)
* P4-T17j, Opus: Tasmania and Victoria are said to share a border of 80 metres, though Bass Strait lies between them. Probably the two states' outlines meet at sea, as the states' waters touch. A border at sea is not said as a shared border on land; checked for every pair of areas. (toDo.txt.)
* P4-T17k, Opus: Isla de Narza, part of Colombia, with an area of 0 square kilometres. Found what it is; a feature whose area rounds to 0 is said as "less than 1 square kilometre" or left out if it is a fault in the data. (toDo.txt.)
* P4-T17l, Opus: Edinburgh is not found by search. Found why, fixed, and the capitals and largest towns of every country of Europe searched for by script, so others missing are found too. (toDo.txt.)

### Wrong words or no words

* P4-T17m, Sonnet: Go to on the desktop does not say "Near Carlisle", though the core does; and "Unparished area" was not said at 25 kilometres. The second is right: a parish is said only from 10 kilometres in. The first is a fault in how the desktop speaks Go to's answer. The checklist's words are corrected. (6.1.)
* P4-T17n, Sonnet: Opening a file that is not a bookmark file says nothing on the desktop. It says "This is not a bookmark file" and why, as the core already writes. (12.5.)
* P4-T17o, Sonnet: In the Information panel on the Baltic Sea, Bordering does not say "collapsed" when collapsed, as the other groups do. (toDo.txt.)
* P4-T17p, Sonnet: In the Earcons tab of Settings, an earcon switched off makes its volume and file controls disabled, so Tab skips them. They stay in the Tab order and are said "unavailable", as the Map views buttons are (P4-T14g). Every dialog checked for the same. (toDo.txt.)

### Speed

* P4-T17q, Opus: Bordering on the Baltic Sea took about 10 seconds, as it lists 29,972 islands, and Ctrl+S took as long again. The islands are counted and sorted once, the group shows its first items at once, and a sort reuses what is already measured. Aim: under 1 second for any group. (toDo.txt.)
* P4-T17r, Opus: Start-up took about 9 seconds on a first start and 4 seconds after (1.1), and you have seen about 10 seconds since. Timed part by part with both packs, cold and warm, with what can be done later or in the background, such as reading the search index after the first place is said. (1.1; toDo.txt.)
* P4-T17s, Opus: One tap of Right gave two clicks in South America at 2,500 kilometres, step 100 kilometres, at 2.3 north, 66.2 west. P4-T16 fixed this in the south of England on 30 November. If your note is from before P4-T16, it is checked there with the world pack alone; if after, it is a new fault. Tell me which, if you know. (toDo.txt.)

## 2. Bookmarks and measuring

* P4-T17t, Sonnet: Delete and Ctrl+X work on the bookmark the focus is on in the Bookmarks group, not only on the current bookmark. Ctrl+X says only "Cut." (10.4, 10.5.)
* P4-T17u, Sonnet: After Enter on an item inside a subgroup, the focus goes to that subgroup's heading, such as "Walks", not the group's heading, "Bookmarks". In every group that has subgroups, in both shells. (10.5.)
* P4-T17v, Sonnet: Moving a bookmark to another list and back numbers its name, Buttercross_1, as if it clashed with itself. A bookmark that moves keeps its name unless another bookmark has it. (10.10.)
* P4-T17w, Opus: The bookmark manager and the bookmark list dialog, as you set out (10.7, 10.10):
  * OK and Cancel, not Close (your decision, 30 November 2026). Nothing you do in the manager, or in a bookmark list dialog opened from it, changes your bookmarks until you press the manager's OK. Cancel, or Escape, leaves them as they were when the manager opened. The bookmark list dialog's own OK keeps its changes for the manager to save; its Cancel drops them. Save to a file writes the file at once, as it changes no bookmark. OK is the default button, so Enter in the list still opens the list, as now. Opus, as the changes are held aside until OK, which touches every button of both dialogs.
  * The manager opens saying only "Bookmark manager", once, and the focus is on the first list, so NVDA reads it.
  * Each button has its key: Alt+O Open list, Alt+N New list, Alt+R Rename, Alt+U Move up, Alt+D Move down, Alt+T Delete list, Alt+Z Zoom range, Alt+S Save to a file, and Alt+L Load a file, renamed from "Open a file".
  * The bookmark list dialog: Alt+O moves to the Other list box, Alt+C Copy to list, Alt+M Move to list, Alt+T Delete.
  * Copy, Move and Delete say nothing; the list you are on tells you.
  * Save to a file opens saying only "Select", with the focus on the first choice, and a Save button that opens the Save box.
  * Alt with a letter for each button is standard Windows practice, not old-style.
* P4-T17x, Opus: Measuring, as agreed in R1: Ctrl+Shift+M sets the start (where you are on the map, or the item or bookmark the focus is on); Shift+M on the map gives the distance and direction from the start to where you are; Shift+M on an item, from the start to the item; both keys work in the map and in the Information panel; Ctrl+Shift+M twice in the same place ends measuring. (11.1 to 11.5.)
* P4-T17y, Sonnet: The voice at 0 metres. A bookmark you are at, said "here", used the voice from behind. Anything at 0 metres, or said "here", uses the plain voice from the centre. (9.7.)
* P4-T17z, Opus: The beacon from a bookmark was silent near the Buttercross and heard only tens of miles away. The beacon is always heard, at any distance; when you are on it, it plays from straight ahead at its usual pitch. (10.3.)

## 3. Islands, borders and centres

* P4-T17aa, Opus: The Bailiwick of Guernsey said differently from the island of Guernsey, such as "Bailiwick of Guernsey", from OpenStreetMap's official name. Jersey checked the same. Needs a build. (14.2.) Done on 4 December 2026: a generic rule, the new official-names stage; Jersey, the country, is the same land as the island, so it is left to P4-T17ab.
* P4-T17ab, Opus: An island and a political area that are the same land, as agreed in R3: said once, with both kinds where kinds are said, such as "Isle of Wight, island and county of England"; in its political place in the Political view and its physical place in the Physical view; found by search under either kind. Sark, the Isle of Wight, the Isles of Scilly, St Mary's, Anglesey. (14.4, 14.9.) Done on 4 December 2026, in the core with no build: Space and Within already said it once in its view's place; the kinds are now joined wherever a kind is said, and search narrowed to one kind finds it through the other's row. Anglesey is left as two places, as the county holds Holy Island too and is not the same land as the island.
* P4-T17ac, Sonnet (was Opus, model review of 2 December 2026): Territorial waters before the ocean in Within. Within is "smallest first", but it sorts by layer before size, and Territorial waters is a layer after the oceans. Within sorts by the area's size alone, so the Territorial waters of France, smaller than the North Atlantic Ocean, come before it. (13.2.) Done on 3 December 2026.
* P4-T17ad, Opus: The centre of an area, as you decided on 30 November 2026: the centroid (the middle of the area) of its largest part. For an area in one part, that is the centroid of the whole area; for a country of several parts, the centroid of the largest, so the United Kingdom's centre is in Great Britain. If the centroid falls outside the part, as it can for a crescent-shaped bay, the nearest point inside the part is used instead, so Enter never puts you outside the area. Worked out by the build and stored, and used by Within's distance and by Enter alike. Needs a build. To revisit once you have used the map more (your note of 30 November 2026). (13.2; toDo.txt, the Baltic Sea and Gibraltar.) Done on 4 December 2026: the writing stage stores the centre as each area's point, found on an equal-area map; Within, Enter, Space, search and hierarchy mode all use it. Needs the next build to reach the packs; with packs built before, Within measures to their old point on the land, so Within and Enter already agree. The Run report dialog still measures to each box's middle, as it reads no records.
* P4-T17ae, Sonnet: The coast in Bordering gets its share of the whole border, as the neighbours do: "Coast, 8,510 kilometres, 93 percent". (toDo.txt.) Done on 3 December 2026.

## 4. Smaller changes you asked for

* P4-T17af, Sonnet: P4-T14f, your answers on the "Not sure" list in docs/plan/p4-t14f-messages.md: "Current layer: {layer}." alone; Reset all settings says only the place; the verbosity presets say only their name, such as "Terse."; "Facing ..." kept after Type a bearing; Enter in hierarchy mode silent. The rest of that file is parked: you flag wordiness as you meet it. (16.2.)
* P4-T17ag, Sonnet: The pack manager says the folder in use. It said C:\Users\chess\AppData\Roaming\TobyMap Packs, though TobyMap was started with --pack E:\osmdata\tobymap\output\two-packs. With --pack, that folder is the one shown. The packs folder line is also put in the Tab order as a read-only field, so it is read without object navigation. (15.2.)
* P4-T17ah, Sonnet: Search's Cancel leaves the Search group as it was. Results seen while typing are not kept when you cancel. (8.5.)
* P4-T17ai, Sonnet: Graticules moved to just below Physical features in the Layers list. (13.4.)
* P4-T17aj, Sonnet: The Go to coordinates dialog opens with the current coordinates filled in and selected, so typing replaces them. (toDo.txt.)
* P4-T17ak, Sonnet: Moving between the Information panel's groups quickly. Recommended: Ctrl+Down and Ctrl+Up go to the next and previous group's heading, which NVDA does not use in a tree view; checked against NVDA's and the browsers' keys first, and in the command registry (AD-3). Comma and full stop are kept free, as first-letter navigation in a tree uses them. (toDo.txt.)
* P4-T17al, Sonnet: The checklist steps you found wrong: 2.2's expected Nearby list, 6.1's words, 9.4 (which needs a bookmark named Twyford first), and 11.x once measuring is redone.
* P4-T17am, Opus: "Near" on a step, as you answered in R2: the town you are near is treated as any other part of the place. A step that leaves you near the same town does not say it again; a step from near Eastleigh to near Southampton says "Near Southampton". (16.1.)
* P4-T17an, Sonnet: Zoom becomes scale (R6). Every word the application says or shows, in the templates, dialogs, menus, settings, glossary, user experience description and checklists: "Zoom 25 kilometres" becomes "Scale 25 kilometres", with the same meaning. Page Up and Page Down keep their keys; the commands' names change to match, such as "Scale out" and "Scale in". The names inside the code and the settings file stay, so your settings are kept. The approved wording in tests/mapcore/test_session.py changes with it. (10.8.)

Your answer to R5: Nearby stays nearest first, whatever the feature. Only the checklist's step 2.2 changes (P4-T17al).

## 5. Answers in writing

Each goes in docs/design/explanation.md as a new section, and you are told when it is there.

* P4-T17ao, Sonnet: How the centre of an area is found. Today it is the middle of the rectangle round the area (its bounding box). So the Territorial waters of France, which run from the Channel round to the Mediterranean, have their centre 500 kilometres south-east, in the middle of France; and why Enter on Gibraltar and Within's centre were 440 metres apart, found out first. Then the change to the centroid of the largest part (P4-T17ad), and why. (13.2; toDo.txt.)
* P4-T17ap, Sonnet: East along a line of latitude. When two places are on the same latitude, the shortest way between them, the great circle, does not run along the latitude: it bends towards the nearer pole. So the direction at the start is not exactly east, but north of east in the northern hemisphere. TobyMap says the direction you would set off in on the shortest way. The difference is small for places close together and large for places far apart. Written with a worked example. Kept as it is (R8), and looked at again if users find it confusing. (toDo.txt.)
* P4-T17aq, Sonnet: How the map is drawn: what is drawn at a jump against a step, what is kept from one drawing to the next, and why the first drawing of an area is slower. (toDo.txt.)

## 6. New work from your answers

* P4-T17aw, Opus: A Buildings layer (R7). Named buildings only; anything unnamed is left out. Each is a point for now, so it is small and shows in Nearby, with its kind where OpenStreetMap gives one, such as church, fire station, school or town hall. Points it is (your decision, 30 November 2026): the layer is built as points, and England is rebuilt with them without waiting for you. Outlines are only estimated: from the Hampshire rehearsal, the England pack's size as points and the size it would be with outlines kept where there is one, written in the ledger for you to read later. No outline is stored. Its earcon and drawing as other layers (P4-T1i). Needs the England pack rebuilt. (3.1.)
* P4-T17ax, Sonnet (was Opus, model review of 2 December 2026): "Draw the map", a setting (R9). Off: the map is not drawn and no drawing work is done, so stepping is quicker and memory lower; the map region stays, with its accessible name giving the current location as now, and a plain background. On at first; Reset all settings switches it on. In the Map menu and Settings, both shells; a command in the registry (AD-3). Timed on and off, with both packs, on a walk. (toDo.txt.)
* P4-T17ay, Sonnet (was Opus, model review of 2 December 2026): Lessons from Accessible Atlas (R10). Read the code and data in the folder "accessible atlas" beside the Mapping folder, and write a short note, docs/plan/p4-t17ay-accessible-atlas-note.md: what it does well, what TobyMap does differently, and what could be learned. Read only; nothing is copied from it into TobyMap, as its licence is not known. Done on 3 December 2026; the note is in place.
* P4-T17az, Opus: Nearby matches the map window (your answer in informationPanelReview.txt, 1 December 2026). Today Nearby looks in a circle round you whose radius is the scale distance. It should look in the map window instead, and never list a feature wholly outside it. A feature counts when any part of it is in the window: the search reaches the window's farthest corner, and each feature found is tested against the window's outline on the map's own projection, its bounding box first, so the cost stays small. The count stays as it is, from 1 to 30, all kinds in one list. Look around follows, as it plays Nearby's items. Both shells, as the window size already reaches the core (map_size). Timed before and after on a walk at 2.5, 25 and 250 kilometres, with both packs. The Information panel's explanation is updated to match. NAV-13, INF-3. Done on 3 December 2026; Contained by's window limit (DP230) with it.
* P4-T17ba, Opus, split into P4-T17ba1 to ba6 in section 11: The report dialog for long lists (DP227, 2 December 2026). Any Information panel group with more than 25 items lists its first 25, then a 26th line, "Run report"; this replaces the limit of 500 (P4-T17a, P4-T17q). Enter on Run report opens a report dialog with every item of that group: its title names the group and the feature, such as "Shores of the Baltic Sea, 29,972 items". It has a list of all the items, each with its distance and bearing; a sort choice, nearest, bearing or name; a filter box that narrows the list to items whose name holds what is typed, case and accents ignored; the count of items shown; Go to, which moves to the chosen item as Enter in the panel does; and Close (ACC-7). Distance and bearing are to each feature's stored centre (P4-T17ad when built), so no outline is read; the dialog says "distance to its centre". The core builds and sorts the list (AD-1, AD-2); the commands are in the registry (AD-3) and the words in the templates (3.4). The desktop list is a model-based view that fills only the rows in view; the web list puts only the rows in view into the page, and both tell the screen reader the position, such as "1 of 29,972". Timed first, before the shells are written: the Baltic's 29,972 islands built, sorted each way and filtered by one letter, each under 1 second on the desktop and in Chromium and Firefox. If the timing fails, stop and report rather than ship it. Groups it covers: Bordering, Contained by, Overlapping, Passed over, Search results and Bookmarks. Bookmarks (DP236, 2 December 2026): not limited by the map window; under each list's heading its first 25 in the group's sort order, then Run report holding the whole list; on the map, bookmarks join the drawing limit (DRAW_LIMIT), names left out where they would overlap; opening a file of more than 1,000 bookmarks says how many and suggests the list's zoom range, with no hard limit; timed with made-up lists of 50,000 bookmarks spread across the globe, in one small area, and in clusters across the globe, open while stepping, on the desktop and both browsers. Search results (DP235, 2 December 2026): not limited by the map window; the first 25 then Run report for every way of filling the group, search by name, Browse by category and the query builder; the report holds all that Browse by category or a query finds, with no limit of 2,000 (BROWSE_LIMIT goes), and for a search by name its best 500 matches; the search dialog's own list shows 25, up from 20 (SEARCH_LIMIT). To pick the first 25 nearest of thousands, the core sorts by stored centre and measures only those 25 to their real shape, so an open group does at most 25 nearest-point searches after a move. The first 25 are the first in the group's current sort order, so Ctrl+S changes which 25 are shown. Contained by (DP230): under each layer heading its own first 25, then Run report, so land use no longer crowds out villages; the panel lists only features in the map window, tested as P4-T17az does for Nearby, not the circle of the scale distance; its report holds everything wholly inside the feature, with no window limit. The group was renamed Contained by in the templates on 2 December 2026; this task brings the user experience description, the requirements catalogue (INF-4, ANN-7), explanation.md and the glossary into line with the new name and rules. INF-3, INF-4, INF-10, ACC-7.
* P4-T17bb, Sonnet: The layers of government named by level (DP229, 2 December 2026). Regions becomes First-level divisions, Counties Second-level divisions, Districts Third-level divisions and Parishes Fourth-level divisions, in the layer settings, the Layers list, headings such as "Second-level divisions 2", the details words and the templates. Layer ids, settings keys and the tiers record stay as they are, and a single area is still said in its country's words: "Somerset, county of England". Packs already built carry the old names, so the core says the new names for these four layer ids whatever the pack holds, until the rebuilds. The glossary, user experience description, explanation.md and checklists follow. Light tests for wording (the Python tests that hold the words).
* P4-T17bc, Sonnet: Checklist steps for speed (DP228), after P4-T17ba. A few steps in the Phase 4 desktop checklist, each with a place, a scale, a group and an aim of under 1 second: Bordering on the Baltic Sea and Run report there, sorted each way and filtered; Contains on the South Downs and the New Forest; Down from Somerset; Within, Nearby and Passed over on the Baltic at 1,000 km. A long hold at street scale, such as 30 km from Winchester towards Salisbury at 2.5 km, with Passed over open, and a key pressed while its search runs (DP233). Each step says what to listen for if it is slow.
* P4-T17bd, Opus: Overlapping limited to the map window, with a heading that follows the current feature (DP231, 2 December 2026), after P4-T17az and with or after P4-T17ba. One group on Shift+5: "Overlapping Somerset" for an area, with its subgroups as now (areas by layer, lines crossing its border, lines along its border); "Crossings of River Itchen" for a line, with "Passes through" (the areas, in order from its start) and "Crossed by" (lines crossing or joining it, from P4-T17be, nearest first); none for a place. The panel lists only items whose layer is on and inside its scale range, that pass the size rule, and that have some part in the map window, tested as P4-T17az does; a line crossing an area's border is listed when one of its crossing points is in the window, and opened lists only those. First 25 then Run report (P4-T17ba); the report holds everything, with no window or scale limit. Timed before and after on England, Europe, Somerset and the M5, open while stepping at 2.5, 25 and 250 kilometres, both packs, desktop and both browsers. Words in the templates; explanation.md, the user experience description, the requirements catalogue (INF-5, INF-6, INF-10, ANN-7) and the glossary brought into line. INF-5, INF-6, INF-10. Done on 3 December 2026; Crossed by waits for P4-T17be.
* P4-T17be, Opus: Lines crossing and joining lines, a trial on the Hampshire and Isle of Wight pack (DP232, 2 December 2026). A new build stage finds every place where two lines cross or meet, of every line layer, streets, paths and streams included. Each crossing keeps its point and its kind where OpenStreetMap gives it, from the sections that meet there: bridge, tunnel, ford, culvert, level crossing; each joining its kind: junction of roads, flows into. Joinings are kept so Phase 5's driving can build on them. Rehearsed alone on the data on disk (fingerprints checked first); nothing rebuilt for England or the world. Report in the ledger: the stage's time and peak memory, the bytes it adds to the pack, counts by pair of layers and by kind, how often OpenStreetMap gives the kind, worked examples (what crosses the River Itchen, how the M3 joins other roads, what Crossed by would list for a Winchester street at 2.5, 25 and 250 kilometres), and an England estimate pro rata to area. The England and world rebuilds wait for your yes on the report. DAT, INF-6. Done on 4 December 2026: the stage line-crossings, in the Hampshire pack only; the report is in the ledger, and your yes is asked in DP240.
* P4-T17bf, Opus: Passed over grouped by layer, and a search a key can stop (DP233, 2 December 2026), with or after P4-T17ba. Passed over keeps covering the whole move, a held key's whole run, not limited by the window, from layers on and in their scale range, areas passing the size rule. It gets a subgroup for each layer, in the layer order, each with its first 25 in the group's sort order (nearest first), then Run report, whose report holds every item of the move. On the web, the search along the path is done in parts, handing back to the worker between them, so a key pressed during it stops it and is answered at once, as on the desktop; the shells' code stays thin (AD-1). When the group is closed and its earcon is off, the search waits (DP234, 2 December 2026): the move's path is kept, a held key's whole run as one, and nothing is searched while you step, so a long hold is never slowed; opening the group runs the search then, for the last move only, which may take up to a second after a long hold, and a key pressed meanwhile stops it as above. If the group is open, or its earcon is on, the search runs after each move as now, as the earcon and the heading's count need it. Timed before and after: the 30 km hold from Winchester towards Salisbury at 2.5 km (120 steps, 257 items, 0.8 seconds on the desktop on 2 December 2026), and 20 held steps at 25, 250 and 1,000 kilometres, desktop and both browsers; a key pressed during the search answered within 0.15 seconds (NFR-1). explanation.md corrected: its first order is nearest first (P4-T14h), not along the path, and says when the search waits. Also timed: the 30 km hold with the group closed and its earcon off, then the time to open the group. ANN-2, INF-10, NFR-1. Done on 3 December 2026.
* P4-T17bg, Sonnet: Bookmark lists as routes (DP236, 2 December 2026), after P4-T17ba. The bookmark manager gets a check box for each list, "Route: the order of its bookmarks matters", off for a new list. A route list starts in its own order in the Bookmarks group, each item numbered, "3 of 12, Kings Worthy, 2 kilometres north"; Ctrl+S adds "route order" to the sorts it cycles through; its first 25 and its report follow that order. Any other list starts nearest first. Saving: a route list as GPX is a route (rte, its points rtept, in order), which walking apps read as a sequence; other lists stay waypoints (wpt). GeoJSON keeps the mark as "route" in the list's entry in TobyMap's own member, so its own file and a saved list keep it. Opening: a GPX route opens as a route list, named from the route's name, instead of being left out; a GPX file of waypoints opens as before, not a route; GPX tracks stay left out and counted. The words in the templates; the user experience description, the requirements catalogue (USR-3, USR-5) and explanation.md follow. Tests first: the order kept through save and open in both formats, a route read from a GPX file from another program, and the sorts. USR-3, USR-5. Done on 3 December 2026.
* P4-T17bh, Opus: A "shown from" scale for each feature, worked out when the pack is built (DP237, 2 December 2026), after P4-T17ba and P4-T17bd, before the rebuilds. A new step in the build, done by the data manager's pipeline as a pure script: for each point and line layer, each feature ranked by importance (places: place type, then population; roads and railways: class; rivers and streams: length; points of interest: type, then whether they have a name), then, from the widest scale to the closest, in each grid square of the view's size only the most important features not yet kept, so a view holds about 25 features of one layer (the target, one setting in the layer files, easy to change). Each feature keeps the widest scale at which it is shown, one number in the pack; areas keep the size rule as now. Where a layer's features cannot be told apart, the step measures the layer's density instead (the 95th percentile of 1 km squares that hold any) and suggests a scale range for the whole layer. The build report lists, for each layer, its features shown at 2.5, 25 and 250 kilometres, and the suggested ranges. The core shows a feature only at its "shown from" scale or closer, in drawing, Nearby, Contained by, Overlapping and Passed over; not in Search, Bookmarks or Run report, which stay unlimited; the layer's own scale range still switches the whole layer. Packs without the number show every feature, as now. Tuned on the Hampshire and Isle of Wight pack, then checked unchanged on Somerset and London; report in the ledger with worked examples (the places said at Scale 25 kilometres over Somerset, at 5 kilometres over Taunton). The pack format changes, so England and the world are rebuilt with the other pack changes, after your yes. Glossary ("Shown from scale"), explanation.md, the data manager's guide, the user experience description and the requirements catalogue (NAV-13, DAT) follow. NAV-13, INF-10, VIS-1. Done on 4 December 2026: the stage shown-from, before write in the world, England, Great Britain and Hampshire packs; the target is per_view in the layer files, the ranking mapdata/config/importance.yaml; the report is in the ledger. Needs the rebuilds to reach the packs.
* P4-T0a, Sonnet (was Opus, model review of 2 December 2026): Newer PySide6 and Pyodide (your note: keep up to date). The newest releases, with their licences checked (tools/check_licences.py), the full Python suite and the browser tests run on them, and CLAUDE.md's Python version changed if the new Pyodide needs it.

## 7. Your answers to R1 to R10

All answered by you on 30 November 2026. Your answers are kept under each question, and the tasks above are written to match them.

### R1. Measuring

Your description: you set a start point, move somewhere else, and Shift+M tells you the distance from the start. Today Ctrl+Shift+M on the map sets the start to where you are, Ctrl+Shift+M on an item sets it to that item, and Shift+M on an item gives the item's distance from the start. Steps 11.1 to 11.3 failed because Ctrl+Shift+M and Shift+M did not work from the Information panel.

Recommended, to match what you describe:

* Ctrl+Shift+M sets the start: on the map, where you are; on an item or a bookmark, that item. "Measuring from High Street."
* Shift+M on the map: the distance and direction from the start to where you are now. "4.3 kilometres south of High Street."
* Shift+M on an item: from the start to the item.
* Both keys work in the map and in the Information panel.
* Ctrl+Shift+M twice in the same place ends measuring.
> yes, agree. 

### R2. "Near" on a step

You asked for a move with the arrow keys to say "near" too. Recommended: a step says "Near Winchester" only when the town you are near changes, as a step says only what changed. Walking around Winchester you would hear it once, when you came within its reach, and "Near Twyford" when you came within Twyford's. Is that what you want, or every step?
> treat the near location like you do any other item in the location list. so if I move and I am still near eastleigh, don't reannounce it. but if I move from being near eastleigh to near southampton, announce that.


### R3. An island that is also a political area

Sark the island and Sark the region of Guernsey are the same land, as are the Isle of Wight the island and the Isle of Wight the county, and the Isles of Scilly the group of islands and the county. Today TobyMap keeps both as one feature, and says it with its political kind only. Recommended, from your notes on 14.4 and 14.9:

* It is said once, with both kinds where kinds are said: "Isle of Wight, island and county of England".
* In the Political view it is said in its political place; in the Physical view in its physical place.
* Search finds it by either kind.

Is that right?
> yes 

### R4. The centre of an area

Choices:

* A. The middle of the rectangle round it, as today. Simple, but it can be outside the area, as for France's territorial waters.
* B. The middle of its area (the centroid). Also can be outside a curved area, such as a crescent-shaped bay.
* C. A point that is always inside the area, as far as possible from its edges. For a country of several parts, inside its largest part, so the United Kingdom's centre is in Great Britain.

Recommended: C, used by Within's distance and by Enter alike, so the two always agree. It needs a build.

> go with recommendation 

### R5. What Nearby lists first

At the Buttercross, Nearby's first eight were an unnamed footpath, Winchester, a car park, a retail area, Market Lane, two telephones and a crossing. Shall Nearby prefer named features, and streets and places, so that unnamed paths and street furniture come after them? Or keep nearest first, whatever they are?

> nearest is nearest so keep to that.


### R6. Zoom or scale

You found "zoom from 1 kilometre to 25 kilometres" hard to follow, as a bigger number means less detail. You suggest the word "scale" across the whole application. Before anything changes: would "Scale 25 kilometres" read right to you, with the number being the width of the map? Or would you prefer the zoom levels named by what you see, such as "street", "town", "county", "country", "continent", with the distance after? A word change touches the templates, the glossary, the dialogs and the user guide, so it is done once, after you choose.

> Whatever zoom 25km means now, scale 25km will mean the same thing.

### R7. Buildings as landmarks

You asked for churches, cathedrals, fire stations and other buildings, as landmarks. Places of worship and many services are already points of interest, but only where OpenStreetMap marks them as a point; most churches are drawn as a building outline. Proposed: named buildings, and buildings with a use such as a church, school, fire station, hospital, station or town hall, kept as landmarks, with their outline, said by name and kind. Unnamed houses and sheds left out. Tried on Hampshire first, with the size for England estimated, before you decide. Yes, or later?

> anything unnamed is excluded 
> Having buildings as points of interest is a bit weak.  How about a buildings layer?  And for now, to keep the size down, have them as just points.  so will show up in nearby.
> Or perhaps worth checking what the size increase to England pack would be if we used outlines when available.

### R8. Direction over long distances

See P4-T17ap. Keep saying the direction you set off in on the shortest way, or say it as a compass direction from a flat map, which for two places on the same latitude is always due east or west?

> keep it as it is for now.  this isn't a critical point. but if user feedback comes back that it is confusing we'll re-examine.


### R9. A mode with no map drawn

You suggested a mode where the map is not drawn, with the map region still there for the screen reader to read the location from. It would make TobyMap quicker and use less memory for anyone who does not need the picture. Recommended: yes, a setting "Draw the map", on at first, off for you; a sighted helper can switch it on. Yes?

> yes, let's do this.

### R10. Accessible Atlas

You asked me to look at Accessible Atlas for lessons, and liked that it always says you are near somewhere. I would read what is published about it and write a short note of what TobyMap could learn, for you to read. Yes?

> well, we now have our own implementation of near. but yes, take a look and see if there are any lessons learned.  There is a folder called 'accessible atlas' as a peer to the Mapping project folder containing all the code.  I think the data too.

## 8. For later phases, not in this plan

* Walking along a network of streets, roads and paths (your note on 2.5): Phase 5, network mode.
* The data manager as an installed program, with a tutorial written for someone who downloads TobyMap and the Data Manager from GitHub without a Python environment (18.1). The reference guide stays; the tutorial, "Build your first regional pack", is written now for the present way of working (P4-T17ar, Sonnet), and rewritten when the Data Manager is packaged. When it is packaged is a question for the end of Phase 4.
* Steps 18.2 to 18.4 and 17.1 to 17.10, which you did not do: kept for the next checklist.

## 9. Carried from Phase 4

These Phase 4 items are still open. Your answers of 30 November 2026 are under each:

* P4-T2e and P4-T7b are done with the rebuild of this plan (P4-T17at).
* No release until network walking is in (Phase 5).
* P4-T0a is now part of this plan (section 6).

* P4-T2e: England built twice, identical, in full. Waits for your yes.
> you can do this next time you do a pack build.

* P4-T7b: the longer memory walk with the laptop idle.
> do this next time.

* P4-T6h and P4-T11b: the test release and the publish command. Wait for your yes.
> still no release. I want the network walking feature in before releasing.

* P4-T10: the NVDA language harness, on hold.
> keep it on hold.

* P3-T15: Help, after this plan, so it describes the application as it is.
> still on hold.

* P4-T0a: newer PySide6 and Pyodide.
> we need to keep up to date.


## 10. Builds and testing again

* P4-T17as, Opus: The Hampshire rehearsal and the Western Europe trial with the build changes (P4-T17c, d, f, h, j, k, l, aa, ab, ad, aw), checked against the places of this checklist.
* P4-T17at, Opus: England and the world rebuilt, overnight, from the stages each change reaches, with the run switch and a stall watch. I tell you before. With it, England built twice and compared byte for byte (P4-T2e), and the longer memory walk with the laptop idle (P4-T7b).
* P4-T17au, Opus: A short desktop checklist: the steps that changed and the ones not yet done.
* P4-T17av, Sonnet: The web and sighted checklists, brought up to date from it.

## 11. Added on 2 December 2026

### Continuous integration green again

Continuous integration has failed on every push since before the loop runs of 2 December 2026. The same tests fail each time: two in tests/mapcore/test_contains_view.py (the count in "Seas, bays and straits"), the acceptance scripts where-am-i and zoom-and-step, two Alt key tests in tests/desktop/test_bookmark_dialogs_desktop.py, and five tests in tests/web/test_bookmarks_page.py that time out in both browsers.

* P4-T17bi1, Opus: Find why each failing test fails, from the latest continuous integration run's log (gh run view --log-failed) and the commits since the tests last passed. Change no code. Write the findings in the ledger's Current state: for each failure, the cause, whether the test or the code is wrong, and the fix, labelled Sonnet (the fix follows from the finding, such as a test holding old wording) or Opus (the cause is still unclear, or the fix is a design choice). Add each fix to this section as a task, P4-T17bi2 onwards, with its label.
* P4-T17bi2 onwards: the fixes, each on its label, each checked by its own tests. The last one starts a continuous integration run and records the result in the ledger.
* Done on 2 December 2026 in one direct session, not as loop tasks: the causes and fixes are on the ledger's P4-T17bi line.

### P4-T17ba split into parts

P4-T17ba stopped after its timing (docs/plan/p4-t17ba-timing-report.md). The PO asked on 2 December 2026 for it to be finished. Choice 1 of the report is taken: names read only when needed, in the background. The report's core is in mapcore/report.py (commit b594730). The parts:

* P4-T17ba1, Opus: The core, finished. Names read only when needed and in the background, so opening the report and nearest or bearing order are under 1 second, and name order and the filter under 1 second once the names are read; until then they say they are waiting. The report's commands in the registry and its words in the templates. The panel's first 25 then Run report, replacing the limit of 500, for Bordering, Contained by (first 25 under each layer heading), Overlapping and Passed over. Timed on the Baltic, desktop.
* P4-T17ba2, Sonnet: The desktop report dialog, from P4-T17ba1's commands: a model-based list view that fills only the rows in view and says the position, such as "1 of 30,285"; the sort choice, the filter box, the count shown, Go to and Close (ACC-7).
* P4-T17ba3, Sonnet: The web report dialog, the same, with only the rows in view put into the page. Timed in Chromium and Firefox on the Baltic; if over 1 second, the task stops and reports.
* P4-T17ba4, Opus: Search results (DP235): first 25 then Run report for search by name, Browse by category and the query builder; BROWSE_LIMIT goes; a search by name's report holds its best 500; the search dialog's own list shows 25 (SEARCH_LIMIT). The first 25 nearest of thousands picked by stored centre, then only those 25 measured to their real shape. Done on 3 December 2026.
* P4-T17ba5, Opus: Bookmarks (DP236): the first 25 under each list's heading, then Run report; bookmarks join the drawing limit; a file of more than 1,000 bookmarks says how many and suggests the list's zoom range. Timed with made-up lists of 50,000 bookmarks, spread, in one small area and in clusters, while stepping, desktop and both browsers. Done on 3 December 2026.
* P4-T17ba6, Sonnet: The documents: the user experience description, the requirements catalogue (INF-3, INF-4, INF-10, ANN-7), explanation.md and the glossary brought into line with Run report and the name Contained by.

Contained by limited to the map window (DP230) moves to P4-T17az, as it uses the same window test as Nearby.

After these: P4-T17bc and P4-T17bg (Sonnet), as written in section 6.

### Which model does each task: the review

The rule of "Who does each task" stands: Opus for what a pack stores, design choices, speed work, faults whose cause is not known, and builds; Sonnet for work in the core and shells that follows a clear definition. Added from the loop runs of 2 December 2026: a change of behaviour in the core with a clear rule is Sonnet (P4-T17am was Opus and could have been Sonnet); a large Opus task is split so that its clear parts, such as dialogs and documents, go to Sonnet; each session runs on its task's model and never starts a subagent; a Sonnet task that turns out to need Opus is flagged, not handed on.

Each task still to do, with its model:

* P4-T17o, Sonnet: closed on 3 December 2026; the PO retested and it works.
* P4-T17aa, Opus: done on 4 December 2026, in a session the PO started directly; needs the next build to reach the packs.
* P4-T17ab, Opus: done on 4 December 2026, in a session the PO started directly; in the core, so no build is needed.
* P4-T17ac, held: from Opus to Sonnet. Within sorted by area size alone is a clear rule in the core.
* P4-T17ad, Opus: done on 4 December 2026, in a session the PO started directly; needs the next build to reach the packs.
* P4-T17ae, Sonnet, held: unchanged.
* P4-T17aw, Opus: done in code on 4 December 2026, in a session the PO started directly; England to be rebuilt with it (see the ledger).
* P4-T17ax: from Opus to Sonnet. A setting, a command and a menu item in both shells, with the drawing skipped when off, and the timing done with tools/time_drawing.py. If skipping the drawing touches the scene builder's design, it is flagged for Opus.
* P4-T17ay: from Opus to Sonnet. Reading and a short note, like the answers in writing (P4-T17ao to aq), which Sonnet did well.
* P4-T17az, Opus: unchanged, a window test on the map's projection and speed work. It now also takes Contained by's window limit (DP230).
* P4-T17ba1, ba4, ba5, Opus; ba2, ba3, ba6, Sonnet: as above.
* P4-T17bc, Sonnet: unchanged.
* P4-T17bd, Opus: unchanged, speed work and a new heading design.
* P4-T17be, Opus: unchanged, a new build stage.
* P4-T17bf, Opus: unchanged, the web worker's search in parts and speed work.
* P4-T17bg, Sonnet: unchanged.
* P4-T17bh, Opus: unchanged, a new build step and the pack format.
* P4-T17bi1, Opus; P4-T17bi2 onwards, as P4-T17bi1 labels them.
* P4-T0a: from Opus to Sonnet. New versions, the licence check and the test suites; a failure whose cause is not clear is flagged for Opus.
* P4-T17ar, Sonnet: unchanged.
* P4-T17as, P4-T17at, Opus: unchanged, the builds.
* P4-T17au, Opus: unchanged, as choosing what to test again needs judgement across the whole plan.
* P4-T17av, Sonnet: unchanged.
