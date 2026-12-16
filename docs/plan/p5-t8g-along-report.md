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

## P5-T13ac: near Monmouth, 16 December 2026

Your Phase 5 checklist, step 14.6: near Monmouth, at 51.83,-2.65 and Scale 100 kilometres, Overlapping England listed 7 lines along its border, and you said only 3 rivers form England's border there.

### The 7, checked against OpenStreetMap

Each was measured against England's border with Wales as OpenStreetMap draws it, the ways that the England and Wales boundaries share, read from the United Kingdom file on drive E. The length is how much of the river lies within 10 metres of that border, so it follows the border itself, not merely beside it.

* River Wye: 39.6 kilometres, below Monmouth and near Hay-on-Wye. Its stretch is in view.
* River Monnow: 23.4 kilometres, north and west of Monmouth. In view.
* Camlad: 7.3 kilometres, near Chirbury, 80 kilometres north.
* River Teme: 7.2 kilometres, near Knighton, about 60 kilometres north.
* River Lugg: 4.7 kilometres, near Presteigne, about 50 kilometres north.
* River Severn: 2.0 kilometres, where the Vyrnwy meets it, about 100 kilometres north.
* River West Onny: 1.8 kilometres, about 80 kilometres north.

So all 7 really do form part of England's border somewhere, each for well over the 1 kilometre the rule asks. None of them only crosses it or runs beside it, so the rule did not need tightening: a tighter rule would not drop any of them, and it would drop real stretches of border elsewhere.

### What was wrong

Overlapping listed a line along the border whenever any part of the line was in the map window, and said how far its nearest point was, wherever that point was. The Severn was said "14 kilometres east", near Gloucester, which is nowhere near the border; its stretch on the border is about 100 kilometres north.

### The change

* The build now keeps where each line's stretch along the border lies: points about every 500 metres along it (in mapdata/stages/relationships.py, stored as "along_at", described in docs/developer/pack-format.md).
* Overlapping lists a line along the border only when some of that stretch is in the map window, and says the distance and direction to the nearest point of the stretch, not of the whole line.

At Scale 100 kilometres a laptop's map window reaches about 100 kilometres north and south of you, so near Monmouth the stretches of the Wye and the Monnow are in view, and so, at that scale, are those of the Lugg, the Teme, the Camlad and the West Onny further north. The Severn's is at the edge of the view or beyond it, depending on the window's size. At a closer scale, such as 25 kilometres, the Wye and the Monnow are listed. This was checked on today's England pack with the stretches measured from OpenStreetMap put in by hand, as the pack itself gets them only at its next build. In that check the Severn was also listed, 26 kilometres south, because OpenStreetMap's border between England and Wales runs on down the middle of the Severn estuary. The pack's border is the land border only, as England and Wales are cut to the coast, so in the rebuilt pack the Severn's only stretch is by the Vyrnwy. If the Severn estuary was one of your 3, tell me: it is the sea in the pack, so it is said as coast, not as a border. Each item now says where the border stretch is: "River Lugg, 53 kilometres north-west, along its border".

It reaches the England pack and the world pack at their next builds (P5-T13ap): the relationships stage and those after it run again. A pack built before lists the lines as before.

### "None of them only reaches the coast"

The checklist's words meant: none of the lines listed is there only because its estuary reaches the sea, which Phase 4's rule had allowed (the Tamar, the Mersey and over 100 others). That is still true: all 20 lines England lists follow its land border with Wales or Scotland.
