# Phase 6 batch 2 checklist: at, on and near, and P on a road

Written on 19 December 2026. This is the checklist for batch 2 of Phase 6 (DP315), from docs/plan/phase-6.md, for you to work through with NVDA on Windows 11. It covers:

* At, On and Near: what Space and each step now say first (P6-T21).
* P on a road, in network mode and after jumping to a road (P6-T22).

It uses three packs, all already built. Nothing needed building again:

* The Louisville trial pack and the World pack, in your packs folder, in section 1.
* The England pack, from E:\osmdata\tobymap\output\england, in sections 2 to 4.

For each step, write down its number, such as 2.3, and either "works" or what you heard instead. Put your notes in a new file next to this one: docs/checklists/phase-6-batch-2-results.md. You can answer questions on lines starting with ">".

The expected words below are what TobyMap's core said with these packs on 19 December, at the places given. In the Louisville examples, "Kentucky ..." stands for "Kentucky, United States, Cumberland Plateau, North America", and in the England examples, "England ..." stands for "England, United Kingdom, Great Britain". If the words differ only in a number, say so, but it is not a fault unless the number seems wrong.

Steps marked "Possible fault" are things I noticed while writing this checklist. Tell me what you think of each.

## How to start TobyMap

These changes are not in the released version yet, so run TobyMap from the repository.

* For section 1, open a terminal in the repository folder and run:

  `.venv\Scripts\python.exe -m desktop`

  This opens the packs in your packs folder: the World pack and the Louisville pack.
* For sections 2 to 4, close TobyMap and start it with the England pack alone:

  `.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack`

* "Go to 38.2542,-85.7594" means: press Ctrl+G, type the coordinates, and press Enter.
* "Set the scale to 1 kilometre" means: press Page Up or Page Down until you hear "Scale 1 kilometre". Leave the step as it is, 100 metres, unless a step says otherwise.

## Before you start

* Start TobyMap with the first command above.
* In the Map menu, choose Reset all settings. This puts every layer back on, and the step at 100 metres.

## What to listen for

Space and every step now start with one of three things, before the areas:

* "At" a point you are at, such as a church, within a metre of it.
* "On" a road, railway or river you are on.
* "Near" the most significant point or line within about a tenth of the map's width: 200 metres at a scale of 1 kilometre, 5 kilometres at 25.

Only what is drawn on the map counts. A step says it only when it changes. In network mode it is not said, as network mode already names the roads.

## Things I already know about

You don't need to report these.

* At 25 kilometres, a village is rarely named. Rivers, railways and main roads are drawn out to 250 kilometres, villages only to 25, so the former count as more significant. If you would rather hear villages, say so in section 5.
* Rivers, railways and motorways drawn from the same scale are told apart by distance, so the nearest of them is named.
* A church is named with its kind: "At Cathedral of the Assumption, church."

## 1. Louisville (P6-T21)

* 1.1 Set the scale to 1 kilometre. Go to 38.2542,-85.7594, downtown. You hear: "Near the US 31W. Louisville, Jefferson County, Kentucky ..."
* 1.2 Press Space. You hear the same again.
* 1.3 Go to 38.25184,-85.7585174, the Cathedral of the Assumption. You hear: "At Cathedral of the Assumption, church. Louisville, Jefferson County, Kentucky ..."
* 1.4 Set the scale to 25 kilometres. Go to 38.2542,-85.7594. You hear: "Near the I 64. Louisville, Jefferson County, Kentucky ..."
* 1.5 Set the scale to 250 kilometres. Press Space. You hear: "Near Louisville. Kentucky ..."
* 1.6 Set the scale to 2.5 kilometres. Go to 38.2542,-85.7594. Press Right six times, waiting for each. Expected, in order: a tick; "Aegon Plaza"; a tick; a tick; "On the KY 1020"; "Near the I 65".
* 1.7 Does Near change too often, or too rarely, in step 1.6?

  > 

* 1.8 Set the scale to 25 kilometres. Go to 38.2542,-85.7594 again. Press Right six times. Expected: four ticks, then "Near the I 65", then a tick.

## 2. Space in Hampshire (P6-T21)

Close TobyMap and start it with the England pack, as in "How to start TobyMap". Reset all settings again from the Map menu.

* 2.1 Set the scale to 250 metres. Go to 51.062271,-1.3064409, the church of Saint John the Baptist in Winchester. You hear: "At Saint John the Baptist, church. Residential area, Winchester, Hampshire, England ..."
* 2.2 Set the scale to 1 kilometre. Press Space. Churches are not drawn at 1 kilometre, so you hear: "Near the River Itchen. Residential area, Winchester, Hampshire, England ..."
* 2.3 Go to 51.0632,-1.3080, in the middle of Winchester. You hear: "On the B3330. Park, Residential area, Winchester, Hampshire, England ..."
* 2.4 Go to 51.0804411,-1.2928416, on the M3 north-east of Winchester. You hear: "On the M3. Itchen Valley, Winchester, South Downs National Park, Hampshire, England ..."
* 2.5 Set the scale to 25 kilometres. Go to 51.1,-1.2, in open land. You hear: "Near the M3. Winchester, Hampshire, England ..."
* 2.6 Open Layers with Ctrl+Shift+L and switch off Motorways and trunk roads. Close Layers. Press Space. You hear: "Near the River Itchen. Winchester, Hampshire, England ..."
* 2.7 Switch Motorways and trunk roads back on.

## 3. Steps in Hampshire (P6-T21)

* 3.1 Set the scale to 2.5 kilometres. Go to 51.0632,-1.3080. You hear "On the B3330. ..." as in 2.3.
* 3.2 Press Right six times, waiting for each. Expected, in order: "Near the River Itchen"; a tick; "Residential area"; a tick; a tick; "Near the M3".
* 3.3 Set the scale to 25 kilometres. Go to 51.0632,-1.3080. You hear: "Near South West Main Line. Winchester, Hampshire, England ..."
* 3.4 Press Right six times. Expected: "Near the M3", then five ticks.
* 3.5 Does Near change too often, or too rarely, in steps 3.2 and 3.4?

  > 

## 4. P on the M3 (P6-T22)

* 4.1 Set the scale to 1 kilometre. Go to 51.0804411,-1.2928416. You hear "On the M3. ..." as in 2.4.
* 4.2 Press P. The M3 is not the current feature yet, so P says only the area: "3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
* 4.3 Press Shift+1 for Within. Press Down until you hear "On M3", and press Enter. Press F2 to go back to the map.
* 4.4 Press P. You hear: "On the M3. Junction of M3 and Slip road, 10 metres south. Junction of M3 and Slip road, 4.8 kilometres north-east. 3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
* 4.5 Press N. You hear: "Network mode. M3, 10 metres ahead to Slip road."
* 4.6 Press P. You hear the same as in 4.4.
* 4.7 Press Up. You hear: "10 metres to junction of M3 and Slip road. Slip road ahead. M3 continues ahead."
* 4.8 Press P. You hear: "On the M3. Junction of M3 and Slip road, here. Junction of M3 and Slip road, 4.8 kilometres north-east. Hockley Cross, junction 11, exit to A3090 and B3335, 5 kilometres south. 3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
* 4.9 Possible fault: P names these junctions as network mode does, "Junction of M3 and Slip road", where a slip road only joins with no number in OpenStreetMap. Would you rather P passed over a junction like this, and named only junctions with a number or an exit, such as Hockley Cross, junction 11?

  > 

* 4.10 Possible fault: at the junction in 4.8, P gives three junctions, two north-east and south of you along the M3 and one more, as the M3's two carriageways both leave this junction. Is that useful, or would you rather hear one each way?

  > 

* 4.11 Press N to leave network mode. You hear: "Left network mode. North-fixed."

## 5. Your view

* 5.1 Is "Near" now useful as you move, as you described in DP315?

  > 

* 5.2 Anything else you noticed?

  > 
