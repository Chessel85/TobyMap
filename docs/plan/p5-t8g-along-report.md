# P5-T8g: England's lines along its border

DP254, from the Phase 4 tidy-up desktop checklist, step 8.2: Overlapping England said "Lines along its border 11". Does England really have 11?

## Short answer

No. Most of them only reached the coast. The rule counted England's whole outline as its border, coast included. So any river whose estuary lies within 100 metres of the coast for a kilometre was "along its border". The rule now counts only the stretch of an outline shared with another area of the same layer: for England, its borders with Wales and Scotland.

## Where the 11 came from

* The checklist used the Western Europe trial pack, which holds only larger rivers. It lists 31 rivers along England's border. The 11 you heard were those with some part in the map window.
* The England build of 5 December holds every river, and lists 133.
* The rule was: at least 1 kilometre of the river within 100 metres of the area's outline. A river crossing a border gives only about 200 metres, so it is not counted. That part worked.
* The fault was the coast. England's outline runs round its coast, and an estuary runs into the sea right beside it. The Tamar, the Mersey, the Exe and over 100 more were counted.

## The 31 in the checklist pack, checked

Each was measured on the England build's shapes, which come from OpenStreetMap: how far it runs within 100 metres of England's land border, and how far within 100 metres of its coast.

### Along the border with Wales or Scotland

These 10 stay under the new rule.

* River Wye: 38.9 kilometres along the Welsh border, below Monmouth and near Hay-on-Wye.
* River Tweed: 30.0 kilometres along the Scottish border, near Coldstream, and 4.8 more at its mouth.
* River Monnow: 29.3 kilometres along the Welsh border, north of Monmouth.
* River Dee: 24.7 kilometres along the Welsh border, near Bangor-on-Dee.
* River Teme: 21.2 kilometres along the Welsh border, near Knighton.
* River Vyrnwy: 14.4 kilometres along the Welsh border, before it meets the Severn.
* River Lugg: 6.4 kilometres along the Welsh border, near Presteigne.
* River Severn: 1.9 kilometres along the Welsh border, at the Vyrnwy's mouth.
* River Esk, the Border Esk: 1.4 kilometres along the Scottish border, and 4.3 more at its mouth in the Solway Firth.
* River Coquet: 1.4 kilometres along the Scottish border. It rises on the border in the Cheviots and runs beside it only there. This is the one case of a river that only touches the border and still passes. See "The kilometre is kept" below.

### Only reaching the coast

These 21 go. Each was counted for the length of its estuary beside the coast, from 1 to 15 kilometres.

* River Alde, River Arun, River Blackwater, River Colne, River Derwent (Cumbria), River Eden, River Esk (Whitby), River Exe, River Gipping, River Lune, River Medway, Mersey, Ouse (Sussex), the two River Stours, River Tamar, River Taw, River Torridge, River Welland, River Wyre.
* Whiteadder Water: 1.6 kilometres by the coast near Berwick, and only 100 metres by the Scottish border, so it goes too.

## The 133 in the England build

Each was measured the same way. 20 run along the land border, and the other 113 only reach the coast. Besides the 10 above, the 10 along the land border are:

* River Liddel: 17.6 kilometres along the Scottish border.
* River Sark: 12.7 kilometres along the Scottish border.
* Camlad: 8.2 kilometres, and River Ceiriog: 7.6 kilometres, along the Welsh border.
* River West Onny: 4.3, River Arrow: 2.3, Hindwell Brook: 2.2, Llangollen Canal: 2.2, Afon Tanat: 2.0 and River Morda: 1.4 kilometres along the Welsh border.

These all match the border as OpenStreetMap draws it.

## The change

In the build's relationships stage (mapdata/stages/relationships.py): a line is along an area's border only where it runs within 100 metres of a stretch of the outline that another area of the same layer shares. A country, region or county by the sea has no neighbour there, so a river at the coast is not along its border. An island county with no neighbours lists no lines along its border at all.

A new test holds it: two neighbouring areas, one river beside their shared border and one beside the coast; only the first is along.

It reaches the packs at the next build of each (P5-T1m). Nothing changes in the application.

## The kilometre is kept

The least length stays 1 kilometre. The shortest stretches left, from 1.4 to 2.3 kilometres, are real stretches of border that follow a river or canal, such as the Severn's and the Border Esk's. Raising the limit to drop the Coquet would drop those too. The Coquet is the only one that just touches the border, at its source.

## Expect in your next checklist

With the rebuilt packs, Overlapping England's "Lines along its border" should list only rivers on the borders with Wales and Scotland: about 10 in a Western Europe sized pack, and about 20 in the England pack.
