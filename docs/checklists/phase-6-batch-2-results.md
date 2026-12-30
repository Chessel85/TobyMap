# Phase 6 batch 2 checklist: at, on and near, and P on a road

* At, On and Near: what Space and each step now say first (P6-T21).
* P on a road, in network mode and after jumping to a road (P6-T22).

## How to start TobyMap
* For section 1, open a terminal in the repository folder and run:
.venv\Scripts\python.exe -m desktop
* For sections 2 to 4, close TobyMap and start it with the England pack alone:
.venv\Scripts\python.exe -m desktop --pack E:\osmdata\tobymap\output\england\england.pack

## Before you start

* Start TobyMap with the first command above.
* In the Map menu, choose Reset all settings. This puts every layer back on, and the step at 100 metres.

## What to listen for

Space and every step now start with one of three things, before the areas:

* "At" a point you are at, such as a church, within a metre of it.
> would it be more logical to be within the smallest step size of a point feature to say you are on it? 
* "On" a road, railway or river you are on.
* "Near" the most significant point or line within about a tenth of the map's width: 200 metres at a scale of 1 kilometre, 5 kilometres at 25.

## Things I already know about
You don't need to report these.

* At 25 kilometres, a village is rarely named. Rivers, railways and main roads are drawn out to 250 kilometres, villages only to 25, so the former count as more significant. If you would rather hear villages, say so in section 5.
* Rivers, railways and motorways drawn from the same scale are told apart by distance, so the nearest of them is named.
* A church is named with its kind: "At Cathedral of the Assumption, church."

## 1. Louisville (P6-T21)

* 1.1 Set the scale to 1 kilometre. Go to 38.2542,-85.7594, downtown. You hear: "Near the US 31W. Louisville, Jefferson County, Kentucky ..."
> pass. why does what gets announced depend on the step size? When I go to a step of 1km, I get a different location
* 1.2 Press Space. You hear the same again.
> pass 
* 1.3 Go to 38.25184,-85.7585174, the Cathedral of the Assumption. You hear: "At Cathedral of the Assumption, church. Louisville, Jefferson County, Kentucky ..."
> pass 
* 1.4 Set the scale to 25 kilometres. Go to 38.2542,-85.7594. You hear: "Near the I 64. Louisville, Jefferson County, Kentucky ..."
> pass 
* 1.5 Set the scale to 250 kilometres. Press Space. You hear: "Near Louisville. Kentucky ..."
> pass 
* 1.6 Set the scale to 2.5 kilometres. Go to 38.2542,-85.7594. Press Right six times, waiting for each. Expected, in order: a tick; "Aegon Plaza"; a tick; a tick; "On the KY 1020"; "Near the I 65".
> pass 
* 1.7 Does Near change too often, or too rarely, in step 1.6?
> too rarely. with my scale at 2.5km and step at 100m, I'd expect  to be near something different just about every move. But then, I don't know the area so difficult to know if I am being reasonable.
* 1.8 Set the scale to 25 kilometres. Go to 38.2542,-85.7594 again. Press Right six times. Expected: four ticks, then "Near the I 65", then a tick.
> pass 

## 2. Space in Hampshire (P6-T21)

Close TobyMap and start it with the England pack, as in "How to start TobyMap". Reset all settings again from the Map menu.

* 2.1 Set the scale to 250 metres. Go to 51.062271,-1.3064409, the church of Saint John the Baptist in Winchester. You hear: "At Saint John the Baptist, church. Residential area, Winchester, Hampshire, England ..."
> pass 
* 2.2 Set the scale to 1 kilometre. Press Space. Churches are not drawn at 1 kilometre, so you hear: "Near the River Itchen. Residential area, Winchester, Hampshire, England ..."
> pass but the change in the location list is not announced automatically which in the past we have set to happen when changing scale. So as I move between 500m and 1km scale, the difference in the location list should be announced.
* 2.3 Go to 51.0632,-1.3080, in the middle of Winchester. You hear: "On the B3330. Park, Residential area, Winchester, Hampshire, England ..."
> pass. 
* 2.4 Go to 51.0804411,-1.2928416, on the M3 north-east of Winchester. You hear: "On the M3. Itchen Valley, Winchester, South Downs National Park, Hampshire, England ..."
> pass. but when I move to 51.08134, -1.29284 I am still near the M3 yet the Nearby group in the information panel says that Easton Down is is 5 metres NW and M3 12 metres northwest. why does the M3 win out?
> And moving from "On the .." to "Near the .." are different so announce them if moving from one to the other.
* 2.5 Set the scale to 25 kilometres. Go to 51.1,-1.2, in open land. You hear: "Near the M3. Winchester, Hampshire, England ..."
> pass 
* 2.6 Open Layers with Ctrl+Shift+L and switch off Motorways and trunk roads. Close Layers. Press Space. You hear: "Near the River Itchen. Winchester, Hampshire, England ..."
> pass 
* 2.7 Switch Motorways and trunk roads back on.
> pass 
> I moved around a bit to 51.08763, -1.24375 where the nearby group tells me Avington lake is just 33metres away and M3 is 2.5km away. Yet space tells me I'm near the M3.  What's wrong with being near Avington Lake, or River Itchen which is only 120m away?

## 3. Steps in Hampshire (P6-T21)

* 3.1 Set the scale to 2.5 kilometres. Go to 51.0632,-1.3080. You hear "On the B3330. ..." as in 2.3.
> pass 
* 3.2 Press Right six times, waiting for each. Expected, in order: "Near the River Itchen"; a tick; "Residential area"; a tick; a tick; "Near the M3".
> pass 
* 3.3 Set the scale to 25 kilometres. Go to 51.0632,-1.3080. You hear: "Near South West Main Line. Winchester, Hampshire, England ..."
> pass 
* 3.4 Press Right six times. Expected: "Near the M3", then five ticks.
> pass 
* 3.5 Does Near change too often, or too rarely, in steps 3.2 and 3.4?
> too rarely 

## 4. P on the M3 (P6-T22)

* 4.1 Set the scale to 1 kilometre. Go to 51.0804411,-1.2928416. You hear "On the M3. ..." as in 2.4.
> pass. 
* 4.2 Press P. The M3 is not the current feature yet, so P says only the area: "3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
> pass but if tobymap tells me I am "On the M3" I would expect it to be the current feature.  I am on it, not near it.  
* 4.3 Press Shift+1 for Within. Press Down until you hear "On M3", and press Enter. Press F2 to go back to the map.
> pass 
* 4.4 Press P. You hear: "On the M3. Junction of M3 and Slip road, 10 metres south. Junction of M3 and Slip road, 4.8 kilometres north-east. 3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
> pass. but I should be told what the junction numbers are.  otherwise it doesn't really help me locate myself.  Oh, I suppose I might be taking the word 'junction' here to mean a motorway junction number when really it is just a place where two roads meet. but since slip roads do relate to junction numbers typically, think my point still stands.
* 4.5 Press N. You hear: "Network mode. M3, 10 metres ahead to Slip road."
> pass 
* 4.6 Press P. You hear the same as in 4.4.
> pass 
* 4.7 Press Up. You hear: "10 metres to junction of M3 and Slip road. Slip road ahead. M3 continues ahead."
> pass 
* 4.8 Press P. You hear: "On the M3. Junction of M3 and Slip road, here. Junction of M3 and Slip road, 4.8 kilometres north-east. Hockley Cross, junction 11, exit to A3090 and B3335, 5 kilometres south. 3.2 kilometres west of the centre of Itchen Valley. Nearest edge 240 metres west."
> pass 
* 4.9 Possible fault: P names these junctions as network mode does, "Junction of M3 and Slip road", where a slip road only joins with no number in OpenStreetMap. Would you rather P passed over a junction like this, and named only junctions with a number or an exit, such as Hockley Cross, junction 11?
> how come slip roads joining a motorway exist without junction numbers? 
* 4.10 Possible fault: at the junction in 4.8, P gives three junctions, two north-east and south of you along the M3 and one more, as the M3's two carriageways both leave this junction. Is that useful, or would you rather hear one each way?
> don't follow your point. it looks from your expected response to 4.8 that there are only two places mentioned on M3.
* 4.11 Press N to leave network mode. You hear: "Left network mode. North-fixed."
> pass 

## 5. Your view

* 5.1 Is "Near" now useful as you move, as you described in DP315?
I went to 19.27915, 166.71475 which Nearby says is 13km from Micronesia yet this is not announced as near.
And even when I get close to the centre of Micronesia, Micronesia is never mentioned as near.
As I approached United States from the North Atlantic, I was never told United States was near.
But then is this different to what I was asking for earlier? Was I asking to be told when near networks or points?
Going to Cornwall, with a scale of 50km it did work well.
* 5.2 Anything else you noticed?
Nothing else for now.