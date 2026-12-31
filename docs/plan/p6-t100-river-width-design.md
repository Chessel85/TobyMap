# Rivers with width: the design (P6-T100)

30 December 2026. Requirements: DAT-1, LOC-2, NAV-5, VIS-1, INF-9, PCK-5.

This is a design, not built. It needs pack format 7. A trial has been built in format 6, on the Thames, the Severn, the Amazon and the Mississippi. What it showed is under "What the trial showed".

## The aim

A river is one thing to the user, from its source to its mouth. Near its source it is a line. Where it is wide, it has two banks and water between them. TobyMap should say you are in the river when you are, and draw its real width.

Today TobyMap has only each river's centre line. In the middle of the Thames at Westminster, "where am I" gives a borough, not the river.

## The rule: one river

Decided by the PO, 30 December 2026: as far as the user is concerned it is just one river, which is drawn differently depending on the scale. Search finds one river.

So a river is one feature, with one name and one identifier, in the Rivers layer. It has:

* its centre line, always there, from source to mouth;
* its water, bank to bank, only where it is wide enough.

It is never listed twice: not in search, Nearby, Within, Passed over, Details, a query or a report. It has one switch in the Layers list, the Rivers layer's.

## What OpenStreetMap has

* The centre line: ways tagged waterway=river. A waterway relation joins them into one river.
* The water: areas tagged natural=water with water=river, or the older waterway=riverbank.

The water is split into many areas, for three reasons:

* A way can hold at most 2,000 points. The Mississippi's water has about 443,000.
* A small area is easier to edit, and two people are less likely to change it at once.
* A stretch with islands is a multipolygon, with the islands as holes.

The waterway relation does not normally list these areas. So the build matches them to the river by its centre line, and joins them.

## What the build does

A new stage, river-areas, runs after the rivers are made. For each river:

1. Find its water: the areas tagged as a river that its centre line runs through.
2. Join them into one shape.
3. Keep the stretches at least as wide as the pack's least width. The trial used 500 metres for the World pack and 15 metres for a regional pack.
4. Take away the sea, so a tidal mouth is said once, as the sea.
5. Simplify it, to 100 metres in the World pack and 5 metres in a regional pack. Leave out the smallest parts, and fill the smallest islands.
6. Give it to the river, as its water.

Still to work out in this stage, as the trial leaves them out:

* **Locks and weirs.** Their areas have tags of their own, and leave short gaps in the river's water. Those on the centre line should be joined in.
* **Narrow stretches between wide ones.** A stretch just under the least width breaks the water. Once a river is wide enough, keep it down to a smaller width, such as half.
* **Side channels** mapped as areas apart from the centre line. These should join the river whose water they touch at both ends.
* **Two rivers meeting.** An area that two centre lines run through goes to the river with the longer line inside it.
* **Reservoirs on a river.** These stay lakes, with their own names. The river's centre line goes on through them.
* **Every river, not four.** The planet file is read once for all rivers, not river by river as the trial does.

The quality report should list, for each river, how much of its centre line is in its water, in other water, and in none.

## Pack format 7

Why the number goes up: in format 6 each layer is areas, lines or places, and every river is a line. A feature that is both changes what the records mean, and adds to them. That is the rule in `docs/developer/pack-format.md`.

What changes:

* **Pack tiles and drawing tiles: two new kinds of tile entry.** Kind 5 is the part of a river's water inside the pack tile, in compact coordinates, as kind 2 is for an area. Kind 6 is a note that the river's water covers the whole pack tile, as kind 0 is for an area. The river's centre line stays kind 3. One river can have entries of kinds 3 and 5, or 3 and 6, in one pack tile.
* **The feature record: a new field, water,** only on a river that has some. It gives the size of the water in square kilometres, and the least width it was kept from. The size is for Details, and for ordering. The least width says why the water stops.
* **The layer definitions are unchanged.** The Rivers layer is still a layer of lines.

Why new kinds, and not kinds 0 and 2: those mean "this feature is an area". Much of TobyMap treats an area differently from a line, such as its centre, its border, what it contains and its place in the World list. With kinds of its own, a river stays a line everywhere, and only the parts of TobyMap that should know about its water ask for it.

What does not change: the relationships, the crossings, the networks and the search records. They stay about the centre line. As search holds one feature, it finds one river.

TobyMap 2026.2.0 reads only format 6. So format 7 needs a new TobyMap release number, and every pack written again. It should be done with the other things on the format 7 list, line lengths, the height order of bridges and continents in search, so the packs are rebuilt once.

## What TobyMap does with it

### Where you are

* In a river's water, "where am I" and Within give the river first, then the areas as now: "River Thames, City of Westminster, England".
* This does not depend on whether the water can be seen at the scale. If the Rivers layer is on and in its scale range, and you are in the water, the river is said.
* A step into the water says the river's name once. Steps within it say nothing more about the river.
* Where the river has no water in the pack, "On" and "Near" the centre line work as now. In the water, "Near the River Thames" is not said as well.

### Moving over it

* Passed over lists a river once when a move goes from one bank to the other, however many times it meets the centre line.

### The map

* The water is filled in the sea's colour, as a lake is.
* The centre line is drawn where there is no water, and hidden under the water where there is. So at a wide scale, where the water is thinner than the line, the line must still show: the line is hidden only where the water is wider than it on the screen.
* The river's name is drawn once.

### Network mode

* It follows the centre line, exactly as now. Gaps in the water make no difference.

### Shape mode

* It follows the river's main route, as now. The raster scan could use the water where there is some, so the river's width is heard. That is later work.

### Several packs together

* As for every layer, the more detailed pack answers inside its coverage. With only the World pack, the Thames is a line for nearly all its length. With England, it has its banks.

## Left for later

* **Saying you have left the river.** The trial says it when you enter the water, but not when you leave it. The PO will come back to this (30 December 2026).
* **Streams and canals with width.** The same records would hold them. Start with rivers.

## Questions for the PO

These are in the discussion points file:

* DP342: what N does in the middle of a wide river.
* DP343: whether to say how wide the river is where you are.

## What the trial showed

Two trial packs, `trial-river-areas-england` and `trial-river-areas-world`, start from features the England and World builds had kept, along the rivers only. The water is a separate feature in the Lakes layer, so TobyMap could open them with no change. That is the trial's short cut, not this design.

* Thames: 105 areas joined. 337 of 399 kilometres of centre line are in water at least 15 metres wide. Its water is in 75 parts.
* Severn: 94 areas joined. 255 of 279 kilometres are in water at least 15 metres wide, in 46 parts.
* Amazon: 35 areas joined. 4,552 of 4,665 kilometres are in water at least 500 metres wide, in 44 parts.
* Mississippi: 169 areas joined. 2,460 of 3,920 kilometres are in water at least 500 metres wide, in 110 parts.

Kilometres of centre line include side channels that have a line of their own.

Stepping across each river with the core gave sensible widths. At Westminster, in 50 metre steps, you are in the Thames for about 250 metres.

Size: each river's water was 90 to 165 kilobytes before compression. The cost of every river in a pack has not been measured. Nor has the time to build it.

## The work, in order

1. Finish the river-areas stage, for every river. Run it alone on the features the World and England builds have kept, and measure its time and size. Choose the least widths from that.
2. Format 7: the writer, the reader, the format document and its sample packs, with line lengths and the height order of bridges.
3. The core: where you are, moving, Passed over and Details.
4. The map, on the desktop and the web.
5. Rebuild the four packs, and publish them with the TobyMap release that reads format 7.

The trial's stages, kept-features and river-areas, and its two packs' settings files stay until step 1 replaces them.
