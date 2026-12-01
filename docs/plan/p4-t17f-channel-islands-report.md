# The Channel Islands' Contains: P4-T17f

Written 1 December 2026, for your note on checklist step 14.7: "I don't know. Why don't you check?"

## Summary

* I checked every item: 101 seas, bays and straits, and 24 counties.
* 124 of the 125 belong. Only one does not: the Gulf of Saint-Malo.
* The counts are large because the Channel Islands have many named bays and parishes, not because of a fault. All 24 "counties" are the 22 parishes of Jersey and Guernsey, plus Sark and Alderney.
* The group's outline, which reaches 3 kilometres out to sea, is not the cause. It takes in each island's own bays, which is right. The French bays of the Cotentin coast, a few kilometres east, stay outside, as the outline is cut back to the coast of France.
* The Gulf of Saint-Malo got in because OpenStreetMap draws it as a large area, from Brittany up to Alderney, and the build keeps it as a place at a single position inside that area. That position happens to lie 7 kilometres south of Jersey, inside the group's outline, so the build put the whole gulf inside the Channel Islands. For the same reason it was also inside Jersey's territorial waters and the British Isles.
* Fixed in the build: a place made from an area now remembers the bounding box of that area. The build puts it inside another area only if that area's bounding box holds it, allowing 1 kilometre. The Gulf of Saint-Malo is then inside the English Channel and the North Atlantic Ocean only.
* The fix takes effect when the world pack is next built. Until then, the current pack still lists the gulf.

## How Contains decides what to list

* Contains lists what the build stored as wholly inside the current feature. It lists only what is visible in the view you are in, within the zoom distance of you.
* That is why you heard "Islands 5", while 82 islands and rocks are stored as inside the group. Most are too small to see at 25 kilometres.
* The build decides "inside" in its relationships stage. A place counts as inside an area when its position lies in the area's outline.
* A place made from an area, such as the Gulf of Saint-Malo, has its position chosen by the build somewhere inside the area. That position says nothing about how far the area reaches. This is the rule that was wrong, and the build now corrects it.

## The group's outline

* The outline is made from the member islands. It is grown until they join, then shrunk back to 3 kilometres off the outer coasts. The sea between the islands is inside, from Alderney down to the Minquiers south of Jersey.
* Land that is not in the group, here the Cotentin coast of France, is cut away.
* I looked at every sea, bay and strait whose position lies within the group's bounding box but is not inside it. There are 14. 13 are French bays on the Cotentin coast, such as Anse Saint-Martin and Baie de Sary. The 14th is the Alderney Race, the strait between Alderney and France, which belongs to both, so it is rightly left out.
* No feature stored as inside the group is also inside France.

## Seas, bays and straits: 101 items

### The one that does not belong

* Gulf of Saint-Malo: does not belong. It is a gulf of about 9,400 square kilometres, from Brittany to Alderney, and holds the Channel Islands rather than lying in them. Its position fell south of Jersey, inside the group's outline (see the summary).

### The 100 that belong

All 100 are bays, coves or landing places on the coasts of the islands themselves, and one strait, The Swinge, between Alderney and Burhou. Each is a single position in OpenStreetMap, on or just off its island's coast, and is inside the group because that position lies inside the group's outline, which is right. Where a name appears twice, the two are different places with the same name, such as Telegraph Bay on Alderney and on Guernsey. Below, each is under the island nearest its position.

#### Jersey, 56

* Anne Port
* Beauport
* Beauvallet, two bays of this name, one in the north-west and one in the north-east
* Belcroute Bay
* Bonne Nuit Bay
* Bouilly Port
* Bouley Bay
* Crabbé
* Douet de la Mer, two bays of this name, one in the north-west and one in the north-east
* Fiquet Bay
* Flicquet Bay
* Giffard Bay
* Grève de Lecq
* Havre des Pas
* La Baie a Sablon
* La Baie de la Vielle
* La Cranne du Rocquerel
* La Grève ès Bantchets
* La Houle
* La Saline
* La Tippe
* Le Bouillon
* Le Chêne
* Le Creux Gabourel
* Le Creux de la Sloupe
* Le Croquet
* Le Crux au Musc
* Le Fossé Vicq
* Le Havre des Fontaines
* Le Havre ès Normans
* Le Moine
* Le Morté
* Le Petit Écarceur
* Le Port de L'Ile Percee
* Le Pulec
* Le Sauchet
* Le Vau Rougi
* Les Reuses
* Les Rouaux
* Mourier Bay
* Ouaisné Bay
* Petit Plémont
* Petit Port, two bays of this name, one in the north and one in the south-west
* Plemont Bay
* Portelet Bay
* Rosel
* Royal Bay of Grouville
* Rozel Bay
* St Aubin's Bay
* St Brelade's Bay
* St. Clement's Bay
* St. Ouen's Bay
* St.Catherine's Bay

#### Guernsey, 11

* Cobo Bay
* Fermain Bay
* L'Ancresse Bay
* L'Eree Bay
* La Grande Havre Bay
* Moulin Huet Bay
* Perelle Bay
* Rocquaine Bay
* Saint's Bay
* Telegraph Bay
* Vazon Bay

#### Herm and Jethou, 6

* Belvoir Bay
* Bishop's Cove
* Cargoon Bay
* Fauconniere Bay
* Puffin Bay, two places of this name, one on Herm's east coast and one 1.3 kilometres south-west of it, near Jethou

#### Sark, 17

* Breniere Bay
* Clouet Bay
* Dixcart Bay
* Grande Greve
* Havre Gosselin
* L'Eperquerie (Landing)
* La Greve de la Ville
* Les Fontaines
* Pegane Bay
* Plat Rue Bay
* Port a la Jument
* Port es Saies
* Port Gorey
* Pot Bay
* Rouge Cane Bay
* Saignee Bay
* Vermandaye's Bay

#### Alderney, 10

* Braye Bay
* Clonque Bay
* Corblets Bay
* Crabby Bay
* Hannaine Bay
* Longis Bay
* Saline Bay
* Saye Bay
* Telegraph Bay
* The Swinge, a strait, between Alderney and Burhou

## Counties: 24 items

All 24 belong. Jersey and Guernsey are divided into parishes, which OpenStreetMap maps at the county level. Sark and Alderney have no parishes, so each region is also used as its own county, as for other regions with no counties.

### Jersey's 12 parishes

* Grouville, which takes in the Minquiers reefs to the south
* St Brelade
* St Clement
* St Helier
* St John
* Saint Lawrence
* St Martin, which takes in the Écréhous reefs to the north-east
* St Mary
* St Ouen
* St Peter
* St Saviour
* Trinity

### Guernsey's 10 parishes

* Castel
* Forest
* St Andrew
* St Martin
* St Peter Port, which takes in Herm and Jethou
* St. Pierre du Bois
* St Sampson
* St Saviour
* Torteval
* Vale

### Regions used as counties, 2

* Alderney
* Sark

Both are said twice in Contains, once under Regions and once under Counties, as each is the same land in both layers. That is how a region used as its own county is listed everywhere, not a fault of the Channel Islands.

## What was changed

* The osm-places stage: a place made from an area keeps the bounding box of that area, for the build only.
* The relationships stage: such a place is inside, or partly inside, an area only if that area's bounding box holds the place's area, allowing 1 kilometre. A place that is a single position in OpenStreetMap, such as every bay above, is decided by its position, as before.
* The writing stage leaves the bounding box out of the pack, so the pack's format does not change.
* Tests: a made-up Channel Islands with the gulf, a bay that is a position, and a small bay made from an area. Before the change, the gulf was inside the group; after it, it is inside the English Channel only.

## What is still to do

* The world pack needs building again from the sea places stage onwards, for the gulf to leave the Channel Islands' Contains. The England pack does not hold the Channel Islands, and its places are all single positions, so its contents will not change, though its next build runs its places stage and the stages after it again, as their code changed.
* Other large bays and gulfs that OpenStreetMap draws as areas will lose the same kind of wrong "inside", wherever their position fell in a smaller area. The build's log will not list them one by one; the next world build can be compared with this one to count them.
