# Explanations

This document explains how parts of TobyMap work, in plain words, for anyone who wants to understand the design without reading the code. Each section covers one topic. The words used follow the glossary (glossary.md), which gives each one exact meaning. The technical decisions themselves are in architecture.md.

## How the build trims countries to the coastline

### The problem

A country's boundary in OSM includes its territorial waters, usually 12 nautical miles out to sea. The UK's boundary covers 403,068 square kilometres, but only 243,533 square kilometres of that is land. Without trimming, standing 5 km off Brighton would say "United Kingdom" instead of the sea.

### Words used in this section

These are defined in full in the glossary.

* Area: one country, region or county, as its OSM boundary draws it, sea included.
* Land tile: one shape in the land polygons file. It is either a whole small island, or a slice of a bigger island or a continent, cut along the lines of latitude and longitude at every whole degree. So Great Britain is not one shape in the file; it is many land tiles, each no bigger than one degree north to south by one degree east to west. Each land tile overlaps its neighbours very slightly, so there are no cracks between them.
* Reading box: a rectangle on the map, given as its west, south, east and north edges in degrees. It is used only to decide which land tiles to read from the file. For example, the Europe reading box runs from 19 degrees west to 16 degrees east, and from 27 degrees north (below the Canary Islands) to 61.5 degrees north (above Shetland).
* Part: one separate bit of an area's finished shape. The mainland of Great Britain is one part of the UK, Skye is another, and every islet and rock is another.

### The land polygons

* OSM has a separate, worldwide product called the land polygons, made from the coastline lines that mappers draw (tagged natural=coastline).
* The OpenStreetMap community's coastline tools join all those lines into closed shapes every day. The result is all the land in the world, including every island, with the sea removed.
* It comes ready to download, already cut into land tiles: about 870,000 for the world. It is fetched with `mapdata fetch land-polygons`.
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

Examples of what the trimming gives:

* Gibraltar: 93 square kilometres with its waters, 7 square kilometres of land.
* Andorra: unchanged at 467 square kilometres. It has no coast, so every land tile is either wholly inside it or cut only at its land borders.
* Islands: they come out without any special handling. Skye, the Isle of Wight and the Canary Islands each end up as part of the right country and county.
* Checks: sea points, such as off the Pointe du Raz and in the Solent, are in no area. The build also looks for land that ended up in no country, and found none.

### Limits worth knowing

* Lakes and rivers stay land. The land polygons remove only the sea, so Lough Neagh is still inside Northern Ireland. That's right for saying where you are. Lakes and rivers come from their own layers.
* Estuaries depend on mappers. Where a river meets the sea, mappers decide where the coastline crosses the river. Upstream of that point the river counts as land, so for example the Thames counts as land through London.
* The dates should be close. The boundaries come from the planet file and the coastline from the land polygons. If their dates are far apart, where either has changed the two might not quite meet, so a build uses a planet file and land polygons from close dates.

## How the build shares its work between the processor's cores

### The problem

A typical laptop processor has 4 cores, and each core can run two threads, so 8 things can happen at once. A build that ran on one thread used only about 30% of the processor, and some steps took the better part of an hour. At that speed, building the whole world could take days.

The graphics card can't help. It is very fast at the arithmetic used in neural networks, but the map build does polygon geometry: cutting, joining and comparing shapes. The library that does this, GEOS, only runs on the processor.

### Workers

The build now works like a small office. The main process is the manager. It splits a slow step into many small jobs and hands them to worker processes, which run at the same time on different cores. Each worker sends its result back, and only the manager writes the files and the report, so nothing gets mixed up.

These steps are shared out among workers:

* Cutting each area to the land. Each area is one job. The biggest go first, so a large country isn't left until the end.
* Checking that neighbours meet exactly. Each layer is one job.
* Writing the pack. The shapes are cut into pack tiles in batches, then the pack tiles are encoded in batches. Both kinds of pack (WKB and compact coordinates) are now written from one cutting, where before each was cut separately.
* Drawing the pictures. Each picture is one job, and the globe views are another.

### How many workers

* 3 by default, while the laptop is in use. The laptop stays usable, though a bit slower. Running all 8 threads flat out also makes the chip hot, and it then slows itself down.
* 6 with `--away`, when nobody is using the laptop.

### Memory comes first

Each worker holds its own copy of the shapes it's working on, so more workers means more memory. Two builds running at once can run the laptop out of memory. So:

* a new job only starts while at least 6 GB of memory is free. When memory is short, fewer jobs run at once, and the build carries on more slowly instead of stopping;
* if free memory falls below 3 GB, the build stops by itself, writes its report so far and a note of where it stopped, and keeps everything it has finished, so the next run carries on from there;
* this check pauses while the planet file is being read, because reading it fills memory with a copy of the file that Windows can take back at any time.

### Before a heavy build

Before a heavy build starts, whoever runs it is told that the laptop will be slower: which build, how many cores, and roughly how long. The first lines of the build's report say the same, including how long the last run of that build took.

### What made the biggest difference

Sharing the work between cores helps, but the biggest gains come from doing less work, not from more cores. Examples:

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

* The planet file is the whole of OpenStreetMap in one compressed file. A recent one is about 96 GB, and takes close to an hour to download.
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
* It takes a few hours and most of the laptop's memory, and the result is about 140 GB for the whole planet. It is made once for each planet file, and every build after that uses it.
* The GeoDesk library leaves out some details a build never needs, such as who last edited each feature.

### Step 3: picking out the areas

For the world pack, the build asks the GeoDesk library for:

* every country, at OSM level 2;
* every first-level division, at OSM level 4, such as England, Scotland, Wales and Northern Ireland, or Spain's autonomous communities.

Each one comes back as an outline that includes the sea out to 12 nautical miles. Some need repair first. For example, a mapper may have left a small gap where two ways should meet, so the outline doesn't close. The build closes small gaps like this and lists every repair in its report.

### Step 4: adding the other sources

OSM's boundaries aren't enough on their own, so the build adds:

* the land polygons: all the land in the world, made by OSM from the coastlines. They are used to remove the sea from each area;
* the VLIZ seas: the names and shapes of the oceans and seas, such as the English Channel and the North Atlantic Ocean. Without them, a point at sea would have no name.

Each source's licence and date are recorded, and go into the pack's attribution. The planet file and the land polygons should be from close dates, so that the coastline in one matches the coastline in the other. That's why a planet file is chosen to go with the land polygons nearest in date.

### Step 5: trimming and cleaning

* Each area is trimmed to the coast with the land polygons. The section "How the build trims countries to the coastline" explains this.
* The seas get the land taken away, so a sea and the land beside it meet exactly at the coast.
* Each layer is cleaned, so that neighbours meet with no gaps and no overlaps. For example, where OSM's borders of Burgos and Soria in Spain overlap, the overlap is given to the one that shares the longer border with it.
* Every point on Earth must end up in a country or a sea (LOC-6). Where the data gives no name, such as Bir Tawil, which no country claims, the land is named Unclaimed.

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

The examples are taken from a small real pack that holds the UK, France, Spain and their neighbours: 21 countries, 42 regions and 287 counties. It is 38.4 MB. The packs the application uses hold more records, but the ideas are the same.

### One file, many records

A pack is like a reference book with its contents page at the back.

* The pages are the records. Each record is compressed on its own, so any one of them can be read without reading the rest.
* The contents page is the directory. It lists every record by name, with where it starts in the file and how long it is.
* To open a pack, the application reads the first 40 bytes of the file, the header, which say where the directory is. Then it reads the directory, and after that only the records it needs.

This example pack has 5,318 records:

* the manifest;
* the feature records, as one list;
* 5,316 pack tiles.

This matters most in the web version. There, each read can be one download, so the browser fetches only the few records for where you are, not the whole pack.

### The manifest

The manifest describes the pack. In the example pack it says:

* its name;
* its source, the GeoDesk library made from the planet file;
* its licence, ODbL 1.0, OpenStreetMap contributors;
* that shapes are stored in compact coordinates;
* its tile levels, 3 to 17.

A full manifest also holds the pack's version and date, the application versions it works with, every source with its licence and date, its layers, and its drawing levels.

### Feature records

Each area has one feature record. Two from the example pack:

* the United Kingdom: identifier osm:r62149, in the Countries layer, of type country, 243,533 square kilometres;
* Hampshire: identifier osm:r172799, in the Counties layer, 3,674 square kilometres, and in the United Kingdom.

The identifier is the area's number in OSM, so osm:r62149 means OSM relation 62149. It stays the same in every pack, so a bookmark to it keeps working. Each record also holds the other facts from step 6, such as the colour number and a point on the land.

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

A second rule applies to packs built now: a pack tile is also split when all its tile entries together hold more than 20,000 points. Without it, one pack tile in southern Norway held 332 municipalities, and every lookup there took three quarters of a second. In the example pack, the level 3 pack tile around Winchester holds 42 whole shapes of small counties and cities, 360 KB in all. In a pack built now it would be split.

### Compact coordinates

Each point of a shape is a latitude and a longitude. A pack stores them in compact coordinates:

* each number is a whole number of ten-millionths of a degree, which is about 1 cm. So 51.063 degrees north is stored as 510,630,000;
* each point after the first is stored as the difference from the one before. Points along a coast are close together, so the differences are small numbers, such as 412, and small numbers take only one or two bytes instead of eight.

This makes packs about five times smaller. The UK, France and Spain took 38.4 MB instead of 172.3 MB.

### Finding what is at a point: Winchester

Here is what the application does to find what is at Winchester, 51.063 north and 1.308 west, in the example pack.

1. For each tile level from 3 to 17, it works out which pack tile contains Winchester, and looks for that pack tile in the directory. At 7 of the 15 levels a pack tile exists there, so it reads 7 records. At the others there is nothing to read.
2. It goes through every tile entry in those pack tiles:
   * a covered note counts at once. The level 9 pack tile has covered notes for the UK and England, and the level 10 pack tile has one for Hampshire;
   * a shape is tested to see whether Winchester is inside it. Most aren't, because a pack tile holds every area with a shape anywhere in it. For example, the level 8 pack tile holds a shape of the Isle of Wight, and the level 6 pack tile holds Warrington. Both answer no.
3. It sorts what it found, smallest first: Hampshire, England, United Kingdom.

On a busy laptop this took about 85 milliseconds, most of it on the 42 shapes in the level 3 pack tile. With the second rule above, a lookup takes about 20 milliseconds. The pack tiles it read are kept in memory, in the pack tile cache, so the next step near Winchester needs few or no new reads.

### Finding what is at a point: the sea off Dorset

At 50.6 north, 1.9 west, a few kilometres off the Dorset coast:

* the level 7 pack tile there holds the UK's south coast, as a shape of 3,733 points;
* the point is outside it, and outside every other shape in the pack tiles read;
* so the example pack answers "sea, no land area".

The world pack also has the VLIZ seas, so the same point is in a sea, and you hear "English Channel".

### Drawing tiles

A pack also holds drawing tiles. They are pack tiles holding the simplified shapes from step 7, one set for each drawing level. They are used only to draw the map. Finding what is at a point, as above, always uses the exact shapes.

### How a pack is checked

A pack is checked in three ways.

* A check number for every record. The directory holds a short number worked out from each record's bytes. When the application reads a record, it works the number out again. If one byte of a pack tile is damaged, say by a failing disk, the numbers differ, and that pack tile is reported as damaged. The application carries on without it, and everything else in the pack still works (NFR-4).
* A checksum for the whole pack. The build writes a small file beside the pack, such as world.pack.sha256, holding a long number worked out from every byte. After a download, the application works it out again. If it differs, the download is damaged or incomplete, and you are asked to download it again (PCK-5).
* The versions it works with. The manifest says which application versions the pack is for. An older TobyMap opening a pack that needs a newer one says so and asks you to update, rather than misreading it.

Every message for these comes from the templates, so each is clear when spoken, for example: "world.pack needs TobyMap 0.2.0 or later, and this is TobyMap 0.1.4, so it was not opened. Update TobyMap to use it."

Building the same pack twice from the same sources gives exactly the same file, byte for byte (DMT-1). That is why the build date in the manifest is the date of the newest source, not the day of the build.

### Packs in later phases

The world pack covers the whole world. Other packs can be added. A pack can cover a smaller area, such as Great Britain, and hold other layers, such as roads, and both are stored in the same way, as records, pack tiles and tile entries. Where two installed packs cover the same place, the application uses the more detailed one there (AD-14). The section "How several packs work together" explains this.

## Where packs and their files are kept

A pack is always one file, such as world.pack. Nothing inside it is a folder: its parts are records, as "What is inside a pack" explains. The folders are on the computer, and there are two separate sets: the ones TobyMap uses while you explore, and the ones mapdata uses to build packs.

### TobyMap's own folder

On Windows this is C:\Users\<your name>\AppData\Roaming\TobyMap. It holds:

* packs: the packs TobyMap opens when it starts, one file each, such as world.pack and louisville.pack. The Pack manager downloads into here and removes from here. You can move it to another drive from the Pack manager. Only files ending in .pack are opened, so a renamed copy such as world.pack.4nov-old is left alone.
* settings.json: your settings, and where you were when TobyMap closed.
* bookmarks.geojson: your bookmarks.
* problems.log: faults TobyMap noted, for finding what went wrong.

Starting TobyMap with --pack and a file or folder uses that instead of the packs folder, for that run only. It takes one file or one folder, so to open two packs this way, both must be in one folder.

### The data folder, where packs are built

On the PO's laptop this is E:\osmdata, shared with the PO's own files. mapdata writes only inside its tobymap folder there, which holds:

* downloads: the sources as downloaded, one folder for each, such as the planet file, Natural Earth, Wikidata and the land polygons. A build only reads them.
* working: one folder for each pack, holding one folder for each stage of its build, such as 19-relationships followed by a fingerprint. Each keeps that stage's results, so a later build whose stage has the same fingerprint skips the stage. A stage whose settings, sources or code change gets a new folder with a new fingerprint; the old one is kept, because mapdata never deletes. The writing stage's folder holds the pack itself as first written.
* output: one folder for each pack, holding the finished pack and its checksum file, the build log, the console file, and the quality report with its lists. This is the copy that is published.
* browse: a copy of a world pack kept apart from the builds, so it can be explored, with browseWorld.bat, while a new one is being built.
* created files.txt: the created files list, every file mapdata has made, so it overwrites only its own files.

### How a pack gets from one to the other

A build writes the pack into its stage folder in working, then copies it to output. Publishing uploads the copy in output to its release on GitHub and updates the catalogue. The Pack manager reads the catalogue and downloads the pack into TobyMap's packs folder. The packs folder is never filled from the data folder, unless you copy a pack there yourself.

The Pack manager offers an update only when the catalogue gives a pack a higher version number than the one installed. A pack rebuilt and published under the same number is not offered, so an older copy can stay in the packs folder unnoticed. On 18 December 2026 this happened with the World pack: the copy in the packs folder was from 6 November and had no continents, so the World list had nothing under World but Disputed areas and Unclaimed areas.

## How TobyMap measures the Earth and moves you on it

This is the core's geodesy. It is the arithmetic that every other part of the application relies on when it deals with a position. It isn't about map data: it doesn't know about countries or seas. It answers questions about points on the Earth.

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

The Earth is slightly flattened. Working it out on a perfect ball is wrong by up to about half a percent, which can change a spoken distance. For example, from the start position, Belgium's label point was 424 km on the ball, said as 420 kilometres. On the ellipsoid it is 426 km, said as 430. The application uses the ellipsoid, through a free library called GeographicLib (MIT licence). It is written in plain Python, so the web version runs exactly the same sums in the browser.

### Numbers, not words

The last part turns a measurement into what should be said, in your chosen style, but only as a number and a short code. For example:

* 344,000 metres in metric is the number 340 and the code for kilometres. In imperial it is 210 and the code for miles.
* A bearing of 47 degrees is 47 exactly, about 50 when rounded to 10 degrees, 2 for 2 o'clock, or the code for north-east with 8, 16 or 32 compass points.
* Coordinates are given to 5 decimal places, about 1 metre, or in degrees, minutes and seconds.

The words themselves, such as "kilometres" and "north-east", are added by the templates. So every word the application says stays in one file, where it can be checked and, one day, translated.

### What you will notice

Stepping in metres and kilometres, "where am I", distances in the Information panel and the formats you choose in the settings are all built on this.


## How the world pack is built, one grid square at a time

This explains how the world pack, the pack of the whole world, is made. It is built by `mapdata build world`.

### The idea

The world is cut into 64,800 grid squares of one degree each. Each grid square is built on its own, from the land polygons, the countries and first-level divisions read from the planet file, and the ocean regions. In each grid square, all of them are made into one set of faces that covers the grid square with no gaps and no overlaps, and the faces are simplified together. The edge of each grid square is held fixed, so a coast or a border that crosses from one grid square to the next meets exactly. That is how there are no gaps in the world (LOC-6).

### The steps

1. Read the planet file, in a short-lived process, for the countries and the divisions. This takes about 4 minutes.
2. Build the grid squares, 8 at a time. Open sea is written at once. The other 28,142 take about 46 minutes. Each is kept as it is finished, so a stopped build carries on from there.
3. Join the grid squares into whole areas. Land that no country holds is named. Water that no ocean holds is given to the ocean beside it. Every area gets a colour number that none of its neighbours has. A check then looks at every quarter of a degree of the Earth and finds a country or a sea at each of the 1,036,800 points.
4. Write the pack: the exact shapes in pack tiles, and three drawing levels in drawing tiles. About 25 minutes.
5. Check the pack: the check places, each country's area against Wikidata, and both sides of the 180 degree line.

### What the build had to decide

* Antarctica is not a country in OpenStreetMap, so it had no outline. All land south of 60 degrees south that no country holds is one territory, Antarctica, 13.95 million square kilometres, within 0.3 per cent of one of Wikidata's three figures for it.
* Where OpenStreetMap puts land in two countries, the smaller area keeps it. The build report lists the places where this happens.
* Land in no country is named Unclaimed, except Bir Tawil, which is on a list in the settings.
* Water with no ocean beside it, such as the Caspian Sea, is named from a list in the settings.

### The drawing levels

A map frame must stay near 10,000 points to be painted in time (VIS-1). So the pack holds three simplified copies of every shape, each with the parts too small to see left out, but never the largest part of an area. They serve views of at least 4,000, 1,000 and 150 kilometres across. Closer in, the exact shapes are drawn. The exact shapes are what "where am I" and distances always use, so a simplified copy never changes what you hear.

### What you will notice

The application reads this pack as its base map, so every point on Earth has a country or a sea to name.


## How "where am I" and Nearby find places in a pack

This explains how the application asks a pack what is at a point and what is near it. The code is `mapcore/store`.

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

Every "where am I" and every Nearby distance comes from this.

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

The map is drawn from the pack, not from a separate picture. The core chooses what to read from the zoom, which is how far you hear. The map is drawn at a fixed scale for each zoom, so a bigger window shows more map round the edges.

* A wide view (more than 25 km across) uses a drawing level, the coarsest one that is still good for that width. The base pack lite has three, for views up to 4,000, 1,000 and 150 km across.
* A close view uses the exact pack tiles at every tile level, because the drawing levels are too rough for it.
* Only the tiles that touch the view are read. Their shapes are then cut to the part of the world in view, so a country's whole outline never has to be drawn to show a corner of it.
* Points less than about a pixel apart are joined into one, which is why a picture stays near 10,000 to 25,000 points.
* The edges that exist only because a shape was cut along a pack tile, the 180 degree line or the South Pole are marked. They are filled in but never outlined, so Fiji and Russia look whole across the line.
* Oceans are drawn first, then countries, then first-level divisions on top. The area you are in has a thicker outline.

## How several packs work together

This section explains what happens when more than one pack is installed: the world pack, and later regional packs such as Great Britain, and grid packs such as detailed elevation. The design is in architecture AD-13, AD-14 and section 6.8. The sections below say which parts exist and which are still to come.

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
* Regional packs follow Geofabrik's extract boundaries: a country, or a part of a large country, such as California. These areas do not overlap, so two regional packs never compete for the same place (PCK-1).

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

The application joins what both packs say about such a feature into one record, so Within, Contains and Bordering list Hampshire once:

* The record that speaks for the feature is the one that holds all of it. The England pack holds the whole of Hampshire, so its record gives Hampshire's area, outline length and neighbours. The England pack holds only part of the United Kingdom, so the world pack's record speaks for the United Kingdom.
* That pack answers alone for the layers it knows in detail there. The other pack adds only what it alone knows: the world pack adds the towns, railways and islands in Hampshire, and the England pack adds the districts and parishes in the United Kingdom.
* A pack that holds only part of a feature says nothing about where the whole of it lies, or how long its outline is.
* A feature only the regional pack has, such as a parish, sits inside its district, its county and its country, and then inside whatever holds the country in the world pack. So Within for a parish in Winchester ends with the United Kingdom and Europe.
* Up in hierarchy mode from a district reaches the county, and Contains for the county lists the parishes.

One search reads both packs' search records, and a feature both packs hold is listed once:

* Its name, description and point come from the pack that holds all of it, the same pack whose record speaks for it. So searching for Hampshire gives "Hampshire, England, United Kingdom", not a part of Hampshire, and a town the England pack holds whole is described by the England pack, which knows its district.
* It is found as well as either pack's name for it allows: a name only one pack knows still finds it.
* Its importance is the higher of the two. A pack that holds only part of a feature counts only that part, and a pack built without Wikidata knows nothing of its Wikimedia pages, so neither should push it down the list.
* A world pack feature that the England pack leaves out where it covers the land is still found. Only 3 are left out over England: an unnamed railway line and the two Channel Tunnel lines, which carry on to France.

Roads and paths that cross from one regional pack into the next join at the same OpenStreetMap points, so travelling along them carries on across the join.

### Grid packs

A grid pack, such as detailed elevation or climate, holds a value at each point instead of shapes (DAT-6). It never competes with the packs of areas.

* The base pack holds only coarse elevation and depth. The detailed grids are planned as optional grid packs (PCK-1).
* A grid pack is read only when you ask for a value, or when a grid is played as pitch while you move (planned). That is one read from one pack.

### Where more packs do cost something

Stepping does not slow down, but a few other things do a little more work:

* Search: each pack has its own search index, so a search asks each installed pack and joins the answers.
* The Information panel: groups such as Bordering and Contains join the relationships from every pack that holds the feature. This already runs in the background, so a step never waits for it.
* Opening: each pack's directory and lists are read when TobyMap starts, which takes a little time and memory for each pack. Memory with the base pack and the Great Britain pack together is kept within 2 GB (NFR-3).
* Drawing a wide view: zoomed out, the drawing levels are used, so street detail is never drawn at the scale of a continent.

With the handful of packs a person is likely to install, this extra work is small, and steps on the Great Britain pack are held to the step time in NFR-1.

### Getting packs

The pack manager lists the published packs from one small file, the catalogue, with each pack's size and date. It downloads a pack, checks its checksum, and offers updates. The desktop downloads from GitHub Releases. The web version keeps its packs in the browser's private storage, downloaded from a copy on Hugging Face, and can read from a pack while it is still downloading (PCK-2, PCK-4). A user who is online may later be able to explore an area before installing its pack, by reading only the records needed over the internet (PCK-3).

## How the Information panel's groups are filled

This section is the definition of the Information panel: what each group holds, how its distances are measured, and how hierarchy mode uses it.

### Words used here

* Your position: where you are on the map.
* Current feature: what the groups Bordering, Contained by and Overlapping are about. When stepping, the first area "where am I" says; after Enter on an item, a search result, or a move in hierarchy mode, that feature; with a current layer, the area of that layer where you are.
* The view: the circle round your position whose radius is the zoom distance. At zoom 25 kilometres, everything within 25 kilometres of you.
* Visible: a feature whose layer is on, and which passes the size rule: an area must be at least its layer's minimum width, as a share of the zoom distance. Lines and places always pass the size rule.
* Nearest point: the point of a feature nearest your position. For a place, its position.
* Its own point: a point the build chooses for each feature, on its land for an area. Enter on an area, search and hierarchy mode take you there.
* Wholly inside: all of a feature is inside another, allowing 0.5 percent for the roughness of outlines. For a mountain range or another land area, only its land is measured, so the edge of Exmoor that lies in the sea does not stop Exmoor being wholly inside England.
* Partly inside: more than 0.5 percent of a feature is inside another, but not all of it.
* Nearly touches: two areas of the same layer that share no border, with a gap between them no wider than a quarter of the smaller area's width, and never more than 5 kilometres. Each area keeps at most the 10 nearest. So Hampshire nearly touches the Isle of Wight, 1.3 kilometres across the Solent, but two islets 3 kilometres apart do not.
* Stand-in area: land of a region that the build found in none of its counties, and filled with an area named after the region, such as "England" in the Counties layer. The build gives each sliver under 1 square kilometre to the county beside it, and names the rest as what they are, "Part of England in no county", so a stand-in area is never said by the region's bare name.

### The groups and their keys

1. Within, Shift+1.
2. Nearby, Shift+2.
3. Bordering, Shift+3.
4. Contains, Shift+4.
5. Overlapping, Shift+5.
6. Passed over, Shift+6.
7. Search, Shift+7.
8. Bookmarks, Shift+8.

Every list in the Information panel but Within can be sorted with Ctrl+S, and the other way round with Ctrl+Shift+S. In Contained by, Overlapping, Passed over and Bookmarks each subgroup has its own order: its heading says it, and Ctrl+S on the heading or an item under it changes it. The group's own heading says no order, and Ctrl+S there does nothing (P6-T105). A group's heading says its order after its count, such as "Nearby, 8 items, by distance", and Ctrl+S puts the focus on the heading, so you hear the new order. The orders are: by name, by distance, clockwise from ahead (or from north when no facing is set), and, for a subgroup of areas, "largest first" and "smallest first", or of lines, "longest first" and "shortest first". Within is always smallest first. Every other group starts by distance, nearest first. The order you choose is kept until you close TobyMap or reset all settings (P6-T103).

A list of more than 25 is sorted whole, and then its first 25 are shown. Clockwise order picks them by the direction to each one's centre, as Run report does. A very long list, such as Asia's second-level divisions by name, can take a second or two on the desktop, and longer in a browser. So a subgroup of more than 25 items closes when you move or change its order, and is listed again only when you open it; the one the focus is in stays open (P6-T104). With every subgroup of Asia open and sorted by name, a move took 1.4 seconds on the PO's laptop; with the long ones closed it takes 0.15.

### 1. Within

* What is in it: every area your position is in, as "where am I" says them, in the same order.
* Which layers: every area layer that is switched on and inside its scale range, political and physical alike: parishes, counties, regions, countries, national parks, mountain ranges, islands, seas, lakes, parks, land use and continents. A layer outside its scale range is left out, as it is from "where am I": with Counties shown to 100 kilometres, at a 250 kilometre scale Within starts at England.
* Not a strict hierarchy: it lists everything that holds your position, so two items can overlap without one being inside the other. On Exmoor it lists Exmoor National Park and Somerset, though the national park reaches into Devon. You confirmed this is how it should stay.
* Order: always smallest first, whatever the layer. Space says the areas by the map view's spoken order of layers, and within a layer the smallest first. The political view starts with lakes, parks and land use, then seas, then parishes up to countries, then islands and mountain ranges, with continents last. The physical view puts islands and mountain ranges before the political layers.
* When the current feature is a line or a place, it is listed first, such as "River Itchen, here" or "Winchester, 300 metres north", measured to its nearest point.
* The same land under the same name is listed once, such as Sark the island and Sark the region.
* Distance and direction: to the area's centre, said as "centre 31 kilometres north-east". The centre is the point the build stores for the area: the middle of its largest part (see "How the centre of an area is found").
* Not limited by the view.
* Speed: it is made again at every step, and is always short, so it never slows TobyMap down.

### 2. Nearby

* What is in it: the nearest visible features, of any kind, all in one list with no subgroups by layer. Left out: the areas you are in, a line you are on, and a place you are at.
* Visible: the feature's layer is switched on and inside its scale range, and an area passes the size rule. The size rule: when the pack is built, each area is given a width, the larger of its bounding box's width and height. Each area layer has a minimum size, a share of the scale, 2 percent unless the layer sets its own (land use, parks, and schools and colleges have 1 percent). An area narrower than that share is left out. So at a 250 kilometre scale an area must be at least 5 kilometres across, and at 25 kilometres at least 500 metres. It applies to Nearby, look around, Contains, Passed over and the drawing, never to Within or to what is said. It is not shown in the Layers dialog. Points and lines have their own test instead, the shown from scale: see "How the build decides which places and lines a view shows".
* How many: the setting "Number of nearby items", in Settings, Movement, from 1 to 30. It starts at 8. Nearby is the few nearest things, not everything round you: listing everything is what Contains is for.
* Keeping the count full: features less than 1 metre from you, a line you are on or a place you are at, are dropped after the search. When that leaves fewer than the count, TobyMap asks for more. It happens only when you are exactly on a line or a place, such as after a jump to a town.
* Where it looks: the map window, what the map shows. It never lists a feature wholly outside the window. A feature counts when any part of it is in the window, so a long river whose nearest point is just beyond an edge is listed if it bends into a corner. The window has the map's own shape: in a wide window Nearby reaches farther east and west than north and south, and with heading-up the window turns with you. The scale distance is the distance from the centre to the nearer edges of a window 600 pixels high; a larger window shows, and lists, more. 
* How the window is tested, cheapest first, so it stays quick: the search reaches the window's farthest corner. A feature whose nearest point is nearer than the window's nearest edge is in. Otherwise its nearest point is put on the map, as the drawing puts it, and is in if it is on the window. Otherwise its bounding box is checked against the window's reach in latitude and longitude, and only if that may meet the window is its shape read, from the map's own drawing where that is fine enough, and tested against the window's outline. On a walk at 25 kilometres with the world and England packs, only 9 shapes in 6 steps needed reading.
* Speed, on the desktop, the median time to make Within, Nearby and Passed over after a step, 30 nearby items, from Winchester, with the world and England packs. Window 800 by 600: 2.5 kilometres 74 milliseconds; 25 kilometres 235; 250 kilometres 60. Window 1600 by 900: 82; 178; 70. Features of layers not shown, such as streets at 25 kilometres, are left out before the search sorts them. tools/time_nearby.py measures it.
* Distance and direction: to each feature's nearest point. So a long river or a large sea is as near as its nearest bank or shore.
* Look around (L) plays Nearby's items, up to 12, clockwise from ahead, so it follows the window too.

### 3. Bordering

* Neighbours: the areas of the current feature's own layer that share a border with it. A county's neighbours are counties, a country's are countries. Each says the length of the shared border and its share of the whole border. Opened, it lists the ends of the shared border, sorted clockwise from north, or from ahead when you face a direction, each saying what is there: the coast and its sea, or the third area where three borders meet.
* Then the areas of its layer that nearly touch it, each with the distance across.
* Shores, for a lake or sea: the land round it, a subgroup for each layer, each with its length of shore.
* Coast, for land: a subgroup whose heading gives the whole coast's length, such as "Coast, 180 kilometres", listing the most detailed water it touches, such as the English Channel, each with its length of coast.
* Not limited by the view, but only from layers that are on.
* How many: the first 25 of each subgroup, then Run report, whose report holds everything.

### 4. Contained by

* What is in it: the visible features wholly inside the current feature, that are in the view. A feature only partly inside is in Overlapping, not here. So Down from Europe does not list Azerbaijan, Georgia, Kazakhstan or Turkey, which are only partly in Europe; the world tree (W) still lists them under Europe, and Browse by category still lists everything fully or partly inside, saying "partly in Europe".
* What is inside what is worked out by the build, from the real shapes, and stored in the pack. Nothing about being inside is decided by a bounding box.
* In the view: a feature is listed when some part of it is in the map window, tested as Nearby tests it. The bounding box is only a first filter. Far features are measured on the map's own drawing, to within 2 percent of their distance; near ones exactly. The areas the World list puts under the current feature are still listed whatever the window, and Run report holds the rest.
* Water holds only water features and islands. A sea or ocean contains bays, straits and islands; a lake contains its islands. Rivers, roads, railways and towns at the coast are never inside the water, even where the sea's outline, which is rough, overlaps them. So Down from the English Channel does not list rivers, roads, railways, or the towns of Porthleven and Looe. A lake also holds the bays on it.
* Layers outside their zoom range still count, so Contains England at a wide zoom still lists its counties. The size rule still applies.
* Name: the group is called "Contained by" everywhere, in its heading ("Contained by Somerset"), in menus and on Shift+4, so it is not heard as what holds Somerset.
* Subgroups: one for each layer with something in it, such as "Rivers 3", in the layer order. Bays and straits are one subgroup, "Seas, bays and straits", holding both those drawn as areas and those that are only places.
* Distance and direction: to each feature's nearest point. An area you are in says "you are inside" in place of a distance. A line you are on says "here". So the M3 from Winchester is about 2 kilometres east.
* Hierarchy mode's Down, and Browse by category, list the same features.

### 5. Overlapping

One group on Shift+5, whose heading follows the current feature.

* For an area, the heading is "Overlapping Somerset", with three subgroups:
  * Areas of other layers that cover part of it, under a heading for each layer, each with how much each covers of the other. The land round a lake or sea is in Bordering's Shores, not here.
  * Lines crossing its border, such as rivers, roads and railways, each with how many times it crosses the border and the nearest crossing. Opened, it lists each crossing point.
  * Lines that run along its border, such as the Rhine for Switzerland.
* For a line, the heading is "Crossings of River Itchen", with two subgroups:
  * Passes through: the areas it passes through, in the order it meets them from its start, each with its share of the line, such as "Passes through 2". An area that holds all of the line is not listed: you reach it with Up in hierarchy mode.
  * Crossed by: each point where another line crosses it, nearest first, with its kind where OpenStreetMap gives it, such as "on a bridge over it", "in a tunnel under it", "over its culvert", a ford or a level crossing. The build finds them: in the Hampshire pack about 220,000 points where lines meet, nearly all junctions of streets and paths, and the kind given for 9 of every 10 roads crossing water. Both crossings and joinings are stored, so at a junction in network mode the road joining is there: "Musgrove Road, junction, here", "River Kennet, flows into it, 2 kilometres east", "River Thames, which it flows into", or "meets it" where one line ends on the other with no kind given. A crossing or joining within 3 metres of you is "here". Only those in the map window, of lines shown at the scale, are listed; the Run report holds every line crossing it. A pack built without them lists none.
* For a place: nothing. A place is either inside an area or not.
* What the panel lists: only items whose layer is on and inside its scale range, that pass the size rule, and that have some part in the map window, tested as Nearby tests it. A line crossing an area's border is listed when one of its crossing points is in the window; its count, such as "crosses twice", and its crossings when opened, are those in the window. So scaled out, you hear only the major roads and rivers; scaled in, streets and streams too.
* A subgroup with nothing in the window is left out. Then a last line, Run report, holds everything the group would hold. With nothing in the window at all, that line is all there is, and the group says "Nothing overlapping Somerset is in the map window."
* First 25, then Run report. Each subgroup's Run report holds all of that subgroup, with no window or scale limit, and comes whenever there is more than the panel lists, even fewer than 25.
* Street-scale lines, such as streets, paths and streams, are not listed for an area: the build gives an area no list of them.
* Speed: a closed group costs nothing. An open one is made again after each move, once the keys stop. Measured with the world and England packs, on a walk with the group open and made again after each step, about England, Europe, Somerset and the M5 at 2.5, 25 and 250 kilometres, the middle time of each walk:
  * Desktop: 6 to 31 milliseconds.
  * Chromium: 10 to 76 milliseconds.
  * Firefox: 15 to 86 milliseconds.
  * Items listed: 0 to 54. tools/time_overlapping.py and time_overlapping_web.py measure it.

### 6. Passed over

* What is in it: what your last move went over or near without stopping on it.
  * Lines it crossed, such as streets, rivers and borders: "crossed River Test".
  * Areas it went into and out of, with neither the start nor the end of the move inside them: "passed over".
  * Places it came within the passed nearby distance of: "Passed nearby to Winchester".
* The passed nearby distance: a share of the step, 10 percent at first, or a fixed distance, in Settings, Movement.
* A held key: the list covers the whole run of the key. The steps are joined into one path, searched once when you let go.
* Which layers: those switched on and inside their scale range, and areas that pass the size rule. So scaled out you hear roads, rivers and towns; scaled in, streets and paths too.
* Not limited by the map window: it is about your move, not the map, and a long hold goes far beyond the window.
* Order: nearest first. Ctrl+S gives name and bearing, as for other groups.
* Subgroups: one for each layer, in the layer order, such as "Rivers 3", each with its first 25 nearest, then Run report, whose report holds every item of that layer the move passed. The group's heading counts them all: "Passed over, 242 items".
* When it is made: after the move, in the background, so it can arrive a moment after the place is said.
* A key pressed while the search runs is answered at once. On the desktop the search runs on a thread of its own, and a new move stops it. On the web it is done in parts of about 20 milliseconds, and between parts the worker answers any key waiting; a move drops the old search and starts the new one.
* When it waits: if the group is closed and its earcon, Something added, is switched off, nothing needs the list, so the search is not done. The last move's path is kept, a held key's whole run as one, and searched when you open the group or go to it with Shift+6. That takes up to a second after a long hold. While it waits, the heading has no count, as a closed group's has not. If the group is open, or its earcon is on, the search runs after each move, as the earcon and the heading's count need it.
* Speed, measured with the world and England packs, on the desktop: a single step, a few items, under 0.1 seconds once the area's map data is read; 20 held steps, 17 to 111 items in 0.1 to 0.3 seconds at any scale; a 30 km hold at 2.5 km from Winchester towards Salisbury, 257 items in 0.8 seconds, 110 of them land use. West from Winchester, the 30 km hold gives 242 items in 0.15 to 0.55 seconds on the desktop. In the browsers a key pressed while that search runs is answered in about 0.05 seconds; the list itself comes 1 to 1.5 seconds after you let go, as its search takes turns with the drawing of the map.

### 7. Search

* What is in it: the results of the last search (Ctrl+F), Browse by category (Ctrl+Shift+F) or the query builder (Q). It stays until the next one replaces it.
* Not limited by the map window: you asked for these results, often for somewhere far away.
* How many: the first 25, then Run report as the 26th line, whichever way the group was filled. The report holds every result Browse by category or the query builder finds, and a search's best 500 matches.
* Which 25: the first in the group's order, so Ctrl+S changes which are shown. Best match first, they are the best matches. Nearest first, the order it starts in, the 25 whose centres are nearest are picked, then only those 25 are measured to their real shape.
* The search dialog's own list shows 25 results.
* Speed: a closed group costs nothing. An open one is made again after each move. Results within 100 kilometres are measured to the nearest point of their real shape, the rest to their own point. Only the 25 shown are read and measured, however many were found: on the world pack, the Search group with the 1,199 towns of England takes 0.03 seconds to make. Typing a search takes 0.01 to 0.13 seconds for each change, as only the first results are put into words; the rest of the 500 are kept as the search index gives them.
* The query builder's "Of" list gets a choice "Search for a feature", which opens search and comes back with the feature you choose.

### 8. Bookmarks

* What is in it: a heading for each bookmark list that is switched on and inside its zoom range, with its bookmarks under it, each with its distance and direction from where you are.
* Not limited by the map window: a list is something you chose, and a short list, such as a walking route, should show every stop wherever you are.
* How many: under each list, the first 25 in the list's sort order, then Run report, whose report holds the whole list. Ctrl+S changes which 25 are shown: the first 25 of the list, the 25 nearest, the first 25 clockwise from ahead, or the first 25 by name. The heading counts the whole list, "Walks, 50,000 items".
* Order: a list marked as a route starts in its own order, each bookmark numbered, "3 of 12, Kings Worthy"; any other list starts nearest first. Ctrl+S sorts by name, distance or bearing, and for a route also by route order. A list is marked as a route with the check box "Route: the order of its bookmarks matters" in the bookmark manager. The numbers stay with the bookmarks when you sort, so "3 of 12" is always the third stop. Each list has its own order.
* Files: both are public standards. GeoJSON opens in GIS programs such as QGIS, and TobyMap adds a section of its own for the lists' settings, which other programs leave alone. GPX opens in walking and GPS apps. Neither has a sequence number, but both keep the order of the bookmarks. A route list is saved as a GPX route, which walking apps read as a sequence, and a GPX route opens as a route list.
* Large collections: opening a file of more than 1,000 bookmarks says how many and suggests giving the list a scale range, with Scale range in the bookmark manager. There is no hard limit. On the map, bookmarks join the drawing limit: at most 2,000 are drawn, those nearest the centre of the map, and the status line says the drawing was trimmed. A name that would overlap another bookmark's name is left out, so the names nearest the centre are kept; the selected bookmark always keeps its name.
* Speed: each bookmark is a single point, so its distance and direction are one quick sum, with no map data read. The 25 shown are picked with one sum over the whole list at once, and only they are put into words, so an open group is quick whatever the size of the list: with 50,000 bookmarks, under a tenth of a second at each step on the desktop.

### Hierarchy mode and the panel

Hierarchy mode moves you between features, using the panel's groups:

* Up goes to the smallest area that holds all of the current feature, from layers that are on. When two or more such areas hold none of each other, such as a county and a mountain range, a list asks which.
* Down lists what Contains lists, by kind, each kind with its count, and then the features of the kind you choose. The kinds come in the layer order, the order of the Layers dialog: continents, countries, oceans and seas, seas, bays and straits, mountain ranges, deserts and other regions, peaks, regions, islands, counties, rivers, roads, railways, towns, enclaves and exclaves, lakes.
* Left and Right go round the current feature's neighbours, as Bordering lists them, clockwise from ahead: first those that share a border, then those that nearly touch. Right after Right goes on round the feature you started from, so you can hear all its neighbours in turn.
* Enter on the map, in hierarchy mode, makes the feature you are on the one Left and Right go round. So from Bournemouth, Right moves you to Hampshire, and Enter then lets Left and Right go round Hampshire's neighbours.
* Enter in a list goes there, and Alt+Comma goes back.

Worked examples of what you will notice, checked on the Western Europe trial pack:

* Obwalden is a canton, in the Regions layer, not a county. Its municipalities are in the Counties layer: at 1,000 kilometres zoom, only Kerns is big enough to show, of 7. The Alps hold Obwalden, so the Alps are found with Up, not Down.
* Bournemouth's neighbours are Hampshire, Dorset, and a stand-in area "England" with 100 metres of border.

## At, On and Near: what Space and a step say first

When you press Space, go to a place with Ctrl+G, or step, TobyMap may begin with what you are at, on or near, before the areas: "At St Marys Church.", "On the M3.", "Near Fletching." This section says how it is chosen (P6-T21, DP315). It replaced, in December 2026, the earlier rule that named only a city or town within a reach set by its population. It is not the Nearby group in the Information panel, which lists everything in the map window. The code is `at_on_near` in `describe/describer.py`, and `_at_on_near` in `session.py`.

### Words used in this section

* Visible: in a layer that is on, inside its scale range, and drawn at the current scale. Only what you could see on the map counts.
* Near distance: a fifth of the scale. The scale is drawn about half the map's width from its middle, so this is about a tenth of the visible map's width: 200 metres at 1 kilometre, 500 metres at 2.5, 5 kilometres at 25, 50 at 250.
* Shown from scale: the widest scale at which the build shows a point or line, from its importance. See "How the build decides which places and lines a view shows".

### The short version

1. At: a visible point you are within a metre of, as after Enter on it.
2. On: otherwise, a visible road, railway, river or stream within 3 metres of you, or within a tenth of your step, whichever is more. With a 1 kilometre step that is 100 metres, so a step can land on a road.
3. Near: otherwise, the most significant visible point or line within the near distance.
4. Then the areas, as before.

Where there is more than one at, on or near, the most significant is chosen.

### Which is most significant

1. The one drawn from the widest scale. Each feature's own shown from scale is used, but never wider than its layer's widest scale. The cap matters: shown from scales are worked out layer by layer, to give about 25 of a layer in a view, so in Louisville, which has few railway lines, even a minor railway is shown from 1,000 kilometres. Without the cap it came before every town and motorway.
2. A feature with no shown from scale of its own counts as shown from its layer's widest scale.
3. Among roads drawn from the same scale, the higher class: a motorway before a trunk road, a main road before a lane. The class only orders roads among themselves.
4. Then the larger population, so a town comes before a road drawn from the same scale.
5. Then the nearer.

So at 25 kilometres a town, a motorway, a main railway or a river, whose layers are drawn out to 250 kilometres, comes before a village, drawn to 25; at 1 kilometre a village comes before a church or a street.

### When nothing is said, or something else is

* A feature named only by its kind, such as "Tertiary road" or "Unnamed stream", is never said.
* A feature with the name of an area said is left out: in Southampton you hear "Southampton, England, ..." and not "Near Southampton. Southampton, ...".
* The current feature, when Space already starts with it as "here", and a current bookmark, are not said again.
* Lines of latitude and longitude and bookmarks are never said.
* In network mode nothing is said, as what network mode says already names the roads you are on and the points beside them. P says the road there.

### Steps

Nothing is kept from the step before: after each step the most significant feature at that moment is chosen afresh, so what you hear is never out of date. A step says it only when it changes, as it says an area only when it changes. A feature that stays the most significant is not said again. From "Near the M3" to "On the M3" is a change, and is said. Stepping off a feature to near the same one, from "On the River Itchen" to "Near the River Itchen", tells you nothing new, so it is not said, just as stepping off it to nothing is not.

### What it sounded like, December 2026

* Hampshire, England pack. In open land north-east of Winchester at 25 kilometres: "Near the M3." At Winchester at 25 kilometres: "On the River Itchen." At 250 kilometres in the same open land: "Near Southampton."
* Louisville. Downtown at 1 kilometre: "Near the US 31W." At 25 kilometres: "Near the I 64." South-west of the city at 250 kilometres: "Near Louisville."
* Rivers, railways and motorways are drawn from the same widest scale, so between them the nearer wins. The batch 2 checklist listens for how often that changes.

### Speed

Space and every step now look for lines as well as places. In the England pack this took about 25 milliseconds at 1 kilometre and 45 at 25 kilometres. To make room for it, the store now finds the features in a band of latitude without reading every feature's box: England has 6.3 million. The boxes are kept in order of latitude band, so a band is one slice. This made the Nearby group quicker too.
## How land use with no name is named

### The short version

Most fields and woods in OpenStreetMap have no name. TobyMap names each one by what the land is used for, so you hear "Farmland" or "Woodland" rather than nothing. In a pack, every land use feature has a name.

### How it works

1. The land use stage reads each area of land use, park or school ground from the planet file, with its tag, such as landuse=farmland or natural=wood (mapdata/config/land_classes.yaml lists them).
2. An area with no name is given the words for its type, with a capital first letter: "Farmland", "Woodland", "Residential area", "Retail area".
3. Unnamed areas of the same type that touch, inside one parish, are joined into one area. A patchwork of twenty fields becomes one "Farmland". This is what keeps the land use layer small enough. Named areas are never joined; they keep their own names.

### What "leaving out unnamed land use" would mean

Leaving these areas out would make a large pack smaller, but the map would then say nothing about what the land is used for there. The use is useful to hear, so these areas stay, named by their use.


## How the centre of an area is found

### The short version

The centre of an area is the middle of its largest part, kept inside the area. The build works it out and stores it in the pack. Everything that goes to or measures to an area's centre uses that one stored point: Within's distance and direction, Enter, Space, search, the Run report and hierarchy mode. So when you press Enter on an area and then ask Within for the centre's distance, you hear that you are there.

### How the centre is found

1. The build takes the area's parts. An area of one part has one; the United Kingdom has many, one for each island.
2. It picks the largest part, measured on the ground. So the centre of the United Kingdom is in Great Britain, not in the sea between its islands.
3. It takes the centroid of that part. The centroid is the middle of the part, the point where a cut-out of the shape would balance.
4. The centroid is found on an equal-area map, a flat map in which every area keeps its true size. The build uses this flat map only for this sum. On a map of latitude and longitude, a degree near the pole holds less ground than a degree near the equator, so a large northern area's middle would be pulled north. For an area from 50 to 70 degrees north, the centre is at 58.5 degrees north, not 60. The globe you see and hear is not changed by this: the distortion belongs to the equal-area map used to find the centre.
5. If the centroid falls outside the part, as it can for a crescent-shaped bay or a band of territorial waters round a coast, the build goes from the centroid to the nearest edge of the part, and on across the part, and takes the middle of that stretch. So Enter never puts you outside the area.
6. The point is stored in the pack as the area's point. A line stores a point on the line, and a place its own point.

### Worked example: the territorial waters of France

France has two stretches of territorial waters, not one. One lies along the Channel and the Atlantic coast, from the Belgian border to the Spanish border. The other lies along the Mediterranean coast, and is a separate part of the same area. The two are far apart, with land and the coast of Spain between them.

The centre is taken from the larger of the two, the Channel and Atlantic stretch. The middle of the rectangle drawn round both stretches would be far inland, in the middle of France, nowhere near the water. The centroid of the Channel and Atlantic stretch is a crescent along a coast, so it falls on land or outside the water, and step 5 moves it to the middle of the band of water. So the centre of France's territorial waters is in the sea off the Atlantic coast, and not in the Mediterranean stretch.

### Worked example: Gibraltar

Gibraltar is a small area of one part. Its centre is the middle of that part, on its land. Enter takes you to that point, and Within, asked for the centre of Gibraltar from there, says you are at it.

### What you will notice

1. Within's distance to an area is to the same spot Enter takes you to.
2. Search and hierarchy mode go to the same centre, so jumping to a country lands near the middle of its largest part.
3. The Run report measures to the same centre. To stay quick with tens of thousands of items it reads no feature's full details, only the pack's feature table, where the build writes each feature's centre beside its rectangle. A pack built without centres in its table measures to the middle of each rectangle instead.

### Limits worth knowing

1. An island cut in two by the 180 degree line, such as Wrangel Island, is stored as two parts, so its centre is the middle of the larger half.
2. The equal-area map is less true to shape far north or south of the area's middle. For a very tall area, such as Chile, the point chosen when the centroid falls outside may be a little off the nearest edge. It is still inside the area.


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

So if you were told "east" for the far places, setting off due east would curve you away from the shortest way. A guessing game that says a far-off place is "east" of you shows the same effect: the shortest way starts well north of east.

### What TobyMap says

TobyMap says the direction you would set off in on the shortest way, the direction at the start. 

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
3. The scene builder is kept between drawings.

### Why the first drawing of an area is slower

1. The first drawing in a new place must read its pack tiles from the pack and decode their shapes. Decoding is the slow part. Decoding the shapes one at a time would take 3,600 separate steps for one drawing.
2. So all the shapes of a pack tile are decoded together in one pass, and kept in the cache. On the world pack the slowest drawing of a walk takes 116 ms on the desktop and 238 ms in the browsers, 3 to 5 times quicker than decoding one at a time.
3. After the first drawing the pack tiles are in the cache. Choosing the shapes then usually takes 0 to 9 ms on the desktop and 1 to 16 ms in the browsers.
4. The next step usually stays in the same pack tiles, so it is quick. A step into new pack tiles, or a jump a long way off, is like the first drawing again, because those pack tiles have not been read.
5. Reading the pack tiles round a point in advance does not help the first drawing, because you arrive at a new place before anything can be read.

### Worked example

Take a walk with nothing in memory.

1. The first drawing needs the pack tiles round you. It reads and decodes them. On the world pack this was about 116 ms on the desktop at its slowest.
2. You hold Down. Drawings are asked for at the held draw rate, without names. Most of them use pack tiles already cached.
3. You cross into the next pack tile. One drawing is slower, as its pack tiles must be read.
4. You let go. The core describes where you ended and draws once more, with names.
5. You jump to a city on the other side of the world. That is one drawing, in new pack tiles, so it is as slow as a first drawing. Jumping back soon after is quick if the cache still has the old pack tiles.

### What you will notice

* A jump to a far place can take a moment to show its map. A step in a place you have just been is quick.
* While you hold a key the names are missing, and they come back when you let go.
* If a drawing is very large or slow, the status line says some features were left out, or the application says "Still drawing the map".
* The times above were measured on one laptop. Others differ.

## Layers of government named by level

* The four layers of government are named by their level: First-level divisions, Second-level divisions, Third-level divisions and Fourth-level divisions. Each country has its own word for them, such as region, county, district and parish.
* The names appear in the Layers list, in the layer settings, in group headings such as "Second-level divisions 2", and in the details words.
* A single area is still said in its own country's word: "Somerset, county of England".

## How an island that is also a political area is said

### The short version

The Isle of Wight is an island and a county on the same land. The pack keeps two features for it, one in the Islands layer and one in the Counties layer, and the build stores that they are the same land. TobyMap treats the two as one place.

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

* Each place and each line in a pack has a shown from scale: the widest scale at which it is drawn and listed. Closer in than that it is shown; farther out it is not. The build works it out.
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
* A pack built without shown from scales shows every feature in it.

### Worked examples

From the England pack's data, worked out by the stage (43 seconds for all of England), with a view of twice the scale across:

* Scale 25 kilometres over Somerset: 29 of the 686 villages, suburbs and hamlets in the view, such as South Petherton, Bishops Lydeard, Street, Cannington and Creech St Michael. Main roads: 22 of 51.
* Scale 5 kilometres over Taunton: 22 of the 62, such as Creech St Michael, Bishop's Hull, Norton Fitzwarren, Trull, Staplegrove, Monkton Heathfield and Henlade. Main roads: all 11. Stops: 25 of 806, Taunton station and the busier bus stops.
* Scale 25 kilometres over London: 21 of 1,034 places; stops 30 of 92,868, all railway stations.
* Scale 5 kilometres over London: 25 of 136, such as Kensington, Islington, Marylebone, Whitechapel, Brixton and Clerkenwell.

### Changing it

* The number in a view is per_view, at the top of mapdata/config/layers/base.yaml: 25. A layer may give its own.
* The order of importance is in mapdata/config/importance.yaml. Changing either runs only the shown-from stage and the writing stage again, a few minutes, never the reading of the planet file.

## How network mode works

### The short version

Network mode lets you travel along a road, river, railway, coast or border from junction to junction, instead of stepping a set distance across the map. You press N while you are on a line. Up goes along the link you have chosen and stops at the next junction. Left and Right choose between the links there. 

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

## How rivers work in network mode

### The short version

A river in network mode is a line with a direction: the water flows from its source to its mouth. Everything said about a river tells you which way you face along that flow, "downstream" or "upstream". Up keeps you going the way you were going along the water.

### Which way the water flows

In OpenStreetMap, a mapper draws a river or stream in the direction it flows, from upstream to downstream. The build keeps that direction for each link of the waterways network. So TobyMap knows, for each link, which end is upstream, without working it out from the height of the land.

### What you hear

* Entering part way along: "Network mode. River Test, downstream, 330 metres ahead to where the River Test divides."
* Turning round part way along: "River Test, upstream, 330 metres along, 910 metres to where stream joins."
* Right and Left at a junction: each river link says its way, "River Kennet, downstream, ahead, 4 kilometres, to where Foudry Brook joins." The way you came does too: "Back, River Test, upstream, the way you came, 330 metres, to Upper Carrier."
* Where rivers join, a confluence: "Confluence of River Test and stream." The main river is named first.
* Where a river divides: "Where the River Test divides. River Test slightly to the left, downstream. Upper Carrier on the right, downstream."
* At the sea: "Mouth of the River Test, English Channel. River Test ends here."

### Joining and dividing

Rivers usually join: two flow in and one flows out. The build marks those places as confluences, and records which river is the main one that goes on.

Rivers can also divide. You asked about this at 50.96858,-1.49771, near Romsey, where you were told the Upper Carrier was downstream as well as the River Test. That is right. In OpenStreetMap the Upper Carrier starts there, on the River Test, and flows away from it: it is a side channel of the old water meadows, which takes some of the Test's water and gives it back further down. So the River Test splits into two channels there, and both flow on downstream.

The build expected rivers only to join, so a divide was said as a plain "Junction of River Test and Upper Carrier". Now the core tells a divide from the links' own directions of flow, one flowing in and two or more flowing away, so no new build was needed. Low-lying rivers such as the Test and the Itchen divide and join many times among their side channels.

### Side channels with the same name

Among side channels, two links leaving a junction can both have the river's name. Up chooses the one that goes on the way you were going along the water, downstream or upstream, even if the other is nearer straight ahead. Before this, below Twyford, Up took a side channel of the River Itchen back upstream and went on to its source at Tichborne.

### Following a river to the sea

tools/follow_river.py follows a river downstream through the core's own commands and lists what is said at each stop. It checks the Thames, from near its source to its mouth on the North Sea, in 484 moves, and the River Itchen from Twyford to its mouth at Southampton in 69 moves.

## How driving works

### The short version

Driving moves you along the map without a key press for each step. Press Ctrl+Up and TobyMap makes one move, then another, at a steady speed, until you press a movement key. It is for covering a long way, such as a road across a county, while you listen to the places go by.

### What you hear

* Ctrl+Up: "Driving ahead, 2 steps a second." In north-fixed it names the way: "Driving west, 2 steps a second."
* Each move: a click, and the place whenever it changes, as after a step. If moves come too fast to say every change, you hear only the latest.
* A ding for each point of interest you pass, such as a bus stop. It goes into Passed over.
* The point's name, in the spatial voice, from where it is, such as "Post office" from your left. This is the setting "Say points of interest while driving" in the Movement tab, on at first. If several are found at once, only the nearest is named, so the words never fall behind.
* The driving hum: a low, quiet hum from straight ahead, like an electric car, for as long as the drive lasts. The faster you drive, the higher it is, so you can hear the speed without asking. It changes at once with the speed keys. Each move's click still plays over it.
* Any movement key: "Stopped." and the place. If the place has not changed since it was last said, you hear only "Stopped." The hum falls in pitch and fades away over half a second, like an electric car slowing.
* Ctrl+Up while you are already driving does nothing, so pressing it again cannot stop the drive and start it again.

### The speed

* Ctrl+Page Up and Ctrl+Page Down make it faster and slower, driving or not, and say the new speed, such as "3 steps a second." In the web version the keys are Alt+Page Up and Alt+Page Down, because browsers keep Ctrl+Page Up and Ctrl+Page Down for moving between tabs.
* The speeds are 0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 15 and 20 steps a second. At either end you hear "Fastest speed" or "Slowest speed".
* The speed is in steps, so it follows the step size: a longer step drives further each second.
* A new speed starts at the next click. The next click comes when it was due, and the clicks after it come at the new speed, so the rhythm stays even however quickly you press the keys.
* Settings has the same speed in the Movement tab, "Driving speed, in steps a second".

### The driving hum

* It plays an octave below its sound file at 2 steps a second, and at half the file's loudness, as you asked after the Phase 5 checklist. So the volume in the Earcons tab at its loudest is the loudest the hum gets. Each step of speed up the list makes it one to four semitones higher: at 20 steps a second it is an octave up from there, and at half a step a second about a fifth lower.
* Settings, Earcons tab, has "Driving hum" in the list, with its own check box to play it, its own volume and your own sound file. Ctrl+M silences it with every other sound.
* The hum now is a placeholder, the soft whine. You liked the deep drone best of the first three samples, but not the interval between its tones. So tools/make_hum_samples.py now makes three from the deep drone into the sounds\samples folder, each with different intervals: hum-low-1-single-tone.wav, one tone and no interval; hum-low-2-octave.wav, the tone and the octave above it; and hum-low-3-fifth.wav, the tone and the fifth above it. Each keeps the deep drone's slow wobble and soft road noise. As the hum plays an octave below its file, each file is made an octave up, so you hear its lowest tone at 75 Hz, where the deep drone's was. A tone that low is faint on laptop speakers; headphones carry it. To try one, choose it as the Driving hum's own sound file in the Earcons tab. A file of your own is looped too, so it should be a sound that runs smoothly from its end into its start.

### The crackle

In the Phase 5 checklist you heard a crackle, like a loose wire, shortly after each move's click. It was found by playing a drive into a virtual sound cable on your laptop and recording what came out, with nothing sent to your speakers. There were two causes:

* The sound card ran dry for a moment several times in 15 seconds. TobyMap hands the card its sound about every 6 milliseconds, and the card held only 24 milliseconds of it. While a move was made and the map drawn, the part of TobyMap that hands over the sound sometimes waited longer than that, and the card played a moment of silence. Now the card holds about 36 milliseconds, still well within the 50 milliseconds an earcon must start in, and six recorded drives had no gap.
* When the click and two or three crossing sounds came together over the hum and the beacon, the sound went past full loudness and was cut off flat, which crackles too. Now everything is turned down smoothly for that moment instead, on the desktop and in the browsers.

### In network mode

Driving follows the chosen link, through bends and places where only the name changes, and stops at the next junction where you must choose. It then says the junction as Up does on arrival.

### Where to find the keys

F1 on the map lists the driving keys, built from the command registry, and docs/design/keymap.csv has them for every system. The Navigation menu has Start driving, Drive faster and Drive slower.

## Stopping at points of interest in network mode

Written for DP292 (P5-T13t), which you said you did not understand.

### What there was before

In network mode, Up takes you along a road to the next junction. With "Stop at points of interest" on, Up also stops on the way at certain things that lie on the road itself: bus stops, pedestrian crossings, level crossings, stations, bridges, tunnels and culverts. That list is fixed. It is made when the pack is built, so nothing else can be added to it without building the pack again.

### What is new

A post box, a bench or a bin is not on the road: it stands on the pavement beside it. Up never stopped at those. Now it can, if you ask it to.

In Settings, Network tab, under "Stop at points of interest", there are now two groups of check boxes:

* "Stop on the road at": the fixed list, as before. Bus stops, pedestrian crossings, level crossings, stations, bridges, tunnels and culverts.
* "Stop beside the road at": new. One check box for each layer of places in the packs you have open, such as "Post boxes, benches and bins", "Shops, cafes and pubs", or "Services and amenities". All are off at first.

Check "Post boxes, benches and bins", press OK, and travel along a road. Up now also stops at each post box, bench or bin within 15 metres of the road, and says how far you moved, what it is and which side it is on: "Moved 10 metres to post box, on the right." Space there says it again, and it is the current feature, so Ctrl+Enter bookmarks it.

### Why it is a list of layers

A pack's points of interest are kept in layers of places, such as "Post boxes, benches and bins". The list is made from the layers of the packs you have open when Settings opens. So if a data manager makes a pack with a new layer of places, such as bike parks, it appears in the list by itself, with no change to TobyMap and no new build of the pack.

### Things to know

* While "Stop at points of interest" is off, every check box in both groups is said "unavailable" and does nothing, but Tab still reaches it.
* A place right by a junction is left out, as Up stops at the junction anyway.
* "Stops and crossings" is a layer too, so it appears in the new list. Checking it adds the crossings and stops that are mapped beside the road rather than on it, so you may hear a crossing twice close together. A bus stop is never said twice.
* Many places means many stops: with "Shops, cafes and pubs" checked, a high street stops you at every shop.

## How bridges are drawn on the map

Written for P6-T85, from your question of 30 December 2026.

### What a sighted person sees

The road on the bridge carries on unbroken. Whatever goes under it, such as a river, a railway or another road, stops at one edge of the bridge and starts again at the other. An edge runs along each side of the bridge, and a short tick turns outwards at each of its four corners.

### How it is done

1. Every road, railway and river is drawn, as before.
2. Then each bridge is drawn on top, one at a time: a plain band that hides what is under it, the two edges with their ticks, and the road again along the middle.

This works even where a road curls round and crosses over itself.

### Things to know

* Bridges are drawn at scales of 2.5 kilometres and closer. A bridge under 5 pixels long, about 40 metres at a scale of 2.5 kilometres, is left out.
* A bridge is drawn only where its road, railway or canal is drawn. Some slip roads are not drawn on the map, so their bridges are not either.
* Where one bridge crosses another, as at Spaghetti Junction, the map may put the wrong one on top. The pack says what is on a bridge, but not which of two bridges is higher. The next pack format, 7, is to store that.

### Tunnels and culverts

Written for P6-T86.

* A tunnel is a dashed line, with a small bracket at each tunnel mouth. What goes over it is drawn unbroken.
* A culvert of 50 metres or less is a gap in the stream. A longer one is dashed, with brackets, as a tunnel is.

A bridge is drawn on top of what is there. A tunnel is the other way round: its stretch is first taken out of the line, then dashes are put in its place.

Things to know:

* They are drawn at the same scales as bridges, 2.5 kilometres and closer. One under 5 pixels long is left as an ordinary line. At a scale of 2.5 kilometres that is about 40 metres, so most culverts show only when you zoom in further.
* Underground lines are cut at every junction in the pack. The map joins them again, so a bracket is only where the line goes underground or comes out.
* A tunnel is dashed only where its line is drawn. Most subways for people on foot are not drawn on the map, so they are not dashed either.

## The centre of an area

### The short version

Every area has one point that TobyMap treats as its centre. Enter on the area takes you there, Within measures to it, and P measures from it. The build works it out once for each area, by the centre rule (DP313, with DP330). The centre is always inside the area.

### Words used in this section

* Centroid, or geometric centre: the balance point of a shape. If you cut the shape out of card, it would balance on a pin at its centroid.
* Largest part: an area with islands or other separate pieces of land has several parts. Only the largest counts for the centre, so the United Kingdom's centre is in Great Britain, not somewhere in the sea between its islands.
* Named centre: a point a mapper has placed by hand in OpenStreetMap, to say where the area's name should be shown on a map. Its role in OpenStreetMap is "label".
* Admin centre: the point OpenStreetMap gives as the area's seat of government, such as Winchester for Hampshire. Its role is "admin_centre".
* Nearest point inside: the point inside an area that is nearest to its centroid, moved a little in from the edge.

### The centre rule (DP313 and DP330)

1. Take the centroid of the area's largest part. If it is inside the area, that is the centre. This is so for nearly every area.
2. If the centroid falls outside the area, use the named centre, if the area has one and it is inside the area.
3. Failing that, use the admin centre, if the area has one and it is inside the area.
4. Failing that, use the nearest point inside. It is moved in from the edge by 25 metres, or by less for a small area, so it is never on the edge itself.

Steps 2 and 3 come from DP313. Step 4 comes from your answer to DP330: "move to the nearest point inside. Inside, not on the perimeter."

### How a centroid can be outside its own area

A centroid is the balance point of the whole shape, so for a bent shape it can fall in the gap the shape bends round. Picture a letter C cut from card: it balances at a point in the open middle of the C, not on the card.

Crestwood, a small city in Oldham County, Kentucky, is like this. Its outline is one piece with no holes, but it is bent. Stretch a band round its outline, and the city fills only 59 percent of the space inside the band. Its centroid falls 58 metres outside it. Other shapes that do this:

* A ring, such as a strip of woodland round a field, or land use drawn round a park.
* A crescent-shaped bay.
* A long, curving lake or river channel drawn as a water area.
* A strip of territorial waters along a coast, whose centroid falls on the land.

### What the named centre is, and is not

Nothing works the named centre out from the outline. A mapper puts it where they think the name belongs, usually near the middle as people think of it. Jefferson County's named centre is about 1 kilometre from its centroid. The United States' is in Kansas, 1,280 kilometres west of Louisville.

Named and admin centres are found almost only on administrative areas, such as countries, counties and cities. Lakes, parks and land use areas very rarely have them. So for most areas whose centroid is outside them, step 4 gives the centre.

### What the Louisville pack showed

The Louisville trial pack, built on 19 December 2026, has about 8,400 areas. For 294 of them, about 1 in 30, the centroid falls outside the area:

* 195 land use areas, 55 lakes, 26 parks and public spaces, 10 schools and colleges, and 4 small cities with their "Area with no neighbourhood" parts.
* None of them has a named or admin centre inside it.
* Most are only just outside: for 263 the centroid is less than 50 metres from the edge, for 28 it is 50 to 200 metres, and for 3 more than 200 metres.
* So step 4 gives all 294 their centre. Each centre is then within 50 metres of its centroid for 225 of them, 50 to 200 metres for 60, and 200 metres to 1 kilometre for 9. These distances are a little more than how far the centroid is outside, as the centre is also moved 25 metres in from the edge. Where an area narrows near its centroid, the nearest place wide enough is further off: Hillview's centre is 896 metres from its centroid.
* After Enter on Crestwood, P says "At the centre of Crestwood. Nearest edge 25 metres south-west."

The build's quality report has a section, "Areas whose centroid is outside them", with these counts and a list of the areas.

### Where to hear it

* Details for an area says its named centre and admin centre, where it has them, with their names, distances and directions: "Named centre: Jefferson, 12 kilometres south-east."
* P says how far you are from the centre, and in which direction: "At the centre of Jefferson County. Nearest edge 11 kilometres north-west."

## P on a road

On a road, railway or river, P says the line and the next junction each way before where you are within the area: "On the M3. Junction 3, 1.2 kilometres east. Junction 2, 3 kilometres west. 4 kilometres south of the centre of Hampshire." (P6-T22, DP315). The code is `_position_on_road` in `session.py`.

### When P says the road

* In network mode, on a road, railway or river. On a border or the coast, P says only the area.
* Outside network mode, when the current feature is a line of the network and you are on it, as after choosing it in the Information panel and pressing Enter, which takes you to its nearest point.

### Which junctions

The next junction each way is the one network mode's Up would stop at: the next place with a choice, so a place where a road only bends, or a slip road only joins, is passed through. The distance is along the line, the way you would travel; the direction is straight to the junction from where you are, by your directions setting, as Nearby's. The nearer is said first. At a junction, it is said first, with "here", and the next junction along the same road each way after it. A road that ends says "Dead end".

Junctions are named as network mode names them: "Junction 5, exit to Eastleigh and Southampton Airport", "Junction of Spring Road and Catherines Close", "Roundabout, 4 exits".

## Shape mode and the main map: what is shared and what is not

Shape mode is the same TobyMap window with nearly everything exchanged, so it behaves as a separate program would (P6-T67, DP339).

### What you have in shape mode

* The map: the current area alone, yellow on black at first, filling the screen, over the taskbar. There are no names, bookmarks or other areas.
* The Information panel: four groups, Show, Listen, Measures and View. H hides it.
* Shape mode's own keys, with F1, Shift+F1, F2, Shift+Space and Ctrl+I. The same key can mean something else on the main map: P says the grid position here, and where you are there.

### What is gone while you are in it

* The title bar, the menu bar, the status line, the buttons under the map, and Details.
* Every other key. One that works on the main map says "Not in shape mode. Press Ctrl+I to leave it."

### What the two share

* Your place. It does not move while you are in shape mode, and leaving brings you back to it.
* The settings. The rows and columns of the raster scan and the speed of Roaming are set in the Listen group. Mute is set before you enter.
* The same drawing, sound and speech behind the scenes, which is why it is one window and not two.

## How TobyMap describes a shape

Shape mode (Ctrl+I) says how long an area is, how compact, where it is widest and so on. This section says how those words are found.

### Flattening the outline fairly

The Earth is round, so an outline has to be flattened before it can be measured. TobyMap flattens each area onto a flat sheet centred on the area itself, in a way that keeps every area its true size (an equal-area projection). Areas near the poles are not stretched, as they are on many world maps, and an area that crosses the 180 degree line, such as Fiji, stays in one piece.

### Two copies of the outline

The outline is read at a level of detail suited to the area's size: about a thousandth of its length, so Canada's outline is read with less detail than Kent's. The number of parts and the area are measured on this copy.

A second copy is smoothed to a two-hundredth of the area's length, and the measures of the edge are taken on it. Without this, a country with a very detailed coast would seem ragged only because its coast was drawn in more detail. A two-hundredth was chosen by trying several on Norway, Wales, Kansas and Chile.

### The measures

* Tall or wide: how far the area reaches north to south, against east to west, with north at the top.
* Optimised bounding box, among the numbers of Tall or wide: the smallest rectangle, turned to any angle, that holds the whole area. It shows how long an area really is when it lies at a slant, where height and width with north at the top say little. The box with north at the top decides which side is the height: for an area taller than it is wide, the height is the long side, and for one wider than it is tall, the short side. So both boxes are tall, or both are wide. The angle is how far the height is turned from north to south. Micronesia is a wide area, so its angle is 10 degrees, not 80. The ratio is its height divided by its width for a tall area, and its width divided by its height for a wide one, so it is never under 1. Mainland Italy reaches about as far east to west as north to south, but its optimised bounding box is about 2.1 times as tall as it is wide.

The other measure, Shape and outline, is made of three numbers:

* Compact: how close the area is to a circle of the same size, from its area and the length of its smoothed edge. A circle is 1; a long thin area is near 0.
* Solid: how much of the smallest shape without dents that holds the area (its convex hull) the area fills. Deep bays and inlets make it less solid.
* Smooth or indented: how much longer the edge is than the edge of that dent-free shape.

### Turning numbers into words

Each measure is turned into plain words by fixed limits, such as "long and narrow" when the area is at least three times as long as it is wide, or "sprawling" when it fills less than half of its dent-free shape. In the panel each measure opens to its numbers, for anyone who wants them. Every word is in TobyMap's word list, so it can be changed in one place.

### Choosing the parts

Shape mode can show the whole area, its largest part alone, or any one part. The part chosen is shown alone: it is the only land drawn, the only land the scan hears, and the only land measured, and the view is fitted to it. Choosing the largest part of Scotland, for example, leaves out its islands.

Each part is named by looking at a point inside it and asking which island, region or county is there. If one of those is about the same size as the part, within twice or half, the part takes its name, islands first. That is how Alaska and Kodiak Island get their names in the United States. The lower 48 states are much bigger than any one state, and they are not an island, so nothing fits: the largest part with no name is called "the mainland".

### A road, a railway or a river

A line on the map is seldom one line. The M3 is two carriageways, a main railway line has several tracks, a river splits round islands, and a road can stop where it shares its way with another road and start again further on. The scan hears all of it. A drive needs one way through it, which TobyMap calls the main route.

* TobyMap first ties the carriageways or tracks together, and closes the gaps, the smallest first.
* It then finds the two places furthest apart along the line. Those are its ends.
* The main route is the shortest way along the line between them. Changing carriageway counts as extra distance, so it stays on one where it can. That is why the M3 is 93 kilometres and not twice that.
* If there is a second way back between the two ends, well apart from the first, the line is a ring, and the main route goes once round.

There can be other ways through, such as the far side of an island in a river. Those are heard in the scan, not in a drive.

What the main route passes is found like this (P6-T97):

* TobyMap looks at up to 300 places along the route, and at each one asks which country, region and county is a little to its left and a little to its right. It looks to the sides, and not on the line, because a river is often the border itself, and a drive down the Danube would otherwise seem to change country at every bend.
* An area that lasts for fewer than three of those places in a row is left out, so a road that only clips the corner of a county does not say so.
* Towns are taken from the packs' towns, by population: the larger the town, the further from the route it counts as passed. On a line shorter than 50 kilometres, and in packs with no towns, villages and suburbs count too.
* The England pack has no towns, only villages and suburbs. With the World pack open as well, the towns come from there.

How winding a line is comes from the length of its main route divided by the straight distance between its ends. Under 1.05 is nearly straight, under 1.2 fairly straight, under 1.5 winding, and more than that very winding. The Thames is 1.77.

### Speed

The measures are worked out once, when shape mode opens or the choice changes, never while stepping on the map. Most areas take well under a second. A very large outline, such as Canada's, takes about two seconds, so it is worked out in the background, as Passed over is, and TobyMap says when it is ready.

## View, zoom and scale

TobyMap says how much of the world you see as a view: "View 10 kilometres" (P6-T110).

* The view is the distance across the map, with you in the middle. In a view of 10 kilometres you see and hear up to 5 kilometres from you in every direction.
* A larger window shows a little more round the edges. How far you hear stays the same.
* You zoom in to a smaller view, with more detail, and zoom out to a larger one, with less.

Inside, TobyMap keeps half the view, the distance from you to the edge, and calls it the scale. Every filter uses that number: which layers are in their range, which areas are large enough, and which places are important enough. So the change of words changed nothing that you see, hear or find in a list, and packs, settings and bookmarks are as they were.

The older sections of this document, and the data manager's settings, tools and reports, still give scales. Double a scale to get the view: Scale 25 kilometres is View 50 kilometres.

A paper map's scale is something else: 1 in 10,000 means that 1 centimetre on the paper is 10,000 centimetres on the ground. On paper a large scale is close in, which is why TobyMap no longer uses the word.
