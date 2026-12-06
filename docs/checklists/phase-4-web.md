# Phase 4 checklist: web version, Hampshire and Western Europe packs

Written on 6 December 2026 (P4-T17av). This is the Phase 4 checklist for the web version, for you to work through with NVDA in Firefox, then a few steps again in Chrome or Edge. It covers the Phase 4 work as it behaves in a browser: two packs open together, streets and buildings, search, islands, Bordering and Overlapping, Contained by and Run report, Passed over, bookmarks and their files, measuring, the pack manager and the smaller changes.

The web version uses the same core as the desktop, so it says the same words. What this checklist tests is the browser's part: that each key reaches TobyMap and not the browser, that dialogs open, are read and close, that files are saved and opened, and how quick it feels.

It uses the same two packs as your desktop tidy-up checklist:

* the Hampshire and Isle of Wight pack, 52.97 MB, with streets, paths, buildings, parishes and where lines cross;
* the Western Europe trial pack, 57.89 MB, with countries, counties, towns, seas, rivers and main roads, from 11 degrees west to 17 degrees east and from 35 to 61 degrees north.

For each step, write down its number, such as 4.3, and either "works" or what you heard instead. Each step asks for one thing. Put your notes in a new text file next to this one, docs/checklists/phase-4-web-results.txt. Lines starting with ">" are fine for answers to questions.

The expected words are what TobyMap's core said with these two packs on 6 December. Some lists, and the counts in some headings, depend on the size of the map window, which in a browser is not the same as on the desktop. Those are given as "such as". A difference only in a number is not a fault unless it seems wrong.

## How to start the web version

* Open a terminal in the repository folder and run this, all on one line:

  `.venv\Scripts\python.exe tools\serve_web.py --pack E:\osmdata\tobymap\output\hampshire-and-western-europe\hampshire-isle-of-wight.pack --pack E:\osmdata\tobymap\output\hampshire-and-western-europe\trial-western-europe.pack`

* It opens the web version in your default browser. Leave the terminal open while you test. Ctrl+C in the terminal stops it.
* "Go to 51.06,-1.31" below means go to those coordinates with Ctrl+G, as on the desktop.
* Each section gives the scale and step it needs. Page Up and Page Down change the scale; Shift+Page Up and Shift+Page Down change the step.
* If the arrow keys move NVDA's browse cursor instead of the map, press NVDA+Space for focus mode.

## Before you start

* In the Map menu (Ctrl+Alt+M), choose Reset all settings, then Reset. You hear only the place. The web version keeps its own settings in the browser, apart from the desktop's.
* Reset all settings does not touch your bookmarks. Section 9 makes some, and 9.22 shows how to delete them at the end.

## Things I already know about

You don't need to report these.

* With the world and England packs, a step at 25 kilometres over southern England takes about 1.25 seconds in Chrome and 1.5 seconds in Firefox, against about 0.55 seconds on the desktop. Both are over the 150 milliseconds the speed requirement asks for (NFR-1). That is left for Phase 5. These two smaller packs should feel quicker.
* In the Run report dialog, Page Down can take 2 to 3 seconds in the first few seconds after it opens, while the names are read. After that it answers at once. The fix is task P4-T17ba3, which you parked until you had tried the report on the desktop.
* The web version keeps bookmarks in the browser's own storage, which holds about 14,000 bookmarks. The desktop keeps them in a file and has no such limit.
* The pack manager cannot download a pack yet, as nothing is published until the test release.
* Your notes from the desktop tidy-up checklist are Phase 5 discussion points, as you said. They are not repeated here, except the beacon on Cancel in the Bookmark manager, which was fixed on 5 December (step 9.12).

## 1. The first visit with two packs (P4-T3, P4-T6)

* 1.1 Start the web version with the command above. While the packs download, you hear "Downloading the map for the first time. It is kept in this browser, so this happens once."
* 1.2 You hear "The map is downloaded." twice, once for each pack, then the place.
* 1.3 Roughly how long was it from opening to hearing the place?
* 1.4 Press F5 to load the page again. There is no "Downloading" this time, as both packs are read from the browser's storage.
* 1.5 Roughly how long was it this time, from pressing F5 to hearing the place?

## 2. Winchester: streets and buildings (P4-T1, P4-T17aw, P4-T17c)

At scale 250 metres and step 50 metres.

* 2.1 Go to 51.0614,-1.3133, by the Buttercross. You hear "Park, Unparished area, Winchester, Hampshire, England, United Kingdom, Great Britain, British Isles, Europe".
* 2.2 Press Shift+2 for Nearby. The heading is "Nearby, 8 items, by distance".
* 2.3 The first items are "Footpath, 14 metres north", "Winchester, 17 metres south-east" and "Car park, 38 metres north-east".
* 2.4 A building is listed with its kind: "Bishop Morley's College, residential building, 43 metres north".
* 2.5 Press F2 to go back to the map. Press Right twice: you hear a tick, then a tick and a line crossing.
* 2.6 Did each step feel as quick as on the desktop? Tell me roughly how it compares.

## 3. Search (P4-T3c, P4-T17d, P4-T17ah, P4-T17aj)

Go to 51.06,-1.31 at scale 25 kilometres first.

* 3.1 Press Ctrl+G. The Go to coordinates dialog opens holding the coordinates where you are, already selected. Press Cancel.
* 3.2 Press Ctrl+F. TobyMap's Search dialog opens, not the browser's own find bar.
* 3.3 Type jewry street. The first result is "B3040, England, United Kingdom, main road, found as Jewry Street".
* 3.4 Type winchester instead. The first result is "Winchester, England, United Kingdom, city or town".
* 3.5 The second is "Winchester, Hampshire, England, United Kingdom, district of Hampshire": the district, from the Hampshire pack.
* 3.6 Press Enter on the first. You hear "Winchester, England, United Kingdom. Scale 25 kilometres."
* 3.7 Press Shift+7. The heading is "Search, 187 items, best match first".
* 3.8 The last line of the group is "Run report, 187 items".
* 3.9 Press Ctrl+F, type hampshire, wait for the results, and press Cancel. Press Shift+7: the Search group still has the Winchester results.
* 3.10 Press Ctrl+F, type hampshire, wait, and press Escape. Press Shift+7: the Search group still has the Winchester results.
* 3.11 Press Ctrl+F and type kent. Press Ctrl+A, then Ctrl+C. Press Escape. In Notepad, press Ctrl+V: you get "kent". Ctrl+C in the search box copies its text; it does not copy a bookmark.

## 4. Within and islands (P4-T17ad, P4-T17ab, DP242)

At scale 25 kilometres.

* 4.1 Go to 49.45,-2.55, St Peter Port in Guernsey. You hear "Near Saint Peter Port. St Peter Port, Guernsey, Channel Islands, British Isles, Europe".
* 4.2 Press Shift+1. The heading is "Within, 6 items, smallest first".
* 4.3 The second item is "Guernsey, island and region of Guernsey, centre 2.2 kilometres west".
* 4.4 The third item is "Guernsey, country, centre 2.2 kilometres west".
* 4.5 Press Enter on "Guernsey, country", then F4 for Details. Details has "Official name: Bailiwick of Guernsey, OpenStreetMap".
* 4.6 In Details, press W. The Wikipedia article "Bailiwick of Guernsey" opens in a new tab.
* 4.7 Press Ctrl+W on that tab. It closes, and you are back in TobyMap's tab.
* 4.8 Go to 35.899,14.514, Valletta in Malta. You hear "Near Valletta. Port Region, Malta the country, Malta the island, Maltese Islands, Europe".

## 5. Bordering and Overlapping (P4-T17h, P4-T17bd, P4-T17be)

* 5.1 At scale 100 kilometres, go to 50.75,-1.9. Press Shift+1, then Enter on England. Press Shift+3. The heading is "Bordering England, 3 items, clockwise from north".
* 5.2 The items are "Wales, 96 kilometres north-west, shared border 440 kilometres, 6 percent", "Scotland, 290 kilometres north, shared border 170 kilometres, 3 percent" and "Coast, 6,270 kilometres, 91 percent".
* 5.3 Press Shift+5. The heading is "Overlapping England, 4 items, by name".
* 5.4 Go to 51.06,-1.31 at scale 25 kilometres. Press Ctrl+F, type river itchen, and press Enter on "River Itchen, England, United Kingdom, river". Press Shift+5. The heading is "Crossings of River Itchen, 2 items, from its start".
* 5.5 Open "Crossed by 18". Its items are each road or railway crossing the river in the map window, nearest first, such as "M3, on a bridge over it, 960 metres north".
* 5.6 Press Enter on that first item. You go to the crossing.

## 6. Contained by and Run report (P4-T17ba, P4-T17ba3)

The report dialog has not been tried in a browser before. Go to 51.06,-1.31 at scale 25 kilometres first.

* 6.1 Press Shift+1 and Enter on Hampshire. Press Shift+4. The heading is "Contained by Hampshire", with its count, such as "14 items, by name".
* 6.2 How long did Shift+4 take to answer, the first time?
* 6.3 Open "Villages, suburbs and hamlets", with its count, such as 1,128. It lists 25 villages in the map window, such as "Abbotts Ann, 22 kilometres north-west".
* 6.4 The last line is "Run report", with the same count.
* 6.5 Press Enter on Run report. A report dialog opens, "Villages, suburbs and hamlets in Hampshire", with its count.
* 6.6 You hear the position, "1 of" and the count.
* 6.7 Press Down a few times. Each answers at once, with its position.
* 6.8 Wait a few seconds, then press Page Down a few times. Each answers at once. (In the first few seconds it can be slow; see "Things I already know about".)
* 6.9 Tab to Order and choose "By name". The list answers in under a second.
* 6.10 Choose "Nearest first" again.
* 6.11 Tab to Filter by name and type worthy. The count shown falls to "4 of" the total: "Kings Worthy", "Headbourne Worthy", "Abbots Worthy" and "Martyr Worthy".
* 6.12 Tab to the list, choose Kings Worthy, and press Enter. The dialog closes and you go to Kings Worthy.
* 6.13 Open the report again from the same Run report line, and press Escape. The dialog closes, and the focus is back on the Run report line.
* 6.14 Open it once more, Tab to Close, and press it. The same happens.
* 6.15 Is the dialog as clear to use in the browser as on the desktop?

## 7. Passed over by layer (P4-T17bf, DP233)

The web version searches along a move in short parts, between your key presses, so a key is never held up by the search.

* 7.1 Go to 51.063,-1.316, in Winchester. Set the scale to 2.5 kilometres and the step to 250 metres. Press Shift+6, then F2 to go back to the map.
* 7.2 Hold Left for about 12 seconds, then let go. Did the steps keep a steady beat while you held the key?
* 7.3 Press Shift+6. The heading is "Passed over", with its count, such as "170 items, by distance".
* 7.4 Under it is a heading for each layer, such as "Rivers 1" and "Land use".
* 7.5 Did the list have its count within about a second of letting go?
* 7.6 Press F2. Hold Left again for 12 seconds, and as soon as you let go, press Right twice. Each Right is said at once, without waiting for the search.

## 8. The keys the browser might take

Each of these is a browser's key too. TobyMap's key must win on the map and in the Information panel.

* 8.1 On the map, press Ctrl+Enter. TobyMap's Bookmark dialog opens. Press Cancel.
* 8.2 Press Ctrl+Shift+B. TobyMap's Bookmark manager opens, not Firefox's Library or bookmarks toolbar. Press Cancel.
* 8.3 Press Ctrl+Shift+M on the map. You hear "Measuring from", then the place, and Firefox's Responsive Design Mode does not open. Press Ctrl+Shift+M again: "Measuring ended."
* 8.4 Press Shift+8. The focus goes to the Bookmarks group in the Information panel.
* 8.5 In the Information panel, press Ctrl+Down. You hear the next group's heading, with its count, and the page does not scroll.
* 8.6 Press Ctrl+Up. You hear the previous group's heading.

## 9. Bookmarks (P4-T8, P4-T17t to P4-T17w, P4-T17bg, P4-T17bk)

At scale 250 metres and step 50 metres.

* 9.1 Go to 51.0614,-1.3133. Press Ctrl+Enter. The Bookmark dialog opens, with the Name box holding "Park".
* 9.2 Change the name to Buttercross. Press New list, type Walks, and press OK. The Bookmark dialog's list box now shows Walks.
* 9.3 Press OK. You hear "Bookmarked Buttercross in Walks."
* 9.4 Go to 51.0235,-1.3150, Twyford. Press Ctrl+Enter and OK, keeping the name Twyford. You hear "Bookmarked Twyford in Walks."
* 9.5 Press Ctrl+Enter and OK again at the same place. You hear "Bookmarked Twyford_1 in Walks."
* 9.6 Press Shift+8. The heading Walks has its count, "Walks, 3 items".
* 9.7 Press Enter on Buttercross. You go there, and the focus goes to the heading "Walks".
* 9.8 Move the focus to Twyford_1, without pressing Enter, and press Delete. A dialog asks to delete Twyford_1 from Walks. Press Delete in it. Twyford_1 is gone.
* 9.9 On Twyford, press Ctrl+X. You hear only "Cut."
* 9.10 On the heading Walks, press Ctrl+V. Twyford is back in Walks.
* 9.11 Press Enter on Buttercross, press F2, and press Shift+B. You hear "Beacon now comes from the bookmark Buttercross."
* 9.12 Press Ctrl+Shift+B. On Walks, press Space to switch it off, then press Cancel. The beacon still comes from the Buttercross, not from the North Pole. (This was your desktop finding of 5 December, now fixed.) Press B to switch the beacon off.
* 9.13 Press Ctrl+Shift+B. On Walks, press Space to switch it off, and press OK. Press Shift+8: Walks is no longer listed.
* 9.14 Press Ctrl+Shift+B, switch Walks on again, and press OK.
* 9.15 Press Ctrl+Shift+B, then Alt+N for New list. A New list box opens, and Firefox's own menus do not open. Type Spare and press OK.
* 9.16 On Spare, press Alt+O. The bookmark list dialog for Spare opens. Press Cancel, then Cancel in the manager.
* 9.17 Press Ctrl+Shift+B, go to Walks, and press Alt+S for Save to a file. Choose "Walks, as GPX waypoints". The browser saves a file into your Downloads folder, or asks you where. Tell me which, and what NVDA says.
* 9.18 In the manager, press Alt+L for Load a file. The browser's file chooser opens. Choose the GPX file from 9.17. It opens as a new list, such as "Walks 2". Tell me what you hear.
* 9.19 Press Alt+L again and choose a text file, such as this checklist's results file. You hear "This is not a bookmark file", with why, and nothing changes.
* 9.20 Is the focus back in the Bookmark manager after the file chooser closes?
* 9.21 Press F5 to load the page again. Press Shift+8: your bookmark lists are still there.
* 9.22 To tidy up, in the Bookmark manager delete Walks 2 and Spare with Delete list (Alt+T), and press OK. Delete Walks too, if you do not want to keep it.

## 10. Measuring (P4-T9a, P4-T17x)

At scale 250 metres.

* 10.1 Go to 51.0614,-1.3133. Press Shift+2, go to "Market Lane", and press Ctrl+Shift+M. You hear "Measuring from Market Lane."
* 10.2 Press Down to another item and press Shift+M. You hear its distance and direction, ending "from Market Lane".
* 10.3 Press F2. Go to 51.0235,-1.3150, Twyford, and press Shift+M. You hear such as "4.3 kilometres south of Market Lane".
* 10.4 Press Ctrl+Shift+M twice. You hear "Measuring from Twyford.", then "Measuring ended."

## 11. The pack manager in the browser (P4-T6)

* 11.1 Press P. The Pack manager opens.
* 11.2 It says the space left, in the words "Space left in this browser:", then an amount.
* 11.3 There is no Move packs folder button, as a browser has no packs folder.
* 11.4 You also hear that the list of packs could not be read, or that there is none for this version yet, as nothing is published. Press Close.

## 12. Smaller changes (P4-T17ax, P4-T17p, P4-T17af)

* 12.1 Press Ctrl+Alt+M for the menu bar, open the Map menu, and choose Draw the map, to switch it off. You hear "Map not drawn."
* 12.2 Step around at scale 2.5 kilometres. Does it feel quicker without the drawing?
* 12.3 Switch Draw the map on again from the Map menu.
* 12.4 Press Ctrl+Comma for Settings, and go to the Earcons tab. Switch an earcon off. Its volume and file controls stay in the Tab order, and are said "unavailable". Switch it on again and press Cancel.
* 12.5 On an item in the Information panel, press Shift+Enter. You hear only "Current layer:" and the layer.

## 13. Chrome or Edge

Open the address the terminal gave in Chrome or Edge. The packs download again, as each browser keeps its own. Reset all settings from the Map menu, then do:

* 13.1 Steps 1.1 to 1.3, the first visit.
* 13.2 Step 2.6: how quick the steps feel.
* 13.3 Steps 6.5 to 6.8, the report dialog and its position.
* 13.4 Steps 8.1 to 8.3. In Chrome and Edge, Ctrl+Shift+B shows or hides the bookmarks bar, and Ctrl+Shift+M can switch the browser's user: TobyMap's key must win.
* 13.5 Step 9.17, saving a file. Tell me how Chrome or Edge asks.

## 14. Overall

* 14.1 Did any step take longer than you expected, or did the page ever seem to hang?
* 14.2 Tell me anything else that sounds wrong, slow or unclear in the browser.

## Finishing

Send me your notes in docs/checklists/phase-4-web-results.txt. Then I fix what you found, and Phase 4 can close.
