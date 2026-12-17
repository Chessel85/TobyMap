# Phase 5 checklist: desktop version, England pack

Written on 15 December 2026 (P5-T12a), and brought up to date on 17 December 2026 for the Phase 5 tidy-up (P5-T13; this update is P5-T13aq). It is the Phase 5 checklist for you to work through with NVDA on Windows 11. It covers network mode, stopping at points of interest, rivers, borders, distance along a line, driving, and your agreed fixes from the Phase 4 checklists (P5-T8), in docs/plan/phase-5.md. It now also covers each change of the tidy-up, in docs/plan/phase-5-tidy-up.md. A step changed or added by the tidy-up names its work item, such as P5-T13f.

It uses the England pack for sections 1 to 15, 1,745.9 MB, built again on 16 and 17 December 2026 with the tidy-up's changes. Section 16 adds the world pack, built again on 16 December, 1,155.87 MB.

For each step, write down its number, such as 4.3, and either "works" or what you heard instead. Put your notes in a new file next to this one, docs/checklists/phase-5-desktop-results-2.md. Lines starting with ">" are fine for answers to questions. Your first results are kept in docs/checklists/phase-5-desktop-results.md.

The expected words below are what TobyMap's core said with the rebuilt packs on 17 December, at the places given. Distances depend on exactly where you stand, so if the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## What changed since your first run

* Down says every road at the junction it goes back to, the road you first came in along too (P5-T13au).
* A name after the distance moved keeps its capital letter, such as "1.3 kilometres to Stoneham, junction 5" (P5-T13as).
* At a staggered crossroads, another part of the road you came along that leaves behind you is no longer said, as "West End Road behind." at Mersham Gardens (P5-T13av).
* Up and Down now say the distance moved first, such as "89 metres to junction of Peartree Avenue and Brownlow Avenue." (P5-T13f). Space says where you are without a distance.
* Down goes back the way you came but keeps the way you face (P5-T13h).
* Borders and the coast say each side from the way you face, not "on the other side" (P5-T13o, P5-T13r).
* A river says upstream or downstream, and where it divides (P5-T13l, P5-T13n).
* Roundabout exits are numbered from your left, and a road with a traffic island is one exit (P5-T13a, P5-T13b).
* Motorway junctions are said with their number and where the exit goes (P5-T13e).
* Turning round on a motorway or dual carriageway puts you on the other carriageway, going with the traffic, and entering part way along a one-way road faces the way the traffic goes (P5-T13at).
* Bus stops say their side of the road (P5-T13k), and Up can also stop beside the road (P5-T13t).
* Driving's sound is changed: no crackle, a lower quieter hum, even clicks, and a sound on stopping (P5-T13v to P5-T13z). Points of interest are named as you drive past (P5-T13aa).

## How to start TobyMap

* Open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack`

* With only the England pack open, a place ends "England, United Kingdom, Great Britain". "British Isles" and "Europe" come from the world pack, so you will not hear them until section 16.
* "Go to 50.9133,-1.3646" below means: press Ctrl+G, type the coordinates, and press Enter.
* "Enter Spring Road from Nearby" means: press Shift+2, press Down until you hear Spring Road, press Enter, then press F2 to go back to the map.
* Page Up and Page Down change the scale; Shift+Page Up and Shift+Page Down change the step.

## Before you start

* Open Settings with Ctrl+Comma, press the Reset all settings button (it comes after Cancel), then press Reset. That gives you the Windows desktop key map, all layers on, and every Phase 5 setting as it starts. It also clears your location history and any sound file of your own, such as a hum sample you chose.
* Then set the scale to 250 metres and the step to 50 metres.

## Things I already know about

You don't need to report these.

* On West End Road, two junctions with the slip roads of the A3024 say "Primary road on the right. Primary road on the right.". These slip roads have no name or number in OpenStreetMap.
* Further along West End Road, two bus stops with no name are said "bus stop, Bus stop, on the left." I saw it while timing, and will look into it.
* Going west on the M4 from the Prince of Wales Bridge (16.7), travel still stops twice before Magor: where the M48 joins from behind, as the M48 is a motorway and not a slip road, and at a slip road that has no name or signs in the world pack.
* Round Portsmouth Harbour the border changes between Portsmouth and the English Channel every few metres, so Up stops about 30 times there. That is how the areas meet in the pack, and it is your question DP298.

## 1. Starting (PLT-4, NFR-3)

* 1.1 Start TobyMap with the command above. Time roughly how long it takes until you hear the first place. Last time it took 3 to 4 seconds.
* 1.2 Open Task Manager, find TobyMap, and tell me its memory. It should be under 2 gigabytes; last time it was 1,037 MB. When started from the terminal there are two "python" processes; the one of about 4 MB is only the starter, and you can ignore it.

## 2. Network mode on familiar streets (P5-T2c to P5-T2h, P5-T13f, P5-T13h, NAV-5)

At scale 250 metres and step 50 metres. This is Spring Road and Chessel Avenue in Bitterne, Southampton.

* 2.1 Go to 50.9133,-1.3646. You hear "Southampton, England, United Kingdom, Great Britain".
* 2.2 Press N before choosing a road. You hear the blocked sound and "Not on a line."
* 2.3 Enter Spring Road from Nearby. You hear "Spring Road. Southampton, England, United Kingdom, Great Britain".
* 2.4 Press N. You hear "Network mode. Spring Road, 21 metres ahead to Peartree Avenue, Chessel Avenue and Little Lances Hill."
* 2.5 P5-T13f. Press Up. You hear the distance moved first: "21 metres to staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill. Peartree Avenue on the left. Chessel Avenue slightly to the left. Little Lances Hill ahead. Peartree Avenue on the right." then "Residential area".
* 2.6 Press Right. You hear a short tone from the right, then, in the spatial voice from the same place, "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
* 2.7 Press Right again. You hear "Back, Spring Road, the way you came."
* 2.8 Press Left. You are back on "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
* 2.9 P5-T13f. Press Up. You hear "89 metres to junction of Peartree Avenue and Brownlow Avenue. Peartree Avenue continues ahead. Brownlow Avenue on the right."
* 2.10 Press Space. You hear the junction without a distance, "Junction of Peartree Avenue and Brownlow Avenue. Peartree Avenue continues ahead. Brownlow Avenue on the right.", then "Southampton, England, United Kingdom, Great Britain".
* 2.11 Press F4 for Details. It says "Junction of Peartree Avenue and Brownlow Avenue", then each road: "Peartree Avenue, tertiary road, 89 metres, behind, the way you came.", "Peartree Avenue, tertiary road, 94 metres, ahead, to Angel Crescent." and "Brownlow Avenue, residential street, 170 metres, on the right, to Redlands Drive." Press F2 to go back to the map.
* 2.12 P5-T13h, P5-T13au. Press Down. You go back to the staggered crossroads but still face the way you faced, north-east, as stepping backwards does. You hear every road there, Spring Road too: "89 metres to staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill. Chessel Avenue on the left. Little Lances Hill on the left. Peartree Avenue ahead. Spring Road on the right. Peartree Avenue behind." then "Residential area".
* 2.13 P5-T13au. Press Space. You hear the same roads, Spring Road among them, without the distance, then the place.
* 2.14 Press Up. You go forward again to "89 metres to junction of Peartree Avenue and Brownlow Avenue."
* 2.15 Press N. You hear "Left network mode. North-fixed."
* 2.16 Walk somewhere in or near Southampton that you know, in network mode. Tell me anything wrong, missing, or said oddly.

## 3. A scratch journey (P5-T2k, P5-T0f)

* 3.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, then Up. You are at the staggered crossroads, as in 2.5.
* 3.2 Hold Shift and press Up once. You hear "85 metres to junction of Grantham Road and Little Lances Hill. Little Lances Hill continues ahead. Grantham Road on the right."
* 3.3 Still holding Shift, press Up again. You hear "85 metres to junction of Little Lances Hill and Chessel Crescent. Chessel Crescent on the left. Little Lances Hill slightly to the right."
* 3.4 Let go of Shift. With no sound, you are back where you started, and straight away you hear where you are, as Space says it: "Staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill." and the rest, then the area.
* 3.5 Press Shift+6 for Passed over. The two junctions of the scratch journey are not in it. Press F2, then N to leave network mode.

## 4. Roundabouts (P5-T2m, P5-T13a, P5-T13b)

* 4.1 Go to 50.9150,-1.3610, by the shops in Bitterne. Enter West End Road from Nearby and press N. You hear "Network mode. West End Road, 70 metres ahead to primary road."
* 4.2 P5-T13b. Press Up eight times, to the roundabout with Townhill Way. The eighth Up says "54 metres to roundabout, 4 exits. First exit, Mousehole Lane ahead. Second exit, Townhill Way on the right. Third exit, West End Road sharply to the right." then "Woodland". Mousehole Lane is said once, and the roundabout now has 4 exits, not 6.
* 4.3 P5-T13a. In 4.2 the exits go round from your left, the way the traffic goes in Britain. Tell me if the order sounds right to you.
* 4.4 Press Right until you hear "Second exit, right, Townhill Way, dual carriageway, 87 metres, to Bramble Mews."
* 4.5 Press Up. You go round the roundabout and out along Townhill Way in one move: "87 metres to junction of Townhill Way and Bramble Mews. Townhill Way continues ahead. Bramble Mews on the right."
* 4.6 Press N to leave network mode. Go to 50.9109,-1.3679. Enter Chine Avenue from Nearby and press N. You hear "Network mode. Chine Avenue, 3 metres ahead to Athelstan Road and Redmoor Close."
* 4.7 Press Up. You hear "3 metres to staggered crossroads of Redmoor Close, Athelstan Road and Chine Avenue. Athelstan Road on the left. Redmoor Close ahead. Athelstan Road on the right."
* 4.8 Press Right. You hear "Right, Athelstan Road, 110 metres, to Peartree Avenue."
* 4.9 P5-T13a. Press Up. You come to the mini roundabout you reported, from Athelstan Road: "110 metres to mini roundabout, 3 exits. First exit, Peartree Avenue on the left. Second exit, Peartree Avenue on the right." The first exit is now on your left. The three exits count the road you came in on, as a way to turn back.
* 4.10 Press N to leave network mode.

## 5. A dual carriageway and motorways (P5-T2g, P5-T2m, P5-T13c, P5-T13e, P5-T13at)

* 5.1 Go to 50.91601,-1.366243. Enter Bitterne Road from Nearby and press N. You hear "Network mode. Junction of Maybray King Way, Bitterne Road and Bitterne Road West. Maybray King Way ahead. Bitterne Road ahead. Bitterne Road West behind."
* 5.2 Press Right until you hear "Ahead, Maybray King Way, dual carriageway, 430 metres, to primary road." Its two carriageways are said once, as one road.
* 5.3 Press Right again. You hear "Ahead, Bitterne Road, one way, with the traffic, 110 metres, to Maybray King Way." Press N to leave network mode.
* 5.4 P5-T13c. Travel along Thomas Lewis Way in network mode, as you did before. Up no longer stops where Thomas Lewis Way is the only road ahead and behind. It still stops where a side road joins; one of them is also named Thomas Lewis Way.
* 5.5 P5-T13e. Go to 50.9495,-1.395, by the M27 near Chilworth. Enter M27 from Nearby and press N. You hear "Network mode. M27, 1.3 kilometres ahead to Slip road to A335, Southampton, Airport and Eastleigh, in Eastleigh."
* 5.6 Press Up. You hear "1.3 kilometres to Stoneham, junction 5, exit to A335, Southampton, Airport and Eastleigh. Slip road to A335, Southampton, Airport and Eastleigh ahead. M27 continues ahead." then "Eastleigh, Hampshire". Stoneham has its capital letter (P5-T13as).
* 5.7 Press Up again. You go on to the next exit: "5.9 kilometres to Hedge End, junction 7, exit to A334, Botley and Hedge End." and the rest. Travel stops only where you can leave.
* 5.8 Press Right until you hear the slip road, said by where it goes, such as "Ahead, Slip road to A334, Botley and Hedge End", with its length and where it leads. It is not said as "primary road" or "one way".
* 5.9 P5-T13at. Press N to leave network mode. Go to 50.9495,-1.395 again, enter M27 from Nearby, press N, then Right to turn round. You cross to the other carriageway, going with its traffic, and hear "M27, 1.3 kilometres along, 3.7 kilometres to Slip road to Rownhams services, in Nursling and Rownhams."
* 5.10 P5-T13at. Press Up four times. You stop only at the exits, each with its name: "3.7 kilometres to Rownhams Services, exit to Rownhams services.", then Rownhams, junction 3, Ower, junction 2, and Cadnam, junction 1, each with where its exit goes.
* 5.11 P5-T13at. Press Right until you hear "Back, M27, the way you came.", then press Up. You go back east on the other carriageway, with its traffic, and hear "4.1 kilometres to Ower, junction 2, exit to A36, A326, Salisbury, Romsey and Fawley." and the rest, not a slip road with no name. Press N to leave network mode.

## 6. The Network tab in Settings (P5-T2f, P5-T2h, P5-T2i, P5-T2j, P5-T13s, P5-T13t)

Settings is Ctrl+Comma.

* 6.1 In Settings, the Network tab has, in order: Network mode directions; Respect step distance on networks; Stop at points of interest; a group "Stop on the road at", with Stop at bus stops, pedestrian crossings, level crossings, stations, bridges, and tunnels and culverts; a list "Stop beside the road at", with one check box for each kind of point in your packs, such as Post boxes, benches and bins; and Turn time in seconds. Tell me if anything is missing or oddly named.
* 6.2 P5-T13s. With "Stop at points of interest" unchecked, Tab to "Stop at bus stops". NVDA says it is unavailable.
* 6.3 Press Space on it. Nothing changes.
* 6.4 Check "Stop at points of interest" and Tab to "Stop at bus stops" again. It is now available. Uncheck "Stop at points of interest" again and press OK.
* 6.5 Set Network mode directions to Absolute, press OK, and at the junction of 2.9 press Right. The direction is now said as a compass direction or degrees, in your Directions format, not "Right". Set it back to "Relative, in words" afterwards.
* 6.6 Set Turn time in seconds to 1, press OK, and press Right at a junction. The beacon swings round over a second, and the words are not held back. Set it back to 0.25.
* 6.7 In the Earcons tab, switch off "Link's direction" and press OK. Right at a junction no longer plays the tone, and the words are said by the screen reader instead of the spatial voice. Switch it back on.

## 7. Stopping at points of interest (P5-T3a to P5-T3c, P5-T13k, P5-T13t, P5-T13u, NAV-6)

* 7.1 In Settings, Network tab, check "Stop at points of interest" and press OK.
* 7.2 P5-T13f, P5-T13k. Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Up. You hear "1 metre to bus stop, Bitterne Shops, on the left." Entering from Nearby put you just before the stop, so the distance moved is short.
* 7.3 P5-T13u. Press Up twice more. The second says "30 metres to bridge over A3024." The 30 metres is now the distance you moved, from the junction before.
* 7.4 At the bridge, press Space. You hear "Bridge over A3024, 30 metres along West End Road." and where you are. Space says how far along the road the bridge is from the last junction.
* 7.5 Press Up until "87 metres to bus stop, Chichester Road, on the right." Press Ctrl+Enter to bookmark it. The bookmark is named after the bus stop.
* 7.6 P5-T13k. Press Up until "140 metres to bus stop, Dean Road, on the right." The next Up says "6 metres to bus stop, Dean Road, on the left.", the stop on the other side of the road.
* 7.7 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, Right, then Up twice. The second Up says "86 metres to pedestrian crossing."
* 7.8 In Settings, Network tab, uncheck "Stop at pedestrian crossings" and press OK. Do 7.7 again: the second Up now says "94 metres to junction of Peartree Avenue and Angel Crescent." Check "Stop at pedestrian crossings" again.
* 7.9 P5-T13t. In Settings, Network tab, under "Stop beside the road at", check "Post boxes, benches and bins" and press OK.
* 7.10 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Up twice. The second says "31 metres to recycling, on the left.", a recycling point within 15 metres of the road.
* 7.11 Uncheck "Post boxes, benches and bins" and "Stop at points of interest", and press OK, so the rest of the checklist moves from junction to junction.

## 8. A river to the sea (P5-T4, P5-T13l to P5-T13n, NAV-5)

The River Test, from Romsey to Southampton Water.

* 8.1 P5-T13l. Go to 50.96718,-1.49392. Enter River Test from Nearby and press N. You hear "Network mode. River Test, upstream, 330 metres ahead to where the River Test divides."
* 8.2 P5-T13n. Press Up. You hear "330 metres to where the River Test divides. Upper Carrier sharply to the left, downstream. River Test slightly to the right, upstream." This is the place you asked about: the Upper Carrier leaves the River Test here, and both flow on downstream.
* 8.3 Press N to leave. Go to 50.96718,-1.49392 again, enter River Test from Nearby, press N, then Right to turn round. You hear "River Test, downstream, 330 metres along, 910 metres to where stream joins."
* 8.4 Press Up. You hear "910 metres to confluence of River Test and stream. River Test slightly to the left. Stream on the right."
* 8.5 P5-T13l. Press Right until you hear "Back, River Test, upstream, the way you came."
* 8.6 Press Right until you hear "Slightly left, River Test, downstream, 2.1 kilometres, to where the River Test divides, in Nursling and Rownhams."
* 8.7 Press Up. You hear "2.1 kilometres to where the River Test divides. River Test continues ahead, downstream. Dede Lake slightly to the right, downstream." then "Nursling and Rownhams".
* 8.8 Keep pressing Up, about 27 more times. The river divides many times among the water meadows, and each is said. The last says "6.6 kilometres to mouth of the River Test, English Channel. River Test ends here." then "English Channel, North Atlantic Ocean". Press N to leave.
* 8.9 P5-T13m. Go to 51.03673,-1.31922, at Twyford. Enter River Itchen from Nearby and press N. You hear "Network mode. River Itchen, downstream, 5 metres ahead to where the River Itchen divides."
* 8.10 Keep pressing Up. Among the side channels near Twyford it no longer turns back upstream. After about 69 moves you hear "4.1 kilometres to mouth of the River Itchen, English Channel. River Itchen ends here." You don't need to do all the moves.
* 8.11 DP297. Go back to where you pressed L on the River Itchen, at 51.03386,-1.32031, facing about 167 degrees, as you did before, and press L. Last time every direction was about 180 degrees wrong. I could not make it go wrong, so tell me what you hear now, and the exact keys you pressed to get there if it is still wrong.

## 9. Round a county (P5-T2d, P5-T2l, P5-T13o to P5-T13q)

* 9.1 Go to 50.8460,-0.9450, near Emsworth. Press Shift+1 for Within, go to Hampshire, and press Enter. Hampshire is now the current feature.
* 9.2 Press Shift+3 for Bordering. The heading is "Bordering Hampshire, 12 items, clockwise from north".
* 9.3 P5-T13p. Go to West Sussex and press Right to open it. Its first item is "Its border, 28 kilometres east". Press Enter on it. You hear "Nearest point on the border of West Sussex." and the place, near Buriton.
* 9.4 P5-T13o. Press F2, then N. You hear "Network mode, border of West Sussex. Facing south-west. Hampshire on the right, West Sussex on the left. 19 kilometres to where English Channel begins."
* 9.5 Press Right. You face the other way: "Border of West Sussex. Facing north-east. Hampshire on the left, West Sussex on the right. 19 kilometres along, 22 kilometres to where Surrey begins."
* 9.6 Press Right again, then Up. You hear "Now English Channel on the right." and the place near Southbourne.
* 9.7 Keep pressing Up. Each change of neighbour is said by its side: "Now Hampshire on the right.", "Now English Channel on the right.", "Now Brighton and Hove on the right.", "Now East Sussex on the right.", "Now Surrey on the right." and "Now Hampshire on the right." "On the other side" is no longer said.
* 9.8 P5-T13q. In 9.7, each move along the border took up to 3 seconds before. Tell me if any move now takes noticeably long. Press N to leave network mode.

## 10. Distance along a road (P5-T5, INF-12)

* 10.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, then Right to choose Peartree Avenue.
* 10.2 Press Ctrl+Shift+M. You hear "Measuring from Spring Road."
* 10.3 Press Up three times. The third says "23 metres to junction of West End Road, Peartree Avenue and Bitterne Road. Bitterne Road on the left. West End Road ahead."
* 10.4 Press Shift+N. You hear "210 metres along Peartree Avenue from Spring Road."
* 10.5 Press Shift+M. You hear the straight distance: "200 metres north-east of Spring Road".
* 10.6 Press N to leave network mode, and Shift+N again. It still says "210 metres along Peartree Avenue from Spring Road."
* 10.7 Go to 50.9150,-1.3610, enter West End Road from Nearby, and press Shift+N. You hear "Not on one continuous line."
* 10.8 Press Ctrl+Shift+M. You hear "Measuring from West End Road.", as the measure starts again from here.
* 10.9 Press Ctrl+Shift+M again. You hear "Measuring ended."

## 11. Driving (P5-T6, P5-T13v to P5-T13aa, NAV-14)

* 11.1 P5-T13w. Go to 50.9133,-1.3646. Press Ctrl+Up. You hear "Driving north, 2 steps a second." and a click for each step, with the driving hum from straight ahead. The hum is now an octave lower and half as loud as before.
* 11.2 P5-T13v. Let it drive for a minute. There is no crackle, like a loose wire, after the clicks.
* 11.3 Press Ctrl+Page Up. You hear "3 steps a second." The steps come faster, and the hum is higher.
* 11.4 Press Ctrl+Page Down. You hear "2 steps a second." and the hum is lower again.
* 11.5 P5-T13y. While driving, press Ctrl+Up several times quickly. Nothing is said, and the clicks stay even.
* 11.6 P5-T13y. Press Ctrl+Page Up and Ctrl+Page Down quickly, several times each. The clicks stay even, each gap the speed you had set before it.
* 11.7 P5-T13z. Press Down. You hear "Stopped.", and the hum falls in pitch and fades away over about half a second, like an electric car slowing, instead of stopping at once.
* 11.8 Press Ctrl+Up again, then Ctrl+M. The hum and the clicks are silenced with every other sound. Press Ctrl+M again, then any arrow key to stop.
* 11.9 P5-T13aa. Drive north at 2 steps a second in the streets of Bitterne for a minute. As you pass a point of interest, such as a post box or a shop, you hear its ding, then its name in the spatial voice from where it is, usually beside or just behind you. Only the nearest is named, so the words never fall behind.
* 11.10 In Settings, Movement tab, uncheck "Say points of interest while driving" and press OK. Drive again: you hear the dings but no names. Check it again afterwards.
* 11.11 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Ctrl+Up. You hear "Driving ahead, 2 steps a second." It drives along West End Road, past the junctions where West End Road carries on, and stops at "Staggered crossroads of West End Road and Mersham Gardens. Mersham Gardens on the left. West End Road continues ahead.", with no distance moved first. P5-T13av: "West End Road behind." is no longer said at the end.
* 11.12 The drive has stopped. Press Up: this is an ordinary move in network mode, not driving. You hear "120 metres to staggered crossroads of West End Road, unclassified road, Chichester Road and Montgomery Road." and the roads. Press N to leave network mode.
* 11.13 In Settings, Earcons tab, switch off "Driving hum" and press OK. Drive again: the clicks play but no hum. Switch it back on.
* 11.14 P5-T13x. Three new hums are made from the low one you liked, with other intervals between its tones: hum-low-1-single-tone.wav (one tone, no interval), hum-low-2-octave.wav and hum-low-3-fifth.wav, in the sounds\samples folder. Choose each in turn as the Driving hum's own sound file in the Earcons tab, and tell me which you like. If the folder lacks them, run `.venv\Scripts\python.exe tools\make_hum_samples.py` first.

## 12. The coast (P5-T2d, P5-T13r)

* 12.1 Go to 50.8460,-0.9450, choose Hampshire as in 9.1, press Shift+3, open "Coast", and press Enter on "Coast from Portsmouth to West Sussex, English Channel". You hear "Coast." and the sea.
* 12.2 P5-T13r. Press F2, then N. You hear "Network mode, coast. Facing north-west. Portsmouth on the left, English Channel on the right. 120 metres to where Hampshire begins."
* 12.3 Press Up. You hear "120 metres to where Portsmouth and Hampshire meet on the coast. Now Hampshire on the left." It is no longer "Junction of coastline".
* 12.4 Press Up. You hear "2.7 kilometres to mouth of Brockhampton Stream, English Channel."
* 12.5 Press Up. You hear "9.1 kilometres to where Hampshire and West Sussex meet on the coast. Now West Sussex on the left."
* 12.6 Keep going along the coast for a few stops: the mouths of the River Lavant, Chichester Channel, Easton Rife, Pagham Rife, a river with no name, the River Arun and Ferring Rife. The distances are along the coast, round every creek of Chichester Harbour, so the River Lavant is 44 kilometres on. Tell me if it ever runs a long way without stopping, or stops where nothing changes. Press N to leave network mode.

## 13. Going back in the location history (P5-T2b, P5-T13i, P5-T13j)

* 13.1 Press Shift+O until you hear "Free facing, 0 degrees."
* 13.2 Go to 50.9133,-1.3646, enter Spring Road from Nearby, and press N. You hear "Network mode. Spring Road, 21 metres ahead to Peartree Avenue, Chessel Avenue and Little Lances Hill."
* 13.3 Press Right to turn round. You hear "Spring Road, 21 metres along, 200 metres to Freemantle Common Road."
* 13.4 Press Up. You hear "200 metres to junction of Spring Road and Freemantle Common Road. Spring Road continues ahead. Freemantle Common Road on the right."
* 13.5 Press Right. You hear "Right, Freemantle Common Road, 58 metres, to Poplar Road."
* 13.6 Press H. You hear "Facing 224 degrees. Free facing. Network mode." and the scale and step.
* 13.7 Go to 51.06,-1.31, in Winchester. You hear "Left network mode." and the place. Press Shift+Right twice to face another way.
* 13.8 P5-T13i. Press Alt+Comma. You are back at the junction, in network mode: "Network mode. Junction of Spring Road and Freemantle Common Road. Spring Road continues ahead. Freemantle Common Road on the right." and the place.
* 13.9 P5-T13j. Press H. You hear "Facing 224 degrees. Free facing. Network mode.", the way you faced when you left, not the way you arrived.
* 13.10 Press Alt+Period. You hear "Left network mode." and Winchester, and you face the way you turned there.
* 13.11 Press Alt+Comma again, then Up. You go along Freemantle Common Road, as it was still chosen: "58 metres to junction of Freemantle Common Road and Poplar Road. Poplar Road on the left. Freemantle Common Road continues ahead."
* 13.12 Press N to leave network mode, then Shift+O until you hear "North-fixed."

## 14. Your fixes from the Phase 4 checklists (P5-T8, P5-T13ab to P5-T13af)

* 14.1 P5-T8a. Go to 51.07063,-1.30139, on Winnall Moors in Winchester. You hear "Winnall Moors, Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain", with no "Unparished area".
* 14.2 Press Shift+1. Within does not list "Unparished area".
* 14.3 Press Ctrl+F and type unparished. No "Unparished area" is found. Cancel.
* 14.4 P5-T13ab. Press Shift+2. Nearby does not list "Unparished area".
* 14.5 P5-T13ab. Press Shift+1, go to Hampshire, and press Enter. Press Shift+4 for Contained by. There is no "Fourth-level divisions" group and no "Unparished area".
* 14.6 P5-T8f. Still in Contained by, a group that does not show all its items says so in its heading, such as "Streets and minor roads, 16 of 21 shown".
* 14.7 P5-T13ac. Go to 51.83,-2.65, near Monmouth, and set the scale to 25 kilometres. Make England the current feature from Within. Press Shift+5 for Overlapping. "Lines along its border 2" lists "River Monnow, river, 6.4 kilometres west, along its border" and "River Wye, 410 metres south, along its border": the two rivers that form England's border with Wales in view.
* 14.8 Set the scale to 100 kilometres and look at Overlapping again. "Lines along its border" now lists 13, each said where its stretch on the border is, such as "River Severn, 100 kilometres north, along its border", its stretch by the River Vyrnwy. Each of them forms part of England's border with Wales. None is listed only because it reaches the sea, as some were under the Phase 4 rule: that is what "None of them only reaches the coast" meant before.
* 14.9 Possible fault: in 14.8, the Afon Tanat, the River Morda and the Llangollen Canal are listed at 110 to 120 kilometres north. With my window that may be beyond the edge of the map. Tell me how big your window is, and whether they seem out of view.
* 14.10 P5-T8h. Press Ctrl+Shift+L for Layers. The Boundaries group lists Countries, First-level divisions, Second-level divisions, Third-level divisions and Fourth-level divisions together, in that order, then Islands and National parks and National Landscapes. Close it.
* 14.11 P5-T13ad. Open the Bookmark manager with Ctrl+Shift+B, with at least two bookmark lists. Choose a bookmark and Copy to list. You hear "Copied" with the bookmark and the list, such as "Copied Bus stop, Chichester Road to Spare", and nothing after it: the bookmark is not read again.
* 14.12 P5-T13ad. Move a bookmark to another list. You hear "Moved" with the bookmark and the list, then the next bookmark in the list, once.
* 14.13 P5-T13ae. In the Bookmark manager, Tab to each button. NVDA says each one's Alt key, such as "Open list button, Alt+O".
* 14.14 In the Bookmark manager, press Enter. It means OK and closes the manager.
* 14.15 In the Bookmark manager, Alt+O opens the chosen list.
* 14.16 P5-T13ae. In Settings, Layers and the location history, Tab through the buttons and check boxes. Each one with an Alt key says it. Tell me any that does not.
* 14.17 P5-T13af. Press Alt+M for the Map menu. It has Zoom in and Zoom out. Choose Zoom in. Speech still says "Scale", such as "Scale 100 metres". The zoom buttons for sighted users are for the mouse and stay out of the Tab order, as you wanted.

## 15. Help and menu words (P5-T2s, P5-T6e, P5-T13ah to P5-T13aj)

* 15.1 Press F1 on the map. The list includes Network mode with N, the scratch journeys with Shift+Up and Shift+Down, Start driving with Ctrl+Up, and Drive faster and Drive slower with Ctrl+Page Up and Ctrl+Page Down.
* 15.2 P5-T13ah. In F1's list, the scale keys are named Zoom in and Zoom out, not Scale in and Scale out.
* 15.3 P5-T13ai. In F1's list and the Map menu, the theme commands are named Next colour theme and Previous colour theme.
* 15.4 P5-T13aj. The Map menu has "Map curtain", not "Draw the map". It is not ticked while the map is drawn.
* 15.5 Press Ctrl+Shift+H on the map. You hear "Map not drawn." In the Map menu, Map curtain is now ticked.
* 15.6 Press Ctrl+Shift+H again. You hear "Map drawn."

## 16. With the world pack as well

The world pack was built again on 16 December, 1,155.87 MB. These steps need it, so close TobyMap and start it again with both packs:

`.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\two-packs`

Places now end "..., Great Britain, British Isles, Europe".

* 16.1 P5-T8b. Go to 35.8989,14.5146, in Valletta. You hear "Near Valletta. Port Region, Malta, Maltese Islands, Europe", with Malta said once.
* 16.2 Press Shift+1. Within keeps the kinds: "Malta, island" and "Malta, country". Press F2.
* 16.3 Go to 49.4565,-2.5366, in St Peter Port. You hear "Near Saint Peter Port. St Peter Port, Guernsey, Channel Islands, British Isles, Europe", by the same rule as Malta.
* 16.4 P5-T8e. Go to 51.06,-1.31, press Shift+1, go to British Isles, and press Enter. You go to its centre, in the Irish Sea, and hear "British Isles." and the place. Press F2.
* 16.5 P5-T13e. Go to 51.5755,-2.6935, by the M4's Prince of Wales Bridge. Enter M4 from Nearby and press N. You hear "Network mode. M4, 2.1 kilometres ahead to Slip road to M49, The South West and Avonmouth and Prince of Wales Bridge, in Territorial waters of the United Kingdom."
* 16.6 P5-T13at. Press Right to face Wales. You cross to the westbound carriageway and hear "M4, 2.1 kilometres along, 6.2 kilometres to Slip road, in Monmouthshire."
* 16.7 P5-T13at. Press Up three times. You hear "6.2 kilometres to junction of M4 and Slip road. Slip road ahead. M4 continues ahead." and the place, then "2.5 kilometres to junction of M4 and M48. M48 behind. M4 continues ahead.", then "1.3 kilometres to Magor, junction 23A, exit to A4810, Magor and Caldicot." and the rest. Going with the traffic, travel stops at exits, not where slip roads join. The first two stops are the two in "Things I already know about".
* 16.8 P5-T13d. Keep pressing Up towards Newport, five more times, through Coldra, junction 24, Caerleon Interchange, junction 25, Grove Park, junction 25A, and Malpas Interchange, junction 26, until "2.7 kilometres to High Cross, junction 27, exit to B4591 High Cross."
* 16.9 Press Right until you hear "Ahead, Slip road to B4591 High Cross, 560 metres, to the end of the main roads."
* 16.10 P5-T13d. Press Up. You hear "560 metres to end of the main roads. High Cross Interchange is not in your packs." The world pack holds the slip roads now, but not the roads they lead to. To go on into the streets you need a regional pack of Wales: that is your question DP296.
* 16.11 The edge of the street detail (P5-T2n, P5-T13ao) is not ready to check. Leaving England on a smaller road that the world pack does not hold, you hear "End of the street detail. Only main roads beyond here." It is heard on the B4356 west of Whitton in Powys, but there Nearby offers a B4356 that N cannot enter, so I will find you an easier way in.
