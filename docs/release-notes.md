# TobyMap release notes

## Version 2027.1.0, easier to start with (1 January 2027)

TobyMap 2027.1.0 reads pack format 6, as 2026.2.0 does, so the packs you have still work. The website and the Windows version are the same again.

### For people new to TobyMap

* Getting started, in the Help menu, is a short guide: ten keys, a first journey from London to Germany, and what the sounds mean. TobyMap offers it as it starts, until you tick "Do not show this again" (P6-T114, P6-T115).
* A new installation starts in London, with a view of 1,000 kilometres and a step of 100 kilometres (P6-T114).
* TobyMap also runs in a browser, with nothing to install, at https://chessel85.github.io/TobyMap/. It downloads its packs from Hugging Face, and asks the browser to keep them (P6-T111, P6-T112, P6-T118).
* Report a problem, in the Help menu, opens a form on GitHub with the TobyMap version and your packs filled in. It needs a GitHub account (P6-T117).
* Licence notices, in the Help menu, lists every library and the sources of the data (P6-T121).

### Changed words and behaviour

* The scale is now called the view, and is said as the distance across the map, twice the number it was: "Scale 5 kilometres" is now "View 10 kilometres". What is shown is the same. Map views are now called map types (P6-T110).
* In the Information panel, moving only highlights an item. Enter activates it, and Right and Left open and close. The active item is said "Active," first (P6-T83).

### Finding places

* A word such as "island" or "lake" in a search puts features of that kind first, and a place held in two packs is listed once (P6-T123).
* Contained by lists an area's cities and towns by population, whatever the view, and Down in hierarchy mode offers the first 25 (P6-T123).
* Every group in the Information panel, except Within, starts nearest first. Within is smallest first. Long lists are sorted whole before the first 25 are shown, and areas and lines can be sorted smallest or shortest first (P6-T103 to P6-T105).

### Moving

* With Num Lock on, the number pad's digits step in eight directions in north-fixed (P6-T108).
* In network mode, the way you came says its distance and where it leads, and a move says "Moved" before its distance (P6-T87, P6-T101, P6-T102).
* Type a bearing opens with the bearing you face now (P6-T107).

### Shape mode, the map and sound

* Shape mode works on a road, a railway or a river, as well as an area, and says the places it passes (P6-T96, P6-T97).
* Each group in the layers list has a check box, and bookmark lists are in the list too (P6-T84).
* Bridges, tunnels and culverts are drawn in their own ways at close views (P6-T85, P6-T86).
* The spatial voice can say each item in the Information panel from its direction. It is off at first, in the Sound tab of Settings (P6-T94).

### Packs and faults put right

* The World, Louisville and San Diego packs have a newer edition, pack version 2026.6.2, with each country's own words for its levels, such as state or province. Get it from the pack manager, on Ctrl+Shift+P (P6-T79, P6-T81).
* After removing a pack, the pack manager's buttons work on the next pack at once. They said "Choose a pack first." (P6-T113).

## Version 2026.2.0, shape mode and new packs (29 December 2026)

* TobyMap 2026.2.0 reads pack format 6 only. Packs installed with version 2026.1.1 or earlier must be installed again: TobyMap says so, and offers the World pack as it starts. Install the others from the pack manager, on Ctrl+Shift+P. Each new pack takes the place of the old one (P6-T78).
* All four packs, World, England, Louisville and San Diego, are new, as pack version 2026.6.1. The map is still from OpenStreetMap data of 26 October 2026.
* Land belongs inside its country. Hawaii, Madeira and the Canary Islands are inside the United States, Portugal and Spain, and going to a country goes to its main land. Greenland, Norfolk Island, Hong Kong and others stay places of their own, and Details says whose they are (P6-T58, DP335).
* Shape mode has two measures. Tall or wide, on 1, says how tall or wide an area is, "About 1.6 times as tall as it is wide." It opens to its width and height, then the angle, width, height and ratio of the optimised bounding box, the smallest rectangle round it (P6-T70). That box is wide when the area is wide, and tall when it is tall, so Micronesia's angle is 10 degrees, not 80 (P6-T74), and its ratio is width to height when it is wide and height to width when it is tall (P6-T75). Shape and outline, on 2, says whether an area is compact, long and narrow or sprawling, and how smooth or indented its edge is. Each is closed at first and opens to its numbers, one a line. The other five measures, and M, which said them all, are gone (P6-T72, P6-T73). The rows and columns of the raster scan and Roaming are set in the Listen group, each a multiple of 3 (P6-T68), and so is Roaming's speed (P6-T69).
* Shape mode now fills the screen, over the taskbar, with nothing but the shape and the Information panel: no title bar, menu bar, status line or buttons. H hides the panel. Only shape mode's own keys work, with F1, Shift+F1, F2, Shift+Space and Ctrl+I, and F1 lists only those. The panel starts with the Show group, which names the area. Ctrl+I leaves; the Close button is gone (P6-T67).
* In shape mode, Ctrl+Down and Ctrl+Up go to the next and previous group of the Information panel, as they do outside it. Details is gone from shape mode, as it held nothing about the shape (P6-T66).
* The Run report can be put in order of size: Largest first when everything in it is an area, such as islands, and Longest first when everything in it is a line, such as rivers or roads (P6-T65).
* Shape mode, on Ctrl+I, helps you understand the shape of an area. The map shows the area alone, fitted to the window with north at the top, and TobyMap says how tall or wide it is, on 1, and whether it is compact, long and narrow or sprawling, on 2. C shows the largest part alone, and C again the whole area. One part can be chosen in the Information panel. Whatever is chosen is the only land drawn, scanned and measured, and the view is fitted to it (P6-T30). Page Down and Page Up zoom, Shift and an arrow moves the view, Home shows the whole area again, and H hides the Information panel. Ctrl+I again, or the Close shape mode button, leaves it, back where you were (P6-T26, DP331 to DP334).
* Shape mode names the parts of an area after the islands, regions and counties they are, such as Alaska, Kodiak Island and Skye, and calls the largest part "the mainland" when it is none of those. The Parts group in the Information panel lists each by its name and its share of the whole, "Kodiak Island, under 0.1 percent", and plays a tone from where the part lies as you move onto it. The view now fills the window with the land, and the scan covers the land alone, not the space round it. Shape mode also draws much faster: the United States took 8 seconds to draw, and now takes a moment (P6-T31).
* Shape mode's scale and the shape grid. Page Down divides the scale by 3 and Page Up goes back, never further out than the scale shape mode starts at. The view on arrival is cut into a grid, 3 by 3 after one Page Down, 9 by 9 after two, and each change of scale and each move says the scale and where you are in the grid: "Scale 200 kilometres. Position 2, 3 of 9 by 9." Position 1, 1 is the top left. Shift and an arrow move one grid position, and stop at the edge of the grid: "The top of the grid." Home goes back to the whole area. The scan now hears the outline as finely as it is drawn, at every scale (P6-T32).
* Shape mode's Show group is now a tree. The area opens to its largest part, its other parts and its groups of islands, such as the Hebrides, Shetland and Orkney in Scotland, and each group opens to the groups and islands in it. Enter on any of them shows it alone. C is gone, as the tree does what it did. After a change of scale TobyMap says "Position 2 in and 3 down in grid 9 by 9.", and after a move only "2 in, 3 down." End goes to the closest scale. The scan starts at the top row, and again at each new grid position, and Ctrl+Home and Ctrl+End play the top and bottom rows (P6-T33).
* More changes to shape mode from trying it. A large area, such as the United Kingdom, now speaks at once: it had taken about 10 seconds before anything was said. "2 across, 3 down" in place of "2 in". Space plays the current scan row again. Ctrl+Home and Ctrl+End go to the top or bottom without playing a row, and the next arrow plays it. H hides Details as well as the Information panel, and the area then fills the wider map. The tone for a part in the Information panel is twice as loud, and the area itself has one too. Small shares go by orders of magnitude, "under 0.01 percent" (P6-T34).
* Shape mode's scan rows fall a little in pitch from top to bottom, and a soft double click plays every second while a shape is worked out (P6-T36).
* Shape mode's scan now hears small islands: each of the 32 sounds across a row stands for a cell of the row, not a point, and sounds as land if any land is in it, higher the more of the cell is land. Ctrl+Space pauses a scan and Space goes on; while paused, Page Down zooms into the ninth of the view the scan had reached. The Parts group is gone: the Show group holds every part, the largest 25 at each level, then Run report for the rest. What is shown is said "Selected, Great Britain" and drawn bold, and the tones in the panel come from where each item lies in what is shown (P6-T35).
* In shape mode you can drive round the edge of an area. Choose Driving in the Listen group, the new first group in the Information panel, then press Space to start and stop. All through shape mode, Space stops what plays, Ctrl+Space pauses it, and Space then goes on (P6-T53). The drive goes clockwise from 12 o'clock, with beacons at any of north, east, south and west, each a continuous sound of its own, so you hear each bend as the beacon swings round. A beacon gets lower and duller the further it is behind you. It names each neighbour as its border begins, and ends with a small fanfare. Ctrl+Home goes to 12 o'clock and Ctrl+End to 6 o'clock. The beacons and the time to go round, in seconds, are set in the same group (P6-T37 to P6-T39).
* Shape mode has another way to go round the edge, to try: choose Following a beacon in the Listen group and press Space. A beacon goes round the edge and you steer after it, holding Left or Right to keep it ahead of you, so your fingers feel how far each bend turns. The driving hum no longer plays in shape mode. On both drives TobyMap says each hour of the clock as you pass it, "1 o'clock.", and says the hours and borders in its own voice, so pressing a key does not cut them off. After 2 seconds without steering it says which way you are going, "Travelling 170 degrees.", or by the clock face or compass points. How far ahead the beacon keeps can be set too (P6-T40 to P6-T44).
* Shape mode can be roamed: choose Roaming in the Listen group. The map stays still, and the arrow keys or the number pad's digits move a cursor about the screen. Each move plays a high tone on land and a low one off it, from where the cursor is, so you can follow an edge. The number pad needs Num Lock on (P6-T45).
* Roaming moves over the raster scan's own cells, 33 across and 21 down at first, both multiples of 3. It starts at the top left, Ctrl+Home and Ctrl+End go to the top left and bottom right, a side is silent, and a held key no longer clicks. You choose what you hear: more or less land, or land and silence. You also choose a beep for each move, or a sound that pulses by itself, faster near an edge. P in shape mode says the grid position. Canada's shape works again, and in very large countries no land falls between grid positions (P6-T46).
* Shape mode can trace the edge of an area in about 10 seconds: choose Tracing the edge in the Listen group and press Space. A tone goes clockwise from 12 o'clock, from the left or right for where the edge is across, and higher for further up, and each neighbour is named. Ctrl+Space pauses it, Space goes on, and Space while it goes stops it, back at its start. The speed can be set, and is the same at every scale. Closer in, only the edge in the grid cell in view is traced, in finer detail, and "No perimeter visible." is said when there is none. Page Down goes closer in to where the trace had reached, and it keeps sounding through a change of scale. Roaming is now just below the raster scan in the group (P6-T51, P6-T52, P6-T54 to P6-T57).
* In shape mode, moving past a side of the shape grid plays the Blocked sound in place of words (P6-T55).
* Isolate the current area is retired: shape mode does what it did, on the same key, Ctrl+I.
* Shape mode's scan lets you hear the shape. Down and Up play a row across the view as a sweep from left to right: a high tone over the area, a low tone outside it, and a click at its edge. Enter plays every row, top to bottom, and W says the row in words. The number of rows is set in the Sound tab of Settings (P6-T27).
* Shape mode's view can be changed. V turns it so the long side of the area lies across the screen. O sets how thick the edge is, from 0, no edge, to 5. The foreground, the edge and the background each have a colour and a brightness; T opens them all in one dialog. All are in a new View group in the Information panel, each opening with OK and Cancel, and they are kept for next time (P6-T28, P6-T76, P6-T77).
* In the browser version, shape mode now works on very large countries, such as Canada, whose measures failed to be worked out there.
* At, On and Near: Space and each step now start with what you are at, on or near, from what is drawn on the map. "At St Marys Church" at a point, "On the M3" on a road, railway or river, otherwise "Near Fletching", the most significant point or line within about a tenth of the map's width. It names villages, churches, roads and rivers, not only towns, and it changes with the scale and with the layers you switch on and off. A step says it only when it changes (P6-T21, DP315).
* P on a road, in network mode or after jumping to a road, says the road and the next junction each way: "On the M3. Junction 3, 1.2 kilometres east. Junction 2, 3 kilometres west." (P6-T22, DP315).
* The Information panel's Nearby group is quicker in a pack with street detail (P6-T21d).
* P says where you are within an area: "3.2 kilometres north-west of the centre of Jefferson County. Nearest edge 80 metres north." Near the centre it says "At the centre of", and outside the area, "Outside" (P6-T10, DP314).
* Reference areas: Shift+R adds the area you are in to a list of areas you know, and Details then compares the size of each area with the nearest of them: "About a quarter of Hampshire." Ctrl+Shift+R opens the list, where you can remove them; Alt+Shift+R in a browser on Windows (P6-T12, DP311).
* Details says an area's named centre and admin centre, from OpenStreetMap, with how far and which way each is: "Admin centre: Winchester, 400 metres north-west." The new packs all have them (P6-T13, DP313).
* An area's centre follows one rule everywhere: the middle of its largest part, or where that is outside the area its named or admin centre. An area with neither inside it keeps its middle, so Enter can take you just outside it (P6-T13, DP313).
* Details gives an area's width and height after its size: "About 86 kilometres east to west and 75 kilometres north to south." (P6-T11, DP312).
* The pack manager is now on Ctrl+Shift+P, as P is taken. In a browser on Windows it is Alt+Shift+P, as Firefox keeps Ctrl+Shift+P for a private window.

## Version 2026.1.1, quicker search (18 December 2026)

* Search in a pack with street detail is much quicker. TobyMap now reads only the names that have the rarest word you typed, so "spring road" in England reads the names with "spring", not the nearly a million with "road". A misspelt word, such as "sping road", still finds Spring Road (P5-T13aw).
* The England, Louisville and San Diego packs were built again with the word list this needs. The World pack does not need it yet, and is searched as before.
* Version 2026.1.0 can still search the new packs, the slower way.

## Version 2026.1.0, the first public release (17 December 2026)

This is the first version of TobyMap published on GitHub. It holds everything from Phases 1 to 5. Versions are now numbered by year: 2026.1.0 is the first release of 2026.

### Getting it

* TobyMap-2026.1.0-setup.exe installs TobyMap for Windows, with a Start menu entry.
* TobyMap-2026.1.0-portable.zip is the same program, to unzip and run from any folder.
* Neither holds a map. When TobyMap starts with no pack, it offers to download the World pack. Press P at any time to open the pack manager, where packs can be installed, updated and removed.

### The packs

Each pack has its own GitHub release, named "Map pack:" and the place, so you download only the ones you want.

* World, 1,156 MB: countries and their divisions, seas, rivers, lakes, motorways and main railways, cities and towns, for the whole world. Everyone needs it.
* England, 1,746 MB, optional: every street, path, park, point of interest and administrative level in England, with the road, river and border network. It works with the World pack: inside England you hear its detail, and outside it the world's.

### What is in it, since Phase 2

* Phase 3: Details and Wikipedia, hierarchy mode, the world tree and browsing by category, disputed and unclaimed areas, names in other languages, and more controls for sighted users.
* Phase 4: regional packs with street detail, opened together with the World pack; the pack manager; bookmarks, bookmark lists and measuring from a bookmark; territorial waters; corrections by rule; and the Information panel's groups, such as Contained by, Overlapping and Passed over.
* Phase 5: network mode, on N, moving junction to junction along roads, rivers, the coast and borders, with roundabouts, dual carriageways and motorway exits; stopping at bus stops, crossings, bridges and other points of interest; following a river to the sea; distance along a road; driving, with Ctrl+Up, its hum and clicks; and quicker search.

## Version 0.1.0, Phase 2: orientation, layers and sound (for your acceptance)

This version adds turning and facing, going to places and back, layers, the sound in space with the Alba voice, the beacon, the verbosity presets, and themes and names on the map for sighted users. The detail of each task is in docs/plan/phase-2.md.

### What changed

* Three orientations, with O: north-fixed, cardinal facing and free facing. In the facing orientations, Left and Right turn, Shift with them 90 degrees, and Ctrl with them a fine turn in free facing. Ctrl+B types a bearing. Steps carry on over both poles, and say so (NAV-3, NAV-11, NAV-12).
* In the facing orientations, Nearby says directions relative to the way you face, such as "ahead right" (NAV-12).
* Ctrl+G goes to typed coordinates, in many forms, including D, M and S for degrees, minutes and seconds. One number sets the latitude, and a comma then a number the longitude, keeping the other. A direction then degrees, such as "north 5" or "s 2 e 3", moves by that much. Alt+Comma and Alt+Full stop go back and forward through the places you jumped from, with their zoom and step (NAV-8, NAV-10).
* Enter on an entry of the announcement history goes back to where it was said (DP141).
* The layers list, Ctrl+Shift+L, switches layers on and off; a layer that is off is gone from what you hear and see. Each layer has a zoom range and a smallest size (SCP-6, SCP-7, NAV-13).
* Crossed and passed, in the Information panel, lists what the last move went over, with a soft earcon (ANN-2).
* Shift and a number go to the Information panel's groups: Shift+1 Within, Shift+2 Nearby, Shift+3 Crossed and passed, with one more number for each group added later (INF-10, DP109).
* Holding an arrow key gives even clicks, whatever the map is doing (DP140).
* Sound in space: Space on an item of the Information panel plays its sound from its direction (for Within, from the centre of the area), then its name in the Alba voice from the same place. Sounds behind you are lower in pitch. Stereo, or HRTF for headphones (SON-1, SON-2, SON-3, DP143).
* B switches on the orientation beacon, a soft low whump from the North Pole. On the desktop it keeps an even beat, however busy the map is (SON-10).
* On the desktop, the earcons play through the same sound player as everything else, as in the web version, so the tick no longer has a swish (SON-7).
* The lines of latitude and longitude and the special lines are layers, off at first, with crossing sounds, including yours for the prime meridian and the equator (DAT-13).
* Every earcon has its own switch and your own file, and there is an earcon volume. In the web version your own files are kept in the browser (SON-6, SON-7, SON-8, DP123).
* How much is said: terse, normal and detailed, with A on the map, and four switches in the new Speech tab of Settings (ACC-5, DP144).
* For sighted and partially sighted users: four themes, with T and Shift+T; the map display setting; Isolate, Ctrl+I; names on the map with a label size; heading-up; and magnifiers follow the map centre (VIS-2, VIS-3, VIS-5, ACC-8).

### Differences between the desktop and the web version (PLT-3)

* Spatial labels: on the desktop, each label goes to your Braille display without being spoken. A browser cannot do that, so in the web version a label reaches the screen reader, and Braille, only when "Speak spatial labels through screen reader" is on, in Settings, Sound. If you use Braille in the web version, switch it on (DP151).
* The spatial voice takes about 60 milliseconds to start a label on the desktop, and in the web version about a fifth of a second for a short name and half a second for a name with its distance (DP150).
* The first visit to the web version reloads the page once, to let the voice use four threads.
* Magnifiers: on the desktop, the map holds an invisible text cursor at its centre. In the web version, the map's focus point is at its centre; how far a magnifier follows it depends on the browser.

### Known problems

* The world pack needs its writing stage run again, about 26 minutes, to hold the layer settings made since it was built: your crossing sounds for the prime meridian and the equator, and the layers' zoom ranges.
* Whether magnifiers follow the map centre has been tested only by the automatic tests, not with Windows Magnifier itself.

## Version 0.0.9, Phase 1: the walking skeleton (accepted, not released)

This is the first version you step around the world with. You accepted Phase 1 on 5 November 2026 and chose not to publish it. The first release is asked about again at the end of Phase 2 (DP110), and it will carry these notes with Phase 2's.

### What changed

* You start at a place and step north, south, east and west with the arrow keys. Each step is announced by the smallest area you are in and the larger areas that changed, or ticks if nothing changed (ANN-1).
* Stepping crosses the 180 degree line and is blocked at the poles with a sound and no speech (NAV-1).
* Page Up and Page Down change the zoom, and Shift with them changes the step; only the one that changed is said. "Link step to zoom" is in the Map menu.
* Space says where you are, C the coordinates, H the heading, V the size of the visible map. The coordinates have only the decimal places the step needs, or always all of them, as you choose in Settings.
* Ctrl+Space repeats the last announcement, and Ctrl+Shift+Space lists the history, at least the last 50.
* F1 lists the commands for the region you are in. Shift+F1 is the key describer. F2, F3 and F4 go to the map, the Information panel and Details from anywhere. F3 returns to the item you last had.
* The Information panel has Within (the areas you are in, smallest first) and Nearby (the nearest points of the areas around you, with distance and direction).
* Ctrl+comma opens Settings: units, direction format, coordinate format, movement, sound and display, and your own keys. A key already in use is refused, naming the command that has it. Keys that are a symbol are said as a word, such as Ctrl+Comma. In the web version, Settings has a tab for each group, as on the desktop.
* Ctrl+M mutes the application's own sounds.
* Holding an arrow key moves you without speech; when you let go only the final place is spoken (ANN-3).
* Copying the coordinates was left out, as you asked (DP113).
* Help, Copy diagnostics puts the last five minutes of what the application did, with times, on the clipboard.

### What was tested, and with what

Automatic tests: Python on Windows (and macOS in continuous integration), browser tests in Chromium and Firefox, an installer self-test in continuous integration.

Not tested by me, because it needs your ears and screen reader: NVDA on the desktop and in Firefox and Chrome, the Braille display, and how the tick and blocked sounds feel. Those are the checklists in docs/checklists/phase-1-desktop.md and phase-1-web.md, which you passed on 5 November 2026 with version 0.0.9.

### Differences between the desktop and the web version (PLT-3)

* The desktop opens the map pack from your TobyMap folder in the application data folder. The web version downloads it once into the browser's private storage, announcing progress at most every 10 seconds.
* Braille-only messages need NVDA on the desktop. In a browser the screen reader shows speech in Braille as well.
* Your own sound files for the tick and blocked sounds work on the desktop. The web version plays the default sounds.
* The menu bar is reached with Alt on the desktop and with Ctrl+Alt+M in a browser.
* Settings are kept in a file on the desktop and in the browser's own storage on the web, and can be exported and imported in both.

### Known problems

See docs/plan/phase-1-report.md.
