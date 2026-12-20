# Phase 6 batch 3 checklist: shape mode

Written on 20 December 2026. This is the checklist for batch 3 of Phase 6 (DP331 to DP334), from docs/plan/phase-6.md, for you to work through with NVDA on Windows 11. It covers shape mode, which takes the place of Isolate on Ctrl+I:

* Entering and leaving shape mode, the view, and the Information panel (P6-T26).
* The seven measures, and choosing which parts are measured (P6-T25, P6-T26).
* The scan: hearing the shape row by row (P6-T27).
* The view: colours and brightness, turning the view, the thicker outline and the slice lines (P6-T28).

It uses the World pack and the Louisville pack, both already in your packs folder. Nothing needs building.

For each step, write down its number, such as 2.3, and either "works" or what you heard instead. Put your notes in a new file next to this one: docs/checklists/phase-6-batch-3-results.md. You can answer questions on lines starting with ">".

The expected words below are what TobyMap's core said with these packs on 20 December, at the places given. If the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

These changes are not in the released version yet, so run TobyMap from the repository. Open a terminal in the repository folder and run:

`.venv\Scripts\python.exe -m desktop`

This opens the packs in your packs folder: the World pack and the Louisville pack.

* "Go to 39,-98" means: press Ctrl+G, type the coordinates, and press Enter.
* "Set the scale to 2,500 kilometres" means: press Page Up or Page Down until you hear "Scale 2,500 kilometres".

## Before you start

* Start TobyMap with the command above.
* In the Map menu, choose Reset all settings.
* Check that sound is not muted, as the scan in section 4 needs it.

## What to listen for

* Ctrl+I enters shape mode on the area you are in, and Ctrl+I again leaves it. Shape mode works on the first area Space says, so the scale chooses it: at 2,500 kilometres a country, at 1,000 kilometres a state of the United States.
* In shape mode the map shows that area alone. The arrows do not move you; they play the scan.
* The keys in shape mode: M every measure, 1 to 7 one measure each, C what is measured, Page Down and Page Up zoom, Shift and an arrow move the view, Home the whole area again, H hides the Information panel, Down and Up scan a row, Enter scans every row, W says the row in words, V turns the view, O thicker outline, S slice lines, T colours.

## Things I already know about

You don't need to report these.

* How far across the view is, "the view is 10,370 kilometres across", depends on the size of the window. So do the scan rows' percentages. Your numbers will differ from mine; that is not a fault.
* Scotland has 6,803 parts, 6,666 of them under 1 square kilometre. They are the rocks and skerries mapped in OpenStreetMap. Choosing the largest part, or the largest part and the parts near it, leaves the farthest of them out.
* A slice of the tapering measure whose land is narrower than the detail the measures are taken at counts as having no land. That is why Scotland, with Rockall far to the west, and the United States, with Alaska, say "Some slices across it have no land."
* The web version is not in this checklist. Continuous integration tests shape mode in Chromium and Firefox, and the very large countries, such as Canada, now work there.

## 1. The United States: entering, the measures, choosing parts and the view

* 1.1 Set the scale to 2,500 kilometres. Go to 39,-98. You hear "United States, Great Plains, North America".
* 1.2 Press Ctrl+I. You hear: "Shape mode: United States. North at the top; the view is 10,370 kilometres across. Working out its shape. Press M for every measure, Ctrl+I to leave." Then, after a moment: "The shape of United States is worked out. About 1.9 times as long as it is wide, running east-south-east to west-north-west."
* 1.3 Press M. You hear all seven measures, starting "About 1.9 times as long as it is wide" and ending "At its widest, a circle 2,160 kilometres across fits inside."
* 1.4 Press 2. You hear: "Sprawling and broken up, with a heavily indented outline. It fills only 43 percent of a band stretched round it, so it has deep bays or gaps."
* 1.5 Press 3. You hear: "Widest in the east, about 2,480 kilometres, narrowing to 200 kilometres in the west. Some slices across it have no land."
* 1.6 Press 5. You hear: "17 parts. The largest is 84 percent of the area. Others: 1 over 10,000 square kilometres; 15 of 1,000 to 10,000 square kilometres."
* 1.7 Press C. You hear: "Measuring the largest part. About 1.6 times as long as it is wide, running east-north-east to west-south-west." This is the lower 48 states.
* 1.8 Press C. You hear: "Measuring the largest part and the 1 part near it. About 1.6 times as long as it is wide, running east-north-east to west-south-west."
* 1.9 Press C. You hear: "Measuring the whole area. About 1.9 times as long as it is wide, running east-south-east to west-north-west."
* 1.10 Press Page Down. You hear: "The view is 5,180 kilometres across."
* 1.11 Press Shift+Up. You hear: "View moved north."
* 1.12 Press Home. You hear: "The whole area again. The view is 10,370 kilometres across."
* 1.13 Press Right. Nothing is said, and you have not moved: Right is not one of shape mode's keys.
* 1.14 Press Ctrl+I. You hear: "Left shape mode." You are back where you were, at 39,-98 and 2,500 kilometres.

## 2. Scotland: the Information panel and one part

* 2.1 Set the scale to 1,000 kilometres. Go to 56.8,-4.2. Press Ctrl+I. You hear "Shape mode: Scotland. ...", then "The shape of Scotland is worked out. About 1.5 times as long as it is wide, running east-north-east to west-south-west."
* 2.2 Press 3. You hear: "Widest in the middle, about 360 kilometres, and narrowest in the north-east, about 17 kilometres. Some slices across it have no land."
* 2.3 Press 5. You hear: "6,803 parts. The largest is 87 percent of the area. Others: 2 of 1,000 to 10,000 square kilometres; 13 of 100 to 1,000 square kilometres; 33 of 10 to 100 square kilometres; 88 of 1 to 10 square kilometres; 6,666 under 1 square kilometre."
* 2.4 Press F3 to move to the Information panel. It has four groups: "Measures of Scotland, 7 items", "Measure on", "Parts of Scotland, 200 items" and "View".
* 2.5 Press Shift+2 for "Measure on". Its items are "The whole area, chosen", "The largest part" and "The largest part and the parts near it".
* 2.6 Press Shift+3 for "Parts of Scotland". Press Down twice. You are on "Part 2: 2,140 square kilometres, 230 kilometres north-west of the largest part". This is Lewis and Harris.
* 2.7 Press Enter. You hear: "Measuring part 2. About 1.9 times as long as it is wide, running north-east to south-west."
* 2.8 Press Shift+1 for the measures. The first item is now "Long or round: About 1.9 times as long as it is wide ...", for Lewis and Harris.
* 2.9 Press F2 to go back to the map. Press C. You hear: "Measuring the largest part. About 1.7 times as long as it is wide, running north to south."
* 2.10 Press C. You hear: "Measuring the largest part and the 2,519 parts near it. About 1.7 times as long as it is wide, running north to south."
* 2.11 Possible fault: "near" takes in 2,519 of Scotland's parts, almost all of them rocks, as a part is near when it is within a share of the largest part's size. The measures are the same as for the largest part alone. Would you rather "near" counted only parts of at least some size, such as 1 square kilometre, so it said "the largest part and the 40 parts near it"?

  > 

* 2.12 Press H. You hear: "Information panel hidden." The map fills the window.
* 2.13 Press H. You hear: "Information panel shown."
* 2.14 Press Ctrl+I to leave shape mode.

## 3. Italy: turning the view, the slice lines and the thicker outline

* 3.1 Set the scale to 2,500 kilometres. Go to 42.5,12.5. Press Ctrl+I. You hear "Shape mode: Italy. ...", then "The shape of Italy is worked out. About 1.5 times as long as it is wide, running south-south-east to north-north-west."
* 3.2 Press 3. You hear: "Widest in the north-west, about 490 kilometres, narrowing to 110 kilometres in the south-east."
* 3.3 Press C. You hear: "Measuring the largest part. About 2.1 times as long as it is wide, running south-east to north-west." This is the mainland, without Sicily and Sardinia.
* 3.4 Press V. You hear: "View turned so the long side lies across: south-east is to the right, north-east at the top." The boot now lies across the screen, toe to the right.
* 3.5 Press Home. You hear: "The whole area again. The view is 1,330 kilometres across."
* 3.6 Press Shift+Up. You hear: "View moved north-east." In a turned view the view moves the way the arrow points on the screen, and the words say which way that is on the ground.
* 3.7 Press Home again. Press S. You hear: "Slice lines shown." Eleven lines cross the boot, cutting it into the 10 slices the tapering measure uses.
* 3.8 Press O. You hear: "Thicker outline on."
* 3.9 Is a sighted helper able to see the slice lines and the thicker outline? If you have one, ask them.

  > 

* 3.10 Press O. You hear: "Thicker outline off."
* 3.11 Press S. You hear: "Slice lines hidden."
* 3.12 Press V. You hear: "North at the top again."
* 3.13 Press Ctrl+I to leave shape mode.

## 4. Norway: the scan

* 4.1 Set the scale to 2,500 kilometres. Go to 61,9. Press Ctrl+I. You hear "Shape mode: Norway. ...", then "The shape of Norway is worked out. About 1.7 times as long as it is wide, running south-south-east to north-north-west."
* 4.2 Press C. You hear: "Measuring the largest part. About 3.7 times as long as it is wide, running north-north-east to south-south-west."
* 4.3 Press Down. You hear the top row as a sweep from left to right: the low tone all the way, as the top row has no land.
* 4.4 Press W. You hear: "Row 1 of 20: no land."
* 4.5 Press Down twice. On the second you hear a click, a short high tone just right of the middle, and a click.
* 4.6 Press W. You hear: "Row 3 of 20: land from 50 to 53 percent across."
* 4.7 Press Up. You hear row 2. Press W. You hear: "Row 2 of 20: no land."
* 4.8 Press Up twice. The second time you hear: "The top row."
* 4.9 Press Down eight times, waiting for each sweep. The high tone moves and widens as you go down Norway. Press W. You hear: "Row 9 of 20: land from 59 to 66 percent across."
* 4.10 Press Enter. Every row plays, top to bottom, about 12 seconds in all.
* 4.11 Press Enter again, and while it plays press 1. The sweep stops, and you hear the first measure.
* 4.12 Can you follow Norway's shape from the scan: narrow in the north, wide in the south?

  > 

* 4.13 Press Ctrl+I to leave shape mode.

## 5. Kentucky: the colours

* 5.1 Set the scale to 1,000 kilometres. Go to 37.5,-85. Press Ctrl+I. You hear: "Shape mode: Kentucky. North at the top; the view is 770 kilometres across. About 2.4 times as long as it is wide, running east to west. Press M for every measure, Ctrl+I to leave."
* 5.2 Press 2. You hear: "Elongated, with a somewhat ragged outline. It fills only 82 percent of a band stretched round it, so it has deep bays or gaps."
* 5.3 Possible fault: "deep bays or gaps" is said for anything filling less than 85 percent of the band round it. For Kentucky, at 82 percent, that sounds too strong. Would you rather it said "deep bays or gaps" only below 70 percent, and from 70 to 85 percent "It fills 82 percent of a band stretched round it, so it has some bays."?

  > 

* 5.4 Press C twice. You hear: "Measuring the largest part and the 1 part near it. About 2.4 times as long as it is wide, running east to west."
* 5.5 Possible fault: the 1 part near it is the Kentucky Bend, 69 square kilometres, 450 kilometres to the west, cut off by the Mississippi. Does "near" sound right for that, or should a part that far away be left out?

  > 

* 5.6 Press C to measure the whole area again. Press T. The "Shape mode colours" dialog opens, on "Colour of the shape", Yellow.
* 5.7 Press Tab. You are on "Brightness of the shape, in percent", 100. Then come "Colour of the background", Black, and "Brightness of the background, in percent", 100, then OK and Cancel.
* 5.8 Choose White for the colour of the shape. Press Cancel. The dialog closes and nothing has changed: the shape is still yellow.
* 5.9 Press T again. Set the brightness of the shape to 40. Press OK. A message box opens: "The shape and the background are too close together: 3.5 to 1. They need at least 7 to 1."
* 5.10 Press OK in the message box. You are back in the colours dialog, with your changes still there.
* 5.11 Set the brightness of the shape back to 100. Choose White for the colour of the shape and Dark blue for the background. Press OK. The dialog closes and you hear: "Colours kept."
* 5.12 If you have a sighted helper: the shape is now white on dark blue.

  > 

## 6. Kept between visits

* 6.1 Still in shape mode on Kentucky, press V, then S. You hear "View turned so the long side lies across: east is to the right, north at the top." and "Slice lines shown."
* 6.2 Press Shift+4 for the View group in the Information panel. Its items are "Turn the view so the long side lies across: on", "Thicker outline: off", "Slice lines: on" and "Colours and brightness".
* 6.3 Press Down to "Thicker outline: off" and press Enter. You hear: "Thicker outline on."
* 6.4 Close TobyMap with Alt+F4, and start it again with the command above.
* 6.5 Press Ctrl+I. Kentucky is still where you are. You hear: "Shape mode: Kentucky. The view is turned so the long side lies across; it is 770 kilometres across. ..."
* 6.6 Press Shift+4. The View group still says on for all three switches.
* 6.7 Press Ctrl+I to leave shape mode. In the Map menu, choose Reset all settings.
* 6.8 Press Ctrl+I. You hear "Shape mode: Kentucky. North at the top; ...". Press Shift+4: all three switches say off, and the shape is yellow on black again.
* 6.9 Press Ctrl+I to leave shape mode.

## 7. Your view

* 7.1 Do the measures help you understand the shapes of these areas? Which are most useful, and which least?

  > 

* 7.2 Are the keys easy to remember: V turn, O outline, S slice lines, T colours? R was not free, as it was dropped from every key map earlier (DP106).

  > 

* 7.3 Anything else you noticed?

  > 
