# Phase 6: learning a place, pack versions, and your notes from Phase 5

Version 0.4, 19 December 2026 (batch 3 added). Written by Claude Code for the product owner (PO).

This is the one plan for Phase 6. On 19 December 2026 it took in the two earlier Phase 6 files, which are now removed:

* the notes carried over from Phase 5 (phase-6-carried.md, 17 December 2026)
* the pack versions plan (pack-versions-plan.md, 18 December 2026)

Their content is in Parts 2 and 3 below, with your answers to DP297 to DP310 added.

The file keeps the name phase-6.md. Every phase's plan is named by its phase number, phase-1.md to phase-5.md, and Phase 6 is section 9 of "implementation plan.md". So phase-6.md is the name that matches the others.

## How this phase works

Earlier phases were planned in full before any work began. Phase 6 is different, at your word of 19 December 2026. It is a voyage of discovery: how to make TobyMap more useful for learning a place without sight. So it is planned and built in batches:

1. A few discussion points are planned here, in a batch.
2. They are built, tested, committed and pushed one task at a time.
3. You try them, with a short checklist at the end of the batch.
4. What you find decides the next batch, which is added to Part 1 under its own heading.

This file is the tick list: each work item has a box, ticked when it is done. Progress notes go in a ledger, docs/plan/phase-6-ledger.md, started with the first work item, as in Phase 5.

Task numbers: section 9 of "implementation plan.md" already uses P6-T1 to P6-T8. The tasks in this file start at P6-T9, so the two never clash.

## What is in this plan

* Part 1: learning a place, in batches. Batch 1 is DP311 to DP314: size, shape, centre and position.
  Batch 2 is DP315: at, on and near, and P on a road.
  Batch 3 is DP331 to DP334: understanding shapes, from your file understandingShapes.txt.
* Part 2: pack versions and formats.
* Part 3: carried from Phase 5: your checklist notes and wishlist of 17 December 2026.
* Part 4: after batch 1.

# Part 1: learning a place

## Batch 1: size, shape, centre and position (DP311 to DP314)

These four points come from your work with the Louisville pack. They answer three questions about the area you are in:

* How big is it, compared with somewhere I know? (DP311)
* What shape is it: square, long and thin, or wide? (DP312)
* Where is its centre, and where am I within it? (DP313, DP314)

You also said you will write "understandingShapes.txt" for us to work through. This batch builds the base that file will most likely add to: a centre that means one thing everywhere, and a key that says where you are within an area. The words P says may change after we work through your file. That is expected, and it is cheap, as every word is in the templates.

### Decisions

These come from your answers, including your notes of 19 December 2026. Where you did not answer part of a point, I have decided it as lead developer and say so. Any of them can be changed when you try it.

#### DP313: the centre of an area

Your answer: one rule for every OpenStreetMap area.

1. The centre is the geometric centre (centroid) of the area's largest part.
2. If that falls outside the largest part, the centre is the area's named centre from OpenStreetMap, if it has one.
3. If it has no named centre, the centre is the geometric centre anyway, even though it is outside.
4. The build's quality report lists every area whose centre is outside it, and says which of the three rules gave its centre.

What is there now: rule 1 has been in place since P4-T17ad, but where the centroid falls outside, the build moves the point inside, near the centroid. That move is replaced by rules 2 and 3.

Two words, from OpenStreetMap, go into the glossary:

* **Named centre:** the point an OpenStreetMap relation gives as a member with the role "label". It says where the area's name belongs, usually its middle as people think of it.
* **Admin centre:** the point an OpenStreetMap relation gives as a member with the role "admin_centre": its seat of government, such as Winchester for Hampshire, or the town hall of a city.

Decided by me:

* **Rule 2 takes the named centre first, then the admin centre.** The named centre is meant to be the middle. The admin centre can be far from it, as Winchester is from Hampshire's middle, so it is used only when there is no named centre. Both are rare outside administrative areas, so a crescent-shaped bay or park will usually keep its outside centre.
* **A named or admin centre is used only when it is inside the area.** If it is outside too, rule 3 applies, and the report says so.
* **Details says both, where they exist** (your note of 19 December 2026). For example: "Named centre: Louisville, 3.2 kilometres north-west." and "Admin centre: Louisville, 3.4 kilometres north-west." Each says the name of the place OpenStreetMap gives, if it has one, then its distance and direction from where you are. Where it has no name, its coordinates are said instead. They come after the area's size, width and height. The pack has to store them, so they are said only in a pack built again (see "What needs a pack rebuild").
* **Enter on an area goes to its centre.** So for the few areas whose centre is outside, Enter takes you just outside them. P (below) then says that you are outside, and how far the nearest edge is. The quality report lets us see how often this happens, and we can decide then if it matters.
* **Areas that are not from OpenStreetMap,** such as seas from Natural Earth and mountain ranges from GMBA, follow rules 1 and 3, as they have no named centre.
* **Glossary first.** "Centre (of an area)", "Named centre" and "Admin centre" are added to the glossary before any code, with these rules.

#### DP312: width and height

Your answer: yes. Details says, for an area: "About 47 kilometres east to west and 42 kilometres north to south."

Decided by me, and agreed in your note of 19 December 2026:

* Measured from the area's bounding box, which every pack already holds, so no pack is built again.
* The box is the whole shape's, all parts together, even for a country with far-off parts, such as the United States with Alaska and Hawaii (your note of 19 December 2026: stay with the whole area for now).
* East to west is measured along the box's middle latitude, so it is not stretched towards the poles.
* An area that crosses the 180 degree line is measured the short way round. The pack's boxes already handle this, with west greater than east (AD-17).
* Numbers are rounded as distances are now, in the units you have chosen.
* It goes in Details just after the area line.

#### DP311: reference areas

Your answers: yes, with the list in ascending order of area, each area's size after its name. Shift+R adds the current area, and Ctrl+Shift+R opens the dialog (your note of 19 December 2026).

* Details compares the current area's size with the reference area whose size is nearest to it (the ratio nearest 1), in plain words: "About a quarter of Hampshire."
* The list starts empty. Details says nothing about it until you add one.
* **Shift+R** adds the area you are in, or the current feature in hierarchy mode, to the list: "Hampshire added to reference areas, 3,769 square kilometres." On an area already in the list, it says so and changes nothing.
* **Ctrl+Shift+R** opens the Reference areas dialog.
* Both commands are in the Tools menu.

Decided by me:

* **Keys in the browser and on the Mac.** In browsers, Ctrl+Shift+R reloads the page without its cache. I will check whether the page can take the key first in Chrome, Edge and Firefox. Where it cannot, the browser key maps get another key. I choose the Mac keys myself.
* **The dialog.** A list of the reference areas, smallest first, each said as "Isle of Wight, 380 square kilometres", a Remove button, OK and Cancel. Removals are held until OK, as in your other dialogs. Escape is never needed.
* **No starter list.** You did not ask for one, and each user knows different places.
* **What is kept.** Each reference area is kept with its name, its size and its feature identifier. So it still works when its pack is not open, for example comparing a Louisville area with the Isle of Wight from the England pack. It is kept with your settings, so the desktop and web versions both keep it between visits.
* **The words.** From a tenth to ten times: "about a tenth of", "about a fifth of", "about a quarter of", "about a third of", "about half", "about two thirds of", "about three quarters of", "about the same size as", "about one and a half times", then whole numbers, "about 3 times". Below a tenth or above ten times, a whole number: "about a fiftieth of", "about 40 times". Each is the nearest of these to the true ratio. An area is never compared with itself: if it is in the list, the next nearest is used.

#### DP314: where you are within an area, P

Your answer: P, for position. The pack manager moves to Ctrl+Shift+P.

What P says, for example:

* "3.2 kilometres north-west of the centre of Jefferson County. Nearest edge 80 metres north."
* Near the centre: "At the centre of Jefferson County. Nearest edge 12 kilometres south."
* For a centre outside the area: the same words, as distance and direction to a point are still true.
* When you are outside the area, which can happen after Enter on an area whose centre is outside: "Outside Jefferson County. Nearest edge 80 metres north."

Decided by me:

* **Which area.** The current feature, when it is an area. Otherwise, such as in network mode on a road, the smallest area you are in. When there is none, such as in the open sea outside every area, P says "Not in an area."
* **"At the centre".** When you are within 2 percent of the area's width of its centre, and never more than 500 metres from it. I will try this on a few sizes of area and set it so it feels right.
* **"Nearest edge".** The nearest point of the area's outline, border or coast, measured on its real shape, as Nearby measures. "Edge" goes into the glossary first: an area's border or coast, whichever is nearer. Distances and directions use your chosen units and bearing format, as everything else does.
* **Speech.** P is said by the screen reader, as Space is, whatever the verbosity.
* **The pack manager.** Ctrl+Shift+P on the Windows and Mac desktop. In Firefox, Ctrl+Shift+P opens a private window and a page cannot stop it, so the browser key maps get another key, or the menu only. I will check each browser.

### What needs a pack rebuild

* **DP313 changes a pack.** The named centre and admin centre have to come from the planet file. A new small stage reads, for each area from an OpenStreetMap relation, its label and admin_centre members, with their names, by the relation's identifier. Only the writing stage depends on it, so a rebuild runs the new stage and the writing stage, not the whole build.
* **Only Louisville for now** (your note of 19 December 2026). It is built again and put in your desktop packs folder for you to try. It is a trial pack and is not published.
* **England, San Diego and the World wait** for the format 6 rebuild in Part 2 (step 5 of its order), so each heavy pack is built once for both changes, not twice.
* **The pack format.** The new centre fields are part of format 6, defined in Part 2. Until then, TobyMap reads them where a pack has them and does without them where it does not, so the Louisville trial pack and your other packs all work.
* **DP311, DP312 and DP314 need no rebuild.** They work with the packs you have now. Before the rebuild, P measures to the centre the pack already holds.

### Order of work

1. P6-T9: the glossary words. Small, and first, as the rule says.
2. P6-T10: P and the pack manager key. You can use it at once with your current packs.
3. P6-T11: width and height in Details.
4. P6-T12: reference areas.
5. P6-T13: the centre rule in the build, the named and admin centres in Details, and the Louisville rebuild.
6. The batch 1 checklist, for you.

T10 comes before T13 so you can try P straight away. T13 then makes its centre follow your rule.

### P6-T9: glossary words for batch 1

Requirements: none new. It follows the rule that a new idea needs a word in the glossary first.

* [x] P6-T9a: add "Centre (of an area)", "Named centre", "Admin centre", "Edge (of an area)" and "Reference area" to docs/design/glossary.md, under Places and shapes, with the rules above. Sonnet.

Done when: the five entries are in the glossary, committed and pushed.

### P6-T10: P, where you are within an area

Requirements: INF-1 (feature details), LOC-4 (the current feature). A new acceptance criterion for P is added to INF-1 in the requirements catalogue.

Needs first: P6-T9.

* [x] P6-T10a: tests first, in tests/mapcore/test_session.py, on the test pack: P at the centre, north-west of it, outside the area, in network mode, and with no area; the approved words. Opus.
* [x] P6-T10b: the command "where.position" in the command list, its key P in the key maps, and in the Orientation aids menu. The pack manager to Ctrl+Shift+P on the desktop, and a key that works in each browser. Make docs/design/keymap.csv again with tools/make_key_list.py. Sonnet.
* [x] P6-T10c: the session's handler: which area, distance and direction to its centre, the nearest edge on its real shape, the "at the centre" rule; every word in templates.yaml. Opus.
* [x] P6-T10d: the user experience description gains a short section on P. Update the release notes. Sonnet.

Done when: the Python tests pass, the browser tests pass in continuous integration, and P works in the desktop and web versions with your current packs.

### P6-T11: width and height in Details

Requirements: INF-1. A new acceptance criterion is added for width and height.

Needs first: nothing.

* [x] P6-T11a: tests first: an area's width and height, one near the equator, one far north such as a Norwegian county, and one across the 180 degree line such as Fiji or Chukotka; the approved words. Sonnet.
* [x] P6-T11b: a function in mapcore/geo/geodesy.py for a box's width at its middle latitude and its height, and the Details line after the area line. Sonnet.

Done when: the Python tests pass, and Details says it for every area in the desktop and web versions.

### P6-T12: reference areas

Requirements: INF-1, PLT-5 (persistent settings), ACC-7 (standard accessible controls, for the dialog). New acceptance criteria are added to INF-1 and ACC-7.

Needs first: nothing.

* [x] P6-T12a: tests first: adding, adding twice, the list in order of size, the nearest ratio, never comparing an area with itself, each wording from a fiftieth to 40 times, nothing said with an empty list, and the list kept between sessions. Opus.
* [x] P6-T12b: the reference list in the core: kept in the settings, with name, size and feature identifier; the comparison and its words in templates.yaml; the Details line after width and height. Opus.
* [x] P6-T12c: the commands "reference.add" (Shift+R) and "reference.dialog_open" (Ctrl+Shift+R) in the command list and key maps, in the Tools menu; check Ctrl+Shift+R in each browser and choose another browser key where needed. Make keymap.csv again. Sonnet.
* [x] P6-T12d: the Reference areas dialog: the core says what it holds; the desktop and web shells show it, with Remove, OK and Cancel, changes held until OK. Opus.
* [x] P6-T12e: the user experience description and the release notes. Sonnet.

Done when: the Python and browser tests pass, and you can add, compare and remove reference areas in both versions.

### P6-T13: the centre of an area, by your rule

Requirements: DAT-7 (feature facts), DAT-10 (generic worldwide behaviour: one rule for every area), INF-1 (Details), INF-10 (Enter goes to an area's centre), and the quality report. The rule goes into the architecture as a new decision, AD-21.

Needs first: P6-T9.

* [x] P6-T13a: a new stage, "named centres": for each area from an OpenStreetMap relation, its label member and its admin_centre member, each with its point and name, read from the planet file by relation identifier. Its own fingerprint, so only the writing stage depends on it. Tests on the test samples, with a relation that has each role and one with neither. Opus.
* [x] P6-T13b: the writing stage's area_centre follows your rule: the centroid of the largest part; if outside, the named centre, else the admin centre, if inside the area; else the centroid. It records which rule gave each centre, and stores the named and admin centres in the feature's record. The old "move it inside" code goes. Tests first, with a crescent-shaped area with and without a named centre. Opus.
* [x] P6-T13c: Details says the named centre and the admin centre, where the record has them, with their names, distances and directions; words in templates.yaml; tests first. Sonnet.
* [x] P6-T13d: the quality report gains a section, "Areas whose centre is outside them": each such area, its layer, and whether its named or admin centre was used, was outside too, or did not exist. Its words follow the glossary. Sonnet.
* [x] P6-T13e: rebuild Louisville from the new stage and the writing stage, read its quality report, note in the ledger which areas fall outside, and put the pack in your desktop packs folder. Not published. Tell you before it starts, as the new stage reads the planet file. Opus.

Done when: the Python tests and continuous integration pass, and the Louisville trial pack has the new centres, Details says them, and its quality report lists every area whose centre is outside it. England, San Diego and the World follow in the format 6 rebuild (Part 2).

### Batch 1 checklist

When batch 1 is done, I will write a short checklist in docs/checklists/phase-6-batch-1.md, one check to a step, using Ctrl+G to go to each place. It will try, in the Louisville trial pack and then the England pack:

* P at the centre of Jefferson County, at its edge, in the Ohio River, and in network mode on a road.
* Ctrl+Shift+P opening the pack manager.
* Details' width and height for Jefferson County, Hampshire, Norway, Fiji and the United States.
* Details' named centre and admin centre for Jefferson County and Louisville.
* Shift+R to add the Isle of Wight, Hampshire and Wales as reference areas, then Details for Jefferson County and Louisville comparing them.
* Ctrl+Shift+R and the Reference areas dialog: its order, removing one, and Cancel keeping it.
* The Louisville quality report's list of areas whose centre is outside them.

### Batch 1 results

You worked through the checklist on 19 December 2026. Your notes are in docs/checklists/phase-6-batch-1-results.md. Every step passed. The work below comes from your notes.

What I found when I looked into your questions:

* **Crestwood is not a fault.** Its outline is one part with no holes, but it is bent: it fills only 59 percent of the outline you would get by stretching a band round it. So its middle falls 58 metres outside it. Hillview fills 44 percent, Indian Hills 65 and Watterson Park 61.
* **Why there are so many.** The Louisville pack has about 8,400 areas, and 294 of them, about 1 in 30, have their middle outside them. Most are bent or ring-shaped: 173 fill less than half of the band round them. Most are only just outside: for 263 the middle is less than 50 metres from the edge, for 28 it is 50 to 200 metres, and for 3 more than 200 metres.
* **The named centre.** It is a point a mapper places by hand in OpenStreetMap, to say where the area's name should be shown. Nothing works it out from the outline, but mappers usually put it near the middle. Jefferson County's is about 1 kilometre from its middle.
* **P and the current feature.** P is about the current feature whenever that is an area, as you hoped. When you have not chosen one, the current feature is the first area that Space names, here Louisville. Only when the current feature is not an area, such as a road in network mode, does P use the smallest area you are in.

#### P6-T13f: "the size of" after every fraction (DP311)

Your note at 8.3: "About three quarters of England" should be "About three quarters the size of England". Each fraction gets the same ending, so every comparison reads the same way:

* "About a fifth the size of Wales."
* "About half the size of England."
* "About a fiftieth the size of Kentucky."
* "Less than a thousandth the size of" for the smallest.

The words are in templates.yaml under reference. The tests that hold them change first. Sonnet.

#### P6-T13g: the quality report says it plainly (DP313)

Your notes at 9.1, 9.2 and 9.5. The first sentence is rewritten, as you agreed, and the section gives the counts in the text itself, so the CSV file is not needed to understand it. For the Louisville pack it will read:

* "294 areas have a centroid that falls outside them. None of them has a named or admin centre inside it, so for all of them the centroid is the centre, and Enter takes you just outside them."
* Where some are put right, the second sentence becomes, for example: "For 12 of them, the named or admin centre is inside, and is the centre. For the other 282, the centroid is the centre, and Enter takes you just outside them."
* "By layer: land use 195, lakes 55, parks and public spaces 26, schools and colleges 10, districts and boroughs 4, parishes and communities 4."
* "How far outside the edge: 263 within 50 metres, 28 from 50 to 200 metres, 3 more than 200 metres."
* Then the list of areas, as now, with the CSV file for the full list.

The words follow the glossary. Tests first. Then the report is written again from Louisville's kept stage folders with `mapdata report louisville`, so no pack is built. Sonnet.

#### P6-T13h: "The centre of an area" in docs/design/explanation.md

Your questions at 4, 5.2, 9.3 and in "Things I already know about". A new section in plain words:

* What the centroid is: the balance point of the area's largest part, the "geometric centre".
* Why a bent or ring-shaped area's centroid can fall outside it, with Crestwood as the example.
* What the named centre and the admin centre are, and where they come from.
* Your centre rule, named "the centre rule (DP313)", step by step, so the checklists can name it.
* The Louisville numbers above.

Sonnet.

#### DP330: the areas left with their centre outside

Your centre rule leaves 294 Louisville areas with their centre just outside them, and Enter takes you there. The plan said we would decide, once we saw the numbers, whether this matters. DP330 asks whether to add a last step: where the centroid is outside and there is no named or admin centre inside, use the point inside the area nearest to the centroid. This was the rule before P6-T13. If you agree, it is one change in the writing stage, and it goes into the format 6 rebuild with no extra build.

Your answer: "Yes, move to the nearest point inside. Inside, not on the perimeter." The point is moved in from the edge by 25 metres, or for a small area a twentieth of the square root of its area. The pack keeps the centroid beside the centre, so the quality report can say how far apart they are. Section 6c's words changed to match: as every centre is now inside its area, the section is "Areas whose centroid is outside them", and it says how far each centre is from its centroid, not how far outside the edge.

#### Order

1. P6-T13f, P6-T13g and P6-T13h, in any order. None of them rebuilds a pack.
2. DP330 when you have answered it.

Done when: the Python tests and continuous integration pass, Louisville's report is written again with the new words, and the explanation is in docs/design/explanation.md.

* [x] P6-T13f: "the size of" after every fraction. 19 December 2026.
* [x] P6-T13g: the quality report's section in plain words, with counts by layer and by distance from the centroid. 19 December 2026.
* [x] P6-T13h: "The centre of an area" in docs/design/explanation.md. 19 December 2026.
* [x] DP330: the nearest point inside, in the writing stage; Louisville built again with it and put in your packs folder. 19 December 2026.

## Batch 2: at, on and near, and P on a road (DP315)

This batch comes from your answer to DP315 on 19 December 2026. You described four ways of being somewhere:

* **In an area:** "You are in Hampshire." The least that is useful. P then says where you are within it.
* **On a network:** "You are on the M3. Junction 3 is 1.2 kilometres to the east." You asked whether P says this in network mode, or after choosing a road and jumping to it.
* **At a point:** "You are at St Marys Church." Space should say this.
* **Not at a point and not on a network:** the place is defined by what is near. As you move, almost every step should say what you are near: "Near St Marys Church", "Near the M3", "Near Eastleigh", "Near Fletching". It is the most significant feature, point or network, that is visible on the map.

### What there is now

* **In an area: done.** A step says the areas you move into; Space says them all; P says where you are within the current feature when it is an area, otherwise the smallest area you are in.
* **On a network: partly.** Entering network mode says the road and the junction ahead, once, for the way you face: "Network mode. West End Road, 120 metres ahead to Spring Road and Chessel Avenue." P in network mode ignores the road and speaks about the smallest area. After choosing a road and jumping to it, P also speaks about the area. So P does not yet say "On the M3. Junction 3, 1.2 kilometres east."
* **At a point: partly.** Space starts with "here" only when the point is also the current feature: "River Itchen, here. Near Winchester. Hampshire, ...". Standing at St Marys Church when it is not the current feature, Space does not name it.
* **Near: narrow.** "Near" exists (P3-T28p, P4-T17am). Space says it first: "Near Winchester. Hampshire, England, United Kingdom". A step says it only when it changes: "Near Southampton". But it names only a city or a town, within a reach set by its population: 2 kilometres for a small town, 30 kilometres for London. It never names villages, hamlets, suburbs, churches or roads. So "Near Fletching", "Near St Marys Church" and "Near the M3" cannot happen, and Louisville said little.

### What is planned

One rule for Space and for each step, in this order:

1. **At:** a visible point where you are: "At St Marys Church", whether or not it is the current feature.
2. **On:** a visible road, railway or river where you are: "On the M3".
3. **Near:** otherwise, the most significant visible point or line within a distance set by the scale: "Near Fletching".
4. Then the areas, as now.

And P on a road:

* **P on a road** says the road and the nearest junction each way, then where you are within the area: "On the M3. Junction 3, 1.2 kilometres east. Junction 2, 3 kilometres west. 4 kilometres south of the centre of Hampshire." In network mode, and after choosing a road and jumping to it.

### Decided by me

* **Visible only.** A feature counts only where its layer is on and drawn at the current scale, as a place is said only where it is drawn (DP160). Switching layers off changes what is said.
* **Most significant.** For points, the importance search already works out: population, kind, and how many Wikimedia sites have it (mapcore/search.py). For lines, the road's class, so a motorway comes before a lane; rivers and railways by the same importance as points. A tie goes to the nearer.
* **How near is near.** Set by the scale: about a tenth of the width of the visible map. At 1 kilometre that finds a church or a hamlet; at 25 kilometres a town or a motorway. To be tried on Louisville and Hampshire at a few scales, and set so it feels right.
* **"At" and "On".** Within the distance Nearby already calls "here" for points, and for lines within a few metres or a share of the step, whichever is more, so a step on a road at 25 kilometres still says "On the M3". To be set by trying it.
* **Always the highest scoring.** "Near" is always the most significant feature within the distance at that moment. Nothing is kept from the step before, so what you hear is never out of date (your note of 19 December 2026). A step still says it only when it changes, as now, so a feature that stays the highest scoring is not said again. The checklist listens for how often it changes; if it is too often, the scoring is changed, not the rule.
* **Nothing said twice.** No "Near" for a feature already said as an area, or as the current feature "here".
* **Junction names.** Motorway junctions have their number, and name where OpenStreetMap gives one, from the network (P5-T13e): "Junction 3", "Chandler's Ford, junction 12". Other junctions are named by the roads that meet there, as now: "Junction of Spring Road and Catherines Close". At the end of a road: "Dead end, 300 metres west".
* **Speed.** Looking for lines as well as points on every step costs more than towns alone. The step and the panel after it are timed with tools/time_tap.py and tools/time_nearby.py before and after, in both versions. If it is slower than the time allowed, the search is cut down, not the rule.
* **Words.** Every word in templates.yaml. "At", "On" and "Near" go into the glossary first, with what each means.

### What needs a pack rebuild

Nothing. It works with the packs you have now.

### Order of work

1. P6-T20: the glossary words.
2. P6-T21: At, On and Near, for Space and for each step.
3. P6-T22: P on a road.
4. The batch 2 checklist, for you.

Task numbers start at P6-T20. P6-T14 to P6-T19 are kept for Part 2, which numbers its tasks when its work begins.

### P6-T20: glossary words for batch 2

Requirements: none new.

* [x] P6-T20a: add "At (a point)", "On (a line)", "Near" and "Most significant" to docs/design/glossary.md, with the rules above. Sonnet. 19 December 2026: with "Near distance" and "Visible (for At, On and Near)" too.

Done when: the four entries are in the glossary, committed and pushed.

### P6-T21: At, On and Near

Requirements: LOC-5 (plain-language position: "the nearest notable settlement" widens to the most significant visible feature), LOC-1 (Where am I), ANN-1 (a step says what changed). A new acceptance criterion is added to LOC-5 in the requirements catalogue.

Needs first: P6-T20.

* [x] P6-T21a: tests first, on the test pack: Space at a point that is not the current feature says "At"; on a road, "On"; elsewhere, "Near" with a village, a church and a road each chosen when it is the most significant; a feature whose layer is off is never said; the distance grows with the scale; a step says the highest scoring feature within the distance, and changes as soon as another scores higher; nothing said twice; the approved words. Opus.
* [x] P6-T21b: the core: describer.near_town gives way to a rule that picks At, On or Near from the visible points and lines, by importance and road class, within the scale's distance, always the highest scoring, with nothing kept from the step before; the session's _near_town and the step's change check use it; every word in templates.yaml. Opus.
* [x] P6-T21c: try the distances and the "At" and "On" reach on Louisville and Hampshire at 1, 2.5, 25 and 250 kilometres, and set them; note what was chosen and why in the ledger. Opus.
* [x] P6-T21d: time a step and the panel after it with tools/time_tap.py and tools/time_nearby.py, before and after, desktop and both browsers; if slower than allowed, make the search faster. Note the times in the ledger. Opus.
* [x] P6-T21e: the user experience description and docs/design/explanation.md gain a short section on At, On and Near: what is chosen, and why it changes. Update the release notes. Sonnet.

Done when: the Python tests and continuous integration pass, and the times are no worse than allowed.

19 December 2026: done. What was chosen and the times are in the ledger.

### P6-T22: P on a road

Requirements: INF-1 (feature details), NAV-5 (network mode). A new acceptance criterion for P on a road is added to INF-1.

Needs first: P6-T20. It can go before or after P6-T21.

* [x] P6-T22a: tests first, on the test pack: P in network mode on a road part way between two junctions; at a junction; near a dead end; on a motorway with numbered junctions; after choosing a road and jumping to it outside network mode; the approved words. Opus.
* [x] P6-T22b: the session's P handler: when you are on the current feature and it is a line of the network, or in network mode, it says the road, the nearest junction each way with distance and direction, then where you are within the smallest area as now; every word in templates.yaml. Opus.
* [x] P6-T22c: the user experience description's section on P gains P on a road. Update the release notes. Sonnet.

Done when: the Python tests and continuous integration pass.

### Batch 2 checklist

* [x] P6-T23 (19 December 2026, docs/checklists/phase-6-batch-2.md): a short checklist for you on Louisville and Hampshire: Space at a church, on a road and in the open; steps at a few scales, listening for how often "Near" changes; P on the M3 in network mode and after jumping to it. One check per step, "go to" with Ctrl+G. Sonnet.

## Batch 3: understanding shapes (DP331 to DP334)

This batch comes from your file "understandingShapes.txt" of 19 December 2026, my answer to it, and your answers of the same day, which are DP331 to DP334. It answers one question: what shape is this area, for someone who cannot see it?

### What there is now

* **Isolate** (Ctrl+I, Map menu) shows only the current area on the map (VIS-2).
* **High contrast themes**, dark and light, chosen with T and Shift+T. A colour too close to the colours around it is refused (7 to 1).
* **Width and height** in Details, from the bounding box (DP312). **P** says where you are within an area. The centre rule is DP313 with DP330.
* **Shapely 2.2** is in the core and runs in Pyodide. It has the rotated rectangle, the convex hull, simplifying an outline, and the point furthest from the edge (polylabel). No new dependency, so no licence check.
* **Land and sea are already apart.** Territorial waters are a layer of their own, so a coastal country is measured by its land.
* **TCH-1, "Trace a shape"**, is agreed but not built: high tone inside, low tone outside, a click at the edge. The scan below is its keyboard form, and touch can use the same frame later.

### What is planned

#### Shape mode

* **Ctrl+I enters shape mode, on the current area** (DP334). Shape mode does what Isolate did and more, so Isolate is retired and its key passes to shape mode. Cmd+I on the Mac, in both versions. T and Shift+T stay for the main map's themes.
* The map is replaced by the area alone, in high contrast, filling the window. North is at the top (DP332).
* **It starts on the whole area, at the scale that shows all of it** (DP331). You zoom in and move about within shape mode to look at a part.
* Shape mode has its own key map. Every key is in the command registry, in a region of its own (AD-3).
* An Information panel holds the measures and the choices. A key hides or shows it.
* A Close button leaves shape mode, as does Ctrl+I again. Escape is never needed.

#### Choosing which part

The panel chooses what is shown. Since P6-T30, what is chosen is drawn, scanned and measured alone, and the view is fitted to it:

* **The whole area**, the default (DP331).
* **The largest part only:** the lower 48 states, or Scotland's mainland.
* **One part**, chosen from a list of parts, largest first.
* "The largest part and the parts near it" was removed in P6-T30: you saw no value in it.

#### The measures

Each is said in words first, with its number in the panel.

1. **Long or round.** The rotated rectangle's long side over its short side, and the direction of the long side: "About 3 times as long as it is wide, running north-north-east." Below about 1.2 to 1: "No clear long direction." The rotated rectangle, not PCA.
2. **Compact, solid and smooth.** The Polsby–Popper score, solidity (area over the convex hull's area) and convexity (the hull's perimeter over the perimeter), put together in plain words, as in your file: "Compact and blocky, with smooth borders", "Roughly as wide as it is long, with a heavily indented coast", "Long and narrow".
3. **Tapering.** The long side is cut into 10 slices across, and the width of land in each is measured: "Widest in the north, about 200 kilometres, narrowing to 40 kilometres in the south."
4. **Balance.** Where the bulk of the area lies within its rectangle: "Most of its area is in the western half."
5. **Fragments.** How many parts, the largest part's share, then the parts in size bands: "143 parts. The largest is 91 percent of the area. 20 islands of 10 to 20 square kilometres."
6. **Wiggliness, coast and border apart.** The outline's length over a smoothed outline's length, for the coast and for the land border separately: "The coast is heavily indented; the land border is fairly straight."
7. **The widest point.** The point furthest from the edge (polylabel), and the circle that fits there: "At its widest, a circle 120 kilometres across fits inside." The skeleton of circles is left out, as your file says it only moves the problem.

#### Measuring fairly

* **Two copies of the outline.** Area and the number of parts come from the full outline. The measures that use the outline's length come from a copy simplified to a share of the shape's own size, about one two-hundredth of its long side, with its points re-spaced evenly. So the Isle of Wight and Great Britain are judged alike.
* **How the share is chosen.** The perimeter is measured at several levels of detail on Norway, Wales, Kansas and Chile. The share is set where the scores stop changing much, and the choice goes in the ledger.
* **The projection.** Each shape is measured in an equal-area projection centred on itself. That deals with the 180 degree line and with stretching near the poles.

#### The scan

* Down moves down a row, and Up moves up a row. Each row plays a sweep of 1 to 2 seconds from left to right: panned as it goes, a high tone over land, a low tone outside, a click at each edge.
* The rows cover what is in view, so zooming in scans a part more finely. 20 rows by default, as a setting.
* One key plays every row from top to bottom.
* A key says the current row in words: "Row 5 of 20: land from 20 to 45 percent and from 60 to 80 percent."
* The core works out each row's samples and timing. The desktop and web versions play them unchanged (AD-10).

#### The high contrast view

* Foreground and background colour and brightness, in a dialog with OK and Cancel. Changes are held until OK. Colours too close together are refused, as now.
* Choices in the panel: turn the view so the long side lies across the screen (DP332: north at the top unless you choose this), a thicker outline, and the 10 slice lines drawn.

### Decided by you

* **DP331:** shape mode starts on the whole area, at the scale that shows all of it, and you zoom in.
* **DP332:** north stays at the top, and the angle of the long side is said. Turning the view is a choice in the panel.
* **DP333:** all Braille work is parked until a Braille display is available to test with. So the Braille picture of a scan row is not in this batch.
* **DP334:** shape mode takes the key of the nearest thing to it there is now, Isolate the current area, Ctrl+I.

### Decided by me

* **Isolate is retired.** Shape mode does what it did. Its command, words and tests go, and the release notes say so.
* **The measures are worked out when asked for.** Each is worked out when shape mode opens or the choice of parts changes, not on every step, so stepping on the main map costs nothing extra.
* **Speed.** Very large outlines, such as Canada or Russia, are timed in both versions. If opening shape mode takes longer than the time allowed, the measures are worked out in the background, as Crossed and passed is, and the panel fills in when they are ready.
* **The words.** Every word in templates.yaml, and the glossary words added first.

### What needs a pack rebuild

Nothing. It works from the outlines the packs already hold.

### Order of work

1. P6-T24: the glossary words.
2. P6-T25: the measures in the core, with the simplification share chosen on real areas.
3. P6-T26: shape mode: the view, the key map, the panel, choosing parts, zooming and moving; Isolate retired.
4. P6-T27: the scan.
5. P6-T28: the colour and brightness settings, and turning the view.
6. P6-T29: the batch 3 checklist, for you.

### P6-T24: glossary words for batch 3

Requirements: none new.

* [x] P6-T24a: add "Shape mode", "Part (of an area)", "Largest part", "Long side", "Compact", "Solid", "Indented", "Tapering", "Widest point" and "Scan row" to docs/design/glossary.md, with the meanings above. Sonnet. 19 December 2026: "Part" became "Part (of an area)"; "Isolate" marked retired.

Done when: the entries are in the glossary, committed and pushed.

### P6-T25: the measures

Requirements: a new requirement for describing a shape, with acceptance criteria, added to the requirements catalogue.

Needs first: P6-T24.

* [x] P6-T25a: tests first, on made-up shapes with known answers (a square, a long rectangle at 30 degrees, an L, a ring of islands, a shape crossing the 180 degree line) and on the test pack: each measure's number, the plain words for each, the choice of parts, the approved words. Opus.
* [x] P6-T25b: the core: a module in mapcore that takes an area's outline and the choice of parts and gives each measure and its words: the equal-area projection, the two copies of the outline, the rotated rectangle, compactness, solidity, convexity, tapering, balance, fragments, wiggliness of coast and border, the widest point. Every word in templates.yaml. Opus.
* [x] P6-T25c: choose the simplification share on Norway, Wales, Kansas and Chile from the packs on disk, and time the measures on Canada, Russia and the United States in desktop and both browsers. Note both in the ledger. Opus. 19 December 2026: one two-hundredth kept; desktop times in the ledger, browsers with shape mode (P6-T26). 20 December 2026: browser times in the ledger, after two faults in Pyodide's GEOS were worked round.

Done when: the Python tests pass, and the times are noted.

### P6-T26: shape mode

Requirements: VIS-2 (isolate becomes shape mode), the new shape requirement, ACC-7 (Escape never needed).

Needs first: P6-T25.

* [x] P6-T26a: tests first: Ctrl+I enters shape mode on the current area and says so; it starts on the whole area, fitted to the window; zoom and move work within it; the panel lists the measures; choosing the largest part, the largest part with the parts near it, or one part changes them; Close and Ctrl+I leave it, back where you were; no area here says so; the approved words. Opus.
* [x] P6-T26b: the core: the shape mode commands and their region in registry.yaml and every key map; the session's shape mode state; the shape list for the view (AD-6); the panel's groups. Isolate's command, words and tests removed. Opus.
* [x] P6-T26c: the desktop and web shells: the view in place of the map, the panel, the hide or show key, the Close button. Opus.
* [x] P6-T26d: tools/make_key_list.py run again; the user experience description gains a section on shape mode; docs/design/explanation.md gains "How TobyMap describes a shape". Update the release notes. Sonnet.

Done when: the Python tests and continuous integration pass.

### P6-T27: the scan

Requirements: the new shape requirement; TCH-1's tones (high inside, low outside, a click at the edge).

Needs first: P6-T26.

* [x] P6-T27a: tests first: each row's samples for a made-up shape; Up and Down move by a row and stop at the first and last; the rows cover what is in view; the whole-shape key plays every row; the row said in words; the number of rows as a setting; the approved words. Opus.
* [x] P6-T27b: the core: the scan rows, their samples, pan and timing, in the sound scene (AD-10). Opus.
* [x] P6-T27c: the desktop and web players play the sweep unchanged; sounds made with the sound tools, nothing large committed. Opus.
* [x] P6-T27d: the user experience description and the release notes. Sonnet.

Done when: the Python tests and continuous integration pass.

### P6-T28: colours, brightness and turning the view

Requirements: VIS-2 (high contrast, 7 to 1), the new shape requirement.

Needs first: P6-T26. It can go before or after P6-T27.

* [x] P6-T28a: tests first: the dialog holds changes until OK; colours too close together are refused; turning the view puts the long side across and back; the thicker outline and the slice lines. Opus.
* [x] P6-T28b: the core and both shells; the settings kept between visits in both versions. Opus.
* [x] P6-T28c: the user experience description and the release notes. Sonnet.

Done when: the Python tests and continuous integration pass.

### Batch 3 checklist

* [x] P6-T29: a short checklist for you on the United States, Scotland, Italy, Norway and Kentucky: enter shape mode, hear the measures, choose the largest part, zoom in, scan a few rows, change the colours. One check per step, "go to" with Ctrl+G. Sonnet.

### The parts shown alone

Asked for by you on 21 December 2026, from docs/design/areaSonification.md: choosing a part changed only the measures, which was confusing.

* [x] P6-T30: what is chosen (the whole area, the largest part, or one part) is drawn, scanned and measured alone. The view is fitted to it, Home fits it again, and the view moves only within it. "The largest part and the parts near it" and Shift+C are removed; C shows the largest part, then the whole area again. The panel's group "Measure on" is now "Show". Opus.
* [x] P6-T31: from your notes on trying P6-T30. Each part is named after the island, region or county it is, the largest with none "the mainland"; the Parts group says each by its name and its share of the whole, "Kodiak Island, under 0.1 percent", with a tone from where it lies in the whole, pan for east and west, pitch for north and south; the view is fitted to the land itself and the scan covers only the land's extent; and shape mode's drawing reads only its own area, as it had decoded every layer in view, 8 seconds for the United States, which is why you heard "Still drawing the map". Opus.

### Scale, moving and the shape grid

Agreed with you on 21 December 2026, in docs/design/areaSonification.md, section "Scale, moving and the grid", with the grid dividing into thirds.

* [x] P6-T32: shape mode says "Scale 300 kilometres." as the main map does, and goes no further out than the scale on arrival: "All of the shape is in view." Each scale cuts the view on arrival into the shape grid, in thirds: 1 by 1, 3 by 3, 9 by 9. Page Down divides the scale by 3 into the middle grid position; Page Up goes back to the grid position this one is in; Shift and an arrow move one grid position, stopping at the edge, "The top of the grid."; each says "Scale 300 kilometres. Position 2, 1 of 3 by 3." The grid is on the screen as drawn, so a turned view's top is the top of the screen. The scan reads the outline in view at about a pixel at a small scale, kept for each grid position. Opus.
* [x] P6-T33: from your notes on P6-T32. The Show group is a tree: the area, closed, opening to its parts and its groups of islands from the Island groups layer, groups inside groups, largest first; Enter shows any alone; C removed. "Position 2 in and 3 down in grid 9 by 9." after a change of scale, "2 in, 3 down." after a move. End: the closest scale. The scan starts at the top row on entering and at each new grid position; Ctrl+Home and Ctrl+End play the top and bottom rows. Opus.
* [x] P6-T34: from your notes on P6-T33. Space plays the current scan row again; Ctrl+Home and Ctrl+End only move, the next arrow plays; "2 across, 3 down"; H hides Details too and the view is fitted to the wider map; the panel's tone twice as loud, and one for the area itself; shares by orders of magnitude; a large outline worked out in the background at once (the United Kingdom said nothing for 10 seconds), its pieces joined only where they meet, the scan's land put together rather than joined, many parts simplified each alone. Opus.
* [x] P6-T35: from your notes on P6-T34 and your answers to DP336 and DP337. The scan's samples are cells, land when any land is in them, the land tone's pitch by how much; Ctrl+Space pauses, Space goes on, Page Down while paused goes into the ninth reached; "Top row."; the Parts group removed, the Show group's levels capped at 25 with Run report, every part grouped; "Selected, Great Britain", bold; the panel's tones placed in what is shown. Opus.
* [x] P6-T36: from your notes on P6-T35. The scan's rows fall in pitch from top to bottom, half an octave; a click every second while a shape is worked out (the earcon shape_working, its own file). Opus.
* [x] P6-T37: the drive round the edge, from your notes of 22 December 2026. The Listen group, first in the panel, chooses the raster scan or driving; clockwise from the north; beacons at any of north, east, south and west, each at its own pitch, in turn; the speed in kilometres an hour; Space starts and pauses; a small fanfare back at the start. Opus.
* [x] P6-T38: from your notes on P6-T37. The drive starts at 12 o'clock, the edge due north of the part's middle; Ctrl+Home and Ctrl+End go to 12 and 6 o'clock; each beacon has a sound of its own, a bell, two knocks, a drum and a buzz. Opus.
* [x] P6-T39: from your walk through Chad's drive. The beacons are continuous, each a slowly changing loop, and fall smoothly in pitch and brightness from ahead of you to behind. Opus.
* [x] P6-T40: from your notes on P6-T39. No driving hum in shape mode; a third choice in the Listen group, Following a beacon: one beacon goes round the edge and you steer a car after it with Left and Right, held. Opus.
* [x] P6-T41: from your notes on P6-T40. Turning half as fast, with a longer lap and a longer lead to suit; each hour of the clock said as its line is crossed; the hours and borders in the spatial voice, as NVDA stops at every key. Opus.
* [x] P6-T42: at your request, an hour is said every time its line is crossed, not only the first. Opus.
* [x] P6-T43: at your request, on shape mode's drives: the voice from a fifth of the way to the left; "Travelling 170 degrees." after 2 seconds without steering; the speed set as the time to go round, 150 seconds at first when following a beacon and 60 when driving. Opus.
* [x] P6-T44: at your request, on shape mode's drives: how far ahead the beacon keeps, from 0 to 10 seconds in tenths; the voice from half way to the left; only the way it sets off said at the start; directions in degrees, clock face or 4, 8 or 16 compass points; one sentence at a time, never overlapping, with a pause between. Opus.
* [x] P6-T45: at your request, Roaming, a fourth choice in shape mode's Listen group: the map stays still and the arrow keys, or the number pad's digits in eight directions, move a cursor that plays the scan's land or outside sound. Opus.
* [x] P6-T46: from your notes on P6-T45: Roaming and the raster scan share cells in multiples of 3 over the land's box; it starts at the top left, with Ctrl+Home and Ctrl+End for the corners, silent sides and no clicks; a choice of what is heard, and of a beep or a pulse that quickens near an edge; P says the grid position. Opus.
* [x] P6-T47: from your notes on P6-T46: when roaming, the pulses play the low sound off the land whatever is chosen; a held key repeats with no longer wait first, 8 moves a second, which is a setting. Opus.
* [x] P6-T48: from your notes on P6-T47: when roaming, beeps too play the low sound off the land; a held key waits 0.2 seconds, then makes 12 moves a second. Opus.
* [x] P6-T49: from your notes on P6-T48: when roaming with pulses, a move past a side plays the blocked sound in place of one pulse; England's Show group no longer has Great Britain in it, but "the mainland". Opus.
* [x] P6-T50: at your request, when roaming with beeps too, a move past a side plays the blocked sound. Opus.
* [x] P6-T51: at your request, tracing the edge in shape mode: the perimeter heard by the raster scan's pan and pitch, in 10 seconds or a time you set, as a continuous sound or beeps, with the neighbours said. Roaming moved to just below the raster scan. Opus.
* [x] P6-T52: from your notes on P6-T51: when tracing the edge, Ctrl+Space pauses and Space stops, back at the start; no beeps; and the fanfare at 75 percent of its volume. Opus.
* [x] P6-T53: at your request, all through shape mode Space starts and stops, and Ctrl+Space pauses, after which Space goes on. Opus.
* [x] P6-T54: at your request, tracing the edge closer in follows only the edge in the grid cell in view, and says "No perimeter visible." when there is none. Opus.
* [x] P6-T55: from your notes on P6-T54: closer in from a paused trace goes to where it had reached; the trace goes at one speed at every scale; and moving past a side of the shape grid plays the Blocked sound in every shape mode choice. Opus.
* [x] P6-T56: from your notes on P6-T55: the trace starts without the long pause; and closer in while it is going, too, goes to where it had reached. Opus.
* [x] P6-T57: at your request, the trace keeps sounding through a change of scale, in and out. Opus.
* [x] P6-T59: from your answer to DP338, each subgroup of the Information panel is sorted by itself, areas largest first and lines longest first too; and Contained by's subgroup headings say how many there are in all. Requirements: INF-4, INF-10, SRB-4. Opus.
* [ ] P6-T60 to P6-T64: making changes faster, at your request: kept test packs, testing only the area, the two unreliable browser tests, and splitting session.py. The tasks and their tick boxes are in docs/plan/faster-changes.md. Opus.
* [x] P6-T65: at your request, the Run report can be put largest first when it holds only areas, and longest first when it holds only lines. Requirement: INF-10. Opus.
* [x] P6-T66: from your notes, Ctrl+Up and Ctrl+Down go between the groups of shape mode's Information panel, and shape mode has no Details. Requirements: TCH-5, INF-10. Opus.
* [x] P6-T67: from your answer to DP339, shape mode fills the screen with the map and the Information panel alone, only its own keys work, and its panel starts with the Show group, naming the area. Requirements: TCH-5, VIS-2, ACC-7. Opus.
* [x] P6-T68: from your notes on P6-T67: the first measure says how tall or wide an area is; each measure opens to its numbers, a line each; rows and columns are set in the Listen group; and shape mode's window is held above the taskbar. Requirements: TCH-5, TCH-1, VIS-2. Opus.
* [x] P6-T69: from your notes on P6-T68: the roaming speed is set in the Listen group, and the sentence about a slant is plainer. Requirements: TCH-5, TCH-1. Opus.
* [x] P6-T70: at your request, Tall or wide always opens to the optimised bounding box's angle, width, height and ratio, under its height; its sentence no longer speaks of a slant. Requirements: TCH-5. Opus.
* [x] P6-T71: agreed with you, the measure Compact, solid and smooth is now named Shape and outline. Requirements: TCH-5. Opus.
* [x] P6-T72: at your request, shape mode's other six measures are gone, and so is M, which said them all. Shape and outline is on 1. Requirements: TCH-5. Opus.
* [x] P6-T73: as you meant only the measures below Shape and outline to go, Tall or wide is back on 1, with its optimised bounding box, and Shape and outline is on 2. Requirements: TCH-5. Opus.
* [x] P6-T74: at your request, the optimised bounding box is tall or wide as the box with north at the top is, so Micronesia's angle is 10 degrees, not 80. Requirements: TCH-5. Opus.
* [x] P6-T75: at your request, the optimised bounding box's ratio is width to height for a wide area and height to width for a tall one. Requirements: TCH-5. Opus.
* [x] P6-T76: at your request, shape mode's edge has a thickness from 0, no edge, to 5, and a colour and brightness of its own; the six colours and brightnesses are items under Colours and brightness in the View group; the slice lines are gone. Requirements: TCH-5, VIS-2. Opus.
* [x] P6-T77: at your request, shape mode no longer refuses colours that are close together. Requirements: TCH-5, VIS-2. Opus.

Done when: the Python tests and continuous integration pass.

# Part 2: pack versions and formats

Agreed with you on 18 December 2026, revised the same day after your answers. It covers knowing how each pack was built, whether a TobyMap can read it and use it correctly, and whether a newer one is out. Your answers to DP307 to DP310 are in "Your decisions" at the end of this part.

The tasks for this part, begun on 23 December 2026 at your request, so that the World build comes out in format 6:

* [x] P6-T14: the format 5 sample packs, their expected answers, and the release tests, made before anything changed. Requirements: PCK-5, NFR-4. Opus.
* [x] P6-T15: formats 2 to 4 are no longer read, and only format 6 is written. Requirements: PCK-5. Opus.
* [x] P6-T16: the pack version worked out by the build, and the title and versions out of the fingerprints of the stages before the writing. Requirements: PCK-4, DMT-1. Opus.
* [x] P6-T17: the build record, in `mapdata inspect` and the build log. Requirements: PCK-5, DMT-1. Opus.
* [x] P6-T18: format 6 and its samples, and the builder's check that every part is there. Requirements: PCK-4, PCK-5, NFR-4. Opus.
* [x] P6-T78: format 5 is no longer read, and its code, sample packs and old packs are gone, at your word of 29 December 2026; TobyMap 2026.2.0 and the format 6 packs are released together. Requirements: PCK-5. Opus.
* [ ] P6-T19: "About this pack" in the pack manager, from section 3.

One change from the plan: format 6 leaves out the search records kept by prefix, which only TobyMap 2026.1.0 used, and it cannot read format 6. That takes about 36 MB off the World pack and 166 MB off England.

## Decisions

These were agreed with you, or left to Claude Code as lead developer:

* **Formats 1 to 4 are scrapped.** TobyMap stops reading them, and the code for them is removed. No pack in use is in those formats.
* **The new baseline is format 6, not format 5.** Format 5 is not one fixed thing:
  * the network was added inside it on 8 December
  * the word list was added inside it on 17 December
  * the World pack has no word list, and the England pack has one

  A format number must name one fixed set of what a pack holds, so a sample can stand for it. Format 6 is format 5 with every part added since, all required, plus the build record from section 3 and the area centres from P6-T13. All four packs are written again in format 6 in any case, for their new versions.
* **Format 5 is still read, for now.** (Changed on 29 December 2026: dropped in 2026.2.0, P6-T78.) The packs installed on 17 and 18 December keep working after TobyMap is updated. Format 5 is dropped in a later release, once the format 6 packs are published and installed. Its sample is kept until then.
* **One number, the format number, says what a pack holds.** Any change to what a pack holds, or to what any part of it means, raises the format number. The earlier idea of a version number for each part is dropped: it is more to get wrong, and one number with a sample for each is easier to test.

  The cost is that a TobyMap refuses any pack newer than it knows, even if only a small part was added. The person updates TobyMap, which is free, and TobyMap tells them (section 6).
* **The pack version is year.format.update**, such as 2026.6.3, worked out by mapdata (section 1, DP307).
* **The TobyMap version is year.release.fix**, such as 2026.2.0. A TobyMap that reads a new pack format, or stops reading one, is always a new release number, never a fix. So a fix never changes which packs can be read. The rules and release steps are in docs/developer/releasing.md. You agreed this in conversation on 18 December 2026, with no discussion point needed.
* **Claude Code decides when the format number goes up**, as lead developer, by the rule in section 2. Each change is recorded in the pack format specification's version history, with the reason.
* **A pack is known by its name in the catalogue**, such as "england" (your question in DP308). Two packs that both cover England, made for different uses, would have two names, and each would have its own pack versions. The area a pack covers does not decide which pack it is.

## What is there now

### What works

* **The pack format number.** Every pack starts with a format number, now 5. A pack in a newer format is refused with the message "made for a newer TobyMap".
* **The checksum.** Every pack has a checksum, checked after a download (PCK-5).
* **The update offer.** When TobyMap starts, it reads the pack list on GitHub, catalogue.json. It offers an update when a pack's version is newer than the installed one, and only if this TobyMap can use the pack.

### What does not

* **The pack version never changes.** It is typed by hand into each pack's settings file, and every pack ever built says 0.1.0. So the update offer has never been made.
* **Changing the version rebuilds the whole pack.** The whole settings file, version included, goes into every stage's fingerprint.
* **The TobyMap versions a pack works with are typed by hand, and are wrong.** The World pack says it works with TobyMap 0.0.1 onwards.
* **Parts were added without raising the format number.** So "format 5" means different things in different packs.
* **Reading older formats is claimed but not tested.**
  * Formats 2 and 3 are not tested at all.
  * Format 4 is tested only through an imitation the current writer makes.
  * No real old pack is kept in the tests.
  * The tests check that packs load, not that they give the right answers.
* **"Built" is the wrong date.** The manifest's "built" date is the date of the newest source.
* **Nothing says how a pack was made**: no code, no settings, and no World pack matched with.
* **Publishing is done by hand**, and the catalogue is edited by hand.
* **Nothing says that a new TobyMap is out.**
* **The pack format specification is out of date** in places. For example, its version checks still say formats above 4 are refused.

## The plan

There are six sections. Each becomes a task.

### Section 1: a pack version that changes by itself

The pack version is year.format.update, as you proposed (DP307). For example, 2026.6.3:

* **The year** is the year the pack was written.
* **The format** is the pack's format number itself, not a count of format changes. So it still matches the format when the year changes.
* **The update** counts data updates. It starts at 1 again whenever the year or the format changes.

How it is set:

* Nobody types it. When the writing stage runs, mapdata reads the pack version already published for that pack in the catalogue:
  * if the year and format are the same, it adds 1 to the update
  * otherwise the update is 1
  * a pack never published is year.format.1
* Trial builds between two publishes get the same next pack version. Only one of them is published. `mapdata publish` refuses a pack whose pack version is already published with a different checksum (section 5).
* Each pack has its own count. England might be 2026.6.4 while the World pack is 2026.6.2.
* The order always comes out right: 2027.6.1 is newer than 2026.6.9, and 2026.7.1 is newer than 2026.6.9. The catalogue already compares versions number by number, so it needs no change.

Other changes:

* The pack version, the title and the TobyMap versions come out of every stage's fingerprint except the writing stage's. A new pack version never builds the areas again.
* The version and app_versions settings come out of the pack settings files.
* Pack versions and TobyMap versions look alike, such as 2026.6.1 and 2026.2.0. Everything TobyMap and mapdata say uses "pack version" or "TobyMap version", never "version" alone. Both are in the glossary.
* Packs installed now say 0.1.0. The first format 6 packs are 2026.6.1, or 2027.6.1 if written after New Year. Either is higher, so they are offered as updates to everyone.

### Section 2: format 6, the sample packs, and the rule for the format number

#### Format 6

* There are no optional parts. The earlier idea of needed and optional parts, where TobyMap could skip a part it did not know, is dropped. TobyMap either knows the format number, and so every part in it, or refuses the pack.
* Every part is always present in a format 6 pack, even when it is empty. For example, a pack of an area with no roads still has a network record saying it has none. The one exception is the regional coverage record, which only a regional pack has.
* So a missing part always means a damaged pack or a wrong build, never "this area has none". The writer's self-check and the release tests check that every part is there.
* The reader's code for doing without a missing part, such as a pack with no word list, stays only while format 5 is read. It is removed when format 5 is dropped.
* Format 6 holds everything a pack holds today:
  * the feature table
  * relationships
  * the contents tree
  * crossings
  * the search index with its word list
  * the network
  * drawing levels
  * the regional coverage, for a regional pack
  * the build record from section 3
  * each area's centre by the rule in P6-T13, with its named centre and admin centre where they exist
  * each pack's description and "What's new" (DP310)
* The network's own version number is folded into the format number.
* The pack format specification is rewritten for format 6: one section for each record, saying what it holds and what it means. Format 5 gets a short section on how it differs. Formats 1 to 4 keep only their lines in the version history.

#### The sample packs

* For each format TobyMap reads, two small packs are kept in `tests/samples/packs`:
  * a world pack
  * a regional pack, as the two have different coverage records
* They are built from the same small test data as the other test packs, and hold every kind of record the writer can write. A test checks this against the writer's own list of record kinds. A writer that gains a record kind with no sample to show it fails the tests.
* **A sample is never built again.** Its point is to be exactly what that format's writer made. A test checks each sample's checksum, so it cannot be replaced by accident.
* Samples are small, under 1 MB each, so they go in git. That fits the rule on large binary files.
* The format 5 samples are made first, from the code as it is, before any change.

#### The release tests

These are a set of tests, in `tests/release`, that answer: which formats can this TobyMap load and use correctly?

* For each sample pack, the test opens it and checks a list of **expected answers**, not just that it loads. For example:
  * what is said at chosen points
  * the details of a feature
  * what search finds, in order
  * the Information panel's lists, in order
  * a network move
  * the drawing's shape list at two scales

  Expected answers are kept beside each sample. Where a format really lacks something, its answer says so. This catches a change in meaning, such as a list stored in reverse order, which would load without complaint but read out wrongly.
* A pack one format above the newest is refused with "made for a newer TobyMap". A pack below the oldest is refused as "not a TobyMap pack". Both messages are checked.
* The tests write a short report in plain lines: each format, loaded or not, and answers right or not. The release notes take their list of formats this TobyMap reads from it.
* They run in continuous integration on every push, like the other tests, as the samples are small. Making a release (packaging/build.ps1) refuses to start unless they pass on the code being released.

#### When the format number goes up

The rule Claude Code follows as lead developer:

* **It goes up for any change to the pack's contents:**
  * a record kind added or removed
  * a field added or removed
  * a change to what a field or record means, or to its order or units
  * a change to what is required
* **It does not go up for** a change to the code that builds the same contents faster, or for a pack holding different map data, such as a newer planet file. That is a new pack version, not a new format.
* **When it goes up, in the same commit:**
  * the writer and reader are changed
  * the specification's section and version history get the reason
  * the two new samples are made and their expected answers written
  * the previous format's samples stay, until that format is dropped
* **Dropping an old format** means raising the oldest format read and removing its samples and their answers, together. This is done only after the newer packs are published, and is noted in the release notes.
* **Tests that make this hard to forget:**
  * A test describes the writer's output for the test data, as its record kinds and fields. If the writer's output changes while the format number does not, the test fails.
  * The samples' expected answers fail if the reader changes what an existing format means.

A line in CLAUDE.md points to this rule, so every future session follows it.

### Section 3: the pack says how it was built

A build record in the manifest gives:

* the date and time it was written
* the code: the commit, and whether there were uncommitted changes
* the TobyMap version of that code
* a fingerprint of its settings file
* each source's date
* for a regional pack, the version and checksum of the World pack it was matched with

The old "built" field becomes "data date". The record can be seen in three places:

* `mapdata inspect <pack> manifest`
* the build log
* a new "About this pack" item in the pack manager

A pack built from uncommitted code is marked as a trial pack.

### Section 4: the pack builder follows all of this

* It writes only the current format. The writer's option to write an older format, there only for the tests, is removed.
* It sets the pack version (section 1) and the build record (section 3) itself.
* It works out the TobyMap versions a pack works with from its format number, using a table in the code. The table says which TobyMap release first read each format. The catalogue gets the same values from the same table.
* Its self-check after writing confirms that each required part of the format is there.
* `mapdata check` and the build's start warn if the World pack a regional pack would be matched with is in an older format.

### Section 5: `mapdata publish`

* It puts the pack and its checksum in the pack's GitHub release. It then makes catalogue.json from the manifests of every published pack, so the catalogue can never disagree with a pack.
* It reads the catalogue back and checks every address, size and checksum.
* It refuses a pack that:
  * fails the self-check
  * is a trial pack
  * is not in the current format
  * has the same version as the published one but a different checksum
* It writes plain lines, for a screen reader.
* It never keeps an older pack in the catalogue (DP308).
* It puts the same files on Hugging Face for the web version (P6-T111): the packs first, then a catalogue.json whose web addresses are Hugging Face's.

### Section 6: telling you what is new

* **Pack updates.** These are offered at start-up, as now, and section 1 makes them happen.
* **A description and "What's new" for each pack** (DP310). Each pack holds both, written in its settings file for each build. The pack manager shows them as two separate fields in its dialog, and the catalogue carries them too, so they can be read before a pack is installed.
* **A newer pack that this TobyMap cannot read.** TobyMap says so once, instead of staying silent: "A newer England pack is available. It needs TobyMap 2026.2 or later."
* **A new TobyMap** (DP309). At start-up, TobyMap reads the latest release on GitHub and says if a newer TobyMap is out. It never downloads anything without asking, it can be turned off, and it is skipped when offline. The Help menu gains "Check for TobyMap updates", to check at any time.
* **People on an older TobyMap.** They keep the packs they have installed. The catalogue does not keep older packs for them: that is a general rule (DP308).

### For a future format 7

A list only, begun on 24 December 2026 at your request. Nothing here is built, and format 6 stays the format written, until you say so. More may be added.

1. **The length of every line**, such as a river, road, railway, street or path, worked out by the writing stage and kept in the pack. Requirements: INF-10, PCK-5.
   * Why: "Longest first" would come at once, with every line in its true place. Now TobyMap measures lines when you ask, and in a list of more than 1,000 measures only the 1,000 that reach farthest (P6-T65).
   * Time to build: about 3 minutes of processor time for England's 2.7 million lines, shared among the workers, and about 10 seconds for the World pack. Estimated from timing the sum alone, not from a build.
   * Size: about 4 bytes for each feature before compression.
   * It could later serve Details and the order of search results.
2. **The height order of bridges**, asked for by you on 30 December 2026: which of two bridges is on top where one crosses another. Requirements: VIS-1, PCK-5.
   * Why: the map draws each bridge over what goes under it (P6-T85), but where two bridges cross, as at Spaghetti Junction, the wrong one can be on top. Format 6 says what is on a bridge, but not how high.
   * What to store: OpenStreetMap's layer number, such as 1, 2 or -1, for each bridge, tunnel and culvert stop point of the network. The network stage already reads the tag ("layer" in way_tags, network.yaml) but does not write it.
   * Where the layer number changes part way along a bridge, the bridge must be split there: today one stretch is one stop point, whatever its layers. Travel in network mode must still stop once, not at each part.
   * With no number given, a bridge counts as 1 and a tunnel as -1, as OpenStreetMap's own maps take it.
   * Then mapcore/render/bridges.py draws the bridges in order of that number, lowest first.
   * Size: about 1 byte for each stop point before compression. Not measured.
3. **Rivers with width**, asked for by you on 30 December 2026: one river with its centre line, and its water from bank to bank where it is wide enough. Requirements: DAT-1, LOC-2, NAV-5, VIS-1, INF-9, PCK-5.
   * The design is docs/plan/p6-t100-river-width-design.md.
   * Why: OpenStreetMap has the banks of wide rivers, but TobyMap keeps only the centre line, so it cannot say that you are in a river.
   * What to store: two new kinds of tile entry for a river's water, and a field, water, on the river's feature record. The river stays one feature, so search finds one river.
   * Size: about 90 to 165 kilobytes before compression for each of the four large rivers tried. Not measured for every river.
4. **No countries after a continent's name in the search index**, asked for by you on 31 December 2026. Requirements: SRB-1, PCK-5.
   * Why: the build adds up to three of the countries that are partly in a continent, as it does for a river that crosses borders, so the World pack holds "Europe, Russia, Spain, Kazakhstan". TobyMap leaves them out when it searches (P6-T106), but the pack should be right in itself.
   * What to store: nothing after the name of a feature in the Continents layer. Its description is its name alone.
   * Where: Describer.parts in mapdata/stages/search_index.py, which needs a rule for continents as it has for countries. A country keeps its continent: "France, Europe".
   * The format document must say so where it describes a search row, as what the field holds changes.
   * Test: the row of every continent has no words after the name, and the rows of rivers and countries are unchanged.
   * TobyMap's own rule, in Store.search, stays for as long as it reads format 6.
5. **Views instead of scales in the pack**, to be considered, asked for by you on 31 December 2026. Not decided. Requirements: NAV-13, SCP-7, PCK-5.
   * Why: TobyMap now says a view, the distance across (P6-T110), but a pack still holds the scale, half of it. So the data manager's numbers are half of those you hear.
   * What would change in the pack: each layer's min_zoom_m and max_zoom_m, and each feature's shown_from_km, with its column in the feature table. The drawing levels' zooms, and a layer's min_size, a share of the scale, are to be checked too.
   * New names are safer than the old names with doubled numbers, such as min_view_m, max_view_m and shown_from_view_km, so a number can never be read the wrong way.
   * With it would go the data manager's side: the layer and pack settings files, tune-scales, the quality report and the guide.
   * To decide as well: whether TobyMap itself keeps the view, in saved settings, bookmark files and map types. Files already saved must still open with the right range.
   * What you see and hear would not change, nor would the pack's size.
   * Decide after you have used views for a while.
6. **Territorial waters named after the place they surround**, asked for by you on 31 December 2026. Not built. Requirements: DAT-15, INF-7.
   * Why: at Norfolk Island, Nearby says "Territorial waters of Australia, 2.2 kilometres north-east". It sounds as if Australia is there, but the mainland is about 1,400 kilometres west.
   * What would change: the waters round a territory say its name, then the country it belongs to, such as "Territorial waters of Norfolk Island, Australia". The waters of the country itself keep the name they have now, "Territorial waters of Australia".
   * In the pack, the waters round such a territory would be a feature of their own, cut from the country's.
   * To work out when it is built: which territories get their own waters, and where the cut goes when a territory's waters touch the country's or another territory's.
   * Test: the sea beside Norfolk Island has the new name, and the sea beside Sydney the old one.

## Related things

* **Regional packs and the World pack.** Identifiers are OpenStreetMap's own, so a newer World pack nearly always still matches. Section 3 records which World pack was used. The pack manager warns only if the installed World pack is older than the one a regional pack was matched with.
* **Bookmarks, settings and key files.** These already have their own version numbers. No change. The reference areas list (P6-T12) is kept in the settings, under the settings' own version number.
* **The catalogue's format.** It goes to 2 for the description and "What's new" fields (DP310).
* **The web version.** The release tests run in the Python tests. The web version runs the same core, so a browser run of them is added when the web version is taken up again.

## The order

1. **Make the format 5 samples and their expected answers from the code as it is**, and the release tests for them. This fixes today's behaviour as the reference before anything changes.
2. **Remove formats 2 to 4** from the reader and the writer, and correct the specification.
3. **Section 1, the automatic version, and section 3, the build record.**
4. **Format 6 and its samples (section 2), and the pack builder's changes (section 4).** The release tests now check formats 5 and 6.
5. **Write all four packs again.** This includes the area centres from P6-T13, so England, San Diego and the World are built once for both. Only the new centres stage, the writing stage and the stages after it run: about two hours for England, and less for the others.
6. **Section 5, `mapdata publish`.** Publish the four packs with it, and release the TobyMap that reads format 6, after its release tests pass.
7. **Section 6, telling you what is new.**
8. **In a later release, drop format 5**, with its samples.

## Your decisions

* **DP307:** the pack version is year.format.update, worked out by mapdata. Your answer: covered and in the plan.
* **DP308:** your answer: don't keep old versions of packs, as a general rule. You asked what defines a pack: its name in the catalogue, as in "Decisions" above.
* **DP309:** your answer: yes, TobyMap says when a newer TobyMap is out, and the Help menu has "Check for TobyMap updates".
* **DP310:** your answer: each pack has a description and a "What's new", shown as separate fields in the pack manager.

# Part 3: carried from Phase 5

On 17 December 2026 you went through the Phase 5 desktop checklist again (docs/checklists/phase-5-desktop-results.md) and wrote a wishlist (toDo.txt, in the repository's top folder). You chose to stop testing there and release version 2026.1.0. Everything below is carried into Phase 6, and is taken into batches in Part 1 as we go. Your answers to DP297 to DP306 are given with each item.

## Faults from the checklist

* 1.1: on starting, TobyMap said it could not load the world pack, though it then started in about 2 seconds. I started it with both packs on 17 December and it loaded each in under 3 seconds, so please try it again and note the command you used.
* 4.6: at 50.9109,-1.3679, Chine Avenue was not in Nearby, so it could not be entered.
* 8.11, DP297: in network mode on the River Itchen, facing 146 degrees, Look around (L) and Space on Nearby's items play from a different side from the direction said, such as "footpath, 12 metres north-east" heard in the left ear. DP297, asking you to try it again, is still open.
* 9.7: on the West Sussex and Hampshire border at 50.84605,-0.93249, a stretch of 1 metre where two lines join, though it is not a tripoint. DP298 (agreed): a change of neighbour lasting under 100 metres is passed through and not said.
* 11.9: driving. Ctrl+Up drives the way you last moved, which is hard to know and cannot be changed while driving. DP300 (suggestion accepted): Ctrl+Up drives the way you face and says it; while driving, Left and Right turn the drive instead of stopping it; Down still stops. A pedestrian crossing just passed was not said. The spatial voice sometimes stops after part of a word.
* 11.14: in the Earcons tab, after choosing your own sound file once, choosing another did not work until Default was pressed; and the edit box before Browse is always empty. It should show the chosen file and be named "Selected file".
* 14.5: Hampshire's Contained by still has fourth-level divisions, such as Chilcomb and Itchen Valley. Steps 14.6 to 14.17 were not done.
* 16.6: on the M4 by the Prince of Wales Bridge, Right to face Wales came to a dead end. Steps 16.7 to 16.11 were not done.

## Wording and what is said

* 7.4: "Bridge over A3024, 30 metres along West End Road": you are not sure the distance helps. Left as it is for now.
* 7.7 and 9.5: turning round, with Right at a pedestrian crossing or on a border, says what is now ahead, but not that you have turned round. Something should say so, such as "Turned round."
* 9.3: the first item of an area says "Its nearest point, 28 kilometres east". You prefer "Its border, 28 kilometres east", as the checklist said. Since P6-T88 it is "Nearest point, 28 kilometres east", at your request of 30 December 2026.
* 15.6: Ctrl+Shift+H should say "Map curtain on" and "Map curtain off", not "Map not drawn" and "Map drawn".
* Wishlist: at the staggered crossroads of Peartree Avenue, Chessel Avenue and Little Lances Hill, every road was said in the junction's name and then again with its direction. A shorter way of saying a junction is wanted.
* Wishlist: "Travelled 94 metres" as part of what a move says.
* Wishlist: when you turn at a junction to go back the way you came, nothing is said about what lies that way.
* Wishlist: US states are called "regions". DP301 (suggestion accepted): a record of each country's own words for its first and second levels, such as state and county in the United States, province in Canada, state in Australia and department in France, filled first for the countries with packs and the largest countries, falling back to "region" where none is known. Done in P6-T79; the packs are to be built again in P6-T81.

## Driving (12.6 and 11.9)

* The screen reader says far too much while driving, the hierarchy of places among it. DP302 (suggestion accepted, and the item must be visible on the map): while driving, nothing is said by the screen reader unless you press a key, such as Space. Things passed are said in the spatial voice from where they are, short names only, and only things shown on the map. Each speed has a least importance: the faster you go, the fewer and more important they are.

## The Information panel

* Wishlist: the coastline, under borders, should give its share of the border as the other entries do.
* Wishlist: Tasmania and Victoria are said to share a border of 80 metres, though Bass Strait lies between them.
* Wishlist: Malaysia is said to be in Asia, and the world list puts it under Asia, but Asia's own lists do not have Malaysia as bordering, contained or overlapping. Likely there are other such cases. Done in P6-T103: it was beyond the nearest 25.
* Wishlist: Isla de Narza, part of Colombia, with an area of 0 square kilometres: what is it?
* Wishlist: in the middle of a group, Up goes to the group heading before the current one. It should go to the current entry's group heading; only on a group heading should Ctrl+Up go to the one before.
* Wishlist: a setting for the spatial voice to say each entry as it is chosen in the panel, by the arrows or by first letter.
* Wishlist: at 51.03786,-0.32950 at a scale of 100 kilometres, Space says you are near Horsham, 2.8 kilometres away, but Horsham is not in Nearby. You asked which two rules make this happen. I will answer it in docs/design/explanation.md.
* Wishlist: going to Kentucky with search sets the scale to 500 kilometres, and Contained by lists only second-level divisions and lakes, so Louisville was hard to find.

## Settings and dialogs

* Wishlist: in the Earcons tab, when an earcon is unticked, its volume, sound file and other controls are unavailable, so Tab goes from the list straight to OK.
* Wishlist: in the Layers dialog, the minimum scale list starts with "No limit" then goes up; the maximum scale list starts with "No limit" then goes down. Done in P6-T109, with new names.
* DP299 (agreed): Up can stop beside the road at the layers of places you tick under "Stop beside the road at", all off at first, within 15 metres of the road. Kept as built.

## Speed and the map

* Search in a pack with every street was slow, up to 19 seconds for "spring road" on England (P5-T13aw). Done on 18 December 2026: about half a second now. Left: "church lane" still takes 0.6 to 0.9 seconds, and "high street" and "church lane" list main roads before the streets of that name nearby.
* Wishlist: the map should be drawn several times a second at any scale. You saw it slow with countries, continents, islands, enclaves and exclaves, oceans and seas, bays and straits, rivers, lakes, groups of islands, and cities and towns on.
* Wishlist: Choke Canyon Reservoir, 81 square kilometres, is drawn at a scale of 1,000 kilometres with 2,390 kilometres across in view. DP303 (yes, and you thought it was done already): each area layer has a smallest share of the view, below which an area is neither drawn nor listed, set in the layer's settings and tuned with mapdata tune-scales.

## New ideas

* Wishlist: Worldle says "12,000 kilometres east". Two places on one line of latitude are east of each other along that line, but the shortest way, the great circle, sets off in another direction. Which should it say? DP304 is still open. The suggestion is the direction you set off along the shortest route.
* Wishlist: a key mode with Q, W, E, A, S, D, Z, X and C for the eight directions, and S for where you are, as in Accessible Atlas. DP305: your answer is to review what these keys do now, and see whether those commands can move to other keys, so the letters are free without a separate key mode.
* A pack covering Louisville, Kentucky, and San Diego, California, the first outside England. DP306: built and in use; the point is closed.

## Checklist writing

* 12.1 had too much in one step. Steps must be broken up into smaller ones.
* Batch 1, section 4: "by your rule" did not say which one: "by which rule? I've made lots of rules." A checklist names each rule it refers to, such as "the centre rule (DP313)", and says in a few words what the rule does.

## Left over from Phase 5

* P5-T11b: the World pack installed by the pack manager from the release. The packs are published for the desktop; trying it is a step for your next checklist.
* Done on 1 January 2027, as P6-T111 and P6-T112: the web version's packs on Hugging Face, and the web version on GitHub Pages: parked at your word of 17 December 2026. What it needs: a Hugging Face account of yours with a dataset for the packs, and a write key made once; the packs and the catalogue put there (a browser page cannot read GitHub release files, and GitHub Pages holds at most 1 GB, less than the World pack); the web catalogue address set; GitHub Pages switched on; the Pages workflow changed to publish the page without a pack; and the web checklist done in Firefox first.
* Your question of 17 December 2026: one place for packs that every browser uses. A browser's private storage is its own, so as an option beside downloading, the web version could open packs from a folder on disk that you choose, such as the desktop version's packs folder, so one copy serves the desktop, Chrome, Edge and Firefox. Chrome and Edge remember the folder and ask only to allow it again; Firefox cannot remember it, so you would choose the pack file each visit. Dropped at your word, 1 January 2027.
* The web version should ask the browser to keep its packs (navigator.storage.persist), so a browser short of disk space does not delete a downloaded pack (P4-T6c left it out).
* The pack manager should make sure everyone has the World pack (your note of 17 December 2026): installing a pack with street detail, such as England, while the World pack is missing should install the World pack first, or offer to, and removing the World pack while another pack needs it should be refused or warned. The catalogue already says which packs each one needs ("depends"), but nothing acts on it yet.
* P5-T12b and P5-T12c, the web and sighted checklists, were not done.

# DP335: which land belongs inside its country

* [x] P6-T58a: the build's rule, its named exceptions, main land, and going to a country by its main land, from your answers in docs/plan/dp335-country-land-review.md. Requirements: LOC-6, DAT-10, NAV-4, INF-1. Opus.
* [x] P6-T58b: build the World pack from stage 5, about 8 hours, with `.\buildWorld.bat`. You start it.
* [x] P6-T58c: read the World pack's quality report, check the places in the review, and put the pack in your desktop packs folder. Not published: a TobyMap released before P6-T58a does not know the two new statuses, so TobyMap is released first. Opus.

The build is in pack format 6 (Part 2, P6-T14 to P6-T18, done first at your request), as pack version 2026.6.1, or 2027.6.1 if it is written after New Year. England, San Diego and Louisville are built again in format 6 after the World, from their writing stages or a little before.

# Each country's own words for its levels (DP301)

Agreed with you on 29 December 2026. US states were called regions because the tiers record had been filled only from the Western Europe trial, 32 countries.

* [x] P6-T79: the tiers record names the levels of 232 countries from Wikidata, with 13 put right by hand; only levels of government are taken as names; a level with no known name is a "first-level division" or "second-level division", in place of DP301's "region"; territories such as Guam no longer take their country's names; the quality report lists the names and the gaps. No pack format change, and TobyMap 2026.2.0 reads the names. Requirements: INF-1, DMT-3. Opus.
* [x] P6-T80: the side of the road is used only to order a roundabout's exits, and is never said, at your word. The list of countries that keep left was there already (P5-T1d) and agrees with Wikidata, but for South Georgia, now added. Seven territories with no country code in the build were taken to keep right, and are now listed: Hong Kong, Macau, Norfolk Island, Christmas Island, the Cocos (Keeling) Islands, the United States Virgin Islands, and Akrotiri and Dhekelia. Ordinary roundabouts take their direction from the way they are drawn. Requirements: NAV-5. Opus.
* [x] P6-T81: the World, Louisville and San Diego packs built again, pack version 2026.6.2, still format 6. Published on 31 December 2026. England does not need it for these names. Requirements: INF-1, NAV-5, DMT-1. Opus.
* [ ] P6-T82: read the World's quality report, check places in the United States, Canada, Australia, France and Guam, and publish the three packs at your word.

# The Information panel in the standard Windows way

Agreed with you on 29 December 2026.

* [x] P6-T83: moving through the Information panel, in normal and shape mode, only highlights; Enter or a double click activates an item; Right and Left open and close, never Enter, though a double click opens an item that only opens; the active item is said "Active," first, drawn bold, and named in the headings of Within and Show; Details and the map stay with the current feature. Desktop and web. Requirements: INF-10, TCH-5, VIS-1. Opus.

# The layers list: groups and bookmark lists

From your notes, 29 December 2026.

* [x] P6-T84: each group in the layers list has a check box; while it is clear, its layers are off and unavailable, and keep their own check boxes. The Bookmarks group holds each bookmark list, with its own check box and scale range. Desktop and web. Requirements: SCP-6, SCP-7, USR-3. Opus.

# Bridges on the drawn map

From your request, 30 December 2026.

* [x] P6-T85: bridges are drawn over what goes under them, with edges and corner ticks, at scales of 2.5 kilometres and closer. Desktop and web, with no change to the packs. Requirements: VIS-1. Opus.
* [x] P6-T86: tunnels and culverts drawn in their own way, at the same scales as bridges, at your word (DP340). Desktop and web. Requirements: VIS-1. Opus.
  * A tunnel is a dashed line, with a small bracket at each mouth. What goes over it is drawn unbroken.
  * A short culvert is a gap in the stream. A long one is dashed, as a tunnel is.
  * No change to the packs: the network's tunnel and culvert stop points have a length, as bridges do. Checked on the England pack.
  * Unlike a bridge, the ordinary line is taken out along the stretch, not drawn over. The core makes each dash as a short line, so the painters needed no dashed line style.
  * Short means 50 metres or less, chosen while building it.
* Which of two bridges is on top: waits for format 7 ("For a future format 7", in Part 2).

# Network mode: the distance moved

From your request, 30 December 2026.

* [x] P6-T87: arriving by a move in network mode, the distance moved starts with "Moved": "Moved 94 metres to junction of Peartree Avenue and Brownlow Avenue." Desktop and web. Requirements: NAV-5, NAV-6. Opus.

# Bordering: the first item of a neighbour

From your request, 30 December 2026.

* [x] P6-T88: opening a neighbour in Bordering, the first item is "Nearest point, 23 miles east", not "Its border, 23 miles east". Desktop and web. Requirements: INF-2. Opus.

# Earcons tab: an earcon that is switched off

From your request, 30 December 2026.

* [x] P6-T89: in the Earcons tab of Settings, while the chosen earcon is unticked, its volume, file, Browse and Use the default controls are disabled, so Tab goes from the list straight to OK. This takes the place of P4-T17p, which kept them in the Tab order. Desktop and web. Requirements: SON-6. Opus.

* [x] P6-T90: the controls of an earcon have short names: "Moved, volume", "Moved, file" and "Moved, default". The file box says nothing more when it is empty, and the path when there is one. Desktop and web. Requirements: SON-6, SON-8. Opus.

* [x] P6-T91: the orientation beacon's settings in the Sound tab have short names too: "Orientation beacon, volume", "Orientation beacon, interval" (the seconds from one sound to the next) and "Orientation beacon, file". Desktop and web. Requirements: SON-10. Opus.

* [x] P6-T92: on the desktop, NVDA no longer says "Orientation beacon, file grouping" before the beacon's file box in the Sound tab. Requirements: SON-8, ACC-1. Opus.

* [x] P6-T93: in the Sound tab, while "Orientation beacon on" is unticked, its volume, interval, file, Browse and Default controls are disabled, so Tab goes straight to "Orientation beacon: comes from". Desktop and web. Requirements: SON-10. Opus.

# The spatial voice in the Information panel

From your request, 30 December 2026.

* [x] P6-T94: a setting in the Sound tab, "Spatial voice: say each item in the Information panel", off at first, says each item from its direction as the arrow keys or a first letter move to it. Also, "Orientation beacon on" in Settings is now "Orientation beacon". Desktop and web. Requirements: SON-3, SON-10. Opus.

* [x] P6-T95: "Also speak spatial labels through the screen reader" in the Sound tab is now "Speak spatial labels through screen reader". Desktop and web. Requirements: SON-3. Opus.

# Shape mode for roads, railways and rivers

From your request, 30 December 2026.

* [x] P6-T96: shape mode accepts a road, a railway or a river as well as an area. Desktop and web, with no change to the packs. Requirements: TCH-5. Opus.
  * The raster scan and Roaming are high on the line and low off it, with nothing between.
  * Driving, Following a beacon and Tracing follow one main route from end to end, found through carriageways, side channels and gaps.
  * Tributaries and other context: left for now, as you said (DP341).
* [x] P6-T97: along a road, a railway or a river, shape mode's drives and trace say the countries, regions, counties and towns the main route passes, anywhere in the world, and the Information panel lists them. Desktop and web, with no change to the packs. Requirements: TCH-5. Opus.

# The Layers list opens on its first group

From your request, 30 December 2026.

* [x] P6-T98: the Layers list opens on the heading of its first group, Boundaries, and no longer on Countries. Desktop and web. Requirements: SCP-6. Opus.
* [x] P6-T99: in the Layers list, "Settings for this layer" is unavailable on a group's heading, except on Bookmarks, whose heading has the settings of all bookmarks. Desktop and web. Requirements: SCP-6, SCP-7. Opus.

# Rivers with width

From your request, 30 December 2026.

* [x] P6-T100: two trial packs with the water of the Thames, the Severn, the Amazon and the Mississippi, and the design for rivers with width, docs/plan/p6-t100-river-width-design.md. Building it waits for format 7 ("For a future format 7", in Part 2). Requirements: DAT-1, LOC-2, NAV-5, VIS-1, INF-9, PCK-5. Opus.

# Facing back in network mode

From your request, 31 December 2026.

* [x] P6-T101: at a junction in network mode, turning to face the way you came says its distance and where it leads, as every other road does: "Back, Spring Road, the way you came, 140 metres, to Catherines Close." The same on rivers, borders and the coast. Requirements: NAV-5. Opus.
* [x] P6-T102: in Details at a junction in network mode, the line for the way you came says where it leads, as every other line does: "Cedar Road, residential street, 280 metres, behind, the way you came, to Ash Road and Beech Road." The same on rivers, borders and the coast. Requirements: NAV-5, INF-1. Opus.
* [x] P6-T103: every group of the Information panel starts nearest first, and a list of more than 25 is sorted whole before its first 25 are shown, so by name Malaysia is among Asia's countries. The order you choose is kept until TobyMap closes or all settings are reset. Requirements: INF-10, INF-4. Opus.
* [x] P6-T104: Within is always smallest first; areas can also be sorted smallest first and lines shortest first; and a subgroup of more than 25 items closes when what it lists or its order changes, unless the focus is in it. Requirements: INF-10, NFR-1. Opus.
* [x] P6-T105: Ctrl+S in Within does nothing and says nothing; and a group made of subgroups has no order of its own, as each subgroup says and keeps its own. Requirements: INF-10. Opus.

# Continents in search

From your request, 31 December 2026.

* [x] P6-T106: searching for a continent says "Europe, continent", with no countries after the name, with the packs you already have. The build's own correction waits for format 7 ("For a future format 7", in Part 2). Requirements: SRB-1. Opus.

# Type a bearing

From your request, 31 December 2026.

* [x] P6-T107: Type a bearing (Ctrl+B) opens with the bearing you face now in the box, all of it chosen, so typing replaces it. Requirements: NAV-12. Opus.

# Moving on the diagonals

From your request, 31 December 2026.

* [x] P6-T108: with Num Lock on, the number pad's digits step over the map in eight directions in north-fixed, as in Roaming: 7 north-west, 8 north, 9 north-east, 4 west, 6 east, 1 south-west, 2 south and 3 south-east. 5 does nothing. Requirements: NAV-1, NAV-14. Opus.

# The scale range of a layer

From your request, 31 December 2026. You want to discuss scale more later.

* [x] P6-T109: in a layer's settings, "Maximum scale" is now "Closest scale shown" and "Minimum scale" is "Farthest scale shown". Each list starts with "No limit"; the closest then goes up from the smallest distance, and the farthest goes down from the largest. Requirements: SCP-7. Opus.

# View and zoom instead of scale

From your decisions, 31 December 2026.

* [x] P6-T110: the scale is now the view, said as the distance across, twice the number it was: "Scale 5 kilometres" is "View 10 kilometres". You zoom in and out. In a layer's settings and a bookmark list's, the range is Minimum view and Maximum view, in the order of P6-T109. Map views are now map types. What is shown, heard and listed is unchanged, as are packs, settings and bookmarks. A closer view, of 100 metres, was not wanted now. Requirements: NAV-2, NAV-13, SCP-7, USR-3, VIS-1. Opus.

# The web version, published

Taken up again at your request, 1 January 2027.

* [x] P6-T111: the packs for the web version, on your Hugging Face account as the public dataset Chessel85/TobyMap: the World, England, Louisville and San Diego packs, the same files as on GitHub, with a catalogue.json of their own. The web version's catalogue address is filled in. Requirements: PCK-2, PCK-4, DAT-9. Opus.
* [x] P6-T112: the web version on GitHub Pages, at https://chessel85.github.io/TobyMap/, with the spatial voice and without a pack, as the page installs packs from Hugging Face. It is published only when the workflow is started by hand. Requirements: PLT-3, PCK-4, SON-3. Opus.
* [x] P6-T113: after removing a pack, the pack manager's buttons work on the next pack at once. They said "Choose a pack first." until the pack manager was closed and opened again. Requirements: PCK-2. Opus.

# First-time users

Suggested to you on 1 January 2027, when the web version was published, and written down at your request. You asked to start with the welcome page. The ticked tasks are built; the rest wait for your word.

What a newcomer met before this: TobyMap said where they are and "Press F1 for keys", and F1 gave a long list of commands. There was no user guide, though P3-T15 planned one.

What every newcomer meets:

* [x] P6-T114: a "Getting started" page: ten keys, a first journey from London to Germany, and what the sounds mean. A web page, opened by Getting started, the first item of the Help menu. You read and changed the words. TobyMap also now starts in London, with a view of 1,000 kilometres and a step of 100 kilometres. Requirements: ACC-3, NAV-2, NAV-13. Opus.
* [x] P6-T115: a welcome as TobyMap starts, offering that page: Open the guide, Not now, and a check box, "Do not show this again". It comes at each start until the box is ticked, and a setting in the Movement tab turns it on again. With no World pack, it follows the question about downloading it. Requirements: ACC-3, ACC-7. Opus.
* [ ] P6-T116: a fuller user guide (P3-T15). It also explains the Windows SmartScreen warning, as the installer is not signed.
* [x] P6-T117: Report a problem, in the Help menu, opens GitHub's page for a new issue, with short questions to answer and the TobyMap version already in it. At your word (DP345) there is no email address. A form of our own that needs no GitHub account, GitLab Service Desk and a ready-made form were looked at on 1 January 2027, and you chose to leave it as it is. Later that day you asked for GitHub's ready-made form after all: labelled fields, with the version and the packs in use filled in. Requirements: SCP-1. Opus.

Installing packs:

* [x] P6-T118: the web version asks the browser to keep its packs, at each install, and at a start with packs stored at most once a week. The pack manager says whether the browser has promised to. Requirements: PCK-4. Opus.
* P6-T119, making sure the World pack is always there: not to be done, at your word, 1 January 2027. Anyone who wants to remove the World pack can.
* P6-T127, one copy of the packs for every browser: dropped at your word, 1 January 2027. Each browser downloads its own.
* [ ] P6-T120: something to do while the World pack downloads on a slow connection, such as reading Getting started.

Trust and accuracy:

* [x] P6-T121: Licence notices, in the Help menu, opens a page listing every library, its licence and the data's sources, on the website and the desktop. About TobyMap points to it. The notices were also brought up to date: they named only some of the data's sources. Requirements: DAT-9, SCP-4. Opus.
* [x] P6-T122: TobyMap 2027.1.0, for the desktop and the website together, with shorter release notes. Both were published on 1 January 2027. It also brings the fix of P6-T113. Requirements: PLT-3, PCK-5. Opus.

Before inviting many people:

* [x] P6-T123: finding places, from toDo.txt: Louisville in Kentucky was hard to find, and a search for "Norfolk Island" lists it third. The search is done, 1 January 2027: a word such as "island" or "lake", when typed, puts features of that kind first. Louisville is done, the same day: Contained by lists an area's cities and towns whatever the view, by population, so Kentucky lists Louisville second.
* [ ] P6-T124: the slow redrawing, from toDo.txt. Timed on 1 January 2027 on the desktop, around London, with the World pack only: usually about a tenth of a second at views of 100, 1,000 and 5,000 kilometres; the slowest was 0.7 seconds, at 100 kilometres. The web version, and several packs together, are not timed. Parked at your word, 1 January 2027, until after the full release; you still think performance can be improved.
* [ ] P6-T125: the live website tried in Edge, in Safari, and on a Mac with VoiceOver. None has been tried.
* [ ] P6-T126: two or three blind people who have never used TobyMap try it, before any wider announcement.

The order suggested now: P6-T123; then P6-T122 and the website published with it; then P6-T126.

# Part 4: after batch 1

The next batch is chosen with you. Likely candidates:

* Your file "understandingShapes.txt": now batch 3.
* The other "Learning a place" points, DP316 to DP329, once you have answered them. DP315 is batch 2.
* Things from the batch 1 checklist.
* Part 2, pack versions and formats, which brings the format 6 rebuild of every pack.
* Items from Part 3.
