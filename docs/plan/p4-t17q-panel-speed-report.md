# The Information panel's speed: P4-T17q

Written 1 December 2026, for your note in toDo.txt: Bordering on the Baltic Sea took about 10 seconds, as it lists 29,972 islands, and Ctrl+S took as long again. With it, two slow groups from earlier tasks: hierarchy Down from a county (P4-T17a), and Contains on the South Downs and the New Forest National Parks (P4-T17g).

## Summary

* Bordering on the Baltic Sea: 26 seconds the first time, before, and 16 the second. Now 0.9 seconds and 0.5. Ctrl+S on it takes two thousandths of a second, and the tree now has 500 islands to put in order, not 29,972.
* Contains on the South Downs National Park at 25 kilometres: 10 seconds, before. Now 1.5 seconds the first time and 0.3 the second. The New Forest National Park: 8.2 seconds, now 1.3.
* Down from Somerset: 4.8 seconds the first time, before. Now 2.3 seconds, and 0.7 the second time.
* Every group at every place below now takes under 1 second the second time, but Within, Nearby and Passed over on the Baltic Sea at 1,000 kilometres. The first time, every group takes under 1.5 seconds but two: that one, and Contains on the South Downs at 100 kilometres. They, and Down, are under "Still slow".
* Nothing listed has changed, but in two ways, both below: a Shores heading now lists at most 500 items, the nearest, with a last line counting the rest; and Contains' last line, "About N more", now counts a little fewer.

## How it was timed

* The world and England packs together, from E:\osmdata\tobymap\output\two-packs; the world pack alone for the Baltic Sea.
* At each place: a jump to the feature, as hierarchy mode makes, zoomed to fit it, and at 25 kilometres for the parks and Somerset. The map was drawn once first, as it is when you arrive.
* "First time" is the first time the group is made at that place, with the pack tiles read from disk. "Second time" is the group made again at the same place.
* Before and after were timed in the same way, one after the other, on the same laptop. Times vary by a few tenths of a second from run to run.

## What made each group slow

### Bordering on the Baltic Sea

* The Baltic's Shores lists every island round it, 29,972 of them. Each island's feature record was read, and each was measured to its nearest point on its exact shape, one at a time: 26 seconds.
* Ctrl+S itself sorted the items in a fiftieth of a second. What took as long again was the tree: every one of the 29,972 lines in the panel was written again in its new order.

### Contains on the national parks

* Most of the time went on the last line, "About 3,903 more not listed". To count them, the relationships of each of those thousands of features were read, one group of feature records at a time.
* The rest went on reading the relationships of every candidate, even those outside the park. A national park is long and narrow, so thousands of features lie inside its bounding box but outside the park.

### Down from Somerset

* Down lists every visible feature inside Somerset, with no limit: some 2,000. The relationships of every candidate were read, though the England pack stores what Somerset holds in one record.
* Each of those 2,000 is also measured to its nearest point. That is most of the time left.

## What changed

### Bordering

* Each Shores heading lists at most 500 items: those whose bounding boxes come nearest to where you are, in the order they were before, longest shore first. Their bounding boxes come from the feature table, so no other island's record is read.
* A last line under the heading says how many are left out: "29,472 more, farther away, not listed." Like Contains' last line, it is not a feature.
* The heading counts the items listed: "Shores, Islands 500".
* Ctrl+S sorts the items under a heading and keeps that last line last.
* Only the Shores headings are limited. The neighbours and the Coast heading are as before.

### Contains and Down

* For an area whose contents a pack stores (continents, countries, regions and counties), that one record is read first. A feature it does not list is passed over with no record or relationships read. An area or a place it does list as inside, and not as the same land, is taken as inside with no relationships of its own read. A line is still checked by its relationships, as a line stored there may only cross the area.
* England's stored contents hold 6.3 million features and take 3 seconds to read, which is longer than they save, so an area holding more than 500,000 is not read this way.
* For any other area, such as a national park, at 100 kilometres or closer: a feature whose bounding box does not meet the area's shape at all is passed over before its relationships are read.
* Contains' last line counts the features left out by their bounding boxes: one whose bounding box lies wholly inside the area's shape is counted. One whose bounding box crosses the area's edge is not counted, so the count is a little lower than before. It was always "about".
* A feature's place in a pack's feature table, once found, is kept, so a long list is not searched for again for each thing asked of it.

## Before and after, place by place

### Baltic Sea, world pack, 1,000 kilometres

* Bordering: 26.4 seconds first time, 16.2 second time, before. After: 0.9 and 0.5.
* Ctrl+S on Bordering: 0.03 seconds in the application, but the tree rewrote 29,972 lines. After: 0.002 seconds, and 500 lines under Islands.
* Contains: 0.6 and 0.1, before. After: 0.4 and 0.1.
* Overlapping: 0.2 and 0.1, before and after.
* Within, Nearby and Passed over together: 2.7 and 1.2, before. After: 2.4 and 1.4. Unchanged: see "Still slow".

### Somerset, 100 kilometres, its fitted zoom

* Contains: 1.9 and 0.3, before. After: 1.0 and 0.2.
* Bordering: 0.1, Overlapping: under 0.1, before and after.
* Within, Nearby and Passed over: 0.7 and 0.6, before and after.

### Somerset, 25 kilometres

* Contains: 1.3 and 0.3, before. After: 0.8 and 0.3.
* Bordering 0.2, Overlapping under 0.1, Within, Nearby and Passed over 0.2, before and after.

### Down from Somerset, 100 kilometres

* Before: 4.8 seconds first time, 0.7 second time.
* After: 2.3 and 0.7. The same lines, with the same counts.

### South Downs National Park, 25 kilometres

* Contains: 10.0 and 0.9, before. After: 1.5 and 0.3.
* Bordering under 0.1, Overlapping 0.2, Within, Nearby and Passed over 0.3, before and after.

### South Downs National Park, 100 kilometres, its fitted zoom

* Contains: 5.9 and 0.3, before. After: 2.2 and 0.3.
* Within, Nearby and Passed over: 1.0 and 0.8, before and after.
* Bordering and Overlapping: 0.1 or less, before and after.

### New Forest National Park, 25 kilometres

* Contains: 8.2 and 0.7, before. After: 1.3 and 0.3.
* Bordering, Overlapping, Within, Nearby and Passed over: 0.3 or less, before and after.

### England, 500 kilometres

* Contains: 1.6 and 0.05, before. After: 1.2 and 0.03.
* Overlapping: 0.5 and 0.2, before. After: 0.3 and 0.1.
* Bordering 0.1, Within, Nearby and Passed over 0.3, before and after.

### Asia, 10,000 kilometres

* Contains: 1.9 and 0.2, before. After: 0.5 and 0.2.
* Within, Nearby and Passed over: 0.7 and 0.2, before and after.
* Bordering 0.3, Overlapping 0.2, before and after.

## The same items, checked

At each place above, every item of Bordering, Contains and Overlapping, in each of the four orders, and Down's lines and features, were written out before and after and compared.

* Somerset, England, Asia: the same, item for item.
* The South Downs and the New Forest: the same 500 items in the same order. Only the last line changed: "About 3,903 more" is now "About 3,641 more", and the New Forest's "About 2,892 more" is now "About 2,422 more".
* The Baltic Sea: the same neighbours and coast. The Shores, Islands heading has its 500 nearest and the last line.

## Still slow

### Down from a county, the first time

* Down from Somerset still takes 2.3 seconds the first time. Most of it is measuring each of some 1,700 features to its nearest point, as Down lists each with its distance.
* It could take about 0.7 seconds: a feature whose bounding box lies wholly within the view need not be measured to be counted, only when its kind is chosen. I tried this, and it changed the counts. "Motorways and trunk roads: 9 shown at this zoom, 19 in all" became "19". All 19 are in view, but 10 of them, such as Keyford Roundabout near Yeovil, are never found by the quicker measuring, which uses a drawing level's shapes, so they are left out. Measured on their exact shapes, they are found. That is a fault in the measuring, and it hides features from Contains and Down too.
* As you asked that the speed work should not change what is listed, I left this out. Fixing the measuring first, so such a feature is measured on its exact shape, would then allow the quicker Down. I recommend both, as one task.

### The South Downs at their fitted zoom, the first time

* Contains takes 2.2 seconds at 100 kilometres, the first time; 0.3 after. The time is reading the relationships of some 900 candidates, each in a group of records of its own, and the park's exact shape across the view. The pack does not store what a national park holds, as it does for a county; storing it, in a build, would make it as quick as Somerset.

### Nearby at a wide zoom

* Within, Nearby and Passed over together take 2.4 seconds the first time on the Baltic Sea at 1,000 kilometres, and 1.4 after. It is Nearby, measuring the nearest countries and seas on drawing tiles across 1,000 kilometres. This was not part of this task and is unchanged; a coarser drawing level for far features, as Contains uses, would speed it.

## Contains on the South Downs at 10 kilometres: villages after land use

You asked me only to note this, as it is your decision.

* Contains lists its kinds in the layer order, and each kind nearest first, until 500 items. Land use comes before villages in the layer order, so at 10 kilometres on the South Downs 500 areas of land use fill the list before any village is reached.
* What would fix it, three ways:
  * A limit for each kind, as Shores now has: each heading lists at most a number of its nearest, such as 50, with its own last line, "About 1,200 more". Every kind with something inside is then heard. This is the one I recommend, as it also answers part of your note on Somerset's 17,000 places to live, in informationPanelReview.txt.
  * A share of the 500 for each kind, the rest going to the kinds with more.
  * Land use moved to the end of Contains' order, so villages and towns come first. Simple, but another large kind would fill the list in the same way.

## Files changed

* mapcore/session.py: Bordering's Shores limit and last line; Ctrl+S keeps a last line last; Contains and Down use what a pack stores, and pass over bounding boxes outside the area.
* mapcore/store/store.py: the nearest bounding boxes, what an area holds as sorted numbers, the bounding boxes outside an area's shape, and the last line counted by bounding boxes.
* mapcore/packs/pack.py: what an area holds as sorted numbers; a feature's number kept once found.
* mapcore/layers/visible.py: Contains' candidates come with their layers from the feature table.
* mapcore/describe/templates.yaml: the new last line, "{count} more, farther away, not listed."
* tests/mapcore/test_panel_speed.py: new tests that hold the same items and order, and the new limit.
