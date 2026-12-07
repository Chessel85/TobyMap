# Road roaming: the user experience

Folded in, 7 December 2026: this draft and your notes on it are now part of the user experience description, sections 5.5 and 5.6 (version 0.45), with the decisions listed in docs/plan/phase-5.md under "What your notes changed". This file is kept as the record of your notes; the user experience description is the authority, and this file is no longer updated (P5-T0d).

Version 0.1, 6 December 2026. A first draft for Phase 5, for the product owner (PO) to read and answer. The questions it raises are discussion points DP260 to DP273, and each section names the ones that touch it. Where a point is still open, this document describes the suggested answer, so it reads as a whole; the answer you give wins.

Examples of what you hear are written as quoted speech. Street names, distances and directions in the examples are made up for illustration, apart from your own example from DP11: Spring Road, Chessel Avenue and West End Road.

## 1. What road roaming is

Road roaming is travelling along the road network from one junction to the next. At each junction you hear the roads leading away, choose one, and go along it to the next junction, where you hear the choices again.
> road roaming and network mode are the same thing.  network mode is more generic as it applies to any network e.g. Rivers, footpaths, borders, coastline.

It is network mode (NAV-5) used on roads. Network mode already has an agreed design, in section 5.5 of the user experience description, and this document adds the detail that roads need. What is already agreed:

* A line is a simple network, so roads, paths, railways, rivers, coastlines and borders all work the same way (UXReview, NAV-7 merged into NAV-5).
* Entering network mode moves you to the nearest junction, or the nearest point on the nearest road, and says how far you moved.
> Change this to be the user has to be on a network before can go into network mode. e.g. search for a road. Or for a border, if I'm told that West Sussex is 23 miles to the east, and I hit enter on it, this takes me to the nearest point of W Sussex and I'm on the border.  At this point I can enter network mode.
* Left and Right choose a road leading away. Up goes along it. Down goes back the way you came.
> note that pressing back rotates the user so they are facing in the direction they travel.
> Using alt comma to move to previous location should preserve the orientation the user had when previously at that junction.  so this info will need storing.
* How a direction is said follows the orientation: compass words in north-fixed, words from the way you face in cardinal and free facing (DP41).
> I'm changing this.  Need a new setting called Network mode directions, with two values of absolute and relative.  The units used are as per settings / units.
* Travel stops at the first of: the next junction, the next stop point if stopping is on, or the step distance (DP68).
> not sure about step distance but go with it for now.
* Bends, and places where only the name changes, are not junctions.
* Shift+Left and Shift+Right turn by the large amount, Ctrl+Left and Ctrl+Right by the fine amount, because Left and Right are busy choosing roads (DP69).
> Changing this.  Going into network mode  puts the user into free orientation mode. But the orientation is governed by the network so there is no shift + arrow key option.
* Driving follows the road through bends and stops at the next junction where there is a choice (NAV-14).
* Stopping at points of interest along a road, such as a bus stop, is a setting (NAV-6).

The aim, from DP8: at street scale, TobyMap helps you get to know a place before you visit it. Road roaming is how you learn the order of the streets, which side a turning is on, and how far apart they are.

## 2. Words used

These words are added to the glossary with this document.

* Junction: in network mode, a point where you have a choice: three or more roads meet, or a road ends.
* Link: in network mode, the stretch of one road between two junctions. Not the same as an unnamed link, which is a road with no name or number, such as a slip road.
* Dead end: a junction where a road ends and the only way on is back.
* Road roaming: network mode on the roads, or on the roads and paths.

## 3. A walk round the block

This is how a short walk sounds in free facing, with the step larger than the distance between junctions, so each Up goes junction to junction.

You are on West End Road and press the network mode key (DP260).
> you really have to be on the network to enter network mode.  Do this by selecting the feature from the information panel.

* You hear: "Network mode, roads. Moved 35 metres to the junction of Spring Road, Chessel Avenue and West End Road. 4 ways. Facing north-east."
> You hear the name of the feature you are on and either a description of how far it is to the next junction and its direction, or the details of the intersection.
> TobyMap needs to decide what orientation to give the user when they enter network mode.  Suggest pointing them towards the nearest junction. They can rotate 180 by pressing left or right if  not at an intersection.

The road most nearly ahead is chosen for you (DP263). You press Right to hear each of the others.
> When the user presses up arrow, it goes to the next intersection.  The default forward move is, in priority order:
1. The link with the same name as the one just traversed.
2. The one nearest to straightahead. If there is nothing straightahead plus or minus 30 degrees, then there is no default and pressing up arrow gives the blocked earcon.
> OSM stores ways as a series of segments.  I am assuming these segments are available to TobyMap so an accurate orientation can be calculated when arriving at an intersection. e.g. a road could start out moving east, bend round to the north, and then arrive at an t-junction.  The user must be told they are facing north with options to go east or west.  
 
* Right: "Right, Chessel Avenue, 220 metres, to Westfield Road."
* Right: "Back, West End Road, the way you came, 400 metres, to Townhill Way."
* Right: "Left, West End Road, 180 metres, to Moorgreen Road."
* Right: "Ahead slightly left, Spring Road, 140 metres, to Catherines Close."
> if the next intersection has more than one road:
> "Left, West End Road, 180 metres, to intersection of Moorgreen Road. and Peter Crescent".

You press Up and travel along Spring Road.

* You hear: "Junction of Spring Road and Catherines Close. 3 ways. Catherines Close on the right."
> Want: Spring Road continues at 10 degrees.  St Catherines Close is at 90 degrees."
> Though a more natural vocab would be "Spring Road continues ahead and St Catherines Close is to the right."  Other language could include things like "slight left", "sharp left" but these would need defining.
* Spring Road, going on ahead, is chosen for you, so pressing Up again keeps you on Spring Road.

You press Right, then Up, to go down Catherines Close.

* Right: "Right, Catherines Close, 90 metres, dead end."
* Up: "Dead end. Catherines Close ends here. 1 way, back."

## 4. Starting and stopping

### 4.1 Entering

* A key enters network mode, and the same key again changes the network type: roads, roads and paths, railways, waterways, coastline, borders, lines of latitude and longitude (DP260). The design says 3, from the old idea of keys 1 to 4 for the movement modes, but that idea was never built: M switches between stepping and hierarchy. The suggestion is N.
> N is fine but all it does is take you in and out of network mode. 
> Going into network mode changes to free orientation and TobyMap selects the direction on the link at that point heading to the nearest intersection.
> Coming out of network mode reverts the user to the orientation mode they were in before. If the mode was free orientation mode, the user's orientation is not changed.

* You move to the nearest junction if one is within 50 metres, otherwise to the nearest point on the nearest road. The distance is said: "Moved 35 metres to the junction of Spring Road, Chessel Avenue and West End Road."
> this is superseded.
* If you land part way along a road, you hear where: "Spring Road, 60 metres from Catherines Close, 80 metres from West End Road. 2 ways."
* If no road of that type is within the map window: "No roads near here." and you stay in the mode you were in.
* Which way you face is not changed, except in free facing, where you face along the road, the way that is nearer to how you faced before.
> superseded.

### 4.2 Leaving

* M goes back to stepping mode, as it does from hierarchy mode. You stay where you are.
* A search, a bookmark or Ctrl+G leaves network mode for stepping mode, and says so, as the place you jump to may not be on a road. (An alternative, for later: stay in network mode and move to the nearest junction there.)

## 5. At a junction

### 5.1 What you hear on arrival

In this order, each part only when there is something to say:

1. What the junction is: "Junction of Spring Road and Catherines Close", "Crossroads of High Street and Station Road", "Roundabout, 4 exits" (DP267), or "Dead end".
2. How many ways: "3 ways". A dead end says "1 way, back".
3. At normal verbosity and above, the new road or roads, with their side: "Catherines Close on the right."
4. Anything that changed on the way, as after a step: a new area, such as "Townhill Park", a river or railway crossed, such as "Over the River Itchen", and points of interest passed, which go into the Passed over list (DP265).
5. A change of facing, only when it changed by more than the small amount, and only in free facing at detailed verbosity, as for steps.

### 5.2 The roads leading away

Each road leading away is one choice. Left and Right go round them.

* Right goes to the next road clockwise, and Left to the next anticlockwise, so the order matches what is to your left and right. After the last, it goes round again (DP263).
* On arrival, the road chosen for you is the one that carries on the road you came along. If none does, it is the one most nearly ahead. So pressing Up again and again follows a road for as long as it goes (DP263).
* Shift+Space repeats the last thing said, so the chosen road can be heard again. Space is still "where am I" (section 9).
* The road you came along is in the round too, said as "Back, Spring Road, the way you came".
> when moving through the options at an intersection,  there is an actual rotation time and this allows any beacon sounding to move smoothly round to its new location.  the turning time is the same independent of angle to turn.  make the turn time configurable in settings and start with a value of something like 0.25seconds.

### 5.3 How each road is said

In this order: its direction, its name, its length to the next junction, and where it leads.

* "Ahead slightly left, Spring Road, 140 metres, to Catherines Close."
* "Right, Chessel Avenue, 220 metres, to Westfield Road and Hill Lane."
* "Left, footpath, 60 metres, to Spring Road."
* "Right, Catherines Close, 90 metres, dead end."

Direction (DP262):

* In free facing, by the angle from the way you face: ahead, slightly left or right, left or right, sharply left or right, and back. The suggested angles are: ahead within 15 degrees either side, slightly from 15 to 60, left or right from 60 to 120, sharply from 120 to 165, back beyond that.
* In cardinal facing, the same words, measured from the cardinal direction you face.
* In north-fixed, the compass, in your chosen format: "Spring Road, north-east, 140 metres, to Catherines Close." (DP41.)
* With "give directions from the way you face" switched off, the facing orientations can give the compass too, at detailed verbosity: "Ahead slightly left, north-east, Spring Road".

Where it leads (DP264):

* The road or roads at the next junction that are not this road: "to Catherines Close", "to Westfield Road and Hill Lane".
* Where the next junction is only this road meeting more of itself, such as a loop: "to the other end of Spring Road".
* "dead end".
* For a long link, such as 2 kilometres of country lane, also the place it reaches, if it is a different place: "to Moorgreen Road, in West End".

Unnamed roads are said by their kind, from the streets and paths layers: "service road", "track", "footpath", "cycle path", "steps" (DP273).

### 5.4 Hearing which way a road goes

The spoken words come from the road's direction, in the spatial voice, as "hear its direction" does for an item of the Information panel (DP270). As you press Right, each road's words move round you. A short tone in the road's direction plays first, so you can tell where it goes before the name is said, or without the words if you keep pressing.

## 6. Travelling along a road

* Up travels along the chosen road. Down goes back the way you came.
* Travel stops at the first of the next junction, the next stop point if stopping at points of interest is on, or the step distance (DP68).
* On roads at street scale, stopping at the step distance can be a nuisance: with a 25 metre step, a walk down a 300 metre street takes twelve presses. The suggestion is a setting, "On roads, go to the next junction", on at first, so the step distance only applies to the other network types (DP266).
* Stopped part way along, you hear where you are: "Spring Road, 100 metres along, 40 metres to Catherines Close." Left and Right then offer only the two ways along the road, ahead and back.
* With stopping at points of interest on, a stop part way along says the point and how far along: "Bus stop, Spring Road (Stop B), 60 metres along Spring Road." (NAV-6.)

### 6.1 Looking along a road without moving

A suggestion (DP272): Shift+Up says the chosen road ahead as far as it goes, without moving you, junction by junction: "Spring Road ahead: Catherines Close on the right, 140 metres. Hill Lane on the left, 310 metres. Ends at Moorgreen Road, 520 metres." This is how a sighted person glances along a street on a map, and it helps you choose before you go.
> i like this suggestion. so if the user presses and holds down shift, all the arrow keys work as previously but as soon as they release the shift key they revert back to their location and orientation when they first pressed shift.  So shift makes a scratch journey.


## 7. Awkward places on the road network

### 7.1 Roundabouts (DP267)

A roundabout is one junction, not a ring of small ones. You hear its exits numbered from the one after the road you came in on, going round the way the traffic goes:

* "Roundabout, 4 exits."
* "First exit, left, Station Road, 300 metres, to High Street."
* "Second exit, ahead, A27, 2 kilometres, to Botley Road."

Going along an exit takes you round the roundabout and out along that road in one move.

### 7.2 Junctions close together (DP268)

Two junctions a few metres apart, such as a staggered crossroads, or a road crossing a dual carriageway through a gap in the middle, are one junction: "Staggered crossroads of High Street, Mill Lane and Church Road. 4 ways." The suggestion is to merge junctions within 20 metres of each other.
> Let's give this a go.


### 7.3 Dual carriageways (DP268)

OpenStreetMap draws a dual carriageway as two lines, one for each side. Without care, you would hear two roads of the same name at each junction, a few metres apart. The suggestion is to treat the two sides as one road where they run side by side, and to say "dual carriageway" once.
> agreed

### 7.4 One-way streets (DP269)

Road roaming is for learning a place, often on foot, so you can travel both ways along a one-way street. The direction is said: "Right, Market Street, one way, against the traffic, 120 metres." A later setting could keep to one-way rules for driving.
> agreed

### 7.5 Bridges, tunnels and crossings

A road over a railway or a river by a bridge is not a junction: the roads do not meet. You hear it on the way: "Over the railway", "Under the M27". These come from the line crossings the England pack's build finds (DP232, DP240).
> these count as points of interest so only get stopped at if "stopping" is on.


### 7.6 The edge of the street detail (DP271)

Where the regional pack ends, only the world pack's main roads go on. Arriving at the edge: "End of the street detail. Only main roads beyond here." Main roads carry on into the next pack where one is installed, joined at the same OpenStreetMap points (architecture 6.6).
> will want a specific test in a checklist for this to check the user experience.

## 8. Which roads take part (DP261)

The network type decides which lines make the junctions. The suggestion:

* Roads: every road a car can use, from motorways to residential streets, but not service roads, such as driveways, car park lanes and alleys, so that a car park entrance is not a junction.
* Roads and paths: the roads, the service roads, and every footpath, cycle path, bridleway, track and set of steps.
* A layer that is switched off takes no part, as now (SCP-6).
* What you hear at a junction is not limited by the scale: at a 250 kilometre scale you still hear the lane you are on. The scale changes only the map and the sounds round you.
> there are several types of network; rail, river, admin borders, coastline.  what about walking trails, bridleways?  Any others?
> borders is an interesting one because the description that is useful is the name of the polygon not the intersection itself.   e.g. You are at the intersection of Warwickshire, Northamptonshire and Bedfordshire is not that helpful.  may need to discuss.

## 9. Where you are, and the Information panel

* The current feature is the junction you are at, or the road you are part way along (NAV-11).
* Space says it, as in section 5.1. "Where am I" also gives the area: "Junction of Spring Road and Catherines Close, Townhill Park, Southampton."
* The Information panel's Details is about the junction: the roads that meet, and for each its kind and length. A road's own entry, from Within or Nearby, gives its whole length.
* On the map, the current junction is marked, and the chosen road is drawn in the highlight colour, so a sighted helper can see what you are about to do.

## 10. Driving along roads

Driving is NAV-14, already agreed. On roads:

* Ctrl+Up starts driving along the chosen road. It goes through bends and places where only the name changes, and stops at the next junction where there is a choice, saying the junction as in section 5.1.
* A setting to drive straight on through junctions where the road you are on carries on, stopping only where it ends or turns, is a possible addition, not suggested for now.
* With the orientation beacon on, it swings as the road bends, so you feel the shape of the road.

## 11. What the data must give

This is not the user experience, but it decides what is possible, so it is noted here for task P5-T1.

* The streets and paths in the England pack are joined by name and simplified to 2 metres, which suits the map and the lists but loses where roads meet. Road roaming needs the junctions where roads really meet, from OpenStreetMap's shared points.
* The line crossings stage (DP232) already tells joinings from crossings, so a bridge is not a junction. It is kept for Phase 5 (DP240).
* Each link needs its name, its kind, its length, its shape, the junctions at each end, whether it is one way, and whether it is part of a roundabout.
* The network is worked out when a pack is built, as the relationships are, so a move along a road stays quick (architecture 6.6, NFR-1).

## 12. The questions

Each is a discussion point in "Discussion points.csv", with the suggestion written there.

* DP260: the name, and the key that starts network mode.
* DP261: which roads make junctions in "roads" and in "roads and paths".
* DP262: the words and angles for the direction of a road.
* DP263: the order of the roads at a junction, and which is chosen on arrival.
* DP264: what "to" says about where a road leads.
* DP265: what is said on arrival and on the way.
* DP266: whether the step distance stops travel on roads.
* DP267: roundabouts as one junction with numbered exits.
* DP268: junctions close together, and dual carriageways.
* DP269: one-way streets.
* DP270: the roads heard from their direction, with a tone.
* DP271: the edge of the street detail.
* DP272: looking along a road without moving.
* DP273: how unnamed roads and paths are said.
