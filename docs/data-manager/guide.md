# The data manager's guide

This guide is for whoever builds TobyMap's packs. It covers the mapdata commands as they stand after task P5-T10, and it grows with each task. The settings are described in configuration.md, in this folder.

Every command prints plain lines, suited to a screen reader. There are no progress bars, and progress lines come no closer than 10 seconds apart. Every command is run from the repository's top folder, in PowerShell, as `.venv\Scripts\python.exe -m mapdata` followed by the command. Below, that start is shortened to `mapdata`.

## Before the first build

1. Set the data folder: the folder that holds the planet files and that mapdata works in. There are three ways, and the first one given wins:
   * `--data` and the folder, before the command, such as `mapdata --data <folder> check`.
   * The MAPDATA_ROOT environment variable.
   * The local paths file: copy `mapdata\config\paths.example.yaml` to `paths.yaml` in the same folder, and put the folder after `data_folder:`. This file is not in git.
2. Run `mapdata check`.

mapdata writes only inside the data folder's own `tobymap` folder, and never overwrites or deletes a file it did not create. It keeps a list of every file it has made, in `tobymap\created files.txt`. The planet files and anything else in the data folder are only read.

## mapdata check

Says whether the data folder is ready:

* whether it can be reached. If not, for example because the external drive is not connected, it says so and stops there.
* the free space on the drive of each of its folders: downloads, working and output.
* each planet file found, with its date and size, and which one builds use: the newest.
* the land polygons and their date, with a warning if they and the planet file are more than 14 days apart.

Add `--pack` and a pack's name to hear whether that pack's build fits in the free space.

A build makes the same two checks before its first stage, and stops, changing nothing, if either fails. If the data folder's drive is not connected, it says so, names the setting that points to the folder (`--data`, the `MAPDATA_ROOT` environment variable, or `mapdata\config\paths.yaml`) and stops. It then estimates the space each stage still to run needs, from the pack's area and the sizes of the world build; a stage that is already finished needs none. If the drive has less free than the total, it says how much is needed, which stage needs most, and how much is free. The figures are in `mapdata\pipeline\space.py`.

## mapdata fetch

Gets the sources a build needs, one line for each source, then a summary.

* `mapdata fetch list`: every source, with its licence.
* `mapdata fetch land-polygons`: one source. A source that is already downloaded is reused.
* `mapdata fetch --pack test`: every source a pack uses.
* `mapdata fetch all`: every source.

The planet file is never downloaded automatically, because it is about 96 GB and takes hours to convert; fetch reports the newest copy it finds instead. A source older than its refresh interval is reported as due for a newer copy.

## mapdata build

`mapdata build test` builds the pack called test, from `mapdata\config\packs\test.yaml`. The build:

1. checks, before any work, that every source has a licence and attribution, that the data folder can be reached, and that there is enough free space. If anything is wrong it stops, says what and what to do next, and changes nothing.
2. runs each stage in the pack's settings in turn, with a line such as "Stage 2 of 3: taking the land out of the water layers."
3. copies the pack, and its checksum file, to the output folder, `tobymap\output\test`.
4. prints a summary: the pack, its size, the areas in each layer, the stages run and skipped, and the time taken.

The full log, every line with the time since the start, is beside the pack, in `test build log.txt`.

### Stages are kept

Each stage keeps its results in the working folder, under a fingerprint of everything that could change them: its settings, the sources it reads, the stage before it, and its code. If nothing has changed, the stage is skipped. So a second build with nothing changed takes a moment, and after a change only the stages it affects run again. Building the same settings from the same sources always gives the same pack, byte for byte.

### Workers

`--workers 3` uses 3 processor cores for the slowest steps, which leaves the laptop usable. `--away` uses 6, for when nobody is using the laptop. The default is 1, which is enough for the test pack.

### Pausing a long build with continue.txt

continue.txt, in the repository's top folder, is the switch for long builds. Its first line is yes or no.

* Change the first line to no, or to anything other than yes, to have the laptop back. The build finishes the job in hand, keeps everything finished so far, and stops with a line saying it is paused.
* To carry on, change the first line back to yes and run the same command again. The finished stages are skipped.
* With `--wait-for-yes`, the build does not stop for good: it waits, in a small process that uses almost no memory or processor, and carries on by itself when the file says yes again. It checks the file every 30 seconds.

A build reads the switch before each stage. Long stages, such as building the world country by country, also read it between countries.

## Building the world pack

`mapdata build world --workers 8 --wait-for-yes` builds the base pack lite, from `mapdata\config\packs\world.yaml`. It takes several hours. The laptop is sluggish while it runs; change continue.txt to no to pause it.

1. Reading the planet file: about 5 minutes, and about 24 GB of memory is mapped until that step ends.
2. Building the grid squares: the long step. The world is 64,800 grid squares of 1 degree; open sea is written at once, and the rest are built by the workers. Each finished grid square is kept, so a stopped build carries on from there. A line saying the build is still running is written to the log every 5 minutes.
3. Joining the grid squares: the areas, the colour numbers, and the no-gaps check.
4. Writing the pack: the exact shapes in pack tiles, and the drawing levels in drawing tiles.
5. The checks: the check places from the spike S2 stages, each country in the area checks against Wikidata, and both sides of the 180 degree line.

The report to read afterwards is the build log, `world build log.txt`, in `tobymap\output\world`. Lines starting FAIL need a decision. The lines on overlaps, on unclaimed land and on water in no ocean are the ones that become discussion points.

To prove the pack is the same every time (DMT-1), build the write stage again from its kept results and compare the two files byte for byte: `tools\build_twice.py world`.

## Correcting the data by rule

When a feature's data is wrong, such as a sea with the wrong name, you can correct it with a correction rule, without editing a shape. The rules are in `mapdata\config\corrections.yaml`, whose first lines explain each kind of rule with an example. Each rule names one feature by its identifier, such as osm:r62149, gives a reason, and does one of four things:

* rename: gives the feature a new name.
* leave_out: leaves it out of the pack.
* change: gives it another layer, or another kind, such as strait in place of bay, or both.
* parent: sets the area it belongs to.

To find a feature's identifier, use `mapdata inspect`, below, at a point inside it.

The rules are applied by the corrections stage, just before the pack is written. After you change a rule, build the pack again: only the corrections, the writing and the checks run again, a few minutes even for the world pack. A rule that cannot be read, such as one with no reason, stops the build before any work, saying which rule and why.

The build's summary says how many rules were applied and how many name a feature that is not in the data. Each is listed in the log, and in `corrections.txt` in the corrections stage's folder in the working folder. A rule for a feature outside a pack's area, such as a Scottish sea in a pack of France, is simply not found in that pack.

## Reading the quality report

Every build that finishes writes a quality report beside the pack, in the pack's output folder, so you can judge the build without looking at a map (DMT-3). It is a text file named "<pack> quality report.txt", with a CSV file for each section's full list, named "<pack> quality <section>.csv".

To make the report again without a build, from the stage results already kept, run:

* `python -m mapdata report <pack>`

The report starts with an "In short" list of one count for each section. Then each section has its count first, at most 20 example lines, and the name of the CSV file that holds the full list. The sections are:

* Repaired shapes: shapes the planet reading repaired, from the reading stage's log.
* Features without names: features in the pack with no name.
* Gaps in coverage: land no county covers, where the region itself stands in, and small islands in no country, from the joining stage's report.
* Gaps filled by the counties record: where a level below the county level filled a gap, by country.
* Matches made by name for Wikidata: features Wikidata linked by name and place, not by a link in OpenStreetMap.
* Correction rules applied: each rule applied, not found or not applied.
* Names of each country's levels (P6-T79): how many areas are said in their country's own words, such as state or province, and the countries where no name is known, so their areas are said as first-level or second-level divisions. To name one, add it under corrected_names in mapdata/config/tiers.yaml. Every name, by country, is in the CSV file "names of levels".
* Size by layer: each layer's share of the pack, largest first.
* Shown from scale: for each point and line layer, how many of its features are shown at 2.5, 25 and 250 kilometres and how many a view there holds, about 25 (P4-T17bh). A layer the importance record cannot rank, such as benches, has a suggested scale range instead: to use it, set the layer's max_zoom_m in its layer file to that number. To show more or fewer in a view, change per_view at the top of mapdata/config/layers/base.yaml; to change which come first, change mapdata/config/importance.yaml. Either runs only the shown-from and writing stages again.
* Areas whose centroid is outside them (P6-T13, P6-T13g, DP313, DP330): each area whose centroid falls outside it, such as a crescent-shaped bay, with which rule gave its centre: its named centre, its admin centre, or the nearest point inside, a little in from the edge, because the named or admin centre was outside too or it had neither. The section counts them by layer and by how far each centre is from its centroid, so the CSV file is not needed to understand it. The full list is in the CSV file "areas whose centroid is outside them", with each centre's distance from its centroid in metres.
* The network (P5-T1k): for each network type, such as the roads and paths, the waterways and the borders of the counties, its links, kilometres, junctions by kind (dead ends, merged junctions, roundabouts, edge points and the rest), dual carriageways, and stop points by kind, with those not placed; the full counts are in the network counts CSV file. Then the places the network stage lists, the ones most likely to be wrong first: a merge stopped at 50 metres across, a roundabout that does not close, a dead end a few metres from another link, a river end that is not a mouth; then every merged junction, dual carriageway, roundabout, mouth and tripoint, each with its latitude and longitude, all in the network places CSV file. Last, the network check places, such as a junction's number of ways or a river reaching its sea, failed first. Go to a place with Ctrl+G to hear it for yourself. The check places are in tests/acceptance, in the network_places files; a pack with no network lists them as not checked.
* Differences from the last build: by layer and by feature, the ones added, left out and renamed.

A section that says "Not recorded by this build yet" names facts that no stage keeps for this pack. For the differences, each build keeps a small summary beside the pack, "<pack> quality summary of this build.json.gz". When the pack changes, the summary the build before kept becomes "<pack> quality summary of the build before.json.gz", and the report compares with that. The first build says there is no earlier build to compare with. Making the report again for the same pack changes neither summary.

## mapdata inspect

Answers questions about a built pack, so it can be checked without a map. The pack is a pack file, or the name of a pack in the output folder.

* `mapdata inspect test manifest`: the pack's name, version, layers, sources with their licences and dates, and attribution.
* `mapdata inspect test feature osm:r154350`: everything the pack holds about one area, by its identifier.
* `mapdata inspect test at 50.69 -1.30`, or without "at": every area at a point, smallest first. Latitude comes first, then longitude; south and west are negative.

## Tuning the scale ranges: mapdata tune-scales

A layer's scale range sets the scales it is drawn and said at. Too wide, and a step can take too long to draw, or the map is cluttered with one layer. `mapdata tune-scales` times the drawing of a built pack at each scale, layer by layer, counts each layer's features in view, and suggests a scale range where one is too slow or too cluttered. Nothing changes until you accept a suggestion.

### Running it

1. Build the pack first. The tool reads the pack from the output folder.
2. Run `mapdata tune-scales hampshire-isle-of-wight`, with the pack's name or the path to a pack file.
3. Wait. It says each place as it starts it, and a line for each scale with how long that scale took to time. For Hampshire, over 4 places, it takes about 7 minutes. Larger packs take longer.
4. Read the suggested scale ranges, which it says last.
5. If you agree with them, accept them, as described under "Accepting a suggestion", below. Then build the pack again.

It also writes two files into the pack's output folder:

* "<pack> scale timings.txt": everything it said, to read again at your own pace.
* "<pack> scale timings.json": the figures, which `--suggest` and `--accept` read later, so you do not need to time again.

### Where it times, and how

It walks every scale from 250 metres to 1,000 kilometres over chosen places. The places for each pack are in `mapdata\config\tune_places.yaml`: a city, the countryside, a coast and a border, so each kind of drawing is timed. The world, England, Great Britain and Hampshire packs are listed there. Any other pack is timed at the middle of its coverage, unless you add its places to the file.

At each place and scale it draws the map as the desktop application does, on a map the size of the desktop window's: first everything, then each layer alone. Each drawing starts with no pack tile read, as after a jump with Ctrl+G, so the times are the slow case. The world pack is drawn with a regional pack, as in the application, unless you say otherwise.

### The options

Each option goes after the pack's name.

* `--alone`: draw the pack without the world pack.
* `--with` and a pack: draw another pack with it. Give it more than once for several.
* `--at` and a latitude and longitude, such as `--at 51.06,-1.31`: a place of your own, in place of the places file's. Give it more than once for several. Latitude comes first; south and west are negative.
* `--scales` and kilometres, such as `--scales 0.25,2.5,25,250`: only these scales. Quicker, for a first look.
* `--layers` and layer ids, such as `--layers streets,paths`: only these layers alone. The whole drawing is still timed.
* `--no-paint`: time the core's part only, without painting.
* `--out` and a folder: write the two files there, in place of the pack's output folder.
* `--allowed` and milliseconds: the time allowed for one layer drawn alone. The default is 500.
* `--most` and a number: the most features of one layer in view before it counts as cluttered. The default is 25.
* `--widen`: suggest wider scale ranges too, where a layer stayed quick and uncluttered farther out. Without it, only narrower ranges are suggested.
* `--suggest`: say the suggestions again from the last timings, without timing again. Useful with a different `--allowed`, `--most` or `--widen`.
* `--accept`: write the suggestions into the pack's settings. See below.

### Reading what it says

The output has three parts, each starting with a heading line. Each line is one sentence or a few, so you can move through it line by line with the screen reader.

#### Scale timings

A line for each place, then a line for each scale there, such as "Scale 25 km: 900 ms, painting 120 ms of it; ...". In order, each scale's line says:

* the whole drawing's time, and how much of it was painting.
* the time again, with its pack tiles already read, which is the usual case while stepping.
* how many points and places were drawn.
* "nothing shown": the time of a drawing with every layer off. Every drawing costs this much.
* "Took the time": the three layers in their scale range that cost most.
* "Outside their scale range": the three layers that would cost most if they were shown there. These are not drawn at that scale now.

A layer's time is its drawing alone less the drawing with nothing shown. Layers share pack tiles, so their times add up to more than the whole drawing's.

#### Layer by layer

A line for each layer: its name, its id in brackets, its scale range now, and then, for each scale, its slowest time over all the places and the most of its features in view at any place. The figures are separated by semicolons. A made-up example: "Lakes (lakes), shown now up to 25 km: 250 m 4 ms, 3 in view; 500 m 6 ms, 5 in view", and so on to 1,000 km.

* "out of range" after a scale means the layer is not shown there now.
* "nothing" means it drew nothing in view at that scale.
* "not drawn" means it took over 5 seconds at a closer scale, so the wider scales were skipped.

In view means a square twice the scale across, centred where you are, as the build's shown from scale uses. The window shows a little more round it.

#### Suggested scale ranges

First a sentence on the rules used, then a line for each layer with a suggestion. A made-up example: "Lakes (lakes): shown now up to 25 km; suggested up to 1 km. Narrower for clarity, as at 2.5 km it showed 34 features in view at Southampton."

The rules:

* A layer drawn alone may take no more than the time allowed, 500 milliseconds, at the slowest place.
* An area layer, such as lakes, parks or land use, may show no more than 25 of its features in view at the place with the most.
* A layer over either limit inside its scale range now is suggested a narrower one: the widest scale at which it, and every scale closer in, kept within both. "Narrower for clarity" means it was quick but cluttered.
* Points and lines, such as towns, bus stops, rivers and roads, are not narrowed for clutter. The build already holds them to about 25 a view, feature by feature, by their shown from scale. Their counts are said in "Layer by layer", and often come to a few more than 25, as a view straddles several grid squares.
* With `--widen`, a layer that stayed within both limits farther out, and drew something there, is suggested a wider range.
* A layer over a limit even at its closest scale gets a line saying so, and no suggestion. It needs a decision by hand, such as a larger size rule for its areas.

If nothing is suggested, the last line says so.

Take care with a suggestion that would hide something useful. Lakes, for example, may be cluttered at 5 kilometres, with many small ponds, but few at 100 kilometres, where only the large lakes show. A narrower range hides the large lakes too.

### Accepting a suggestion

Nothing in the pack or its settings changes until you accept.

* `mapdata tune-scales hampshire-isle-of-wight --accept`: accept every suggestion from the last timings.
* `mapdata tune-scales hampshire-isle-of-wight --accept lakes,parishes`: accept only the layers named, by id.

It says each layer it changed, such as "Lakes (lakes): now shown up to 1 km." The ranges go into the pack's settings file, `mapdata\config\packs\<pack>.yaml`, under scale_ranges, each with a note of the date and the layer file's own range. configuration.md, in this folder, describes the setting.

Then build the pack again. Only the shown-from and write stages run again, so it is quick.

To undo one, take its line out of scale_ranges in the pack's settings file, and build again. The layer goes back to its layer file's range.

### Messages you may meet

* "There are no timings for ...": `--suggest` or `--accept` was given before the pack was timed. Time it first, without them.
* "There is no settings file for ...": the pack has no settings file in `mapdata\config\packs`, so there is nowhere to accept a range into.
* "The timings are only said, not written": the data folder is not set, or the pack has no output folder. Give `--out` and a folder to keep them.

## The test pack

The test pack is built from small samples kept in the repository, in tests/samples, which say how they were made. Continuous integration builds it on every push. It holds Natural Earth's world, VLIZ's Atlantic, and OSM detail at England, France and the Channel, the Isle of Wight and the Solent, Fiji either side of the 180 degree line, the Bering Strait, Antarctica at the South Pole, and Niagara Falls.

## When something goes wrong

Each message says what went wrong, the source or area involved, and what to do next. The ones you may meet:

* "The data folder ... cannot be reached": connect the drive, then run the command again.
* "The source ... has no licence": add its licence to `mapdata\config\sources.yaml`.
* "... already exists, and mapdata did not create it": mapdata will not overwrite your file. Move or rename it if it is not needed.
* "The source ... is not in the data folder": run the fetch command the message gives.
