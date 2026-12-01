# P4-T17h: one shared border for each neighbour

Checklist 16.3: Bordering England listed about 30 ends of its border with Wales, and about as many with Scotland, where you expected one border with two ends.

## What the stretches were

They were not places where the border leaves a river or the coast. They were short stretches of border, each a few hundred metres, made in the application, not stored by the build.

* With the England pack open, England's shape comes from the England pack, simplified to 10 metres. Wales and Scotland come from the world pack, simplified to 100 metres.
* Bordering found a shared border where the two outlines run along each other exactly. Within one pack they do, because each layer is simplified as one coverage. Between the two packs they only touch at the points both kept, so the border with Wales came out as 20 short stretches, about 3 kilometres in all, and with Scotland 22.
* The stored length and share were right all along (470 and 180 kilometres), as the build measures them within one pack. Only the ends were wrong.

A second, smaller cause showed once that was fixed: where a border does leave the land and rejoin it, it was 2 stretches. England and Wales split at the salt marshes of the Dee, about 700 metres across. England and Scotland split at the tidal Tweed near Berwick, about 1.7 kilometres across. The test pack showed the same kind of break in county borders within one pack, such as Hampshire and Wiltshire, 250 metres apart, and Portsmouth and Hampshire, in 5 stretches.

## The fix

All in the core (mapcore/store/store.py); no rebuild needed.

* Both shapes are read from one pack that holds both areas. A pack holding both whole comes first, the most detailed of those, because a partial feature may be cut short at its pack's edge. For England and Wales that is the world pack.
* Stretches whose ends are under 5 kilometres apart are joined into one, when no third area of their layer is within 300 metres of either end, or on the straight way between them. So a break over water or in the shapes is joined, and Andorra still parts France from Spain.
* A short stretch under 100 metres beside a longer one is left out.
* The wording is unchanged: each end is still said as "End of the border with Wales, at the coast, Irish Sea", and so on.

## Before and after

### England and Wales

* Before: 32 ends, 3 of them at the Irish Sea and the rest with nothing said.
* After: 2 ends, at the coast, Bristol Channel, and at the coast, Irish Sea.

### England and Scotland

* Before: 41 ends, none of them at the coast.
* After: 2 ends, at the coast, Irish Sea, and at the coast, North Sea.

### Gloucestershire and Monmouthshire

* Before: "No shared border found in the map's shapes", as the two counties come from different packs.
* After: 2 ends, at the coast, Bristol Channel, and where Herefordshire meets it.

### France and Spain

* Before and after: the same. 2 stretches parted by Andorra, with 4 ends (Gulf of Lion, Andorra twice, Bay of Biscay), and the stretch with no ends round Llívia.

### Somerset and Devon

* Before and after: the same. 2 ends, where Dorset meets it, and at the coast, Bristol Channel.

### Hampshire and Wiltshire, on the England pack

* After: 2 ends, where West Berkshire meets it, and where Dorset meets it. On the test pack it had been 2 stretches.

## Tests

In tests/mapcore/test_borders_and_shores.py, each failing before the fix:

* A border between areas of two packs is read from one pack holding both.
* Hampshire and Wiltshire, and Portsmouth and Hampshire, are each one border; Wiltshire opens to its 2 ends.
* The land France and Italy both claim on Mont Blanc keeps its 3 stretches with France, as Italy is round their ends.
* Joining tries the next pair of ends when one is refused.
