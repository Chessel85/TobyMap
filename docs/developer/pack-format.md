# Pack format specification

Version 5, 27 November 2026 (P4-T3f). Version 4 was 13 November 2026 (P3-T2b), version 3 was 5 November 2026 (P2-T10a), and version 2 3 November 2026 (P1-T2). The code is in `mapcore/packs`. Requirements: PCK-5, DAT-9, NFR-4, DMT-1, and the format for PCK-1. Decisions: AD-5, AD-17, architecture sections 6.1 to 6.4 and 6.9.

Words follow the glossary: pack, record, directory, manifest, feature record, pack tile, drawing tile, tile entry, covered note, compact coordinates, check number and checksum.

## Format numbers

Every pack's header holds a format number.

* Format 1 was the spike S2 pack. It was dropped on 3 November at the PO's request, and nothing reads it: a file with format 1 is not a TobyMap pack. The spike S2 stages now write the current format.
* Format 2 was Phase 1's format. The Phase 1 plan calls it "pack format version 1"; it kept the number 2 so that an old spike pack left in a folder is never mistaken for it.
* Format 3 is format 2 with two more kinds of tile entry, for lines and points (P2-T10a).
* Format 4 is format 3 with facts in the feature records: each feature's facts from Wikidata, with their sources and dates, and its Wikipedia article (P3-T2b); disputed areas' claimants and the source's view (P3-T2c); and each feature's relationships, in records of their own (P3-T3e). * Format 5 is the format described here. It is format 4 with the compact feature table, the records table and table/... (P4-T3f, DP225). The writer writes format 5; `PackWriter(target, format=4)` writes format 4, without the table, only for tests of older packs. The reader reads formats 2 to 4 as well, since they are format 5 packs without what it added, so every pack built before still opens: the application then makes the feature table from the feature records, as before.
* A number above 5 is refused with packs.newer_format.

## The file

A pack is one file, in three parts:

1. the header, 40 bytes;
2. the records, one after another, each compressed on its own with zlib at level 9;
3. the directory, also compressed with zlib.

All numbers are little-endian.

### The header

In order:

* 8 bytes: the letters TOBYPACK.
* uint16: the format number, 3.
* uint16: flags, 0. No flags are defined yet.
* uint32: reserved, 0.
* uint64: where the directory starts, counted from the start of the file.
* uint64: the directory's stored length in bytes.
* uint32: the directory's check number.
* uint32: the header's check number, over the 36 bytes before it.

A reader reads the header first, then the directory, then only the records it needs. Opening a pack takes four reads: the header, the directory, the manifest and the layer definitions.

### Check numbers

A check number is the CRC-32 (zlib.crc32) of a record's stored bytes, that is, after compression. The reader compares it before decompressing. A mismatch, a record that runs past the end of the file, or one that will not decompress, raises `DamagedRecord`, whose message is packs.damaged_record and names the record. The rest of the pack can still be read (NFR-4). `Pack.check()` reads every record and lists the damaged ones.

If the header, the directory, the manifest or the layer definitions are damaged, the pack cannot be used at all, and opening it raises `DamagedPack`, with the message packs.damaged_pack.

### The directory

zlib-compressed JSON:

* `{"records": {name: [start, stored length, check number], ...}}`

The names are sorted. Every JSON text in a pack is written with sorted keys, no spaces, UTF-8 not escaped, and no NaN or infinity, so the same content always gives the same bytes.

## The records

### manifest

JSON. The builder gives:

* name: the pack's name, such as base-lite.
* version: the pack's own version, a string.
* coverage: where the pack covers in detail (AD-14). For a world pack, `{"kind": "world"}`. For a regional pack, such as Great Britain, its coverage: the covered pack tiles, where it answers for its layers instead of the world pack (P4-T1a, design docs/plan/p4-t1-design.md 2.3). The regional form, given by the build's coverage stage and checked by the writer:
  * kind: "region".
  * region: the region's name, such as "great-britain".
  * tile_level: the tile level of the covered pack tiles, such as 12 (about 6 by 5 kilometres in Great Britain).
  * tiles: each covered pack tile as "level/x/y", in the grid of the tile/L/X/Y records, sorted by level, then x, then y. Four covered pack tiles that make one at the level above are written as that one, up to tile level 6, so a tile's level is from 6 (or the tile level, if lower) to tile_level, and no tile is inside another. A point is covered when the pack tile holding it, at one of those levels, is listed: at most seven lookups.
  * layers: the layers the regional pack answers for inside its coverage, every layer it holds features of. For any other layer, such as the continents, the world pack answers everywhere.
  * draw_below_km: the regional pack draws only views narrower than this many kilometres; at wider views the world pack draws alone.

  For example: `{"kind": "region", "region": "great-britain", "tile_level": 12, "tiles": ["8/127/203", "12/2034/3271"], "layers": ["countries", "regions", "counties", "streets"], "draw_below_km": 250}`. A trial pack built from a box with no coverage stage, such as trial-western-europe, keeps `{"kind": "region"}` with nothing else: it is not a regional pack, and has no covered pack tiles.
* app_versions: `{"from": "0.1.0"}`, and optionally `"before": "0.3.0"`. The application opens the pack if its own version is at least "from" and less than "before". Versions are dotted numbers, compared number by number, with missing numbers counted as 0.
* sources: a list, at least one, each with name, licence and date (YYYY-MM-DD), and anything else useful, such as a web address.
* drawing_levels: a list, each with id (a whole number), tile_level (the tile level of its drawing tiles), and anything else the drawing code needs, such as the zooms it serves.

The writer adds, and refuses a builder that sets them itself:

* format: 4.
* built: the latest of the sources' dates. Never the clock, so a rebuild gives the same bytes (DMT-1).
* layers: the layers' identifiers, in order.
* tile_levels: the tile levels at which pack tiles of exact shapes are stored, ascending.
* coordinates: `{"encoding": "compact", "scale": 10000000}`.
* features: `{"count": N, "groups": G, "group_starts": [...]}`, described under feature records.
* limits: `{"entry_points": 4000, "tile_points": 20000}`.
* network (P5-T1i, only in a pack with a network): `{"version": 1}`, the version of the network records, so a pack with a network is told from one without before any network record is read. An application reads a network of its own version or earlier; a later one is read as none.

### attribution

UTF-8 text crediting every source as its licence requires, including "© OpenStreetMap contributors" (DAT-9). It cannot be empty.

### licence

UTF-8 text: the ODbL notice (ODbL section 4.3), `mapcore.packs.pack.ODBL_NOTICE` unless the builder gives another.

### layers

JSON list of layer definitions (SCP-7), in display order. Every feature's layer must be one of them. Each has:

* id and name: always.
* rank: what the build ordered areas by (LOC-2).
* group, geometry, switched_on, min_zoom_m, max_zoom_m, min_size, crossing_earcon and sound: from P2-T3, when the layer file gives them. Their meaning is in docs/data-manager/configuration.md, under layers.

A reader uses defaults for any field left out (mapcore/layers/catalogue.py): no group, area, on, every zoom, 0.02, and no sounds. So a pack built before P2-T3, whose definitions have only id and name, still works, and the format number did not change. The user's own changes are not in the pack: they are kept with the settings, by layer id, so they survive a pack being built again.

### features/G

The feature records, in groups. There are G groups, where G is the number of feature records divided by 256, rounded up, and at least 1.

* A feature record's group is the CRC-32 of its identifier, as UTF-8, modulo G.
* The records are sorted by group, then by identifier, and numbered from 0 in that order. The number is the feature number, which tile entries use.
* Record features/G holds group G's feature records, in order, as a JSON list. A group with no records has no record.
* manifest features.group_starts gives the feature number of each group's first record. An empty group's start is the next group's.

So both lookups take at most one read:

* by feature number: the last group whose start is at most the number;
* by identifier: the group from the CRC-32, then a search of that group.

Each feature record holds, in Phase 1 (architecture 6.4):

* id: the canonical identifier, such as osm:r62149 (AD-13).
* source: where it comes from, such as osm.
* layer: a layer id.
* type: its type in plain words, such as "county".
* names: "en", the English name, and "local", the name in the place's own language, only where it differs, such as `{"en": "Germany", "local": "Deutschland"}`. Where OpenStreetMap has no English name, "en" holds the local name (DP172). The setting "Names" chooses which is said (mapcore/names.py, P3-T12a).
* rank: a whole number used to order "where am I" (LOC-2).
* area_km2: its area on the ellipsoid.
* bbox: west, south, east, north. West is greater than east when the box crosses the 180 degree line, as for Fiji (AD-17).
* width_km: its width, for the size rule (NAV-13).
* shown_from_km (optional, P4-T17bh, DP237): for a point or a line, its shown from scale in kilometres, the widest scale at which the application shows it, from the build's shown-from stage. Rounded up to a whole metre, so 100 yards is 0.092. A record without it is shown at every scale, as in a pack written before.
* colour: its colour number (AD-19).
* point: longitude and latitude of a point on its land. For an area, its centre (AD-21, P6-T13): the centroid of its largest part; where that is outside the part, its named centre, else its admin centre, if inside the area; else the centroid, outside it.
* named_centre and admin_centre (optional, P6-T13, DP313): an area's OpenStreetMap "label" and "admin_centre" members, each `{"point": [lon, lat], "name": ...}`, name null where OpenStreetMap gives none. Details says them. A pack written before has neither, and Details leaves them out.
* centre_from (optional, P6-T13): only on an area whose centroid is outside its largest part, which rule gave its centre: "named centre", "admin centre", "nearest inside, outside too" (the named or admin centre is outside the area too, so the nearest point inside is used, DP330) or "nearest inside" (it has neither). Read by the quality report. Packs written before DP330 say "outside too" or "neither" instead, and kept the centroid, outside the area.
* centroid (optional, DP330): only beside centre_from, the centroid of the largest part, `[lon, lat]`, outside the area. The quality report measures how far the centre is from it.
* parents: the identifiers of the areas that contain it.

The writer refuses a feature record that lacks any of these, or an identifier given twice. More fields may be added; readers ignore those they don't know.

Optional fields:

* disputed: true for an area that OSM holds twice in one layer, one copy for each side of a dispute, such as Sevastopol (DP104, architecture 6.12). Only one copy is in the pack.
* also_held_as: with disputed, the other copy's details: id, name, name_en and country_code, the ISO 3166-1 code its own ISO 3166-2 code names, such as UA. The details of the area describe the dispute from these (ANN-6).
* tier: for an area of the countries, regions and counties layers, where it sits in its country's government, one of the manifest's tiers, such as constituent_country for England (P3-T17, DP165). Given by the writing stage from mapdata/config/tiers.yaml. Details says it with the area above it, "constituent country of the United Kingdom". A pack written before P3-T17 has none, and Details then says the layer's word.

* facts: from format 4, the feature's facts from Wikidata (P3-T2b, DAT-7, INF-1), by name: population, area_km2, capital, elevation_m, length_km and official_name. Each is an object with value; source, "Wikidata"; fetched, the date it was fetched, YYYY-MM-DD; and date, the fact's own date where Wikidata gives one, cut to its precision, so "2020", "2020-03" or "2020-03-01". A capital's value is a list of names, with wikidata, the list of their Wikidata items. Details says each fact with its source and date. A feature with no facts has no field.
* wikipedia: from format 4, the title of the feature's English Wikipedia article, such as "Rhine". Only the title is stored; the article is opened in the browser, so none of Wikipedia's text is in the pack.
* wikidata: the feature's Wikidata item, such as Q584, from OpenStreetMap's wikidata tag, given by hand, or matched by name and place (P3-T2a).

* claimants: from format 4, for disputed land two countries both hold, such as Crimea, the two countries' identifiers, in the order of their names, with equal credit (P3-T2c, DP119).
* dispute: from format 4, for an area inside one of Natural Earth's disputed areas: name, Natural Earth's name for that area; source, "Natural Earth"; and view, its note in full words, such as "Administered by Russia. Claimed by Ukraine." (ANN-6, DAT-8).
* local_lang: the language of the local name, as a code such as "de", where the build can tell it from OpenStreetMap's tags (P3-T12b, mapcore.names.language_of_name). The web version marks the name with it. A record with none is not marked. Optional, so the format number did not change.
* tier_name: from format 4, what the area's tier is called in its country, such as "state", from the tiers record's names (DP181). Details says it in place of the tier's word.
* partial: true when the pack holds only part of the feature, because a regional pack's coverage cut it, such as the United Kingdom in the Great Britain pack (without Northern Ireland), the North Atlantic Ocean, or a street leaving the coverage. A feature is partial when the cut leaves less than 99.9 percent of its area, or of its length (P4-T1a). A feature the pack holds whole has no field. Optional, so the format number did not change.
* aliases: the feature's own identifiers in the regional pack's sources, when the build's match stage gave it the world pack's identifier, such as a lake read under a different way (P4-T1h). A list of identifiers. A feature with none has no field. Optional, so the format number did not change.
* part_of: for a part of a street whose parts are in two layers, such as a road that ends as a track, the identifier of the part with the smallest way, the same for all the street's parts (P4-T17c, the osm-streets stage). Each part keeps its own layer and type. Nearby, search and Passed over list the street once, by this identifier. A feature with none has no field, and an older pack is read without it, each feature listed by its own identifier. Optional, so the format number did not change.
* meets: with part_of, where the part meets the street's other parts, a list of [longitude, latitude] points on its own line, for network mode (Phase 5). Optional, so the format number did not change.
* street_names: for a main road joined by its number, the names of the streets it runs along that are not already in its name, most ways first, such as ["Jewry Street", "High Street"] for the B3040 in Winchester (P4-T17d, the osm-streets stage). The search index files the road under each, so it is found by them. Optional, so the format number did not change.

The manifest may also have:

* islands_in_water: true for a pack whose writing stage stored islands' shores on lakes ("lake_shore") and counted each water's islands in its "held" and "counts" (P3-T32g). A pack without it has the water's islands worked out when they are first asked for. Optional, so the format number did not change.
* tiers: the tiers, highest first, such as `["country", "constituent_country", "region", "county"]` (P3-T17). "Where am I" orders the areas at a point by rank, then by this list, the lowest tier first, then the smallest. Optional, so the format number did not change.

### relations/G

From format 4 (P3-T3e, architecture 6.5): the relationships of group G's feature records, the same groups as features/G, as a JSON object by identifier, holding only the features that have any. A group with none has no record, so finding a feature's relationships takes at most one read. Each feature's object may have:

* in: the areas that hold it fully, from every layer, smallest first: its parents and their parents.
* same: areas that are the same land, each inside the other (DP71).
* overlaps: for an area, the areas that overlap it with neither holding the other, each as [id, the share of this area covered, the share of the other covered], the largest share first (INF-5).
* partly: for a line or a place, the areas it is partly inside, each as [id, share].
* next: areas of its layer that share a border with it, each as [id, km], the longest border first (INF-2).
* near: areas of its layer within the build's near_km that share no border, each as [id, km].
* crosses: for a line, the areas it passes through, in order from its start (INF-6).
* crossed_by and along: for an area, the lines crossing it, and those along its border.
* water_in: for a water area, the water area of a lower rank that holds most of it (DAT-4).
* counts: for an area, how many features of each layer are inside it, fully or partly, by layer id. Ctrl+Shift+F says these.
* held: from 20 November 2026 (item 4a of the plan 2 ledger), for an area with counts, how many features of each layer are wholly inside it, those whose "in" holds it, by layer id; an empty object where none are. Made by the writing stage after each condominium is put inside its owners. Hierarchy mode's Down says these as "in all", as it lists only what is wholly inside (P3-T29c). A pack without it says its counts there, as before.
* coast: from 17 November 2026 (P3-T24e, DP200), for a country, region, county or island, the oceans and seas it touches, each as [id, km of coast], the longest first.
* shores: for an ocean, sea or lake, the countries, regions and counties round it, each as [id, km of shore], the longest first. A sea's shore is the land's coast; a lake's is its outline inside each area, as a lake lies on the land.
* lake_shore: from 20 November 2026 (P3-T32g), for an island, the lakes it lies in, each as [id, km of shore], counting its outline within 150 metres of the lake, as the two outlines are simplified separately. The island is also added to the lake's "shores". An island is in an ocean, sea or lake when at least half its outline is shore on it (`mapcore/store/contents.py`, `waters_round`), as an island is a hole in the water and never inside it whole.
* outline_km: for an area, its whole outline in km, land border and coast together, leaving out the cut along the 180 degree line (P3-T24f, DP201).
* crossed_at: for a country, region or county, each line that crosses its border, as [line id, [[lat, lon], ...]], the points where it crosses, to 5 decimal places (P3-T24f, DP201).
* along_at: from 16 December 2026 (P5-T13ac), for a country, region or county with lines in "along", where each runs along its border, as [line id, [[lat, lon], ...]]: points about every 500 metres along the stretch within 100 metres of a border shared with another area of its layer, both ends of each part included, to 5 decimal places. Overlapping lists a line along the border only where some of these points are in the map window, and says it at the nearest of them. Optional, so the format number did not change; a pack without it lists the line by its shape, as before.
* coast_stretches: from 20 November 2026 (P3-T30b, INF-2), made by the coast-stretches stage, for a country, region, county or island with at least one stretch of coast of 1 km or more: an object with stretches and islands_km. Optional, so the format number did not change; a pack without it says Bordering's Coast heading as before, its waters.
  * stretches: the stretches of coast of 1 km or more, west to east by their west end. A stretch of coast is a length of the coast between two neighbours, with an end at each; a neighbour's sliver on the shore, under 0.05 square kilometres, counts as sea, and a break under 100 metres is joined over. Each is an object:
    * km: its length over the Earth.
    * ends: its west end, then its east end, each [lon, lat, the id of the area of its layer that meets it there, or null], to 5 decimal places.
    * half: [lon, lat], its point half way along. Enter on its item goes there.
    * water: the id of the sea it lies on, the most detailed water of the area's "coast" along most of it, or null.
    * line: the stretch simplified to 200 metres, for the application to find its nearest point to you: a flat list of whole numbers, the first point's longitude and latitude, then the step to each next point, all in 1/10,000 degree (about 11 metres). `mapcore.packs.coords.decode_stretch` reads it.
  * islands_km: the length of its coast round islands, with no ends. Stretches under 1 km are not stored, but count in the Coast heading's whole length, which is its "coast".
  The Western Europe trial of 20 November 2026 stores 1,585 stretches for 1,029 areas: 1.5 MB as JSON, 0.57 MB compressed; the world should be about 6 to 10 MB compressed.
* partly_by: for an area with crossed_by or crossed_at, the lines partly inside it: those crossing it, less those wholly inside it. An empty list where every crossing line is wholly inside. A pack without it is read the old way (item 4b of the plan 2 ledger, INF-5).

`Pack.relationships(identifier)` returns the object, or an empty one for a feature with none or a pack written before format 4.

### tree and holds/G

From 17 November 2026, in format 4 (P3-T20c, DP194): what is inside each area, so the world tree and browsing by category read a few records instead of every feature record. Both are optional, so the format number did not change. A pack without them works as before: the application works them out from the feature records. The rules are in `mapcore/store/contents.py`, used by both the build and the application.

* Record tree: JSON, `{"children": {parent: [ids]}, "names": {id: {"id", "names", "local_lang"}}}`. The parents are "world", "special:disputed", "special:unclaimed" and areas of the continents, countries, regions and counties layers; each list of children is sorted by identifier. "names" holds, for each child, what says its name.
* Record holds/G: in the feature records' groups, a JSON object by the identifier of an area of the continents, countries, regions and counties layers, of `{layer: [[steps], [steps]]}`: first, the feature numbers of every feature of that layer inside the area fully or partly, the same land, or crossing it; second, those of them only partly inside it, partly inside or overlapping, not inside whole or the same land, which are said as "partly in" (P3-T25b). Each list is ascending, stored as the first number and then each step from the one before. A group with no such areas has no record.

`Pack.has_contents` says whether a pack has them, `Pack.tree()` gives the tree record, and `Pack.holds(identifier)` gives an area's feature numbers by layer, with the set of those only partly inside.

### crossings/G

From 4 December 2026 (P4-T17au, DP240): where each line is crossed by another, for Crossed by. Optional, so the format number did not change; a pack without it lists no Crossed by. Written by the writing stage from the line-crossings stage's points, the crossings only, not the joinings.

* Record crossings/G: in the feature records' groups, a JSON object by the identifier of a line, of a list of crossings, each `[the other line's identifier, longitude, latitude, kind, by]`. kind is "bridge", "tunnel", "culvert", "ford", "level crossing" or null where OpenStreetMap gives none, for a crossing; or, for a joining, "junction", "flows into", or "meets" where one line ends on the other with no kind given (the PO, 11 December 2026; a pack written before holds no joinings). by is 1 when this line is the one on the bridge, in the tunnel or culvert, or flowing into the other, 2 when the other line is, else 0. Each crossing is stored under both its lines. A group with no such lines has no record.

`Pack.crossings(identifier)` gives a line's list, empty for one with none.

### network and network/T/X/Y

From 8 December 2026 (P5-T1i, design docs/plan/p5-t1-design.md section 6): the network, for network mode (NAV-5, NAV-6). Optional, so the format number did not change; a pack without it opens, and network mode says "No network here." Written by the writing stage from the network stage's files; the encoding and the reader are in `mapcore/packs/network.py`.

The network stage builds each network type: roads (roads, service roads and paths, each link with its class), railways, waterways, coast, and borders-L for each administrative layer L the pack holds (borders-countries, borders-counties and so on). Each is cut into network records, one for each pack tile at the network's tile level that has anything of it: 13 (about 3 by 2.4 kilometres in England) unless the write stage's setting network_tile_level says otherwise, 10 in the world pack.

* Record network: JSON, `{"version": 1, "tile_level": 13, "types": {T: {"junctions", "links", "stop_points", "records", "kinds", "classes", "junction_kinds", "stop_categories", "flags"}}}`. The counts are of the whole network type. The lists give the words the records' numbers stand for: a link's kind is a place in "kinds" (its highway, railway or waterway value), its class a place in "classes" (road, service, path, railway, waterway, coast, border), a junction's kind a place in "junction_kinds" (junction, dead end, name change point, edge point, roundabout, mini roundabout, merged, confluence, mouth, tripoint), a stop point's category a place in "stop_categories" (bus stop, pedestrian crossing, level crossing, station, bridge, tunnel, culvert), and "flags" gives each flag's bit (one way forwards 1, one way backwards 2, part of a roundabout 4, flows 8, runs off the coverage 16).
* Record network/T/X/Y: network type T in pack tile X, Y at the network's tile level. Which exist is read from the directory; no list is stored.

Junctions and links are numbered from 1 within a network type, the same numbers in every record. A junction's pack tile is worked out from its position in whole ten-millionths of a degree, in whole numbers: column (x + 1,800,000,000) × 2^level ÷ 3,600,000,000 and row (y + 900,000,000) × 2^level ÷ 1,800,000,000, rounded down (`network.tile_of_units`), so the writer and reader always agree.

A network/T/X/Y record is: 4 bytes, the length of a JSON head, little-endian; the head; then the columns the head lists, one after another. The head is `{"junctions", "links", "passing", "stop_points", "names": [words], "features": [identifiers], "columns": [[name, type, length]]}`. Each column's type is a NumPy type string: "u1", "<i2", "<u2", "<i4" or "<u4". Every number is little-endian, and a column of numbers of more than one byte is byte-shuffled, as the feature table's are. A column of indexes into "names" or "features" is "<i2" when the list is short enough, else "<i4"; -1 is none. The columns, in order:

* The junctions whose position is in this pack tile, in number order: junction_number; junction_x and junction_y, the position in whole ten-millionths of a degree; junction_kind; junction_count, how many link ends it has; junction_links, every junction's links one junction after another, each a link number, positive where the link starts there and negative where it ends there, in clockwise order of the links leaving (a roundabout's in the order the traffic goes); junction_main, a confluence's main river, a link number, 0 for none; junction_water, the sea or lake a mouth reaches, or on the coastline the river whose mouth it is, a feature, -1 for none. From P5-T13e: junction_ref and junction_name, a motorway junction's number and name, from OpenStreetMap's highway=motorway_junction point there, names, -1 for none; at a junction of kind "road left out" (the world pack, where a slip road meets a road it does not hold), junction_name is that road's name or number. A record without them, from a pack built before, is read as having none.
* The links with an end in this pack tile, in number order; a link whose ends are in two pack tiles is in both, the same: link_number; link_start and link_end, junction numbers; link_name and link_ref, its name and number, names; link_kind; link_class; link_flags; link_partner, the other carriageway of a dual carriageway or the other track of a railway, a link number, 0 for none; link_feature, the feature it belongs to; link_length_dm, in decimetres on the ellipsoid; link_leave and link_arrive, its bearings in tenths of a degree leaving its start and arriving at its end, over the last 15 metres of the real road; link_left and link_right, the areas on its left and right in its own direction (a coast link's land and sea, a border link's area and its neighbour), features; link_to (from P5-T13e), a slip road's destinations as its signs give them, destination:ref then destination, joined by ";", a name, -1 for none; a slip road has the link flag "slip road"; shapes, the links' shapes together, as one line shape in compact coordinates (see Compact coordinates), a line for each link in the same order, simplified to 2 metres (10 metres on the coast and borders) with both ends exactly at their junctions.
* The passing links, each link whose shape crosses this pack tile with neither end in it: passing_link, a link number; passing_x and passing_y, the pack tile its start is stored in. Listed generously: a pack tile the shape only comes near may list it too. So the link under a point in the middle of a long river or border is found without reading every record.
* The stop points on the links stored here, in order of link, distance along it and category: stop_link, a link number; stop_along_dm, its distance along the link from the link's start in decimetres; stop_category; stop_words, a name (a bus stop's name, a crossing's kind, what a bridge goes over); stop_feature, a feature, such as a bus stop's point of interest; stop_length_dm, a bridge's or tunnel's length in decimetres, else 0.

A feature the network stage named that is not in the pack is stored as none.

`Pack.has_network` says whether a pack has a network this application can read, `Pack.network()` gives the network record, `Pack.network_types()` its network types, `Pack.network_tiles(T)` the pack tiles with a record of T, from the directory, and `Pack.network_tile(T, x, y)` one record as a `NetworkTile`: its columns by name as NumPy arrays, its names and features, `links_at(i)` for its junction i, and the links' shapes as points (`shape_points()`) or Shapely lines (`lines`). The last NETWORK_KEPT records read (300) are kept. A damaged record raises DamagedRecord, and the rest of the network still reads.

### table and table/...

From format 5 (P4-T3f, DP225): the compact feature table. The store needs every feature's identifier, layer, width and bounding box, for the drawing's visible rule, the places under a point and the merging of records across packs. Before format 5 it read every feature record to make them, which for the England pack took 10.4 GB and 37 seconds. Six records, a seventh from P4-T17ad and an eighth from P4-T17bh, all in feature number order:

* table: JSON, `{"count": N, "layers": [layer ids, in the order first met], "aliases": {alias: identifier}, "boxes": how table/boxes is stored, "widths": how table/widths is stored}`. The aliases are those of the feature records (P4-T1h), the first feature's where two give the same alias.
* table/boxes: each feature's bbox. Stored as "i4e7" when every value is a whole number of ten-millionths of a degree, as the pipeline gives them: four columns one after another, west, south, east minus west and north minus south, each a 4-byte whole number in ten-millionths of a degree. The two differences wrap round at 2^32, so a box across the 180 degree line, with east less than west, comes back exactly. Otherwise stored as "f8": west, south, east, north of each feature as 8-byte floats.
* table/widths: each feature's width_km. Stored as "i4e3" when every width is a whole number of metres: a 4-byte whole number of metres, -1 where the record has none. Otherwise "f8": 8-byte floats, infinity where the record has none.
* table/layers: each feature's layer, as its place in "layers": 1 byte, or 2 bytes when there are more than 256 layers.
* table/ids: the identifiers, UTF-8, one after another with nothing between. At most 2^31 - 1 bytes in all, so the reader can hold where each ends as Pyodide's 32-bit np.intp.
* table/id_lengths: each identifier's length in bytes, a 2-byte whole number.
* table/points (P4-T17ad, 4 December 2026): each feature's point, which for an area is its centre, the centroid of its largest part kept inside it. A report measures to it with no feature record read. Stored as "i4e7" when every value is a whole number of ten-millionths of a degree: two columns one after another, longitude then latitude, each a 4-byte whole number. Otherwise "f8": longitude and latitude of each feature as 8-byte floats. "points" in the table record says which. A record with no point has its box's centre. This record is optional: a format 5 pack written before it has none, and the reader then measures to each box's centre. The format number is unchanged.
* table/shown_from (P4-T17bh, 4 December 2026): each feature's shown_from_km, stored as table/widths is ("i4e3" or "f8"), infinity where the record has none. "shown_from" in the table record says how. Optional: written only when some record has one, so a pack built without the shown-from stage has none, and the reader then shows every feature. The drawing, Nearby and Contained by read it with no feature record read. The format number is unchanged.

All numbers are little-endian. A record of numbers of more than one byte is stored byte-shuffled: the first byte of every number, then the second byte of every number, and so on, which zlib compresses far better. The values read back are exactly those of the feature records, so the application's answers are the same as from the records.

Within each group the identifiers are in order (features/G), so an identifier's feature number is found by a binary search of its group's part of table/ids, with no feature record read. The writer refuses identifiers out of order in a group, and a feature record written out of its feature number's place.

`Pack.has_table` says whether a pack has it, and `Pack.table()` reads it once and keeps it (mapcore/packs/table.py). A damaged table record is noted, and the store then makes the table from the feature records (NFR-4). Feature records are then read only as needed: `Pack` keeps the last GROUPS_KEPT groups read (64) and the last FEATURES_KEPT feature records asked for (50,000), letting the least recently used go.

### search/B

From 13 November 2026, in format 4 (P3-T8a, architecture 7.9): the search index. The manifest's `search` is `{"buckets": N, "rows": R}`, set by the writer; a pack without it has no search index, and a search finds nothing. The rules are in `mapcore/search.py`, used by both the build and the application:

* Each name, the English, the local and Wikidata's official name, is made plain: accents taken off, special letters spelt out (ß as ss, ø as o), lower case, and anything but letters and digits made a space.
* A plain name is filed under the first three letters of its first word, and of each later word of three letters or more that is not a small word such as "of" or "de".
* Record search/B holds every row filed under a prefix whose CRC-32, as UTF-8, modulo N is B. A record with no rows is not stored. A search reads only the records of the prefixes of the words typed.
* Each record is a JSON list of rows, sorted by plain name then identifier. A row is a list: the plain name, or "" when it is the English name made plain; the English name; the identifier; the layer; the importance, 0 to 1,000; the point's longitude and latitude, to 3 decimal places; the words that follow the name in the description that tells it apart, such as "Île-de-France, France" for "Paris, Île-de-France, France", or "" for none; and the name it is filed by when that is not the English name, else "". The reader puts the plain name and the whole description back. A row filed under two prefixes in two records is in both. A name with ä, ö or ü is also filed with ae, oe and ue, as it is often typed.

### searchl/L and searchw/G, the word list

From 17 December 2026, in format 5, no change of format number (P5-T13aw): the word list, which TobyMap after 2026.1.0 reads instead of search/B when a pack has it; search/B is still written, so TobyMap 2026.1.0 can search the same pack. The manifest's `search` gets `"words": {"lists": L, "groups": G}`.

* A plain name is filed under its whole first word, and each later word of three letters or more that is not a small word (`mapcore.search.words_filed`).
* Record searchw/G, a word group, is a JSON list of rows, in the same form as search/B. The words are taken in sorted order, and each word's rows are put one after another, a new group started when the next word's rows would take it past the bucket_rows setting (2,000). So a common word, such as "road" in England, has a group of its own.
* Record searchl/L, a word list record, is a JSON list of entries [word, how many rows, word group, where its rows start in the group], sorted by word. A word is in record L when the CRC-32 of its first letter, as UTF-8, modulo L is L, so the words close to a word typed are in the same record.
* A search works out, for each word typed, the words it starts and the words close to it, and reads only the rows of the rarest word typed, and of the rarest word of each way of parting what was typed into a name and a place (`mapcore.search.words_to_read`).

### tile/L/X/Y

A pack tile of exact shapes, at tile level L, column X and row Y.

The grid: at tile level L there are 2 to the power L columns, each 360 divided by 2 to the power L degrees wide, starting at 180 degrees west, and as many rows, each 180 divided by 2 to the power L degrees tall, starting at the South Pole. Tile levels run from 0 to 18.

The record holds tile entries, in order of feature number, then of their bytes:

* uint32: the number of tile entries;
* for each: uint32 feature number, uint8 kind, uint32 length, then that many bytes.

Kinds:

* 0: a covered note. The area covers the whole pack tile. No bytes.
* 2: compact coordinates of the part of the area's shape inside the pack tile.
* 3: compact line coordinates of the part of a line feature inside the pack tile, such as a line of the graticule. From format 3.
* 4: compact point coordinates of a point feature's points that are in the pack tile, such as a railway station. Each point is in exactly one pack tile: the one whose grid cell it falls in, by the rule of tile_of. From format 3.
* 1 was WKB in the spike packs and is refused.

Lines and points have no covered notes. "Where am I" looks only at kinds 0 and 2, because a line or a point has no inside. Nearby uses every kind. A layer's definition says which geometry its features have (geometry: area, line or point).

Limits (AD-5, from spike S2), checked by the writer for pack tiles at tile levels below 18:

* a tile entry holds at most 4,000 points;
* a pack tile's tile entries together hold at most 20,000 points.

A point here is a stored point, not counting the closing point of each ring. A line's points and a point feature's points count the same. A pack tile with nothing in it is not stored.

### draw/D/X/Y

A drawing tile for drawing level D: the simplified shapes of that level (architecture 6.9), in the grid of the tile level that the manifest gives for D. The same tile entries as a pack tile, with no point limits. Lookups and distances never use drawing tiles.

## Compact coordinates

One shape, all varints (7 bits to a byte, low bits first, the top bit set on every byte but the last):

1. the number of polygons;
2. for each polygon, its number of rings (the outer ring first, then the holes), then the number of points in each ring, not counting the closing point;
3. every point in order, longitude then latitude, each as a whole number of ten-millionths of a degree, written as the difference from the point before (the first from 0, 0), zig-zag encoded so small negative numbers stay small.

The decoder closes each ring again, and returns the points with ring and polygon offsets, the arrays Shapely's from_ragged_array takes.

Lines (kind 3) use the same numbers with one level less:

1. the number of lines;
2. the number of points in each line, at least 2 for a line;
3. every point, as above. Nothing is closed.

Points (kind 4) are written as lines of one point each, so the header is the number of points followed by that many 1s. Both decode, many shapes at once, to Shapely MultiLineStrings and MultiPoints (coords.to_line_shapes and coords.to_point_shapes). It uses NumPy only, all of a shape at once, with np.intp for offsets because NumPy in Pyodide is 32-bit. It refuses bytes that end in the middle of a number or don't match their own header.

## The checksum of the whole file

The writer writes `<pack name>.sha256` beside the pack: the SHA-256 of the whole file, as lowercase hexadecimal, a space, an asterisk and the file name, the form sha256sum reads. The catalogue will carry the same value (PCK-5). After a download, `require_checksum` raises `ChecksumWrong`, with the message packs.checksum_wrong, if the two don't match.

## Version checks

On opening, in this order:

1. Not TOBYPACK at the start, shorter than a header, or a format below 2: packs.not_a_pack.
2. A format above 4: packs.newer_format. Formats 2, 3 and 4 are read.
3. A damaged header, directory, manifest or layer definitions: packs.damaged_pack.
4. The application's version below app_versions.from: packs.app_too_old. At or above app_versions.before: packs.app_too_new.

The application's version comes from version.txt. A version that is not dotted numbers, such as "unknown" in a copy that cannot find version.txt, is not checked. mapdata opens packs with the check turned off.

## Byte sources

The reader reads only through a byte source: an object with `size` and `read(start, length)`, and optionally `name` and `close()`. There are three:

* `FileSource`, a file on disk, for the desktop and mapdata;
* `MemorySource`, bytes in memory, for the tests and the self-check;
* the browser's private storage, in the web worker (P1-T11).

Range requests over the internet come later (PCK-3). Because each read may become one download, the reader counts its reads in `Pack.reads`.

## Writing

`PackWriter` takes a path or a seekable binary file. The calls are:

1. `add_features(records)`, once, which returns each identifier's feature number;
2. `add_tile(level, x, y, entries)` and `add_drawing_tile(level, x, y, entries)`, any number, where entries are (feature number, kind, bytes);
3. `finish(manifest, attribution, layers)`, which writes the manifest, attribution, licence, layers, directory and header, and for a path, the checksum file.

The same calls in the same order always give the same bytes (DMT-1). Cutting shapes into pack tiles is the pipeline's job (P1-T3, P1-T4); the writer checks the limits.

## The self-check

`mapcore.packs.selfcheck.run()` writes a small pack in memory, with a small road network (P5-T1i), reads it back, damages a record, and tries a pack for a later application version. It returns a list of problems, empty when all is well. The browser tests run it in the web worker in Chromium and Firefox (tests/web/test_pack_format_page.py), so the reader is proven in Pyodide's 32-bit NumPy as well.

## Version history

* Format 1, 2 November 2026: spike S2. A 16-byte header, the directory's place in a 16-byte footer, one record for all feature records, WKB or compact coordinates, and no check numbers. Dropped on 3 November.
* Format 2, 3 November 2026: P1-T2. The directory's place and check number in the header, a check number for every record, the checksum file, version checks, feature records in groups with feature numbers, attribution, licence and layer definitions, drawing tiles, compact coordinates only, and the writer's limits.
* Format 3, 5 November 2026: P2-T10a. Tile entry kinds 3 (lines) and 4 (points), the layer definitions' geometry and the other fields from P2-T3, and the reader still reads format 2.
* Format 4, 13 November 2026: P3-T2b, P3-T2c, P3-T3e. Facts and the Wikipedia article, claimants, the source's view of a dispute and tier names in feature records; the relations records; and the reader still reads formats 2 and 3. The search records were added on 13 November 2026 (P3-T8a), optional, so the number did not change: no pack in format 4 had been published.
* Format 5, 27 November 2026: P4-T3f, DP225. The compact feature table, records table and table/...; the reader still reads formats 2 to 4.
* Format 5, 8 December 2026: P5-T1i. The network records, network and network/T/X/Y, and the manifest's network. Optional, so the number did not change: an older application ignores them.
* Format 4, 21 November 2026: P4-T1a. The manifest's coverage member has its regional form (tile_level, tiles, layers, draw_below_km), and feature records may have partial and aliases. All optional, so the number did not change: no regional pack had been published. An older application would read a regional pack as a world pack, so a regional pack's app_versions keeps older applications from opening it (P4-T3a).
