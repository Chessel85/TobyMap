# Phase 4 checklist: desktop version, world and England packs

Written on 29 November 2026, and sections 1 to 7 corrected the same evening, after the speed fix P4-T3h, from your first notes (docs/checklists/phase-4-results.txt). This is the Phase 4 checklist for you to work through with NVDA on Windows 11. It covers the Phase 4 work in docs/plan/phase-4-plan.md and docs/plan/phase-4.md: England's street detail, two packs open together, search across packs, bookmarks, measuring from a bookmark, bookmark files, territorial waters, groups of islands, the pack manager, your Phase 3 notes (P4-T14), and sets 10 and 18 of the tidy-up 2 checklist, which you did not test.

It uses both packs together:

* the world pack, 561.29 MB, built on 27 November 2026;
* the England pack, 1,073.25 MB, built on 28 November 2026.

For each step, write down its number, such as 4.3, and either "works" or what you heard instead. Put your notes in a new text file next to this one, docs/checklists/phase-4-desktop-results-2.txt, so your first notes are kept. Lines starting with ">" are fine for answers to questions.

The expected words below are what TobyMap's core said with both packs on 29 November, at the places given. Distances depend on exactly where you stand, so those are given as "such as". If the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

* Open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\two-packs`

* That folder holds the world pack and the England pack. They are the same files as in the world and england folders, not copies, so they take no extra space.
* "Go to 51.06,-1.31" below means: press Ctrl+G, type the coordinates, and press Enter. You never need to restart TobyMap, except in section 1.
* Each section gives the scale and step it needs. Page Up and Page Down change the scale; Shift+Page Up and Shift+Page Down change the step.

## Before you start

* In the Map menu, choose Reset all settings, then Reset. You hear only the place. That gives you the Windows desktop key map, all layers on and the Political view.
* Reset all settings does not touch your bookmarks. The bookmarks you make in this checklist are kept in your settings folder. Section 10 shows how to delete them at the end if you want to.

## Things I already know about

You don't need to report these.

* The pack manager cannot download a pack yet. The packs are not published until the test release (P4-T6h), which needs your yes and your Hugging Face sign-in. Section 15 tries only what works without it.
* A full second build of England, to check it comes out the same byte for byte (P4-T2e), is still to do. It takes about 4 hours and did not fit the night alongside the world pack. Only the writing stages were built twice and compared, and they were identical.
* P4-T7b, the longer memory walk, is still to do. It needs the laptop otherwise idle.
* Speed in the browser: with both packs, steps take 0.7 to 0.8 seconds. That is still well over the 150 milliseconds the speed requirement (NFR-1) asks for. This checklist is for the desktop, where steps take about 0.12 seconds.
* The NVDA language harness (P4-T10) is on hold, so this checklist has nothing on languages.
* Ceuta and Melilla fail their automatic check places, as on 21 November.
* Roads with no number and no name are still one "Unnamed road" for each country.
* The first time you see a view at 100 kilometres over England, the map can take up to about 5 seconds to draw, so you may hear "Still drawing the map" once. Seeing the same view again takes well under a second. Elsewhere, and at other scales, a first drawing takes 2 seconds or less.
* From your first notes, still to fix after this checklist:
  * Two features of the same name side by side in Nearby, such as Church Lane in Twyford (step 3.4).
  * Winchester's Jewry Street is part of the B3040, and is said and found only as "B3040".
  * Winchester's Buttercross is not in the England pack: its kind of feature is not among the points of interest kept.

## 1. Starting with two packs (P4-T3a, P4-T3f, P4-T3h)

* 1.1 Start TobyMap with the command above. Time roughly how long it takes until you hear the first place. On 29 November it was about 4 seconds; before the compact feature table it was about 40 seconds. A first start after the laptop has been switched on can be slower, as Windows reads the packs from the disk.
* 1.2 Go to 51.06,-1.31 at scale 100 kilometres. You hear "Near Winchester. Hampshire, England, United Kingdom, Great Britain, British Isles, Europe", and Space says the same. You hear one Hampshire, not two, although both packs hold it.
* 1.3 Your first run hung when TobyMap started at scale 1,000 kilometres over the Yorkshire Dales. That was the fault P4-T3h fixed: scaled out, Nearby and Passed over read every street of the England pack around you. Go to 54.2,-2.1, then press Page Up until the scale is 1,000 kilometres, and Shift+Page Up until the step is 100 kilometres. Each Page Up answers at once, and the map is drawn within about a second. Press Right: nothing new is said. Press Left: "Yorkshire Dales National Park, Pennines".
* 1.4 Close TobyMap with Alt+F4 while at 1,000 kilometres, and start it again with the command above. It starts where you left it, in about 4 seconds, and does not hang.
* 1.5 Open Task Manager, find TobyMap, and tell me its memory. It should be under 2 gigabytes (NFR-3). On 29 November it was about 1.3 GB after a walk, and 1.6 GB at most. When started from the terminal, there are two "python" processes. One is TobyMap. The other, of about 4 MB, is only the starter that the .venv folder's python uses to run the real one, and you can ignore it. If Task Manager shows them grouped as "Python (2)", the group's figure is the two together, which is TobyMap's own.

## 2. Streets in Winchester (P4-T1, P4-T2)

At scale 250 metres and step 50 metres. The England pack answers here.

Your question from the first run: how do I know a place is by the Buttercross, or by Twyford church, when TobyMap does not say so? I looked up the coordinates of those places in OpenStreetMap when writing the checklist, so they are only my way of sending you there. TobyMap itself names the Buttercross nowhere, as it is not in the England pack (see "Things I already know about"). In Twyford the church is not named either: you hear its graveyard.

* 2.1 Go to 51.0614,-1.3133, on the High Street, by the Buttercross. You hear "Park, Unparished area, Winchester, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".
* 2.2 Press Shift+2 for Nearby. The heading says "by distance". The list is nearest first, whatever the feature is, and the exact items may vary a little. You heard, in this order: "Footpath, 14 metres north", "Winchester, 17 metres south-east", "Car park, 38 metres north-east", "Retail area, 49 metres north-east", "Market Lane, 51 metres north-east", "Telephone, 52 metres north-west" and "Crossing, 52 metres north-east". Check that each distance is the same or larger than the one before it. (What you heard was right; the first version of this checklist was wrong.)
* 2.3 Press Shift+1 for Within. The heading is "Within, 9 items, smallest first": "Park, centre 32 metres west", "Unparished area, centre 510 metres west", "Winchester, centre 6.2 kilometres south-east", "Hampshire", "England", "United Kingdom", "Great Britain", "British Isles" and "Europe", each with its centre's distance and direction.
* 2.4 Press F2 to go back to the map. Press Right twice: a tick, then a tick and a line crossing, as you cross a footpath. Press Down three times: "Residential area", then "Graveyard" with a line crossing, then a tick and a line crossing. The graveyard is the cathedral's. Space then says "Unparished area, Winchester, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".
* 2.5 You passed this on the first run, and said it is still very difficult to get a feel of what is around you and where you are. If you can, say what would help most: more items in Nearby than 8, the names of the streets you are between, or something else.

## 3. A parish: Twyford (P4-T1, P4-T3b)

At scale 1 kilometre and step 250 metres.

* 3.1 Go to 51.0235,-1.3150, by Twyford church. You hear "Twyford, Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe". Twyford is a civil parish, which only the England pack has; it sits under the world pack's Winchester and Hampshire.
* 3.2 Press Shift+1. The heading is "Within, 9 items, smallest first". The first is "Twyford, centre 800 metres east", then "Winchester, centre 4.9 kilometres east" and "South Downs National Park, centre 55 kilometres east".
* 3.3 Press Shift+2. The heading is "Nearby, 8 items, by distance": "Graveyard, 2 metres south", "Berry Lane, 3 metres north", "Residential area, 14 metres north", "Church Lane, 14 metres east", "Church Lane, 15 metres north-east", "Residential area, 15 metres east", "Path, 27 metres south" and "Meadow, 30 metres north-east".
* 3.4 Why Church Lane is there twice. It is not two parts of one street in the same layer, as I first thought. OpenStreetMap holds Church Lane in Twyford as two lines. One is drawn as a road, so TobyMap puts it in the layer Streets and minor roads. The other, where the lane goes on as a footpath, is drawn as a footpath, so it goes in the layer Paths and tracks. The build joins the parts of a street only within one layer, so the two are two features, and Nearby lists both. The two Residential areas are the same kind of thing: two areas of housing side by side, each drawn separately in OpenStreetMap. The fix I propose, to do after this checklist: Nearby lists features with the same name once, when they lie within about 20 metres of each other, at the nearer one's distance. The pack stays as it is, so Paths and tracks still holds the footpath part. Tell me if that is what you want.

## 4. A place you know

You passed this on the first run, and said that unnamed land use named by its use is okay for now. There is no need to do it again, unless you want to.

* 4.1 Go to somewhere in England you know well, at scale 250 metres or 500 metres. Walk around it. Tell me anything missing, wrong, or named oddly.

## 5. Scaleing says only what changed (P4-T14a, P4-T3h)

Your notes on 1.9 and 1.10 of the tidy-up 2 checklist. On the first run, 5.1 failed as the map took too long to draw. Each step below now answers at once, and the map is drawn within about a second, except the first drawing at 100 kilometres, which can take up to about 5 seconds.

* 5.1 Go to 51.06,-1.31 at scale 100 kilometres. Press Page Up. You hear "Scale 250 kilometres. England", not the whole list.
* 5.2 Press Page Up again: "Scale 500 kilometres." Nothing new is added, so only the scale is said.
* 5.3 Press Page Down twice. You hear "Scale 250 kilometres.", then "Scale 100 kilometres. Hampshire".
* 5.4 Press Space. The whole place is still said: "Near Winchester. Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".

## 6. "Near" after Go to and after a step (P4-T14b, P4-T17am)

* 6.1 At scale 25 kilometres, go to 54.89,-2.93. Go to says the place as Space does: "Near Carlisle. Cumberland, England, United Kingdom, Great Britain, British Isles, Europe". "Unparished area" is not said here: a parish, or an unparished area, is said only from scale 10 kilometres in. On the first run you heard "Carlisle. Cumberland, ..." without "Near", because the window named the map after the place a moment too soon and lost the words of Go to's answer. That is fixed. If you still do not hear "Near", tell me, and whether Space says it.
* 6.2 A step says the town you are near when it changes, as you asked in R2. At scale 10 kilometres and step 1 kilometre, go to 50.967,-1.35, in Eastleigh. Go to says "Near Eastleigh" first. Press Down, one step at a time. While you stay near Eastleigh, a step says no town. When Southampton becomes the nearer town, the step says "Near Southampton", with any area that changed after it. The number of steps this takes is not checked. Press Up and Down once more around that point: each change of town is said, and nothing else about the town.

## 7. Leaving England's area (P4-T3e, PLT-4)

At scale 25 kilometres and step 5 kilometres. Outside England the world pack answers. You should hear only places, with no silence and no message about detail. On the first run you heard "Still drawing the map" here, and in 7.6 the second place was not said. Tell me if either happens again.

* 7.1 Go to 51.128,1.31, in Dover. You hear "Dover, Kent, England, United Kingdom, Great Britain, British Isles, Europe".
* 7.2 Press Down. You hear "English Channel, North Atlantic Ocean, Territorial waters of the United Kingdom", with line crossings. Press Shift+6 for Passed over. The heading is "Passed over, 5 items, by distance": "Channel Tunnel - Running Tunnel South, crossed, 2.2 kilometres north", "Channel Tunnel - Running Tunnel North, crossed, 2.2 kilometres north", "A20, crossed, 4.2 kilometres north", "Passed nearby to Dover, closest 240 metres, 4.7 kilometres north" and "A256, crossed, 4.8 kilometres north". On the first run this list was empty: its search had not finished, as it read every street of the England pack. Press F2 to go back to the map.
* 7.3 Press Down, Right, Down, Right. You hear ticks, and on the second Right "Territorial waters of France". You no longer need to scale in to 10 kilometres for this.
* 7.4 Press Down, Right, Down, Right, Down. On the last Down you hear "Pas-de-Calais, Hauts-de-France, France, Europe".
* 7.5 Go to 54.90,-2.95, north of Carlisle. You hear "Near Carlisle. Cumberland, England, United Kingdom, Great Britain, British Isles, Europe". Press Up four times. You hear ticks and line crossings, as you cross the River Eden, the M6 and others, and on the fourth Up "Dumfries and Galloway, Scotland". Space says "Dumfries and Galloway, Scotland, United Kingdom, Great Britain, British Isles, Europe".
* 7.6 Go to 51.83,-2.58, in the Forest of Dean. You hear "Forest of Dean, Gloucestershire, England, United Kingdom, Great Britain, British Isles, Europe". Press Left: "Wye Valley National Landscape, Herefordshire", with a line crossing as you cross the River Wye. Press Left again: "Monmouthshire, Wales", with line crossings. Both are now said.
* 7.7 You passed this on the first run, and said the change at the border is fine. There is no need to do it again.

## 8. Search across both packs (P4-T3c, and set 10 of tidy-up 2)

Set 10 was not done in tidy-up 2. Its steps are here with what TobyMap says now that the England pack is open too.

* 8.1 Go to 51.06,-1.31. Press Ctrl+F and type winchester. The first result is "Winchester, England, United Kingdom, city or town". The second is now "Winchester, Hampshire, England, United Kingdom, district of Hampshire", the district, from the England pack. Then come "Winchester, Virginia, United States, county of Virginia", then Nevada, Massachusetts and others.
* 8.2 Press Enter on the second, the district. You hear "Winchester, Hampshire, England, United Kingdom. Scale 25 kilometres."
* 8.3 Press Shift+7. The heading is "Search, 20 items, best match first". The first item is "Winchester, England, United Kingdom, north-west", the second "Winchester, Hampshire, England, United Kingdom, you are inside", and the third "Winchester, Virginia, United States, west".
* 8.4 Press Ctrl+S: you hear "Search, 20 items, by name". Ctrl+S again gives "by distance"; Ctrl+Shift+S twice comes back to "best match first".
* 8.5 Press Ctrl+F, type hampshire, wait for the results, and press Cancel. Press Shift+7. The Search group is exactly as before you pressed Ctrl+F: the Winchester results, with the heading "Search, 20 items, best match first". None of the Hampshire results seen while typing are kept. Then press Ctrl+F, type hampshire, wait, and press Escape: the same.
* 8.6 Press Ctrl+F and type twyford. The results include "Twyford, Hampshire, England, United Kingdom, civil parish of Winchester" and "Twyford, Hampshire, England, United Kingdom, village, suburb or hamlet", as well as the Twyfords in Wokingham, Buckinghamshire and Norfolk. Each is listed once, though some are in both packs.
* 8.7 Press Ctrl+F and type winchester cathedral. The first result is "Winchester Cathedral, church, England, United Kingdom, service".
* 8.8 Possible fault: press Ctrl+F and type jewry street. You get "Jewry Street, bus stop", "Jewry Street, post box" and "Jewry Street, car park", all in Hampshire, then Jewry Street in the City of London. Winchester's street called Jewry Street itself is not in the first 20 results. I will look into it; tell me if you find other streets that search misses.
* 8.9 Press F1 on the map. The list has "Go to Passed over: Shift+6", "Go to Search: Shift+7" and "Go to Bookmarks: Shift+8". Close it.

## 9. Making bookmarks (P4-T8a, P4-T8b, P4-T8c)

At scale 250 metres and step 50 metres.

* 9.1 Go to 51.0614,-1.3133. Press Ctrl+Enter. The Bookmark dialog opens. The Name box holds "Park", the name of what you are on. Below it, read-only, are the Feature, "Park", and the Coordinates, "51.0614 degrees north, 1.3133 degrees west". The Bookmark list box has "Bookmarks", and there are New list, OK and Cancel buttons.
* 9.2 Change the name to Buttercross. Press New list, type Walks, and press OK. Back in the Bookmark dialog the list box now shows Walks. Press OK. You hear "Bookmarked Buttercross in Walks."
* 9.3 Go to 51.0235,-1.3150, Twyford. Press Ctrl+Enter. The list box is set to Walks, the list you used last. Keep the name the dialog gives, "Twyford", and press OK. You hear "Bookmarked Twyford in Walks."
* 9.4 Press Ctrl+Enter again at the same place and press OK without changing the name. The name is numbered, as Twyford is already used: you hear "Bookmarked Twyford_1 in Walks."
* 9.5 Press Shift+2 for Nearby, go to an item such as "Berry Lane", and press Ctrl+Enter. The dialog's name is the item's name. Choose the list "Bookmarks" this time and press OK. You now have two bookmark lists.
* 9.6 Press Shift+8 for Bookmarks. Each bookmark list is a heading with its count, such as "Walks, 3 items" and "Bookmarks, 1 item". Under each heading are its bookmarks, each with its distance and direction, such as "Buttercross, 4.3 kilometres north". A bookmark you are standing at says "here".
* 9.7 On a bookmark, press Space: you hear its direction. Press Ctrl+S: the group is sorted by name, then distance, then bearing; it starts in list order.
* 9.7a In the Information panel, press Ctrl+Down: you hear the next group's heading, such as "Search, 20 items". Ctrl+Up goes back. From an item it also goes to a heading. On the last group, Ctrl+Down says its heading again and stays.
* 9.8 Press Page Up until the scale is 5 kilometres, then 1,000 kilometres. On the map, the bookmarks show as a mark with the name beside it, the same size at each scale. A sighted helper can check this.

## 10. A bookmark as the current feature (P4-T8d, P4-T8e, P4-T8g)

* 10.1 In the Bookmarks group, press Enter on Buttercross. You hear "Buttercross." and then the place there. You are taken there, and Buttercross is now the current feature. The focus goes to the group's heading.
* 10.2 Press Shift+3 for Bordering. You hear "The current feature is the bookmark Buttercross, which is only a point."
* 10.3 Press Shift+B. You hear "Beacon now comes from the bookmark Buttercross." Listen: if you are on the Buttercross, the beacon comes from straight ahead. Walk away a few steps and listen for the beacon from the Buttercross's direction; it is heard at any distance, near or far. Press B to switch the beacon off when you have heard it.
* 10.4 Go back to the Bookmarks group, press Enter on the bookmark Twyford_1 from 9.4, then press Delete. A dialog asks "Delete the bookmark ... from Walks?". Press Delete in it. The bookmark is gone.
* 10.5 Press Enter on Twyford. Press Ctrl+X to cut it, go to the heading "Bookmarks" in the Bookmarks group, and press Ctrl+V to paste it there. It is now in the list Bookmarks, not Walks.
* 10.6 Press Ctrl+Shift+B for the Bookmark manager. Its list, "Bookmark lists", has each list as a line such as "Walks, 1 bookmark" with a check box. There are New list, Rename, Open list, Move up, Move down, Delete list, Scale range, Save to a file, Open a file and Close.
* 10.7 The manager opened saying only "Bookmark manager", with the focus on the first list. On Walks, press Space to switch it off, then press Escape: nothing has changed, and Walks is still on. Open the manager again, switch Walks off, and press OK. Press Shift+8: Walks is not listed, and its bookmark is not on the map. Open the manager again, switch Walks back on, and press OK.
* 10.8 On Walks, press Scale range. Set "Show from" to 1 kilometre and "Show up to" to 25 kilometres, and press OK. You hear "Scale range of Walks:" and the range. At scale 100 kilometres Walks is not in the Bookmarks group; at 5 kilometres it is.
* 10.9 On Bookmarks, press Open list. The dialog "Bookmarks in Bookmarks" lists its bookmarks, with Move up, Move down, Other list, Copy to list, Move to list, Delete and Close. Choose Walks as the other list and press Copy to list. Close both dialogs.
* 10.10 In the manager, on Bookmarks, press Alt+O to open the list. Press Alt+O again for Other list, choose Walks, and press Alt+M to move a bookmark there: nothing is said, and the list shows it gone. Press OK, go to Walks and press Alt+O, move the bookmark back to Bookmarks, and press OK: it keeps its name, with no "_1". Press Cancel in the manager: both moves are undone. Press Alt+S for Save to a file: you hear only "Select", on the first choice; press Cancel. Do the dialogs' words make sense, and is there any message you would rather not hear?
* 10.11 If you want to clear your bookmarks at the end of this checklist: in the Bookmark manager, delete each list with Delete list. When you delete the last one you are told you will then have a new empty list, Bookmarks.

## 11. Measuring (P4-T9a, P4-T17x)

You set a start with Ctrl+Shift+M, move somewhere else, and Shift+M tells you how far you are from the start. Both keys work in the map and in the Information panel.

* 11.1 Go to 51.0614,-1.3133 at scale 250 metres. Press Shift+2 for Nearby, go to any item, such as "Market Lane", and press Ctrl+Shift+M. You hear "Measuring from Market Lane.", or the name of the item you chose.
* 11.2 Press Down to another item and press Shift+M. You hear its distance and direction from the start, not from where you are, ending ", from Market Lane".
* 11.3 Press F2 for the map. Go to 51.0235,-1.3150, Twyford, and press Shift+M on the map. You hear how far you are from the start, and in which direction, such as "4.3 kilometres south of Market Lane".
* 11.4 Still on the map, press Ctrl+Shift+M. You hear "Measuring from", then the current feature here, such as "Measuring from Twyford." Press Right a few times, then Shift+M: you hear how far east of Twyford you are. Press Left back to the start and press Shift+M: "Twyford, here".
* 11.5 At the start, press Ctrl+Shift+M again. You hear "Measuring ended." Shift+M on the map now measures to the current feature from where you are, as before. In the Bookmarks group, press Ctrl+Shift+M on Buttercross, then Ctrl+Shift+M on Buttercross again: "Measuring from Buttercross.", then "Measuring ended."

## 12. Bookmark files (P4-T9b, P4-T9c, P4-T9d)

* 12.1 Press Ctrl+Shift+B, then Save to a file. The dialog "Save to a file" offers what to save, "All lists" or one list, and as what: such as "All lists, as GeoJSON, for QGIS and other map programs" and "All lists, as GPX waypoints". Choose All lists as GeoJSON. A Save box opens, "Save all lists as GeoJSON". Save it in your Documents folder. You hear "Saved all lists as GeoJSON."
* 12.2 Save the list Walks as GPX the same way. You hear "Saved Walks as GPX waypoints."
* 12.3 Press Open a file and open the GeoJSON file you saved. As Bookmarks and Walks are already used, the lists opened are called "Bookmarks 2" and "Walks 2". You hear such as "Opened 2 lists with 3 bookmarks: Bookmarks 2, Walks 2."
* 12.4 Press Open a file and open the GPX file. You hear such as "Opened 1 bookmark into Walks 3."
* 12.5 Press Open a file and open a JSON file that is not a bookmark file, such as the key file you save in step 17.5 (you can come back to this step after section 17). You hear "This is not a bookmark file: it is not a GeoJSON feature collection. Nothing is changed." Open a text file instead: "This is not a bookmark file: it is neither GeoJSON nor GPX. Nothing is changed."
* 12.6 Delete the lists Bookmarks 2, Walks 2 and Walks 3 in the manager, to tidy up.
* 12.7 The web version: in a second terminal, run

  `.venv\Scripts\python.exe tools\serve_web.py --pack E:\osmdata\tobymap\output\world\world.pack`

  and open the address it gives in Firefox. Use the world pack only, as the web version with both packs is slow (see "Things I already know about"). Open the Bookmark manager there, press Open a file, and choose the GeoJSON file from 12.1. The names, notes and order are the same as on the desktop. Then close the browser tab and press Ctrl+C in the second terminal.

## 13. Territorial waters (P4-T12)

At scale 25 kilometres.

* 13.1 Go to 48.75,-3.6, in the English Channel off Brittany. You hear "English Channel, North Atlantic Ocean, Territorial waters of France".
* 13.2 Press Shift+1. The heading is "Within, 3 items, smallest first": "English Channel", "North Atlantic Ocean" and "Territorial waters of France", each with its centre.
* 13.3 Go to 46.20,-4.0, further out in the Bay of Biscay. Space says the sea only, with no territorial waters.
* 13.4 Press Ctrl+Shift+L. The list has "Territorial waters" in the Water group, after "Oceans and seas" and "Seas, bays and straits". The Graticule group comes just after Physical features. Close it.

## 14. Groups of islands: the Channel Islands (P4-T13, P4-T14k)

At scale 25 kilometres.

* 14.1 Go to 49.45,-2.55, in Guernsey. You hear "Near Saint Peter Port. St Peter Port, Guernsey, Channel Islands, British Isles, Europe". The Channel Islands are now said as a group of islands.
* 14.2 Press Shift+1. Within lists "St Peter Port", then "Guernsey" twice, "Channel Islands", "British Isles" and "Europe". The first Guernsey, centre 1.5 kilometres north, is the island; the second, centre 16 kilometres north-east, is the Bailiwick of Guernsey, which takes in Alderney and Sark. Possible fault: should the Bailiwick be said differently, so you can tell the two apart?
* 14.3 Go to 49.43,-2.36. You hear "Sark, Guernsey, Channel Islands, British Isles, Europe". Your note on 6.7 of tidy-up 2: is Within right here now?
* 14.4 Possible fault: press Ctrl+F and type sark. The only Sark in the Channel Islands is "Sark, Guernsey, region of Guernsey". The island of Sark is not found as an island. Tell me whether you need it.
* 14.5 Press Ctrl+F and type channel islands. The first result is "Channel Islands, group of islands"; the second is "Channel Islands of California, California, United States, group of islands, found as Channel Islands". Press Enter on the first.
* 14.6 Possible fault: you hear "Channel Islands. English Channel, North Atlantic Ocean, Territorial waters of Jersey, Channel Islands, British Isles". The group's centre is at sea between the islands, so Enter puts you in the sea. Would you rather go to the largest island?
* 14.7 Press Shift+4 for Contains. The heading is "Contained by Channel Islands, 7 items, by name", with headings such as "Countries 2", "Seas, bays and straits 101", "Islands 5", "Second-level divisions 24" and "Cities and towns 5". Possible fault: 101 seas and 24 second-level divisions seem too many for the Channel Islands. Are any of the items there wrong?
* 14.8 Search for isles of scilly. The first result is "Isles of Scilly, England, United Kingdom, county of England".
* 14.9 Possible fault: go to 49.93,-6.30, on St Mary's. You hear "Isles of Scilly National Landscape, Isles of Scilly, England, United Kingdom, St Mary's, British Isles, Europe". The island, St Mary's, is said after the United Kingdom, and the Isles of Scilly are said as a county, not as a group of islands, as the Channel Islands are. What order would you like?

## 15. The pack manager (P4-T6, P4-T7a)

The packs cannot be downloaded yet (see "Things I already know about"), so this section only looks.

* 15.1 Press P. The Pack manager opens. Its list, "Packs", has the world pack and the England pack, each with its date and "installed". There are Install, Update, Remove, Cancel download, Move packs folder and Close buttons.
* 15.2 The dialog says the packs folder and its free space, in the words "Packs folder:", the folder, then how many gigabytes are free. Is the folder the one you started with, E:\osmdata\tobymap\output\two-packs? Does Tab reach it, as a read-only field named "Packs folder and free space", so NVDA reads it without object navigation?
* 15.3 You also hear that the list of packs could not be read, or that there is none for this version yet, as nothing is published. That is expected.
* 15.4 Do not press Remove or Move packs folder: Remove deletes the pack's file. Press Close.
* 15.5 Are the dialog's words clear? Tell me anything you would change before the test release.

## 16. Your notes from tidy-up 2 that are answered in writing (P4-T14c, P4-T14f, P4-T14i, P4-T14l)

* 16.1 How TobyMap decides you are near a town: read the new section "How TobyMap decides you are near a town" in docs/design/explanation.md. Does it answer your note on 1.5?
* 16.2 Fewer messages that only confirm (P4-T14f): the list of messages to take out and to keep is in docs/plan/p4-t14f-messages.md. Applied in P4-T17af from your answers on the "Not sure" list: Shift+Enter on a feature says only "Current layer: " and the layer; Reset all settings says only the place; the verbosity presets say only their name; Enter in hierarchy mode is silent; "Facing" stays after Type a bearing. The rest is still parked.
* 16.3 England's coast (P4-T14i): the report is docs/plan/p4-t14i-coast-report.md. Go to 50.75,-1.9 at scale 100 kilometres. Press Shift+1, then Enter on England. Press Shift+3. The heading is "Bordering England, 3 items, clockwise from north": "Wales, 85 kilometres west, shared border 470 kilometres, 5 percent", "Scotland, 260 kilometres north-west, shared border 180 kilometres, 2 percent", and "Coast, 8,510 kilometres". Open Coast. Are its stretches now named by their seas, such as the English Channel and the North Sea, and are the short stretches at the Dee and the Tweed gone?
* 16.4 Your questions on Exmoor (P4-T14l) are answered in docs/plan/phase-4-ledger.md. Tell me if anything is still unclear.

## 17. Key maps and your keys (set 18 of tidy-up 2, P3-T31)

Not done in tidy-up 2. The steps are unchanged. The words "key map", "your keys" and "key file" are in the glossary.

* 17.1 Press Ctrl+Comma for Settings and go to the Keys tab. There is a "Key map" list, set to "Windows desktop". Below it are the commands and their keys, and buttons "Save keys as", "Open key file" and "Reset keys".
* 17.2 In the Key map list, choose "Alternative". It is used at once, and you hear "Key map: Alternative." The list of commands shows Settings on Ctrl+Shift+X and Open the current feature's Wikipedia article on Alt+Shift+W. Alternative avoids Ctrl+Alt with a letter, which is AltGr on many European keyboards. Press OK.
* 17.3 Press Ctrl+Comma. Nothing opens. Press Ctrl+Shift+X: Settings opens. Go to the Keys tab.
* 17.4 Change the key of Heading to Ctrl+Q. You hear "Heading is now Ctrl+Q."
* 17.5 Press "Save keys as". The file name offered is tobymap-keys.json. Save it in your Documents folder. TobyMap says nothing after saving: the focus comes back to the Keys tab.
* 17.6 Press "Reset keys". You hear "Your keys are reset. The keys are those of the Alternative key map." Heading is back on H.
* 17.7 Press "Open key file" and open tobymap-keys.json. You hear "Key file opened. The key map is Alternative." Heading is on Ctrl+Q again.
* 17.8 In the Key map list, choose "Windows desktop": "Key map: Windows desktop." Heading stays on Ctrl+Q, as your keys are kept on top of the key map.
* 17.9 Press "Reset keys". You hear "Your keys are reset. The keys are those of the Windows desktop key map." Press OK. Ctrl+Comma opens Settings again; close it.
* 17.10 The key list is docs/design/keymap.csv, made from the key maps. Its columns are Command, Where it works, Windows desktop, Mac desktop, Windows browser, Mac browser, Variations, and Notes on the variations. Open it and tell me if a key is wrong or hard to press. It now has the Phase 4 keys too: Ctrl+Enter, Shift+8, Ctrl+Shift+B, Shift+B, Ctrl+Shift+M and P.
* 17.11 Your other open comments from the old key list, for when you are ready: Search on Ctrl+F in the browsers; the World tree on W, to confirm; and Wikipedia, which is Ctrl+Alt+W on the Windows desktop and Alt+Shift+W in the browsers, as Ctrl+Shift+W closes the browser tab.

## 18. As data manager (P4-T4, P4-T5, P4-T11a)

These steps use the terminal and the guide, docs/data-manager/guide.md. Nothing here builds a pack, so the laptop stays quick.

* 18.1 Read the guide's sections "mapdata check", "Correcting the data by rule" and "Reading the quality report". Are they clear?
* 18.2 Run `.venv\Scripts\python.exe -m mapdata check`. It says whether the data folder is ready: the free space, the planet file and the land polygons.
* 18.3 Run `.venv\Scripts\python.exe -m mapdata report england`. It writes England's quality report again from the kept stage folders, and says where. Open the text report. Does it read well with NVDA? Is anything in it worrying?
* 18.4 Following "Correcting the data by rule", write a correction rule for something you found wrong in this checklist, but do not build with it. Tell me what you wrote, and I will check it and try it on the Hampshire and Isle of Wight rehearsal.

## 19. Speed on the difficult cases (P4-T17bc, DP228, DP233)

Speed so far has been timed by tools, not tried by you. These are the cases that were slowest (docs/plan/p4-t17q-panel-speed-report.md). The aim is under 1 second from pressing the key to hearing the answer. Use both packs, scale as given. Go to a feature with Ctrl+F, typing its name, and Enter on the result.

For each step, say "works" if the answer came in under 1 second, or roughly how long you waited. If it is slow, listen for what the step says. Nothing here changes what is said, only how soon.

The first time at a place is slower than the second, as TobyMap reads the packs from the disk. Try each step twice and tell me both.

* 19.1 Bordering on the Baltic Sea. Search for "baltic sea", press Enter on the sea, and set the scale to 1,000 kilometres. Press Shift+3 for Bordering. If slow: you hear nothing, or Still drawing, for several seconds. You hear the neighbours, then the Shores heading, and under Islands a last line, Run report, with a count of about 30,000.
* 19.2 With the focus on that Run report line, press Enter. A report opens. If slow: the dialog does not appear within a second. You hear its position, such as "1 of 30,285".
* 19.3 In the report, press Page Down a few times. Each press should answer at once. If slow: the position is said late, or the names are blank for a moment. Names may fill in after the position is said.
* 19.4 In the report, change the Sort choice to each way in turn (name, distance, bearing). Each should answer in under a second. If slow: the list seems frozen after you choose.
* 19.5 In the Filter box type "gotland". The count shown falls at once, and the list holds only matching names. If slow: the count lags behind your typing. Clear the box. Press Close.
* 19.6 In the panel press Ctrl+S three times. Each says the new sort at once. If slow: a pause of seconds, as the old list of 29,972 lines was written again.
* 19.7 Contains on the South Downs. Search "south downs national park", Enter, and set the scale to 25 kilometres. Press Shift+4 for Contained by. Expect about 1.5 seconds the first time and 0.3 the second. If slow: more than 3 seconds before the heading is said.
* 19.8 Contains on the New Forest. Search "new forest national park", Enter, scale 25 kilometres, Shift+4. Expect about 1.3 seconds the first time and 0.3 the second.
* 19.9 Down from Somerset. Search "somerset", Enter, and set the scale to 100 kilometres. Press M for hierarchy mode, then Down. Expect about 2.3 seconds the first time and 0.7 the second. That is known to be over 1 second the first time. Tell me if it feels worse than that. Press M to leave hierarchy mode.
* 19.10 Within, Nearby and Passed over on the Baltic Sea at 1,000 kilometres. Go back to the Baltic Sea and 1,000 kilometres. Press Shift+1, then Shift+2, then Shift+6, going back to the map with F2 each time. Expect 2.4 seconds the first time for all three together, and 1.4 after. That is also known to be slow. If much slower: tell me which one.
* 19.11 A long hold at street scale. Go to 51.06,-1.31 (Winchester) and set the scale to 2.5 kilometres and the step to 2.5 kilometres. Press Shift+6 to open Passed over, and press F2 to go back to the map. Hold the Right key, with the map showing the road from Winchester towards Salisbury, for 30 kilometres, which is 12 steps, then let go. On 2 December this gave about 257 items in 0.8 seconds. If slow: the answer after the last step takes over a second, or the steps stutter while you hold the key.
* 19.12 Press Shift+6. The heading says how many items, in subgroups, one for each layer, nearest first, with Run report after the first 25 of any subgroup of more than 25, such as "Rivers 3" then the rivers under it. If slow: the heading takes over a second to have its count.
* 19.13 A key pressed while the search runs. Do 19.11 again, and as soon as you let go of the key, press Left at once, and then Left again. Each Left should be said at once, without waiting for the search of the long hold. If slow: the Left is said only after a pause. If a key is lost, tell me which.
* 19.14 Tell me how the speed felt overall. Was any step slower than 1 second that is not marked as known above?

## 20. Overall

* 20.1 Over the whole checklist, did any step take longer than you expected, or did TobyMap ever seem to hang?
* 20.2 Tell me anything else that sounds wrong, slow or unclear.

## Finishing

Send me your notes in docs/checklists/phase-4-desktop-results-2.txt. Then I fix what you found, and the web and sighted checklists for Phase 4 follow from this one.
