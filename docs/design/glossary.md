# Glossary for reports and documents

This glossary is for the words Claude Code uses in build reports, spike findings, design documents and answers to the product owner. Each word has one meaning. When a report needs an idea that isn't here, add a word here first, then use it.

The user glossary in the application's Help is a separate thing (UX section 15). It explains words that users meet, such as bearing and step.

## Words not to use on their own

* Piece: it has been used for land tiles, pack records, tile entries and parts, so it is never used in a report. Say which of those is meant.
* Box: say reading box or bounding box.
* Tile: say land tile or pack tile.

Older documents written before this glossary, such as architecture section 6 and the S2 findings, still say "piece". They are brought into line when they are next edited.

## Places and shapes

* Area: one administrative area from OSM, such as a country, region or county. Before trimming, its boundary includes the sea out to 12 nautical miles.
* Level: OSM's administrative level. In the builds so far, level 2 is countries, level 4 is regions (such as Scotland) and level 6 is counties and similar (such as Highland).
* Layer: all the areas of one kind in a build, such as the Countries layer. A layer can hold lines or places instead of areas.
* Line: a feature with length but no area, such as a line of latitude or the date line. Build reports count a line layer in lines.
* Place: a feature at one position, such as a railway station. Build reports count a point layer in places, because "point" means a corner on an outline.
* Local name: a feature's name in the place's own language, as OpenStreetMap's name tag gives it, such as Deutschland. A pack holds it beside the English name where the two differ (DP172).
* Language of a name: the language a local name is written in, as a code such as "de" for German, worked out by the build from OpenStreetMap's tags (P3-T12b). The web version marks a name with it, so a screen reader can read the name in its own language.
* Shape: everything an area covers, all its parts together.
* Part: one separate bit of a shape, which doesn't touch any other bit of the same shape. The British mainland is one part of the UK's shape, and Skye is another. Land that is in no area is also counted in parts.
* Point: one corner on the outline of a shape. The number of points is a measure of how detailed, and how large, a shape is.
* Border: the line where two areas meet on land.
* Coast: where an area meets the sea, after trimming.
* Territorial waters: the sea within 12 nautical miles of a country's coast, which is part of the country. OpenStreetMap's area of a country includes them; the build cuts them off the country at the coast and keeps them as a layer of their own, named such as "Territorial waters of France" (P4-T12a, DAT-15). Two countries' territorial waters can overlap where their claims do.
* Stretch of coast: a length of an area's coast on one sea, between two neighbours or between a neighbour and the place where the sea changes, such as Hampshire's coast from Southampton to Portsmouth. A stretch is split where its sea changes, and a stretch under 20 kilometres with the same neighbour at both ends, as on an estuary across a border, is joined to the stretch beside it (P4-T14i). The coast round an island has no ends, and is not a stretch. A neighbour's sliver on the shore, under 0.05 square kilometres, counts as sea, and a break in the coast under 100 metres is joined over (P3-T30b; the PO, 20 November 2026).
* Coast of islands: the part of an area's coast that goes round its islands, with no ends. In Bordering it is one item under Coast, which opens to the islands with 1 kilometre of coast or more (P3-T30b).
* Shared island: an island whose land is in two countries, with a border across it, such as Märket, shared by Sweden and Finland.
* The 180 degree line: the meridian at 180 degrees east and west (the antimeridian). OSM splits every shape that crosses it, so Fiji's shape has parts either side.
* Artificial edge: an edge of a shape that is only there because the shape was split, along the 180 degree line or at the South Pole. It is never a border or coast, never announced and never outlined (AD-17).
* Ellipsoid: the shape the application uses for the Earth, a ball slightly flattened at the poles, called WGS 84. Every distance, bearing and step is worked out on it (AD-7). A perfect ball, the sphere, is wrong by up to about half a percent.
* Move path: the line a step follows, as a list of positions no more than 10 km apart, so it bends with the Earth. Phase 2 uses it to find what a step crossed and passed.
* First-level divisions, Second-level divisions, Third-level divisions, Fourth-level divisions: the names of the layers of government, which were Regions, Counties, Districts and Parishes (DP229, P4-T17bb). The layer ids stay as they were. A single area is still said in its country's own words, such as "Somerset, county of England". Packs built before this carry the old names; the core says the new names for these four layers whatever the pack holds.
* Counties record: the list, in mapdata/config/county_levels.yaml, of which levels make up each country's Counties layer (DP101). The build writes it for each country it read whole, marked "worked out"; a corrected entry is never overwritten.
* Tiers record: the list, in mapdata/config/tiers.yaml, of the tiers, highest first, and of which tier each layer's areas take, in each country or one by one (P3-T17). The writing stage reads it. It is written by hand, but for its names section, which mapdata tier-names writes from Wikidata (DP181).
* Tier name: what a tier is called in one country, such as state in the United States or province in Canada, from Wikidata's kind of each area, kept in the tiers record (DP181). Details says it in place of the tier's own word: Kansas, "state of the United States".
* Official name: an area's formal name, such as Republic of Malta, said only in Details. The area is said by the name people use, Malta. Where two areas of one name are in one list of the Information panel, such as Malta the island and Malta the country, each is said with its kind (DP242); in the place said, the name is said once (DP249).
* County areas set aside: the areas at each country's county levels, which the reading stage saves to disk in a file for each country, so that the countries can then be sorted one at a time (P3-T1c).
* Tier: where an area sits in its own country's government, such as country, constituent country, county or district. It is set by the tiers record, mapdata/config/tiers.yaml, beside the counties record, not by the OSM level alone, because the same level means different things in different countries: England and the French region Brittany are both level 4, but England is a constituent country of the United Kingdom (DP165).
* Ocean: one of the VLIZ ocean regions, such as the North Atlantic Ocean, the top of the water hierarchy. The Oceans and seas layer holds them, with the Caspian Sea.
* Sea: a named sea, gulf, bay, strait, sound, channel, fjord, lagoon or inlet below the oceans, in the Seas, bays and straits layer (P3-T1b). Its type says which.
* Marine area: one of Natural Earth's areas of water, the source of the seas. Some name a sea; Natural Earth's own oceans and its unnamed areas name none.
* Continent dividing line: a line set in the pipeline's settings along which a country is split between two continents, such as the Ural Mountains through Russia (DAT-12).
* Landmass: all the land parts that touch each other, however many countries or regions they are in. Britain is one landmass; so is Eurasia.
* Unnamed island: a landmass of at least 1 km2 that no island area or island point in OpenStreetMap names. TobyMap says "Unnamed island".
* Continent area: one of the rough areas, in mapdata/config/continents.yaml, that say where each continent is. A country goes to the continent whose area holds most of its land. For the few countries split between two continents, such as Russia, the edges of the areas are the continent dividing lines (P3-T1e).
* Distant parts: a group of a country's parts more than 300 km from the rest of it, on a different continent from the country's largest part, such as the Canary Islands for Spain or Hawaii for the United States. Each is an area of its own in the Countries layer, named after its region, with its country as its sovereign state (DP191), and goes to the continent it is in (DP88). A group on the country's own continent, such as Alaska or Corsica, is not a distant part.
* Integral part: a place legally as much part of its country as its capital, even with special arrangements, such as the Canary Islands, Ceuta or Hawaii. Its sovereign state is said after it (DP199).
* Dependent territory: a place that belongs to a country but is not part of it, usually with its own government, such as Jersey, the Falkland Islands or Puerto Rico. Its sovereign state is not said, and Details gives its status (DP199).
* Territories list: the build settings file, in YAML, giving each integral part and dependent territory with its sovereign state and legal status, and whether the sovereign state is said (DP199).
* Enclave: an area wholly surrounded by one other country, such as Llívia in France, or San Marino in Italy (DP207).
* Exclave: a part of a country with a land border, cut off from its main part by another country, such as Llívia for Spain, Ceuta, or Kaliningrad. Islands with no land border are not exclaves (DP207).
* Mountain range: an area in the Mountain ranges layer, from the GMBA Mountain Inventory, cut to the land. Ranges sit inside other ranges, such as the Bernese Alps in the Western Alps in the Alps, and each names the one above it.
* Physical region: an area in the layer of deserts, plateaus, plains and other regions, from Natural Earth, cut to the land, such as the Sahara or the Iberian Peninsula.
* Peak: a named mountain top of 1,000 metres or more from OpenStreetMap, a place in the Peaks layer, with its height.
* River: a feature in the Rivers layer: all the OpenStreetMap ways of one river, found by its Wikidata link, joined end to end in the direction the water flows. A river with branches, such as a delta, has several lines.
* Section of a river: an OpenStreetMap relation for part of a river, such as the Upper Rhine, whose ways are the river's. It is left out, as the river has them.
* Lake: a feature in the Lakes layer: a named lake, reservoir or lagoon of 10 km2 or more from OpenStreetMap, as one area, even where it crosses a border.
* Road: a feature in the Motorways and trunk roads layer: all the OpenStreetMap ways of one road number, such as the M3, in one country, joined into lines. A motorway is mapped as two carriageways, so it is often two lines side by side.
* Railway line: a feature in the Main railway lines layer: all the OpenStreetMap ways of one main or high-speed railway, by its name, in one country, joined into lines. A line mapped one track at a time has a line for each track.
* Unnamed link: a road or railway way with neither number nor name, such as a slip road. It joins the road or railway line it meets end to end.
* Reach (of a town): how far from a town's point you can be and still be near it, from its population: 25 metres times the square root of it, at least 2 kilometres and at most 30. Space and Go to say "Near" and the town's name within it.
* Point of interest category: the friendly kind of a point of interest, such as bus stop, bench or post office, from the category table, mapdata/config/poi_categories.yaml (P4-T1f). A point of interest is a place in one of a regional pack's four layers of them (stops, shops-food, services and street-furniture), and is said with its category after its name: "Broadway (Stop E), bus stop".
* Building: in a regional pack's Buildings layer, a named building that is not already a point of interest, kept as a place inside it, with no outline (P4-T17aw). It is said with its kind where OpenStreetMap gives one: "Guildhall, town hall", or "Bishop's Palace, building". A building with no name is left out.
* Town: a place in the Cities and towns layer: an OpenStreetMap city or town, with its population and the areas it is in.
* Outlet point: the point HydroLAKES gives for each lake, where the lake flows out. It can be kilometres down the lake's river, so the lakes check also looks for the lake by its name.
* Rehearsal: running one new stage on the world's data already on disk, such as the countries from the last world build's join, without a world build, to find its time and its problems before the world build does.

## OpenStreetMap data

* Node: one point in OSM, with its latitude and longitude.
* Way: a line in OSM, made of nodes in order. A stretch of border between two counties is one way.
* Relation: a group of ways in OSM, together with what they make. A county's boundary is one relation, made of the ways around it.
* Planet file: the whole of OpenStreetMap in one download, made each week and named by its date, such as the planet file of 26 October 2026. It is about 96 GB, and is kept in the data folder.
* GeoDesk library: a copy of one planet file, converted by the GeoDesk program so that a build can search it quickly. A build can then find, for example, every country's boundary without reading the whole planet file. It is one file ending in .gol, of about 140 GB, and is made once for each planet file. Making it takes some hours and most of the laptop's memory.

## The land polygons

* Land polygons: the worldwide OSM product that holds all the land in the world, with the sea removed (AD-15).
* Land tile: one shape in the land polygons file. It is a whole small island, or a slice of a bigger island or a continent, cut along the lines of latitude and longitude at every whole degree. No land tile is bigger than one degree each way, and neighbouring land tiles overlap very slightly.
* Reading box: a rectangle, given by its west, south, east and north edges in degrees, that says which land tiles a build reads. They are listed in the build's configuration, such as mapdata/config/s2_stage1.yaml.
* Land index: the land polygons converted once, after each download, into a form a build can read in part: the bounding box of every land tile in one list, and the land tiles themselves one after another. A build finds the land tiles in its reading boxes from the list and reads only those. It is kept in the data folder's tobymap\working folder.
* Gap: land in a country that is in none of the areas chosen so far for a layer. After Belgium's provinces, the Brussels-Capital Region is a gap, because it is in no province.
* Sliver: a thin part of a gap that is there only because two outlines do not quite match, such as an area's coast in OSM and the coast of the land polygons. Slivers are measured and counted, but they are not missing areas.
* Grid square: one square of a grid along lines of latitude and longitude. A large shape is cut along the grid so that each step works on a small part of it. In the counties step, the grid squares are a quarter of a degree each way.
* Face: in one grid square of the base pack lite's build, a part of the grid square bounded by the outlines of the land, the countries, the regions and the oceans, with no outline crossing it. Each face is wholly inside or wholly outside each area, so it is named by testing one point inside it. Together, the faces cover the grid square with no gaps.
* Unclaimed land: land that is in no country and is too big or too wide to be a sliver, such as Bir Tawil between Egypt and Sudan, or a small island outside every country's boundary. It is announced as "Unclaimed" (DP114), and the build lists every one for the PO to review.
* Disputed land: land that more than one party claims and that the base pack lite holds as an area of its own, such as the West Bank and the Ilemi Triangle (DP120). Its record is marked disputed, so a later phase can list all disputed areas (DP119). It is announced by its name, not as "Unclaimed".
* Claimant: a country that claims disputed land. Land two countries both hold in OpenStreetMap, such as Crimea, is a disputed area of its own, with both countries as claimants, given equal credit and listed in the order of their names (P3-T2c, DP119).
* Source's view: what a source says about who holds and who claims disputed land, such as Natural Earth's "Administered by Russia. Claimed by Ukraine." Details gives it with the source's name (ANN-6, DAT-8).
* Condominium: land that two countries hold together, such as the Moselle between Germany and Luxembourg (DP117). It is one area in the Countries layer, held by both, but not a country of its own: it is said "Moselle condominium, shared by Germany and Luxembourg", and the world tree and hierarchy mode put it under each owner, not among its continent's countries (P3-T28f, R1).
* Bounding box: the smallest rectangle, with edges along lines of latitude and longitude, that contains a shape.
* Trimming: removing the sea from an area by keeping only the land tiles inside it, cutting those that cross its boundary.

## Packs

* Pack: one file of map data that the application reads (AD-5).
* Record: one named, compressed item in a pack, such as the manifest, the list of areas, or one pack tile. The application reads a pack one record at a time, from disk or later over the internet.
* Directory: the list at the end of a pack of every record's name, where it starts and how long it is. A reader reads it first, then only the records it needs.
* Manifest: the record that describes a pack: its name, sources, licence, and how it is laid out.
* Feature record: what a pack holds about one area apart from its shape, such as its names, type, size and the country it is in.
* Feature number: a feature record's number within one pack, which tile entries use to say which area they belong to. It is not the identifier, which stays the same in every pack.
* Feature table: the list the application keeps in memory of every feature in a pack, with its feature number, identifier, layer, width and bounding box, so it can choose what to draw and say without reading feature records. From pack format 5 the pack stores it, as a few records, and the application reads them in one go (P4-T3f, DP225). A pack of format 4 or before has it made by reading every feature record when the pack is first used, which P4-T3d found too heavy for the England pack.
* Feature group: about 256 feature records stored together as one record, chosen by the identifier. The application reads feature records a group at a time, as needed, and keeps only the groups and feature records it used most lately (P4-T3f).
* Format number: the number at the start of a pack that says how it is laid out. Packs from Phase 1 on have format 2. Format 1, the spike S2 packs, is no longer read.
* Check number: a short number stored for each record, worked out from its bytes. If a record is damaged, its bytes no longer give the same check number, so the damage is found when that record is read, and the rest of the pack can still be used.
* Checksum: a long number worked out from every byte of a whole pack, kept in a small file beside it and later in the catalogue. After a download, the application works it out again; if it differs, the download is damaged or incomplete.
* Byte source: where a pack's bytes are read from: a file on the desktop, the browser's private storage in the web version, and later the internet. The pack reader works the same with any of them.
* Compact coordinates: the way a pack stores each point of a shape, as a whole number of ten-millionths of a degree (about 1 cm), and as the difference from the point before. It makes packs about five times smaller.
* Read: fetching one record from a pack. In the web version, each read will be one download, so the number of reads matters.
* Pack tile: one cell of the grid that a pack's shapes are stored in. Each pack tile is stored as one record.
* Tile level: the size of a pack tile. At tile level 3, a pack tile is 45 degrees wide and 22.5 degrees tall. Each level up halves both, so one pack tile is split into four. A pack tile is split only where a shape in it has more than 4,000 points, so pack tiles are small where coasts are detailed and big elsewhere.
* Tile entry: what one pack tile holds for one area. It is either the part of the area's shape inside the pack tile, or a covered note.
* Covered note: a tile entry that says an area covers the whole of a pack tile, so no shape needs storing there.
* Lookup: finding every area at a point. It reads at most one pack tile at each tile level.
* Decoding: turning a pack tile's stored bytes back into shapes that can be tested against a point. Compact coordinates must be decoded before use.
* Pack tile cache: the decoded shapes of pack tiles read recently, kept in memory, so a lookup nearby needs no reading or decoding.
* Drawing level: one degree of simplification of a pack's shapes, used to draw the map at a range of scales. Small parts are left out at each drawing level, so a frame stays quick to draw (architecture 6.9).
* Drawing tile: a pack tile holding the simplified shapes of one drawing level. Lookups and distances never use them, only the exact shapes.
* Base detail: how far the base pack lite's shapes are simplified, about 100 metres (DP112). No point of a border or coast moves further than that. Lookups and distances use the shapes at base detail; the drawing levels are simplified further from them.
* Base pack lite: the Phase 1 world pack, with countries, first-level divisions, oceans and seas, cut to the coast. The full base pack replaces it in Phase 3.
* Test pack: a small pack built from samples kept in the repository, so the automatic tests never need the data folder (architecture 11.1).
* Base pack: the complete world pack from Phase 3, which replaces the base pack lite. It adds continents, named seas, mountain ranges, major rivers, lakes, roads and railways, towns and cities, facts from Wikidata, the relationships and the search index (DAT-1).
* Regional pack: a pack with street detail for one region, such as the England pack: every administrative level, every road and path, land use, parks, school grounds and points of interest (DAT-2). Where it covers a place it answers; elsewhere the base pack does (AD-14, PLT-4).
* Great Britain pack: a regional pack for England, Scotland and Wales and their islands, planned for Phase 4 (DP223) and replaced there by the England pack; left for a later phase.
* England pack: the first regional pack, for England and its islands, built in Phase 4 (P4-T2; the PO, 26 November 2026). Its region outline is Geofabrik's outline of England.
* Region outline: the shape that decides a regional pack's coverage, from Geofabrik's boundary file (.poly) for the region, such as Great Britain. It is a buffer round the region's land, not a border, and no shape of it goes into the pack (P4-T1a).
* Coverage (of a regional pack): the covered pack tiles where the regional pack answers for its layers instead of the world pack. Elsewhere, and for layers it does not hold, the world pack answers (P4-T1a).
* Covered pack tile: a pack tile, at the coverage's tile level (12, about 6 by 5 kilometres, for Great Britain), that holds land inside the region outline, so the regional pack answers there. Four covered pack tiles that make one at the level above are listed as that one (P4-T1a).
* Partial (feature): a feature a pack holds only part of, because its coverage cut it, such as the United Kingdom in the Great Britain pack, without Northern Ireland (P4-T1a).
* Alias: another identifier of the same feature, kept in its feature record when matching gave it the world pack's identifier, such as a river read from a different OpenStreetMap way. A pack combined with the world pack finds the feature by either (P4-T1h).
* Unparished area: land in a district that is in no parish, said as one area of the parishes layer, so every point of a regional pack's land is in exactly one parish or unparished area (P4-T1b). In England it is named "Unparished area", in Scotland "Area with no community council"; Wales is wholly in communities. Details says it as "unparished area of" its district.
* Catalogue: the small file, catalogue.json, that lists every published pack with its size, date, checksum and where to download it (architecture 6.10).
* Pack manager: the dialog, on P, that lists the packs in the catalogue and installs, updates and removes them (PCK-2).
* Relationship: something the pipeline works out between two features and stores in the pack, so the application never has to: which areas contain a feature, its neighbours and the length of each shared border, how much of an area another overlaps, and which lines cross an area, in order (AD-8, architecture 6.5). Not to be confused with an OSM relation.
* Search index: the records in a pack that let the application find a feature by name, with accents, case and small misspellings ignored (SRB-1, architecture 7.9).
* Word list: part of the search index planned in P5-T13aw. It holds every different word of the names in a pack, each with how many names have it and where those names are kept. A search starts from the rarest word typed, and finds misspellings by comparing what was typed with the words in this list instead of with every name.
* Fact: a piece of information about a feature with its source and date, such as "Population 67 million (Wikidata, 2024)" (DAT-7).

## Building packs

* Settings file: one of the files in mapdata/config that say what a build does: sources.yaml for the sources, a layers file for each group of layers, and a pack file for each pack. docs/data-manager/configuration.md describes every setting.
* Importance record: the settings file mapdata/config/importance.yaml, which says how the shown-from stage ranks each point and line layer's features, most important first, such as villages by type then population (P4-T17bh).
* Per view: how many features of one layer a view should hold, 25 at first, set in the layer files; the shown-from stage gives each feature its shown from scale so a view holds about that many (P4-T17bh).
* Stage: one step of a build, such as reading the samples or writing the pack. A pack's settings file lists its stages in order.
* Correction rule: a rule in the correction rules file, mapdata/config/corrections.yaml, that renames a feature, leaves it out, changes its layer or kind, or sets its parent, so a data fault is fixed without editing a shape. Each names the feature by its identifier and gives a reason. The corrections stage applies them just before the pack is written, and lists each rule applied, and each whose feature was not found, in the build's log and in the quality report (DMT-4, P4-T4a).
* Fingerprint: a long number worked out from everything a stage uses: its settings, its sources, the stage before it and its code. If the fingerprint is the same as last time, the stage's kept results are used and the stage is skipped.
* Working folder: the folder in the data folder, tobymap\working, where stages keep their results between builds.
* Created files list: the list, in tobymap\created files.txt, of every file mapdata has made. mapdata overwrites only files on the list, and never deletes any.
* Run switch: continue.txt, in the repository's top folder. Its first line says whether a long build may carry on: only yes lets it; on no, or anything else, the build stops cleanly and keeps its finished work.
* Size trial: a pack built for one region, only to measure what each layer costs, so the size of the world pack can be estimated before it is built (P3-T1a).
* Sample region: a reading box elsewhere in the world, built in the same way as a size trial's pack, only to check and improve the estimate. Not to be confused with a sample in tests/samples.
* Padded copy: a copy of a pack made larger with records the application never reads, so a pack of a size not yet built can be tried for start-up, memory, download and storage.
* Region used as county: where no county level covers some land, the region itself stands in as its county there (DP101).
* Sample: a small file of areas kept in the repository, in tests/samples, that the test pack is built from.
* Light layer: a street-scale layer, such as streets, paths, land use or shops, whose features the relationships stage gives only the areas they are in or partly in, and for a line the boundaries it passes through, with no neighbours or overlaps, and which no area lists or counts (P4-T1k). The pack's settings name them.
* Batch: a group of light layers' features near each other, about 400,000 points in all, that the relationships stage relates together in one worker, so no process holds every feature at once (P4-T1l).
* Feature group: one of the groups a pack keeps its feature records in, each feature's group worked out from its identifier. The relationships and what each area holds are kept in the same groups.
* Time allowed: in mapdata tune-scales, how long one layer drawn alone, starting with no pack tile read, may take at the slowest of the places timed, 500 milliseconds unless you give another. A layer that takes longer inside its scale range is given a suggested scale range: the widest scale timed at which it, and every scale closer in, kept within the time allowed and the most features in view. Nothing changes until the data manager accepts it into the pack's settings file (P5-T10b).
* Features in view: in mapdata tune-scales, how many features of one layer drawn alone are on the map at a place and scale, each counted once however many shapes, lines or places it is drawn as. In view is the square the shown-from stage calls a view, twice the scale across, centred where you are; the window shows more round it. More than 25 is cluttered, unless you give another number, such as 25 bins, 25 bus stops, 25 lakes or 25 minor roads. An area layer with more inside its scale range is suggested a narrower one, even when it draws fast. Points and lines are held to about 25 a view already by their shown from scale, so their counts are said but do not narrow their ranges (P5-T10d).
* Peak memory: the most memory a stage used at any moment, said in the build log after each stage for the build's own process, its largest worker, and all of them together (P4-T1l).

## Testing

* Listening test: a program you run on your own headphones that plays sounds from different directions, asks where you heard each one, and saves your answers, so the sound settings are chosen from what you really hear (tools/listening_test).
* Sound model: one way of placing sounds in space that the listening test compares, such as stereo with a lower pitch behind, or HRTF.
* HRTF (head-related transfer function): placing a sound by how a real head and ears change it from each direction, recorded with a dummy head. It is made for headphones.
* Acceptance script: a small file of key presses and the announcements expected after each, tied to requirement IDs. It runs as an automatic test, and is also turned into the PO's checklist, so both check the same thing (architecture 11.3).

## Hosting and the browser

* Range request: asking a server for only some bytes of a file, given by where they start and end, instead of the whole file. In the web version, each read of a record over the internet is one range request.
* Web permission: a setting a server sends with each file (the Access-Control-Allow-Origin header) that lets web pages from other addresses read the file. Without it, the browser blocks the page from reading the file, even though the file downloads normally in a browser tab or on the desktop.
* Redirect: when one address sends the browser on to another server for the file. GitHub Releases and Hugging Face both do this, so every range request goes to two servers.
* Private storage: the browser's private file system for one web site (OPFS). Other sites and the user's own files can't see it. The web version keeps packs here so they work offline.
* Storage limit: how much the browser lets one web site keep in its private storage.
* Kept storage: private storage that the browser has agreed not to clear when the disk gets full. A site has to ask for it, and Firefox asks the user.
* Cache storage: a second store the browser keeps for one web site, for whole downloaded files. The web version keeps the voice here, so a later visit does not download it again.
* Thread: one line of work inside a program. A program with several threads can use several of the computer's cores at once.
* Cross-origin isolation: a setting a web site sends with its page (two headers) that lets the page's workers use several threads. Without it, a worker has one thread.

## Voice

* Phonemes: the separate sounds of speech, such as the five in Berlin: "b", "er", "l", "i" and "n". Piper is given phonemes, not letters. eSpeak NG works them out from the text.
* Label: a short piece of speech from the spatial voice, such as "Berlin", placed in space.
* Time stretching: making speech faster or slower without changing its pitch. TobyMap uses it to make the spatial voice faster than Piper can speak.
* Slice: in time stretching, a short length of the speech, 25 ms, long enough to hold a few repeats of the voice's wave. Time stretching keeps only some slices and fades each into the next.
* Gap: in time stretching, a quiet stretch between words, of 60 ms or more. Gaps are shortened before any slices are dropped.

## Using the application

* Earcon: a short sound that tells you something happened without speech, such as the tick or the blocked sound (SON-6).
* Moved: the earcon for a step that changed nothing, a click. Called Tick before 30 November 2026 (the PO); in the code its event is still tick.
* Blocked sound: the earcon for a step that could not be taken, such as at a pole. Nothing is spoken with it.
* Held key: an arrow key kept pressed so that it repeats. The steps are all made, but only the place where you let go is spoken (ANN-3).
* Click: the tick each step makes while a key is held, so you can hear the steps being made (DP129). The clicks keep their own even time, and never wait for the map to be drawn (DP140).
* Driving: moving on by itself, a step at a time, at a speed in steps a second, until a movement key stops it (NAV-14). Ctrl+Up starts it. Each move makes a click.
* Driving hum: the low, quiet sound, like an electric car, heard while driving. Its pitch rises with the speed (P5-T6f).
* Drawing: making one picture of the map. It has three parts: choosing the shapes in view and cutting them to it, projecting them onto the globe in screen pixels, and painting them. The first two are done by the core, the painting by the desktop or the web page.
* Key describer: a mode, switched on and off with Shift+F1, in which each key you press is described and nothing is carried out.
* Scale: how much of the map you see, said as a distance, such as "Scale 25 kilometres". Page Up makes the scale larger, so you see more; Page Down makes it smaller. It was called zoom until P4-T17an (R6), and the settings file still keeps the old name for it, so your settings survive.
* Maximum scale and minimum scale: the two ends of a layer's scale range, set in its settings in the layers list (SCP-7). The maximum scale is the most scaled in, the closest, so the smaller distance, such as 1 kilometre. The minimum scale is the least scaled in, the farthest, so the larger distance, such as 500 kilometres. (Swapped on 10 November 2026, P2-T18c: they were the other way round.) Outside its scale range, a layer is not drawn and not said, as if it were off (DP160).
* Shown from scale: the widest scale at which one feature is drawn and listed, worked out for each feature when the pack is built, so a view holds about 25 features of one layer, the most important first: at Scale 25 kilometres over Somerset the towns and larger villages, closer in the hamlets too. Only points and lines have one; areas keep the size rule. A layer whose features the build cannot tell apart, such as benches, gets none, and the build suggests a scale range for the whole layer instead. Search, Bookmarks and Run report are not limited by it (DP237, P4-T17bh).
* Contained by: the Information panel group, on Shift+4, that lists what is wholly inside the current feature, under a heading for each layer, such as "Contained by Somerset". It was called Contains; the name changed so it is not heard as what holds the feature (the PO, 2 December 2026). Its id in the code is still contains.
* Run report: the last line of an Information panel list of more than 25 items, after its first 25 in the group's order (under each layer or list heading, in Contained by, Overlapping, Passed over and Bookmarks). In Overlapping it also comes when some of a list is outside the map window, however few (P4-T17bd). Enter on it opens the report, a list of everything the group holds, which fills only the rows in view and says your position in it, such as "1 of 30,285" (DP227, DP233, DP235, DP236, P4-T17ba).
* Report: a dialog with every item of one list, each with its distance and direction to its centre, which can be put in order nearest first, by direction or by name, and filtered by name. Its names are read after it opens, so name order and the filter may wait for them for a moment (P4-T17ba).
* Crossing sound: the earcon a layer plays when a step crosses one of its lines, such as a line of latitude, or the border of one of its areas, such as a country's border (SCP-7).
* Map window: the part of the globe the map region shows, set by the scale, the size of the window and, with heading-up, the way you face. Nearby, look around and Contained by list only features with some part in it (P4-T17az, DP230).
* Hearing range: the distance at which a sound reaches the edge of the view. It is the scale distance, and the distance curve is measured against it (SON-9).
* Distance curve: how loud and how muffled a sound is for its distance within the hearing range.
* Orientation: which way you face, and so what "ahead" means for directions and sound. There are three: north-fixed, cardinal facing and free facing (NAV-12). F cycles them.
* Facing orientations: cardinal facing and free facing together, the two in which you can turn.
* Message box: a small box that opens over another to tell you something, with one OK button, such as when what you typed in Type a bearing or Go to can't be read. After OK, you are back where you were.
* Jump: going straight to a place without stepping, such as to typed coordinates, a click on the map, or Enter on an Information panel item (NAV-8, INF-10).
* Location history: the places you stopped at, before each step, jump, Go to and click (a held arrow key is one step, from where the hold started), which Alt+Comma and Alt+Full stop go back and forward through, and Ctrl+Shift+Space lists, newest first (NAV-10, DP142, DP158). Going back or forward, or Enter in the list, adds no place. A place whose areas are all in layers not shown, switched off or outside their scale range, is left out of the list and passed over by Alt+Comma and Alt+Full stop. It was called the position history. The announcement history, a list of everything said, is gone (DP158).
* Sound scene: the core's list of the sounds to play, each with its direction relative to ahead, its loudness and its pitch. The desktop and the web version each play it with their own sound player (AD-10).
* Passed over (the group): the Information panel group that lists what the last move went over or near without stopping on it: lines crossed, areas passed over and places passed nearby. It is never spoken by itself; a soft earcon says something was added (ANN-2). It was called Crossed and passed; renamed by the PO, 19 November 2026 (P3-T29a). It opens by distance, nearest first, and Ctrl+S offers by distance, by name and by bearing; it no longer has an order "along the path" (PO, 21 November 2026, P4-T14h). Its items are under a heading for each layer, such as "Rivers 3" (DP233, P4-T17bf). While it is closed and its earcon is off, its search waits until it is opened (DP234).
* Crossed: a line, such as a river, that a move's path went across.
* Passed over: an area, such as a small lake, that a move's path entered and left, with neither the start nor the end of the move in it.
* Passed nearby: a point, such as a railway station, that a move's path came within the passed nearby distance of, said as "passed nearby to" (P3-T29f). It was called passed.
* Passed nearby distance: how near a move's path must come to a point for it to be listed as passed. A share of the step, 10% at first, or a fixed distance (DP58).
* Beacon: a soft repeating sound from the direction of the place chosen in Settings, so you can feel which way you face (SON-10). The place is the North Pole at first, or the South Pole, or one of four places on the equator; bookmarks come later (USR-1, SON-10).
* Here: an item in the Information panel less than a metre away, such as a station you went to, is said with "here" in place of a distance and direction (P2-T18e).
* Reset all settings: a button in Settings, after Cancel, puts every setting, key, layer choice and own sound file back as on a new installation, and clears your place and the location history, after a message box asks (P2-T18h).
* Item's direction sound: the earcon played from an item's direction, before its name, when you press Space on an item in the Information panel (Hear its direction, SON-3). It is not the beacon.
* Verbosity preset: a named choice of how much is said by itself after a move: terse, normal or detailed. It sets four switches; changing one makes the preset Custom (ACC-5, DP144).
* Theme: the set of colours the map is drawn in: standard, high contrast dark, high contrast light or colour-blind safe (VIS-2).
* Contrast ratio: how much lighter one colour is than another, from 1 to 1 (the same) to 21 to 1 (black on white), measured as the web accessibility guidelines do. The high contrast themes keep every outline and name at 7 to 1 or more.
* Map display setting: the choice of fill, borders and their colours, on top of the theme (DP108).
* Map view: a named set of settings for every layer (shown, scale range, filled, outline drawn), with the order of the layers in which "where am I" says areas, smallest first within a layer: the political view, the default, or the physical view, or a view you saved yourself in the view manager. It never changes the pack or the drawing order, so a change to a view needs no new build. Changing one of its settings makes it Custom. The country is said in every map view (DP198, PO, 17 November 2026; it replaces "map preset").
* Drawing order: the order in which layers are painted on the map. Later layers are painted over earlier ones. The data manager sets it in the views file, read when TobyMap starts, and the user cannot change it (DP198, PO, 17 November 2026).
* Views file: the file that holds the drawing order and the built-in map views, mapcore/views.yaml, kept by the data manager with the application and read when TobyMap starts (P3-T23).
* Drawing step: a short part of a drawing, a few hundredths of a second. Between steps a key is answered first, so a drawing never holds up what is said (P3-T24a, DP202).
* Map curtain: a setting and a Map menu item, ticked when the curtain is closed, that is, when the map is not drawn and no drawing work is done. Open at first. It was called Draw the map, the opposite way round (P5-T13aj).
* Drawing limit: the most features one drawing holds, 15,000. A view that would draw more leaves out the smallest, and the status line says some small areas are not drawn (P3-T24a, DP202).
* Shores: in Bordering, for a lake or sea, the countries, regions and counties round it, with the length of shore each has (P3-T24e, DP200). Its opposite, for land, is Coast.
* Territorial waters: the sea within 12 nautical miles of a country's coast, which belongs to that country. OpenStreetMap's country areas include it; the build cuts it off at the coast (DAT-3) and, from Phase 4, keeps it as a layer of its own (DAT-15).
* Isolate: showing only the area you are in, and its outline, on the map (VIS-2).
* Names on the map: the areas' names drawn on the map for sighted users, placed by the core.
* Text cursor: the small rectangle a Windows program says its typing point is at, also called the system caret. Magnifiers can follow it. The desktop map holds an invisible one at its centre (ACC-8).
* Current feature: what you are on. When stepping, the first area "where am I" says; after Enter on an item or a search result, or in hierarchy mode, the feature you last moved to (LOC-4). The Information panel's Bordering, Contains and Overlapping groups are about it. In network mode, the road, railway, river or area you travel along stays the current feature, and Space and Details are about the junction you are at or the link you are part way along (P5-T2o).
* Wholly inside: all of a feature is inside another, allowing 0.5 percent for rough outlines; for a land area, only its land is measured. Contained by lists what is wholly inside.
* Partly inside: more than 0.5 percent of a feature is inside another, but not all of it. Overlapping lists what is partly inside (P3-T29e).
* Nearly touches: two areas of one layer that share no border, with a gap no wider than a quarter of the smaller one's width and never more than 5 kilometres. Bordering lists them after the neighbours.
* Touches at a point: two areas of one layer that meet, but share less than 10 metres of border, or that have a gap under 5 metres, too small for the map to measure. Bordering lists them with the areas that nearly touch, as Belgium beside the Moselle condominium, where the river Our reaches Belgium (P3-T32b).
* Crossings of: the heading of Overlapping when the current feature is a line, such as "Crossings of River Itchen", with the areas it passes through under "Passes through", and the lines crossing or joining it under "Crossed by", each said with its kind, such as "B3330, on a bridge over it" or "Musgrove Road, junction" (DP231, P4-T17bd, P4-T17au; joinings from 11 December 2026).
* Crossing and joining (of lines): a point where two lines meet, which the build's line-crossings stage finds (P4-T17be, DP232). A crossing is where both lines go on, such as a road over a river by a bridge, through a tunnel or culvert, over a ford, or a railway's level crossing. A joining is where they connect: a junction of two roads, a stream that flows into a river, or a line that ends on the other. Its kind is the word for it, such as bridge or junction, where OpenStreetMap gives one.
* Crossing point: in Overlapping, a place where a line crosses the current feature's border. A line's item opens to its crossing points, nearest first: "Crossing 1 of A27", "Crossing 2 of A27". A line that crosses once has one, said without a number: "Crossing of M3" (P3-T24f, P3-T32k).
* Best match first: the order of a search's results, as the search ranked them, best first. The Search group starts in it and its heading says so, "Search, 20 items, best match first"; Ctrl+S then sorts it by name, distance or direction. A query within a distance starts "nearest first", the areas a line passes through "from its start", and browsing and other queries "by name" (P3-T32k).
* Nearest point: the point of a feature nearest your position; for a place, its position. Nearby's and Contained by's distances are to it.
* Stand-in area: land of a region that is in none of its counties, which the build filled with an area named after the region, such as "England" in the Counties layer. Since P3-T28a, each separate bit is measured on its own: a sliver under 1 km2 goes to the county beside it, and a larger bit is land in no county.
* Land in no county: a bit of a region's land of 1 km2 or more that none of its counties holds, in the Counties layer. It is named as what it is, with the country's own word for its counties where it has one: "Part of Scotland in no county", or "Part of Scotland in no council area". Details says its kind, "land in no county". A region with no counties at all is still its own county, under its own name (P3-T28a).
* Current layer: the layer chosen with Shift+Enter on an item. As you step, the current feature stays in that layer, instead of being the smallest area; where the layer has nothing, the smallest area is used. Shift+Enter on the smallest area goes back to the usual rule (DP202).
* World tree: the whole world as a tree, opened with W: World, then the continents, then each continent's countries, then each country's regions and counties. A branch is read only when it is opened, and Enter on an item goes there (SRB-3, P3-T9a). A country that lies across two continents, such as Russia, is under both. A distant part, such as Hawaii, is under its sovereign, such as the United States. A condominium, such as the Moselle condominium, is under each of its owners, Germany and Luxembourg.
* Browse by category: Ctrl+Shift+F lists the kinds of feature inside the current feature, each with its count; choosing one, such as Lakes, puts every one of them, whatever the scale, in the Search group (SRB-4, P3-T9b).
* Query builder: a form of three lists, find, relation and of, for questions such as "rivers crossing Germany" or "towns within 10 kilometres of Hampshire". The answer goes into the Search group, under a heading that says the question (INF-9, P3-T10). A query is the question asked with it.
* Hierarchy mode: moving between features instead of by distance: up to the area that contains the current feature, down into what it contains, and across to its neighbours (NAV-4). M switches it on, and M again goes back to stepping (the PO's key list, in place of 1 and 2).
* Item actions: what the keys do on any item in the Information panel: Enter goes there, Space hears its direction, and Ctrl+Enter bookmarks it from Phase 4. There is no menu of actions (DP170).
* Look around: hearing the Nearby group as sound, one item after another clockwise from ahead, each from its own direction (SON-4). L starts it; each item is its layer's sound, then its name and distance in the spatial voice, then a short pause. At most 12 items. Any key stops it, and Enter on the map goes to the item playing (P3-T11a). One look around is a scan.
* Command list: the file `mapcore/commands/registry.yaml`, read each time TobyMap starts: every command, where it works and its menu. It was called the command registry; it has nothing to do with the Windows registry.
* Key map: a file of the keys for every command, read each time TobyMap starts. There are five: Windows desktop, Mac desktop, Windows browser, Mac browser, and Alternative, for keyboards where Ctrl+Alt with a letter types a character (AltGr). Chosen in Settings; TobyMap picks the one for your system when it first starts (P3-T31).
* Your keys: the keys you have changed, kept as changes on top of the key map you chose, so keys added in a new version still reach you. Reset gives the key map's own keys back. Save as writes them to a key file.
* Key file: your keys saved as a file, with the name of the key map they are based on, so it can be shared and opened in Settings on another computer, in either version (P3-T31).
* Keyboard layout: what each key types, set in Windows or macOS, such as UK, US, German or French. Not the same as a key map.
* Bookmark: a point the user has kept, with a name, to go back to, hear and measure (USR-1, from Phase 4). It is always a point, never a feature: it keeps the name of the current feature it was made at only as words to read (DP210, DP219). Bookmarks replace the pins, markers and collections of earlier documents (DP203).
* Bookmark list: a named, ordered list of bookmarks, such as "Places I've been on holiday" (USR-3). One list, "Bookmarks", exists at first. Each list can be switched on and off, and has its own scale range (DP213). Called a list, not a group, because a group is a part of the Information panel. It was called a collection.
* Route list: a bookmark list marked "Route: the order of its bookmarks matters" in the bookmark manager, such as a walk's stops. It starts in its own order, each bookmark numbered, and is saved as a GPX route (USR-3, USR-5, DP236).
* Bookmark dialog: the dialog Ctrl+Enter opens to make a bookmark, or to rename one that is the current feature: a name, the current feature and coordinates read-only, a bookmark list, and OK and Cancel (USR-1, DP211).
* Bookmark list dialog: the dialog for one bookmark list's bookmarks: move up and down, copy or move to another list, delete (USR-3, DP213).
* Bookmark manager: the dialog for the bookmark lists themselves: new, rename, move up and down, delete, on or off, scale range, save to a file and open a file (USR-3, USR-5, DP213).
* Bookmark file: a file of one bookmark list or of all of them, saved from the bookmark manager and opened again there, as GeoJSON or as GPX (USR-5, P4-T9b). TobyMap's own bookmarks file, which keeps every list, is a bookmark file of all lists.
* Waypoint: a named point in a GPX file, as GPS programs keep them. Each bookmark is saved as one waypoint, and a GPX file's waypoints open as bookmarks. Its routes and tracks, which are lines, are left out (USR-5, DP219).
* Measure start: what Shift+M measures from. It is where you are, unless the user has made an item or a bookmark the measure start with Ctrl+Shift+M. Ctrl+Shift+M on the map puts it back to where you are (INF-3, USR-4, from Phase 4).
* Focus point: in the web version, the small invisible element at the map centre that has the keyboard focus when the map does, so a magnifier that follows the focus looks there (ACC-8).
* Junction: in network mode, a point where there is a choice: three or more roads or lines meet, or one ends. A bend, or a place where only the name changes, is not a junction (NAV-5). On borders, a junction is a tripoint.
* Link: in network mode, the stretch of one road or line between two junctions. Not the same as an unnamed link, which is a road with no name or number, such as a slip road.
* Dead end: a junction where a road ends, so the only way on is back.
* Road roaming: network mode on the roads, or on the roads and paths: junction to junction, hearing the roads leading away at each (Phase 5). Used only in the documents; the application says "network mode". Its first draft, docs/design/roadRoaming.md, is folded into section 5.5 of the user experience description.
* Network: the junctions and links of one network type, which network mode travels along (NAV-5). The network is the kind of line you enter network mode on: a road puts you on the roads, a river on the waterways (DP275).
* Network type: which lines make one network. In Phase 5: roads (every road a car can use, without service roads, with paths, tracks and service roads added by a setting), paths (which always include the roads), railways, waterways (rivers, canals and streams together), the coastline, and borders (one network for each administrative level). Lines of latitude and longitude are not a network (DP278); named long-distance routes are a network type from Phase 6.
* Stop point: a point on a link where travel in network mode can stop, if stopping is on for its category: a bus stop, a pedestrian crossing, a level crossing, a station, a bridge, a tunnel or a culvert (NAV-6). It is not a junction: there is no choice there. A place beside the road, of a layer checked in "Stop beside the road at", within 15 metres of the link, is a stop point too (P5-T13t).
* Scratch journey: moves made while Shift is held, to try a route. Letting go of Shift goes back, with no sound, to where you were and the way you faced before the first of them, and says where you are, as Space does. The moves are not put in Passed over or the location history, and do not change the current feature (DP280).
* Tripoint: a point where three areas of the same layer meet, such as three counties or three countries. On a border network, tripoints are the junctions. Counting the sea as an area, the point where a border reaches the coast is a tripoint too: on the coastline network, these are its junctions, with river mouths (P5-T1g). On a border network, a point where four or more areas meet is a tripoint too (P5-T1h).
* Name change point: in network mode, a point on a line where its name, number or kind changes and nothing else meets. The network stores it like a junction with two links, so each link has one name, but travel passes through it, saying the new name (P5-T1a).
* Edge point: in network mode, the end of a link where it leaves a regional pack's coverage. Travel carries on from there along the same road in the pack that covers the next stretch (P5-T1a, P5-T1j). In the world pack, also the end of a border or coast on the 180 degree line, where travel carries on over the line.
* Slip road: a one-way road that leaves or joins a motorway or trunk road at a junction, highway=motorway_link or trunk_link in OpenStreetMap. In network mode it is said by where its signs say it goes, "Slip road to Eastleigh", and the network marks its links "slip road" (P5-T13e, DP293). Off-slip: one that leaves the main road; on-slip: one that joins it.
* Motorway junction: in network mode, a junction where a slip road leaves or joins a motorway, said by its number from OpenStreetMap, "Junction 5", with its name first where it has one (P5-T13e, DP293).
* Road left out: in network mode, in the world pack, the end of a slip road where it meets a road the world pack does not hold, such as a B road. Travel stops there, "End of the main roads". Not an edge point, which is where a regional pack's coverage ends (P5-T13d).
* Merged junction: in network mode, two or more junctions so close together, joined by a link under 20 metres, that they are one junction, such as a staggered crossroads or a side road crossing both carriageways of a dual carriageway. The short link between them is dropped (P5-T1d).
* Carriageway: one of the two one-way sides of a dual carriageway. The network stores each carriageway as its own links and pairs each with the other side, its partner, so the road is offered once at a junction (P5-T1d).
* Roundabout (in network mode): a roundabout up to 120 metres across is one junction at its middle, with its roads in the order the traffic meets them. A larger ring, such as a gyratory system, is ordinary links and junctions. A mini roundabout, a painted circle, is a junction whose roads go round the way the traffic does (P5-T1d).
* Confluence: in network mode, a junction of the waterways where two or more rivers or streams flow in and one flows out. The network records which of those flowing in is the main river, the one that goes on: the one with the same name as the river flowing out, failing that the larger, failing that the longer. The others join it (P5-T1f).
* Divide (of a river): in network mode, a junction of the waterways where one river or stream flows in and two or more flow out, as where a side channel leaves the main river. Told from the direction each link flows, not stored by the build. Said "Where the River Test divides" (P5-T13n).
* Mouth: in network mode, the end of a river or stream where it reaches the sea, within 100 metres of it, or ends in a lake. The network records the sea or lake it reaches (P5-T1f). On the coastline, a mouth is where a river or canal first reaches the sea going downstream, which may be at the head of its estuary; the coastline records the river (P5-T1g).
* Culvert: a pipe or channel taking a stream or river under a road or railway, marked tunnel=culvert in OpenStreetMap. In network mode it is a stop point on the waterway, named by what goes over it (P5-T1f).
* Network record: the record of a pack that holds one network type's junctions, links and stop points in one pack tile, at the network's tile level (13, about 3 by 2.4 kilometres in England). A link is stored in the network records of both its ends, and listed as passing in those of the pack tiles it crosses between them. The network record of the whole pack, named "network", lists each network type with its counts (P5-T1i).

## Planning

* Work item: one part of a task in a phase plan, such as P2-T1a, small enough to be done in one session, and labelled with the model that should do it, Opus or Sonnet.
* Test trace: the core's record of every command, announcement and earcon with the time each took. "Copy diagnostics" puts the last five minutes of it on the clipboard.
