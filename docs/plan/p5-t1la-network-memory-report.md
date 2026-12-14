# P5-T1la: the network stage's memory on England

The network stage made small enough in memory to run on England's data, 14 December 2026. What took the memory, what was changed, and the rehearsal on England. Opus.

## 1. In short

* England's network stage now runs within the 12 GB aim. In the last rehearsal it peaked at 8.8 GB and took 30 minutes, reading included. P5-T1l had estimated 25 to 30 GB, and 50 to 60 minutes.
* On Hampshire the stage alone now peaks at 827 MB, against 1,984 MB before, and takes 40 seconds instead of 108, from the same reading.
* The networks made are the same, byte for byte, as before the change: all 20 network files of Hampshire's build. England's networks, built twice, are the same, byte for byte, both times.
* The world's network stage is not rehearsed yet. It waits for your answer to DP289, which settles what the world's network holds.

## 2. Where the memory went

Measured on Hampshire, with the memory read every 50 milliseconds and the step running at each reading noted. The stage started at 320 MB.

* Making the roads and paths network: 1,100 MB above what was already held. Half of that was the links' shapes being simplified all at once, each shape made twice over, as lines in GEOS. Most of the rest was columns of numbers kept to the end of the step though used only at its start, and a table of Python pairs for the pieces joined into links.
* The ways as read: 315 MB, held as one Python record and one shape for each way.
* The feature list: 170 MB held, and more while reading it, as features.json was read whole. England's is 1 GB.
* The line-crossings stage's crossings, read whole. England's file is 554 MB, and only 5 percent of it names stop points.
* Finding features for links by nearness took 75 seconds on Hampshire, as it worked out every link's place in the shapes again for each link. On England this would have been many hours. Finding the dead ends near another link had the same fault on a smaller scale.

## 3. What was changed

All in mapdata/stages/network.py, so no earlier stage runs again because of it.

* The ways are turned into columns of numbers a reading box at a time, as they are loaded. Ways with the same tags share one set of tags. England's 5.48 million roads, streets and paths, with 39.8 million points, were held in 2.1 GB.
* The network is made a step at a time, each column let go as soon as it is used. The pieces are joined into links with compact arrays, not Python pairs. The shapes are simplified about 260,000 points at a time, and the steps' lengths a million points at a time.
* The feature list, the ways' features and the crossings are read a record at a time. Only the features the stage looks up are kept: its points', its crossings' and its ways'. Of the crossings, only bridges, tunnels, culverts and level crossings are kept.
* The layers the stage needs, such as the main roads or the counties, are read a record at a time too.
* The ways' features are kept as two columns of numbers, not as a dictionary of millions of entries.
* Tidying lets go of every link's line once the dual carriageways are paired, as merging and renumbering do not use them. On England that is about 2.5 GB.
* Finding features by nearness and finding the dead ends near a link now work out the links' places once.

A new test file, tests/mapdata/test_network_memory.py, checks that each new way of reading or holding the data gives exactly what the old way gave. That includes a network made with very small blocks, which found one fault before England was run: a single link longer than a block would have made the simplifying go round for ever.

## 4. The rehearsal on England

The network stage alone, with tools/time_stage.py, reading England's stage folders of the 5 December build and the planet file of 26 October 2026, with 3 workers.

### 4.1 First run

* 29 minutes in all. Reading the ways from the planet file, 38 reading boxes: about 4 minutes. Loading what was read, the feature list and the crossings: about 2 minutes. The roads and paths network: 11 and a half minutes. The waterways: 6 and a half minutes. The railways, coastline and the five border networks together: about 4 minutes.
* Peak memory 10.8 GB, or 11.2 GB by Windows' own record of the process's peak. A second run, step by step, put the peak at 11.7 GB, in the last step of tidying, while every link's line was still held. That was too close to 12 GB, so tidying now lets go of the lines earlier (section 3).

### 4.2 Second run, after that change

* 30 minutes in all, the computer being a little busier; the steps took about as long as in the first run.
* Peak memory 8.8 GB, against 10.8 GB in the first run. That leaves about 3 GB below the 12 GB aim.
* Every network file is the same, byte for byte, as the first run's, as are the features and relationships passed on. Only the reading boxes' own files differ, in the order the ways come from the planet file, which does not change the networks, as P5-T1l found on Hampshire.

### 4.3 What England's networks hold

From the first run:

* Roads and paths: 7,650,721 links and 6,006,012 junctions. 338,000 km of roads, 119,000 km of service roads, 362,000 km of paths. 15,615 roundabouts, 7,855 mini roundabouts, 90,692 pairs of carriageways, 790,109 merged junctions. 658,666 stop points.
* Railways: 12,185 links, 27,180 km of line, 31,179 stop points, 2,878 of them stations.
* Waterways: 376,243 links, 152,736 km, 116,482 confluences, 178,755 stop points.
* The coastline: 6,359 links, 8,616 km of coast, 74 places where a border reaches it and 211 river mouths.
* Borders: of the country, the 3 regions, 162 counties, 232 districts and 10,760 parishes. The parishes' borders are 44,734 links.
* The roads and paths file is 846 MB in the stage's folder. Hampshire's pack held its roads in about 38 percent of that file's size, so England's pack should hold about 320 MB of roads, as P5-T1l estimated. The real size comes with England's build (P5-T1m).

## 5. What is left

* The world's rehearsal waits for DP289. When you have answered it, the world's network stage is run alone on the world's data in the same way.
* England's build with the network is P5-T1m.
* Hampshire's and England's stage folders from these runs are in the data folder's tobymap\working, under hampshire-isle-of-wight-time-stage and england-time-stage. They can be deleted at any time.
