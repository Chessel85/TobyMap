# Explanations

This document explains how parts of TobyMap work, in plain words, for the product owner and anyone else who wants to understand the design without reading the code. Each section covers one topic. The words used follow the glossary (glossary.md), which gives each one exact meaning. The technical decisions themselves are in architecture.md.

## How the build trims countries to the coastline

### The problem

A country's boundary in OSM includes its territorial waters, usually 12 nautical miles out to sea. The UK's boundary covers 403,068 square kilometres, but only 243,533 square kilometres of that is land. Without trimming, standing 5 km off Brighton would say "United Kingdom" instead of the sea.

### Words used in this section

These are defined in full in the glossary.

* Area: one country, region or county, as its OSM boundary draws it, sea included.
* Land tile: one shape in the land polygons file. It is either a whole small island, or a slice of a bigger island or a continent, cut along the lines of latitude and longitude at every whole degree. So Great Britain is not one shape in the file; it is many land tiles, each no bigger than one degree north to south by one degree east to west. Each land tile overlaps its neighbours very slightly, so there are no cracks between them.
* Reading box: a rectangle on the map, given as its west, south, east and north edges in degrees. It is used only to decide which land tiles to read from the file. For example, the Europe reading box runs from 19 degrees west to 16 degrees east, and from 27 degrees north (below the Canary Islands) to 61.5 degrees north (above Shetland). The reading boxes for spike S2 are listed in mapdata/config/s2_stage1.yaml.
* Part: one separate bit of an area's finished shape. The mainland of Great Britain is one part of the UK, Skye is another, and every islet and rock is another.

### The land polygons

* OSM has a separate, worldwide product called the land polygons, made from the coastline lines that mappers draw (tagged natural=coastline).
* The OpenStreetMap community's coastline tools join all those lines into closed shapes every day. The result is all the land in the world, including every island, with the sea removed.
* It comes ready to download, already cut into land tiles: about 870,000 for the world. Spike S2 fetched it with `mapdata fetch land-polygons`, dated 31 October 2026.
* It was chosen instead of joining coastlines onto boundaries, which is the approach that failed in AtlasDL (decision AD-15).

### The steps

1. Read only the land tiles that are needed. Reading the whole world would be slow, so the build reads only the land tiles inside its reading boxes: one for Europe and the Canary Islands, and one for each French overseas region (French Guiana, Guadeloupe, Martinique, Réunion and Mayotte). The Europe reading box holds 86,656 land tiles. They are saved in the build's working folder, so later runs skip this step.
2. For each area, find the land tiles that overlap it. A spatial index, which works like a catalogue sorted by position, finds them quickly without checking every land tile. England, for example, overlaps a few thousand land tiles.
3. Keep or cut each of those land tiles:
   * a land tile wholly inside the area's boundary is kept as it is. That covers most inland tiles, and small islands that lie well inside the territorial waters;
   * a land tile that crosses the area's boundary is cut, keeping only the part inside. That happens at land borders, such as between England and Wales, where one land tile can lie partly in each;
   * land tiles on the coast need no special handling: the sea was never in them, so the coastline comes through as it is.
4. Join the kept land tiles into one shape for the area. Joining removes the one-degree cuts between neighbouring land tiles, so the mainland becomes one part again. Islands stay separate, because there is sea between them. That's why the UK comes out as 19,854 parts: the mainland, the big islands, and thousands of islets and rocks.
5. Remove the seam points. The land tiles overlap by a thin band along each one-degree line. Where a border between two areas crosses that band, cutting in step 3 can add an extra point to the border on one side but not the other. The build removes points that lie within 0.1 mm of the border line, so two neighbours keep exactly the same border.
6. Clean each layer. A layer means all the areas at one level, such as all the countries. Cleaning closes the tiny gaps that are left where a border meets the coast. It also settles places where OSM's own borders overlap, such as between Burgos and Soria in Spain, by giving each overlap to the neighbour that shares the longer border with it.

The same steps are applied at every level: countries, regions and counties. Because they all use the same land tiles, they line up with each other and with the coast.

### What comes out

These results are from spike S2, stage 1.

* Gibraltar: 93 square kilometres with its waters, 7 square kilometres of land.
* Andorra: unchanged at 467 square kilometres. It has no coast, so every land tile is either wholly inside it or cut only at its land borders.
* Islands: they come out without any special handling. Skye, the Isle of Wight and the Canary Islands each end up as part of the right country and county.
* Checks: sea points, such as off the Pointe du Raz and in the Solent, are in no area. The build also looks for land that ended up in no country, and found none.

### Limits worth knowing

* Lakes and rivers stay land. The land polygons remove only the sea, so Lough Neagh is still inside Northern Ireland. That's right for saying where you are, but water will need its own layer.
* Estuaries depend on mappers. Where a river meets the sea, mappers decide where the coastline crosses the river. Upstream of that point the river counts as land, so for example the Thames counts as land through London.
* The dates don't match. In spike S2, the boundaries came from the planet file of November 2025, and the land polygons from October 2026. Where either changed in that year, the two might not quite meet. The checks found no problem, but the real pipeline should use a planet file and land polygons from close dates. This is listed for Phase 1 in the S2 findings (docs/spikes/S2-countries-coastlines.md).

## How the build shares its work between the processor's cores

### The problem

Your laptop's processor has 4 cores, and each core can run two threads, so 8 things can happen at once. In spike S2, most of the build ran on one thread. While stage 3 was running, the laptop showed about 30% of the processor in use and 40% of the memory, and some steps took the better part of an hour. At that speed, building the whole world could take days.

The graphics card can't help. It is very fast at the arithmetic used in neural networks, which is why the OMR project uses it, but the map build does polygon geometry: cutting, joining and comparing shapes. The library that does this, GEOS, only runs on the processor.

### Workers

The build now works like a small office. The main process is the manager. It splits a slow step into many small jobs and hands them to worker processes, which run at the same time on different cores. Each worker sends its result back, and only the manager writes the files and the report, so nothing gets mixed up. This is the same method OMR uses.

These steps are shared out among workers:

* Cutting each area to the land. Each area is one job. The biggest go first, so a large country isn't left until the end.
* Checking that neighbours meet exactly. Each layer is one job.
* Writing the pack. The shapes are cut into pack tiles in batches, then the pack tiles are encoded in batches. Both kinds of pack (WKB and compact coordinates) are now written from one cutting, where before each was cut separately.
* Drawing the pictures. Each picture is one job, and the globe views are another.

### How many workers

* 3 by default, while you're using the laptop. The laptop stays usable, though a bit slower. Running all 8 threads flat out also makes the chip hot, and it then slows itself down.
* 6 with `--away`, when nobody is using the laptop.

### Memory comes first

Each worker holds its own copy of the shapes it's working on, so more workers means more memory. On 2 November, two builds running at once ran the laptop out of memory, and Claude Code stopped them both. So:

* a new job only starts while at least 6 GB of memory is free. When memory is short, fewer jobs run at once, and the build carries on more slowly instead of stopping;
* if free memory falls below 3 GB, the build stops by itself, writes its report so far and a note of where it stopped, and keeps everything it has finished, so the next run carries on from there;
* this check pauses while the planet file is being read, because reading it fills memory with a copy of the file that Windows can take back at any time.

### Before a heavy build

Claude Code tells you before a heavy build starts, so you know the laptop will be slower: which build, how many cores, and roughly how long. The first lines of the build's report say the same, including how long the last run of that build took.

### What made the biggest difference

Sharing the work between cores helps, but on 2 November the biggest gains came from doing less work, not from more cores:

* finding land in no county: from over half an hour to seconds, by working first with the boundaries as read, which have few points at sea, and only then cutting the small leftover to the land;
* matching Norway's 150,000 island names to its land: from over 25 minutes to seconds, by preparing each part of the land once;
* checking that neighbours meet: from over half an hour per layer to under two minutes, by checking only within 5 km of the land borders;
* looking up a place in the pack: from 0.75 seconds to 0.02 seconds, by not letting one pack tile hold too many points.

## How map data gets from the planet file into a pack

### The short version

1. OpenStreetMap publishes the whole map every week as one planet file.
2. The GeoDesk program converts the planet file once into a GeoDesk library, which can be searched quickly.
3. A build asks the GeoDesk library for the areas it needs, such as every country, and adds other sources, such as the land polygons and the VLIZ seas.
4. The build trims, cleans and checks the areas, works out facts about each one, and writes them into a pack.
5. The application reads the pack. It never reads the planet file or the GeoDesk library.

### Words used in this section

These are defined in full in the glossary.

* Node: one point in OSM, with its latitude and longitude.
* Way: a line in OSM, made of nodes in order.
* Relation: a group of ways, together with what they make, such as a county's boundary.
* Planet file: the whole of OSM in one download.
* GeoDesk library: a planet file converted so that it can be searched quickly.
* Layer: all the areas of one kind in a pack, such as the Countries layer.

### Step 1: the planet file

* The planet file is the whole of OpenStreetMap in one compressed file. The one dated 26 October 2026 is 95.6 GB, and it took 53 minutes to download on 3 November.
* OSM doesn't store finished shapes. It stores nodes, ways and relations, each with labels called tags that say what it is. For example:
  * Hampshire is one relation, tagged as an administrative boundary at level 6, with the name Hampshire;
  * its members are the ways around its edge. The way along the border with Dorset is one of them, and the same way is also a member of Dorset's relation. That's why neighbouring areas in OSM meet exactly: they share the same line;
  * each way is a list of nodes, and only the nodes have positions.
* So to get Hampshire's shape, a program must find the relation, find each of its ways, find each node of each way, and join the ways end to end into a closed outline.
* The planet file is arranged for copying, not for searching. Finding Hampshire in it means reading the whole file from start to end.

### Step 2: the GeoDesk library

* GeoDesk is a free program for searching OSM data quickly. Its command `gol build` reads the planet file once and writes a GeoDesk library, a file ending in .gol.
* It files every node, way and relation by where it is on the map, the way a library files books by subject, so a search can go straight to one part of the world.
* A build can then ask, for example, "every area tagged as an administrative boundary at level 2, in the Europe reading box". GeoDesk finds the relations, follows them to their ways and nodes, and gives back each country's finished outline.
* It takes a few hours and most of the laptop's memory, and the result is about 140 GB. It is made once for each planet file, and every build after that uses it.
* The GeoDesk library leaves out some details a build never needs, such as who last edited each feature.

### Step 3: picking out the areas

For the base pack lite in Phase 1, the build asks the GeoDesk library for:

* every country, at OSM level 2;
* every first-level division, at OSM level 4, such as England, Scotland, Wales and Northern Ireland, or Spain's autonomous communities.

Each one comes back as an outline that includes the sea out to 12 nautical miles. Some need repair first. For example, a mapper may have left a small gap where two ways should meet, so the outline doesn't close. The build closes small gaps like this and lists every repair in its report.

### Step 4: adding the other sources

OSM's boundaries aren't enough on their own, so the build adds:

* the land polygons: all the land in the world, made by OSM from the coastlines. They are used to remove the sea from each area;
* the VLIZ seas: the names and shapes of the oceans and seas, such as the English Channel and the North Atlantic Ocean. Without them, a point at sea would have no name.

Each source's licence and date are recorded, and go into the pack's attribution. The planet file and the land polygons should be from close dates, so that the coastline in one matches the coastline in the other. That's why the planet file of 26 October 2026 was downloaded on 3 November, to go with the land polygons of 31 October 2026.

### Step 5: trimming and cleaning

* Each area is trimmed to the coast with the land polygons. The section "How the build trims countries to the coastline" explains this.
* The seas get the land taken away, so a sea and the land beside it meet exactly at the coast.
* Each layer is cleaned, so that neighbours meet with no gaps and no overlaps. For example, where OSM's borders of Burgos and Soria in Spain overlap, the overlap is given to the one that shares the longer border with it.
* Every point on Earth must end up in a country or a sea (LOC-6). Discussion point 114 asks what you should hear where the data gives no name, such as Bir Tawil, which no country claims.

### Step 6: working out facts about each area

The build works out what the application needs to know about each area, without measuring anything while you're using it. For example, for Hampshire:

* its name, and its type, such as "county";
* its size: 3,674 square kilometres of land;
* the areas it is in: England and the United Kingdom;
* a colour number different from every neighbour's, so neighbours look different on the map;
* a point on its land, used when you jump to it.

### Step 7: simplifying for drawing

The exact shapes have far too many points to draw the whole world quickly. The UK alone has 2.2 million. So the build also makes simpler copies for drawing, at several drawing levels. At the simplest, used when the whole world is on screen, the UK keeps its main islands and leaves out the thousands of rocks. These simple copies are only ever used for drawing. Where you are, and how far away things are, always come from the exact shapes.

### Step 8: writing the pack

The build cuts every shape into pack tiles and writes the pack, with its manifest, attribution and checksum. The next section explains what is inside.

### Step 9: checking

Before a pack is finished, the build checks it and writes a report. For example:

* a grid of points over the whole Earth, every quarter of a degree: each point must be in a named country or sea;
* check places with known answers, such as a point 2 km off Brittany, which must be in the sea, and points either side of the 180 degree line in Fiji;
* building it twice from the same sources gives exactly the same file.

### Saving work between builds

Each step keeps its results in the data folder's tobymap\working folder. If a step's sources and settings haven't changed since last time, the next build reuses its results and skips it. So a change to the colours doesn't mean reading the GeoDesk library again.

## What is inside a pack

### Words used in this section

These are defined in full in the glossary.

* Pack: one file of map data that the application reads.
* Record: one stored item in a pack, compressed separately from the others.
* Directory: the list of every record's name and where it is in the file.
* Manifest: the record that describes the pack.
* Feature record: what the pack knows about one area, apart from its shape.
* Pack tile: one rectangle of a grid over the world, holding the shapes inside it. Each pack tile is one record.
* Tile level: the size of a pack tile. Each level up halves the width and height.
* Tile entry: what one pack tile holds for one area: either the part of its shape inside the pack tile, or a covered note.
* Covered note: a tile entry that says the area covers the whole pack tile.

### The example used in this section

The examples are taken from a real pack: the one from spike S2, stage 1, built on 2 November 2026. It holds the UK, France, Spain and their neighbours: 21 countries, 42 regions and 287 counties. It is 38.4 MB. The Phase 1 pack format adds more records, but the ideas are the same.

### One file, many records

A pack is like a reference book with its contents page at the back.

* The pages are the records. Each record is compressed on its own, so any one of them can be read without reading the rest.
* The contents page is the directory. It lists every record by name, with where it starts in the file and how long it is.
* To open a pack, the application reads the first 40 bytes of the file, the header, which say where the directory is. Then it reads the directory, and after that only the records it needs.

The example pack has 5,318 records:

* the manifest;
* the feature records, as one list;
* 5,316 pack tiles.

This matters most in the web version. There, each read can be one download, so the browser fetches only the few records for where you are, not the whole pack.

### The manifest

The manifest describes the pack. In the example pack it says:

* its name, s2-stage1;
* its source, the GeoDesk library made from the planet file;
* its licence, ODbL 1.0, OpenStreetMap contributors;
* that shapes are stored in compact coordinates;
* its tile levels, 3 to 17.

The Phase 1 manifest adds the pack's version and date, the application versions it works with, every source with its licence and date, its layers, and its drawing levels.

### Feature records

Each area has one feature record. Two from the example pack:

* the United Kingdom: identifier osm:r62149, in the Countries layer, of type country, 243,533 square kilometres;
* Hampshire: identifier osm:r172799, in the Counties layer, 3,674 square kilometres, and in the United Kingdom.

The identifier is the area's number in OSM, so osm:r62149 means OSM relation 62149. It stays the same in every pack, so a bookmark to it keeps working. In Phase 1, each record also holds the other facts from step 6, such as the colour number and a point on the land.

### Pack tiles: a grid over the world

The pack's shapes are stored in a grid of rectangles over the world, made of lines of latitude and longitude.

* At tile level 3, the world is split into 8 columns, each 45 degrees wide, and 8 rows, each 22.5 degrees tall, so 64 pack tiles in all. For example, the level 3 pack tile around Winchester runs from 45 degrees west to the Greenwich meridian, and from 45 to 67.5 degrees north. It holds Ireland, most of Great Britain, Iceland, the Faroe Islands and a large part of the North Atlantic.
* Each level up splits every pack tile into four, by halving its width and its height. Around Winchester:
  * at level 4, a pack tile is 22.5 degrees by 11.25;
  * at level 9, it is about 49 km east to west by 39 km north to south;
  * at level 10, about 24 km by 20 km;
  * at level 17, the smallest in the example pack, about 190 metres by 150.
* Pack tiles are rectangles in degrees, not squares. On the ground they get narrower towards the poles, because the lines of longitude come closer together. A level 10 pack tile is about 39 km wide at the equator but 24 km wide at Winchester.
* A pack tile is stored only where something is in it. A pack holding only Europe has no pack tiles over the Pacific.

### How a shape is placed into pack tiles

Each area's shape is put into the grid by one rule: a tile entry may hold at most 4,000 points.

1. The build starts at level 3, with the part of the shape inside each level 3 pack tile.
2. If that part has 4,000 points or fewer, it is stored whole as a tile entry in that pack tile.
3. If it has more, it is cut into the four smaller pack tiles at the next level, and each of those is checked in the same way.
4. If a pack tile lies wholly inside the area, there is no shape to store. Its tile entry is just a covered note, which says "this area covers all of this pack tile".

Three examples from the example pack:

* Aberdeen City is a small area with a simple shape of 3,416 points. It is stored whole, in the level 3 pack tile.
* Hampshire has more than 4,000 points, so it is cut into smaller pack tiles. Around Winchester, the level 10 pack tile, 24 km by 20 km, lies wholly inside Hampshire. Its tile entry is a covered note, and that whole pack tile takes 15 bytes in the file.
* The UK has 2.2 million points, mostly along its coast. Around Winchester, far from the coast, it is a covered note at level 9. Around Skye, the coast is so detailed that the shapes are cut down to level 11, where a pack tile is about 11 km by 10 km. That pack tile holds a 276-point stretch of Skye's coast three times: once for the UK, once for Scotland and once for Highland.

So pack tiles are large where shapes are simple, such as inland or over open sea, and small along detailed coasts. In the example pack, most pack tiles are at levels 10 to 12.

A second rule was added after the example pack was made: a pack tile is also split when all its tile entries together hold more than 20,000 points. Without it, one pack tile in southern Norway held 332 municipalities, and every lookup there took three quarters of a second. In the example pack, the level 3 pack tile around Winchester holds 42 whole shapes of small counties and cities, 360 KB in all. In a Phase 1 pack it would be split.

### Compact coordinates

Each point of a shape is a latitude and a longitude. A pack stores them in compact coordinates:

* each number is a whole number of ten-millionths of a degree, which is about 1 cm. So 51.063 degrees north is stored as 510,630,000;
* each point after the first is stored as the difference from the one before. Points along a coast are close together, so the differences are small numbers, such as 412, and small numbers take only one or two bytes instead of eight.

In spike S2, this made packs about five times smaller. The UK, France and Spain took 38.4 MB instead of 172.3 MB.

### Finding what is at a point: Winchester

Here is what the application does to find what is at Winchester, 51.063 north and 1.308 west, in the example pack.

1. For each tile level from 3 to 17, it works out which pack tile contains Winchester, and looks for that pack tile in the directory. At 7 of the 15 levels a pack tile exists there, so it reads 7 records. At the others there is nothing to read.
2. It goes through every tile entry in those pack tiles:
   * a covered note counts at once. The level 9 pack tile has covered notes for the UK and England, and the level 10 pack tile has one for Hampshire;
   * a shape is tested to see whether Winchester is inside it. Most aren't, because a pack tile holds every area with a shape anywhere in it. For example, the level 8 pack tile holds a shape of the Isle of Wight, and the level 6 pack tile holds Warrington. Both answer no.
3. It sorts what it found, smallest first: Hampshire, England, United Kingdom.

On 3 November this took about 85 milliseconds, while the laptop was busy building the GeoDesk library. Most of that time went on the 42 shapes in the level 3 pack tile. With the second rule above, spike S2 measured about 20 milliseconds for a lookup. The pack tiles it read are kept in memory, in the pack tile cache, so the next step near Winchester needs few or no new reads.

### Finding what is at a point: the sea off Dorset

At 50.6 north, 1.9 west, a few kilometres off the Dorset coast:

* the level 7 pack tile there holds the UK's south coast, as a shape of 3,733 points;
* the point is outside it, and outside every other shape in the pack tiles read;
* so the example pack answers "sea, no land area".

The base pack lite also has the VLIZ seas, so the same point will be in a sea, and you will hear "English Channel".

### Drawing tiles

A Phase 1 pack also holds drawing tiles. They are pack tiles holding the simplified shapes from step 7, one set for each drawing level. They are used only to draw the map. Finding what is at a point, as above, always uses the exact shapes.

### How a pack is checked

Phase 1 packs, in format 2, are checked in three ways.

* A check number for every record. The directory holds a short number worked out from each record's bytes. When the application reads a record, it works the number out again. If one byte of a pack tile is damaged, say by a failing disk, the numbers differ, and that pack tile is reported as damaged. The application carries on without it, and everything else in the pack still works (NFR-4).
* A checksum for the whole pack. The build writes a small file beside the pack, such as base-lite.pack.sha256, holding a long number worked out from every byte. After a download, the application works it out again. If it differs, the download is damaged or incomplete, and you are asked to download it again (PCK-5).
* The versions it works with. The manifest says which application versions the pack is for. An older TobyMap opening a pack that needs a newer one says so and asks you to update, rather than misreading it.

Every message for these comes from the templates, so each is clear when spoken, for example: "world.pack needs TobyMap 0.2.0 or later, and this is TobyMap 0.1.4, so it was not opened. Update TobyMap to use it."

Building the same pack twice from the same sources gives exactly the same file, byte for byte (DMT-1). That is why the build date in the manifest is the date of the newest source, not the day of the build.

### Packs in later phases

The base pack lite covers the whole world, with a few layers. Later phases add other packs. A pack can cover a smaller area, such as Great Britain, and hold other layers, such as roads, and both are stored in the same way, as records, pack tiles and tile entries. Where two installed packs cover the same place, the application uses the more detailed one there (AD-14). The section "How several packs work together" explains this.

## How TobyMap measures the Earth and moves you on it

This is task P1-T1, core geodesy. It is the arithmetic that every other part of the application relies on when it deals with a position. It isn't about map data: it doesn't know about countries or seas. It answers questions about points on the Earth.

### Words used in this section

* Ellipsoid and move path, as in the glossary.
* Bearing: the direction from one place to another, in degrees clockwise from north.
* The core: the Python shared by the desktop and web versions.

### What it answers

* How far is it from here to there? London to Paris is 343.8 km over the Earth's surface.
* In which direction? From London, Paris is at a bearing of 148 degrees.
* Where do I land if I step 10 km north, or east? A step north or south follows the meridian, the line of longitude. A step east or west follows the line of latitude, so you stay at the same latitude however far you go.
* Can I step at all? A step north that would reach or pass the North Pole is refused, and so is a step south past the South Pole, so the application can play the blocked sound.
* What happens at the 180 degree line? A step east from 179.9 degrees east lands at 179.9 degrees west, in Fiji or the Bering Strait, just as it would anywhere else.
* How big is a country that crosses that line, such as Fiji, and where is its middle? Its parts on both sides are treated as one shape, so its bounding box is a few degrees wide, not nearly the whole world, and its middle is in Fiji.

### Why the ellipsoid, not a ball

The Earth is slightly flattened. Working it out on a perfect ball is wrong by up to about half a percent, which can change a spoken distance. For example, from the start position, Belgium's label point was 424 km on the ball, said as 420 kilometres. On the ellipsoid it is 426 km, said as 430. The application now uses the ellipsoid, through a free library called GeographicLib (MIT licence). It is written in plain Python, so the web version runs exactly the same sums in the browser.

### Numbers, not words

The last part turns a measurement into what should be said, in your chosen style, but only as a number and a short code. For example:

* 344,000 metres in metric is the number 340 and the code for kilometres. In imperial it is 210 and the code for miles.
* A bearing of 47 degrees is 47 exactly, about 50 when rounded to 10 degrees, 2 for 2 o'clock, or the code for north-east with 8, 16 or 32 compass points.
* Coordinates are given to 5 decimal places, about 1 metre, or in degrees, minutes and seconds.

The words themselves, such as "kilometres" and "north-east", are added by the templates in task P1-T7. So every word the application says stays in one file, where it can be checked and, one day, translated.

### What you will notice

Nothing yet, apart from some distances in the Information panel's Nearby group, which may differ by 10 km from version 0.0.7 because they are now worked out on the ellipsoid. Stepping in metres and kilometres, "where am I", and the formats you choose in the settings are built on this in tasks P1-T5 to P1-T9.


## How the world pack is built, one grid square at a time

This explains how the base pack lite, the pack of the whole world, is made (task P1-T4). It is built by `mapdata build world`.

### The idea

The world is cut into 64,800 grid squares of one degree each. Each grid square is built on its own, from the land polygons, the countries and first-level divisions read from the planet file, and the ocean regions. In each grid square, all of them are made into one set of faces that covers the grid square with no gaps and no overlaps, and the faces are simplified together. The edge of each grid square is held fixed, so a coast or a border that crosses from one grid square to the next meets exactly. That is how there are no gaps in the world (LOC-6).

### The steps

1. Read the planet file, in a short-lived process, for the countries and the divisions. This takes about 4 minutes.
2. Build the grid squares, 8 at a time. Open sea is written at once. The other 28,142 took 46 minutes. Each is kept as it is finished, so a stopped build carries on from there.
3. Join the grid squares into whole areas. Land that no country holds is named. Water that no ocean holds is given to the ocean beside it. Every area gets a colour number that none of its neighbours has. A check then looks at every quarter of a degree of the Earth and finds a country or a sea at each of the 1,036,800 points.
4. Write the pack: the exact shapes in pack tiles, and three drawing levels in drawing tiles. About 25 minutes.
5. Check the pack: the check places, each country's area against Wikidata, and both sides of the 180 degree line.

### What the build had to decide

* Antarctica is not a country in OpenStreetMap, so it had no outline. All land south of 60 degrees south that no country holds is one territory, Antarctica, 13.95 million square kilometres, within 0.3 per cent of one of Wikidata's three figures for it.
* Where OpenStreetMap puts land in two countries, the smaller area keeps it. The build report lists all 15 places (DP119).
* Land in no country is named Unclaimed, except Bir Tawil, which is on a list in the settings (DP114, DP120).
* Water with no ocean beside it, such as the Caspian Sea, is named from a list in the settings.

### The drawing levels

A map frame must stay near 10,000 points to be painted in time (VIS-1). So the pack holds three simplified copies of every shape, each with the parts too small to see left out, but never the largest part of an area. They serve views of at least 4,000, 1,000 and 150 kilometres across. Closer in, the exact shapes are drawn. The exact shapes are what "where am I" and distances always use, so a simplified copy never changes what you hear.

### What you will notice

Nothing yet. The application reads this pack from task P1-T5.


## How "where am I" and Nearby find places in a pack

This explains how the application asks a pack what is at a point and what is near it (task P1-T5, requirements LOC-2, INF-3 and INF-7). The code is `mapcore/store`.

### What is at a point

1. The point is turned into a pack tile at each tile level the pack has. A point is in one pack tile at each level.
2. Those pack tiles are read, unless they are already in the pack tile cache. A pack tile that has nothing in it is not stored, so it costs nothing.
3. Each tile entry is either a covered note, which means the area covers the whole pack tile, or part of an area's shape. For a shape, the application asks whether the point is inside it. A point exactly on a border is inside both areas.
4. The areas found are put in order. The more specific kind of area comes first: a county before a region, a region before a country. Areas of the same kind go smallest first. So the first is the one that is announced as where you are, and the Within group lists the rest in order.

Every layer is searched, whatever the zoom (ANN-7). The 180 degree line and the poles are not special: a point on the line is looked up as 180 degrees east, and the shapes on both sides of the line are stored on their own side.

### What is near

Nearby gives, for each area near you, the nearest point of that area, and the distance and bearing to it. It does not use the area's label point, which is why at the Canadian side of Niagara Falls the USA is a quarter of a mile away and not hundreds of miles.

1. Every area's bounding box is kept in the pack. The distance to each box tells which areas could be near, and in what order to look at them.
2. For each candidate, starting with the nearest, the application looks at the pack tiles in a small search box round you. If it finds a nearest point no further away than the search box is wide, that point is the answer. If not, the search box grows and it looks again.
3. The nearest point is chosen on a flat view of the ground round you, in metres. Within 10 degrees of a pole a different flat view is used, because lines of longitude all meet there. The distance and bearing that are announced are then measured again on the Earth's ellipsoid, so they are exact.
4. It stops once it has the number of areas asked for, and the next candidate is further away than the last of them.
5. An area that you are inside is listed with distance 0 and your own position as its nearest point. The describing code leaves these out of Nearby, because they belong to Within.

Areas more than 50 km away use the pack's simplified drawing shapes where it has them. The difference is a few hundred metres, against a distance of tens of kilometres or more. Areas under 50 km away use the exact shapes.

### The pack tile cache

Reading and decoding a pack tile is the slow part. The cache keeps the pack tiles read recently, with their decoded shapes, up to 96 MB. When it is full, the one used longest ago goes first. The pack tiles round your position, and the ones next to them, can be read in advance in the background, so a step rarely waits. In the browser there are no background threads, so the web version reads them between steps.

On the test pack, "where am I" at Niagara Falls took 2.4 ms with nothing cached and 0.04 ms with the pack tiles cached. On the world pack, the same lookup took 75 ms with nothing cached, 0.1 ms cached, and the 20 nearest areas to Niagara Falls took 42 ms. The limit is 150 ms (NFR-1) for a lookup, and 1 second for Nearby (INF-7).

### A damaged pack

If one record of a pack is damaged, the application notes which, and carries on without it. The places in that pack tile are missing from the answer until the pack is downloaded again (NFR-4).

### What you will notice

Nothing yet. The shells use this from task P1-T8 on. When Nearby is built in task P1-T7, its distances will be to each area's nearest point.

## How a step is announced, and how a held key works

This is what happens from the moment you press an arrow key to the moment you hear the place.

1. The shell turns your key press into a key name, such as "Down", and asks the core what it means in the region you are in. The core looks the key up in the command registry, with any keys you have changed, so the desktop and the web version always agree.
2. The command "step south" moves you by the step size along the line of longitude. At the poles it does nothing and the core answers with the blocked sound and no words.
3. The core asks the store for every area at the new place, smallest first. It compares them with the areas at the last place it described.
4. If any area is new, it speaks the new areas from smallest to largest, for example "Pas-de-Calais, Hauts-de-France, France" after crossing from the sea. Areas you were already in are not repeated. If no area is new, nothing is spoken and the tick plays (ANN-1).
5. The shell hands the words to the screen reader at high priority, so they cut in on anything older, and plays any earcon at the same moment.

### Holding a key

When you keep an arrow key pressed, the first press is announced as above. The repeats that follow are made, so you really move, but the core is told they are "held" and does not look anything up or speak. When you let go, the shell tells the core, and the core describes the place where you ended, compared with the last place it described. So holding Down from Kent to France says "France" once, however many steps it took.

If keys arrive faster than the core can answer, the web version joins them in the same way: the core carries them all out and describes only the last.

### The key describer

Shift+F1 turns the key describer on. While it is on, every key goes to the core as a question: "what does this key do?" The core answers with the command's name and nothing is carried out. Shift+F1 again turns it off. Escape is never needed.

### Changing a key

In Settings, on the Keys tab, you choose a command and press the key you want. The core refuses a key that is already used where the two commands would meet, and says which command has it. Your keys are kept with your other settings.

## How the map picture is chosen

The map is drawn from the pack, not from a separate picture. The core chooses what to read from the zoom, which is how far you hear. The map is drawn at a fixed scale for each zoom, so a bigger window shows more map round the edges (DP138).

* A wide view (more than 25 km across) uses a drawing level, the coarsest one that is still good for that width. The base pack lite has three, for views up to 4,000, 1,000 and 150 km across.
* A close view uses the exact pack tiles at every tile level, because the drawing levels are too rough for it.
* Only the tiles that touch the view are read. Their shapes are then cut to the part of the world in view, so a country's whole outline never has to be drawn to show a corner of it.
* Points less than about a pixel apart are joined into one, which is why a picture stays near 10,000 to 25,000 points.
* The edges that exist only because a shape was cut along a pack tile, the 180 degree line or the South Pole are marked. They are filled in but never outlined, so Fiji and Russia look whole across the line.
* Oceans are drawn first, then countries, then first-level divisions on top. The area you are in has a thicker outline, and the item chosen in the Information panel is highlighted.

## How several packs work together

This section explains what happens when more than one pack is installed: the world pack, and later regional packs such as Great Britain, and grid packs such as detailed elevation. The design is in architecture AD-13, AD-14 and section 6.8. Combining packs is built in Phase 4, task P4-T3. The first part, P4-T3a, which pack answers where, was built on 27 November 2026, the second, P4-T3b, one feature from two packs, the same day, and the third, P4-T3c, search across both packs, the same day too; the rest of this section says which parts are still to come.

### Words used in this section

These are defined in full in the glossary.

* Pack: one file of map data that the application reads.
* Base pack: the world pack, which covers every point on Earth, land or sea.
* Pack tile: one rectangle of a grid over the world, holding the shapes inside it. Each pack tile is one record.
* Lookup: finding every area at a point.
* Pack tile cache: the pack tiles read recently, kept in memory.

### The short answer

The application does not search every pack when you move. For each place and each layer it asks one pack, the most detailed one installed there that has the layer. A pack that does not cover the place is not read. So a step costs about the same with one pack installed or with ten.

Inside a regional pack's coverage, the world pack is still asked for the layers the regional pack does not have, such as continents, mountain ranges and towns. For the layers both have, such as counties and seas, only the regional pack answers there.

### What each pack says about itself

Each pack's manifest lists the pack tiles it covers in detail.

* The base pack covers every pack tile in the world, at country, region and county detail.
* A regional pack, such as Great Britain, covers only the pack tiles of its own area, at street detail.
* The proposal is that regional packs follow Geofabrik's extract boundaries: a country, or a part of a large country, such as California. These areas do not overlap, so two regional packs never compete for the same place (PCK-1, proposed).

### What happens when you step

1. When the packs are opened, the application puts the regional packs first, the most detailed first, and the world pack last. For each regional pack it keeps, in memory, the list of its covered pack tiles.
2. When you step, the lookup works out which pack tile you are in at each tile level the list uses, and looks each up in the list. This is a look-up in memory, not a search through the packs.
3. Where a regional pack covers the place, it answers for its layers. The world pack answers for the other layers, and its features of the regional pack's layers are left out there.
4. Where no regional pack covers the place, the base pack answers. Nothing is said about missing detail (PLT-4).

Nearby and Crossed and passed work the same way. A world feature is left out where its nearest point, or the point where you cross it, is inside the coverage of a regional pack that has its layer. A feature both packs hold, under the same identifier, is said once.

On the map, a view wider than 250 kilometres is drawn by the world pack alone. A closer view that reaches a regional pack's coverage draws both: the regional pack's shapes, and the world pack's with the coverage cut out of the layers they share. Where the two meet, along the edge of the coverage, no outline is drawn, as at the edge of a pack tile.

For example, with the base pack and the Great Britain pack installed:

* near Southampton, the coast comes from the Great Britain pack, from OpenStreetMap, and you hear the street you are on;
* in Brazil, only the base pack is read. The Great Britain pack is not touched.

### The same feature in two packs

Hampshire is in the base pack, and it would also be in the Great Britain pack. It is one feature, not two.

* Every feature keeps one identifier in every pack, such as osm:r172799 for Hampshire (AD-13).
* When a regional pack is built, its features are matched to the base pack's, mostly by their Wikidata identifier, and keep the base pack's identifier.
* So Hampshire is announced once, and a bookmark on it keeps working whichever packs are installed.
* A feature that had a different identifier in the regional pack, such as a river read from a different OpenStreetMap way, keeps that one too, as an alias. Either identifier finds it.

Since P4-T3b, the application joins what both packs say about such a feature into one record, so Within, Contains and Bordering list Hampshire once:

* The record that speaks for the feature is the one that holds all of it. The England pack holds the whole of Hampshire, so its record gives Hampshire's area, outline length and neighbours. The England pack holds only part of the United Kingdom, so the world pack's record speaks for the United Kingdom.
* That pack answers alone for the layers it knows in detail there. The other pack adds only what it alone knows: the world pack adds the towns, railways and islands in Hampshire, and the England pack adds the districts and parishes in the United Kingdom.
* A pack that holds only part of a feature says nothing about where the whole of it lies, or how long its outline is.
* A feature only the regional pack has, such as a parish, sits inside its district, its county and its country, and then inside whatever holds the country in the world pack. So Within for a parish in Winchester ends with the United Kingdom and Europe.
* Up in hierarchy mode from a district reaches the county, and Contains for the county lists the parishes.

Since P4-T3c, one search reads both packs' search records, and a feature both packs hold is listed once:

* Its name, description and point come from the pack that holds all of it, the same pack whose record speaks for it. So searching for Hampshire gives "Hampshire, England, United Kingdom", not a part of Hampshire, and a town the England pack holds whole is described by the England pack, which knows its district.
* It is found as well as either pack's name for it allows: a name only one pack knows still finds it.
* Its importance is the higher of the two. A pack that holds only part of a feature counts only that part, and a pack built without Wikidata knows nothing of its Wikimedia pages, so neither should push it down the list.
* A world pack feature that the England pack leaves out where it covers the land is still found. Only 3 are left out over England: an unnamed railway line and the two Channel Tunnel lines, which carry on to France.

Roads and paths that cross from one regional pack into the next join at the same OpenStreetMap points, so travelling along them carries on across the join.

### Grid packs

A grid pack, such as detailed elevation or climate, holds a value at each point instead of shapes (DAT-6). It never competes with the packs of areas.

* The base pack holds only coarse elevation and depth. The detailed grids are planned as optional grid packs (PCK-1, proposed).
* A grid pack is read only when you ask for a value, or when a grid is played as pitch while you move (Phase 6). That is one read from one pack.

### Where more packs do cost something

Stepping does not slow down, but a few other things do a little more work:

* Search: each pack has its own search index, so a search asks each installed pack and joins the answers.
* The Information panel: groups such as Bordering and Contains join the relationships from every pack that holds the feature. This already runs in the background, so a step never waits for it.
* Opening: each pack's directory and lists are read when TobyMap starts, which takes a little time and memory for each pack. Phase 4 checks memory with the base pack and the Great Britain pack together, against 2 GB (NFR-3).
* Drawing a wide view: zoomed out, the drawing levels are used, so street detail is never drawn at the scale of a continent.

With the handful of packs a person is likely to install, this extra work should be small. Phase 4 measures it, and times steps on the Great Britain pack against the step time in NFR-1.

### Getting packs

The pack manager, in Phase 4, lists the published packs from one small file, the catalogue, with each pack's size and date. It downloads a pack, checks its checksum, and offers updates. The desktop downloads from GitHub Releases. The web version keeps its packs in the browser's private storage, downloaded from a copy on Hugging Face, and can read from a pack while it is still downloading (PCK-2, PCK-4). Later, a user who is online may explore an area before installing its pack, by reading only the records needed over the internet (PCK-3, Phase 7).

## How the Information panel's groups are filled

Written on 18 November 2026, and rewritten on 19 November 2026 from your comments. This section is the definition of the Information panel: what each group holds, how its distances are measured, and how hierarchy mode uses it.

Where the code does something different today, a line starting "Today" says so. Those changes are task P3-T29 in docs/plan/phase-3-tidy-up-plan2.md. Where a point waits for your answer, it names the question, such as R2, in docs/checklists/phase-3-tidy-up-desktop-response.md.

### Words used here

* Your position: where you are on the map.
* Current feature: what the groups Bordering, Contained by and Overlapping are about. When stepping, the first area "where am I" says; after Enter on an item, a search result, or a move in hierarchy mode, that feature; with a current layer, the area of that layer where you are. Today the first area is chosen by layer rank, not as "where am I" says it, so at the United Kingdom at 2,500 kilometres zoom it is the British Isles. P3-T28m fixes this.
* The view: the circle round your position whose radius is the zoom distance. At zoom 25 kilometres, everything within 25 kilometres of you.
* Visible: a feature whose layer is on, and which passes the size rule: an area must be at least its layer's minimum width, as a share of the zoom distance. Lines and places always pass the size rule.
* Nearest point: the point of a feature nearest your position. For a place, its position.
* Its own point: a point the build chooses for each feature, on its land for an area. Enter on an area, search and hierarchy mode take you there.
* Wholly inside: all of a feature is inside another, allowing 0.5 percent for the roughness of outlines. For a mountain range or another land area, only its land is measured, so the edge of Exmoor that lies in the sea does not stop Exmoor being wholly inside England. Today the sea part is measured, so Exmoor is inside nothing. P3-T28n fixes this in the build.
* Partly inside: more than 0.5 percent of a feature is inside another, but not all of it.
* Nearly touches: two areas of the same layer that share no border, with a gap between them no wider than a quarter of the smaller area's width, and never more than 5 kilometres. Each area keeps at most the 10 nearest. So Hampshire nearly touches the Isle of Wight, 1.3 kilometres across the Solent, but two islets 3 kilometres apart do not.
* Stand-in area: land of a region that the build found in none of its counties, and filled with an area named after the region, such as "England" in the Counties layer. P3-T28a gives each sliver under 1 square kilometre to the county beside it, and names the rest as what they are, "Part of England in no county", so a stand-in area is never said by the region's bare name. On the Western Europe trial's data, this gives away about 46,000 slivers, and leaves 5 bits of Scotland, of 1.2 to 3 square kilometres, and one of England, of 1.8. It shows after the next build.

### The groups and their keys

1. Within, Shift+1.
2. Nearby, Shift+2.
3. Bordering, Shift+3.
4. Contains, Shift+4.
5. Overlapping, Shift+5.
6. Passed over, Shift+6.
7. Search, Shift+7.
8. Bookmarks, Shift+8, from Phase 4 (P4-T8).

Today there are eight groups, in another order: Within, Nearby, Crossed and passed, Contains, Bordering, Overlapping, Crossing, Search. Crossing is gone: what it held is now in Overlapping. Crossed and passed is renamed Passed over.

Every group can be sorted with Ctrl+S, and the other way round with Ctrl+Shift+S. A group's heading says its order after its count, such as "Nearby, 8 items, by distance", and Ctrl+S puts the focus on the heading, so you hear the new order (your answer to R4, P3-T29g). The orders are: by name, by distance, clockwise from ahead (or from north when no facing is set), and for Within "smallest first" and for Passed over "along the path".

### 1. Within

* What is in it: every area your position is in, as "where am I" says them, in the same order.
* Which layers: every area layer that is switched on and inside its scale range, political and physical alike: parishes, counties, regions, countries, national parks, mountain ranges, islands, seas, lakes, parks, land use and continents. A layer outside its scale range is left out, as it is from "where am I": with Counties shown to 100 kilometres, at a 250 kilometre scale Within starts at England.
* Not a strict hierarchy: it lists everything that holds your position, so two items can overlap without one being inside the other. On Exmoor it lists Exmoor National Park and Somerset, though the national park reaches into Devon. You confirmed this is how it should stay (1 December 2026).
* Order: by the map view's spoken order of layers, and within a layer the smallest first. The political view starts with lakes, parks and land use, then seas, then parishes up to countries, then islands and mountain ranges, with continents last. The physical view puts islands and mountain ranges before the political layers.
* When the current feature is a line or a place, it comes first, such as "River Itchen, here" or "Winchester, 300 metres north", measured to its nearest point; then the areas (your answer to R3, P3-T29h).
* The same land under the same name is listed once, such as Sark the island and Sark the region (P4-T14k).
* Distance and direction: to the area's centre, said as "centre 31 kilometres north-east". The centre is the centre of its bounding box.
* Not limited by the view.
* Speed: it is made again at every step, and is always short, so it never slows TobyMap down.
* For a later phase: the centre of the area's largest part, so the United Kingdom's centre is on Great Britain, and the United States' is on the mainland, not pulled towards Alaska and Hawaii.

### 2. Nearby

* What is in it: the nearest visible features, of any kind, all in one list with no subgroups by layer (your decision, 1 December 2026). Left out: the areas you are in, a line you are on, and a place you are at. Done in P3-T29b.
* Visible: the feature's layer is switched on and inside its scale range, and an area passes the size rule. The size rule: when the pack is built, each area is given a width, the larger of its bounding box's width and height. Each area layer has a minimum size, a share of the scale, 2 percent unless the layer sets its own (land use, parks, and schools and colleges have 1 percent). An area narrower than that share is left out. So at a 250 kilometre scale an area must be at least 5 kilometres across, and at 25 kilometres at least 500 metres. It comes from your answer to DP80. It applies to Nearby, look around, Contains, Passed over and the drawing, never to Within or to what is said. It is not shown in the Layers dialog. Points and lines have their own test instead, the shown from scale (P4-T17bh): see "How the build decides which places and lines a view shows".
* How many: the setting "Number of nearby items", in Settings, Movement, from 1 to 30. It starts at 8. Nearby is the few nearest things, not everything round you: listing everything is what Contains is for (your answer, 1 December 2026).
* Keeping the count full: features less than 1 metre from you, a line you are on or a place you are at, are dropped after the search. When that leaves fewer than the count, TobyMap asks for more. It happens only when you are exactly on a line or a place, such as after a jump to a town.
* Where it looks: the map window, what the map shows (your decision, 1 December 2026; done in P4-T17az). It never lists a feature wholly outside the window. A feature counts when any part of it is in the window, so a long river whose nearest point is just beyond an edge is listed if it bends into a corner. The window has the map's own shape: in a wide window Nearby reaches farther east and west than north and south, and with heading-up the window turns with you. The scale distance is the distance from the centre to the nearer edges of a window 600 pixels high; a larger window shows, and lists, more. Before P4-T17az it looked in a circle whose radius was the scale distance, whatever the size of the window.
* How the window is tested, cheapest first, so it stays quick: the search reaches the window's farthest corner. A feature whose nearest point is nearer than the window's nearest edge is in. Otherwise its nearest point is put on the map, as the drawing puts it, and is in if it is on the window. Otherwise its bounding box is checked against the window's reach in latitude and longitude, and only if that may meet the window is its shape read, from the map's own drawing where that is fine enough, and tested against the window's outline. On a walk at 25 kilometres with the world and England packs, only 9 shapes in 6 steps needed reading.
* Speed, on the desktop, the median time to make Within, Nearby and Passed over after a step, 30 nearby items, from Winchester, with the world and England packs, before then after P4-T17az. Window 800 by 600: 2.5 kilometres 79 then 74 milliseconds; 25 kilometres 287 then 235; 250 kilometres 61 then 60. Window 1600 by 900: 65 then 82; 208 then 178; 75 then 70. Faster at most scales, as features of layers not shown, such as streets at 25 kilometres, are now left out before the search sorts them. tools/time_nearby.py measures it.
* Distance and direction: to each feature's nearest point. So a long river or a large sea is as near as its nearest bank or shore.
* Look around (L) plays Nearby's items, up to 12, clockwise from ahead, so it follows the window too.

### 3. Bordering

* Neighbours: the areas of the current feature's own layer that share a border with it. A county's neighbours are counties, a country's are countries. Each says the length of the shared border and its share of the whole border. Opened, it lists the ends of the shared border, sorted clockwise from north, or from ahead when you face a direction (P3-T28i), each saying what is there: the coast and its sea, or the third area where three borders meet.
* Then the areas of its layer that nearly touch it, each with the distance across.
* Shores, for a lake or sea: the land round it, a subgroup for each layer, each with its length of shore.
* Coast, for land: a subgroup whose heading gives the whole coast's length, such as "Coast, 180 kilometres", listing the most detailed water it touches, such as the English Channel, each with its length of coast. Today it lists every level of water, so the North Atlantic Ocean and the English Channel are both there for the same coast, and the heading gives only a count. P3-T28b fixes this.
* Not limited by the view, but only from layers that are on.
* How many: the first 25 of each subgroup, then Run report, whose report holds everything (P4-T17ba1).
* Being tried: each stretch of coast as a neighbour, with its length and its ends, where it meets the next area along the coast, such as West Sussex or Southampton for Hampshire (your answer to Q3). P3-T30 tries it on a small sample first.

### 4. Contained by

* What is in it: the visible features wholly inside the current feature, that are in the view. A feature only partly inside is in Overlapping, not here. Done in P3-T29c; partly inside features come back under Overlapping in P3-T29e. So Down from Europe no longer lists Azerbaijan, Georgia, Kazakhstan or Turkey, which are only partly in Europe; the world tree (W) still lists them under Europe, and Browse by category still lists everything fully or partly inside, saying "partly in Europe".
* What is inside what is worked out by the build, from the real shapes, and stored in the pack. Nothing about being inside is decided by a bounding box.
* In the view: a feature is listed when some part of it is in the map window, tested as Nearby tests it (DP230, done in P4-T17az). Your answer to R2: yes, as a sighted user sees it. Before P4-T17az a feature was listed when its nearest point was within the scale distance of you. The bounding box is only a first filter. Far features are measured on the map's own drawing, to within 2 percent of their distance; near ones exactly. The areas the World list puts under the current feature are still listed whatever the window (P4-T17i), and Run report holds the rest.
* Water holds only water features and islands. A sea or ocean contains bays, straits and islands; a lake contains its islands. Rivers, roads, railways and towns at the coast are never inside the water, even where the sea's outline, which is rough, overlaps them. Done in P3-T29d: so Down from the English Channel no longer lists rivers, roads, railways, or the towns of Porthleven and Looe. A lake also holds the bays on it, which P3-T28c keeps in the pack.
* Layers outside their zoom range still count, so Contains England at a wide zoom still lists its counties. The size rule still applies.
* Name: the group is called "Contained by" everywhere, in its heading ("Contained by Somerset"), in menus and on Shift+4, so it is not heard as what holds Somerset (the PO, 2 December 2026).
* Subgroups: one for each layer with something in it, such as "Rivers 3", in the layer order. Bays and straits are one subgroup, "Seas, bays and straits", holding both those drawn as areas and those that are only places. Done in P3-T29c.
* Distance and direction: to each feature's nearest point. An area you are in says "you are inside" in place of a distance. A line you are on says "here". Done in P3-T29c, so the M3 from Winchester is about 2 kilometres east.
* Hierarchy mode's Down, and Browse by category, list the same features.

### 5. Overlapping

One group on Shift+5, whose heading follows the current feature (DP231, 2 December 2026, made in P4-T17bd on 3 December 2026).

* For an area, the heading is "Overlapping Somerset", with three subgroups:
  * Areas of other layers that cover part of it, under a heading for each layer, each with how much each covers of the other. The land round a lake or sea is in Bordering's Shores, not here.
  * Lines crossing its border, such as rivers, roads and railways, each with how many times it crosses the border and the nearest crossing. Opened, it lists each crossing point.
  * Lines that run along its border, such as the Rhine for Switzerland.
* For a line, the heading is "Crossings of River Itchen", with two subgroups:
  * Passes through: the areas it passes through, in the order it meets them from its start, each with its share of the line, such as "Passes through 2". An area that holds all of the line is not listed: you reach it with Up in hierarchy mode.
  * Crossed by: each point where another line crosses it, nearest first, with its kind where OpenStreetMap gives it, such as "on a bridge over it", "in a tunnel under it", "over its culvert", a ford or a level crossing. The build finds them (P4-T17be): in the Hampshire pack about 220,000 points where lines meet, nearly all junctions of streets and paths, and the kind given for 9 of every 10 roads crossing water. At first only the 12,700 crossings were stored in the pack (P4-T17au, DP240). Since 11 December 2026 the joinings are stored and listed too, so at a junction in network mode the road joining is there: "Musgrove Road, junction, here", "River Kennet, flows into it, 2 kilometres east", "River Thames, which it flows into", or "meets it" where one line ends on the other with no kind given. A crossing or joining within 3 metres of you is "here". Only those in the map window, of lines shown at the scale, are listed; the Run report holds every line crossing it. The Hampshire pack has them first, then England when it is rebuilt.
* For a place: nothing. A place is either inside an area or not.
* What the panel lists: only items whose layer is on and inside its scale range, that pass the size rule, and that have some part in the map window, tested as Nearby tests it. A line crossing an area's border is listed when one of its crossing points is in the window; its count, such as "crosses twice", and its crossings when opened, are those in the window. So scaled out, you hear only the major roads and rivers; scaled in, streets and streams too.
* A subgroup with nothing in the window is left out. Then a last line, Run report, holds everything the group would hold. With nothing in the window at all, that line is all there is, and the group says "Nothing overlapping Somerset is in the map window."
* First 25, then Run report (DP227). Each subgroup's Run report holds all of that subgroup, with no window or scale limit, and comes whenever there is more than the panel lists, even fewer than 25.
* Street-scale lines, such as streets, paths and streams, are not listed for an area: the build gives an area no list of them.
* Speed: a closed group costs nothing. An open one is made again after each move, once the keys stop (P4-T16). Measured on 2 December 2026, before the window limit, with the world and England packs: England 373 rows in 0.9 seconds on the desktop, Europe 365 in 0.55, Hampshire 103 in 0.2, Somerset 61 in 0.2. With the window limit (P4-T17bd, 3 December 2026), on a walk with the group open, made again after each step, England, Europe, Somerset and the M5 at 2.5, 25 and 250 kilometres, the middle time of each walk:
  * Desktop: 6 to 31 milliseconds, where it was 18 to 99. England at 25 kilometres went from 90 to 27.
  * Chromium: 10 to 76 milliseconds, where it was 31 to 233.
  * Firefox: 15 to 86 milliseconds, where it was 40 to 240.
  * Items listed: 0 to 54, where it was always 52 to 142. tools/time_overlapping.py and time_overlapping_web.py measure it.

### 6. Passed over

* What is in it: what your last move went over or near without stopping on it.
  * Lines it crossed, such as streets, rivers and borders: "crossed River Test".
  * Areas it went into and out of, with neither the start nor the end of the move inside them: "passed over".
  * Places it came within the passed nearby distance of: "Passed nearby to Winchester" (P3-T29f).
* The passed nearby distance: a share of the step, 10 percent at first, or a fixed distance, in Settings, Movement.
* A held key: the list covers the whole run of the key. The steps are joined into one path, searched once when you let go.
* Which layers: those switched on and inside their scale range, and areas that pass the size rule. So scaled out you hear roads, rivers and towns; scaled in, streets and paths too.
* Not limited by the map window: it is about your move, not the map, and a long hold goes far beyond the window (DP233, 2 December 2026).
* Order: nearest first (P4-T14h). Ctrl+S gives name and bearing, as for other groups.
* Subgroups: one for each layer, in the layer order, such as "Rivers 3", each with its first 25 nearest, then Run report, whose report holds every item of that layer the move passed (DP233, P4-T17bf). The group's heading counts them all: "Passed over, 242 items".
* When it is made: after the move, in the background, so it can arrive a moment after the place is said.
* A key pressed while the search runs is answered at once. On the desktop the search runs on a thread of its own, and a new move stops it. On the web it is done in parts of about 20 milliseconds, and between parts the worker answers any key waiting; a move drops the old search and starts the new one (P4-T17bf).
* When it waits (DP234): if the group is closed and its earcon, Something added, is switched off, nothing needs the list, so the search is not done. The last move's path is kept, a held key's whole run as one, and searched when you open the group or go to it with Shift+6. That takes up to a second after a long hold. While it waits, the heading has no count, as a closed group's has not. If the group is open, or its earcon is on, the search runs after each move, as the earcon and the heading's count need it.
* Speed, measured on 2 December 2026 with the world and England packs, on the desktop: a single step, a few items, under 0.1 seconds once the area's map data is read; 20 held steps, 17 to 111 items in 0.1 to 0.3 seconds at any scale; a 30 km hold at 2.5 km from Winchester towards Salisbury, 257 items in 0.8 seconds, 110 of them land use. Again on 3 December 2026 (P4-T17bf), west from Winchester: the 30 km hold, 242 items in 0.15 to 0.55 seconds on the desktop. In the browsers a key pressed while that search runs is answered in about 0.05 seconds, where it waited about 0.4 seconds before; the list itself comes 1 to 1.5 seconds after you let go, as its search takes turns with the drawing of the map.

### 7. Search

* What is in it: the results of the last search (Ctrl+F), Browse by category (Ctrl+Shift+F) or the query builder (Q). It stays until the next one replaces it.
* Not limited by the map window: you asked for these results, often for somewhere far away (DP235, 2 December 2026).
* How many: the first 25, then Run report as the 26th line, whichever way the group was filled. The report holds every result Browse by category or the query builder finds, and a search's best 500 matches.
* Which 25: the first in the group's order, so Ctrl+S changes which are shown. As found, they are the best matches, or for browsing and most queries the first by name. Nearest first, the 25 whose centres are nearest are picked, then only those 25 are measured to their real shape (P4-T17ba4, 3 December 2026).
* The search dialog's own list shows 25 results, up from 20.
* Speed: a closed group costs nothing. An open one is made again after each move. Results within 100 kilometres are measured to the nearest point of their real shape, the rest to their own point. Only the 25 shown are read and measured, however many were found: on the world pack, the Search group with the 1,199 towns of England takes 0.03 seconds to make, where it took 0.14 seconds before. Typing a search takes as long as before, 0.01 to 0.13 seconds for each change, as only the first results are put into words; the rest of the 500 are kept as the search index gives them.
* The query builder's "Of" list gets a choice "Search for a feature", which opens search and comes back with the feature you choose (your answer to Q4).

### 8. Bookmarks

* What is in it: a heading for each bookmark list that is switched on and inside its zoom range, with its bookmarks under it, each with its distance and direction from where you are.
* Not limited by the map window: a list is something you chose, and a short list, such as a walking route, should show every stop wherever you are (DP236, 2 December 2026).
* How many: under each list, the first 25 in the group's sort order, then Run report, whose report holds the whole list (P4-T17ba5). Ctrl+S changes which 25 are shown: the first 25 of the list, the 25 nearest, the first 25 clockwise from ahead, or the first 25 by name. The heading counts the whole list, "Walks, 50,000 items".
* Order: a list marked as a route starts in its own order, each bookmark numbered, "3 of 12, Kings Worthy"; any other list starts nearest first. Ctrl+S sorts by name, distance or bearing, and for a route also by route order. A list is marked as a route with the check box "Route: the order of its bookmarks matters" in the bookmark manager (P4-T17bg, 3 December 2026). The numbers stay with the bookmarks when you sort, so "3 of 12" is always the third stop. Route order leaves a list that is not a route nearest first.
* Files: both are public standards. GeoJSON opens in GIS programs such as QGIS, and TobyMap adds a section of its own for the lists' settings, which other programs leave alone. GPX opens in walking and GPS apps. Neither has a sequence number, but both keep the order of the bookmarks. A route list is saved as a GPX route, which walking apps read as a sequence, and a GPX route opens as a route list.
* Large collections: opening a file of more than 1,000 bookmarks says how many and suggests giving the list a scale range, with Scale range in the bookmark manager. There is no hard limit. On the map, bookmarks join the drawing limit: at most 2,000 are drawn, those nearest the centre of the map, and the status line says the drawing was trimmed. A name that would overlap another bookmark's name is left out, so the names nearest the centre are kept; the selected bookmark always keeps its name.
* Speed: each bookmark is a single point, so its distance and direction are one quick sum, with no map data read. The 25 shown are picked with one sum over the whole list at once, and only they are put into words, so an open group is quick whatever the size of the list: with 50,000 bookmarks, under a tenth of a second at each step on the desktop.

### Hierarchy mode and the panel

Hierarchy mode moves you between features, using the panel's groups:

* Up goes to the smallest area that holds all of the current feature, from layers that are on. When two or more such areas hold none of each other, such as a county and a mountain range, a list asks which.
* Down lists what Contains lists, by kind, each kind with its count, and then the features of the kind you choose. The kinds come in the layer order, the order of the Layers dialog: continents, countries, oceans and seas, seas, bays and straits, mountain ranges, deserts and other regions, peaks, regions, islands, counties, rivers, roads, railways, towns, enclaves and exclaves, lakes.
* Left and Right go round the current feature's neighbours, as Bordering lists them, clockwise from ahead: first those that share a border, then those that nearly touch. Right after Right goes on round the feature you started from, so you can hear all its neighbours in turn.
* Enter on the map, in hierarchy mode, makes the feature you are on the one Left and Right go round. So from Bournemouth, Right moves you to Hampshire, and Enter then lets Left and Right go round Hampshire's neighbours. Today Enter says "Nothing to go to". P3-T28o adds this.
* Enter in a list goes there, and Alt+Comma goes back.

Worked examples of what you will notice, checked on the Western Europe trial pack:

* Obwalden is a canton, in the Regions layer, not a county. Its municipalities are in the Counties layer: at 1,000 kilometres zoom, only Kerns is big enough to show, of 7. The Alps hold Obwalden, so the Alps are found with Up, not Down.
* Bournemouth's neighbours are Hampshire, Dorset, and a stand-in area "England" with 100 metres of border. P3-T28a removes it.

## How TobyMap decides you are near a town

When you press Space, or go to a place with Ctrl+G, TobyMap may begin with a town: "Near Winchester. Hampshire, England, United Kingdom". This section says when it does that. It is not the Nearby group in the Information panel, and it is not the passed nearby distance, which is about the path of a step. It is its own rule, made for this one sentence (P3-T28p, LOC-5). The code is `describe/describer.py`, and `_place_with_town` in `session.py`.

### Words used in this section

* Town: a place in the Cities and towns layer. Only places of type city or town count. Villages, hamlets and suburbs never do: there are many, and a suburb is inside its town already.
* Reach: how far from a town's point you can be and still be near it. Each town has its own, from its population.

### The short version

Each town has a reach, from 2 to 30 kilometres. Of the towns whose reach you are within, the one you are nearest to, for its reach, is named.

### A town's reach

1. Its population is taken from Wikidata, or from OpenStreetMap when Wikidata has none.
2. The reach is 25 metres times the square root of the population. A town's built-up area grows about with its population, so its width grows with the square root.
3. The reach is never less than 2 kilometres, a walk from the centre of a small town, and never more than 30 kilometres, about the edge of London or Paris.
4. When no population is known, the type decides: a city reaches 8 kilometres, as a city of about 100,000 people would, and a town reaches 3 kilometres, as a town of about 15,000 would.

### Which town is named

1. TobyMap looks at the towns within 30 kilometres of you, measured to each town's own point.
2. It keeps those that are no further away than their own reach.
3. Of those, it takes the one with the smallest share of its reach used up: distance divided by reach. So you are named Eastleigh, not Southampton, when you are close to Eastleigh and only at the edge of Southampton's much larger reach. When two are the same, the larger reach wins.
4. When none is near enough, Space says only the place, with no town. In the country between Winchester and Alton, that is what you hear.

### When "Near" is left out

* When the town has the same name as one of the areas the place says. In Southampton you hear "Southampton, England, ..." and not "Near Southampton. Southampton, ...".
* When the Cities and towns layer is switched off, or you are zoomed out beyond where it shows (250 kilometres). A place is said only where it is drawn.
* After a step, or a held key when you let it go, while you are near the same town as before, or near no town. A step says the town only when it changes, as it says any other part of the place that changes (P4-T17am, your answer to R2): from near Eastleigh to near Southampton you hear "Near Southampton", before any area that changed.
* After a scale. Only Space, Go to and a change of town on a step say it.

### Worked examples, on the Western Europe trial pack

* Winchester has about 35,000 people: its reach is 4.7 kilometres.
* Romsey reaches 3 kilometres, Southampton about 13, and London 30.
* Newport on the Isle of Wight has no population in the pack, and is a town: 3 kilometres. About 1.1 kilometres north of it, you hear "Near Newport. Isle of Wight, England, United Kingdom". About 9 kilometres away, you hear only the place.
* Paris, a city of 2.1 million, reaches the full 30 kilometres. Eleven kilometres north of it, you hear "Near Paris. ..."

## How land use with no name is named

### The short version

Most fields and woods in OpenStreetMap have no name. TobyMap names each one by what the land is used for, so you hear "Farmland" or "Woodland" rather than nothing. In the Hampshire and Isle of Wight rehearsal pack, every feature has a name.

### How it works

1. The land use stage reads each area of land use, park or school ground from the planet file, with its tag, such as landuse=farmland or natural=wood (mapdata/config/land_classes.yaml lists them).
2. An area with no name is given the words for its type, with a capital first letter: "Farmland", "Woodland", "Residential area", "Retail area".
3. Unnamed areas of the same type that touch, inside one parish, are joined into one area. A patchwork of twenty fields becomes one "Farmland". This is what keeps the land use layer small enough. Named areas are never joined; they keep their own names.

### What "leaving out unnamed land use" would mean

The rehearsal report (docs/plan/p4-t1j-rehearsal-report.md) listed leaving these areas out as one way to make a large pack smaller. It would mean dropping the "Farmland" and "Woodland" areas altogether, so the map would say nothing about what the land is used for there. The PO decided against this (26 November 2026): the use is useful to hear, so these areas stay, named by their use.


## How the centre of an area is found

### The short version

The centre of an area is the middle of its largest part, kept inside the area. The build works it out and stores it in the pack, and everything that goes to or measures to an area's centre uses that one stored point: Within's distance and direction, Enter, Space, search and hierarchy mode. This is task P4-T17ad, which the PO decided on 30 November 2026. Before it, Within measured to the middle of the rectangle drawn round the area (its bounding box), which is how the two examples below went wrong.

### How it was before P4-T17ad

1. Within, in the Information panel, said how far away the centre of each area you are in was, and in which direction. It used the middle of the rectangle round the area.
2. Enter on an area did something different. It took you to a point the build stored for the area, which was any point on its land.
3. Search and hierarchy mode used the stored point too. Within was the odd one out.

### Worked example 1: the Territorial waters of France

The Territorial waters of France run from the Channel, round the Atlantic coast, to the Mediterranean. The rectangle round them reaches from the north of France to the south-east. Its middle is about 500 kilometres south-east of the northern end, in the middle of France, on land, nowhere near the water. Within said the centre of the waters was there.

### Worked example 2: Gibraltar

The PO pressed Enter on Gibraltar, then went to Within and was told that the centre of Gibraltar was 440 metres west. The reason was the two different centres:

1. Enter took you to Gibraltar's stored point on its land.
2. Within measured to the middle of Gibraltar's rectangle, which is a different spot.

So you stood on one centre and were told how far away the other was.

### How the centre is found now

1. The build takes the area's parts. An area of one part has one; the United Kingdom has many, one for each island.
2. It picks the largest part, measured on the ground. So the centre of the United Kingdom is in Great Britain, not in the sea between its islands.
3. It takes the centroid of that part. The centroid is the middle of the area, the point where a cut-out of the shape would balance.
4. The centroid is found on a map that keeps every area its true size. On an ordinary map of latitude and longitude a degree near the pole holds less ground than a degree near the equator, so a large northern area's middle would be pulled north. For an area from 50 to 70 degrees north, the centre is at 58.5 degrees north, not 60.
5. If the centroid falls outside the part, as it can for a crescent-shaped bay or a band of territorial waters round a coast, the build goes from the centroid to the nearest edge of the part, and on across the part, and takes the middle of that stretch. For the Territorial waters of France that is in the middle of the band of water. So Enter never puts you outside the area.
6. The point is stored in the pack as the area's point. A line still stores a point on the line, and a place its own point.

### What you will notice

1. Within's distance to an area is to the same spot Enter takes you to. After Enter on an area in Within, the area's centre is where you are.
2. Search and hierarchy mode go to the new centre too, so jumping to a country lands nearer its middle than before.
3. The Run report dialog (P4-T17ba) measures to the same centre. To stay quick with tens of thousands of items it reads no feature's full details, only the pack's feature table, so the build now writes each feature's centre into that table beside its rectangle. A pack built before then has no centres in its table, and its report measures to the middle of each rectangle until it is rebuilt.
4. Packs built before P4-T17ad hold the old point on the land. With them, Within now measures to that point, so Within and Enter already agree; the centre moves to the middle of the largest part when the packs are rebuilt.
5. The PO wants to look at this again once the map has been used more.

### Limits worth knowing

1. An island cut in two by the 180 degree line, such as Wrangel Island, is stored as two parts (AD-17), so its centre is the middle of the larger half.
2. The map that keeps areas their true size is less true to shape far north or south of the area's middle. For a very tall area, such as Chile, the point chosen when the centroid falls outside may be a little off the nearest edge. It is still inside the area.


## How east works along a line of latitude

### The short version

When two places are on the same line of latitude, the shortest way between them does not run along that line. It bends towards the nearer pole. So the direction you would set off in is not exactly east: in the northern hemisphere it is north of east. TobyMap says the direction you would set off in on the shortest way. For places close together the difference is small. For places far apart it is large.

### Why the shortest way bends

1. A line of latitude is a circle round the Earth, smaller than the Equator the nearer it is to a pole.
2. The shortest way between two places is the great circle, the largest circle that can be drawn through both. Only the Equator is both a line of latitude and a great circle.
3. So the shortest way between two places at the same latitude leaves the line of latitude, rises towards the pole in the middle, and comes back. It makes an arch.
4. At the start the arch leaves to the north of east. On arrival it comes in from the north, so the direction of travel is south of east. The two directions are mirror images of each other.
5. In the southern hemisphere it is the same, mirrored: the way bends towards the south pole, so it starts south of east and arrives north of east.

### Worked example

These numbers come from TobyMap's own geodesic code (mapcore/geo/geodesy.py) on the WGS 84 ellipsoid. Directions are degrees clockwise from north, so 90 is exactly east.

Near places: 51 degrees north, 0 east, and 51 degrees north, 1 degree east.

1. The distance is about 70.2 kilometres.
2. The direction at the start is 89.6 degrees, just 0.4 degrees north of east.
3. The direction on arrival is 90.4 degrees, 0.4 degrees south of east.
4. The way rises about 100 metres (0.001 degrees of latitude) above the line. For practical purposes it is east.

Far places: 51 degrees north, 0 east, and 51 degrees north, 60 degrees east.

1. The distance is about 4,092 kilometres.
2. The direction at the start is 65.8 degrees, which is 24.2 degrees north of east (north-east-ish).
3. The direction on arrival is 114.2 degrees, which is 24.2 degrees south of east.
4. At the highest point the way reaches about 55.0 degrees north, 4 degrees of latitude (about 440 kilometres) north of both places.

So if you were told "east" for the far places, setting off due east would curve you away from the shortest way. This is the situation in a guessing game such as Worldle, where a far-off guess can be said to be east of you while the shortest way starts well north of east.

### What TobyMap says

TobyMap says the direction you would set off in on the shortest way, the direction at the start. This is kept as it is (R8). It will be looked at again if users find it confusing.

## How the map is drawn: a jump, a step, and why the first drawing is slower

### The short version

A jump and a step draw the map in the same way. Both ask for a whole new drawing, made from the pack tiles that touch the view. There is no separate way of drawing for a jump. What differs is how often a drawing is asked for, and whether names are put on it. A jump or a single step always asks for a drawing, with names. While you hold an arrow key, drawings are asked for only a few times a second, and the names wait for the release. What makes a drawing slow or quick is not the kind of move. It is whether the pack tiles it needs have already been read and decoded.

### Words used in this section

* A drawing is one picture of the map, made from the core's shape list.
* A pack tile is the part of a pack that holds the shapes of one part of the world.
* The pack tile cache is the memory that keeps pack tiles already read, with their shapes decoded.

### What is drawn at a jump and at a step

1. A jump (for example going to a place from search, or Go to) moves you, remembers where you were, and asks the shell for a drawing. A single step does the same.
2. The drawing is the same either way. The core finds the layers shown at your scale, finds the features that reach into the view, and reads only the pack tiles that touch the view. It cuts the shapes to the view, projects them and hands the shell a shape list. The shell only paints it.
3. If more features than the drawing limit reach into the view, the largest are drawn and the rest are left out, and the status line says so. This is again the same for a jump and a step.
4. Names are placed on the map after the shapes, by the core.

### What is different while a key is held

1. The first press is a step like any other.
2. The repeats are real steps, so you really move. But the core asks for a drawing at most a set number of times a second (the held draw rate setting), not at every step.
3. Names are left out of the drawings made while the key is held, and drawn when you let go.
4. The panel and the details wait for the release. The Information panel waits for the keys to stop, so it is not rebuilt at every step.
5. On the desktop the drawing is made in a thread of its own, in short steps. If a newer drawing is asked for, a young drawing is dropped for it. One already half a second old is finished first, so a held key still moves the map. Only the latest is kept. In the web version the drawing is made in short steps when the worker has nothing else to do, and a newer request takes the place of an older one.
6. A drawing that takes more than 2 seconds says "Still drawing the map", once.

So a held key draws less often, and without names. A jump does not need this, because it is one move and so one drawing.

### What is kept from one drawing to the next

1. The pack tile cache keeps each pack tile read recently, with the shapes of it decoded, until it is full. Then the pack tile used longest ago goes first. The limit is 256 MB on the desktop and 96 MB in the browser (the tile_cache_mb default). "Where am I" and Nearby use the same cache.
2. The finished picture is not kept. Every drawing is worked out again from the pack tiles, and the shell shows only the latest.
3. The scene builder is kept between drawings. What else it keeps is not checked.

### Why the first drawing of an area is slower

1. The first drawing in a new place must read its pack tiles from the pack and decode their shapes. Decoding is the slow part. Before P2-T14c about 3,600 shapes were decoded one at a time for one drawing.
2. Now all the shapes of a pack tile are decoded together in one pass, and kept in the cache. This made the first drawing 3 to 5 times quicker. On the world pack the slowest drawing of a walk went from 362 ms to 116 ms on the desktop, and from 1.2 seconds to 238 ms in the browsers.
3. After the first drawing the pack tiles are in the cache. Choosing the shapes then usually takes 0 to 9 ms on the desktop and 1 to 16 ms in the browsers.
4. The next step usually stays in the same pack tiles, so it is quick. A step into new pack tiles, or a jump a long way off, is like the first drawing again, because those pack tiles have not been read.
5. The core has a way to read the pack tiles round a point in advance, in the background (Store.prefetch). No place that calls it was found in the core or either shell, so it is not checked that anything uses it. The timing work found that reading ahead did not help the first drawing, because you arrive at a new place before anything can be read.

### Worked example

Take a walk with nothing in memory.

1. The first drawing needs the pack tiles round you. It reads and decodes them. On the world pack on the PO's laptop this was about 116 ms on the desktop at its slowest.
2. You hold Down. Drawings are asked for at the held draw rate, without names. Most of them use pack tiles already cached.
3. You cross into the next pack tile. One drawing is slower, as its pack tiles must be read.
4. You let go. The core describes where you ended and draws once more, with names.
5. You jump to a city on the other side of the world. That is one drawing, in new pack tiles, so it is as slow as a first drawing. Jumping back soon after is quick if the cache still has the old pack tiles.

### What you will notice

* A jump to a far place can take a moment to show its map. A step in a place you have just been is quick.
* While you hold a key the names are missing, and they come back when you let go.
* If a drawing is very large or slow, the status line says some features were left out, or the application says "Still drawing the map".
* Not checked: the exact times on your laptop now. The figures above are from the timing findings in docs/plan/p2-t14-drawing-timing.md.

## Layers of government named by level

* The four layers of government are named by their level: First-level divisions, Second-level divisions, Third-level divisions and Fourth-level divisions. They were Regions, Counties, Districts and Parishes (DP229).
* The names appear in the Layers list, in the layer settings, in group headings such as "Second-level divisions 2", and in the details words.
* A single area is still said in its own country's word: "Somerset, county of England".
* Packs already built hold the old names. The core ignores them for these four layers and says the new ones, until the packs are rebuilt.

## How an island that is also a political area is said

### The short version

The Isle of Wight is an island and a county on the same land. The pack keeps two features for it, one in the Islands layer and one in the Counties layer, and the build stores that they are the same land. TobyMap treats the two as one place (R3, P4-T17ab).

### What you hear

* Space says it once, in the place its view gives it. In the Political view the county is said, among the political areas. In the Physical view the island is said, among the physical features.
* Wherever a kind is said, both kinds are said, the island's first: "Isle of Wight, island and county of England". This is in search results, Details, the World list and the choices Up offers.
* Search finds it under either kind.

### How it works

* The two features are joined when they have the same name and the build stored them as the same land. Anglesey the island and the Isle of Anglesey the county are not joined, as their names differ and the county holds Holy Island too.
* The search index holds one row for the two, so a name is not listed twice. The build keeps the county's row over the island's, and the island's over a parish's. When you narrow a search to Islands, TobyMap also looks at the rows of countries, regions and counties, and finds the island through its county.
* Most counties have no island of their name. Before reading a county's stored relationships, TobyMap looks in the feature table, held in memory, for an island whose box is like the county's. Only a few counties pass, so the World list opens as quickly as before.

### Worked example

* Sark: the search result is "Sark, Guernsey, island and region of Guernsey".
* St Mary's in the Isles of Scilly, with the England pack: "island and civil parish of the Isles of Scilly". In the Political view Space starts with St Mary's the parish; in the Physical view with St Mary's the island.
* Jersey: "island and Crown Dependency of the British Crown".

## How two places of one name are told apart

### The short version

Malta the country holds Malta the island, and they are not the same land: the country has Gozo and Comino too. Both keep the name people use. In a list of the Information panel, such as Within, each is said with its kind. In the place said, the name is said once.

### What you hear

* Within: "Malta, island" and "Malta, country", each with its distance and direction.
* Space: "Port Region, Malta, Maltese Islands, Europe". The name is said once, as it is at St Peter Port for the three areas called Guernsey.
* Details for the country: "Official name: Republic of Malta".

### How it works

* In a list of the Information panel, TobyMap counts the names. A name that comes twice or more is said with its kind; a name that comes once is said alone.
* In the place said, the first area with a name is said, and any later area with the same name is left out, whether or not it is the same land. Guernsey and Malta are said by this one rule.
* When the pack is built, the official-names stage finds each country, region or county that holds an island of its name, the island being at least half its land. For each, it reads OpenStreetMap's English official name and puts it in Details. The names themselves are not changed.

### Worked example

* At Valletta, the Western Europe trial pack: Within lists "Port Region", "Malta, island", "Malta, country", "Maltese Islands" and "Europe".
* A search for Malta finds the country first, as before.
* At St Peter Port, Space says "St Peter Port, Guernsey, Channel Islands, British Isles, Europe": the island, the region and the country are all called Guernsey, so Guernsey is said once. At Valletta, Space says "Port Region, Malta, Maltese Islands, Europe".

## How the build decides which places and lines a view shows

### The short version

* Each place and each line in a pack has a shown from scale: the widest scale at which it is drawn and listed. Closer in than that it is shown; farther out it is not. The build works it out (P4-T17bh, your answer to DP237).
* The aim is about 25 features of one layer in a view, the most important first, spread across the view. At Scale 25 kilometres over Somerset you hear the larger villages, not all of Somerset's hundreds; at Scale 5 kilometres over Taunton, the hamlets and suburbs round it too.
* Areas do not have one. They keep the size rule, which leaves out an area too small to see at the scale.
* The layer's own scale range still switches the whole layer on and off, as before.

### How the build works it out

1. Each layer's features are put in order of importance, by the importance record, mapdata/config/importance.yaml. Villages, suburbs and hamlets: by type (village, then suburb, hamlet, quarter, neighbourhood), then population, then whether Wikidata knows them. Roads and railways: by class, then length. Rivers and streams: by length. Points of interest: by type, such as a railway station before a bus stop, then whether they have a name of their own. Features still equal are taken in an order spread evenly across the map.
2. Starting at the widest scale, 10,000 kilometres, the map is cut into grid squares half a view across. In each square, the most important features not yet kept are kept, until the square holds a quarter of 25, counting those already kept at wider scales. A view is then about four squares, so it holds about 25.
3. The build does the same at each scale in turn, closer and closer, metric and imperial together, so either kind of scale holds about 25. A feature kept at a scale is shown from that scale.
4. At the closest scale, 100 yards, every feature left is kept, so everything is shown when you are close enough.

### When a layer's features cannot be told apart

* Benches, bins and post boxes are all equal to the importance record: none has a name of its own, and no kind matters more. Choosing some of them would be choosing at random.
* So such a layer gets no shown from scale. Instead the build measures how crowded it is (the 95th percentile of the 1 kilometre squares that hold any of them) and suggests a scale range for the whole layer, in its report, where a view would hold about 25. For post boxes, benches and bins in England: 27 to a square kilometre, so 250 metres and closer.

### Where it applies

* The drawing, Nearby and look around, Contained by, Overlapping and Passed over show only features whose shown from scale holds the scale you are at.
* Contained by still knows the rest: they are in its Run report, under their layer's heading, so the report holds everything wholly inside the feature.
* Search, Bookmarks and the Run report dialog are never limited by it, nor is "where am I".
* A pack built before P4-T17bh has no shown from scales, and every feature in it is shown, as before.

### Worked examples

From the England pack's data of 28 November 2026, worked out by the stage (it took 43 seconds for all of England), with a view of twice the scale across:

* Scale 25 kilometres over Somerset: 29 of the 686 villages, suburbs and hamlets in the view, such as South Petherton, Bishops Lydeard, Street, Cannington and Creech St Michael. Main roads: 22 of 51.
* Scale 5 kilometres over Taunton: 22 of the 62, such as Creech St Michael, Bishop's Hull, Norton Fitzwarren, Trull, Staplegrove, Monkton Heathfield and Henlade. Main roads: all 11. Stops: 25 of 806, Taunton station and the busier bus stops.
* Scale 25 kilometres over London: 21 of 1,034 places; stops 30 of 92,868, all railway stations.
* Scale 5 kilometres over London: 25 of 136, such as Kensington, Islington, Marylebone, Whitechapel, Brixton and Clerkenwell.

### Changing it

* The number in a view is per_view, at the top of mapdata/config/layers/base.yaml: 25. A layer may give its own.
* The order of importance is in mapdata/config/importance.yaml. Changing either runs only the shown-from stage and the writing stage again, a few minutes, never the reading of the planet file.

## How network mode works

### The short version

Network mode lets you travel along a road, river, railway, coast or border from junction to junction, instead of stepping a set distance across the map. You press N while you are on a line. Up goes along the link you have chosen and stops at the next junction. Left and Right choose between the links there. This section is the network mode part of the user guide for Help, which is not yet written (P3-T15).

### What you hear

* N on a line: "Network mode." then the line you are on and how far the next junction is. At a junction you hear the junction and each road leading away, from the way you face.
* Left and Right at a junction: a short tone from the link's direction, then its words in the spatial voice from the same place: "Right, Chessel Avenue, 220 metres, to Westfield Road and Hill Lane".
* Up: travel to the next junction, passing through bends and places where only the name changes. Down goes back the way you came.
* Shift with Up, Down, Left or Right: a scratch journey. Letting go of Shift takes you back, with no sound, to where you were, and says where that is.
* Space says where you are, and Details lists the roads at the junction.
* N again leaves, and puts back the orientation you had.

### What a sighted helper sees

The map draws the current junction as a ring and the link Up would travel along, thick, in the highlight colour. Part way along a link there is no ring, only the link.

### Where the settings are

Settings has a Network tab: "Network mode directions", "Respect step distance on networks", and the turn time in seconds. The earcon "Link's direction" is in the Earcons tab. F1 on the map lists every key, built from the command registry, and the key reference, docs/design/keymap.csv, has them for each platform.
