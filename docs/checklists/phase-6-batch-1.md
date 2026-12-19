# Phase 6 batch 1 checklist: size, shape, centre and position

Written on 19 December 2026. This is the checklist for batch 1 of Phase 6 (DP311 to DP314), from docs/plan/phase-6.md, for you to work through with NVDA on Windows 11. It covers:

* P, which says where you are within an area (DP314).
* The pack manager's new key, Ctrl+Shift+P.
* The width and height of an area in Details (DP312).
* The named centre and admin centre in Details (DP313).
* Reference areas: Shift+R, Ctrl+Shift+R and the comparison in Details (DP311).
* The Louisville quality report's list of areas whose centre is outside them (DP313).

It uses three packs:

* The Louisville trial pack, rebuilt on 19 December 2026 with the named and admin centres. It is already in your packs folder.
* The World pack, already in your packs folder.
* The England pack, from E:\osmdata\tobymap\output\england, in section 7 only. It was built on 18 December, so it has no named or admin centres yet. That comes with the format 6 rebuild.

For each step, write down its number, such as 2.3, and either "works" or what you heard instead. Put your notes in a new file next to this one: docs/checklists/phase-6-batch-1-results.md. You can answer questions on lines starting with ">".

The expected words below are what TobyMap's core said with these packs on 19 December, at the places given. Distances depend on exactly where you stand. If the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

These keys are not in the released version yet, so run TobyMap from the repository.

* For sections 1 to 6 and section 8, open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop`

  This opens the packs in your packs folder: the World pack and the Louisville pack.
* For section 7, close TobyMap and start it with the England pack alone:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack`

* Your reference areas are kept with your settings, so the ones you add in one section are still there in the next, whichever packs are open.
* "Go to 38.2527,-85.7585" means: press Ctrl+G, type the coordinates, and press Enter.
* "Enter Jefferson County from Within" means: press Shift+1, press Down until you hear Jefferson County, press Enter, then press F2 to go back to the map.
* "Details for Jefferson County" means: press Shift+1, press Down until you hear Jefferson County, then press F4 and read down the lines.

## Before you start

* Start TobyMap with the first command above.
* Make sure the settings are as they start: in the Map menu, choose Reset all settings. Reset all settings keeps your reference areas, as it keeps your bookmarks.
* Press Ctrl+Shift+R. If the Reference areas list has anything in it, remove each one with the Remove button, then press OK. The steps below expect the list to start empty.
* Set the scale to 250 metres with Page Up and Page Down.

## Things I already know about

You don't need to report these.

* Louisville the city covers about 880 of Jefferson County's 1,030 square kilometres. Its middle falls inside it, so by your rule the middle is its centre, not its named centre downtown. That centre is near the county's own centre, about 12 kilometres south-east of downtown. So in downtown, P says you are 11 kilometres north-west of the centre of Louisville.
* P is about the smallest area where you are. Around Louisville that is usually Louisville the city, not Jefferson County, as the neighbourhoods layer is empty (DP325 and the notes of 18 December). To have P talk about Jefferson County, enter it from Within first, as step 2.1 does.
* The England pack has no named or admin centres until it is built again for format 6, so Details for Hampshire does not say them yet.

## 1. The pack manager's new key (P6-T10b, PCK-2)

* 1.1 Press Ctrl+Shift+P. The Pack manager opens.
* 1.2 Press the Close button. You are back on the map.

## 2. P in Jefferson County (P6-T10, DP314, INF-1)

* 2.1 Go to 38.2527,-85.7585, in downtown Louisville. Enter Jefferson County from Within. You hear "Jefferson County. Louisville, Jefferson County, Kentucky, United States, Cumberland Plateau, North America".
* 2.2 Press P. You hear "At the centre of Jefferson County. Nearest edge 11 kilometres north-west."
* 2.3 Go to 38.088,-85.7, just inside the county's southern border. Press P. You hear "10 kilometres south of the centre of Louisville. Nearest edge 200 metres south."
* 2.4 Go to 38.268,-85.76, in the Ohio River north of downtown. Kentucky's border runs along the far bank, so you are still in Louisville. Press P. You hear "13 kilometres north-west of the centre of Louisville. Nearest edge 320 metres north-east."

## 3. P on a road in network mode (P6-T10, DP314)

* 3.1 Press Ctrl+F, type "south 5th street", and press Enter. Choose the first result, South 5th Street, 650 metres south, and press Enter. You hear "South 5th Street, Jefferson County, Kentucky, United States. Scale 2.5 kilometres."
* 3.2 Press N. You hear "Network mode. South 5th Street, 280 metres ahead to West Chestnut Street."
* 3.3 Press P. It is about the smallest area you are in, not the road. You hear "11 kilometres north-west of the centre of Louisville. Nearest edge 2.5 kilometres north."
* 3.4 Press N to leave network mode.

## 4. P outside an area (P6-T10, P6-T13b, DP313, DP314)

Crestwood is a small city just north-east of Jefferson County, in Oldham County. Its centre falls outside it, and it has no named or admin centre, so Enter takes you just outside it, by your rule.

* 4.1 Press Ctrl+F, type "crestwood", and press Enter. Choose the result "Crestwood, Kentucky, United States, city of Oldham County", not the one ending "city or town", and press Enter. You hear "Crestwood, Kentucky, United States."
* 4.2 Press P. You hear "Outside Crestwood. Nearest edge 63 metres north-east."

## 5. Width and height, and the named and admin centres, in Details (P6-T11, P6-T13c, DP312, DP313)

Go to 38.2527,-85.7585 again for steps 5.1 to 5.5.

* 5.1 Details for Jefferson County. The line after "Area: 1,030 square kilometres" is "About 47 kilometres east to west and 43 kilometres north to south."
* 5.2 In the same Details, the next line is "Named centre: Jefferson, 12 kilometres south-east."
* 5.3 The line after that is "Admin centre: Louisville, 190 metres north-west."
* 5.4 Details for Louisville. After its width and height, you hear "Named centre: Louisville, 190 metres north-west." There is no admin centre line, as OpenStreetMap gives the city none.
* 5.5 Details for United States. You hear "About 9,020 kilometres east to west and 5,220 kilometres north to south." This counts Alaska and Hawaii with the rest, as you chose.
* 5.6 In the same Details, the next line is "Named centre: United States, 1,280 kilometres west." The Louisville pack holds the United States, Kentucky and Indiana too, with their centres, so Details has them although the World pack does not.
* 5.7 Go to 60.47,8.47, in Norway. Details for Norway. You hear "About 1,670 kilometres east to west and 2,550 kilometres north to south."
* 5.8 Go to -17.8,178, on Viti Levu. Details for Fiji. You hear "About 760 kilometres east to west and 1,030 kilometres north to south." Fiji crosses the 180 degree line, and this is the short way round.

## 6. Adding Wales as a reference area (P6-T12, DP311)

Wales is in the World pack, not the England pack, so it is added here.

* 6.1 Go to 52.3,-3.7. Enter Wales from Within. You hear "Wales. Ceredigion, Wales, United Kingdom, Great Britain, British Isles, Europe".
* 6.2 Press Shift+R. You hear "Wales added to reference areas, 20,800 square kilometres."

## 7. The England pack: Hampshire and the Isle of Wight (P6-T10, P6-T11, P6-T12)

Close TobyMap, and start it with the England pack alone, using the second command under "How to start TobyMap".

* 7.1 Go to 50.67,-1.3. Enter Isle of Wight from Within. Choose the first Isle of Wight in the list, the county. You hear "Isle of Wight. Isle of Wight National Landscape, Isle of Wight, England, United Kingdom".
* 7.2 Press Shift+R. You hear "Isle of Wight added to reference areas, 380 square kilometres."
* 7.3 Go to 51.06,-1.31. Enter Hampshire from Within. You hear "Hampshire. Winchester, South Downs National Park, Hampshire, England, United Kingdom, Great Britain".
* 7.4 Press Shift+R. You hear "Hampshire added to reference areas, 3,690 square kilometres."
* 7.5 Press Shift+R again. You hear "Hampshire is already a reference area."
* 7.6 Press P. You hear "At the centre of Hampshire. Nearest edge 15 kilometres south."
* 7.7 Details for Hampshire. After "Area: 3,690 square kilometres" you hear "About 86 kilometres east to west and 75 kilometres north to south."
* 7.8 The next line is "About a fifth of Wales." Hampshire is never compared with itself, so the nearest in size is Wales.

## 8. Comparing Louisville's areas, and the Reference areas dialog (P6-T12, DP311)

Close TobyMap, and start it again with the first command, so the World and Louisville packs are open. Go to 38.2527,-85.7585.

* 8.1 Details for Jefferson County. After its width and height you hear "About 3 times the size of the Isle of Wight."
* 8.2 Details for Louisville. After its width and height you hear "About twice the size of the Isle of Wight."
* 8.3 Details for Kentucky. After its width and height you hear "About 5 times the size of Wales."
* 8.4 Press Ctrl+Shift+R. The Reference areas dialog opens, and the list is smallest first: "Isle of Wight, 380 square kilometres", "Hampshire, 3,690 square kilometres", "Wales, 20,800 square kilometres".
* 8.5 Choose Hampshire and press Remove. Hampshire leaves the list.
* 8.6 Press Cancel. Then press Ctrl+Shift+R again. Hampshire is still in the list, as Cancel kept it as it was.
* 8.7 Choose Hampshire, press Remove, then press OK. Press Ctrl+Shift+R again. The list now has only the Isle of Wight and Wales. Press Cancel to close it.

## 9. The Louisville quality report (P6-T13d, DP313)

Open E:\osmdata\tobymap\output\louisville\louisville quality report.txt in Notepad, and find the heading "Areas whose centre is outside them".

* 9.1 The first line under it is "294 areas have their centroid outside them. For 0, the named or admin centre inside is the centre; for the rest the centroid is, so Enter goes just outside them."
* 9.2 Possible fault: "For 0, the named or admin centre" reads awkwardly when the count is nothing. I would change it to "None has a named or admin centre inside it, so for all of them the centroid is the centre." Tell me if you agree.
* 9.3 The list names Crestwood: "Crestwood (osm:r130491, Districts and boroughs): it has no named or admin centre, so its centroid is used, outside it."
* 9.4 The last lines of the section say "274 more are not shown here." and name the CSV file with the full list.
* 9.5 Open "louisville quality areas whose centre is outside them.csv" from the same folder. It lists all 294: 195 land use areas, 55 lakes, 26 parks and public spaces, 10 schools and colleges, 4 cities (Crestwood, Hillview, Indian Hills and Watterson Park), and the 4 "Area with no neighbourhood" parts of those cities. Tell me if anything there surprises you.

## Questions for you

* After trying P in a few places: does "At the centre" feel right? It is said within 2 percent of the area's width or height, whichever is larger, and never more than 500 metres away, so Hampshire gets 500 metres.
* Is it useful that P around Louisville talks about the city rather than Jefferson County, or would you rather it named the county?
