# P5-T1 design: the network in the pipeline

Version 1.0, 7 December 2026 (P5-T1a). Written by Claude Code for the product owner (PO).

This is the design for work items P5-T1b to P5-T1m of the Phase 5 plan. It builds on architecture section 6.6 (the network graph) and section 7.7 (network travel), and on "What your notes changed" in docs/plan/phase-5.md. Requirements: NAV-5, NAV-6, DMT-1, DMT-7, PLT-4.

Words follow the glossary. This design adds two words to it: name change point and edge point (section 10).

## 1. In short

* One new stage, "network", runs after line-crossings in every pack that has a network. It reads the network's ways again from the planet file, unsimplified, so it knows exactly where roads share a point.
* Two ways meet where they share a point. A point is known by its position in whole ten-millionths of a degree, which is identical in every way that uses it. GeoDesk does not keep the numbers of untagged points, so the position is the point's identifier (section 3.1).
* Each network type is its own network: roads and paths (one network, with each link's class), railways, waterways, the coastline, and borders for each administrative level.
* Junctions are where three or more links meet, or a line ends. Bends are not junctions. A place where only the name changes is a name change point, which travel passes through.
* Awkward places are tidied by general rules: junctions joined by a link under 20 metres become one; the two carriageways of a dual carriageway are paired; a roundabout becomes one junction.
* The network is stored in each pack as records of its own, one for each network type and pack tile at tile level 13 (about 3 by 2.4 kilometres in England). A pack without them still opens. The format number stays 5.
* England's network is estimated at 250 to 450 megabytes, which may take the England pack over DP285's limit of 1,400 MB. The Hampshire trial (P5-T1l) measures it before England is built, and you are asked if it is over (section 8).
* The test samples are a made-up "network town" drawn by a script, in two adjoining sample boxes, with every awkward case at a known place, plus the real Winchester, Brockenhurst and Lymington samples (section 9).

## 2. The network types and their tags

The tags are kept in a new settings file, mapdata/config/network.yaml, not in code (architecture 3.3). Every value below is its first setting.

### 2.1 Roads and paths

One network, as paths join roads and the setting "In network mode, include paths with roads" only hides links. Each link has a class:

* road: highway = motorway, trunk, primary, secondary, tertiary, each with its _link, unclassified, residential, living_street and road. These are the roads a car can use.
* service: highway = service (except service = driveway, parking_aisle and drive-through, as the streets layer leaves them out) and busway.
* path: highway = footway (except footway = sidewalk and crossing), path, bridleway, cycleway, steps, track and pedestrian (a pedestrian street is walked, not driven).

The kind of each link is its highway value, said by the templates' street types, as the streets and paths layers already say them: "footpath", "service road", "track".

In network mode on roads, the core shows only road links, unless the setting adds service and path links. A junction that has only two links left showing is passed through, as a name change point is. This is worked out as you travel, not stored, so one network serves both settings.

Starting on a path always shows every class (DP275).

### 2.2 Railways

railway = rail, light_rail, narrow_gauge, subway, monorail, funicular and tram, without any service tag (sidings, yards, spurs and crossovers are left out, as they would put a junction every few hundred metres). Disused, abandoned and proposed lines are left out.

The railways layer holds only main lines (usage = main). The network holds every line, so a branch line can be travelled, but network mode can only be entered on a line the layer holds. A branch line is said by its name, or as "Railway line".

### 2.3 Waterways

waterway = river, canal, stream, ditch and drain: the same values as the rivers and streams layers, so every waterway feature in a pack is on the network. OpenStreetMap draws them in the direction the water flows, so each link's direction is downstream. A canal has no flow, and is marked so.

### 2.4 The coastline

Made from the land areas of the pack, not read from the planet file (section 5.5).

### 2.5 Borders

One network for each administrative layer the pack holds: countries, regions, counties, districts and parishes in a regional pack; countries and regions in the world pack. Made from the areas, not read from the planet file (section 5.6).

### 2.6 The world pack (DP287)

The world pack has no streets. Its networks are its roads layer (motorways and trunk roads, which is what it already holds; DP287's text says primary roads too, but the world pack has none, and adding them is a larger change), its railways, its rivers, the coastline, and the borders of countries and regions. Its network records use tile level 10 (about 24 by 20 kilometres), set in its pack settings, as its links are long and few.

## 3. Reading the ways

### 3.1 Why a point is known by its position

GeoDesk, which reads the planet file, gives each way's points as coordinates. It keeps the numbers of only the points that have tags. So the network stage cannot ask whether two ways share point number 12345.

It does not need to. Every way that uses one OpenStreetMap point gets exactly the same coordinates for it, as GeoDesk stores each point once. The samples show it: the Winchester, Brockenhurst and Lymington samples have 3,224 points shared by two or more highway ways.

So a point's identifier is its longitude and latitude as whole ten-millionths of a degree, packed into one 64-bit number. This is the same unit as compact coordinates.

Two limits, both accepted:

* Two different OpenStreetMap points less than about a centimetre apart get the same position, and are treated as one. OpenStreetMap's own checks report such points as faults.
* A road drawn to stop a metre short of another road, without sharing a point, does not meet it. This is a fault in OpenStreetMap. The quality report counts dead ends within 3 metres of another link, so such faults can be found and reported, but they are not joined: the same picture is given by a real gap, such as a bollard.

### 3.2 The reading

The network stage reads the planet file once, in its own short-lived process, one reading box at a time, as every street-scale stage does (osm_source.run_reading). For each way of a network type it keeps:

* the way's number;
* the tags it uses: highway, railway, waterway, name, name:en, ref, oneway, junction, bridge, tunnel, layer, service, usage, footway;
* its points, unsimplified, as whole ten-millionths of a degree, in two 32-bit arrays.

It also reads the tagged points that become stop points or mark junctions: highway = bus_stop, crossing, mini_roundabout and turning_circle; railway = level_crossing, crossing, station and halt; public_transport = station.

As with other stages, only the ways within about 2 kilometres of the coverage are kept from each reading box.

The ways are not taken from the osm-streets stage, which simplifies them to 2 metres as it reads, and must not be changed: its fingerprint would make England's streets stage run again for no gain.

### 3.3 Which feature each link belongs to

A link records the identifier of the feature it belongs to, so entering network mode can find the links of the current feature, and Space can name it.

* From the way numbers that the osm-streets and osm-waterways stages keep in ways.json, after the match stage has given each feature its final identifier.
* For motorways, trunk roads and railways, whose stage (osm-lines) keeps no way numbers: the feature of the same layer, name or number, whose line lies within 5 metres of the link's middle point.
* A link of no feature, such as a railway branch line, has none, and can be travelled but not entered on.

## 4. Junctions, links and name change points (P5-T1c)

Done for each network type on its own, with NumPy over all its ways at once, not a way at a time.

### 4.1 Finding junctions

Each point of each way is counted: 1 where it is a way's end, 2 where it is in a way's middle. A point counted:

* 1 is a dead end;
* 2 is a bend, or two ways joining end to end;
* 3 or more is a junction.

A way that ends where it starts, such as a loop, counts its first point twice as an end.

### 4.2 Making links

The ways are cut at every junction and dead end. Pieces of way that meet end to end at a point counted 2 are joined into one link when they have the same name, number and kind, so a road split by OpenStreetMap at a bridge or a speed limit is one link.

Where they differ, the point between them is a name change point. It is stored like a junction with two links, so each link has one name, but travel passes through it without stopping. It is said as you pass, as "Now Hill Lane".

A loop is a link whose two ends are the same junction. A ring with no junction on it at all, such as an island's coast, is given one name change point at its most northerly point, so it has an end.

### 4.3 What each link stores

* its name (English where given, else local), or none;
* its number (ref), or none;
* its kind and class (section 2);
* its length in metres, measured on the ellipsoid from the unsimplified points;
* whether it is one way, and which way: oneway = yes or 1 forwards, oneway = -1 backwards, and every roundabout way forwards;
* its shape, simplified to 2 metres with both ends kept exactly;
* the junctions at its two ends;
* its leaving bearing, from its start towards the point 15 metres along it, and its arriving bearing, from the point 15 metres before its end to its end, both from the unsimplified points. The other two bearings, leaving from its end and arriving at its start, are these turned round, so they are not stored. A link under 15 metres uses its whole length.
* the feature it belongs to (section 3.3);
* for waterways, whether it flows (section 5.4).

So a road that sets off east and bends north to a T-junction arrives facing north, as your note on section 3 asked.

### 4.4 The order of links at a junction

Each junction lists its links in clockwise order of their leaving bearings, as Left and Right go round them (P5-T2e). A roundabout lists its exits in the order the traffic goes (section 5.3).

## 5. Awkward places, stop points and the other networks

### 5.1 Junctions within 20 metres (P5-T1d)

Junctions joined by a link shorter than merge_m (20 metres) are one junction, at the middle of their positions, and the short link is dropped. A staggered crossroads, with side roads 15 metres apart on a main road, becomes one junction with four links.

* Only junctions joined by a link are merged, never two that are merely near each other, such as the ends of two parallel streets.
* A dead end is never merged, so a short cul-de-sac stays.
* A merged junction is no more than group_m (50 metres) across. Where a chain of short links would make it larger, as in a city centre's tangle of short streets, the merging stops and the place is listed in the quality report.
* The merged junction is said as "Staggered crossroads of ..." where its links meet at two points on one road, and as a junction otherwise (P5-T2m).

### 5.2 Dual carriageways (P5-T1d)

Two links are the two carriageways of one road when:

* both are one way, in opposite directions;
* they have the same name or the same number;
* for at least pair_share (80 percent) of the shorter one's length, it lies within pair_m (40 metres) of the other.

Each then records the other as its partner. They are not drawn into one line: each keeps its own shape and junctions.

Two more rules follow from the pairing:

* Junctions where a side road crosses both carriageways are joined by the short link across the central reservation. That link is under 20 metres in most places, so section 5.1 merges them. Where the reservation is wider, up to 40 metres, a link that runs only between the two carriageways of one pair also merges its ends.
* The point where a single road splits into the pair, or the pair comes back together, is passed through as a name change point would be, as the road goes on.

In network mode the pair is offered once at a junction, said as "dual carriageway", and travel goes along the carriageway leading away in the direction chosen. One-way rules are not kept (section 7.4 of your notes), so either can be travelled.

### 5.3 Roundabouts (P5-T1d)

Ways with junction = roundabout or circular that join into one ring of no more than roundabout_m (120 metres) across become one junction, at the ring's middle, kind roundabout. Its links are the roads leaving the ring, in the order the traffic goes round, which is the direction OpenStreetMap draws the ring. The ring's own links are dropped. A larger ring, such as a gyratory system, is kept as ordinary links and junctions, and listed in the report.

A highway = mini_roundabout point is a junction of kind mini roundabout. Its exits are ordered clockwise where traffic keeps left and anticlockwise where it keeps right, from a list of the countries that keep left in network.yaml, as OpenStreetMap does not draw a direction for a point.

The core numbers the exits from the one after the way you came in (P5-T2m).

### 5.4 Stop points (P5-T1e)

A stop point stores: the link it is on, its distance along the link from the link's start in metres, its category, its words (such as the bus stop's name), and the feature it is, where it is one, so Space, Details and bookmarks work on it (P5-T3c).

* Bus stop: highway = bus_stop. In Great Britain these are usually drawn beside the road, not on it, so each is put on the nearest road or service link within 25 metres. It is named as the stops layer names it ("Broadway (Stop E)"), and its feature is that point of interest.
* Pedestrian crossing: a highway = crossing point that is a point of a road or service link (not crossing = no). Its words are its kind, from crossing = zebra, traffic_signals, uncontrolled and the like.
* Level crossing: a railway = level_crossing or crossing point. It is on both the road or path link and the railway link.
* Station: railway = station or halt, or public_transport = station on a railway, on the nearest railway link within 150 metres.
* Bridge and tunnel: a section of a link's ways marked bridge or tunnel (not tunnel = building_passage), stored at its middle with its length. What it goes over or under comes from the line-crossings stage's crossings.json: the crossing of kind bridge or tunnel on this link's feature nearest the section. "Bridge over the River Itchen".
* On a waterway, a bridge over it is a stop point too, from the same crossings: "Bridge, Long Road".

A stop point is never a junction (architecture 6.6).

As built (P5-T1e, 8 December 2026):

* A pedestrian or level crossing within 1 metre of a link's end, or on a short link that tidying dropped into a merged junction or roundabout, is at a junction, and is not a stop point; network.json counts them.
* A crossing's words are OpenStreetMap's own value, crossing_ref first (zebra, pelican), then crossing (traffic_signals, uncontrolled). The core says them in its own words, from the templates (P5-T3b).
* A bus stop or station with no line within its distance is listed in network.json with its position and name.
* Stations, a level crossing on the railway link, and bridges over a waterway are put on by the same function when P5-T1f makes those networks.
* Distances along are measured on the Mercator projection, which does not skew, and scaled to the link's length on the ellipsoid.

### 5.5 Railways, waterways and the coastline (P5-T1f, P5-T1g)

Railways: built as in section 4. The two tracks of one line are paired by section 5.2's rule, without the one-way test, so a line drawn as two tracks is one line.

Waterways: each link's direction is the way's direction, downstream. At a junction where two or more links flow in and one flows out, a confluence, the junction records which incoming link is the main river: the one with the same name as the link flowing out; failing that, the larger kind (river, then canal, then stream, then ditch and drain); failing that, the longer. The others join it. A waterway's downstream end within mouth_m (100 metres) of the sea is a mouth, and records the sea: the most detailed water of the oceans and seas layers there, as the coast stretches stage chooses it. A downstream end in a lake records the lake.

As built for railways and waterways (P5-T1f, 8 December 2026):

* The one reading of the network stage reads the railways and waterways with the roads. A way can be on two networks, such as a tram line drawn along a street. Each network is written as network-railways and network-waterways, beside network-roads, and network.json has a part for each.
* The settings are under railways and waterways in network.yaml: the railway values, read without a service tag; the waterway values, those with no flow (canal), the size of each for the main river (river 4, canal 3, stream 2, ditch and drain 1), mouth_m 100, lake_m 10, the sea layers (oceans, seas), the lake layers (lakes), and the feature layers for links with no way numbers (railways; rivers, for the osm-rivers stage's rivers).
* Classes: railway and waterway are added after road, service and path, so the roads' numbers do not change.
* Railways are tidied as the roads are, with the pairing rule's one-way test left out; they have no roundabouts. Brockenhurst's main line in the samples pairs its two tracks and passing loops.
* Waterway pieces are joined only where they are drawn the same way, as one-way roads are, so every link that flows starts upstream. Two pieces drawn against each other (both flowing in, or both out) meet at a name change point, and the place is listed in network.json.
* Each junction has two new columns: junction_main, a confluence's main river (a link number), and junction_water, the sea or lake a mouth reaches (an index into the feature list). Only the junctions of a confluence or a mouth use them.
* A mouth's sea is the water of the sea layers within mouth_m with the highest layer rank, then the smallest. Only when no sea is near is a lake within lake_m looked for, so a river ending in a harbour basin beside the sea still reaches the sea.
* The downstream ends that are neither are counted; those of rivers are listed with their positions. In the samples these are where a river leaves its sample box. In the regional test pack the Lymington River's end is one of them, as the test pack's sea is cut by a coarse outline of England that covers the estuary; against Hampshire's real outline it is a mouth on the Solent, which a test checks.
* A new stop point category, culvert (tunnel=culvert), as the line-crossings stage tells a culvert from a tunnel. It is numbered after the others, so no stored number changes. A stream's culvert is named by the road over it.
* A bridge over a waterway is a stop point on the waterway's nearest link of its feature, within named_from_m (30 metres) of the line-crossings stage's crossing, named by what is on the bridge. Its length is not known, so is stored as 0.
* Stations and the railway side of level crossings go on the railways by the same function as the roads' stop points. A public_transport=station that is not by a railway, such as Lymington's ferry terminal, is listed as not placed.
* In the regional test pack's real samples: railways, 7 links, 3 pairs, Brockenhurst station, 2 level crossings and 4 bridges; waterways, 232 links (every one with its feature, from the osm-waterways stage's ways), 88 confluences (main river by name at 38, by size at 3, by length at 47), 8 mouths, 44 culverts and 2 tunnels.

The coastline: the coast of the pack's most detailed county-level areas, where their outlines meet the sea, found as the coast-stretches stage finds coast (its rules for slivers counted as sea are reused, not copied), simplified to 10 metres. Its junctions are:

* where a border of a country, region or county reaches the coast;
* where a river or canal mouth (section 5.5's mouths, not streams) is within mouth_m of the coast.

Each coast link records the land area beside it and the sea it lies on. An island with no such point is a loop with one name change point.

As built for the coastline (P5-T1g, 8 December 2026):

* The coastline is the network type coast, written as network-coast beside the others, with its part of network.json. It is made after the waterways, in the same stage, from the stage before's areas and the waterways just built.
* Its land is the most detailed of land_layers in network.yaml (counties, regions, countries): every county, and a region or country only where no county lies inside it, as France in a pack whose counties are England's. A pack with none of them, or no sea, has no coastline, and the log says so.
* The coast is found with the coast-stretches stage's own functions (coast_pieces, find_slivers, join_gaps, step_waters, sea_runs), not copies, with network.yaml's settings. One rule is added: a sliver that a neighbour counts as sea is taken from its own area, so it has no coast of its own. Without it, Portsmouth Harbour's slivers of Hampshire put 62 tripoints a few metres apart along the shore; with it, Portsmouth and Southampton each meet Hampshire's coast at two tripoints.
* The coast is cut to the coverage widened as every reading box is (2 kilometres), so it ends there in dead ends, which P5-T1j makes edge points. A pack with no coverage stage, the world, keeps the whole coast.
* Each link is drawn with its land on its left, tested a metre either side of its longest steps, so going along a coast with the land on your left is going along a link forwards. Two new link columns, link_left and link_right, hold the land and the sea; borders (P5-T1h) use them for their two areas. A link's feature is its land. Class coast is added after waterway.
* Where two areas' coasts end within end_m (100 metres) of each other, the two ends are moved to the middle of the two, as the areas' outlines may not quite agree; network.json lists each joined more than 0 metres apart.
* A tripoint is any junction whose links have more than one land. Where only the sea changes (a run on one sea under sea_km goes to the run beside it, as in the coast stretches) is a name change point, and the link on each side records its sea.
* A mouth on the coast is where a river or canal (not a stream) with a mouth on the sea first reaches the sea going downstream, found by walking up its links (a confluence's main river) until one starts on land. A river drawn on down its estuary ends far out in the water: the Lymington River's line ends in the Solent, over a kilometre from the coast, and its mouth on the coast is by Bridge Road at the head of the estuary. The point on the coast nearest that, within mouth_m, is put into the coast, and the coast cut there (build_network's new cut_at). A mouth within mouth_m of a tripoint or of another mouth is that point, so a river forming a border reaches the sea at the border's tripoint. The junction's water column holds the river's feature.
* An island with no tripoint or mouth is a loop with one name change point at its most northerly point, as build_network makes any ring.
* In the regional test pack, the coast is 2.7 kilometres by Lymington, in parts ending in dead ends, as that pack's sea is the coarse sample ocean; it is Hampshire's on the North Atlantic Ocean. The tests check each rule on made-up islands, and the Solent on the real isle-of-wight-solent sample, with its sea made from its counties.

### 5.6 Borders (P5-T1h)

For each administrative layer, the outlines of its areas are joined at their shared points and cut into links wherever the pair of areas on either side changes. Each link records its left and right area, in its own direction. Where one side is the sea, it records the sea, so going round West Sussex follows its coast as well as its land borders.

The junctions are where three or more areas meet, counting the sea as one, so they are tripoints and the points where a border reaches the coast. This is the shared-edge idea of AD-16, done once at pack detail, simplified to 10 metres.

As built (P5-T1h, 8 December 2026):

* Each layer of borders.layers in network.yaml (countries, regions, counties, districts, parishes) that the pack holds is its own network type, borders- and the layer's key, written as network-borders-counties and so on beside the others, with its part of network.json. They are made after the coastline, in the same stage, one layer at a time.
* Each edge of each area's outline, drawn with the area on its left, is matched with the same edge drawn the other way in its neighbour's outline, by the edge's two points' positions. A layer cleaned as one coverage shares its points exactly, so this finds every border once, with its two areas. Where one outline runs straight past a point where two neighbours meet, that point is first put into it (within about a centimetre); the cleaned layers have none, the raw Solent sample 3. Edges drawn twice the same way, where two areas overlap, are counted.
* Each border is drawn with its first area on its left: link_left is that area, also its feature, and link_right its neighbour.
* An edge with no neighbour is on the sea where it lies on the outline of a water of the sea layers, the most detailed there, as the coastline finds it; else it is on nothing, as at the edge of a regional pack's areas, link_right -1, and each such line is listed in network.json with its area, ends and length. A part on the sea or on nothing under gap_m (100 metres) goes to the longer part beside it, and the sea changes as on the coastline (sea_km, 20 kilometres), at a name change point.
* The slivers of the coastline's rule are not used: borders are the areas' outlines as they are, so Hampshire's border round Portsmouth Harbour has every sliver's tripoints.
* Edges along the 180 degree line or round the South Pole are artificial (AD-17) and left out, so the border ends there in a dead end; joining across the line is left to P5-T1j.
* Cut to the coverage widened by 2 kilometres, as the coastline is: dead ends there.
* Every junction of three or more links is a tripoint; network.json lists those of four or more links. An island or enclave is a loop with one name change point at its most northerly point.
* In the Hampshire and Wiltshire sample: Hampshire, Wiltshire and Dorset meet at one tripoint near Martin, and Hampshire's 12 border links join into one ring. In the regional test pack, whose areas are cut to its three sample boxes, only the parishes meet each other; the counties' borders are Hampshire's coast by Lymington and the boxes' edges, with no neighbour.

### 5.7 Every merge, pair and roundabout listed

The stage writes network.json, beside its features: for each network type, the counts, and the lists of merged junctions, pairs, roundabouts, large rings kept, merged groups stopped at 50 metres, and dead ends within 3 metres of another link, each with its position and names. The quality report (P5-T1k) reads it.

As built (P5-T1k, 8 December 2026):

* The quality report has a section "The network" (mapdata/pipeline/report.py, network_section): for each network type, its links, kilometres, junctions by kind, dual carriageways and stop points by kind, with those not placed; then every place network.json lists, the ones most likely to be wrong first (merges stopped, roundabouts that do not close, large rings, dead ends near a link, waterways drawn against each other, river ends that are not mouths, mouths not on the coast, borders with no neighbour, coasts' ends joined, stop points with no link near), then every merged junction, pair, roundabout, mini roundabout, mouth and tripoint. Two CSV files: "<pack> quality network counts.csv" and "<pack> quality network places.csv", with each place's latitude and longitude.
* Network check places: the checks stage's setting network_places names files in tests/acceptance (network_places_town.yaml for test-network; network_places_hampshire.yaml and network_places_england.yaml for Hampshire and England). Each place is looked for in the pack's network records as network mode will find it: the nearest junction within within_m (30 metres) of the network type and kind given whose links carry every name given, then its number of ways (a pair of carriageways counted as one way), and for a mouth the river flowing in and the sea it reaches. The results go into checks.json and the report's network section, failed first. A pack with no network lists them as not checked.
* The PO's example, Spring Road, Chessel Avenue and West End Road with 4 ways, is in OpenStreetMap Spring Road, Chessel Avenue, Peartree Avenue and Little Lances Hill; West End Road begins 200 metres east (DP288). The Thames is drawn to 0.6779 east, inside the North Sea of the seas layer, so its mouth is checked there.
* The test pack test-network has a checks stage with the made-up town's five places: the three-road junction, the staggered crossroads (merged, 4 ways), the roundabout (4 ways), Cross Road over the Bypass (6 links, 4 ways), and the Little River's confluence.

## 6. The network part of a pack (P5-T1i)

### 6.1 The records

The records are optional, like the crossings records, so the format number stays 5. An older application opening a pack with a network ignores them. A pack without them opens, and network mode says "No network here."

* Record network: JSON. Its version (1), the tile level, and for each network type the counts of junctions, links and stop points, and the word lists the records use (kinds, classes, stop categories).
* Record network/T/X/Y: one for each network type T (roads, railways, waterways, coast, and borders-L for layer L) and pack tile X, Y that has anything of it. Which records exist is read from the directory, so no list is stored.

The manifest gains "network": its version, 1, so a pack built with a network can be told from one without without reading the network record.

### 6.2 Inside a network pack tile record

A short JSON head, then columns of numbers, each stored byte-shuffled as the feature table's records are, which zlib compresses far better.

The head: the counts; the names used in this record, as a list, so a link stores a number for its name; and the feature identifiers used, as a list.

Junctions whose position is in this pack tile:

* number, unique in the pack for this network type (4 bytes);
* position (two 4-byte whole numbers of ten-millionths of a degree);
* kind (1 byte): junction, dead end, name change point, edge point, roundabout, mini roundabout, merged, confluence, mouth, tripoint;
* its links in order (section 4.4), each as the link's number with a sign: positive where the link starts here, negative where it ends here; stored as each junction's count, then all the numbers;
* for a confluence the main river's link, for a mouth the sea or lake, as an index into the feature list.

Links with at least one end in this pack tile. A link whose ends are in two pack tiles is stored in both, with the same number:

* number, start junction and end junction (4 bytes each);
* name and number, as indexes into the names list (2 bytes each);
* kind and class (1 byte each);
* flags (1 byte): one way forwards, one way backwards, part of a roundabout, flows, runs off the coverage;
* partner link, for a pair (4 bytes);
* feature, as an index into the feature list (4 bytes);
* length in decimetres (4 bytes);
* leaving and arriving bearings in tenths of a degree (2 bytes each);
* for borders, the left and right areas, as indexes into the feature list;
* the shapes, all the links' lines together as one shape in compact coordinates, lines (kind 3), which the reader already decodes.

Passing links: the links that cross this pack tile without an end in it, each as its number and the pack tile it is stored in. So a point in the middle of a long river or border finds the link without reading every record.

Stop points on the links stored here: link number, distance along in decimetres, category, words (as an index into the names list), feature, and length in decimetres (a bridge's or tunnel's, else 0).

Every offset the reader makes from the counts is an np.intp, so the records read the same in Pyodide's 32-bit NumPy, and tests/web reads one record in both browsers.

### 6.3 What the reader gives

Pack.has_network, Pack.network() for the network record, and Pack.network_tile(type, x, y), which returns the columns as NumPy arrays and the shapes as Shapely lines, kept for the last few hundred records read. The store's network (P5-T2a) is built on these.

### 6.4 As built (P5-T1i, 8 December 2026)

* The encoding and the reader are one core module, mapcore/packs/network.py: split() cuts a network type, as the network stage saves it, into its network records; NetworkTile reads one back. The writing stage calls split() one network type at a time, so only one is held at once; PackWriter.add_network writes the records, then the network record, and puts network: {"version": 1} in the manifest. The full layout is in docs/developer/pack-format.md.
* A record is a 4-byte head length, a JSON head (counts, names, features, and each column's name, type and length), then the columns. Index columns into the names and features are 2 bytes where the record's list allows, else 4. The OpenStreetMap way numbers are not stored: only the build needs them.
* A junction's pack tile is worked out in whole numbers from its position in ten-millionths of a degree (tile_of_units), which the core uses too, so the writer and the reader always agree on a junction near a pack tile's edge. A link's shape ends exactly at its junctions, so the far end's pack tile is found from the shape's last point.
* Passing links are found by stepping along each shape no more than half a pack tile at a time, adding both pack tiles beside a step that crosses a corner, so no pack tile crossed is missed; one it only comes near may be listed too.
* The tile level is the write stage's setting network_tile_level, 13 unless set; the world pack will set 10 at P5-T1m.
* A feature the network stage named that is not in the pack is stored as none, and counted in the log.
* "No network here." is in the templates as network.none, for network mode (P5-T2c) to say.
* The self-check (mapcore/packs/selfcheck.py) writes and reads a small road network, so both browsers read a network record in Pyodide's 32-bit NumPy (tests/web/test_pack_format_page.py).
* The test packs of section 9.3, test-network and test-network-east, have only the stages the network needs, and build in about a second each. In each, and in the regional test pack, every junction, link, stop point and shape the stage made reads back from the pack exactly (tests/mapdata/test_network_pack.py). The made-up town's roads network is 38 links and 43 junctions in 3 network records in the west pack.

## 7. Joining across packs (P5-T1j)

A link that leaves a regional pack's coverage is kept as far as the first junction beyond the coverage, if the reading reached it, or else to its last point read. That end is an edge point: a junction of kind edge point, whose position is the identifier of a real OpenStreetMap point (section 3.1).

When travel reaches an edge point, the core looks in the other open packs, nearest first:

1. a junction or edge point at exactly the same position, in a pack whose coverage holds the next stretch; or
2. failing that, the nearest point within 10 metres on a link of the same network type with the same feature identifier, or failing that the same name or number, and carries on along it away from the coverage it left.

The most detailed pack wins, pack tile by pack tile (AD-14), so on coming back into a regional pack's coverage the same rule joins back to it.

From England's edge, the roads that go on in the world pack are its motorways and trunk roads. Arriving at an edge point where only the world pack goes on, on a smaller road, the core says "End of the street detail. Only main roads beyond here." (P5-T2n).

As built (P5-T1j, 8 December 2026):

* Each network type of a regional pack is built from every way read, within about 2 kilometres of the coverage, then cut to the coverage (cut_to_coverage) after its tidying, confluences and stop points, so a junction near the edge is tidied as the pack beside it tidies it. A link that meets the coverage is kept whole, to the junction at each end; every other link is dropped, with its stop points. The coastline and borders, already cut 2 kilometres out, are cut the same way.
* A kept junction outside the coverage that lost a link, or was a dead end, is an edge point. Its position is a real OpenStreetMap point, unless tidying put a merged junction or roundabout there, at the middle of its points; then rule 2 above finds the way on. A dead end beyond the coverage is an edge point too, as the reading may have stopped there; where no pack goes on, the core finds nothing and it is a dead end.
* Each link not wholly inside the coverage has the flag "runs off the coverage". The links and junctions kept keep their order, numbered afresh; partners, a confluence's main river and the stop points follow.
* network.json lists only the places within the coverage, as the pack beside lists the rest, and counts the edge points, the links dropped and the links that run off the coverage. The build log says them.
* In the made-up town, Long Road leaves the west pack at an edge point that is exactly its T-junction with Far Lane in the east pack, and leaves the east pack at an edge point that is a junction of the west pack (tests/mapdata/test_network_edges.py).
* The world pack has no coverage stage. It reads the whole planet file in 256 reading boxes (osm_source.world_boxes, tile level 4), keeping everything read, and nothing is cut. Its borders and coast end on the 180 degree line, where the areas are cut (AD-17); each such dead end is an edge point, and the one on the other side is at the same latitude, the line's two longitudes being one. The core joins them by rule 1 (P5-T2a).
* The world pack's networks (DP287, section 2.6) are set in its pack settings: the network stage's setting network is put over network.yaml, each of its parts replacing the same keys of network.yaml's part (settings_for). The world reads motorways and trunk roads (with their slip roads), main railway lines (railway=rail with usage=main, a new railways setting, usage), rivers, and stations as its only tagged points; its borders are of countries and regions; its rivers' ends that are not mouths are counted, not listed. The stage runs after corrections and before shown-from. Its write stage sets network_tile_level 10. The world is built with it at P5-T1m.

As built in the core (P5-T2n, 10 December 2026):

* Arriving at an edge point where no pack carries the line on, but a less detailed pack has the network there, is the edge of the street detail (network_mode.detail_ends): "End of the street detail. Only main roads beyond here.", and a line leading there leads "to the end of the street detail". Railways and waterways have words of their own (DP290). Where no other pack has the network, it is a dead end.
* Joining only at junctions left travel along a world pack's main road on the world pack's link right through a regional pack's coverage, to the world pack's next junction, which can be many kilometres in. Networks.into_detail now looks along each link of a less detailed pack travelled, every 100 metres (DETAIL_STEP_M), for where it comes into the coverage of a more detailed pack with the network, narrows that to a metre, and joins the link of the same feature, else name or number, within JOIN_M there, going the way you travel. A line that starts inside the coverage is left alone.
* The test pack test-network-main is a world pack of the made-up town's main roads; the tests also build it with the primary roads only (tests/mapcore/test_network_detail_edge.py).

## 8. Size and time

### 8.1 What was measured

On the three real samples (Winchester, Brockenhurst and Lymington), counting only shared points and ends:

* Roads a car can use: 11.7 links and 8.8 junctions for each kilometre of road, and about 330 bytes of unsimplified shape for each kilometre, compressed.
* All roads, service roads and paths: 15.4 links and 11.3 junctions for each kilometre.

### 8.2 England

The England build's streets stage counted 40,000 km of main roads, 378,000 km of streets (about a quarter of it service roads) and 355,000 km of paths, plus about 10,000 km of motorways and trunk roads.

* Roads a car can use, about 330,000 km: about 3.9 million links and 2.9 million junctions. With shapes simplified to 2 metres, and the compact columns of section 6.2, about 100 to 150 MB.
* Service roads and paths, about 450,000 km more: about 8 million more links. About 150 to 250 MB more.
* Railways, waterways, the coastline and borders: about 30 to 50 MB.

So England's network is about 250 to 450 MB, and the England pack (1,179 MB now) would be about 1,450 to 1,650 MB with everything, over DP285's limit of 1,400 MB. With roads only, about 1,300 to 1,400 MB.

These are estimates from three small samples, a city centre, a village and a small town, which may not match England as a whole. The Hampshire trial (P5-T1l) measures the real size, and England's is worked out from it in proportion to each class's kilometres. If England would be over 1,400 MB, you are asked before England is built, with the choices DP285 gives: a separate England network pack, or leaving out paths and service roads, or some kinds of them. Because each link has a class, leaving a class out is a setting, not a change of code.

### 8.3 Time and memory

* Hampshire and the Isle of Wight: under 10 minutes for the network stage, mostly reading.
* England: reading the ways again, about 20 to 30 minutes, as the streets stage's own reading took about 14 minutes; building the graph with NumPy, about 10 minutes. England's network ways have about 60 million points; held as numbers they take about 2 to 3 GB, under the 12 GB aim.
* The world: motorways, trunk roads, railways and rivers only, about an hour more.

The stage keeps its results in the working folder like every other stage, so it runs again only when its settings, its code or the stages before it change.

### 8.4 Measured on Hampshire (P5-T1l, 8 December 2026)

The Hampshire trial's report, docs/plan/p5-t1l-hampshire-network-report.md, has the measured figures. In short: the network stage took 2 minutes 44 seconds at a peak of 1,642 MB; the network is 19.6 MB of the 72.65 MB pack; England's network is estimated at about 435 MB, the top of section 8.2's range; but England's network stage would need 25 to 30 GB of memory, not section 8.3's 2 to 3 GB, as the ways read, the feature lists and the tidying all add to the points, so P5-T1la brings it within 12 GB first. The world's network would be 2 to 3 GB with shapes at 2 metres (DP289).

## 9. The samples (P5-T1b)

### 9.1 A made-up network town

The real samples have roundabouts, crossings, one-way streets, bus stops, a level crossing and a river to the sea, but not every case the tests need, and real data changes. So P5-T1b draws a small made-up town, with every case at a known place, by a script, tools/make_network_samples.py. Nothing in it comes from OpenStreetMap: its names are made up, and it is the repository's own, under GPL-3.0.

* It is written in the raw samples' form (the osm-raw format of P4-T0e), so the stages read it as they read the planet file, and two ways that meet share exactly the same coordinates, as GeoDesk gives them.
* It lies in two adjoining sample boxes on the land of the New Forest, between Brockenhurst and Beaulieu, away from the other samples: network-west (pack tiles x 8122 to 8123, y 12815 to 12816) and network-east (x 8124 to 8125, the same rows). Each is whole pack tiles at tile level 14, with an outline beside it, so each can be a small regional pack of its own.
* They are in their own folder, tests/samples/network, not in tests/samples/osm-raw, so the regional test pack and its tests do not change.
* Each case is far enough from the others that its junctions are exactly as drawn, and the README lists each case with its names and where it is.

### 9.2 The cases

In the made-up town:

* a three-road junction, NAV-5's test: Ash Road, Beech Road and Cedar Road meet, each with a dead end at its other end;
* a road that bends from east to north before a T-junction: Bend Lane, meeting Top Road;
* a road that turns sharply at a junction keeping its name: Turn Street, with Straight Road going on ahead;
* a staggered crossroads: North Lane and South Lane joining Market Street 15 metres apart;
* a dual carriageway with a road crossing it: the Bypass, two one-way carriageways 16 metres apart, splitting from and joining a single road at each end, crossed by Cross Road;
* a roundabout with four exits: North, East, South and West Avenue, drawn clockwise, as traffic goes in Great Britain;
* a one-way street: Narrow Street, from Church Road back to Church Road;
* a dead end: Quiet Close, off Church Road, with a turning circle;
* a loop: Loop Road, leaving Stem Road and coming back to the same point;
* a bus stop beside Long Road, not on it, as Great Britain draws them;
* a pedestrian crossing, a zebra, on Long Road;
* a bridge over a river: Long Road over the Little River, which flows south into the Wide River, a confluence;
* a footpath joining a road: an unnamed footpath off Long Road, said by its kind;
* a level crossing and a station: the made-up railway, the Heath Railway, crossing Long Road, with Heathfield station beside it;
* a road running off the sample's edge into the second sample pack: Long Road crosses from network-west into network-east, and ends at a T-junction with Far Lane.

Two of the plan's cases are already in the repository's real samples, so they are not made up:

* a river into the sea: the Lymington River reaching the Solent, in the Lymington sample (osm-raw and lymington-coast);
* three counties meeting at a tripoint: Hampshire, Wiltshire and Dorset, which meet at one point in the test pack's hampshire-wiltshire sample, near Martin. That sample also has 20 other tripoints of its counties, and Hampshire is whole, so going round it can be tested.

### 9.3 The test packs that use them

When the network stage can be written into a pack (P5-T1i), two small regional packs are added: test-network and test-network-east, each with one sample box's coverage, built once per test run like the regional test pack. The regional test pack also gets the network stage, over its real samples, so the stage is tried on real data in every test run.

## 10. New words for the glossary

* Name change point: in network mode, a point on a line where the name, number or kind changes and nothing else meets. It is stored like a junction with two links, but travel passes through it, saying the new name.
* Edge point: in network mode, the end of a link where it leaves a regional pack's coverage. Travel carries on there along the same road in the pack that covers the next stretch (P5-T1j).

## 11. The work items in order

* P5-T1b, the samples: section 9. Sonnet.
* P5-T1c, roads and paths: sections 2.1, 3 and 4. The stage, network.yaml, the reading, junctions, links, name change points and bearings, with tests on the made-up town and on the real samples.
* P5-T1d, awkward places: sections 5.1 to 5.3 and 5.7.
* P5-T1e, stop points: section 5.4.
* P5-T1f and P5-T1g, railways, waterways and the coastline: section 5.5.
* P5-T1h, borders: section 5.6.
* P5-T1i, the pack: section 6 and the test packs of section 9.3. pack-format.md gains the network records.
* P5-T1j, joining across packs: section 7.
* P5-T1k, the quality report: section 5.7.
* P5-T1l, the Hampshire trial and England's estimate: section 8.

## 12. Risks

* Size, section 8. The class of each link lets paths and service roads be left out by a setting.
* OpenStreetMap's faults. Roads that should meet but do not share a point, dual carriageways drawn oddly, and roundabouts drawn as separate ways that do not close. Each is counted or listed in network.json, and put right by general rules, never road by road.
* City centres. Many short links can make merged junctions too large; group_m stops them at 50 metres, and the report lists where.
* Railway yards and sidings, left out by the service tag. Lines with three or more tracks may pair only two; the report lists railway junctions closer together than 50 metres, so such places can be found.
* Rivers drawn against the flow. A few OpenStreetMap ways are drawn upstream. The report lists waterway links that flow into a dead end that is not a mouth, which is where such faults show.
