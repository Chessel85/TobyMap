# Exmoor's Contains: P4-T17g

Written 1 December 2026, for your note on checklist step 16.4: Exmoor contains nothing.

## Summary

* The Exmoor you met is the mountain range, from the world pack. Its Contains was empty because the build stores what is inside what only within one pack, and Exmoor's villages, farms and streets are all in the England pack.
* Fixed in the application, with no pack rebuilt. Contains now also looks at what the other open pack holds, and decides by the shapes whether it lies wholly inside.
* Exmoor now lists 429 items at 25 kilometres, 33 of them villages. Before, it listed none.
* The same fault hid the world pack's towns and mountain ranges from the England pack's national parks. The South Downs National Park now lists Petersfield, the New Forest district lists Totton, and Exmoor National Park lists the Exmoor mountain range.
* Exmoor is not a Swiss cheese. Its stored outline has no gaps inside it, and no village lies in one.

## Why Contains was empty

* With both packs open, there are two Exmoors. The mountain range comes from the world pack. Exmoor National Park comes from the England pack.
* Contains lists what the build stored as wholly inside the current feature. Each pack is built on its own, so its relationships name only features of that pack.
* The England pack's villages are stored as inside their parishes, districts and counties, and above those, England, the United Kingdom and Europe. None of them names the Exmoor mountain range, which only the world pack holds.
* The world pack's own features on Exmoor, such as its roads and rivers, are replaced inside England by the England pack's more detailed ones. So nothing was left to list.
* The reverse happened too: the world pack's towns, peaks and mountain ranges never named an England pack area, such as a national park, a district or a parish.

## The fix

* When no pack holds both the current feature and the feature being checked, nothing stored can say whether one is inside the other. For those features only, Contains now decides by the shapes:
  * a place is inside when its position lies inside the current feature's shape;
  * a line or area is inside when its bounding box lies wholly inside the shape;
  * one whose bounding box crosses the edge is measured on its real shape, and counts as inside when 99.5 percent of it is inside, the same allowance the build uses.
* The shape of the current feature is read only where the features being checked are, from the exact pack tiles. A feature whose bounding box reaches beyond the current feature's bounding box cannot be inside it, so it is not measured. This keeps Europe from being read whole when you are on Exmoor.
* Everything else is unchanged: features one pack holds with the current feature still go by the stored relationships, the limit of 500 items still applies, nearest first within each kind, and the last line "About N more" counts the features the fix finds too.
* This is a small exception to the rule that relationships are worked out by the build (AD-8). The build cannot store them, because the world pack is built without knowing the England pack.

## The three parks, before and after

Each was timed with both packs open, at the park's own point, at 25 kilometres and then at 10 kilometres. The first time at a place is the slowest, as the pack tiles are read from disk; a second time at 25 kilometres is given as well.

### Exmoor, the mountain range (world pack)

* Before: nothing listed, at both zooms. 7.2 seconds the first time at 25 kilometres.
* After, at 25 kilometres: 429 items: 394 areas of land use, 33 villages, 1 main road and 1 park. 6.3 seconds the first time, 0.5 seconds the second.
* After, at 10 kilometres: 500 items and about 47 more: 498 areas of land use, 1 lake and 1 main road. 1.5 seconds.

### Exmoor National Park (England pack)

* Before, at 25 kilometres: 500 items and about 2,308 more, 4.1 seconds.
* After, at 25 kilometres: 500 items and about 2,311 more, now with the Exmoor mountain range and 2 towns. 3.2 seconds the first time, 0.6 seconds the second.

### The South Downs National Park (England pack)

* Before, at 25 kilometres: 500 items and about 3,901 more, 15.9 seconds the first time.
* After, at 25 kilometres: 500 items and about 3,903 more, now with 3 towns, such as Petersfield. 13.1 seconds the first time, 1.1 seconds the second.
* The slow first time was there before the fix. It is the reading of the England pack's pack tiles across the park, which is 140 kilometres long.

### The New Forest National Park (England pack)

* Before, at 25 kilometres: 500 items and about 2,892 more.
* After: the same count, 500 and about 2,892 more. 7.7 seconds the first time, 1.2 seconds the second. The New Forest district, from the same pack, now lists 6 towns, such as Totton.

### No South Downs or New Forest in the world pack

* The world pack has no mountain range or physical region called the South Downs or the New Forest. Both parks come only from the England pack, so they were never empty, but they now list the world pack's towns inside them.

## Is Exmoor a Swiss cheese?

No. I read each outline back from its exact pack tiles and looked for gaps inside it.

* The Exmoor mountain range has 2 parts, 119 square kilometres in all, and no gaps inside its outline. 60 villages lie within its bounding box: 33 inside it, and the other 27 outside its edge. None is in a gap.
* Exmoor National Park, 689 square kilometres, has 5 gaps inside its outline. Each is under 100 square metres, and each lies on the edge of a pack tile. They are where the parts stored in neighbouring pack tiles do not quite meet, not holes in the park. None of its 100 villages is in one.
* The South Downs and New Forest National Parks are the same: 5 such gaps each, all under 100 square metres, and no village in any.
* The mountain range is much smaller than the national park. It is GMBA's high moor only, 119 square kilometres against the park's 689, so villages round the edge of the moor, such as those in the valleys, are in the park but not in the range.

## Still to note

* At 10 kilometres, Exmoor lists 498 areas of land use, and no villages, because Contains lists the kinds in the order of the layers, and Land use comes before Villages. The limit of 500 is reached before the villages. This is how P4-T17a set the limit, and is unchanged here. If you would rather hear villages first, that is a change to the order, for you to decide.
* Streets are not listed at 25 kilometres, as their layer is not shown at that zoom (P4-T17a).
