# Phase 4 tidy-up checklist: desktop version, Hampshire and Western Europe packs

Written on 4 December 2026 (P4-T17au). This is the short desktop checklist for the Phase 4 tidy-up, docs/plan/phase-4-tidy-up.md. It covers the work done since your Phase 4 desktop results of 30 November 2026: the faults you found, bookmarks and measuring, islands and centres, the smaller changes, Run report, buildings, the "shown from" scale, Overlapping, Passed over by layer, and routes.

It uses two packs together, the ones rebuilt with every change on 4 December:

* the Hampshire and Isle of Wight pack, 52.97 MB, with streets, paths, buildings, parishes and where lines cross;
* the Western Europe trial pack, 57.89 MB, with countries, counties, towns, seas, rivers and main roads, from 11 degrees west to 17 degrees east and from 35 to 61 degrees north.

England and the world are not rebuilt yet. They wait for this checklist and your answer to DP240. So outside Hampshire and the Isle of Wight there are no streets, and outside Western Europe there is nothing at all.

For each step, write down its number, such as 4.3, and either "works" or what you heard instead. Put your notes in a new text file next to this one, docs/checklists/phase-4-tidy-up-desktop-results.txt. Lines starting with ">" are fine for answers to questions.

The expected words below are what TobyMap's core said with these two packs on 4 December, at the places given. Distances depend on exactly where you stand, so those are given as "such as". If the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

* Open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\hampshire-and-western-europe`

* That folder holds the two packs. They are the same files as in the hampshire-isle-of-wight and trial-western-europe folders, not copies, so they take no extra space.
* "Go to 51.06,-1.31" below means: press Ctrl+G, type the coordinates, and press Enter.
* Each section gives the scale and step it needs. Page Up and Page Down change the scale; Shift+Page Up and Shift+Page Down change the step.

## Before you start

* In the Map menu, choose Reset all settings, then Reset. You hear only the place. That gives you the Windows desktop key map, all layers on, the Political view, and Draw the map switched on.
* Reset all settings does not touch your bookmarks. Section 11 makes some; 11.12 shows how to delete them at the end if you want to.

## Things I already know about

You don't need to report these.

* Only the Hampshire pack has "Crossed by", the lines crossing a line, as you asked in your answer to DP240. The joinings, such as junctions of streets, are kept by the build for Phase 5's driving, not put in the pack. England gets the same at its rebuild, once you have tried it here.
* Within's distance to England is measured to England's new centre, from the trial pack. When the world and England packs are rebuilt, the same is true with them (DP239).
* The Run report dialog has not been tried in the browsers yet (P4-T17ba3 is parked until you have tried it here).
* The web version keeps bookmarks in the browser's own storage, which holds about 14,000 bookmarks. This checklist is for the desktop only.

## 1. Starting, and the problems log (P4-T17r, P4-T17b)

* 1.1 Start TobyMap with the command above. Roughly how long until you hear the first place? With the world and England packs it was 1.4 to 1.8 seconds after P4-T17r, from about 5 seconds before. These two packs are smaller, so it should be no slower.
* 1.2 TobyMap now keeps a problems log in its settings folder: in File Explorer, type %APPDATA%\TobyMap in the address bar and press Enter. If there is a file problems.log, something went wrong at some time, such as an error or a time the window was busy for more than 5 seconds. Tell me whether it is there. If it is, send it to me with your notes. You don't need to read it.
* 1.3 Your Somerset hang (P4-T17a): Somerset is not in these packs, so try the same with Hampshire. Press W for the World tree. Open "Europe, continent", "United Kingdom, country" and "England, constituent country of the United Kingdom", and press Enter on "Hampshire, county of England". You hear "Hampshire. Scale 50 kilometres." at once, with no "not responding".

## 2. Winchester: buildings and what Nearby lists (P4-T17aw, P4-T17bh, P4-T17az, P4-T17c)

At scale 250 metres and step 50 metres.

* 2.1 Go to 51.0614,-1.3133, by the Buttercross. You hear "Park, Unparished area, Winchester, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".
* 2.2 Press Shift+2 for Nearby: "Nearby, 8 items, by distance", nearest first: "Footpath, 14 metres north", "Winchester, 17 metres south-east", "Car park, 38 metres north-east", "Bishop Morley's College, residential building, 43 metres north", "Retail area, 49 metres north-east", "Market Lane, 51 metres north-east", "Telephone, 52 metres north-west" and "St Maurice's Covert, 52 metres north-east".
  * Bishop Morley's College is from the new Buildings layer: named buildings only, each a point, said with its kind.
  * There is one Telephone now, not two (P4-T17c): it was two points 30 centimetres apart in OpenStreetMap.
* 2.3 Buildings are shown at 500 metres and closer, as you chose in DP241. Press Ctrl+F, type winchester guildhall, and press Enter on "Winchester Guildhall, town hall, England, United Kingdom, service". You hear "Winchester Guildhall, town hall, England, United Kingdom. Scale 500 metres." Press Space: "Winchester Guildhall, town hall, here. Commercial area, Unparished area, Winchester, ..." Press Shift+2: the last item is "Abbey Passage Cottages, terrace of houses, 49 metres south", a building. Press Page Down to make it 1 kilometre, and Shift+2 again: no building is listed.
* 2.4 Nearby now lists only what is in the map window (P4-T17az), not what is in a circle round you. You will not hear anything about this unless something is missing that you expected.
* 2.5 The "shown from" scale (P4-T17bh). Go to 51.0632,-1.3080, by the River Itchen in Winchester, and set the scale to 5 kilometres. Press Shift+2. You hear "B3330, 9 metres west", "River Itchen, 25 metres east", "Park", "B3331, Friarsgate", "Swift's Lake", "Joyce Gardens", "South Downs National Park" and "Winnall Moors". Before, small service roads came first, as they were nearer. Is this the kind of list you want at 5 kilometres?
* 2.6 Go to 50.70,-1.293, Newport on the Isle of Wight, at scale 25 kilometres. You hear "Near Newport. Isle of Wight, England, United Kingdom, British Isles, Europe". Press Shift+2: "Newport, 160 metres west", "A3020, 230 metres north-east", "River Medina, 240 metres north-east", "Isle of Wight National Landscape, 1.4 kilometres south-east", "A3056, Newport Road, 2.7 kilometres south", "Unnamed lake, 2.9 kilometres north", "Wootton, 5.1 kilometres north-east" and "The Old Mill Pond, 5.2 kilometres east". Before, minor roads within 300 metres filled the list.

## 3. Twyford: Church Lane once (P4-T17c)

At scale 1 kilometre and step 250 metres.

* 3.1 Go to 51.0235,-1.3150, by Twyford church. You hear "Twyford, Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".
* 3.2 Press Shift+2: "Graveyard, 2 metres south", "Residential area, 14 metres north", "Church Lane, 15 metres north-east", "Residential area, 15 metres east", "Meadow, 30 metres north-east", "Pitch, 64 metres west", "Saint Mary's, church, 64 metres south" and "Meadow, 84 metres west". Church Lane is listed once, as you decided: its road part and its path part are one feature. On your first run it was there twice.
* 3.3 Press Ctrl+F and type church lane. Twyford's Church Lane is one result, the first: "Church Lane, Hampshire, England, United Kingdom, street, 180 metres north-east". Press Cancel.

## 4. "Near" after Go to and after a step (P4-T17m, P4-T17am, P4-T14a)

* 4.1 Set the scale to 100 kilometres and go to 51.06,-1.31. You hear "Near Winchester. Hampshire, England, United Kingdom, Great Britain, British Isles, Europe". On your first run, Go to lost the word "Near".
* 4.2 Press Page Up: "Scale 250 kilometres. England". Page Up again: "Scale 500 kilometres." Page Down twice: "Scale 250 kilometres.", then "Scale 100 kilometres. Hampshire". The word is now "Scale", not "Zoom", with the same meaning (P4-T17an).
* 4.3 At scale 10 kilometres and step 1 kilometre, go to 50.967,-1.35. You hear "Eastleigh, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe". Press Down one step at a time. On the second Down: "Itchen Valley Nature Reserve". On the third: "Near Southampton. West End". On the fifth you are inside Southampton: "Unparished area, Southampton". A step that leaves you near the same town does not say it again.

## 5. Search (P4-T17d, P4-T17e, P4-T17l, P4-T17ah, P4-T17ba4, P4-T17aj)

Go to 51.06,-1.31 at scale 25 kilometres first.

* 5.1 Press Ctrl+G. The Go to coordinates dialog opens holding the coordinates where you are, already selected, so typing replaces them (P4-T17aj). Press Cancel.
* 5.2 Press Ctrl+F and type jewry street. The first result is now "B3040, England, United Kingdom, main road, found as Jewry Street". Winchester's Jewry Street is the B3040, so it is found by its name as well as its number.
* 5.3 Type twyford instead. The first two results are "Twyford, Hampshire, England, United Kingdom, village, suburb or hamlet" and "Twyford, Hampshire, England, United Kingdom, civil parish of Winchester": the Twyford you are near comes first.
* 5.4 Type newport. The first is "Newport, Isle of Wight, England, United Kingdom, city or town", then the Isle of Wight's parish, then "Newport, Wales, United Kingdom, city or town".
* 5.5 Type edinburgh. The first is "Edinburgh, Scotland, United Kingdom, city or town". On your first run Edinburgh was not found.
* 5.6 Type winchester cathedral. The first is "Winchester Cathedral, church, England, United Kingdom, service", and Swift's Lake is not listed three times.
* 5.7 The search list now shows 25 results, up from 20. Type winchester, and press Enter on the first. Press Shift+7. The heading is "Search, 187 items, best match first". The first items are "Winchester, England, United Kingdom, here" and "Winchester, Hampshire, England, United Kingdom, you are inside". After the first 25, the last line is "Run report, 187 items" (see section 9 for Run report).
* 5.8 Press Ctrl+F, type hampshire, wait for the results, and press Cancel. Press Shift+7: the Search group is as it was, with the Winchester results (P4-T17ah).

## 6. Within and the centre of an area (P4-T17ad, P4-T17ac)

The centre of an area is now the middle of its largest part, worked out by the build, as you chose in R4. Within's distance and Enter both use it, so they agree.

* 6.1 Go to 51.0614,-1.3133 at scale 250 metres. Press Shift+1. The heading is "Within, 9 items, smallest first": "Park, centre 35 metres west", "Unparished area, centre 510 metres west", "Winchester, centre 7.5 kilometres south-east", "Hampshire, centre 1.8 kilometres north-east", "England, centre 160 kilometres north", then Great Britain, the United Kingdom, the British Isles and Europe. The Winchester here is the district of Winchester. Hampshire's centre was 5 kilometres south-east before.
* 6.2 Press Enter on Hampshire. You go to its centre, and hear "Hampshire. Winchester, South Downs National Park, Hampshire, England, ...": the centre is in the district of Winchester. Press Shift+1: "Hampshire, centre here".
* 6.3 Territorial waters before the ocean. At scale 25 kilometres, go to 48.75,-3.6, off Brittany. You hear "English Channel, North Atlantic Ocean, Territorial waters of France". Press Shift+1: "Within, 3 items, smallest first": "Territorial waters of France, centre 170 kilometres south-east", "English Channel, centre 130 kilometres north-east" and "North Atlantic Ocean, centre 270 kilometres north-east". The territorial waters now come first, as they are the smallest.
* 6.4 The explanation of how the centre is found is in docs/design/explanation.md, section "How the centre of an area is found". Does it make sense?

## 7. Islands and their names (P4-T17ab, P4-T17aa, DP242)

At scale 25 kilometres.

* 7.1 Press Ctrl+F and type isle of wight. The first result is "Isle of Wight, England, United Kingdom, island and county of England": one place, with both kinds. Type isles of scilly: "Isles of Scilly, England, United Kingdom, group of islands and county of England". Type sark: "Sark, Guernsey, island and region of Guernsey". Type jersey: "Jersey, Europe, island and country". Press Cancel.
* 7.2 Go to 50.70,-1.293, Newport. Press Shift+1. The Isle of Wight is listed once: "Isle of Wight, centre 2.8 kilometres south".
* 7.3 Go to 49.45,-2.55, St Peter Port in Guernsey. You hear "Near Saint Peter Port. St Peter Port, Guernsey, Channel Islands, British Isles, Europe". Press Shift+1: "St Peter Port, centre 870 metres north", "Guernsey, island and region of Guernsey, centre 2.2 kilometres west", "Guernsey, country, centre 2.2 kilometres west", "Channel Islands", "British Isles" and "Europe". The two Guernseys now say their kinds, so you can tell them apart.
* 7.4 Press Enter on "Guernsey, country", then F4 for Details. Details has "Official name: Bailiwick of Guernsey, OpenStreetMap", and the Wikipedia article "Bailiwick of Guernsey". The country keeps the name people use, as you decided in DP242; the official name is in Details.
* 7.5 Possible fault: in 7.3 Space says Guernsey only once, though Within lists two. Would you rather hear "Guernsey the island, Guernsey the country", as Malta is said in 7.6?
* 7.6 Go to 35.899,14.514, Valletta in Malta. You hear "Near Valletta. Port Region, Malta the country, Malta the island, Maltese Islands, Europe". Press Shift+1: "Port Region", "Malta, island", "Malta, country", "Maltese Islands" and "Europe". Press Enter on "Malta, country" and F4: "Official name: Republic of Malta, OpenStreetMap".
* 7.7 Press Ctrl+F and type malta. The first result is "Malta, Europe, country", then "Malta, island". Possible fault: the fourth is "MALTA, Malta, island", in capitals. That is how it is named in OpenStreetMap, probably a rock or islet. Tell me if it bothers you.
* 7.8 Go to 49.19,-2.11, St Helier in Jersey. You hear "St Helier, Jersey, Channel Islands, British Isles, North European Plain, Europe". Possible fault: the North European Plain is said after the British Isles. Jersey lies inside the outline of the North European Plain in the pack. Does that seem right to you?

## 8. Bordering and Overlapping (P4-T17h, P4-T17ae, P4-T17bd)

* 8.1 At scale 100 kilometres, go to 50.75,-1.9. You hear "Near Bournemouth. Bournemouth, Christchurch and Poole, England, ...". Press Shift+1, then Enter on England. Press Shift+3. The heading is "Bordering England, 3 items, clockwise from north": "Wales, 96 kilometres north-west, shared border 440 kilometres, 6 percent", "Scotland, 290 kilometres north, shared border 170 kilometres, 3 percent" and "Coast, 6,270 kilometres, 91 percent". On your first run there were about 30 stretches with Wales and as many with Scotland. The coast now has its share, as the neighbours do.
* 8.2 Press Shift+5. The heading is "Overlapping England, 4 items, by name": "Mountain ranges 2", "Islands 1", "Lines crossing its border 26" and "Lines along its border 11". The heading names the current feature.
* 8.3 Go to 51.06,-1.31 at scale 25 kilometres. Press Shift+1 and Enter on Hampshire. Press Shift+3: twelve neighbours, from "Borough of Wokingham, 39 kilometres north-east, shared border 13 kilometres, 2 percent" round to "West Berkshire", then "Coast, 230 kilometres, 38 percent". The Isle of Wight is "33 kilometres south, nearly touches, 1.3 kilometres across".
* 8.4 Press Shift+5: "Overlapping Hampshire, 97 items, by name", with "National parks and National Landscapes 5", "Lines crossing its border 19", "Lines along its border 4" and "Run report, 97 items". Only what has some part in the map window is listed; Run report holds everything.
* 8.5 For a line the group is different. Press Ctrl+F, type river itchen, and press Enter on "River Itchen, England, United Kingdom, river". Press Shift+5. The heading is "Crossings of River Itchen, 2 items, from its start", with "Passes through 6": the areas it flows through, in order from its start. Then "Crossed by 18": each place where a road or railway crosses it in the map window, nearest first, such as "A34, on a bridge over it, 2.4 kilometres north", "M3, on a bridge over it, 2.6 kilometres south" and "A272, over its tunnel, 11 kilometres east", then "Run report, 85 items", every line crossing it, wherever it is.
* 8.6 Crossed by close up. Set the scale to 2.5 kilometres and go to 51.0632,-1.3080, by the River Itchen in Winchester. Press Shift+2 for Nearby and Enter on "River Itchen, 25 metres east", so the river is the current feature. Press Shift+5. "Crossed by 11" starts "Durngate Place, on a bridge over it, 130 metres north", "B3330, on a bridge over it, 250 metres south" and "College Walk, on a bridge over it, 730 metres south". Press Enter on the B3330: you go to City Bridge. Is the wording clear? Other kinds are said as "in a tunnel under it", "over its culvert", "ford" and "level crossing", and "crosses it" where OpenStreetMap gives no kind.

## 9. Contained by and Run report (P4-T17ba, P4-T17bb, P4-T17g)

The group Contains is now called Contained by. Any list of more than 25 shows its first 25, then a line "Run report", which opens a report of every item. The layers of government are now named by level: First-level divisions (regions), Second-level divisions (counties), Third-level divisions (districts) and Fourth-level divisions (parishes).

* 9.1 Go to 51.06,-1.31 at scale 25 kilometres. Press Shift+1 and Enter on Hampshire. Press Shift+4. The heading is "Contained by Hampshire, 12 items, by name", with headings such as "Rivers 164", "Cities and towns 22", "Third-level divisions 9", "Fourth-level divisions 274", "Land use 18,923" and "Villages, suburbs and hamlets 1,068". How long did it take, the first time and the second?
* 9.2 Open "Villages, suburbs and hamlets 1,068". It lists 25 villages in the map window, such as "Abbotts Ann, 22 kilometres north-west" and "Kings Worthy, 2.4 kilometres north", then "Run report, 1,068 items".
* 9.3 Press Enter on Run report. A report dialog opens, "Villages, suburbs and hamlets in Hampshire, 1,068 items". You hear the position, "1 of 1,068". Its list has every village, each with its distance and direction to its centre. Its controls are Order, Filter by name, Items, Go to and Close.
* 9.4 Press Down and Page Down a few times: each answers at once, with the position.
* 9.5 Change the Order to each choice in turn: "Nearest first", "By direction, clockwise from ahead" and "By name". Each answers in under a second. If you choose By name in the first second or so, you may hear "Reading the names. The list changes when they are read."
* 9.6 In Filter by name type "worthy". The count shown falls at once, to "4 of 1,068 items shown": "Kings Worthy, 2.4 kilometres north", "Headbourne Worthy", "Abbots Worthy" and "Martyr Worthy". Press Go to on one: you go there, as Enter in the panel does. Is the dialog clear to use?
* 9.7 Speed, as in DP228. Press Ctrl+F, type new forest national park, and press Enter on the national park. At scale 25 kilometres, press Shift+4: "Contained by New Forest National Park, 10 items, by name", with "Villages, suburbs and hamlets 154" and "Fourth-level divisions 13". On your first run Contains on the New Forest took about 8 seconds the first time. How long now, the first time and the second?
* 9.8 The same for the South Downs: type south downs national park, Enter on the national park, Shift+4: "Contained by South Downs National Park, 9 items", with "Villages, suburbs and hamlets 135". It took 13 to 16 seconds before. How long now?
* 9.9 Exmoor is not in these packs. The South Downs and the New Forest show the same fault fixed (P4-T17g): the national park comes from one pack and the villages from the other, and the villages are now listed.
* 9.10 Search for channel islands and press Enter on "Channel Islands, group of islands". Press Shift+4: "Contained by Channel Islands, 7 items", with "Seas, bays and straits 100" and "Second-level divisions 24". I checked each one in P4-T17f: the 100 seas are bays on the islands' coasts, such as Dixcart Bay and Port Gorey on Sark, and the 24 are the parishes of Guernsey and Jersey, with Sark and Alderney. Is that what you expect, now that you know what they are? The Gulf of Saint-Malo is no longer in the Run report: the report judged the features beyond the first 25 by a quick test of their boxes, and the gulf, stored as one point among the islands, passed it. The report now asks the pack, as the list does (fixed 4 December, after your first notes).

## 10. Passed over by layer (P4-T17bf)

* 10.1 Go to 51.063,-1.316, in Winchester. Set the scale to 2.5 kilometres and the step to 250 metres. Press Shift+6, then F2 to go back to the map.
* 10.2 Hold Left for about 12 seconds, then let go. That is about 30 kilometres; you end near Salisbury. Press Space: "Near Salisbury. Wiltshire, England, ...".
* 10.3 Press Shift+6. The heading is "Passed over, 170 items, by distance", or near that. Under it is a heading for each layer, in the layer order, such as "Rivers 1" with "River Test, crossed, 16 kilometres east", "Main railway lines 1" with "South West Main Line, crossed, 30 kilometres east", "Fourth-level divisions 10", "Main roads 5" and "Land use 116". Land use has its first 25, then "Run report, 116 items". Did the list come within about a second of letting go?
* 10.4 Do it again, and as soon as you let go of Left, press Right twice. Each Right is said at once, without waiting for the search.
* 10.5 Press Shift+6 and close the Passed over group, so it is collapsed. In Settings (Ctrl+Comma), on the Earcons tab, switch off "Something added" and press OK. Hold Left again for 12 seconds. The steps do not slow down. Then press Shift+6 and open the group: its list is made then, in under a second. Switch "Something added" on again afterwards, if you want it.

## 11. Bookmarks (P4-T17t to P4-T17w, P4-T17y, P4-T17z, P4-T17bg, P4-T17ba5, P4-T17n)

At scale 250 metres and step 50 metres.

* 11.1 Go to 51.0614,-1.3133. Press Ctrl+Enter, name it Buttercross, press New list, type Walks, press OK, and OK again: "Bookmarked Buttercross in Walks." Go to 51.0235,-1.3150 and press Ctrl+Enter, keeping the name Twyford, in Walks. Press Ctrl+Enter again and OK: "Bookmarked Twyford_1 in Walks."
* 11.2 Press Shift+8 for Bookmarks, and go to the bookmark Twyford, which is "here". The word "here" is said in the plain voice from the centre, not the voice from behind (P4-T17y). This is only heard with the spatial voice on.
* 11.3 Press Enter on an item inside Walks. The focus goes to the heading "Walks", not the group's heading "Bookmarks" (P4-T17u).
* 11.4 Move the focus to Twyford_1, without pressing Enter, and press Delete. You are asked to delete Twyford_1, the bookmark the focus is on (P4-T17t). Delete it. Then on Twyford press Ctrl+X: you hear only "Cut." Paste it back into Walks with Ctrl+V on the heading Walks.
* 11.5 The beacon from a bookmark (P4-T17z). Press Enter on Buttercross, press F2, and press Shift+B: "Beacon now comes from the bookmark Buttercross." On the Buttercross the beacon plays from straight ahead at its usual pitch. Walk away a few steps: you hear it from the Buttercross's direction. Go to 50.70,-1.293, Newport: you still hear it, far off. Press B to switch it off.
* 11.6 The Bookmark manager (P4-T17w). Press Ctrl+Shift+B. It opens saying only "Bookmark manager", once, with the focus on the first list. There are OK and Cancel, not Close. On Walks, press Space to switch it off, then Cancel: Walks is still on. Switch it off again and press OK: Shift+8 no longer lists Walks. Switch it back on and press OK.
* 11.7 Each button has its key: Alt+O Open list, Alt+N New list, Alt+R Rename, Alt+U Move up, Alt+D Move down, Alt+T Delete list, Alt+C Scale range, Alt+S Save to a file and Alt+L Load a file. In the manager, press Alt+N, make a list called Spare, and press Alt+O on it. In the bookmark list dialog: Alt+O moves to the Other list choice, Alt+C copies, Alt+M moves and Alt+T deletes. Copy and Move say nothing; the list shows the change.
* 11.8 A bookmark moved to another list and back keeps its name (P4-T17v). Move Buttercross from Walks to Spare and back, and press OK in both dialogs. It is still Buttercross, with no "_1".
* 11.9 Routes (P4-T17bg). In the manager, each list has a check box, "Route: the order of its bookmarks matters". Tick it for Walks and press OK. Press Shift+8: the items of Walks are numbered in list order, such as "1 of 2, Buttercross, ...". Press Ctrl+S: "route order" is among the sorts. A list that is not a route starts nearest first.
* 11.10 Save Walks as GPX with Alt+S in the manager. It is saved as a GPX route, which walking apps read as a sequence. Then Alt+L, Load a file, and open that GPX file: it opens as a route list, with a new name such as Walks 2, as Walks is already used.
* 11.11 Press Alt+L and open a file that is not a bookmark file, such as a text file. You hear "This is not a bookmark file" and why, and nothing is changed (P4-T17n).
* 11.12 To tidy up, delete Walks 2 and Spare with Delete list. Delete Walks too, if you do not want to keep it.

## 12. Measuring (P4-T17x)

As you agreed in R1.

* 12.1 Go to 51.0614,-1.3133 at scale 250 metres. Press Shift+2, go to "Market Lane", and press Ctrl+Shift+M: "Measuring from Market Lane."
* 12.2 Go to another item and press Shift+M: its distance and direction from Market Lane, ending "from Market Lane".
* 12.3 Press F2. Go to 51.0235,-1.3150, Twyford, and press Shift+M on the map: such as "4.3 kilometres south of Market Lane".
* 12.4 Press Ctrl+Shift+M on the map: "Measuring from Twyford." Step Right a few times and press Shift+M: how far east of Twyford you are. Press Ctrl+Shift+M twice in the same place: "Measuring ended."

## 13. Smaller changes (P4-T17af, P4-T17ag, P4-T17ai, P4-T17ak, P4-T17p, P4-T17ax)

* 13.1 Ctrl+Down and Ctrl+Up in the Information panel go to the next and previous group's heading (P4-T17ak). From Within, Ctrl+Down says "Nearby", with its count. On the last group, Ctrl+Down says its heading again.
* 13.2 Shift+Enter on an item says only "Current layer:" and the layer. Press A for the next verbosity preset: you hear only its name, such as "Terse." Press Shift+A to go back (P4-T17af).
* 13.3 Press Ctrl+Shift+L. Graticules are just below Physical features in the Layers list (P4-T17ai). The layers of government are named First-level divisions to Fourth-level divisions, and there is a new layer, Buildings, in Places. Press Cancel.
* 13.4 Press P for the Pack manager. The packs folder is the one you started with, E:\osmdata\tobymap\output\hampshire-and-western-europe, and Tab reaches it as a read-only field (P4-T17ag). Do not press Remove or Move packs folder. Close it.
* 13.5 Press Ctrl+Comma for Settings, and go to the Earcons tab. Switch an earcon off. Its volume and file controls stay in the Tab order, and are said "unavailable" (P4-T17p). Switch it on again and press Cancel.
* 13.6 Draw the map (P4-T17ax). In the Map menu, choose Draw the map, to switch it off. The map is no longer drawn, and stepping is quicker. The map's name still says where you are. Step around Winchester at scale 2.5 kilometres: does it feel quicker? A sighted helper can check the map is plain. Switch it on again from the Map menu.

## 14. Answered in writing

Each is a section of docs/design/explanation.md, unless another file is named. Tell me if anything is unclear.

* 14.1 "How the centre of an area is found" (P4-T17ao, P4-T17ad): France's territorial waters, Gibraltar, and the centre now used.
* 14.2 "How east works along a line of latitude" (P4-T17ap): why the direction to a place due east is said as a little north of east.
* 14.3 "How the map is drawn: a jump, a step, and why the first drawing is slower" (P4-T17aq).
* 14.4 Lessons from Accessible Atlas (P4-T17ay): docs/plan/p4-t17ay-accessible-atlas-note.md.
* 14.5 The data manager's tutorial, "Build your first regional pack" (P4-T17ar): docs/data-manager/tutorial.md.

## 15. Not yet done from the Phase 4 checklist

These steps of docs/checklists/phase-4-desktop.md were not done on your first run. They work the same with these packs.

* 15.1 Section 17, Key maps and your keys, steps 17.1 to 17.10.
* 15.2 Section 18, As data manager, steps 18.2 to 18.4. In 18.3 use the Hampshire pack instead of England: `.venv\Scripts\python.exe -m mapdata report hampshire-isle-of-wight`. Its report has a new section, "Shown from scale", which lists each layer's features shown at 2.5, 25 and 250 kilometres.
* 15.3 Section 19, Speed on the difficult cases, waits for the world and England rebuilds, as the Baltic Sea and Somerset are not in these packs. Section 9 here tries the South Downs and the New Forest.

## 16. Overall

* 16.1 Over the whole checklist, did any step take longer than you expected, or did TobyMap ever seem to hang? If it did, check for problems.log, as in 1.2.
* 16.2 Tell me anything else that sounds wrong, slow or unclear.
* 16.3 Once you are happy, England and the world are rebuilt with all of this, overnight, after your answer to DP240 on lines crossing lines.

## Finishing

Send me your notes in docs/checklists/phase-4-tidy-up-desktop-results.txt. Then I fix what you found, and the web and sighted checklists follow from this one (P4-T17av).
