# P5-T2t: how quickly network mode answers

A walk of 200 moves from junction to junction on the Hampshire and Isle of Wight pack, on the desktop and in Chromium and Firefox, timed from each key press to the first word. 11 December 2026. Opus.

## 1. In short

* The desktop meets NFR-1 easily. Of 200 moves, all 200 took under 150 milliseconds to the first word. The median was 15 milliseconds and the 95th percentile 24.
* Both browsers meet NFR-1 for moves too. Chromium: all 200 under 150 milliseconds, median 32, 95th percentile 39. Firefox: 199 of 200 under 150, median 47, 95th percentile 77.
* Choosing a road with Right or Left is answered at once, but the spatial voice then has to make the words. On the desktop that takes a median of 257 milliseconds. In the browsers the words of a chosen road are heard later: a median of 589 milliseconds in Chromium and 739 in Firefox, up to about 2.5 seconds. That is the slowest thing in network mode, and is left for P7-T4a.
* The walk found a fault in the map's drawing. A park near Swaythling, Southampton, has an outline that crosses itself, and the drawing failed on it, so the map was not redrawn at some places. While the drawing kept failing, moves were also slower. This is fixed: such a shape is now repaired as it is drawn.
* England could not be timed. England's pack was built on 5 December, before the network existed. It is timed after P5-T1la and P5-T1m, with the same tools.

## 2. How the walk is made

* The start is where Spring Road meets Chessel Avenue in Southampton, at Scale 1 kilometre. You are put on the nearest road, Manor Farm Road, as Enter on it in Nearby would, and N enters network mode.
* At each junction, Right is pressed once or twice, then Up. Whether it is once or twice is chosen at random, but the same on every run and in every version, so all three make the same walk. Sometimes this chooses the way you came, so the walk goes back.
* Each key is timed from the key press to the first word given to the screen reader, or to the spatial voice.
* After each Up the walk waits half a second, and after each Right 150 milliseconds and until the spatial voice's words are made. This is as someone listening would, so the map is drawn between keys as it is in use.
* The desktop window is made off the screen, with no sound device and no speech. The spatial voice is the real one, Piper, so the time it takes to make its words is measured.
* The tools: tools/time_network.py with --desktop, and tools/time_network_web.py. Without --desktop, time_network.py still times the network's own reading, as it did for P5-T2a.

## 3. The desktop

* N, entering network mode: 4 milliseconds to the first word.
* Up, to the next junction, 200 moves: median 15 milliseconds, 95th percentile 24, slowest 52. All 200 under 150 milliseconds, so NFR-1 is met.
* Right, choosing a road: the words are given to the spatial voice within a median of 2 milliseconds, 95th percentile 3.5.
* The spatial voice, from being asked to its words ready to play, for the last 200 of them: median 257 milliseconds, 95th percentile 421, slowest 679. This is Piper making the words, on a thread of its own. It never holds up a key.
* Reading the network itself is a small part of a move: under 1 millisecond for a move, and 3 to 7 milliseconds for the nearest road to a point.

### 3.1 Where a move's time goes

Profiled in the core alone, with no window, a move's time is mostly not the network:

* about half finding the lines crossed on the way, for their sounds;
* about a third working out which areas you have come into, to say them;
* the network itself, the junction's words and the rest, the remainder.

There is room to make moves quicker, but there is no need for NFR-1 on the desktop. It is left for P7-T4a, with the browsers.

## 4. The browsers

The same walk ended at the same junction, Beechwood Gardens, on the desktop and in both browsers, so all three made the same 200 moves. In the browsers the time to the first word for Right runs until the spatial voice's words are made and start to play, as the page records the voice only then.

### 4.1 Chromium

* N: 46 milliseconds to the first word.
* Up, 200 moves: median 32 milliseconds, 95th percentile 39, slowest 63. All 200 under 150 milliseconds: NFR-1 is met.
* Right, a road chosen, to its words in the spatial voice: median 589 milliseconds, 95th percentile 942, slowest 2,489.

### 4.2 Firefox

* N: 67 milliseconds to the first word.
* Up, 200 moves: median 47 milliseconds, 95th percentile 77, slowest 156. 199 of 200 under 150 milliseconds: NFR-1 is met.
* Right, a road chosen, to its words in the spatial voice: median 739 milliseconds, 95th percentile 1,304, slowest 2,428.
* Some Python tests ran on the laptop during part of the Firefox walk, so its slowest times may be a little high.

### 4.3 What this means

* A move in network mode is quick in the browsers, unlike a step on the map at Scale 25 kilometres, which is still over a second. A move reads only the network, not the map's shapes.
* The slow part is the spatial voice, which makes its words in the browser with Piper. Choosing a road gives a short tone at once, then the words after about two thirds of a second. With the voice switched off, the words go to the screen reader and are immediate. P7-T4a should look at the voice in the browsers.

## 5. The fault found in the drawing

* The map of the walk's area holds a park near Swaythling whose outline crosses itself near 50.9476 north, 1.3805 west. GEOS, which cuts shapes to the view, throws an error on such a shape for some views. The drawing cuts shapes 2,000 at a time, so this one shape lost the whole drawing.
* Before the fix, two desktop walks of 200 moves without pauses gave a 95th percentile of 152 milliseconds, and 188 of 200 moves (94%) under 150, so NFR-1 was not met. After it, two walks gave 71 and 73 milliseconds, and all 200 moves under 150.
* The fix: mapcore/geo/clip.py cuts shapes to a rectangle and never fails. When GEOS throws on a group of shapes, they are cut one by one, and a shape that still fails is repaired with make_valid and cut again. The drawing, the names on the map and the search for what is in view all use it. Tests: tests/mapcore/test_clip.py, with a made-up shape on which GEOS fails in the same way.
* The pack itself was not changed. Shapes like this should be repaired when a pack is built; that is noted for the build's quality checks rather than done here.

## 6. England

England's pack on disk was built on 5 December, without a network, so it could not be walked. When P5-T1la and P5-T1m are done, run:

* .venv\Scripts\python.exe tools\time_network.py <england pack> --desktop --at lat,lon
* .venv\Scripts\python.exe tools\time_network_web.py <england pack> --road <a road near that point>

England's network records are larger, so the first moves into each part of the map will read more. The moves within it should be much the same as Hampshire's, as a move reads only the network near you.
