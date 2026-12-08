# P5-T1l: the Hampshire trial of the network

The Hampshire and Isle of Wight pack built with the network, 8 December 2026: what it took, what it holds, the check places, and what it says about England and the world. Opus.

## 1. In short

* The build ran cleanly in 21 minutes, with 3 workers. The network stage took 2 minutes 44 seconds, at a peak of 1,642 MB.
* The network adds 19.6 MB to the pack, 27 percent of it: 52.97 MB before, 72.65 MB now. The roads and paths are 16.6 MB of the 19.6.
* The network stage run a second time made the same files, byte for byte.
* All 11 network check places pass, and all 31 street places still pass. Two places first failed because they counted footpaths as ways. A new setting, classes, counts only the ways of the classes given. One of those two places also expected the wrong number of ways.
* England: the network would be about 435 MB, so the England pack about 1,600 MB. That is over DP285's 1,400 MB. You answered DP285 "build England regardless of size", so this is a benchmark, not a stop.
* England's memory is the real problem. Scaled from Hampshire, the network stage would need 25 to 30 GB, against the 12 GB aim and the laptop's 32 GB. A new task, P5-T1la, brings it down before England is built.
* The world: with its shapes at 2 metres, the world's network would be 2 to 3 GB, four or five times the world pack's 567 MB now. DP289 asks you how to make it smaller. The recommendation is coarser shapes and fewer rivers.

## 2. What was built

* The network stage was added to hampshire-isle-of-wight.yaml, after the corrections and before shown-from, as in the world pack. It was also added to great-britain.yaml and england.yaml, which must stay the same as the Hampshire settings, apart from the region's own lines.
* Every stage from the coverage on ran again, not only the network and the stages after it. The tile cache change of 6 December (P4-T7b) changed mapcore/packs/tiles.py, which the coverage stage's fingerprint includes. England's next build will be the same: everything from the coverage on, as P5-T1m's 4 to 7 hours already allows.
* Planet file of 26 October 2026, 3 workers. Build log kept as "hampshire-isle-of-wight build log P5-T1l.txt" in the output folder.

## 3. Time, memory and size of each new stage

### 3.1 The network stage

* Time: 2 minutes 44 seconds in the build; 3 minutes 53 seconds when run alone with tools/time_stage.py, as the computer was busier then.
* The time in parts: reading the ways again from the planet file, 44 seconds. The roads and paths network, 102 seconds. The railways, waterways, coastline and all five border networks together, about 15 seconds.
* Memory: peak 1,642 MB in the build, 1,677 MB alone. It started at 320 MB, was at 636 MB after loading what it read, and at 879 MB after loading the feature lists. The peak came while the roads and paths network was made.
* Its folder: 257 MB, of which 111 MB is the features and relationships passed on to the writing stage, and the reading boxes most of the rest. The networks themselves: 44 MB for the roads and paths, 3 MB for the waterways, under 1 MB for the rest.
* Built twice, every network file is the same, byte for byte. Only the reading boxes' own files differ, in the order the ways were read, which does not change the network.

### 3.2 The writing and checks stages

* The writing stage took 5 minutes 27 seconds, against 4 minutes 34 seconds before the network: 53 seconds more, about a fifth. Peak memory 1,169 MB.
* The checks stage took 41 seconds, and 60 seconds when run again after the check places were changed.

### 3.3 The pack

* 72.65 MB, against 52.97 MB before. The network is 19.63 MB of it.
* The network's records, by network type:
  * roads and paths: 16.59 MB, 843 records
  * waterways: 1.64 MB, 646 records
  * parish borders: 0.61 MB, 773 records
  * district borders: 0.18 MB, 335 records
  * county borders: 0.17 MB, 346 records
  * railways: 0.16 MB, 236 records
  * country borders: 0.10 MB, 217 records
  * region borders: 0.10 MB, 217 records
  * coastline: 0.08 MB, 113 records
* The roads and paths' 16.59 MB shared out by each class's share of links and shape points (half each): roads a car can use about 6.5 MB, service roads about 3.0 MB, paths about 7.0 MB.

## 4. What the network holds

### 4.1 Roads and paths

* 380,326 links and 298,185 junctions: 135,956 where three or more links meet, 98,095 dead ends and 22,411 name change points.
* By class: road 157,589 links, 14,805 km; service 70,555 links, 5,213 km; path 152,182 links, 19,021 km.
* Awkward places: 825 roundabouts made one junction each, 318 mini roundabouts, 3,839 pairs of carriageways, 39,588 merged junctions. Kept as they were: 39 rings over 120 metres across, 3 roundabouts that do not close, 1,020 merges that would make a junction over 50 metres across.
* Stop points: 32,276, of which 11,840 bus stops, 13,022 pedestrian crossings, 358 level crossings, 6,230 bridges and 821 tunnels. 4,261 were not placed, each counted with its reason.
* Cut to the coverage: 993 edge points, where travel carries on in the pack beside this one.

### 4.2 The other networks

* Railways: 307 links, 272 junctions, 1,012 km; 136 lines of two tracks paired; 114 stations, 244 level crossings.
* Waterways: 17,507 links, 18,768 junctions, 4,931 km; 6,012 confluences, 1,257 mouths.
* Coastline: 120 links, 481 km, 6 tripoints where a border reaches the coast, 30 river mouths.
* Borders: counties 216 links and 79 tripoints; districts 134 links and 29 tripoints; parishes 1,586 links and 952 tripoints; countries and regions 98 links each, all on the sea or at the edge of the pack's areas, as Hampshire has one country and one region.

## 5. The check places

tests/acceptance/network_places_hampshire.yaml now has 11 places: the 2 from P5-T1k and 9 new ones, chosen to test each network type. The new places' positions come from the build's own layers (streets, main roads, rivers, railways, counties), not from the network, so each check tests the network.

All 11 pass:

* Spring Road and Chessel Avenue in Bitterne: a merged junction, 5 road ways.
* Peartree Avenue, Bitterne Road and West End Road: a junction, 3 ways.
* The Avenue (A33) crossing Burgess Road (A35) in Bassett: a merged junction, 4 road ways.
* Portswood Road and St Denys Road in Portswood: a merged junction, 4 ways.
* The River Anton joining the River Test near Fullerton: a confluence, 3 ways.
* The River Dever joining the River Test near Wherwell: a confluence, 3 ways.
* The River Medina reaching the sea at Cowes: a mouth on the English Channel.
* The line to Fareham leaving the South West Main Line at Eastleigh: a railway junction.
* Where Hampshire, Wiltshire and Dorset meet near Martin: a county tripoint.
* Where Hampshire, Surrey and West Sussex meet near Liphook: a county tripoint.
* Where Hampshire's coast meets West Sussex's at Emsworth: a coast tripoint, 219 metres from the place given.

### 5.1 The two that failed at first

* Spring Road and Chessel Avenue: 7 ways found, 4 expected. Two of the 7 are a cycle path's links. The other 5 are roads: Peartree Avenue runs straight through the junction, so it is two ways, with Spring Road, Chessel Avenue and Little Lances Hill. OpenStreetMap's Peartree Avenue is one way from 50.9145 north, 1.3623 west, to 50.9030 north, 1.3757 west, passing this junction. P5-T1k's 4 was wrong. The place now expects 5 road ways, as DP288's answer says to follow OpenStreetMap.
* The Avenue and Burgess Road: 8 ways found, 4 expected. 4 are footpaths and paths that meet there. OpenStreetMap draws The Avenue here as one road, not two carriageways, so the 4 road ways are right.

The fix: a check place may now say classes, such as [road]. Only ways of those classes are then counted, as in network mode with paths hidden. A result now gives the ways by class where classes meet, for example "7 ways (2 path, 5 road)". The code is in mapdata/stages/checks.py, with a test on the made-up town's footpath in tests/mapdata/test_network_report.py.

### 5.2 Things noticed, to look at in network mode (P5-T2)

None of these fail a check. Each is worth a look when you try network mode on Hampshire.

* Eastleigh: the railway junction has 4 ways, three of them the South West Main Line. Its two tracks are probably not paired on one side of the junction, so network mode would offer it twice there.
* Border links have no name of their own: the areas on each side are in link_left and link_right. Network mode must say a border by its two areas. The check's text shows the links as blank for this reason.
* A third of the road junctions are dead ends (98,095), and 3,676 dead ends are within 3 metres of another link. Some are roads drawn to stop just short of the road they meet in OpenStreetMap. Network mode would say "dead end" where a road really carries on.
* 39,588 junctions were merged. That is a lot, and the merged junctions listed in the quality report are the first place to look if a junction feels wrong.
* 22 river mouths on the sea are not within 100 metres of the coast.

## 6. England

### 6.1 Size

Worked out from Hampshire in proportion to each class's kilometres. England's streets stage counted 39,833 km of main roads, 378,422 km of streets and 355,227 km of paths, against Hampshire's 1,936, 16,629 and 18,502 km. So England has about 22.5 times Hampshire's roads and service roads, and 19.2 times its paths.

* Roads a car can use: about 147 MB.
* Service roads: about 69 MB.
* Paths: about 135 MB.
* Railways, waterways, the coastline and borders: about 85 MB. That is Hampshire's 3 MB scaled by England's area, about 25 to 30 times.
* In all: about 435 MB. The England pack would go from 1,179 MB to about 1,600 MB. Without paths, about 1,470 MB; without paths and service roads, about 1,400 MB.

The design's estimate was 250 to 450 MB, so this is at the top of it. DP285's answer is to build England whatever its size, as a benchmark.

### 6.2 Time

* The network stage: reading about 15 minutes, as England's streets stage took about 17 minutes to read the same ways. Making the networks about 35 to 40 minutes, if the time grows in step with the points. About 50 to 60 minutes in all, against the design's 30 to 40.
* The writing stage: about a fifth longer, as on Hampshire. England's took 1 hour 47 minutes, so about 20 minutes more.
* The whole England build runs from the coverage on (section 2), within P5-T1m's 4 to 7 hours.

### 6.3 Memory

This is the problem. On Hampshire the network stage used about 1,360 MB above where it started, for 288,000 roads, streets and paths ways with 2.1 million points. England has 5.35 million such ways, about 19 times as many. If memory grows in step, the stage would need 25 to 30 GB: over the 12 GB aim, near the laptop's 32 GB, and likely to be stopped for low memory. The design's 2 to 3 GB estimate counted only the points as numbers. The ways as read, the feature lists (England's features.json is 910 MB of text) and the work of tidying all add to it.

So before England is built, a new task, P5-T1la, finds where the memory goes and brings the stage within 12 GB on England's data. Likely ways: make the roads network a reading box at a time and join the boxes at their edges; drop each box's ways once its points are counted; read only the features' ids and names instead of the whole feature list. It is checked by running the stage alone on England's data (a rehearsal), as with earlier new stages.

## 7. The world

The world pack's network has motorways, trunk roads, main railway lines, rivers, stations and the borders of countries and regions (DP287). From the world build's own layers:

* motorways about 995,000 km (both carriageways counted), trunk roads about 1,950,000 km
* main and high-speed railway lines about 1,250,000 km
* the rivers layer's rivers about 2,600,000 km. The network reads every waterway=river way, which is more than that.

At Hampshire's bytes per kilometre, with shapes simplified to 2 metres, the roads would be about 900 MB to 1.3 GB, the railways about 200 MB and the rivers about 900 MB or more. In all 2 to 3 GB, against the world pack's 567 MB now. The world pack is opened by everyone, also in a browser, so this is too large.

At world scale, travel is in steps of kilometres, and a shape kept to 2 metres is wasted. DP289 recommends simplifying the world's network shapes to 50 metres, a setting under network in world.yaml, and keeping only the rivers of the rivers layer (the rivers network mode can name). A rough guess with both is 200 to 350 MB. The exact figure needs the world's network stage run alone on the world's data, which is part of P5-T1m.

The world's network stage reads the whole planet file. Its memory needs the same care as England's (P5-T1la).

## 8. Changes made in this task

* mapdata/config/packs/hampshire-isle-of-wight.yaml, great-britain.yaml and england.yaml: the network stage.
* mapdata/stages/checks.py: ways counted by class; a check place's classes; the result gives the ways by class.
* tests/mapdata/test_network_report.py: a test of classes.
* tests/acceptance/network_places_hampshire.yaml: 9 new places, 2 corrected.
* docs/data-manager/configuration.md: classes in network_places.
* docs/plan/phase-5.md: P5-T1l ticked, P5-T1la added.
* docs/design/Discussion points.csv: DP289.
