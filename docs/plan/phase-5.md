# Phase 5 plan: network mode and driving

Version 0.1, 7 December 2026. Written by Claude Code for the product owner (PO).

This plan turns section 8 of "implementation plan.md" (version 0.9) into tasks and work items. It is built from:

* your notes in docs/design/roadRoaming.md (version 0.1, 6 December 2026), which change the agreed design of network mode in several places
* your answers to DP260 to DP282
* the work carried from Phase 4: the faults in the Phase 4 report (docs/plan/phase-4-report.md), and the fixes you agreed in DP242 to DP258, which DP281 puts in Phase 5

It raises five new questions, DP283 to DP287, added to the discussion points file with this plan. Each has a recommendation, and work goes ahead on the recommendation until you answer.

This file is also the phase's tick list: each work item has a box, ticked when it is done. A ledger, docs/plan/phase-5-ledger.md, is started with the first work item, as in Phase 4.

## How to read this plan

* "The goal" and "What your notes changed" are the parts most worth your attention.
* "Which model does each work item" says how the Opus and Sonnet labels are chosen.
* "Questions" lists DP283 to DP287.
* "Order of work" and "Heavy runs" say what is done when, and when the laptop will be busy.
* Each task has its own level 2 heading, with the same parts in the same order: requirements, what it needs first, its work items, and when it is done.
* Each work item, such as P5-T2e, is small enough for one session, and ends with its model: Opus or Sonnet.
* The last sections cover the exit checks, your acceptance checklist, closing the phase, risks, and what is left for later.

Words follow the glossary. This plan uses the words junction, link, dead end and road roaming, added on 6 December 2026, and network, network type, stop point, scratch journey and tripoint, added on 7 December 2026 (P5-T0d).

## The goal

Travel along any line or network, stop at points of interest, and drive:

1. Choose a road, river, railway, coastline or border in the Information panel, press Enter to go onto it, and press N. You are now in network mode, facing along the line towards the nearest junction.
2. At each junction you hear what the junction is and the roads leading away. Left and Right turn you to each in turn, and its words come from its direction. Up travels to the next junction.
3. Pressing Up again and again follows one road to its end, through bends and sharp turns, as long as it keeps its name.
4. Holding Shift lets you try a route and come back: let go of Shift and you are where you started, facing the way you faced.
5. Round a county by its border, down a river to the sea, along a coast from one border to the next.
6. Stop at bus stops, crossings, bridges and stations along the way, if you choose to.
7. Measure the distance along a road or river between two points.
8. Drive: move continuously along a road, or straight ahead in stepping mode, at a speed you set, hearing what you pass.
9. Your agreed fixes from the Phase 4 checklists are done first, so the application you use every day gets better while the network data is built.

What Phase 5 does not do: lines of latitude and longitude as a network (dropped, DP278), named long-distance routes such as the Pennine Way (Phase 6, DP278), keeping to one-way rules when driving, and shortest routes between places (never, DP17).

## What your notes changed

The design of network mode in the user experience description (section 5.5) and the requirements (NAV-5) was agreed in 2025. Your notes on roadRoaming.md and your answers to DP260 to DP282 change it. These are the decisions this plan builds, in one list, so they can be checked:

### Getting on and off

* Network mode is the general name. Road roaming is network mode on roads, used only in the documents (your note on section 1).
* You must already be on a line to enter. The current feature must be a line in a network (a road, path, railway, river, canal, stream, coastline or border) and you must be on it. Enter on a line in the Information panel puts you on it, at its nearest point (DP274).
* Otherwise N plays the blocked sound and says "Not on a line." (DP274). There is no snapping to the nearest road.
* In the Bordering group, each area can be expanded to show the nearest point of its border, and Enter on that goes there and makes the border the current feature (DP274).
* N goes in and out of network mode. It does not cycle network types (your note on section 4.1).
* The network is the kind of line you start on (DP275). Roads: every road a car can use, without service roads. A setting, "In network mode, include paths with roads", off at first, adds paths, tracks and service roads. Starting on a path always includes the roads, as paths join them. Waterways: rivers, canals and streams together. Railways: every railway line. Borders: borders of the same level as the area you chose. Coastline: its own network.
* Entering network mode puts you in free facing, facing along the line towards the nearest junction. You hear the name of the line you are on, then either how far it is to the next junction and in which direction, or, at a junction, what the junction is (your notes on sections 3 and 4.1).
* Leaving network mode puts back the orientation you had before. If that was free facing, your facing is not changed (your note on section 4.1).

### At a junction

* Left and Right go round the links leading away, clockwise for Right. Choosing a link turns you to face it, over a short turn time, the same for any angle, so the beacon moves smoothly round. The turn time is a setting, 0.25 seconds at first (your note on section 5.2).
* There is no turning with Shift or Ctrl and the arrows in network mode: the network sets your facing (your note on section 1).
* Part way along a link, Left and Right turn you round to face the other way (your note on section 3).
* On arrival, Up's choice is, in order: the link with the same name as the one you came along, wherever it goes, even round a sharp turn (DP282); otherwise the link nearest to straight ahead, if one is within 30 degrees; otherwise none, and Up plays the blocked sound (your note on section 3).
* Down goes back the way you came, and turns you to face the way you travel (your note on section 1).
* Arrival bearings come from the last stretch of the real road, not a simplified line: a road that sets off east and bends north to a T-junction leaves you facing north (your note on section 3).

### Directions and words

* A new setting, "Network mode directions": absolute or relative. Absolute uses the bearing format chosen in Units. Relative uses the relative formats from Units, such as "at your 2 o'clock", plus a format only for network mode, Words, chosen at first (your note on section 1, DP277).
* Words: ahead, within 15 degrees either side; slightly left or right, 15 to 60; left or right, 60 to 120; sharply left or right, 120 to 165; back, beyond 165 (DP277).
* At a junction, relative directions are measured from the way you faced when you arrived, and stay measured from there while you turn through the choices. Sounds, the beacon and look around follow the way you actually face (DP276).
* On arrival, the road you came along "continues" only when it carries on ahead: "Spring Road continues ahead. Catherines Close on the right." When it turns, it is said like any other road: "Spring Road on the right." (DP277, DP282.)
* Where a link leads: the roads at the next junction, such as "to Moorgreen Road and Peter Crescent" (your note on section 3; DP286 asks about the word "intersection").
* Unnamed roads and paths are said by their kind: service road, track, footpath, cycle path, bridleway, steps (DP273).
* Each link's words come from its direction in the spatial voice, after a short tone from the same direction (DP270).

### Travelling

* Travel stops at the first of the next junction, the next stop point if stopping is on, and the step distance (DP68; your note "not sure about step distance but go with it for now"; DP284 asks about roads).
* Bridges, tunnels and crossings are stop points: you stop at them only when stopping is on (your note on section 7.5).
* Junctions within 20 metres of each other are one junction (section 7.2, "give this a go"). The two sides of a dual carriageway are one road, said once as "dual carriageway" (section 7.3, agreed).
* A roundabout is one junction with numbered exits, and going along an exit takes you round and out in one move (DP267).
* One-way streets can be travelled both ways, and the direction is said: "one way, against the traffic" (section 7.4, agreed).
* At the edge of a regional pack: "End of the street detail. Only main roads beyond here." A checklist step tests this (section 7.6).
* Alt+Comma, back to a previous place, puts back the facing you had there, so each place in the location history keeps its facing (your note on section 1).

### Scratch journeys

* Holding Shift, the arrow keys work as usual. Letting go of Shift after at least one move goes back to where you were and the way you faced, with no sound, and says where you are, as Space does (your note on section 6.1, DP280).
* Moves made while Shift is held do not go into Passed over or the location history, and do not change the current feature. Pressing Shift alone says nothing. Shift+Space still repeats the last thing said (DP280).
* This replaces the suggested Shift+Up "look along the road".

### Borders

* You go round the area you chose, keeping it on the same side. A border is said by the area on the other side, and the area you go round is said once, on entering: "Network mode, border of West Sussex. Surrey on the other side, 40 kilometres to where Kent begins." At a junction: "Now Kent on the other side." Left and Right offer the third border, said by the two areas it separates: "Right, between Surrey and Kent." (DP279.)

### Network types

* Phase 5: roads, paths (footpaths and bridleways are paths), railways, waterways, coastline and borders. Not lines of latitude and longitude. Named long-distance routes, such as the Pennine Way, the South Downs Way, the King Charles III England Coast Path and the National Cycle Network, in Phase 6 (DP278).

## Which model does each work item

The same rules as Phases 2 to 4. Opus is chosen when a work item:

* needs a design decision the documents do not make, or must weigh several approaches
* is geometry where mistakes are subtle, such as junctions, joining packs, borders and coasts
* runs in real time or across threads, such as turning, driving and the Shift release
* touches the screen reader interfaces, where what NVDA does must be found out, not assumed
* is a heavy pipeline run, or changes the pack format
* measures and improves speed, or publishes anything outside this laptop
* is a fault whose cause is not yet known

Sonnet is chosen when a work item:

* follows a pattern that already exists in the code, such as a command, template, setting, dialog or Information panel group
* has its behaviour fully written down here, with tests that say exactly what is right
* is documentation, a checklist, a CSV file or a list of keys
* is a second shell copying behaviour the first shell and the core already define

When a Sonnet work item meets something this plan did not foresee, it stops, writes a note in the ledger, and the work item is handed to Opus.

In this plan, 78 work items are labelled: 40 Opus and 38 Sonnet. Network mode is new data, a new pack section and new real-time behaviour, so Opus has the larger share.

## Questions

Each is a discussion point in "Discussion points.csv", added with this plan, with the status Open. Nothing waits for an answer: work follows the recommendation, and changes if your answer differs.

### DP283: leaving network mode

N leaves network mode. Recommended: M leaves it too, as it leaves hierarchy mode, and a jump (a search result, a bookmark, Ctrl+G, Backspace, or Enter on an item that is not a line of the same network) leaves network mode and says so: "Left network mode." Enter on another line of the same network stays in network mode, on that line.

### DP284: the step distance on roads

You were not sure about travel stopping at the step distance. Recommended: a setting, "On roads and paths, go to the next junction", on at first. Then Up on a road always reaches the next junction or stop point, and the step distance applies only to railways, waterways, coastline and borders, where links can be hundreds of kilometres long.

### DP285: the network's size in the packs

The network is stored in each pack, as a part of its own, so a pack without it still opens. England is 1,179 MB now. Recommended: build the network on Hampshire first, estimate England from it, and go ahead if England stays under 1,400 MB; if not, ask you before building, with the choices (a separate England network pack, or fewer kinds of path).

### DP286: "intersection" or "junction"

Your note on section 3 says "to intersection of Moorgreen Road and Peter Crescent". The glossary's word is junction. Recommended: say only the roads, "to Moorgreen Road and Peter Crescent", which is shorter, and say "junction" where a word is needed, as in "Junction of Spring Road and Catherines Close".

### DP287: the networks in the world pack

The world pack has no streets. Recommended: its networks are the main roads it already has (motorways, trunk and primary roads), its railways, its rivers, the coastline, and the borders of countries and first-level divisions. Going off the edge of a regional pack on a main road carries on along the world pack's main road.

## Order of work

1. P5-T0, the start of the phase: these questions, the design documents brought into line with your notes, the key list, and the test pack's network samples.
2. P5-T7 to P5-T9, the work carried from Phase 4, in short sessions, so the fixes reach you early. These can be done while P5-T1's design is written.
3. P5-T1a to P5-T1k, the network in the pipeline, on the test pack, then P5-T1l, the Hampshire trial.
4. P5-T2, network mode in the core and both shells, on the test pack and the Hampshire pack. You can try it on Hampshire before England is rebuilt.
5. P5-T3, P5-T4 and P5-T5: stopping at points of interest, rivers, and distance along a line.
6. P5-T1m, England and the world rebuilt with the network, once everything the network needs from the build is in.
7. P5-T6, driving.
8. P5-T10, the data manager's drawing tool (DP246).
9. P5-T12, the checklists and the report, then P5-T11, the test release and publishing, if you agree.

## Heavy runs

Each is announced to you before it starts, runs with the run switch (continue.txt), one heavy job at a time, with a stall watch, from a manualRun bat file.

* P5-T1l: the Hampshire build with the network. Under an hour.
* P5-T1m: England with the network, 4 to 7 hours with --away, and the world, about 7 hours. Only the new stages and those after them run again, if the stage fingerprints allow it: this is checked before each run.
* P5-T1m: England's writing stage run twice, to check the pack is identical (DMT-1). About 2 hours.

---

## P5-T0 Start of the phase

Requirements: every phase (SCP-3, SCP-5, NFR-5, DEL-2).

Needs first: nothing.

Work items:

* [x] P5-T0a Versions: no new check needed; the PySide6 check was done in Phase 4 (the PO, 7 December 2026). Opus.
* [x] P5-T0b The questions: DP283 to DP287, written with this plan. Done with this plan. Sonnet.
* [x] P5-T0c Done 7 December 2026: requirements catalogue 0.21, user experience description 0.45, architecture 0.13. The design documents brought into line with "What your notes changed": NAV-5's acceptance criteria rewritten (entering only from a line, free facing on entry, no lines of latitude and longitude, the arrival rules), NAV-6, NAV-14 and INF-12 checked; the user experience description's sections 5.5 and 5.6 rewritten from roadRoaming.md; the architecture's sections 6.6 and 7.7 (no graticule network, the network section of a pack, arrival bearings from the real road). Opus.
* [x] P5-T0d Done 7 December 2026: implementation plan 1.0, glossary, roadRoaming.md marked as folded in. The implementation plan at version 1.0: section 8 from this plan, long-distance routes added to Phase 6, the browser speed left to P7-T4a; the glossary's new words (network, network type, stop point, scratch journey, tripoint, if not there); roadRoaming.md marked as folded into the user experience description. Sonnet.
* [x] P5-T0e Done 7 December 2026: N, Shift+N for distance along a line, Shift+Up and Shift+Down for scratch journeys, Ctrl+Up and Ctrl+Down, Ctrl+Page Up and Ctrl+Page Down (Alt in the browsers), Cmd on a Mac; keymap.csv checked up to date, and made again by each work item that adds a command. The key list, docs/plan/p5-t0e-keys.md: N, the Shift release, Ctrl+Up and Ctrl+Down for driving, Ctrl+Page Up and Ctrl+Page Down for speed, distance along a line, and the Mac keys, chosen from Apple and VoiceOver conventions without asking you. Checked against NVDA's own keys, and against Ctrl+Up and Ctrl+Down, which move between groups in the Information panel (another region, so no clash). keymap.csv made again. Sonnet.
* [x] P5-T0f Done 7 December 2026: docs/plan/p5-t0f-shift-note.md. From NVDA 2026.2's own source: Shift down pauses speech, an arrow with Shift held clears the pause and is said, letting go of Shift does nothing to speech, and any new words clear a pause before they are spoken. So the words after a scratch journey are heard, and P5-T2k need not wait. The checklist step is in the note, for P5-T12a and P5-T12b. NVDA and the Shift key: find out, with NVDA running, what NVDA does when Shift is pressed and let go while it is speaking (NVDA pauses speech on Shift), and whether the words said after a scratch journey are heard. The answer decides whether P5-T2k must wait for speech to resume. A short note for you, and one checklist step. Opus.

Done when: the documents agree with this plan, and the questions are in the discussion points file.

## P5-T1 The network in the pipeline

Requirements: NAV-5, NAV-6, DMT-1, DMT-7, PLT-4. Architecture 6.6.

Needs first: P5-T0c.

The streets and paths in the England pack are joined by name and simplified to 2 metres. That suits the map and the lists, but loses where roads really meet. The network is built from OpenStreetMap's own shared points, before any simplifying, as a new stage after line-crossings, and written into each pack as a part of its own.

Work items:

* [x] P5-T1a Done 7 December 2026: docs/plan/p5-t1-design.md, version 1.0; glossary: name change point, edge point. The design, docs/plan/p5-t1-design.md: which OpenStreetMap tags make each network type; the rules for junctions, bends and name changes; merging junctions within 20 metres; pairing the two sides of a dual carriageway; roundabouts; stop points; the network part of a pack (junctions, links and stop points, with offsets as np.intp for Pyodide); joining across packs; and the expected size. Opus.
* [x] P5-T1b Done 7 December 2026: tools/make_network_samples.py, a made-up network town in tests/samples/network (two adjoining sample boxes) with outlines; the river into the sea and the tripoint are in the real samples already (README). Network samples for the test pack, in tests/samples: a three-road junction (NAV-5's test), a road that bends from east to north before a T-junction, a road that turns sharply at a junction keeping its name, a staggered crossroads, a dual carriageway with a road crossing it, a roundabout with four exits, a one-way street, a dead end, a loop, a bus stop, a pedestrian crossing, a bridge over a river, a river into the sea, a footpath joining a road, three counties meeting at a tripoint, and a road running off the sample's edge into a second sample pack. Sonnet.
* [x] P5-T1c Done 7 December 2026: the network stage, mapdata/stages/network.py, with mapdata/config/network.yaml; in the regional test pack; tests/mapdata/test_network.py. Roads and paths: read the ways with their node identifiers, unsimplified, one part of the planet file at a time; find junctions where three or more ways meet or a way ends; pass through bends and places where only the name changes; store each link's name, kind, network type, length, one-way, shape, the junctions at each end, and its bearing as it leaves and arrives, from the last 15 metres of the real road. Opus.
* [x] P5-T1d Done 7 December 2026: network.tidy in mapdata/stages/network.py; every roundabout, pair, merge and mini roundabout listed in network.json, for the quality report's network section (P5-T1k). Awkward places: junctions within 20 metres merged into one; the two sides of a dual carriageway paired as one road where they run side by side; each roundabout made one junction, with its exits in the order the traffic goes. Each merge listed in the quality report, so wrong ones can be found. Opus.
* [x] P5-T1e Done 8 December 2026: network.stop_points in mapdata/stages/network.py, settings under stops in network.yaml; stations wait for the railways network of P5-T1f. Stop points: bus stops, pedestrian crossings, level crossings, stations, and bridges and tunnels (from the ways' bridge and tunnel tags and from the line-crossings stage), each attached to its link with its distance along it and its category. Opus.
* [x] P5-T1f Done 8 December 2026: railways and waterways as networks of their own in mapdata/stages/network.py, settings under railways and waterways in network.yaml; confluences with their main river, mouths with their sea or lake; stations, level crossings, culverts and bridges over waterways as stop points. Railways and waterways: railway lines as one network; rivers, canals and streams as another, each link knowing which way is downstream (OpenStreetMap draws waterways downstream), each confluence knowing which river joins which, and each mouth knowing the sea it reaches. Opus.
* [x] P5-T1g The coastline as a network, from the coast stretches already in the packs: its junctions are where a land border reaches the coast and where a river reaches the sea, so going along a coast stops at each country's or county's border. Opus.
* [x] P5-T1h Borders as networks, one for each administrative level, from the shared edges the build already makes (AD-16): junctions at tripoints and where a border reaches the coast, each link knowing the area on each side. Opus.
* [x] P5-T1i Done 8 December 2026: mapcore/packs/network.py, the network records network and network/T/X/Y at tile level 13, the manifest's network version, the self-check and pack-format.md extended, the test packs test-network and test-network-east; "No network here." in the templates for P5-T2c. The network part of a pack: writing it, the manifest's version raised, the pack check extended, and the reader in mapcore/packs; a pack without a network still opens, and network mode then says "No network here." Opus.
* [x] P5-T1j Done 8 December 2026: each network of a regional pack cut to its coverage, edge points where it leaves; edge points on the 180 degree line in the world; the world pack's network stage and settings (DP287), reading the whole planet file. Joining across packs: a link that leaves a regional pack's coverage keeps the identifier of its last OpenStreetMap point, so the core can carry on along the same road in the world pack or a neighbouring regional pack; the world pack's networks as DP287 says. Opus.
* [x] P5-T1k Done 8 December 2026: the report's network section, its two CSV files, and network check places in the checks stage (network_places), for the made-up town, Hampshire and England; DP288 on the Chessel Avenue junction's names. The quality report: a network section with counts of junctions, links, dead ends, merged junctions, dual carriageways, roundabouts and stop points by kind; new check places, such as the junction of Spring Road, Chessel Avenue and West End Road having 4 ways, and the Thames reaching the North Sea. Sonnet.
* [x] P5-T1l Done 8 December 2026: docs/plan/p5-t1l-hampshire-network-report.md. Network stage 2 minutes 44 seconds, peak 1,642 MB, the same files when built twice; the network 19.6 MB of the 72.65 MB pack; 11 network check places pass (classes added to a check place, so footpaths at a road junction are not counted); England's network about 435 MB, the pack about 1,600 MB (DP285: built regardless); England's network stage would need 25 to 30 GB (P5-T1la); the world's network 2 to 3 GB at 2 metres (DP289). The Hampshire trial: build Hampshire and the Isle of Wight with the network; time, memory and size of each new stage; the network checked at ten places you know, written as a report, docs/plan/p5-t1l-hampshire-network-report.md, with the estimate for England and the world (DP285). Opus.
* [x] P5-T1la Done 14 December 2026: docs/plan/p5-t1la-network-memory-report.md. England's network stage alone: 30 minutes, peak 8.8 GB; Hampshire's 827 MB against 1,984 and its networks the same, byte for byte; England's the same when built twice; the world's rehearsal waits for DP289. The network stage within 12 GB on England's data (P5-T1l found it would need 25 to 30 GB, scaled from Hampshire's 1,360 MB): find where the memory goes on Hampshire, then bring it down, such as by making the roads network a reading box at a time and joining the boxes at their edges, dropping each box's ways once their points are counted, and reading only the features' ids and names. The networks made must stay the same, byte for byte, on Hampshire. Checked by running the stage alone on England's data (a rehearsal), timed, with its peak memory; also the world's, after DP289. Opus.
* [ ] P5-T1m England and the world rebuilt, after P5-T3 and P5-T4 have what they need from the build: with the network, the stop points, the river directions, and the changes since the last builds (DP242, DP243's search change). Stage fingerprints checked first, so only what changed runs. England's writing stage run twice to check the pack is identical (DMT-1); then the Thames acceptance script, tools/follow_river.py with tests/acceptance/thames.yaml, run on England (P5-T4c). Opus.

Done when: the Hampshire, England and world packs have networks, their check places pass, and building twice gives the same pack.

## P5-T2 Network mode

Requirements: NAV-5, NAV-11, ANN-3, SON-2, SON-10, VIS-1. Rules: the core does the work (AD-1), every key in the command list (AD-3), every word from the templates (3.4).

Needs first: P5-T1i on the test pack, then the Hampshire pack for trying by hand.

Work items, in order:

* [x] P5-T2a Done 8 December 2026: mapcore/store/network.py (Store.network), tests/mapcore/test_network_store.py, tools/time_network.py; on Hampshire a move takes 0.2 ms at the 95th percentile, 6 ms into a new pack tile. The network in the store: read the network part of each open pack, join links across packs by their OpenStreetMap point, and answer quickly the links at a junction, the nearest point on a link, and the next junction or stop point along a link. Timed: a move must leave most of the 150 milliseconds for speech (NFR-1). Opus.
* [x] P5-T2b Done 8 December 2026: mapcore/world/network.py (NetworkState, held as WorldState.network), entering and leaving in mapcore/world/state.py; each place in the location history keeps its heading. Where you are in network mode: the network, the junction you are at or the link and how far along it, the way you face, the way you faced on arrival, the chosen link, and the orientation to put back on leaving. Each place in the location history keeps its facing, so Alt+Comma puts it back, in every mode. Opus.
* [x] P5-T2c Done 8 December 2026: mapcore/network_mode.py, N (network.toggle) in the command list, the Map menu and the key maps; tests/mapcore/test_network_mode.py. Entering and leaving: N; the check that the current feature is a network line and you are on it, otherwise the blocked sound and "Not on a line."; free facing, facing towards the nearest junction; what is said on entering; leaving with N (and M and jumps, DP283), putting back the orientation. Opus.
* [x] P5-T2d Done 8 December 2026: Enter puts you on the network's own line; Bordering's "Its border"; Enter on a stretch of coast chooses the coast; Enter on a line of the same network keeps network mode; tests/mapcore/test_network_panel.py. Getting onto a line from the Information panel: Enter on a road, river, railway or coast goes to its nearest point and makes it the current feature; in the Bordering group, each area expands to the nearest point of its border, and Enter goes there and makes the border the current feature (DP274). Sonnet.
* [x] P5-T2e Done 8 December 2026: network_mode.arrival_choice and next_choice, the arrow keys at a junction and part way along, tests/mapcore/test_network_choices.py; Up with a choice and Down wait for P5-T2h. The choices at a junction: the links in clockwise order, the way you came among them as "Back"; the choice on arrival (same name wherever it goes, else within 30 degrees of ahead, else none); Left and Right going round; part way along a link, Left and Right turning you round; Up with no choice plays the blocked sound. Opus.
* [x] P5-T2f Done 8 December 2026: the setting network_directions in the Units tab (absolute, relative, words; words at first), formats.turn_word, words.network_direction_text, tests/mapcore/test_network_directions.py. The setting "Network mode directions", absolute or relative; Words added to the relative formats, for network mode only, chosen at first; directions measured from the way you faced on arrival (DP276, DP277). Sonnet.
* [x] P5-T2g Done 8 December 2026: network.at_junction_roads and its parts, network_sides, one way and dual carriageway in a link's name, loops, long links (LONG_LINK_M, 1 kilometre), network.part_way; tests/mapcore/test_network_words.py. The words, all in templates.yaml, with the approved wording held in tests/mapcore/test_session.py: what is said on entering; the junction on arrival ("Junction of Spring Road and Catherines Close. Spring Road continues ahead. Catherines Close on the right."); each link ("Right, Chessel Avenue, 220 metres, to Westfield Road and Hill Lane"); dead ends, loops, long links ("to Moorgreen Road, in West End"); unnamed roads by kind; one way; dual carriageway; part way along ("Spring Road, 100 metres along, 40 metres to Catherines Close"). Sonnet.
* [x] P5-T2h Done 8 December 2026: network_mode.travel (ahead now uses it), Up and Down in the session, the setting "Respect step distance on networks" in a new Network tab with Network mode directions (DP284), the road travelled left out of Passed over and the crossing sounds; tests/mapcore/test_network_travel.py. Travelling: Up along the chosen link; stopping at the next junction, stop point or step distance (DP284); passing through bends and name changes; facing the last stretch on arrival; Down back the way you came, turning to face the way you travel; what you pass said and put in Passed over, as after a step, using the background search along the link's real shape. Opus.
* [x] P5-T2i Done 8 December 2026: the setting network_turn_s, "Turn time in seconds", in the Network tab; Response.turn, the beacon placed every 25 milliseconds through the turn; the desktop mixer and the web's Web Audio nodes follow it; tests/mapcore/test_network_turning.py. Turning: choosing a link turns you over the turn time, a setting, 0.25 seconds at first, the same for any angle; the sound scene and the beacon follow smoothly; a key pressed during a turn finishes it at once; speech is not held back by the turn. Opus.
* [x] P5-T2j Done 8 December 2026: the earcon network_link, "Link's direction", in the Earcons tab; Session._link_heard, measured from the way you faced on arrival (DP276); muted, the screen reader says the words; tests/mapcore/test_network_link_sound.py. Hearing each link from its direction: a short tone from the link's direction, then its words in the spatial voice from the same direction (DP270), as "hear its direction" does in the Information panel; a new earcon, switchable in Settings. Opus.
* [x] P5-T2k Done 9 December 2026: Shift+Up and Shift+Down travel, Shift+Left and Shift+Right choose; each shell sends network.scratch_end when Shift is let go, at once (P5-T0f), and only while one is open; tests/mapcore/test_network_scratch.py, tests/desktop/test_scratch_desktop.py and tests/web/test_network_page.py. Scratch journeys: the shells report Shift being let go as a command in the command list; the core keeps where you were at the first move with Shift held, keeps those moves out of Passed over, the location history and the current feature, and on the release goes back, with no sound, and says where you are as Space does. Uses P5-T0f's finding. Opus.
* [x] P5-T2l Done 9 December 2026: tests/mapcore/test_network_borders.py on the new borders test pack. Borders: going round the chosen area keeping it on the same side; each border said by the area on the other side; "Now Kent on the other side." at a junction; the third border "between Surrey and Kent"; only borders of the same level (DP275, DP279). Opus.
* [x] P5-T2m Done 10 December 2026: tests/mapcore/test_network_roundabouts.py. Roundabouts and dual carriageways in what is said and in travel: "Roundabout, 4 exits", exits numbered from the one after the way you came in, in the direction the traffic goes; going along an exit takes you round and out in one move; a merged junction said as "Staggered crossroads of …". Opus.
* [x] P5-T2n Done 10 December 2026: network_mode.detail_ends, Networks.into_detail, the words network.detail_ends and network.to_detail_end, the test pack test-network-main; tests/mapcore/test_network_detail_edge.py. The edge of the street detail: arriving where the regional pack ends, "End of the street detail. Only main roads beyond here.", and carrying on along the main road in the world pack or the next regional pack. Opus.
* [x] P5-T2o Done 11 December 2026: Space, Details and Ctrl+Enter in network mode, tests/mapcore/test_network_where.py. The current feature, Space and the Information panel: the current feature is the junction or the link (NAV-11); Space and "where am I" say it with the area; Details lists the roads at the junction with their kind and length. Sonnet.
* [x] P5-T2p Done 11 December 2026: Session._network_marks, SceneBuilder._network (frame key "network"), painted by desktop/map_widget.py and web/js/painter.js; tests/mapcore/test_network_map.py, tests/desktop/test_network_map_desktop.py. The map: the current junction marked and the chosen link drawn in the highlight colour, for a sighted helper (VIS-1). Sonnet.
* [x] P5-T2q Done 11 December 2026: the shell already had no logic of its own (the registry, P5-T2i, P5-T2k); tests/desktop/test_network_keys_desktop.py holds N and the turn's hand-over by real key events. The desktop shell: N, the Shift release, the turn's timing, and nothing else of its own. Sonnet.
* [x] P5-T2r Done 11 December 2026: window.tobymap.networkMarks for the tests; tests/web/test_network_page.py passes in Chromium and Firefox. The web shell: the same, in Chromium and Firefox, with the browser tests. Sonnet.
* [x] P5-T2s Done 11 December 2026: F1 lists N and the scratch journey keys from the registry (tested in test_session.py); keymap.csv is up to date; the user guide does not exist yet (P3-T15 was never done), so network mode's section is in docs/design/explanation.md, "How network mode works", for it to take. Help, the key reference and the user guide's network mode section. Sonnet.
* [x] P5-T2t Done 11 December 2026 on Hampshire: docs/plan/p5-t2t-network-timing-report.md; desktop 95th percentile 24 ms, Chromium 39, Firefox 77, all meeting NFR-1; England waits for its network (P5-T1la, P5-T1m); a fault in the drawing found and fixed (mapcore/geo/clip.py). Timing: tools/time_network.py, a walk of 200 moves junction to junction on the Hampshire and England packs, on the desktop and in both browsers, with the time to the first word of each; under 150 milliseconds on the desktop for 95% of moves (NFR-1), and the browsers recorded. Opus.

Done when: the acceptance scripts for NAV-5 pass on the test pack in the core, the desktop and the web, and you can walk Hampshire's streets.

## P5-T3 Stopping at points of interest

Requirements: NAV-6.

Needs first: P5-T1e, P5-T2h.

Work items:

* [x] P5-T3a Done 11 December 2026: the Network tab's "Stop at points of interest" (off at first) and one switch for each category (a culvert goes with tunnels), Session.stop_categories; tests/mapcore/test_network_stops.py. The setting: stopping at points of interest, on or off, and the categories that stop you, chosen in Settings: bus stops, pedestrian crossings, level crossings, stations, bridges, tunnels. Off at first. Sonnet.
* [x] P5-T3b Done 11 December 2026: network_mode.travel(stops=), Travelled.stop, Session._stop_said, network.stop templates; tests/mapcore/test_network_stops.py. Stopping: travel stops at the next stop point of a chosen category, and says it: "Bus stop, Spring Road (Stop B), 60 metres along Spring Road." A bridge: "Bridge over the River Itchen, 120 metres along Bridge Street." Up carries on from there. Sonnet.
* [x] P5-T3c Done 11 December 2026: NetworkState.stop; Space and Details say the stop point you are at, and a stop point that is a feature (a bus stop) becomes the current feature, so Ctrl+Enter bookmarks it; tests/mapcore/test_network_stops.py. A stop point as the current feature, so Space, Details and Ctrl+Enter (a bookmark) work on it. Sonnet.

Done when: NAV-6's bus stop test passes, and switching a category off means it no longer stops you.

## P5-T4 Rivers

Requirements: NAV-5 (rivers upstream and downstream, and the Thames).

Needs first: P5-T1f, P5-T2g.

Work items:

* [x] P5-T4a Done 11 December 2026: network.downstream and network.upstream in a river link's name (Session._link_name_with); tests/mapcore/test_network_rivers.py. Upstream and downstream in each river link's words: "River Kennet, downstream, ahead, 4 kilometres, to where Foudry Brook joins." Sonnet.
* [x] P5-T4b Done 11 December 2026: Session._river_joins, _the_river, network.where_joins, where_it_joins, to_mouth, confluence and mouth_of; tests/mapcore/test_network_rivers.py (the mouth is made by hand, as the test town has none). Confluences and mouths: "where Foudry Brook joins", "where it joins the River Thames", and at the sea "Mouth of the River Thames, North Sea". Sonnet.
* [x] P5-T4c Done 11 December 2026 on the Thames trial pack (mapdata/config/packs/trial-thames.yaml, a strip along the river built with England's stages, 45 minutes): tools/follow_river.py with tests/acceptance/thames.yaml passes, 27 counties each said where first reached, ending "Mouth of the River Thames, North Sea."; the river's assembly and direction needed no change; the sea was said by its identifier, put right (Session._water_name). England's run waits for its network (P5-T1m). Following the Thames from its source to the sea on the England pack: the counties it enters said in order, ending with "Mouth of the River Thames, North Sea"; where it does not, the river's assembly or direction in the build is put right. An acceptance script. Opus.

Done when: the Thames acceptance script passes on the England pack.

## P5-T5 Distance along a line

Requirements: INF-12.

Needs first: P5-T2a. Uses the measure start of P4-T9.

Work items:

* [x] P5-T5a Done 11 December 2026: mapcore/network_along.py, tests/mapcore/test_network_along.py. The method: the distance along one road, river or other line between the measure start and where you are, following links with the same name through junctions, and refusing where the way is not unambiguous (a fork with the same name both ways, or no connection). Opus.
* [x] P5-T5b Done 11 December 2026: measure.along, Shift+N on the map, in the Tools menu after the measure start (there is no Measure item in the Information panel, so the menu is its place); round a loop both ways are said. The command, its key from P5-T0e, its words ("1.4 kilometres along Spring Road", "Not on one continuous line.") and an entry in the Information panel's Measure item. Sonnet.

Done when: two bookmarks on the same road give its length along the road, and two on different roads say they are not on one line.

## P5-T6 Driving

Requirements: NAV-14, ANN-3, SON-10.

Needs first: P5-T2h for driving in network mode.

Work items:

* [x] P5-T6a Done 14 December 2026: mapcore/session.py (drive_due, the drive commands), desktop/window.py (the driving clock), tests/mapcore/test_driving.py, tests/desktop/test_driving_desktop.py. Driving in stepping mode: Ctrl+Up starts, any movement key stops; straight ahead along the heading as a great circle, or in north-fixed in the direction of the last arrow key; speed in steps per second, Ctrl+Page Up and Ctrl+Page Down; the moves timed by a sleeping thread, as a held key is, not Qt's timers (15.6 milliseconds on Windows). On the desktop only until P5-T6d. Opus.
* [x] P5-T6b Done 14 December 2026: mapcore/session.py (_drive_network_step and its helpers), tests/mapcore/test_driving_network.py. Driving in network mode: along the chosen link, through bends and name changes, carrying on along the road of the same name, and stopping at the next junction with a choice, saying it as on arrival. Opus.
* [x] P5-T6c Done 14 December 2026: mapcore/session.py (_drive_heard, _drive_ding_next, _drive_ding_finish, _drive_turn), tests/mapcore/test_driving_hearing.py, tests/desktop/test_driving_desktop.py. What you hear while driving: area changes as after a step, only the latest when they come too fast (ANN-3); a ding for each point of interest passed within the passed nearby distance, which goes into Passed over; the beacon swinging as the road bends. Opus.
* [x] P5-T6d Done 14 December 2026: web/bridge.py (drive_ms, drive_step), web/worker.js, web/js/main.js (armDrive, driveStep), the registry and the Windows browser key map, tests/web/test_driving_page.py. Driving in the web version: the moves made when the worker is free, so a slow move never piles up. Opus.
* [x] P5-T6e Done 14 December 2026: tests/mapcore/test_session.py (test_f1_lists_the_driving_keys_and_settings_has_the_speed), docs/design/explanation.md ("How driving works"). The speed setting was already in the Movement tab (P5-T6a) and the driving keys come into F1 from the registry; there is no user guide yet (P3-T15 was never done), so the driving section is in the explanation document, as network mode's is. Sonnet.
* [x] P5-T6f Done 14 December 2026: mapcore/session.py (hum, hum_pitch, Response.hum), mapcore/describe/earcons.yaml (drive_hum), desktop/audio/player.py (the mixer's loop), desktop/window.py, web/js/sounds.js (playHum, stopHum), web/js/main.js, tools/make_hum_samples.py, tools/time_drive.py, tests/mapcore/test_driving_hum.py. The driving hum (the PO, 14 December 2026): while driving, a low, quiet hum like an electric car, from straight ahead, whose pitch rises with the speed in steps per second, so the speed can be heard without asking. It starts and stops with the drive, and changes pitch at once with Ctrl+Page Up and Ctrl+Page Down. The click of each move stays. A placeholder hum made by a tool, as the beacon's samples were, with a few to choose from; its own on and off and volume in the Earcons tab, and Ctrl+M silences it. On the desktop and in the web version. Opus.

Done when: NAV-14's acceptance criteria pass, and a drive along a Hampshire road with the beacon and the hum on never falls behind.

## P5-T7 Faults from the Phase 4 web checklist

Requirements: ACC-2, ACC-7, PCK-2. Each is in the web version only.

Needs first: nothing.

Work items:

* [x] P5-T7a Step 12.4: an earcon switched off leaves its volume and file controls in the Tab order, said "unavailable", doing nothing, as on the desktop (earconsPage in web/js/main.js). Sonnet.
* [x] P5-T7b Step 11.2: "Space left in this browser:" heard in the pack manager, by linking that line and the note under the list to the list with aria-describedby. Sonnet.
* [x] P5-T7c Step 12.1: "Map not drawn." not heard in Firefox when Draw the map is switched off. Shown first with a browser test, then the cause found and fixed (most likely the focus going back to the map as the menu closes). Opus.

Done when: the three steps pass in your Phase 5 web checklist.

## P5-T8 Your agreed fixes from the Phase 4 checklists

Requirements: as each says. DP244, DP252 and DP259 need nothing done (your answers). DP257 was done in Phase 4 (P4-T17bk). DP247 is parked.

Needs first: nothing. Changes to the build are made in code here, and reach the packs at P5-T1m.

Work items:

* [x] P5-T8a "Unparished area" never said, left out of Within, and not found by search (DP243): in the core now, and out of the search index at the next build. Sonnet.
* [x] P5-T8b Malta and Guernsey said by one rule (DP249): find why they differ, then a name is said once in the place, however many areas have it, and Within keeps the kinds. Opus. Done: at St Peter Port three areas are called Guernsey, the island, the region and the country; the island and region are the same land and the country is the region's parent, so all three were said once. Malta has no region of that name and its island is not the same land as the country, so each was said with its kind. Now the place says a name once, whatever the areas: "Port Region, Malta, Maltese Islands, Europe".
* [x] P5-T8c Two features of one name in one list each say their kind, such as "St Peter Port, town" and "St Peter Port, parish of Guernsey", for any two features, not only countries and islands (DP248, following DP242). Sonnet.
* [x] P5-T8d Physical features in the place said in order of size, as in Within, so the North European Plain comes before the British Isles in Jersey; and a check whether Jersey should be inside the North European Plain at all (DP250). Sonnet. Done: said by size together, islands, island groups, mountain ranges and physical regions, in the place of the first of their layers. Not checked: whether Jersey lies in Natural Earth's North European Plain polygon, which needs the world pack's source file; it is a 1:10 million polygon, so Jersey, off the Normandy coast, may be inside only through its coarseness. Left for the PO's checklist step.
* [x] P5-T8e Enter on British Isles in Within did nothing: find and fix, so Enter on every item of Within makes it the current feature (DP251). Opus. Done: the core was right. Both shells took any item whose id starts "group:" for a group heading, and an island group's id starts so too, as "group:record:british-isles". The Channel Islands had the same fault. A heading is now known by its place at the top of the tree, in the desktop and the web version.
* [x] P5-T8f Group headings say how many are shown of how many: "Rivers, 2 of 23 shown", in every group that limits its list (DP253). Sonnet.
* [x] P5-T8g England's 11 lines along its border: each checked against OpenStreetMap, listed with how far it runs along the border, and the rule changed if some only touch it (DP254). A short report. Opus. Done: most only reached the coast, as the rule took England's whole outline, coast too, for its border. Now only the stretch shared with another area of its layer counts: 20 of the England build's 133 stay, all on the borders with Wales and Scotland. The report is docs/plan/p5-t8g-along-report.md.
* [x] P5-T8h The Layers list: Countries, then First-level to Fourth-level divisions, together in that order (DP255). Sonnet.
* [x] P5-T8i The bookmark dialogs: Copy and Move say what they did ("Copied Buttercross to Spare"); in the manager, OK is the default button, so Enter means OK, and opening a list is Alt+O or its button (DP256). Sonnet.
* [x] P5-T8j The buttons for sighted users and the menu say "Zoom in" and "Zoom out", with a tooltip giving the scale each goes to; speech keeps "Scale" (DP245). Sonnet. The buttons are for the mouse and are not in the Tab order, as the PO wants kept (checklist 14.13, P5-T13af): a keyboard user has the keys and the Map menu.

Done when: each has its test, and your Phase 5 desktop checklist has a step for each.

## P5-T9 Documents carried from Phase 4

Needs first: nothing.

Work items:

* [x] P5-T9a explanation.md rewritten as a description of how TobyMap works now, for any reader: no history, no tasks, no discussion points, nothing personal; with the two stretches of French waters, and the distortion being in the equal-area map the build uses to find a centre, not in the globe (DP258). Sonnet.
* [x] P5-T9b P4-T17ba6: the documents brought into line with Run report and the report dialog. Sonnet.
* [x] P5-T9c The Phase 4 web checklist's own mistakes put right in the Phase 5 web checklist: step 3.6 (be at 25 kilometres first), step 4.4 (Guernsey's wording), step 3.10 (why it repeats 3.9, and Firefox's two Escapes). Sonnet.

## P5-T10 The data manager's drawing tool

Requirements: DMT-5, VIS-1, NFR-1. From DP246, placed in Phase 5 by DP281.

Needs first: nothing, but most useful on the rebuilt packs.

Work items:

* [x] P5-T10a A tool for the data manager, `mapdata tune-scales <pack>`: walks every scale from 250 metres to 1,000 kilometres over chosen places (a city, countryside, a coast, a border), times each drawing, and says which layers took the time. Opus.
* [x] P5-T10b From those times, a suggested scale range for each layer, which the data manager can accept into the pack's configuration, so the next build uses it; nothing is changed without being accepted. Opus.
* [x] P5-T10d Clutter as well as speed (the PO, 14 December 2026: about 25 features of one layer in a view is the upper limit, such as 25 bins, 25 bus stops, 25 lakes or 25 minor roads). tune-scales counts each layer's features in view at each scale and place; a wider range is suggested only if the layer stays within both the time allowed and 25 features in view; a layer with more than 25 in view inside its range now, most likely an area layer such as lakes, parks or land use, as points and lines are already held near 25 by their shown from scale, is suggested a narrower range for clarity, even when it draws fast. Opus.
* [x] P5-T10c The data manager's guide: how to run it and read it, for a screen reader. Sonnet.

## P5-T11 The test release and publishing

Requirements: PCK-2, PCK-4, DMT-5. Phase 4's P4-T6h and P4-T11b, which you put after network mode.

Needs first: P5-T1m. You are asked first, as this publishes outside the laptop.

Work items:

* [ ] P5-T11a `mapdata publish`: a pack, its checksum and the catalogue put on a GitHub pre-release, with an identical copy on Hugging Face, after asking you. Opus.
* [ ] P5-T11b The base pack installed from the test release by the pack manager, on the desktop and in the web version (Phase 4's exit check). Opus.
* [x] P5-T11c At the phase's end, the question whether to publish a release (DP110), with the installer, the portable zip and release notes. Sonnet. Done 17 December 2026: version 2026.1.0 on GitHub, at the PO's request; the World and England packs in the release "packs" for the desktop (see the ledger).

## P5-T12 Checklists, continuous integration and the report

Needs first: everything else.

Work items:

* [ ] P5-T12a The Phase 5 desktop checklist: one check per step, Ctrl+G for going to a place, Reset all settings from the Map menu; walking familiar streets junction to junction, a roundabout, a staggered crossroads, a dual carriageway, a scratch journey, Alt+Comma's facing, a river to the sea, a coast to a border, round a county, the edge of the street detail, stopping at a bus stop, distance along a road, driving with the beacon on, and a step for each fix of P5-T8. Sonnet.
* [ ] P5-T12b The Phase 5 web checklist, in Firefox, with P5-T7's three steps, P5-T9c's corrections (docs/plan/p5-t9c-checklist-corrections.md), Phase 4's step 9.9, and section 13 in Chrome or Edge. Sonnet.
* [ ] P5-T12c The sighted checklist, short: the map shows the junction and the chosen link. Sonnet.
* [ ] P5-T12d Continuous integration green on all targets, and the phase report, docs/plan/phase-5-report.md. Sonnet.

---

## Automatic exit checks

* The Phase 5 acceptance scripts pass on Windows, macOS and the web:
  * the three-road junction lists three links
  * round the test pack's three counties by their tripoints
  * the Thames to the North Sea on the England pack
  * the bus stop stop
  * the heading on arrival: facing the last stretch of the road, and the orientation put back on leaving
  * the road that turns sharply keeping its name is followed by Up
  * the roundabout's exits numbered from the way you came in
  * the staggered crossroads as one junction, and the dual carriageway as one road
  * a scratch journey goes back to the same place and facing, and leaves Passed over and the history as they were
  * Alt+Comma puts back the facing
  * a road carries on from a regional pack into the world pack
  * distance along a road between two bookmarks
* A move junction to junction is ready within 150 milliseconds for 95% of moves on the desktop on the England pack (NFR-1); the browser figures are recorded.
* England's pack is identical when written twice (DMT-1).
* The base pack is installed from the test release by the pack manager, if you agree to the test release (P5-T11).

## Your acceptance checklist

* Follow the Phase 5 desktop checklist with NVDA: walk streets you know junction to junction, try a scratch journey, follow a river to the sea and a coast to a border, go round a county, and drive along a road with the beacon on.
* The Phase 5 web checklist in Firefox, and section 13 in Chrome or Edge if you choose.
* Answer DP283 to DP287, if the recommendations are not what you want.

## Closing the phase

As section 1.5 of the implementation plan: every task done or moved with your agreement, the exit checks passing, the report written, and the question of a release asked.

## Risks

* Size. England is already 1,179 MB. The network adds to it; DP285 sets the limit at which you are asked.
* OpenStreetMap's own faults: roads that should meet but do not share a point, missing names, and dual carriageways drawn oddly. Merges are listed in the quality report, and faults are put right by general rules, never one road at a time.
* Speed in the browsers. A step at 25 kilometres is still over a second in the browsers. A network move reads only the network, not the map's shapes, so it should be faster, but it is measured (P5-T2t). The general speed work stays in P7-T4a.
* NVDA and Shift. NVDA pauses speech when Shift is pressed, which might have swallowed what is said after a scratch journey. P5-T0f found that it does not: new words clear the pause.
* Turning time. A turn that takes time must never delay the next key press or the speech; P5-T2i finishes a turn at once when a key is pressed.

## Left for later

* Named long-distance routes as a network type: Phase 6 (DP278).
* Keeping to one-way rules when driving, and driving straight on through junctions where the road carries on.
* A quick way to the direction and distance of places you know, perhaps look around on one bookmark list (DP247, parked).
* P4-T10, the NVDA language harness: on hold.
* The general speed of the browsers: P7-T4a.
