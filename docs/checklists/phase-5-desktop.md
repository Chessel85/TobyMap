# Phase 5 checklist: desktop version, England pack

Written on 15 December 2026 (P5-T12a). This is the Phase 5 checklist for you to work through with NVDA on Windows 11. It covers network mode, stopping at points of interest, rivers, borders, distance along a line, driving, and your agreed fixes from the Phase 4 checklists (P5-T8), in docs/plan/phase-5.md.

It uses the England pack only, 1,744.53 MB, built on 15 December 2026 with the network. The world pack is still being built, so a few steps that need it are left for later, in the last section.

For each step, write down its number, such as 4.3, and either "works" or what you heard instead. Put your notes in a new text file next to this one, docs/checklists/phase-5-desktop-results.txt. Lines starting with ">" are fine for answers to questions.

The expected words below are what TobyMap's core said with the England pack on 15 December, at the places given. Distances depend on exactly where you stand, so if the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

* Open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack`

* With only the England pack open, a place ends "England, United Kingdom, Great Britain". "British Isles" and "Europe" come from the world pack, so you will not hear them in this checklist.
* "Go to 50.9133,-1.3646" below means: press Ctrl+G, type the coordinates, and press Enter.
* "Enter Spring Road from Nearby" means: press Shift+2, press Down until you hear Spring Road, press Enter, then press F2 to go back to the map.
* Page Up and Page Down change the scale; Shift+Page Up and Shift+Page Down change the step.

## Before you start

* In the Map menu, choose Reset all settings, then Reset. That gives you the Windows desktop key map, all layers on, and every Phase 5 setting as it starts.
* Then set the scale to 250 metres and the step to 50 metres.
* The world pack is being built while you work. The laptop may be slower than usual, and NVDA may be a little late to speak. If the build gets in your way, put "no" on the first line of continue.txt to pause it, and "yes" to let it carry on.

## Things I already know about

You don't need to report these.

* The world pack with its network is not built yet. Until it is, the edge of the street detail ("End of the street detail. Only main roads beyond here.") cannot be heard. That step is in the last section.
* England's writing stage is still to be run a second time to check the pack comes out identical. The first try was spoiled by a fault in the timing tool, now fixed.
* Your fixes P5-T8b (Malta and Guernsey), P5-T8d (Jersey and the North European Plain) and P5-T8e (Enter on British Isles) are about places in the world pack, so they are in the last section too.
* The coast in network mode first ran on without stopping: from the coast near Portsmouth it said "Coast, 1,980 kilometres ahead", and Up went to Norfolk. Travel passed every place where a county's border or a river reaches the coast. That is fixed on 15 December: travel now stops there. The words at those places are still poor, see step 12.2.

## 1. Starting (PLT-4, NFR-3)

* 1.1 Start TobyMap with the command above. Time roughly how long it takes until you hear the first place. With the core alone it took about 2 seconds to open the pack.
* 1.2 Open Task Manager, find TobyMap, and tell me its memory. It should be under 2 gigabytes. When started from the terminal there are two "python" processes; the one of about 4 MB is only the starter, and you can ignore it.

## 2. Network mode on familiar streets (P5-T2c to P5-T2h, NAV-5)

At scale 250 metres and step 50 metres. This is Spring Road and Chessel Avenue in Bitterne, Southampton.

* 2.1 Go to 50.9133,-1.3646. You hear "Southampton, England, United Kingdom, Great Britain".
* 2.2 Press N before choosing a road. You hear the blocked sound and "Not on a line."
* 2.3 Enter Spring Road from Nearby. You hear "Spring Road. Southampton, England, United Kingdom, Great Britain".
* 2.4 Press N. You hear "Network mode. Spring Road, 21 metres ahead to Peartree Avenue, Chessel Avenue and Little Lances Hill."
* 2.5 Press Up. You hear "Staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill. Peartree Avenue on the left. Chessel Avenue slightly to the left. Little Lances Hill ahead. Peartree Avenue on the right." Peartree Avenue is said twice, because it runs through the crossroads, one part on each side.
* 2.6 Press Right. You hear a short tone from the right, then, in the spatial voice from the same place, "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
* 2.7 Press Right again. You hear "Back, Spring Road, the way you came."
* 2.8 Press Left. You are back on "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
* 2.9 Press Up. You hear "Junction of Peartree Avenue and Brownlow Avenue. Peartree Avenue continues ahead. Brownlow Avenue on the right."
* 2.10 Press Space. You hear the junction again, then "Southampton, England, United Kingdom, Great Britain".
* 2.11 Press F4 for Details. It says "Junction of Peartree Avenue and Brownlow Avenue", then each road: "Peartree Avenue, tertiary road, 89 metres, behind, the way you came.", "Peartree Avenue, tertiary road, 94 metres, ahead, to Angel Crescent." and "Brownlow Avenue, residential street, 170 metres, on the right, to Redlands Drive." Press F2 to go back to the map.
* 2.12 Press Down. You go back the way you came, to the staggered crossroads, now said from the way you face: "Spring Road on the left. Peartree Avenue continues ahead. Chessel Avenue on the right. Little Lances Hill on the right."
* 2.13 Press N. You hear "Left network mode. North-fixed."
* 2.14 Walk somewhere in or near Southampton that you know, in network mode. Tell me anything wrong, missing, or said oddly.

## 3. A scratch journey (P5-T2k, P5-T0f)

* 3.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, then Up. You are at the staggered crossroads, as in 2.5.
* 3.2 Hold Shift and press Up once. You hear a junction, such as "Junction of Peartree Avenue and Bitterne Way."
* 3.3 Still holding Shift, press Up again. You hear the next junction, such as "Junction of Peartree Avenue and Stoddart Avenue."
* 3.4 Let go of Shift. With no sound, you are back where you started, and straight away you hear where you are, as Space says it: "Staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill." and the area. This is also the check of what NVDA does when Shift is let go: tell me if the words are cut off or not heard.
* 3.5 Press Shift+6 for Passed over. The two junctions of the scratch journey are not in it. Press F2.

## 4. A roundabout (P5-T2m)

* 4.1 Go to 50.9150,-1.3610, by the shops in Bitterne. Enter West End Road from Nearby and press N. You hear "Network mode. West End Road, 70 metres ahead to primary road."
* 4.2 Press Up eight times, to the roundabout with Townhill Way. The eighth Up says "Roundabout, 6 exits. First exit, West End Road sharply to the right. Second exit, Mousehole Lane slightly to the left. Third exit, Mousehole Lane on the left. Fourth exit, Townhill Way slightly to the right. Fifth exit, West End Road on the right."
* 4.3 Possible fault: in Britain traffic goes clockwise round a roundabout, so the first exit should be on your left, and the other carriageway of the road you came in on should be the last exit. Here the first exit is "sharply to the right", and is the other carriageway of West End Road. I think the exits are numbered the wrong way round, or in no steady order. Tell me what you would expect to hear here.
* 4.4 Press Right a few times. Each exit is said with its number, such as "Fourth exit, slightly right, Townhill Way, dual carriageway, 87 metres, to Bramble Mews."
* 4.5 Choose Townhill Way, the fourth exit, and press Up. You go round the roundabout and out along Townhill Way in one move.
* 4.6 Possible fault: on the way up, two junctions are with "primary road", with no name. These are the slip roads of the A3024, which have no name or number in OpenStreetMap. Tell me if "primary road" is fine there.
* 4.7 Possible fault: at the third Up, you hear "Staggered crossroads of West End Road and Mersham Gardens. Mersham Gardens on the left. West End Road continues ahead. West End Road behind." "West End Road behind" is the way you came, which is usually not said. Tell me if it confuses you.

## 5. A dual carriageway (P5-T2g, P5-T2m)

* 5.1 Go to 50.91601,-1.366243. Enter Bitterne Road from Nearby and press N. You hear "Network mode. Junction of Maybray King Way, Bitterne Road and Bitterne Road West."
* 5.2 Press Right until you hear "Ahead, Maybray King Way, dual carriageway, 430 metres, to primary road." Its two carriageways are said once, as one road.
* 5.3 Press Right again. You hear "Ahead, Bitterne Road, one way, with the traffic, 110 metres, to Maybray King Way."

## 6. The Network tab in Settings (P5-T2f, P5-T2h, P5-T2i, P5-T2j)

Settings is Ctrl+Comma.

* 6.1 In Settings, the Network tab has: Network mode directions, Respect step distance on networks, Stop at points of interest with one check box for each kind, and Turn time in seconds. Tell me if anything is missing or oddly named.
* 6.2 Set Network mode directions to Absolute, press OK, and at the junction of 2.9 press Right. The direction is now said as a compass direction or degrees, in your Directions format, not "Right". Set it back to "Relative, in words" afterwards.
* 6.3 Set Turn time in seconds to 1, press OK, and press Right at a junction. The beacon swings round over a second, and the words are not held back. Set it back to 0.25.
* 6.4 In the Earcons tab, switch off "Link's direction" and press OK. Right at a junction no longer plays the tone, and the words are said by the screen reader instead of the spatial voice. Switch it back on.

## 7. Stopping at points of interest (P5-T3a to P5-T3c, NAV-6)

* 7.1 In Settings, Network tab, check "Stop at points of interest" and press OK.
* 7.2 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Up. You hear "Bus stop, Bitterne Shops, 77 metres along West End Road."
* 7.3 Press Up twice more. The second says "Bridge over A3024, 30 metres along West End Road."
* 7.4 At the bridge, press Space. You hear the bridge and where you are.
* 7.5 Press Up until a bus stop, such as "Bus stop, Chichester Road, 87 metres along West End Road." Press Ctrl+Enter to bookmark it. The bookmark is named after the bus stop.
* 7.6 Possible fault: further on, Up says "Bus stop, Dean Road, 140 metres along West End Road." twice in a row. There are two stops of that name, one on each side of the road, at the same place. Tell me if hearing it twice is fine.
* 7.7 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, Right, then Up twice. The second Up says "Pedestrian crossing, 86 metres along Peartree Avenue."
* 7.8 In Settings, Network tab, uncheck "Stop at pedestrian crossings" and press OK. Do 7.7 again: Up no longer stops at the crossing.
* 7.9 Uncheck "Stop at points of interest" and press OK, so the rest of the checklist moves from junction to junction.

## 8. A river to the sea (P5-T4, NAV-5)

The River Test, from Romsey to Southampton Water.

* 8.1 Go to 50.96718,-1.49392. Enter River Test from Nearby and press N. You hear "Network mode. River Test, 330 metres ahead to Upper Carrier."
* 8.2 Press Right to turn round. You hear "River Test, 330 metres along, 910 metres to where stream joins."
* 8.3 Press Up. You hear "Confluence of River Test and stream. River Test slightly to the left. Stream on the right."
* 8.4 Press Right until a link of the River Test is said. Its words say "downstream" or "upstream".
* 8.5 Keep pressing Up, about 28 more times. The last says "Mouth of the River Test, English Channel. River Test ends here." The sea is the English Channel, as the pack holds Southampton Water as part of it.
* 8.6 Possible fault: on entering part way along a river, as in 8.1, the words do not say whether you face upstream or downstream. You find out only at the next confluence. Tell me if you want it said on entering.
* 8.7 Possible fault: the River Itchen. Go to 51.03673,-1.31922, at Twyford. Enter River Itchen from Nearby, press N, and press Up many times. Among the side channels near Twyford it turns back upstream, and after about 120 moves you hear "Dead end. River Itchen ends here." at Tichborne, its source. You don't need to do all the moves. I will look into it.

## 9. Round a county (P5-T2d, P5-T2l)

* 9.1 Go to 50.8460,-0.9450, near Emsworth. Press Shift+1 for Within, go to Hampshire, and press Enter. Hampshire is now the current feature.
* 9.2 Press Shift+3 for Bordering. The heading is "Bordering Hampshire, 12 items, clockwise from north".
* 9.3 Go to West Sussex and press Right to open it. Its first item is "Its border", with a distance and direction. Press Enter on it. You hear "Border of West Sussex." and the place, near Buriton.
* 9.4 Press F2, then N. You hear "Network mode, border of West Sussex. Hampshire on the other side, 19 kilometres to where English Channel begins."
* 9.5 Press Right. You face the other way: "Border of West Sussex. Hampshire on the other side, 19 kilometres along, 22 kilometres to where Surrey begins."
* 9.6 Press Right again, then Up. You hear "Now English Channel on the other side." and the place near Southbourne.
* 9.7 Keep pressing Up. Each change of neighbour is said: "Now Hampshire on the other side.", "Now English Channel on the other side.", "Now Brighton and Hove on the other side.", "Now East Sussex on the other side." and "Now Surrey on the other side."

## 10. Distance along a road (P5-T5, INF-12)

* 10.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, then Right to choose Peartree Avenue.
* 10.2 Press Ctrl+Shift+M. You hear "Measuring from Spring Road."
* 10.3 Press Up three times, to the junction of West End Road, Peartree Avenue and Bitterne Road.
* 10.4 Press Shift+N. You hear "210 metres along Peartree Avenue from Spring Road."
* 10.5 Press Shift+M. You hear the straight distance: "200 metres north-east of Spring Road".
* 10.6 Press N to leave network mode, and Shift+N again. It still says "210 metres along Peartree Avenue from Spring Road."
* 10.7 Go to 50.9150,-1.3610, enter West End Road from Nearby, and press Shift+N. You hear "Not on one continuous line."
* 10.8 Press Ctrl+Shift+M twice to end measuring.

## 11. Driving (P5-T6, NAV-14)

* 11.1 Go to 50.9133,-1.3646. Press Ctrl+Up. You hear "Driving north, 2 steps a second." and a click for each step, with the driving hum, a low, quiet hum from straight ahead.
* 11.2 Press Ctrl+Page Up. You hear "3 steps a second." The steps come faster, and the hum is higher.
* 11.3 Press Ctrl+Page Down. You hear "2 steps a second." and the hum is lower again.
* 11.4 Press Down. You hear "Stopped." and the hum stops.
* 11.5 Press Ctrl+Up again, then Ctrl+M. The hum and the clicks are silenced with every other sound. Press Ctrl+M again, then any arrow key to stop.
* 11.6 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Ctrl+Up. You hear "Driving ahead, 2 steps a second." It drives along West End Road, past the junctions where West End Road carries on, and stops at "Staggered crossroads of West End Road and Mersham Gardens.", saying it as Up does.
* 11.7 Press Up. You carry on along West End Road to the next junction.
* 11.8 In Settings, Earcons tab, switch off "Driving hum" and press OK. Drive again: the clicks play but no hum. Switch it back on.
* 11.9 Tell me what you think of the hum. Three to choose from are made by tools\make_hum_samples.py into the sounds\samples folder, chosen as the Driving hum's own sound file in the Earcons tab.

## 12. The coast (P5-T2d)

* 12.1 Go to 50.8460,-0.9450, choose Hampshire as in 9.1, press Shift+3, open "Coast", and press Enter on "Coast from Portsmouth to West Sussex, English Channel". You hear "Coast." and the sea. Press F2, then N. You hear "Network mode. Coast, 120 metres ahead to coastline."
* 12.2 Possible fault: press Up. You stop where a border reaches the coast, and hear "Junction of coastline. Coastline slightly to the right." The words do not say which border it is. Press Right to choose the coast on, and Up again. Tell me what you would like to hear at such a place, such as "Where Portsmouth's border reaches the coast".
* 12.3 Keep going along the coast a few stops. Tell me if it ever runs a long way without stopping, or stops where nothing changes.

## 13. Alt+Comma keeps the way you faced (P5-T2b)

* 13.1 Press Shift+O until you hear "Free facing, 0 degrees."
* 13.2 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, then Up twice, to the junction of Spring Road and Freemantle Common Road.
* 13.3 Press Right. You hear "Right, Freemantle Common Road, 58 metres, to Poplar Road."
* 13.4 Press H. You hear "Facing 224 degrees. Free facing. Network mode." and the scale and step.
* 13.5 Go to 51.06,-1.31, in Winchester. You hear "Left network mode." and the place. Press Shift+Right twice to face another way.
* 13.6 Press Alt+Comma. You are back at the junction. Press H: "Facing 224 degrees. Free facing." again.
* 13.7 Press Alt+Period. You are back in Winchester, facing the way you turned there.
* 13.8 Press Shift+O until you hear "North-fixed."

## 14. Your fixes from the Phase 4 checklists (P5-T8)

* 14.1 P5-T8a. Go to 51.07063,-1.30139, on Winnall Moors in Winchester. You hear "Winnall Moors, Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain", with no "Unparished area".
* 14.2 Press Shift+1. Within does not list "Unparished area".
* 14.3 Press Ctrl+F and type unparished. No "Unparished area" is found. Cancel.
* 14.4 Possible fault: press Shift+2. Nearby may still list "Unparished area, here". And with Hampshire as the current feature, Contained by lists "Fourth-level divisions 1", whose one item is "Unparished area, you are inside". Tell me if you want it left out of those too.
* 14.5 P5-T8f. Press Shift+1, go to Hampshire, and press Enter. Press Shift+4 for Contained by. A group that does not show all its items says so in its heading, such as "Streets and minor roads, 16 of 21 shown".
* 14.6 P5-T8g. Go to 51.83,-2.65, near Monmouth, at scale 100 kilometres. Make England the current feature from Within. Press Shift+5 for Overlapping. "Lines along its border 7" lists the rivers in view, such as "River Wye, 260 metres south-east, along its border" and "River Monnow, 4.8 kilometres west, along its border". Its run report lists 20 lines in all. None of them only reaches the coast.
* 14.7 P5-T8h. Press Ctrl+Shift+L for Layers. The Boundaries group lists Countries, First-level divisions, Second-level divisions, Third-level divisions and Fourth-level divisions together, in that order, then Islands and National parks and National Landscapes. Close it.
* 14.8 P5-T8i. Open the Bookmark manager with Ctrl+Shift+B, with at least two bookmark lists. Choose a bookmark and Copy to list. You hear "Copied" with the bookmark and the list, such as "Copied Bus stop, Chichester Road to Spare".
* 14.9 Move a bookmark to another list. You hear "Moved" with the bookmark and the list.
* 14.10 In the Bookmark manager, press Enter. It means OK and closes the manager.
* 14.11 In the Bookmark manager, Alt+O opens the chosen list.
* 14.12 P5-T8c. Go to 50.70480,-1.29116, in Newport on the Isle of Wight. Press Shift+2. Possible fault: Nearby starts with "Isle of Wight, island and county" twice. Two features of one name are meant to say their own kinds, such as "Isle of Wight, island" and "Isle of Wight, county". Tell me what you hear.
* 14.13 P5-T8j. Press Tab from the map until you reach the zoom buttons for sighted users. NVDA says "Zoom in" and "Zoom out", and their tooltips give the scale each goes to. Speech after pressing one still says "Scale".

## 15. Help (P5-T2s, P5-T6e)

* 15.1 Press F1 on the map. The list includes Network mode with N, the scratch journeys with Shift+Up and Shift+Down, Start driving with Ctrl+Up, and Drive faster and Drive slower with Ctrl+Page Up and Ctrl+Page Down.

## 16. Left for when the world pack is built

I will tell you when the world pack is ready. These steps need it, so start TobyMap then with both packs:

`.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\two-packs`

* 16.1 The edge of the street detail (P5-T2n). Leaving England along a main road in network mode, you hear "End of the street detail. Only main roads beyond here." and can carry on along the main road in the world pack. I will give you a place to try.
* 16.2 P5-T8b: Malta and Guernsey said by one rule, such as "Port Region, Malta, Maltese Islands, Europe".
* 16.3 P5-T8d: physical features said in order of size in Jersey, and whether Jersey should be inside the North European Plain.
* 16.4 P5-T8e: Enter on British Isles in Within makes it the current feature.
