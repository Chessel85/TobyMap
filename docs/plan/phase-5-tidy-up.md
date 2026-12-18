# Phase 5 tidy-up plan

Written on 15 December 2026, from your Phase 5 desktop checklist results (docs/checklists/phase-5-desktop-results.md). The work is task P5-T13. Its record of progress is docs/plan/phase-5-ledger.md, as for the rest of Phase 5.

It raises five questions, DP291 to DP295, added to the discussion points file with this plan. Each has a recommendation, and work goes ahead on the recommendation until you answer.

## The plan

The plan has nine parts:

1. Network mode on roads: what is said and how you move, P5-T13a to P5-T13k.
2. Rivers, borders and the coast, P5-T13l to P5-T13r.
3. Stopping at points of interest, P5-T13s to P5-T13u.
4. Driving, P5-T13v to P5-T13aa.
5. Your Phase 4 fixes that failed or need more, P5-T13ab to P5-T13ag.
6. Help and menu words, P5-T13ah to P5-T13aj.
7. Answers in writing, P5-T13ak to P5-T13am.
8. The questions DP291 to DP295.
9. Carried from Phase 5, builds and testing again, P5-T13an to P5-T13as.

In all: 44 work items, 24 for Opus and 19 for Sonnet, and one, P5-T13ag, that needs no work.

The order of work:

1. The faults in network mode first: roundabout exits, stops with no choice, the Itchen, and the border speed.
2. The wording changes, all in the core and the shells, no build needed.
3. Driving's sound: the crackle first, as it is heard all the time, then the hum and stopping.
4. The answers in writing.
5. Anything that changes a pack (the motorway junctions and slip roads, and the roundabouts if their order is stored wrongly), rehearsed on Hampshire and on a trial pack of South Wales, then one England build and one world build at the end. I tell you before the laptop gets sluggish.
6. A short desktop checklist for the tidy-up, then the Phase 5 web and sighted checklists.

## Who does each work item

As in the Phase 5 plan: Opus does anything that changes what is stored in a pack, geometry, design choices, speed work, sound, what NVDA does, and faults whose cause is not known. Sonnet does changes that follow a clear definition, such as wording, settings, dialogs and keys. Opus checks each Sonnet work item and runs its tests before it is committed.

## 1. Network mode on roads

### Roundabouts

* P5-T13a, Opus: Roundabout exits are numbered from the way you came in, in the direction the traffic goes round: clockwise where traffic keeps left, so in Britain the first exit is the nearest on your left and the other carriageway of your own road is the last; anticlockwise where traffic keeps right. The side of the road comes from the country the roundabout is in, as the build already knows it for mini roundabouts. The same for mini roundabouts: at Athelstan Road and Peartree Avenue the first exit is on your left. Found first whether the order is stored wrongly by the build or put wrongly by the core, with a test that fails before. A build is needed only if the stored order is wrong. (Checklist 2.14 and 4.3; also seen at Saltney.)
* P5-T13b, Opus: A road that meets a roundabout as two one-way lanes, one in and one out, split by a traffic island, is one exit. At the roundabout of West End Road and Townhill Way, Mousehole Lane is said once. A general rule: two links of the same name, next to each other round the roundabout, one entering and one leaving. (4.4.)

### Where Up stops

* P5-T13c, Opus: Up stopped several times on Thomas Lewis Way where it was the only road, ahead and behind, with no choice. Found out why at those places (most likely a path or service road hidden by your layer settings, a name change point, or the two carriageways meeting), then travel goes on through any junction where, with your settings, there is no choice to make. (2.14.)
* P5-T13d, Opus: In the world pack, each place where a slip road was left out stops travel on the M4, and its two carriageways are said as two roads. The world pack's settings already ask for motorway and trunk slip roads, so found out why they are not there, and fixed, so you can leave the M4 at its junctions onto the rest of the network (your answer to 16.7). Where only the M4 is left, travel goes on, as in P5-T13c. Needs a world build; tried first on a trial pack of South Wales. (16.7.)
* P5-T13e, Opus: Motorway junctions said clearly, as DP293 sets out: on the motorway, a junction is said with its number and where its slip road goes, such as "Junction 5, exit to Eastleigh and Southampton Airport", from OpenStreetMap's junction numbers and the signs' destinations; on a large interchange such as Stoneham Way, its name first. Needs an England and a world build. (2.14.)


### What is said on arrival

* P5-T13f, Sonnet: Up says the distance moved first, as you suggested: "94 metres to junction of Peartree Avenue and Brownlow Avenue." The same at a stop point: "77 metres to bus stop, Bitterne Shops." This replaces "77 metres along West End Road", which was measured from the last junction, not from where you started, and was confusing when you joined the road part way along. The approved wording in tests/mapcore/test_session.py changes with it. (2.14, 7.2, 7.3.)
* P5-T13g, Sonnet: On arrival, the road you came along is not said as "behind". At the staggered crossroads of West End Road and Mersham Gardens you hear "Mersham Gardens on the left. West End Road continues ahead." with no "West End Road behind". It is still in Details (F4) and in the list Right and Left go through, as "Back". (4.7.)

### Going back

* P5-T13h, Opus: Down goes back the way you came, to the junction you left, but keeps the way you face, as stepping backwards does. The links at that junction are said from the way you still face. Up then takes you forward again. Driving keeps Down as its stop key. The user experience description changes first, then the core and both shells. (2.14.)
* P5-T13i, Opus: The location history remembers whether you were in network mode, and on which road and link. Alt+Comma and Alt+Period put you back in network mode where you were in it, and out of it where you were not. (7.6.)
* P5-T13j, Opus: Alt+Comma's facing, as DP291 decides. Recommended: going back puts back the facing and the chosen link as they were when you left the place, so at the junction of Spring Road and Freemantle Common Road you face Freemantle Common Road at 224 degrees again, as the checklist expected. Today the facing is kept from when you arrived, 141 degrees. (13.6.)


### Bus stops

* P5-T13k, Opus: A bus stop says which side of the road it is on, from the way you travel: "77 metres to bus stop, Dean Road, on the left." Worked out in the core from the stop's own position, so no build is needed. Two stops of one name at one place are still both said, as you are happy with that. (7.6.)

	## 2. Rivers, borders and the coast

### Rivers

* P5-T13l, Sonnet: Entering a river part way along says whether you face upstream or downstream: "Network mode. River Test, downstream, 330 metres ahead to Upper Carrier." The "Back" link at a confluence says it too. (8.4, 8.6.)
* P5-T13m, Opus: The River Itchen near Twyford. At 51.03386,-1.32031, facing 167 degrees, L (Look around) said every direction about 180 degrees wrong; and Up turns back upstream among the side channels, reaching the source at Tichborne. Found and fixed, with a test on a made-up river with side channels, then followed from Twyford to its mouth with tools/follow_river.py on the England pack. (8.7.)
* P5-T13n, Opus: Where a river divides. At 50.96858,-1.49771 the Upper Carrier leaves the River Test, a side channel of the water meadows, and both flow on downstream. The build's confluences expect two rivers to join into one, not one to divide into two. Checked against OpenStreetMap, then a place where a river divides is said as such: "River Test divides. River Test slightly to the left, downstream. Upper Carrier on the right, downstream." May need a build. Your question is answered in the ledger and in explanation.md's section on rivers. (8.4.)

### Borders and the coast

* P5-T13o, Sonnet: Borders said from the way you face, as you asked: "Network mode, border of West Sussex. Facing south-west. Hampshire on the right, West Sussex on the left. 19 kilometres to where English Channel begins." A change of neighbour: "Now English Channel on the right." "On the other side" is no longer said. The coast the same way: "Hampshire on the left, English Channel on the right." (9.4, 9.5, 9.7.)
* P5-T13p, Sonnet: Enter on a border in Bordering says "Nearest point on the border of West Sussex." (9.3.)
* P5-T13q, Opus: A move along a border took about 3 seconds at times. Timed along Hampshire's border with a tool, the slow part found, and brought under the 150 milliseconds a junction-to-junction move is allowed. (9.7.)
* P5-T13r, Opus: The coast checked again on England: from the coast near Portsmouth, Up stops at each tripoint and mouth (fixed in 8cbcda5 after the checklist was written); its tripoints are said with the two areas, not "Junction of coastline". (12.1, and the fault found while writing step 12.2.)

## 3. Stopping at points of interest

* P5-T13s, Sonnet: In Settings, Network tab, the kinds of stop are shown as part of "Stop at points of interest": grouped under it, and when it is unchecked, each kind's check box is said "unavailable" and does nothing, but stays in the Tab order, as the earcons' controls do. On the desktop and in the web version. (7.9.)
* P5-T13t, Opus: Which points of interest can be stopped at, as DP292 decides. Today the list is fixed by the build: bus stops, pedestrian crossings, level crossings, stations, bridges, tunnels and culverts, as these lie on the road itself. Recommended: a second list, "Stop beside the road at", with one check box for each point layer in the packs you have open, such as Bins, Post boxes or a data manager's Bike parks, all off at first. Up then also stops at a point of a checked layer within 15 metres of the road, said with its side. Made in the core from the pack's layers, so no build is needed, and a new layer appears in the list without any change to TobyMap. (6.1.)
* P5-T13u, Sonnet: The checklist step 7.3 said "Bridge over A3024, 30 metres along West End Road" without saying what the 30 metres was. With P5-T13f it becomes the distance moved. Checked in the tidy-up checklist. (7.3.)

## 4. Driving

* P5-T13v, Opus: The crackle. A crackle like a loose wire, shortly after each move's click. Found with a recording of the mixer's output during a drive, most likely the hum's loop and the click meeting without a smooth join, and fixed. Checked with the desktop's own audio and in both browsers. (11.2.)
* P5-T13w, Opus: The hum an octave lower and about half as loud, as you asked, so its loudness now is the new loudest; the speed still raises its pitch. (11.1.)
* P5-T13x, Sonnet: New hum samples, all from the low one you liked, with different intervals between its tones: a single tone with no interval, an octave, and a fifth, made by tools\make_hum_samples.py into the sounds\samples folder, for you to choose from in the Earcons tab. (11.9.)
* P5-T13y, Opus: Pressing Ctrl+Up quickly several times made the clicks uneven and the slowing down rough. Ctrl+Up while already driving changes nothing and says nothing; speed changes reach the clicks at the next click, never sooner, so the rhythm stays even. Tested by pressing it ten times in a second. (11.3.)
* P5-T13z, Opus: Stopping has a sound: the hum falls in pitch and fades over about half a second, like an electric car slowing, instead of stopping at once. "Stopped." is said as now. (11.4.)
* P5-T13aa, Opus: Points of interest said from their direction while driving, as DP294 decides. Recommended: a setting, "Say points of interest while driving", off at first; when on, a point of interest passed within the passed nearby distance is named in the spatial voice from where it is, such as "Post office" from the left, instead of only the ding. (11.5.)

## 5. Your Phase 4 fixes that failed or need more

* P5-T13ab, Sonnet: "Unparished area" left out of Nearby and Contained by too, as you asked. With Hampshire as the current feature, Contained by no longer lists "Fourth-level divisions 1". (14.4.)
* P5-T13ac, Opus: England's lines along its border. Near Monmouth at 100 kilometres, Overlapping listed 7 lines along England's border, but only 3 rivers form the border there. Each of the 7 checked against OpenStreetMap; the rule tightened so a line counts only where it runs along the shared border for a real length, not where it crosses it or runs beside it. The report docs/plan/p5-t8g-along-report.md updated. The checklist's words "None of them only reaches the coast" meant: none is listed only because it reaches the sea, which Phase 4's rule had allowed. The tidy-up checklist says it plainly. (14.6.)
* P5-T13ad, Opus: After Copy to list or Move to list, the bookmark manager says "Copied ..." or "Moved ..." and nothing after it. The focus is put back without NVDA reading the bookmark again: found out what NVDA reads when Qt moves the focus, and the focus kept where it is for Copy, and moved to the next bookmark for Move, which is then said once, after the words. (14.8, 14.9.)
* P5-T13ae, Sonnet: Every button with an Alt key has it said by NVDA, such as "Open list button, Alt+O". The keys are written into the buttons' names with an ampersand, the standard way NVDA finds them, not as separate shortcuts. Every dialog checked, on the desktop; the web version's buttons get their accesskey or aria-keyshortcuts. (14.8.)
* P5-T13af, Sonnet: The zoom buttons for sighted users are not in the Tab order, and you want it kept so. Nothing changes in TobyMap; the checklist's step and P5-T8j's text are corrected. (14.13.)
* P5-T13ag: 14.12 needs no change: answered in P5-T13al.

## 6. Help and menu words

* [x] P5-T13ah, Sonnet: The commands Scale in and Scale out are named Zoom in and Zoom out in F1's list and the Map menu, as the buttons are (P5-T8j). What is said after pressing them still starts "Scale", such as "Scale 250 metres". (15.1.)
* [x] P5-T13ai, Sonnet: Next theme and Previous theme are named Next colour theme and Previous colour theme. (15.1.)
* [x] P5-T13aj, Sonnet: Draw the map becomes Map curtain: a menu item and a setting that is ticked when the curtain is closed, that is, when the map is not drawn, the opposite way round to Draw the map today. Your setting is kept, turned round. Its key is Ctrl+Shift+H on the Windows desktop. In the browsers Ctrl+Shift+H opens Firefox's history, so the browser key is chosen from the free keys and put in the key list; the Mac keys chosen by me from Apple's conventions. "Map curtain" goes into the glossary first. (15.1.)

## 7. Answers in writing

Each goes in docs/design/explanation.md, and you are told when it is there.

* P5-T13ak, Sonnet: What "along" and the distances on a link mean, and what Up says now (with P5-T13f). (7.2, 7.3.)
* P5-T13al, Sonnet: The Isle of Wight National Landscape. It comes from the National parks and National Landscapes layer: the Isle of Wight's protected landscape, which covers about half the island, called an Area of Outstanding Natural Beauty until 2023. Newport is not inside it, so Nearby gives the distance to its nearest edge, 1.8 kilometres south. Written as part of a short section on what Nearby's distances measure: to the nearest edge of an area you are outside. (14.12.)
* P5-T13am, Sonnet: Why Nearby lists only the M4 at the Prince of Wales Bridge: in the world pack the bridge is not a feature of its own, only a stop point on the M4, which Up stops at when stopping at bridges is on. (16.6.)

## 8. The questions

Each is a discussion point in "Discussion points.csv", with the status Open. Nothing waits for an answer: work follows the recommendation, and changes if your answer differs.

### DP291: the facing after Alt+Comma

At a junction you turned to face Freemantle Common Road, 224 degrees, but did not move. After going to Winchester and back with Alt+Comma, you faced 141 degrees, the way you arrived. You noted you had not committed to 224 by pressing Up. Recommended: Alt+Comma puts the place back as you left it, so 224 degrees, with Freemantle Common Road chosen, as if you had never jumped away.

### DP292: which points of interest can be stopped at

Today only the points on the road itself: bus stops, crossings, stations, bridges, tunnels and culverts. Recommended: as well, "Stop beside the road at", one check box for each point layer in the packs you have open, all off at first, stopping within 15 metres of the road. A data manager's new layer, such as Bike parks, appears in it by itself.

### DP293: motorway junctions

On the M27 you could not tell where you could leave. Recommended: a motorway junction said with its number and where its slip road goes, from OpenStreetMap's junction numbers and destination signs: "Junction 5, exit to Eastleigh and Southampton Airport". The slip road itself is said by where it goes, "Slip road to Eastleigh", not "primary road". Travel along the motorway stops only at junctions with an exit. Needs England and the world built again.

### DP294: points of interest while driving

You asked whether the spatial voice could give the direction of points of interest while driving. Recommended: yes, as a setting, "Say points of interest while driving", off at first. A point passed within the passed nearby distance is named from where it is, instead of only the ding. At high speed only the nearest is said, so speech does not fall behind.

### DP295: the world pack's slip roads

To leave the M4 in Wales, the world pack needs the motorway and trunk road slip roads, which it was meant to hold but does not. Recommended: put them in, which adds perhaps 5 to 10 percent to the world's road network, about 30 to 60 MB to its 1,116.7 MB. Slip roads of smaller roads stay out, as the world pack has only motorways and trunk roads.

## 9. Carried from Phase 5, builds and testing again

* P5-T13an, Opus: P5-T1m finished: the England rewrite's result (whether the pack came out the same byte for byte), docs/plan/p5-t1m-report.md, and tools/time_network.py on England for the 150 millisecond exit check.
* P5-T13ao, Opus: The edge of the street detail (16.8, not done): an easy place found, where a small road leaves England into Wales or Scotland with no roundabouts, for the tidy-up checklist.
* P5-T13ap, Opus: England and the world built again, once, with every change above that touches a pack (P5-T13a if needed, P5-T13d, P5-T13e, P5-T13n if needed). Only the stages whose fingerprints change run again; checked before each run. Announced to you before the laptop gets sluggish, run from a manualRun bat file with the run switch and a stall watch.
* P5-T13aq, Sonnet: The Phase 5 tidy-up desktop checklist: a step for each work item here, with the words as built, the checklist mistakes put right (11.7 is a normal move after driving stops, not driving; 14.6's coast sentence; 14.13's buttons), and steps 12.1 and 16.8.
* P5-T13as, Opus: A name after the distance moved keeps its capital letter: "1.3 kilometres to Stoneham, junction 5", not "stoneham" (checklist 5.6, found in P5-T13aq).
* P5-T13at, Opus: Turning round on a motorway or dual carriageway puts you on the other carriageway, going with the traffic, so travel stops at the exits, not at each joining slip road; the same for Up back the way you came at a junction; entering part way along a one-way road faces the traffic's way (checklist 5.10 and 16.7, found in P5-T13aq; the PO, 17 December).
* P5-T13au, Opus: After Down, every road at the junction is said, the road you had first come into it along among them, as Spring Road at the Spring Road crossroads; Space says the same until you move (checklist 2.13, the PO, 17 December).
* P5-T13av, Opus: At the staggered crossroads of West End Road and Mersham Gardens, "West End Road behind." is no longer said: P5-T13g's rule never took effect, as it looked for the word "behind" where the direction is kept as "back" (checklist known problems, 11.11).
* P5-T13aw DONE, Opus, 18 December 2026: Search that stays quick on a pack with every street (SRB-1, NFR-1; the PO, 17 December). Done: England built again with the word list and published; "spring road" at Southampton now 0.4 to 0.5 seconds, "church lane" 0.6 to 0.9 seconds (the ledger has every timing). Found: with only the England pack, at Southampton, searching "spring road" took about 8 seconds on the PO's laptop and 15 to 19 seconds when reproduced. The cause: a search reads and checks every name filed under the first three letters of each word typed, and 970,467 names in England are filed under "roa" (250,000 under "str", 136,000 under "lan", 140,000 under "clo"). Reading that record takes 4.6 seconds, and checking each name took 10 seconds more. The search was timed only on the world pack, which has no streets (91 milliseconds, November), and P4-T17l's "name, place" matching made each check slower. The work:
  1. Already done, not committed: two changes to mapcore/search.py that give the same results, checked on 83,000 England names with 15 searches. The place after a name is made plain only when the name's first words match, and quick checks come before slow ones. "spring road": first search about 10 seconds, again about 4.4 seconds.
  2. The build (mapdata/stages/search_index.py, in the writing stage) adds a word list: each different word, how many names have it, and where those names are kept.
  3. Store.search starts from the rarest word typed and checks only the names that have it (for "spring road", about 7,000 under "spring", not a million under "road"). A misspelt word, such as "sping", is compared with the word list, and the close words found, such as "spring", are used in its place, so "sping road" still finds Spring Road. Results in the same order as now, apart from the slowness.
  4. A pack without a word list, such as the world pack, is searched as now, so only England needs building again.
  5. Tests first: the order and misspellings on the test pack, the same results with and without a word list, and a timing check on a made-up index with a million names under one word, so this cannot come back unseen.
  6. England built again: only the writing and checks stages run (about 1 hour 50 minutes from the last build, which wrote the pack in 1 hour 36 minutes and checked it in 13 minutes). Fingerprints checked first. Announced to the PO before the laptop gets sluggish, run from a manualRun bat file with the run switch and a stall watch.
  7. Timed on England at Southampton: "spring road", "high street", "church lane", "sping road", "winchester", each first and again; the aim is under half a second. tools/check_search_places.py on the world pack, to show nothing is lost.
* P5-T13ar, Sonnet: The rest of P5-T12 as planned: the web checklist (P5-T12b), the sighted checklist (P5-T12c), continuous integration green and the phase report (P5-T12d). Then P5-T11, the test release, if you agree.

## Passed with nothing to do

For the record, these needed nothing: starting (1.1, 3 to 4 seconds; 1.2, 1,037 MB), the scratch journey and the Shift release (section 3), the dual carriageway (section 5), distance along a road (section 10), Malta, Guernsey, Jersey and the British Isles (16.1 to 16.5). Step 4.6 (the unnamed slip roads of the A3024) could not be recreated, so it is dropped. Hearing the two Dean Road bus stops twice is fine (7.6). Jersey stays in the North European Plain (16.4).
