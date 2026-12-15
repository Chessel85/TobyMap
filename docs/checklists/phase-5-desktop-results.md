# Phase 5 checklist: desktop version, England pack
## How to start TobyMap
.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack
* In the Map menu, choose Reset all settings, then Reset. That gives you the Windows desktop key map, all layers on, and every Phase 5 setting as it starts.
* Then set the scale to 250 metres and the step to 50 metres.

## Things I already know about

You don't need to report these.

* The world pack with its network is not built yet. Until it is, the edge of the street detail ("End of the street detail. Only main roads beyond here.") cannot be heard. That step is in the last section.
* England's writing stage is still to be run a second time to check the pack comes out identical. The first try was spoiled by a fault in the timing tool, now fixed.
* Your fixes P5-T8b (Malta and Guernsey), P5-T8d (Jersey and the North European Plain) and P5-T8e (Enter on British Isles) are about places in the world pack, so they are in the last section too.
* The coast in network mode looks wrong: from the coast near Portsmouth, it says "Coast, 1,980 kilometres ahead", and Up takes you to Norfolk. Step 12.1 lets you hear it, but I will look into it whatever you hear.

## 1. Starting (PLT-4, NFR-3)

* 1.1 Start TobyMap with the command above. Time roughly how long it takes until you hear the first place. With the core alone it took about 2 seconds to open the pack.
> About 3-4 seconds but since laptop was busy this seems fine 
* 1.2 Open Task Manager, find TobyMap, and tell me its memory. It should be under 2 gigabytes. When started from the terminal there are two "python" processes; the one of about 4 MB is only the starter, and you can ignore it.
> 1,037Mb 

## 2. Network mode on familiar streets (P5-T2c to P5-T2h, NAV-5)

At scale 250 metres and step 50 metres. This is Spring Road and Chessel Avenue in Bitterne, Southampton.

* 2.1 Go to 50.9133,-1.3646. You hear "Southampton, England, United Kingdom, Great Britain".
> pass 
* 2.2 Press N before choosing a road. You hear the blocked sound and "Not on a line."
> pass 
* 2.3 Enter Spring Road from Nearby. You hear "Spring Road. Southampton, England, United Kingdom, Great Britain".
> pass 
* 2.4 Press N. You hear "Network mode. Spring Road, 21 metres ahead to Peartree Avenue, Chessel Avenue and Little Lances Hill."
> pass 
* 2.5 Press Up. You hear "Staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill. Peartree Avenue on the left. Chessel Avenue slightly to the left. Little Lances Hill ahead. Peartree Avenue on the right." Peartree Avenue is said twice, because it runs through the crossroads, one part on each side.
> pass
* 2.6 Press Right. You hear a short tone from the right, then, in the spatial voice from the same place, "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
> pass 
* 2.7 Press Right again. You hear "Back, Spring Road, the way you came."
> pass 
* 2.8 Press Left. You are back on "Right, Peartree Avenue, 89 metres, to Brownlow Avenue."
> pass 
* 2.9 Press Up. You hear "Junction of Peartree Avenue and Brownlow Avenue. Peartree Avenue continues ahead. Brownlow Avenue on the right."
> pass 
* 2.10 Press Space. You hear the junction again, then "Southampton, England, United Kingdom, Great Britain".
> pass 
* 2.11 Press F4 for Details. It says "Junction of Peartree Avenue and Brownlow Avenue", then each road: "Peartree Avenue, tertiary road, 89 metres, behind, the way you came.", "Peartree Avenue, tertiary road, 94 metres, ahead, to Angel Crescent." and "Brownlow Avenue, residential street, 170 metres, on the right, to Redlands Drive." Press F2 to go back to the map.
> pass 
* 2.12 Press Down. You go back the way you came, to the staggered crossroads, now said from the way you face: "Spring Road on the left. Peartree Avenue continues ahead. Chessel Avenue on the right. Little Lances Hill on the right."
> pass 
* 2.13 Press N. You hear "Left network mode. North-fixed."
> pass 
* 2.14 Walk somewhere in or near Southampton that you know, in network mode. Tell me anything wrong, missing, or said oddly.
> I am at the mini roundabout junction of Athelstan Road and Pear Tree Avenue.  I've approach from Athelstan Road.
I'm told that the first exit is Pear Tree Avenue on the right, and the second exit is Pear Tree Avenue on the left.
In the UK we drive on the left so the first exit is to my left with the second exit being to my right.
> I travelled up Thomas Lewis Way and there were several cases where pressing up arrow stopped me with Thomas Lewis Way both ahead and behind and no other choice. Would not expect to stop at these places.
> I managed to get onto the M27  from the Stonehamway Interchange which is a large roundabout in practice. it was quite confusing though. and then when I was on the motorway, I didn't get any clear indication of when I was at a junction where I could leave.
> when moving straightahead you don't get any feedback as to how far you have travelled.  e.g. Junction of Peartree Avenue and Brownlow Avenue.  Think we need it to say "94 metres to junction ...".
> i think pressing down arrow intuitively means retracing your steps whilst maintaining the direction you were facing.  Currently we turn the user 180.  So this should be changed.

## 3. A scratch journey (P5-T2k, P5-T0f)

* 3.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, then Up. You are at the staggered crossroads, as in 2.5.
> pass 
* 3.2 Hold Shift and press Up once. You hear a junction, such as "Junction of Peartree Avenue and Bitterne Way."
> pass 
* 3.3 Still holding Shift, press Up again. You hear the next junction, such as "Junction of Peartree Avenue and Stoddart Avenue."
> pass 
* 3.4 Let go of Shift. With no sound, you are back where you started, and straight away you hear where you are, as Space says it: "Staggered crossroads of Peartree Avenue, Spring Road, Chessel Avenue and Little Lances Hill." and the area. This is also the check of what NVDA does when Shift is let go: tell me if the words are cut off or not heard.
> pass 
* 3.5 Press Shift+6 for Passed over. The two junctions of the scratch journey are not in it. Press F2.
> pass 

## 4. A roundabout (P5-T2m)

* 4.1 Go to 50.9150,-1.3610, by the shops in Bitterne. Enter West End Road from Nearby and press N. You hear "Network mode. West End Road, 70 metres ahead to primary road."
> pass 
* 4.2 Press Up eight times, to the roundabout with Townhill Way. The eighth Up says "Roundabout, 6 exits. First exit, West End Road sharply to the right. Second exit, Mousehole Lane slightly to the left. Third exit, Mousehole Lane on the left. Fourth exit, Townhill Way slightly to the right. Fifth exit, West End Road on the right."
> pass 
* 4.3 Possible fault: in Britain traffic goes clockwise round a roundabout, so the first exit should be on your left, and the other carriageway of the road you came in on should be the last exit. Here the first exit is "sharply to the right", and is the other carriageway of West End Road. I think the exits are numbered the wrong way round, or in no steady order. Tell me what you would expect to hear here.
> yes, roundabout exits should go from the user's left round in a clockwise direction.  But this should be catered for in each country depending on the side of the road they travel.
* 4.4 Press Right a few times. Each exit is said with its number, such as "Fourth exit, slightly right, Townhill Way, dual carriageway, 87 metres, to Bramble Mews."
> There are 2 Mousehole Lanes listed.  At this roundabout Mousehole lane is just one road.  I suspect it forks very slightly at the roundabout  with a pedestrian island between the entering and leaving lanes.  For this application I  would say this is over the top.  You only need one Mousehole Lane.
* 4.5 Choose Townhill Way, the fourth exit, and press Up. You go round the roundabout and out along Townhill Way in one move.
> pass 
* 4.6 Possible fault: on the way up, two junctions are with "primary road", with no name. These are the slip roads of the A3024, which have no name or number in OpenStreetMap. Tell me if "primary road" is fine there.
> could not recreate 
* 4.7 Possible fault: at the third Up, you hear "Staggered crossroads of West End Road and Mersham Gardens. Mersham Gardens on the left. West End Road continues ahead. West End Road behind." "West End Road behind" is the way you came, which is usually not said. Tell me if it confuses you.
> it doesn't confuse me but it is info that doesn't need announcing.


## 5. A dual carriageway (P5-T2g, P5-T2m)

* 5.1 Go to 50.91601,-1.366243. Enter Bitterne Road from Nearby and press N. You hear "Network mode. Junction of Maybray King Way, Bitterne Road and Bitterne Road West."
> pass 
* 5.2 Press Right until you hear "Ahead, Maybray King Way, dual carriageway, 430 metres, to primary road." Its two carriageways are said once, as one road.
> pass 
* 5.3 Press Right again. You hear "Ahead, Bitterne Road, one way, with the traffic, 110 metres, to Maybray King Way."
> pass 

## 6. The Network tab in Settings (P5-T2f, P5-T2h, P5-T2i, P5-T2j)

Settings is Ctrl+Comma.

* 6.1 In Settings, the Network tab has: Network mode directions, Respect step distance on networks, Stop at points of interest with one check box for each kind, and Turn time in seconds. Tell me if anything is missing or oddly named.
> pass 
> but what determines what goes on this list? Bins is not there for example.  What if the data manager adds a layer  such as bike park?
* 6.2 Set Network mode directions to Absolute, press OK, and at the junction of 2.9 press Right. The direction is now said as a compass direction or degrees, in your Directions format, not "Right". Set it back to "Relative, in words" afterwards.
> pass 
* 6.3 Set Turn time in seconds to 1, press OK, and press Right at a junction. The beacon swings round over a second, and the words are not held back. Set it back to 0.25.
> pass 
* 6.4 In the Earcons tab, switch off "Link's direction" and press OK. Right at a junction no longer plays the tone, and the words are said by the screen reader instead of the spatial voice. Switch it back on.
> pass 

## 7. Stopping at points of interest (P5-T3a to P5-T3c, NAV-6)

* 7.1 In Settings, Network tab, check "Stop at points of interest" and press OK.
> pass 
* 7.2 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Up. You hear "Bus stop, Bitterne Shops, 77 metres along West End Road."
> pass.  but it was confusing because I was told it was 70 metres ahead to primary road when I joined the network.  Yet I travelled to a bus stop and was told I was 77 metres along west end road. not sure what can be done to make this less confusing.  Ah, maybe my previous comment about starting the announcement after up arrow with the distance travelled.
* 7.3 Press Up twice more. The second says "Bridge over A3024, 30 metres along West End Road."
> pass. what does the 30 metres represent?
* 7.4 At the bridge, press Space. You hear the bridge and where you are.
> pass 
* 7.5 Press Up until a bus stop, such as "Bus stop, Chichester Road, 87 metres along West End Road." Press Ctrl+Enter to bookmark it. The bookmark is named after the bus stop.
> pass 
* 7.6 Possible fault: further on, Up says "Bus stop, Dean Road, 140 metres along West End Road." twice in a row. There are two stops of that name, one on each side of the road, at the same place. Tell me if hearing it twice is fine.
> hearing it twice is fine, and do you have the information to add "Bus stop on left" or "Bus stop on right"?
> Pressing alt comma jumps back and so takes me out of network mode.  Can the history store whether was in network mode or not and respect this when moving through the history?
* 7.7 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, Right, then Up twice. The second Up says "Pedestrian crossing, 86 metres along Peartree Avenue."
> pass 
* 7.8 In Settings, Network tab, uncheck "Stop at pedestrian crossings" and press OK. Do 7.7 again: Up no longer stops at the crossing.
> pass 
* 7.9 Uncheck "Stop at points of interest" and press OK, so the rest of the checklist moves from junction to junction.
> pass but it is confusing. Unticking points of interest should grey out all the sub-points of interest.  It isn't clear that bus stops, pedestrians crossings etc. are children of points of interest.

## 8. A river to the sea (P5-T4, NAV-5)

The River Test, from Romsey to Southampton Water.

* 8.1 Go to 50.96718,-1.49392. Enter River Test from Nearby and press N. You hear "Network mode. River Test, 330 metres ahead to Upper Carrier."
> pass 
* 8.2 Press Right to turn round. You hear "River Test, 330 metres along, 910 metres to where stream joins."
> pass 
* 8.3 Press Up. You hear "Confluence of River Test and stream. River Test slightly to the left. Stream on the right."
> pass 
* 8.4 Press Right until a link of the River Test is said. Its words say "downstream" or "upstream".
> pass  except when i face back the way I came, it does not say upstream or downstream.
> When at 50.96858, -1.49771  I am at the confluence of River Teste and Upper Carrier.  I am facing 169 degrees and told the Upper Carrier is downstream if I go forward.  This means the River Teste is splitting here with one part going down still as River Teste and other as Upper Carrier. Is this correct? 
* 8.5 Keep pressing Up, about 28 more times. The last says "Mouth of the River Test, English Channel. River Test ends here." The sea is the English Channel, as the pack holds Southampton Water as part of it.
> pass 
* 8.6 Possible fault: on entering part way along a river, as in 8.1, the words do not say whether you face upstream or downstream. You find out only at the next confluence. Tell me if you want it said on entering.
> yes i do want to know which way I'm facing 
* 8.7 Possible fault: the River Itchen. Go to 51.03673,-1.31922, at Twyford. Enter River Itchen from Nearby, press N, and press Up many times. Among the side channels near Twyford it turns back upstream, and after about 120 moves you hear "Dead end. River Itchen ends here." at Tichborne, its source. You don't need to do all the moves. I will look into it.
> I am at 51.03386, -1.32031  on the river itchen. I'm facing 167 degrees. I press L, and all the directions are about 180 degrees wrong.

## 9. Round a county (P5-T2d, P5-T2l)

* 9.1 Go to 50.8460,-0.9450, near Emsworth. Press Shift+1 for Within, go to Hampshire, and press Enter. Hampshire is now the current feature.
> pass 
* 9.2 Press Shift+3 for Bordering. The heading is "Bordering Hampshire, 12 items, clockwise from north".
> pass 
* 9.3 Go to West Sussex and press Right to open it. Its first item is "Its border", with a distance and direction. Press Enter on it. You hear "Border of West Sussex." and the place, near Buriton.
> Pass. Though better if it said "Nearest point  to West Sussex border".
* 9.4 Press F2, then N. You hear "Network mode, border of West Sussex. Hampshire on the other side, 19 kilometres to where English Channel begins."
> pass  but "border of West Sussex. Hampshire on the other side, " is meaningless. Want something like "Facing southwest.  Hampshire on right, West Sussex on left."
* 9.5 Press Right. You face the other way: "Border of West Sussex. Hampshire on the other side, 19 kilometres along, 22 kilometres to where Surrey begins."
> pass 
* 9.6 Press Right again, then Up. You hear "Now English Channel on the other side." and the place near Southbourne.
> pass 
* 9.7 Keep pressing Up. Each change of neighbour is said: "Now Hampshire on the other side.", "Now English Channel on the other side.", "Now Brighton and Hove on the other side.", "Now East Sussex on the other side." and "Now Surrey on the other side."
> pass, but as above, saying "other side" is not helpful.
> also took quite a long time, about 3 seconds sometimes, to move 

## 10. Distance along a road (P5-T5, INF-12)

* 10.1 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, Up, then Right to choose Peartree Avenue.
> pass 
* 10.2 Press Ctrl+Shift+M. You hear "Measuring from Spring Road."
> pass 
* 10.3 Press Up three times, to the junction of West End Road, Peartree Avenue and Bitterne Road.
> pass 
* 10.4 Press Shift+N. You hear "210 metres along Peartree Avenue from Spring Road."
> pass 
* 10.5 Press Shift+M. You hear the straight distance: "200 metres north-east of Spring Road".
> pass 
* 10.6 Press N to leave network mode, and Shift+N again. It still says "210 metres along Peartree Avenue from Spring Road."
> pass 
* 10.7 Go to 50.9150,-1.3610, enter West End Road from Nearby, and press Shift+N. You hear "Not on one continuous line."
> pass 
* 10.8 Press Ctrl+Shift+M twice to end measuring.
> pass 

## 11. Driving (P5-T6, NAV-14)

* 11.1 Go to 50.9133,-1.3646. Press Ctrl+Up. You hear "Driving north, 2 steps a second." and a click for each step, with the driving hum, a low, quiet hum from straight ahead.
> pass. the hum needs to be about an octave lower and about 50% quieter.
* 11.2 Press Ctrl+Page Up. You hear "3 steps a second." The steps come faster, and the hum is higher.
> pass. but there is crackle on the line in general.   It is like having a faulty wire that crackles when you waggle it. The crackle seems to come shortly after the move click sound.
* 11.3 Press Ctrl+Page Down. You hear "2 steps a second." and the hum is lower again.
> pass   I tried pressing control up several times quite fast and the system didn't really cope very well.  The move click became eratic where I would expect a smooth and regular clicking sound. and decelerating did not happen smoothly.
* 11.4 Press Down. You hear "Stopped." and the hum stops.
> pass. Would be nice to have a rapid deceleration sound though rather than a sudden stop.
* 11.5 Press Ctrl+Up again, then Ctrl+M. The hum and the clicks are silenced with every other sound. Press Ctrl+M again, then any arrow key to stop.
> pass 
> can the directional voice be used to indicate the relative direction of any points of interest?
* 11.6 Go to 50.9150,-1.3610. Enter West End Road from Nearby and press N. Press Ctrl+Up. You hear "Driving ahead, 2 steps a second." It drives along West End Road, past the junctions where West End Road carries on, and stops at "Staggered crossroads of West End Road and Mersham Gardens.", saying it as Up does.
> pass 
* 11.7 Press Up. You carry on along West End Road to the next junction.
> this is in normal move mode, not driving.
* 11.8 In Settings, Earcons tab, switch off "Driving hum" and press OK. Drive again: the clicks play but no hum. Switch it back on.
> pass 
* 11.9 Tell me what you think of the hum. Three to choose from are made by tools\make_hum_samples.py into the sounds\samples folder, chosen as the Driving hum's own sound file in the Earcons tab.
> the low pitched sample is best but I don't like the interval of the tones.  not sure how to improve.

## 12. The coast (P5-T2d)

* 12.1 Possible fault, see "Things I already know about". Go to 50.8460,-0.9450, choose Hampshire as in 9.1, press Shift+3, open "Coast", and press Enter on "Coast from Portsmouth to West Sussex, English Channel". Press F2, then N. You hear "Network mode. Coast, 1,980 kilometres ahead to coastline, in Wetland." Tell me what you hear when you press Up. I heard Norfolk, then Lincolnshire, then the Scottish Borders.

## 13. Alt+Comma keeps the way you faced (P5-T2b)

* 13.1 Press Shift+O until you hear "Free facing, 0 degrees."
> pass 
* 13.2 Go to 50.9133,-1.3646, enter Spring Road from Nearby, press N, then Up twice, to the junction of Spring Road and Freemantle Common Road.
> pass 
* 13.3 Press Right. You hear "Right, Freemantle Common Road, 58 metres, to Poplar Road."
> pass 
* 13.4 Press H. You hear "Facing 224 degrees. Free facing. Network mode." and the scale and step.
> pass 
* 13.5 Go to 51.06,-1.31, in Winchester. You hear "Left network mode." and the place. Press Shift+Right twice to face another way.
> pass 
* 13.6 Press Alt+Comma. You are back at the junction. Press H: "Facing 224 degrees. Free facing." again.
> fail. I am facing 141 degrees.  In earlier test I only rotated to face down Freemantle Common Road at 224 degrees.  I never committed myself to that direction by pressing up arrow.
* 13.7 Press Alt+Period. You are back in Winchester, facing the way you turned there.
> pass 
* 13.8 Press Shift+O until you hear "North-fixed."
> pass 

## 14. Your fixes from the Phase 4 checklists (P5-T8)

* 14.1 P5-T8a. Go to 51.07063,-1.30139, on Winnall Moors in Winchester. You hear "Winnall Moors, Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain", with no "Unparished area".
> pass 
* 14.2 Press Shift+1. Within does not list "Unparished area".
> pass 
* 14.3 Press Ctrl+F and type unparished. No "Unparished area" is found. Cancel.
> pass 
* 14.4 Possible fault: press Shift+2. Nearby may still list "Unparished area, here". And with Hampshire as the current feature, Contained by lists "Fourth-level divisions 1", whose one item is "Unparished area, you are inside". Tell me if you want it left out of those too.
> nearby did not list unparished but if it did, i would not want it. and contained did contain unparished which I don't want.
* 14.5 P5-T8f. Press Shift+1, go to Hampshire, and press Enter. Press Shift+4 for Contained by. A group that does not show all its items says so in its heading, such as "Streets and minor roads, 16 of 21 shown".
> pass. yes, it says 9 of 10.
* 14.6 P5-T8g. Go to 51.83,-2.65, near Monmouth, at scale 100 kilometres. Make England the current feature from Within. Press Shift+5 for Overlapping. "Lines along its border 7" lists the rivers in view, such as "River Wye, 260 metres south-east, along its border" and "River Monnow, 4.8 kilometres west, along its border". Its run report lists 20 lines in all. None of them only reaches the coast. And there are 13 entries in the full report. 
> fail. only 3 rivers form boundary for England at 100km at this location. There are 13 entries in the full report but don't understand what you mean by "None of them only reaches the coast."
* 14.7 P5-T8h. Press Ctrl+Shift+L for Layers. The Boundaries group lists Countries, First-level divisions, Second-level divisions, Third-level divisions and Fourth-level divisions together, in that order, then Islands and National parks and National Landscapes. Close it.
> pass 
* 14.8 P5-T8i. Open the Bookmark manager with Ctrl+Shift+B, with at least two bookmark lists. 
Choose a bookmark and Copy to list. You hear "Copied" with the bookmark and the list, such as "Copied Bus stop, Chichester Road to Spare".
> pass. though focus returns to the selected bookmark so it is announced again at the end which is a little confusing.
> none of the buttons have their alt+character announced although they do work.
* 14.9 Move a bookmark to another list. You hear "Moved" with the bookmark and the list.
> pass. same refocusing problem.
* 14.10 In the Bookmark manager, press Enter. It means OK and closes the manager.
> pass 
* 14.11 In the Bookmark manager, Alt+O opens the chosen list.
> pass 
* 14.12 P5-T8c. Go to 50.70480,-1.29116, in Newport on the Isle of Wight. Press Shift+2. Possible fault: Nearby starts with "Isle of Wight, island and county" twice. Two features of one name are meant to say their own kinds, such as "Isle of Wight, island" and "Isle of Wight, county". Tell me what you hear.
> The entry for Isle of Wight is "Isle of Wight national landscape 1.8km south". That doesn't mean much. where did it come from?
* 14.13 P5-T8j. Press Tab from the map until you reach the zoom buttons for sighted users. NVDA says "Zoom in" and "Zoom out", and their tooltips give the scale each goes to. Speech after pressing one still says "Scale".
> fail. but this is good. the buttons are not in the tab order.  but the map menu does say zoom in and zoom out. and the speech after does say "Scale".


## 15. Help (P5-T2s, P5-T6e)

* 15.1 Press F1 on the map. The list includes Network mode with N, the scratch journeys with Shift+Up and Shift+Down, Start driving with Ctrl+Up, and Drive faster and Drive slower with Ctrl+Page Up and Ctrl+Page Down.
> this list still says Scale In and Scale Out, not zoom in and zoom out.
> next theme should say "next colour theme".
> "Draw the map" should be "Map curtain" and it is either ticked or not. Give it keystroke control+shift+H to toggle.

## 16. With the world pack as well

The world pack was rebuilt with its network on 15 December, 1,116.7 MB. These steps need it, so close TobyMap and start it again with both packs:

.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\two-packs

Places now end "..., Great Britain, British Isles, Europe".

* 16.1 P5-T8b. Go to 35.8989,14.5146, in Valletta. You hear "Near Valletta. Port Region, Malta, Maltese Islands, Europe", with Malta said once.
> pass 
* 16.2 Press Shift+1. Within keeps the kinds: "Malta, island" and "Malta, country". Press F2.
> pass 
* 16.3 Go to 49.4565,-2.5366, in St Peter Port. You hear "Near Saint Peter Port. St Peter Port, Guernsey, Channel Islands, British Isles, Europe", by the same rule as Malta.
> pass 
* 16.4 P5-T8d. Go to 49.21,-2.13, in Jersey. You hear "Near St Helier. Saint Lawrence, Jersey, Channel Islands, British Isles, North European Plain, Europe". The physical features are said smallest first, so the British Isles before the North European Plain. Tell me if Jersey should be in the North European Plain at all: the plain's outline is a coarse one, from Natural Earth, and may take in Jersey only for that reason.
> pass 
* 16.5 P5-T8e. Go to 51.06,-1.31, press Shift+1, go to British Isles, and press Enter. You go to its centre, in the Irish Sea, and hear "British Isles." and the place. 
> pass 
It is now the current feature: Shift+4 for Contained by lists what is in it. Press F2.
> pass 
* 16.6 The world's roads in network mode. Go to 51.5755,-2.6935, on the M4's Prince of Wales Bridge. 
Press Shift+2, enter the M4 or Prince of Wales Bridge from Nearby, and press N. 
> pass. only m4 available, not prince of wales bridge.
You hear "Network mode. M4, 2.1 kilometres ahead to Prince of Wales Bridge, in Territorial waters of the United Kingdom." 
> pass 
Press Right to face Wales: "M4, 2.1 kilometres along, 6.3 kilometres to M4, in Monmouthshire." There is no edge of the street detail on the M4, as it is a main road and carries on in the world pack.
> pass 
* 16.7 Possible fault: press Up a few times towards Newport. Each Up stops at a junction such as "Junction of M4. M4 continues ahead. M4 behind." or "Junction of M4. M4 continues ahead. M4 continues ahead." In the world pack the slip roads are left out, so these places have only the M4, and its two carriageways are not said as one. I think travel should go on through them. Tell me what you think.
> i need to be able to leave the m4 and move onto other parts of the road network 
* 16.8 The edge of the street detail (P5-T2n): leaving England on a smaller road that the world pack does not hold, you hear "End of the street detail. Only main roads beyond here." Chester Road, going west from Chester into Saltney in Wales, is one such road, but its way there is a tangle of roundabouts, so I will find you an easier place.
> did not do 

