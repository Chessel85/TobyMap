# Build your first regional pack

This tutorial takes you, step by step, from a computer with the TobyMap files to a finished regional pack. It is written for the present way of working: you run mapdata from a copy of the repository, with Python. When the Data Manager is packaged as an installed program, this tutorial will be rewritten.

It is a tutorial, so it says what to do and what you should hear. The reference for every command is guide.md, and for every setting configuration.md, in this folder. Words such as pack, planet file and GeoDesk library are explained in docs/design/glossary.md.

Every command is typed in PowerShell, in the repository's top folder. Every command prints plain lines, with no progress bars, so a screen reader reads them as they come.

## What you will make

A regional pack is one file of map data for one region, with street detail. Its first example is Hampshire and the Isle of Wight, which is the smallest real region and the best one to start with. Later you can build England the same way, with a different pack name.

You will need:

* about 10 GB of free space for Hampshire and the Isle of Wight, as the pack's settings say. England needs about 40 GB.
* the planet file as a GeoDesk library (step 3).
* the world pack, which a regional pack reads as its register of identifiers (step 5).
* some hours for the first time, mostly waiting. You can pause a build whenever you want the laptop back (step 7).

## Step 1. Set up Python and the packages

1. Install Python 3.14, if it is not already installed.
2. In the repository's top folder, run `.\setup.ps1 -Pipeline -Build`.
3. It makes the `.venv` folder, installs the packages, and runs the licence check. It ends with a line saying whether it succeeded. If a line starts with FAIL, read it: each message says what went wrong and what to do.

From here on, `mapdata` stands for `.venv\Scripts\python.exe -m mapdata`.

## Step 2. Tell mapdata where the data folder is

The data folder holds the planet files, and mapdata works in a folder of its own inside it, called `tobymap`. It never writes anywhere else, and never overwrites or deletes a file it did not create.

1. Copy `mapdata\config\paths.example.yaml` to `mapdata\config\paths.yaml`.
2. Open `paths.yaml` and put your folder after `data_folder:`. It can be on an external drive. This file is not in git, so your folder stays private.
3. Run `mapdata check`.

What you should hear: whether the data folder can be reached, the free space of its downloads, working and output folders, and the planet files found. At this point it will say that no planet file is found, which is expected. If it says the folder cannot be reached, connect the drive and run it again.

Instead of the file, you can give the folder with `--data` before the command, or in the MAPDATA_ROOT environment variable.

## Step 3. Get the planet file and make the GeoDesk library

The planet file is the whole of OpenStreetMap in one download, about 96 GB, and the build reads it as a GeoDesk library, a file ending in .gol of about 140 GB. mapdata never downloads the planet file by itself, because it takes hours. You do this step by hand, once for each planet file.

1. Download the planet file from https://planet.openstreetmap.org/pbf/ into the folder `tobymap\downloads\planet-<date>` in the data folder, where the date is the one in the file's name. Check its checksum, which the same site gives.
2. Convert it with the GeoDesk program's `gol build`, with the option `--waynode-ids`. This keeps the processor and disk busy for some hours and uses most of the laptop's memory, so do it when you are not using the laptop.
3. The result must be named `planet-<date>.gol` and sit where the planet source looks for it: `tobymap\downloads\planet-*\planet-*.gol`, or directly in the data folder as `planet-*.gol`. The newest one, by the date in its name, is used.
4. Run `mapdata check` again. It now lists the planet file, with its date and size, and says which one builds use.

You need about 235 GB free for the planet file and the library together. After the library is made, you may keep the planet file or not: builds read only the library.

## Step 4. Fetch the smaller sources

1. Run `mapdata fetch list` to hear every source with its licence.
2. Run `mapdata fetch --pack hampshire-isle-of-wight`. It gets each source the pack uses, one line each, then a summary. A source already downloaded is reused. These are the land polygons, the oceans, Natural Earth's files, Wikidata's facts, and Geofabrik's outlines for Hampshire and the Isle of Wight.
3. If a line says a source is older than its refresh interval, it is due for a newer copy. That is a warning, not a failure.

The planet file is the one source fetch will not get. It reports the newest copy it finds.

## Step 5. Build the world pack first

A regional pack gives each of its features the world pack's identifier where both packs hold it, so the world pack must exist. It is the longest build, so you do it once and keep it.

1. Run `mapdata build world --workers 3 --wait-for-yes`.
2. It takes several hours and about 24 GB of memory is mapped while the planet file is read. The laptop is sluggish. `--workers 3` leaves it usable, and `--away` uses 6 for when nobody is at the laptop.
3. The world pack ends up at `tobymap\output\world\world.pack`, where the regional build looks for it.

If you only want to try the process, build the small test pack first: `mapdata build test`. It uses samples kept in the repository, takes a moment, and needs no planet file. But a regional pack needs the real world pack.

## Step 6. Build the regional pack

1. Run `mapdata check --pack hampshire-isle-of-wight`. It says whether the build fits in the free space. If not, it says how much is needed and how much is free.
2. Run `mapdata build hampshire-isle-of-wight --workers 3 --wait-for-yes`.
3. Before any work, the build checks every source's licence and attribution, that the data folder can be reached, and the free space. If anything is wrong it stops, says what and what to do, and changes nothing.
4. Then it runs each stage in turn, with a line such as "Stage 2 of 3: taking the land out of the water layers." The stages read the countries and counties, build the grid squares, join them, work out the coverage, and then add the streets, paths, land use, parks, points of interest and the rest.
5. It ends with a summary: the pack, its size, the areas in each layer, the stages run and skipped, and the time taken.

The pack is a file in `tobymap\output\hampshire-isle-of-wight`, beside its checksum file and its build log. The log has every line with the time since the start.

### Stages are kept

Each stage keeps its results under a fingerprint of everything that could change them. If you build again with nothing changed, every stage is skipped and the build takes a moment. After a change, only the stages it affects run again. So it is safe to stop a build, and safe to run it again.

## Step 7. Pause and carry on

In the repository's top folder is a file called continue.txt. Its first line is yes or no.

* To have the laptop back, change the first line to no. The build finishes the job in hand, keeps everything finished so far, and stops with a line saying it is paused.
* To carry on, change it back to yes and run the same command again.
* With `--wait-for-yes`, the build does not stop for good. It waits, using almost no memory, and carries on by itself when the file says yes again. It checks every 30 seconds.

The build never writes into continue.txt.

## Step 8. Read the quality report

You can judge the build without a map. Every finished build writes a quality report beside the pack, "hampshire-isle-of-wight quality report.txt".

1. Open it. It starts with an "In short" list of one count for each section.
2. Each section gives its count first, at most 20 example lines, and the name of the CSV file with the full list.
3. Read these first: Gaps in coverage, Features without names, and Correction rules applied.
4. The first build says there is no earlier build to compare with. Later builds say what was added, left out and renamed.

To make the report again without a build, run `mapdata report hampshire-isle-of-wight`.

## Step 9. Look at what is in the pack

1. `mapdata inspect hampshire-isle-of-wight manifest` gives the pack's name, version, layers, sources with their licences and dates, and attribution.
2. `mapdata inspect hampshire-isle-of-wight at 50.90 -1.40` gives every area at a point, smallest first. Latitude comes first, then longitude. South and west are negative.
3. `mapdata inspect hampshire-isle-of-wight feature <identifier>` gives everything the pack holds about one area, such as `osm:r154350`.

## Step 10. Fix a wrong name by rule

If a feature's name or kind is wrong, you do not edit a shape. You add a correction rule to `mapdata\config\corrections.yaml`.

1. Find the feature's identifier with `mapdata inspect` at a point inside it.
2. Add a rule naming the identifier, with a reason and one action: rename, leave_out, change or parent. The first lines of the file explain each, with an example.
3. Build the pack again. Only the corrections, writing and checks run again: a few minutes, even for the world pack.

A rule with no reason, or one that cannot be read, stops the build before any work, saying which rule and why. The build's summary says how many rules were applied and how many named a feature that is not in the data.

## Step 11. Use the pack

1. Run the desktop application: `.venv\Scripts\python.exe -m desktop`.
2. Put the world pack and the regional pack in the folder the application reads its packs from, and go to a place in the region. Inside the region's coverage, the regional pack answers for its layers instead of the world pack.
3. For the web version, `.venv\Scripts\python.exe tools\serve_web.py --pack <file>` stages the core and serves it locally.

## When something goes wrong

* "The data folder ... cannot be reached": connect the drive, then run the command again.
* "The source ... is not in the data folder": run the fetch command the message gives. For the planet file, go back to step 3.
* "The source ... has no licence": add its licence to `mapdata\config\sources.yaml`.
* "... already exists, and mapdata did not create it": mapdata will not overwrite your file. Move or rename it if it is not needed.
* A line saying there is not enough free space: free the space it names, or put the data folder on a bigger drive.
* The build was stopped, or the laptop shut down: run the same command again. The finished stages are skipped.
* A traceback, which is a long run of lines ending in an error: copy the last lines and the build log's name to whoever looks after the code. Do not delete the working folder to try again, as the kept stages are what make the next run quick.

## Where to go next

* Build England: `mapdata build england --workers 3 --wait-for-yes`, after `mapdata fetch --pack england`. It needs about 40 GB free and takes much longer.
* guide.md for each command in full, and configuration.md for every setting.
* docs/design/glossary.md for the meaning of each word the build prints.
