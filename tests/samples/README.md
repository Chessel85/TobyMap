# The test pack's samples

These small files are built into the test pack by `python -m mapdata build test` (architecture 11.1, P1-T3). The settings are in `mapdata/config/packs/test.yaml`, and the sources, with their licences, in `mapdata/config/sources.yaml`. Continuous integration builds the test pack on every push, and the tests build it once per run, so the automatic tests never need the data folder.

## The files

* `world-naturalearth-110m.geojson`: Natural Earth's 177 countries at 1:110 million, public domain. Ids are "ne:" and the country's three-letter code.
* `oceans-vliz-atlantic.geojson`: the North and South Atlantic Oceans from VLIZ Global Oceans and Seas, version 1, CC-BY 4.0. Simplified to 0.05 degrees, and to 0.002 degrees around England, France and the Channel. Small islands are left out.
* `osm/`: OpenStreetMap areas, ODbL 1.0, © OpenStreetMap contributors. Each file says so in its "licence" member.
  * `england-france-channel.geojson`: countries, regions and counties, simplified to 0.001 degrees (about 100 metres).
  * `isle-of-wight-solent.geojson`: the same areas at 0.0001 degrees (about 10 metres).
  * `fiji.geojson`: Fiji either side of the 180 degree line, at 0.001 degrees.
  * `bering-strait.geojson`: Russia and the USA, with Big and Little Diomede, at 0.002 degrees.
  * `antarctica-south-pole.geojson`: Antarctica south of 86 degrees south.
  * `niagara-falls.geojson`: Canada, Ontario, the USA, New York and their counties at Niagara Falls, at 0.0001 degrees.
  * `southampton-itchen.geojson`: the River Itchen through Southampton (a line, in the layer rivers), Longbridge Lake (an area, in lakes) and Southampton Central station (a point, in stations), read from the planet file of 26 October 2026 with GeoDesk and simplified to 0.0001 degrees (P2-T10c). They are for the tests of Crossed and passed (ANN-2) only. The world pack gets rivers and railways in Phase 3. Their layers are in `mapdata/config/layers/samples.yaml`, used by the test pack only. Made by `tools/make_itchen_samples.py`, which needs the planet file.
  * The Phase 3 samples (P3-T0d), read from the planet file of 26 October 2026 with GeoDesk by `tools/make_phase3_samples.py`, which needs the planet file and takes under a minute. Running it again makes the same files byte for byte.
    * `hampshire-wiltshire.geojson`: England and its 21 counties cut to a box round Hampshire and Wiltshire, at 0.001 degrees, keeping shared borders. England here is the counties joined, so it holds each of them. Before it, the Channel sample's box ended at 51.3 degrees north, cutting Wiltshire in two.
    * `switzerland-neighbours.geojson`: Switzerland and Liechtenstein whole, and France, Germany, Italy and Austria cut to a box round them, at 0.002 degrees, keeping shared borders. France has the same id as in the Channel sample, so it stays one area. France, Germany, Italy and Austria carry local_lang, the language of their local name (P3-T12b), added on 14 November 2026 by running the tool again, which changed nothing else.
    * `rhine.geojson`: the Rhine from Basel to Schaffhausen, where it is the border of Switzerland and Germany, at 0.0002 degrees, in the layer rivers.
    * `new-forest.geojson`: the New Forest National Park, which overlaps Hampshire and Wiltshire, in the layer national_parks, and Brockenhurst station, inside both the park and Hampshire, so "up" from it offers both (P3-T6a), in the test pack from P3-T3, for INF-5's overlaps and NAV-4's ambiguous up. Its layer is in `mapdata/config/layers/samples.yaml`, as national parks come to the real packs in Phase 4. It is not cut to the coast, so a little of it is in the North Atlantic.
    * `distant-parts.geojson`: the regions French Guiana and Hawaii, from the world build's areas cut to the land, simplified to 0.01 degrees. Natural Earth's France, which the test pack's France takes over, holds French Guiana, and its United States holds Hawaii, so the distant-parts stage finds both. French Guiana, a named exception in the territories list, found by its Wikidata link, becomes an area of its own in the Countries layer, named after its region (DP191); Hawaii stays in the United States (DP335).
    * `bay-of-biscay.geojson`: the Bay of Biscay as OpenStreetMap has it, an area (layer seas).
    * `territorial-waters.geojson` (P4-T12a, DAT-15): France's territorial waters off the west of Brittany, in the layer territorial-waters: the test pack's own France there, from the Channel sample, widened by 0.2 degrees, less the land, simplified to 0.002 degrees, as the territorial-waters stage makes them from OpenStreetMap's area. Made on 21 November 2026 by a script kept in no file, from the test pack's working folder; its about member says so.
    * `shared-names.geojson`: two Parises, two Portlands, two Newports, and São Paulo the city and the state (layers towns and regions), each with "where" to tell them apart, for the tests of search, in the test pack from P3-T8. The towns keep their population from OpenStreetMap, which counts towards their importance in search.
  * `crimea.geojson` (P3-T2c): Ukraine and Russia cut to a box round Crimea, both holding Crimea, as their OpenStreetMap outlines do (DP119), with Ukraine's Autonomous Republic of Crimea and Sevastopol, simplified to 0.002 degrees. Made by `tools/make_crimea_samples.py` from the world build's working data (the planet file of 26 October 2026), without reading the planet file: Ukraine's land as the build cut it to the coast, and Russia's own land there with the land of Ukraine's that Russia's outline holds added. The disputes stage makes Crimea a disputed area of its own from them.

* `naturalearth-disputed-crimea.geojson`: Natural Earth's Crimea, from its breakaway and disputed areas at 1:10 million, with its note, simplified to 0.01 degrees. Public domain. Made by `tools/make_crimea_samples.py`.
* `wikidata/`: facts from Wikidata, CC0, for the test pack's wikidata stage (P3-T2a), read offline, as the tests never use the network. Made by `tools/make_wikidata_samples.py`, which needs the data folder and the internet, on 13 November 2026.
  * `links.yaml`: each sample feature's Wikidata link, as the samples have none of their own: Natural Earth's countries from Natural Earth's own links, and the OpenStreetMap areas from OSM's wikidata tags, as kept in the world build.
  * `facts-sample.jsonl`: the facts of those items, and of the items found by name, in the same form as the build keeps them in the data folder.
  * `names-sample.jsonl`: the items with the names of the samples' oceans and seas, for matching by name and place.

Together they are about 5.2 MB.

## How the samples fit together

Each OSM file has a "box", the rectangles it covers. The samples are read least detailed first. Inside each box, the sample replaces the areas read before it in the same layers, so the most detailed wins, as the most detailed pack will (AD-14). An area with the same id as an earlier one, or that names it in "replaces", takes over what is left of it outside the box. So the United States is one area: Natural Earth's shape, with OSM's at Niagara Falls and in the Bering Strait. The land is then taken out of the oceans.

## How they were made

They were made once, on 3 November 2026, by a script that is not kept in the repository, because it read spike S2's packs in format 1, which the pipeline no longer reads.

* The OSM samples except Niagara Falls were cut from spike S2's packs: stage 1 (1 November, the planet file of 20 October 2025) for England, France and the Isle of Wight; stage 3 (2 November) for Fiji, the Bering Strait and Antarctica. Each area's pack tiles inside the box were joined, and each layer simplified with shared borders kept (Shapely's coverage_simplify). The parent of each region and county is the area of the layer above that holds most of it.
* Niagara Falls was read from the planet file of 26 October 2026 with GeoDesk, in a few seconds.
* Natural Earth and VLIZ came from the data folder's downloads, fetched with `mapdata fetch`.

When the base pack lite exists (P1-T4), the samples can be cut from it instead, and the script kept in tools.

## The Phase 4 samples (P4-T0e)

Street-level samples for the test region, read from the planet file of 26 October 2026 with GeoDesk by `tools/make_phase4_samples.py`, which needs the planet file and the land polygons in the data folder and takes under a minute. Running it again makes the same files byte for byte. All are ODbL 1.0, © OpenStreetMap contributors, and say so in their "licence" member. The sources are `sample-osm-raw` and `sample-outline` in `mapdata/config/sources.yaml`.

* `osm-raw/`: OpenStreetMap objects as GeoDesk gives them, not finished features. Each file has licence, about and box (one box, west, south, east, north), and one feature to a line. Each feature's properties are osm ("n", "w" or "r" and the id), kind (node, way or area) and tags (every tag). Sorted by kind then id. Coordinates are OSM's own to 7 decimals. Administrative boundaries are simplified to 0.0001 degrees, national parks and protected areas to 0.0005. Left out, as no stage reads them: building outlines (a building that is also a shop, a cathedral or the like is kept), objects with no tags, relations that are not areas (routes), boundaries that are not administrative, national parks or protected areas (time zones, police and fire areas), and other areas more than 0.5 degrees across (the island of Great Britain). Each box is a whole number of pack tiles at tile level 14. Together about 5.1 MB.
  * `winchester.geojson`: pack tile x 8132, y 12839: west -1.31836, south 51.05347, east -1.29639, north 51.06445. OpenStreetMap has no unparished area and no level 10 area that reaches this box (the Itchen Valley parish's outline only touches its bounds), so the City of Winchester district (level 8) is the only local authority area here.
  * `brockenhurst.geojson`: pack tiles x 8118 to 8120, y 12817 to 12818: west -1.62598, south 50.81177, east -1.56006, north 50.83374. This is larger than the designed box (x 8119 to 8120, y 12817), moved out by one tile west and one tile north, because the designed box holds no named pond and only one parish. The larger box holds Mirror Pond and the parishes of Brockenhurst and Denny Lodge, with the New Forest district and National Park.
  * `lymington.geojson`: pack tiles x 8121 to 8122, y 12810 to 12811: west -1.56006, south 50.73486, east -1.51611, north 50.75684. OpenStreetMap has no named place=islet or place=island anywhere near the Lymington coast, so the box holds salt marsh, the harbour, slipways and shore paths but no named islets.
* `osm/channel-islands.geojson` (P4-T13b): the 78 islands of the Islands layer inside OpenStreetMap's Channel Islands (osm:r6031891), Sark among them, and the countries Guernsey and Jersey, from the Western Europe trial's working data of 21 November 2026 (the planet file of 26 October 2026), simplified to 0.0001 degrees; with the group of islands the island-groups stage made from them, in the layer island-groups. Made on 26 November 2026 by a script kept in no file; its about member says so. It is for the tests of the island-groups stage only, and not yet listed in the test pack's settings. About 0.1 MB.
* `osm/lymington-coast.geojson`: the United Kingdom, England and Hampshire (ids osm:r62149, osm:r58447, osm:r172799) cut to the land polygons inside the Lymington box, at 0.00001 degrees, keeping shared borders. There are no named islands in it (none exist there in OpenStreetMap) and the box does not reach the Isle of Wight. It is not yet listed in the test pack's settings.
* `outlines/test-region.poly`: a .poly file with three sections, each a sample box shrunk by 0.001 degrees, so exactly the sample boxes' pack tiles at level 14 are covered.

## The network samples (P5-T1b)

A made-up network town for the tests of network mode, drawn by `tools/make_network_samples.py` (design docs/plan/p5-t1-design.md section 9). Nothing in it comes from OpenStreetMap: the names are made up, and the files are the repository's own, under GPL-3.0, as their "licence" member says. The tool needs nothing outside the repository, and running it again makes the same files byte for byte; tests/tools/test_network_samples.py checks so, and checks each case below from the shared points alone.

The files are in the raw samples' form (the osm-raw format above): every object of the town that meets the box, one feature to a line, each with osm, kind and tags. Ways that meet share exactly the same coordinates, to 7 decimals, as GeoDesk gives them, and untagged points of ways are not features. The numbers are made up, from 9100000001 for ways and 9200000001 for points. They are in a folder of their own, not osm-raw, so the regional test pack does not change.

* `network/network-west.geojson`: pack tiles x 8122 to 8123, y 12815 to 12816 at tile level 14: west -1.53809, south 50.78979, east -1.49414, north 50.81177. On the land of the New Forest, between Brockenhurst and Beaulieu, away from the other samples. The whole town but Far Lane.
* `network/network-east.geojson`: the two pack tiles east of it, x 8124 to 8125: east -1.45020. Long Road, which crosses into it, and Far Lane.
* `outlines/network-west.poly` and `outlines/network-east.poly`: each box shrunk by 0.001 degrees, the outline of a small regional pack each (P5-T1i).
* `outlines/borders-east-hampshire.poly`: a box round Hampshire's east border, west -1.05, south 51.0, east -0.701, north 51.4, the outline of the borders test pack (P5-T2l). Its east edge is just inside the Hampshire and Wiltshire sample's.

The cases, each far enough from the others that its junctions are exactly as drawn. Places are in metres east and north of the west box's south-west corner.

* A three-road junction, NAV-5's test: Ash Road, Beech Road and Cedar Road meet at 350, 1000, each with a dead end at its other end.
* A road that bends from east to north before a T-junction: Bend Lane sets off east from 850, 900, bends, and its last 250 metres run due north to Top Road at 1050, 1200.
* A road that turns sharply at a junction keeping its name: Turn Street comes north to 1750, 1000 and leaves it to the south-east, a turn of about 143 degrees, while Straight Road goes on ahead to the north.
* A staggered crossroads: North Lane joins Market Street at 2600, 1000, and South Lane 15 metres further east.
* A dual carriageway with a road crossing it: the Bypass, a single road from 100, 350, splits at 250, 350 into two one-way carriageways 16 metres apart (eastbound to the south, westbound to the north, as traffic keeps left), which join again at 850, 350. Cross Road crosses both at x 500, sharing a point with each.
* A roundabout with four exits: a ring of radius 20 metres round 1350, 350, drawn clockwise, as traffic goes in Great Britain, with North, East, South and West Avenue leaving it.
* A one-way street: Narrow Street, one way from Church Road at 2000, 250, round to Church Road at 2000, 450.
* A dead end: Quiet Close, off Church Road at 2000, 150, with a turning circle at its end.
* A loop: Loop Road leaves the end of Stem Road at 2700, 300, goes round a circle of radius 100 metres, and comes back to the same point.
* A bus stop: Heath Corner (stop A), 12 metres beside Long Road at x 600, not on it, as Great Britain draws them.
* A pedestrian crossing: a zebra, a point of Long Road at x 900.
* A bridge over a river: Long Road's bridge from x 1290 to 1310, over the Little River, which shares no point with it and flows south into the Wide River at 1300, 1500, a confluence.
* A footpath joining a road: an unnamed footpath off Long Road at x 1700.
* A level crossing and a station: the Heath Railway crosses Long Road at x 2200, at a point they share, tagged as a level crossing, with Heathfield station 30 metres beside the line.
* A road running off the sample's edge into the second sample pack: Long Road, at y 2150, crosses from network-west into network-east and ends at a T-junction with Far Lane at x 3600.

Two of the Phase 5 plan's cases are in the real samples already, so they are not made up:

* A river into the sea: the Lymington River reaching the Solent, in `osm-raw/lymington.geojson`, with the land at about 1 metre in `osm/lymington-coast.geojson`.
* Three counties meeting at a tripoint: Hampshire, Wiltshire and Dorset meet at one point near Martin in `osm/hampshire-wiltshire.geojson`, which has 20 other tripoints of its counties, with Hampshire whole.
