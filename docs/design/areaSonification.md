# Sonification of Areas 

Version 1 
21st December 2026 12:07 

This document describes a small test application for quickly exploring how sonification may aid blind users to understand the physical shape of countries and polygons.
The intention is to have a rapid turnaround of development and testing between Claude and the product owner  \(PO) to develop ideas and work out what works in practice.
Once complete  the agreed features are to be moved into the Shape Discovery feature of TobyMap  currently mapped to the keystroke control+I.

# Current Thoughts

Providing a series of numbers such as solidity turn out to be of little value in helping a blind user understand a shape.  Sonification is expected to provide a more intuitive grasp of a shape.

# Challenges

Countries can range in complexity.

* Chad. A one polygon basic shape
* United States. One large country mass but with Hawaii and Alaska giving problematic outliers.
* Italy with two holes of San Marino and Vatican City.
* Greece. Large mainland but also with a large number of significant islands and a host of small islands.
* Fiji. Several major islands where the centroid of the whole is outside of all the islands.
* Micronesia which is a string of small islands over a large distance.
* The UK, with the mainland, Northern Ireland, and then 18,000 smaller to tiny islands and rocks.
* France, with overseas territories across the globe.

A way needs to be found to allow the user to understand the country as a whole, and then focus in on specific regions if needed.  And also  to understand clusters of small islands.

# Ideas

This rapid development prototype could:

1. Display the whole country as large as possible within a maximized window 
2. Use high contrast colours to aid users with partial vision e.g. Dark blue background, yellow foreground.
3. Provide a manual raster scan. With each press of the up and arrow keys, a audio raster scan goes left to right.  A low sound is made when not in the shape, and a high pitched noise when in the shape.  Panning of the sound tracks the raster scan.
4. An auto raster scan.  Same as manual, but the scan is quicker and goes from top to bottom without the need for the user to do anything.
5. A drive around the perimeter.  Works for a single polygon.  Drive around the perimeter with a beacon always pulsing from the north.  As the drive turns corners the beacon will change where it sounds from using panning and reducing the pitch slightly when behind.
6. Enhanced drive with two beacons.  Beacons Alternating between the north and south poles. Or what about due east and due west?
7. User can move a cursor around the screen with a repeating beep sound that pans left and right with position on screen, and has a higher pitch nearer top.  But drops an octave when not within the shape.  Possibly have the beep pulsing and the pulse rate be faster nearer the edge.  will help user move down a penninsula.

## Where each idea stands (22 December 2026)

Everything built is in TobyMap's shape mode, Ctrl+I. The exact words and keys are in the user experience description, section 11.3.

* Ideas 1 and 2, the whole country as large as possible, in high contrast colours: built. See "The view and its colours".
* Ideas 3 and 4, the raster scan, by hand and automatic: built. See "The raster scan".
* Ideas 5 and 6, the drive round the perimeter, with one beacon or more: built. See "The drive around the perimeter".
* Following a beacon, steering with Left and Right: built, and not in the first list of ideas. See "Following a beacon round the edge".
* Tracing the edge, the perimeter heard by the scan's pan and pitch: built, and not in the first list of ideas. See "Tracing the edge".
* Idea 7, a cursor moved around the screen: built as Roaming, with a sound for each move, or pulses that go on and quicken near an edge. See "Roaming".
* Breaking up multipolygons: built. See "A chosen part is shown alone", "Parts by name and share" and "Scale, moving and the grid".
* Clusters of small islands: named groups of islands are built, in the Show group. The scan sounds higher the more land there is, so a speck of land differs from solid land, but clusters have no sound of their own.
* The current map view, and the mousepad: not built.

## Agreed: the raster scan (21 December 2026)

Built in TobyMap as P6-T27, and changed as P6-T31 and P6-T33 to P6-T36 after the PO tried it. "Raster scan" is the first choice in the Listen group.

### What you hear

* The land in view is cut into rows, 21 at first. The Listen group changes this, and the 33 columns, each from 6 to 60 and always a multiple of 3 (P6-T46, P6-T68).
* Each row is a sweep from left to right, over about a second and a half, with each sound coming from where it is across the view.
* Land is a high tone, outside is a low, quieter tone, and crossing the edge is a click.
* A row has 33 sounds. Each covers a cell, a 33rd of the row's width. A cell with any land in it sounds as land, so small islands are heard. The tone is higher the more of the cell is land, up to an octave.
* Lower rows sound a little lower, half an octave from the top row to the bottom row, so you hear how far down you are. The clicks keep one pitch.
* The rows cover only the land's extent, so none is spent on the space round it. Closer in, they cover the grid position's share of that extent, so the cells divide neatly by 3 (P6-T46).

### The keys

* Down and Up play the next row down and up. The first press plays the top row, on entering and at each new grid position.
* Space plays the row again.
* Ctrl+Home and Ctrl+End go to the top and bottom rows.
* Enter plays every row, top to bottom, in about 13 seconds for 21 rows.
* Space while a scan plays stops it (P6-T53). Ctrl+Space pauses, and Space goes on. While paused, Page Down goes closer in to the part of the view the scan had reached.
* W says the row in words: "Row 8 of 21: land from 25 to 50 percent across, and from 75 to 88 percent across."

## Agreed: the view and its colours (21 December 2026)

Built in TobyMap as P6-T26 and P6-T28.

* The shape fills the window, yellow on black at first. The foreground, the edge and the background each have a colour and a brightness, under "Colours and brightness" in the View group, or all together on T (P6-T76). Any colours may be chosen, however close together (P6-T77).
* H hides the Information panel, so the shape has the whole window.
* V turns the view so the long side lies across the screen, and the scan follows it.
* O sets the edge's thickness, from 0, no edge, to 5. It is in the View group too. The slice lines, on S, went at your request (P6-T76).

## Built, to be reviewed: the measures (21 December 2026)

Built in TobyMap as P6-T26, with seven measures. Two are left: Tall or wide, on 1, and Shape and outline, on 2. Each is a sentence in plain words, and opens in the panel to its numbers. You decided the ways of listening to the shape are much more useful than the other five: tapering, balance, parts, coast and border, and widest point (P6-T72, P6-T73).

# Breaking Multipolygons Up 

The raster scan sonification should give a good idea of how many parts there are. Chad will clearly be  one polygon.
Testing will have to show how the USA sounds.

If we listed every polygon in order of area, along with the percentage of the total area, the user could then either select an individual polygon  from the list, or set one polygon as the smallest to show.

Would this work for the USA where Hawaii is politically significant but is an archipeligo of small area.  Are there other islands which are larger than Hawaii but not politically significant.  

## Agreed: a chosen part is shown alone (21 December 2026)

Shape mode lets you choose the whole area, its largest part, or one part from a list of parts, largest first. Whatever is chosen is shown alone: it is the only land drawn, the only land the scan hears, and the only land measured. The view is fitted to it, Home fits it again, and the view moves only within it. The choice "the largest part and the parts near it" was removed, as it was of no clear value. Built in TobyMap as P6-T30. What is shown is chosen in the Show group of the Information panel (P6-T33).

## Agreed: parts by name and share (21 December 2026)

Each part is named after the island, region or county it is, when one is about its size: Alaska and Kodiak Island in the United States, Lewis and Skye in Scotland. The largest part with no such name is "the mainland". The Show group lists each by its name and its share of the whole area, "Kodiak Island, under 0.1 percent". Moving onto a part plays a tone from where it lies in what is shown: panned left for the west and right for the east, higher towards the north. Built as P6-T31, and moved from a Parts group of its own to the Show group in P6-T35.

The view fills the window with the land itself, and the scan rows cover only the land's extent, from its top to its bottom and from its left edge to its right.

Each level of the Show group lists its largest 25, then Run report, which lists them all (P6-T35).

Still open: only the largest 200 parts are named. Hawaii is not part of the United States' shape, because TobyMap keeps distant parts of a country, such as Hawaii, as areas of their own.

## Agreed: scale, moving and the grid (21 December 2026)

Built in TobyMap as P6-T32, with the grid dividing into thirds, as the PO chose. What was there before is kept below, for the record.

### What there was before P6-T32

* Page Down halves the width of the view and Page Up doubles it, keeping the same middle. It says "The view is 1,200 kilometres across."
* Page Up can go out to twice the scale that shows all of what is chosen. The closest is about 100 metres.
* Shift and an arrow move the view a quarter of its width. The middle of the view stays within what is chosen.
* Nothing says where in the shape the view is.
* The picture uses finer outlines as the scale gets smaller: the map's own levels of detail, then the exact outlines at 25 kilometres or less.
* The scan and the measures use one outline, read when shape mode opens, at about a thousandth of the shape's long side. That is about 5 kilometres for the United States, so the scan at a small scale is much coarser than the picture.

### Agreed

1. **Scale, not zoom.** Shape mode says "Scale 600 kilometres.", the same words and the same measure as the main map, in place of "The view is 1,200 kilometres across."
2. **No further out than the scale on arrival.** The largest scale is the one shape mode starts at, with the shape filling the window. Page Up there says that all of the shape is in view.
3. **The shape grid.** Each scale cuts the arrival view into a grid. At the arrival scale the grid is 1 by 1, the whole view. Each step down in scale makes a finer grid, and the view is always one grid position.
4. **Where you are is said as a grid position.** After each change of scale and each move: "Scale 600 kilometres. Position 2, 3 of 4 by 4." The first number counts across from the left, the second down from the top, so 1, 1 is the top left.
5. **Shift and an arrow move one whole grid position.** At the edge of the grid it does not move, and plays the Blocked sound (P6-T55; it said "The top of the grid." at first).
6. **Home** goes back to the arrival scale, grid 1 by 1. **C**, or choosing a part, starts a new grid fitted to what is now chosen.
7. **The scan follows the scale.** At each grid position the scan reads the outline at a detail to suit the scale, so what is heard is as fine as what is drawn.
8. **A turned view** (V): the grid is on the screen as drawn, so "the top" is the top of the screen, not north.

### Decided: thirds

* Each step divides the scale by 3, so the grids are 1 by 1, 3 by 3, 9 by 9, 27 by 27. Page Down keeps the middle and lands on the middle position: from 1 by 1 you are at position 2, 2 of 3 by 3. Page Up goes back to the grid position you are in. From 600 kilometres you reach about 100 metres in 8 steps.
* Halving was not chosen: halving and keeping the middle puts the view across the corner where four grid positions meet.

### Changed after trying it (P6-T33)

* Moving says only "2 across, 3 down."; a change of scale says "Scale 300 kilometres. Position 2 across and 3 down in grid 9 by 9." (the words as they are since P6-T34).
* End goes to the closest scale. The scan starts at the top row, and again at each new grid position; Ctrl+Home and Ctrl+End go to the top and bottom rows.
* The Show group is a tree: the area opens to its parts and its groups of islands, from the map's Island groups layer, each group to the groups and islands in it. Polygons are grouped by islands, not by administrative areas. C is removed. Hawaii will appear as the Hawaiian Islands, opening to each island, once the review of which land belongs in its country (below) puts it in the United States.

### As built (P6-T32)

* Each grid position's view has its middle where that position's middle lies in the view on arrival, and its scale is the scale on arrival divided by 3 for each step.
* The grid cuts up the land's box on arrival, not the window (P6-T46). In a very large area, such as Russia, the positions near the sides are shown at a slightly larger scale, so no land falls between two of them.
* Turning the view with V keeps the grid position, on the new grid of the turned view. When roaming, it goes to the position the cursor is in.
* At the scale on arrival the scan hears the outline the measures use. Closer in, wherever a pixel is finer than that outline, it reads the outline of what is in view at about a pixel, and keeps it for the grid position.

### For Claude Code, when building this

* Code: mapcore/shape/mode.py (ShapeMode: zoom, pan, fit; add the grid's level and position), mapcore/shape/commands.py (_shape_zoom, _shape_pan, _shape_fit_view, the scan's outline), mapcore/describe/templates.yaml (shape_mode: view, closest, widest, moved, edge), keys in mapcore/commands/keymaps/windows-desktop.yaml.
* The scan's finer outline: Store.outline(area, tolerance) reads a whole area's outline; at a small scale read only what is in view, at a tolerance of about a pixel, and keep it per grid position.
* Glossary first: "Shape grid" and "Grid position" are new words. "Grid square" already means something else, in the build.
* Tests first, in tests/mapcore/test_shape_mode.py; wording held there. Update the user experience description (section 11.3), the release notes, phase-6.md (a new task, P6-T32) and its ledger.

## Agreed: the drive around the perimeter (22 December 2026)

Built in TobyMap as P6-T37, from Ideas 5 and 6 and the PO's notes, and changed as P6-T38 and P6-T39 after the PO tried it.

### What the PO asked for

* The first group of the Information panel, Listen, chooses the raster scan or driving.
* The drive starts from 12 o'clock and goes clockwise. Ctrl+Home goes to 12 o'clock and Ctrl+End to 6 o'clock.
* Beacons can be on at any of north, east, south and west. Each has a sound of its own, which never stops during the drive.
* The speed was first set in kilometres an hour, and since P6-T43 as the time to go once round. The beacons and the speed are set in the Listen group.
* Space starts the drive. While it goes, Space stops it, back at its start, and Ctrl+Space pauses it, for Space to go on with (P6-T53; Space paused at first).
* Back at the starting point, the drive stops with a small fanfare.

### As built

* With Driving chosen, the Listen group also lists the four beacons, each on or off, and the time to go round. Enter switches a beacon, or opens the time. North is on at first. All are kept for next time, and a change while driving is heard within half a second.
* 12 o'clock is where a line due north from the middle of the part, its geometric centre, last meets the edge, and 6 o'clock the same due south. So 12 o'clock is not always the most northerly point, and 6 o'clock is not always half the distance round: TobyMap says how far round it is.
* The sounds: north a singing glass, east a soft wooden roll, south a deep throb, west a gentle reed. Each swells and shimmers slowly, so it is not one flat tone. Each has its own volume and file in the Earcons tab.
* The beacons are continuous (P6-T39). A pulse every 0.4 seconds left gaps in which a short turn was lost. With more than one on, they sound together.
* Ahead and behind: a beacon's pitch and brightness fall smoothly the further it is behind you, about nine semitones from straight ahead to straight behind. In stereo, ahead on the left and behind on the left come from the same place, and the PO took one for the other near Niger on Chad's drive.
* Once round takes 60 seconds at first, whatever the size of the shape. The time is set in seconds (P6-T43). As the drive starts, only the way it sets off is said, "Travelling 118 degrees." (P6-T44).
* There is no driving hum: it added little (P6-T40).
* The drive goes round one part, on its outer edge only. With more than one part shown, Space says "Choose one part in the Show group first."
* Where the edge changes, it says "Border with France." or "Coast."
* The edge followed suits the scale when the drive starts, so a closer scale hears more of the inlets, down to the outline the measures use. The map stays still.

* Sharp corners are not said or clicked, and the map stays still. The PO agreed to leave both so.

### Still to find out

* Whether more than one beacon is useful, now that each has its own sound.

## Agreed: following a beacon round the edge (22 December 2026)

Built in TobyMap as P6-T40, beside the drive above, and changed as P6-T41 to P6-T44 as the PO tried it. The PO judged it about 80 percent of the way there, and good enough to leave for now.

### What the PO asked for

* One beacon moves round the perimeter, and you steer a car after it, at the same speed, keeping the beacon in front of you.
* You start pointing the right way. When the beacon goes off to the right, hold Right to bring it back to the centre.
* Letting go of a key quickly goes back to straight ahead. Holding one quite quickly builds up to full lock, the tightest turn.
* The question it answers: does feeling how long a key is held give a feel for the shape?

### As built

* "Following a beacon" is the last choice in the Listen group. Space starts and stops, and Ctrl+Space pauses. From the Listen group, Space also moves you to the map, where Left and Right steer.
* Only one beacon sounds, a soft rushing chord of its own. It is continuous, and falls in pitch and brightness as it goes behind you, as the others do. There is no driving hum.
* The beacon keeps 3.5 seconds ahead of you: the distance you travel in that time. It is set in the Listen group, from 0 to 10 seconds in tenths (P6-T44). Shorter, a corner is heard later and more sharply; longer, sooner and more smoothly. At 0 you are on top of the beacon, and hear which way the edge goes from there. Under about 2 seconds the car's tightest turn is wider than the gap, so the simulated driver missed bends and had to come round again.
* Full lock turns 37.5 degrees a second, so a right angle takes about two and a half seconds. It was 75, and a tight turn was over too quickly to be felt (P6-T41). Full lock is reached in 0.4 seconds. Letting go is straight ahead again in 0.15 seconds. The other key takes over at once.
* The car goes at the beacon's speed, with one easing: it slows, to half at most, when it gets close behind the beacon, and speeds up, by half at most, when it falls back. At exactly the same speed, cutting a corner would overtake the beacon, and going wide would lose it for good. The beacon is also quieter the further back you fall.
* Once round takes 150 seconds at first, not 60, as there is steering to do. Each kind of drive keeps its own time, set in seconds from the Listen group: Up and Down change it by 10, or type a number (P6-T43).
* After 2 seconds without steering, it says which way you are going, once: "Travelling 170 degrees." It is said again after you next steer (P6-T43).
* The edge followed is smoother than the one Driving uses, as a car cannot follow every inlet. A closer scale follows more of them.
* The coast, borders, Ctrl+Home, Ctrl+End and the fanfare are as for Driving. The hours of the clock and the borders are said in the spatial voice (see "What is said on the way"). The lap ends when the beacon is back at the start.

### What is said on the way, in both kinds of drive (P6-T41)

* Crossing a line of the clock, out from the middle of the part, says the hour: "1 o'clock." It is the car that crosses, not the beacon. Every crossing is said, either way, so going back over a line says it again (P6-T42). Only the line you start from is left out, until you are clear of it.
* The hours, the borders and "Back at the start." are in TobyMap's own spatial voice, from half way to the left, so they are not where the beacon is (P6-T44; a fifth of the way in P6-T43). NVDA stops speaking at every key pressed, and TobyMap cannot change that, so words said by NVDA were lost while steering.
* Directions are said in degrees, by the clock face, or in 4, 8 or 16 compass points, chosen in the Listen group (P6-T44).
* One sentence is said at a time. The next waits until the one before it has ended, and nearly half a second more, so the voice never overlaps itself (P6-T44). The steering keys never stop them; any other key does.
* They still go to Braille, and to Repeat. If the spatial voice is missing, or sound is muted, NVDA says them.

### Left for later

* Whether how long a key is held gives a feel for the shape.
* Whether the turning, the speed and the beacon's distance ahead are right at first. The time to go round and the distance ahead can be set. A simulated driver kept near the beacon easily round Chad, Italy and Fiji's largest island, but Great Britain's narrow inlets took it behind the car now and then.
* The outline in words, side by side, such as "Side 1 of 5: straight, 940 kilometres, south-east", was turned down by the PO. Tracing the edge, below, came from it.

## Tracing the edge (22 December 2026)

Built in TobyMap as P6-T51, and changed as P6-T52 and P6-T54 to P6-T57 after the PO tried it. The PO says the pitch works really nicely, and on 23 December 2026 that this feature is done.

### What the PO asked for

* Once round the perimeter, clockwise from 12 o'clock, heard as the raster scan and Roaming are: pan for where the edge is across, and pitch for how high up it is.
* A circuit can be as short as about 10 seconds, and the time can be set.
* A continuous sound. Beeps were tried too, and dropped, as they were not much good.
* The neighbours are said, as in Driving. The way travelled is not.
* Roaming moves to just below the raster scan in the Listen group.
* Closer in, only the edge in the visible grid cell is traced. With none there, it says "No perimeter visible." (23 December 2026, P6-T54.)

### As built

* "Tracing the edge" is the third choice in the Listen group, after the raster scan and Roaming, and before Driving and Following a beacon.
* Space starts. While it goes, Space stops it and goes back to where it started, and Ctrl+Space pauses it, for Space to go on with. Ctrl+Home and Ctrl+End go to 12 and 6 o'clock. One part must be chosen, as for Driving.
* The speed is set as the seconds a circle filling the view would take, 10 at first, from 3 to 600 (P6-T55). The tone goes at that one speed at every scale, so a wiggly edge takes longer than a straight one. The circle is reckoned in the sound: from full left to full right, and from the lowest pitch to the highest. In a view that is not square it is therefore an oval that touches all four sides.
* The sound is one steady tone, at the scan's land pitch.
* The part's left and right edges are the full left and right of the sound. From its top to its bottom the pitch falls an octave and a half. The scan's rows fall half an octave, but there you count the rows as well; here the pitch is the only thing that says how far up you are.
* With the view turned by V, the edge is traced as drawn.
* Closer in, only the edge in the grid cell in view is traced (P6-T54):
  * The cell's left and right sides are the full left and right of the sound, and its top and bottom the highest and lowest pitch, as in the scan. So the same stretch of edge sounds larger the closer in you are.
  * It has the finer detail of the scale, read at about 4 pixels, where the scan reads at 1, so that it starts quickly (P6-T56).
  * The edge can leave the cell and come back. Each stretch is traced in turn, clockwise round the part, with a silence of about a fifth of a second before the next.
  * With no edge in the cell, Space, Ctrl+Home and Ctrl+End say "No perimeter visible."
  * Ctrl+Home goes to the start of the edge in view and Ctrl+End half way along it, as 12 and 6 o'clock may not be there.
  * Moving to another grid cell with Shift and an arrow stops the trace. Space starts one of what is now in view.
  * A change of scale follows the trace. Page Down goes to the grid cell of the place it had reached, End all the way in there, and Page Up and Home back out. The trace keeps sounding, on from that place; paused, it stays paused there (P6-T55 to P6-T57).
  * Holes in the part, such as San Marino in Italy, are not traced, as at the scale on arrival.
* A neighbour is said by its name alone, "Sudan.", and the sea is "Coast.", in the spatial voice. If a border is passed before there is time to say it, it is left out. A slower speed says more of them.
* The hours of the clock are not said, as twelve of them would fill the 10 seconds.
* It ends with the small fanfare and no words. The fanfare is at three quarters of its first volume, here and on the drives.

## Roaming (22 December 2026)

Built in TobyMap as P6-T45, from Idea 7 and the PO's notes. To be tried by the PO.

### What the PO asked for

* The map stays still. Left, Right, Up and Down move a cursor about the screen.
* On land, a panned and pitched sound plays. Off land, a much lower one plays. They are the raster scan's sounds for a cell that is all land and a cell with none.
* The number pad's digits move too: 7 north-west, 8 north, 9 north-east, 4 west, 6 east, 1 south-west, 2 south and 3 south-east.
* It is a raster scan by hand, where you control the position both across and down, so you can follow an edge.

### As built (P6-T45, changed as P6-T46 to P6-T50 after the PO tried it)

* "Roaming" is the second choice in the Listen group, after the raster scan (P6-T51). The cursor starts at the top left, and is drawn as a ring.
* It moves over the raster scan's own cells: 33 across and 21 down at first. Both are multiples of 3, so one cell becomes exactly 3 by 3 cells one step closer in. The Listen group changes both, for the scan and Roaming together, from 6 to 60 in threes (P6-T68).
* The cells cover the land's box, not the whole window. So the land reaches the top, bottom, left and right cells, however tall or wide the area is.
* A key held keeps moving, with no click between the sounds. It waits 0.2 seconds after the press, so a tap moves one cell, then makes 12 moves a second (P6-T47, P6-T48). "Speed" in the Listen group, with Roaming chosen (P6-T69), changes the rate, from 1 to 30.
* At a side nothing is said. A diagonal move slides along the side.
* Ctrl+Home goes to the top left and Ctrl+End to the bottom right, and says so.
* The sound comes from where the cell is across, and is a little higher towards the top, as in the scan.
* Page Down and End draw the grid position the cursor is in, filling the view, and the cursor stays at its exact place on the ground.
* Shift and an arrow show the next grid position and say it. If you were at the right side, Shift+Right puts you at the left side of the next one, so an edge can be followed on.
* P says the grid position and the size of the grid, "3 across, 1 down in grid 9 by 9.", whatever is chosen in the Listen group.
* The directions are on the screen as drawn. With the view turned by V, 8 is the top of the screen, not north.
* The number pad needs Num Lock on. With it off, NVDA uses those keys for itself. The number row still says the measures.

### The choices of sound

Two items under the Listen group's choices, while Roaming is chosen. Each opens with OK and Cancel.

* "What you hear" has three choices:
  * Higher for more land in the cell, low for none. This is the choice at first, and is what the raster scan plays.
  * Any land in the cell.
  * Land at the middle of the cell.
* Off the land, beeps and pulses all play the low sound, whichever is chosen. Trying to move past a side plays the Blocked sound, in place of the beep or of one pulse, once for each press, however long the key is held (P6-T49, P6-T50).
* "Sound" has two choices:
  * A beep for each move. This is the choice at first. Space plays it again.
  * Pulses, faster near an edge. They start at the first move and go on by themselves. Space stops and starts them, and Ctrl+Space pauses.
* The pulses are 0.45 seconds apart away from any edge. Within 15 percent of the longer side of the land's box they quicken, to 0.12 seconds apart on the edge itself. Only edges in view count, and distance is on the screen, so going closer in spreads the change out.

### To judge by ear

* Whether 33 by 21 cells is too coarse or too fine.
* Whether the wait of 0.2 seconds and 12 moves a second suit both one cell at a time and crossing the shape.
* The speed of the pulses, and how far from the edge they start to quicken.

## Proposed: a "Currently visible" group (22 December 2026)

* Under the Show group, a group "Currently visible" lists the parts and groups of islands wholly or partly in the current grid position, largest first. Each says how much of it is in view: "Skye, all in view", "Great Britain, partly in view".
* It changes as the grid position or the scale changes. Enter shows that one alone, as in the Show group.
* It would also help choose the one part to drive round.

## Turned down: subdivisions in the raster scan (22 December 2026)

The PO answered no on 29 December 2026: the raster scan does not make a softer click when it crosses into another subdivision. Do not build it or ask again. Nothing was built. What was suggested is kept below as a record.

* Every sound so far tells you about the outline. This one tells you how the inside is divided.
* As a row sweeps across France, a new, softer click plays each time it crosses from one region into the next. The click at the country's own edge stays as it is. You would hear how many regions a row crosses, whether they are wide or narrow, and where they are crowded together.
* It is a choice in the Listen group, so the plain scan stays as it is.
* Only the first level down is used, such as France's regions and not its departments, or England's counties, so that a country with many small divisions is not a rattle of clicks.
* A later step, if it works: the spatial voice says each subdivision's name as the scan enters it. That needs a slower sweep, as a row takes only about a second and a half.

## Option to look into: internal features (22 December 2026)

The idea: give some idea of how the current shape is divided up inside, or where features are within it. Ways it might be done, to look into one at a time:

* **Subdivisions in the panel.** The areas one level down, such as England's counties or a country's regions, listed with their share of the shape. Each plays a tone from where it lies, as the Show group's items do. Enter shows one alone.
* **Subdivisions in the scan.** Turned down by the PO, 29 December 2026. A different click where a row crosses a line between subdivisions, so you hear how the land is cut up, as well as where its edge is.
* **Names in the scan.** The spatial voice says each subdivision's name as the scan first enters it, from where it is across the row.
* **Features as tones.** Towns, lakes, mountains and rivers inside the shape, each played as its layer's own sound from where it lies in the view, one after another, largest or most important first.
* **A chosen layer.** You choose which layer to hear inside the shape (subdivisions, towns, water), so it is never too busy.

## Order suggested for what is left (23 December 2026)

Suggested by Claude Code when the PO asked what other sonification there is to add. Nothing here is agreed or built.

1. Subdivisions in the raster scan: turned down by the PO, 29 December 2026.
2. A different sound where a scan cell holds many small islands. See "Coping With Clusters Of Small Islands".
3. Features as tones: towns, lakes, mountains and rivers inside the shape, from "internal features" above.
4. The current map view scanned, such as the whole Mediterranean. See "Current Map View".
5. The mousepad, starting with a small trial, as laptops and browsers handle mousepads differently. See "Mousepad".

The "Currently visible" group is not a sound, but would help with all of these.

## To do

* An exhaustive review of which land belongs inside its country's area (DP335). Decided so far: Hawaii is part of the United States, so its shape includes it; France's overseas departments, such as French Guiana, stay countries of their own, as most people understand them. The tools stay the same: the distant parts rule, the country units list and the territories list, applied place by place as the review decides. Already found: Greece's Aegean islands are kept apart from Greece, as the rule counts them as Asia. Answered on 23 December 2026 in docs/plan/dp335-country-land-review.md, and built as P6-T58; the World pack has still to be built again.

# Coping With Clusters Of Small Islands 
 
The raster scan could perhaps change the high pitched noise when covering an area containing lots of small bits of land.  Maybe some white noise?  Or tinkles?

Do we have the information on clusters of islands having one name?  Spain comes to mind where the Baliaric Islands  form something useful

# Current Map View

Might be useful to feed this sonification tool with the current view from the map.  For example,   a view of the meditteranean would give the user a chance to hear the larger context of countries around it.
Could areas being passed over by the raster scan also be announced with a spatial voice?  It might be easier to do this prototyping within TobyMap as otherwise there will be too much code to port over.

# Mousepad 

My laptop has a mousepad.  A section just below the spacebar where a user can move their finger around to move the mouse cursor.  It is roughly the dimensions of a screen.

Could this be used in the same way as  feature 7, so if the finger position is translated to a position on the screen, then a beep noise is made of the right pan value and pitch which depends on nearness to the top.

# Claude Input

Having read this document, the intention is for this document to evolve as we discuss details.  In a discussion, I want to focus on one feature at a time, not go through a large list of design decisions.

Based on our discussion, you can update this document to reflect our discussion but you don't need to keep a log of everything.  This document will end up being the definition of what to implement in TobyMap proper.