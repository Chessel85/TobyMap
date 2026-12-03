# P4-T17ay: Lessons from Accessible Atlas

Your note R10 asked for a read of Accessible Atlas, to see what it does well, what TobyMap does differently and what could be learned.

## What was read

* The folder is C:\Users\chess\github\AccessibleAtlas\accessible-atlas, version 0.2.0b2, by one author (aradix85), who is blind.
* Read: README.md, BETA.md, CHANGELOG.md, pyproject.toml, the core (geo.py, navigate.py, scale.py), the interface code (session.py, phrasing.py, the start of gui.py), the names of the tests and the data manifest.
* Not read: the whole of geo.py, gui.py and phrasing.py, the data fetching code, and the 3 GB of data files.
* Nothing was copied into TobyMap. The licence is stated in pyproject.toml as GPL-3.0-or-later, with the GPL text in LICENSE. That is compatible with TobyMap's code licence, but the ideas below are written in our own words and nothing was taken from its code, wording or data.

## What it is

* A desktop application in wxPython (real Windows controls) for NVDA users. The console version was removed in 0.2.0b2.
* You step in eight compass directions with the keys Q W E, A D, Z S C, or the arrow keys, and hear one line about where you are.
* The step size runs from 250 metres to 1000 kilometres and starts at 50 kilometres.
* It is entirely offline once the data is fetched: 2.6 GB for the world, about 5 GB with detail for chosen countries.
* There is no drawing at all. The author says a map image would not help.
* Its data is Natural Earth, the 12 million GeoNames place names, ETOPO elevation, Copernicus 90 metre elevation for chosen countries, and OpenStreetMap roads and railways for chosen countries.

## What it does well

* **Three questions, not data layers.** The menus are "Where am I", "What is around me" and "How does this connect". A new layer joins an existing question and does not get a menu of its own, so the key list does not grow with each source.
* **Only what changed.** While stepping, the line says only what is different from the last step ("Katwijk aan Zee 8.5 kilometres SE", 28 characters, not the full 74). After a jump the line is complete. Ctrl+Space always gives the full line. The author names this as the biggest guess in the design.
* **Depth on one key.** Ctrl+D gives where you are. Pressed again at the same spot it adds what is around you. A third press adds the record. Each level says that there is more. Moving starts over. The reason given is that a second key has to be learned before it can help.
* **"Why does it say that."** Ctrl+Y explains the last line: which place was named and how many closer ones the scale left out, which layer gave the height, why a section is missing. Ctrl+K says ahead of time what the current scale shows. This answers a real problem for blind users: an empty map and an unmapped map sound the same.
* **The scale is one table.** The step size decides which places are named, how far a hill must rise to count and which road classes are heard. One module (core/scale.py) holds all three and both the query and its explanation read from it, so they cannot disagree.
* **Look ahead.** One key walks a line in a direction and lists what is met: borders, regions, the coast, climbs and drops, without walking there. Another gives "what lies between here and another place" as a sequence, and another follows a border, river or road as movement.
* **A record of the session.** Every thing said is a list item you can read back through without the map moving. Ctrl+S saves the list to a file, and Ctrl+E and F3 search it without rebuilding it, so you do not lose your place. It is also its way of collecting feedback: "here I had to stop and think".
* **Honest about limits.** It says where data is thin, which layer answered for the height, that disputed areas are shown with both claimants, and that following a road gives the longest stretches and not a route.
* **Tests that guard the design.** A test compares the key table in the README with the menu bar both ways, because it had drifted four commands out of date. Others check that neither interface keeps its own position or wording, that the query side has no network code, and that every menu item has a handler and a screen reader name.
* **A merge of two copies.** The console and the window each held their own position, history and wording, and gave different answers to the same question. Merging them into one session object fixed it. TobyMap's rule that both shells talk to one core (AD-1, AD-2) is the same lesson, learned earlier.

## What TobyMap does differently

* **Two shells and spatial sound.** TobyMap has a desktop and a web version from one core, with spatial sound, a screen reader and Braille. Accessible Atlas is one Windows desktop application (macOS works, nothing else claimed), with speech and Braille only.
* **A map you can see.** TobyMap draws a globe for partially sighted people, and the draw can be turned off (P4-T17ax). Accessible Atlas deliberately draws nothing.
* **Its own pack.** TobyMap builds its own data pack from OpenStreetMap with a build pipeline, and is ODbL. Accessible Atlas fetches ready files and works from point lookups in geopandas and GeoNames. It has no shape in the sense of an area you can be inside, except countries, regions and lakes.
* **Where you are is a position, not a feature.** Accessible Atlas answers for a latitude and longitude: the nearest places, what contains the point, the nearest border. TobyMap steps among features and areas, with Within, Contained by, Nearby and Enter.
* **Worldwide at street level.** TobyMap's packs hold the world's detail (towns, roads, buildings, water, coast) in one format. Accessible Atlas leaves roads and railways to per-country fetches and says so.
* **Commands in a registry.** TobyMap defines every command, key and menu once (AD-3) and has a generated key list. Accessible Atlas keeps its menu ids in the interface file and checks the README against it by test.
* **Wording in templates.** TobyMap keeps all wording in templates.yaml. Accessible Atlas keeps it in one Python module, phrasing.py, and tests that the interfaces do not phrase anything themselves. This is the same idea.
* **Several people and a plan.** TobyMap has requirement IDs, a plan, phases and a PO. Accessible Atlas is one person's design and says its biggest weakness is that its author cannot hear it as a stranger would.

## What could be learned

These are ideas to consider. None is a new requirement until you decide.

1. **"Why did it say that" as a command.** TobyMap leaves things out too: which of many places is named, which features are not shown at this zoom, which are hidden by the Nearby and Within rules. A command that says why the last answer was what it was, with the numbers (for example "3 closer places were left out at this scale"), would help a blind user tell silence from nothing. It costs little if computed only when asked.
2. **A command for what this scale shows.** The same kind of answer ahead of time: at the current step, which layers and which sizes of place are in. Worth checking against the checklist's step 2.2 (P4-T17al), which is already changing the scale wording.
3. **Say only what changed, with a way to get all of it.** TobyMap should check whether a held key or a run of steps repeats the same region and parent every time. If it does, a shorter line after the first step, with a key that always gives the full line, could save a lot of listening. The author warns that it is a guess and gives a test: does the user keep pressing the "full line" key? That is worth timing on your use of a walk.
4. **Depth on one key.** Our information panel and Details could go deeper on repeat of the same key, each level saying there is more. See informationPanelReview.txt, which deals with the same problem.
5. **A session record.** A list of what has been said, saved to a file, searchable without moving the map. TobyMap already has a run report (P4-T17ba). The idea to take is the saved trace as the way you report "here I stopped and thought", and the Ctrl+E find that keeps your place. The author's two signals are good: asking for the full line means you lost the thread, and asking why means an answer surprised you.
6. **Look ahead along a direction.** "What lies ahead if I keep going north" as a list of crossings: border, region, coast, big rise. TobyMap has Nearby and Crossed and passed after a move. A look ahead before a move would be new. It needs the along-path search (`Store.along_path`) run on a path not yet taken.
7. **What lies between two places.** A sequence of what is crossed between here and a named place, such as countries, rivers and borders, as a list. TobyMap has Go to and Enter. A between command would be new and uses the same path search.
8. **Follow a line as movement.** Follow a border, river or road, stepping along it. The author is clear that a road is not a route. For borders and rivers it is useful in TobyMap, as the borders work (P4-T17h) already has the shapes.
9. **Honest data limits in speech.** It says "Admin. by Russia; Claimed by Ukraine" and says where data is thin. TobyMap's disputed borders and thin areas could be checked against this: is it said, or only in a document?
10. **Tests that compare a document with the code.** A test that checks the key list against the menus in both directions. TobyMap already generates keymap.csv and has `make_key_list.py --check`. The idea left over is to check that every command mentioned in the user documents exists in the registry, and the other way round.
11. **Measuring the data.** Its README shows measured numbers: places in a 60 by 60 kilometre box by source, and height error against known mountains. TobyMap's reports do this in places. A short coverage table in each pack's report (places per 10,000 square kilometres by continent) would show where TobyMap is thin before a user finds out.
12. **A warning on GeoNames.** Its note that the cities500 extract drops places with no recorded population, so that DR Congo loses most of its places, is a lesson for any source we use for places. TobyMap's pack uses OpenStreetMap, which has the same pattern (Europe dense, Africa sparse). It is worth saying in the user documents.

## What not to take

* Its data layout: it needs 3 to 5 GB of separately fetched files and a first start that spends a minute building a cache. TobyMap's packs are meant to be one download and quick to open.
* Its point lookup model, as TobyMap's feature and area model is the design.
* wxPython. TobyMap uses PySide6 and a browser.
* Putting the key list in the README by hand. Keep the generated list.

## Suggested next step

If you agree, ideas 1, 3 and 5 would each be a small task. Ideas 6 and 7 are larger and need a design first, so they are Opus work. I have not added any task or discussion point. Tell me which you want.
