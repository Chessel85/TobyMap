# P4-T17j: borders at sea

Tidy-up note: Tasmania and Victoria were said to share a border of 80 metres, though Bass Strait lies between them. Every pair of neighbours in the world pack was checked for a border at sea.

## Tasmania and Victoria

Their border is real, and on land. It crosses Boundary Islet, a rock in Bass Strait. The land border there is about 85 metres long, the shortest land border in Australia. OpenStreetMap maps it, the build measured it as 80 metres, and Bordering is right to list it.

* Bordering says: "Victoria, 260 kilometres north, shared border 80 metres, less than 1 percent".
* Opened, it has one end, "at the coast, Bass Strait": the two ends are closer than 100 metres, so they are said once.
* Nothing in it is changed.

## Can a land border lie at sea?

Not for areas cut to the coast, such as countries, regions, counties and islands. Their shared border is where the land of one meets the land of the other, so it is always on land, even when that land is an islet, a spit or a causeway. Examples:

* Saudi Arabia and Bahrain meet on the island halfway along the King Fahd Causeway.
* Delaware and New Jersey meet on Artificial Island in the Delaware River.
* Canada and Saint Pierre and Miquelon share 40 metres, where their shapes meet on land.

## The check

### Every stretch, by its shapes

For 33,882 neighbour pairs, each stretch of the shared border was found from the pack's shapes. The middle of each stretch was then tested against the oceans layer, which holds all the sea. A middle in or on an ocean means a stretch on the coast or at sea. The layers checked were countries, regions, exclaves, islands, mountain ranges, and deserts, plateaus, plains and other regions. Counties were left out, as they would have taken about two hours.

* Countries, 361 pairs: 1 with a short stretch on the coast, Morocco and the land claimed by Morocco and Spain, 0.6 km.
* Regions, 7,459 pairs: 4 with a stretch of a few hundred metres on the coast among islands. These are Nunavut and Quebec, Maryland and Virginia, Central Ostrobothnia and Ostrobothnia, and Tokushima and Kochi.
* Islands, 5,122 pairs: 18 islets that touch, each sharing under 1 km.
* Mountain ranges, 20,795 pairs: 739 with stretches on the coast. In 737 of them, one range lies inside the other.
* Deserts, plateaus, plains and other regions, 141 pairs: 85 with stretches on the coast. In 84 of them, one lies inside or overlaps the other.

### What that found

The borders on the coast are mountain ranges and physical regions, and they are not borders at all. A range inside a larger range reaches the same coast, and the build counts every place where two outlines of a layer run together as a shared border. So Bordering said that the Northern Scandes, part of the Arctic Scandes, shared 19,096 km of border with them, most of it coast. The Great Basin Ranges were said to share 52,426 km with the Intermountain West that holds them.

### Every pair, by the stored relationships

All 204,000 stored neighbour pairs in the world pack, of every layer, were checked for one area inside, holding, the same as or overlapping the other:

* Mountain ranges: 10,384 of 20,795 pairs.
* Deserts, plateaus, plains and other regions: 114 of 141 pairs.
* Lakes: 103 of 296 pairs, such as Pihlajavesi, part of Saimaa.
* Groups of islands: 50 of 54 pairs, such as the Bahamas in the Lucayan Archipelago.
* Territorial waters: 3 of 166 pairs, where two countries' waters overlap.
* Countries: 2 of 361 pairs, the Moselle condominium, which the build puts inside both Germany and Luxembourg.
* None of the counties (168,941 pairs), regions, islands, seas, oceans, continents or exclaves.

## The fix

In the core (mapcore/session.py), so no rebuild is needed.

* An area inside the current one, holding it, the same land or overlapping it is no longer a neighbour. It leaves Bordering, hierarchy mode's Left and Right, Details' land border and the query builder's "bordering". Overlapping and Contains still list it.
* The wording is unchanged.
* Borders that lie at sea by their nature are kept: the territorial waters (158 of 166 pairs at sea), and the seas and oceans. Their areas are water, so their shared border is said as a shared border, not as one on land.

## Two faults found on the way

Both are in mapcore/store/store.py.

* Opening Croatia in Serbia's Bordering failed with an error. One of Serbia's shapes touches itself, and GEOS could not join the shapes. Such a shape is now made valid first. Croatia opens to its ends, several of them where the land Croatia and Serbia both claim along the Danube meets the border.
* Joining the stretches of a border (P4-T17h) went pair by pair. Sudan and South Sudan's border, in 494 stretches, took minutes. The pairs of ends are now found once, and that border takes 0.2 seconds. Each third area is looked for once, by its shapes, in place of a look round every end. England and Wales, England and Scotland, France and Spain, and Gloucestershire and Monmouthshire are said as after P4-T17h.

## Left for later

* Sudan and South Sudan still have 255 stretches. Their two shapes overlap where both claim the land round Kafia Kingi, so their outlines cross there many times.
* Counties were not checked by their shapes. By the stored relationships, none is inside or overlapping its neighbour.

## Tests

In tests/mapcore/test_borders_and_shores.py, each failing before the fix:

* An area inside, holding or overlapping it is not a neighbour.
* A shape that touches itself does not stop the border being found.
* A border in a thousand parts is joined at once. It took 68 seconds before, and needs under 5.

## The pairs left out of Bordering

Each pair with its stored shared border, and how the two lie.

### Countries

* Moselle condominium and Luxembourg: 128 km, one inside the other
* Moselle condominium and Germany: 128 km, one inside the other

### Territorial waters

* Territorial waters of Russia and Territorial waters of Ukraine: 2,308 km, overlapping
* Territorial waters of the United States and Territorial waters of Haiti: 157 km, overlapping
* Territorial waters of the Netherlands and Territorial waters of Germany: 3.42 km, overlapping

### Groups of islands

* Lucayan Archipelago and Bahamas: 2,645 km, one inside the other
* Talaud Islands and Talaud Islands: 337 km, the same
* Inner Hebrides and Hebrides: 204 km, one inside the other
* Cayman Islands and Cayman Islands: 191 km, the same
* Côn Đảo District and Côn Đảo: 83 km, the same
* Kujuku-shima Islands and North Kujuku-shima Islands: 70 km, one inside the other
* Kujuku-shima Islands and South Kujuku-shima Islands: 60 km, one inside the other
* Sir Graham Moore Islands and Sir Graham Moore Islands: 51 km, the same
* Îles de Boucherville and Hochelaga Archipelago: 48 km, one inside the other
* Upper Keys and Florida Keys: 40 km, one inside the other
* The Admiralty Islands and Thousand Islands: 38 km, one inside the other
* Frisian Islands and Danish Wadden Sea Islands: 37 km, one inside the other
* Ilhéus Secos and Ilhéus do Rombo: 35 km, the same
* The Navy Islands and Thousand Islands: 28 km, one inside the other
* Fox Islands and Aleutian Islands: 27 km, one inside the other
* Canadian Arctic Archipelago and Tasmania Islands: 23 km, one inside the other
* Leybourne Islands and Lemieux Islands: 20 km, one inside the other
* North Frisian Islands and Frisian Islands: 17 km, one inside the other
* Sivota Islands and Ionian Islands: 15 km, one inside the other
* Campanian Archipelago and Phlegraean Islands: 15 km, one inside the other
* North Kujuku-shima Islands and South Kujuku-shima Islands: 15 km, overlapping
* Kornati National Park and Kornati: 14 km, one inside the other
* Ionian Islands and Messenian Oinousses: 13 km, one inside the other
* Îles Borda and Îles du Passage: 9.06 km, overlapping
* Hebrides and Crowlin Islands: 8.77 km, one inside the other
* Inner Hebrides and Crowlin Islands: 8.76 km, one inside the other
* West Indies and Greater Antilles: 5.72 km, one inside the other
* West Indies and Antilles: 5.71 km, one inside the other
* Greater Antilles and Antilles: 5.71 km, one inside the other
* Frisian Islands and West Frisian Islands: 4.21 km, one inside the other
* Duke of Gloucester Islands and Tuamotu Archipelago: 3.90 km, one inside the other
* Salikuit Islands and Belcher Islands: 3.64 km, one inside the other
* Bahama Islands and Lucayan Archipelago: 3.40 km, the same
* Bahama Islands and Bahamas: 3.40 km, one inside the other
* Micronesia and Gilbert Islands: 3.36 km, one inside the other
* Bahama Islands and West Indies: 3.03 km, one inside the other
* West Indies and Lucayan Archipelago: 3.03 km, one inside the other
* West Indies and Bahamas: 3.03 km, one inside the other
* Lucayan Archipelago and Turks Islands: 2.01 km, one inside the other
* Naujaaruluit and Spicer Islands: 1.83 km, overlapping
* King George Islands and Tuamotu Archipelago: 0.58 km, one inside the other
* Leeward Islands and Society Islands: 0.42 km, one inside the other
* Micronesia and Ralik Chain: 0.39 km, one inside the other
* Queen Elizabeth Islands and Canadian Arctic Archipelago: 0.32 km, one inside the other
* Greater Sunda Islands and Malay Archipelago: 0.31 km, one inside the other
* Greater Sunda Islands and Schaarvogel Islands: 0.24 km, one inside the other
* Micronesia and Jaluit islands: 0.16 km, one inside the other
* Jaluit islands and Ralik Chain: 0.16 km, one inside the other
* Pitt Islands and Biscoe Islands: 0.14 km, one inside the other
* Sleeper Islands and Belcher Islands: 0.09 km, one inside the other

### Deserts, plateaus, plains and other regions

* Barren Grounds and Canadian Shield: 6,943 km, overlapping
* Florida and Atlantic coastal plain: 6,821 km, one inside the other
* Ganges Delta and Sundarbans: 6,357 km, one inside the other
* Ganges Delta and Indo-Gangetic Plain: 6,093 km, overlapping
* Ganges Delta and Indian subcontinent: 5,970 km, overlapping
* Indo-Gangetic Plain and Indian subcontinent: 5,878 km, overlapping
* Indo-Gangetic Plain and Sundarbans: 5,799 km, overlapping
* Indian subcontinent and Sundarbans: 5,634 km, overlapping
* West Antarctica and Antarctic Peninsula: 5,214 km, one inside the other
* West Antarctica and Marie Byrd Land: 5,114 km, one inside the other
* Amazon basin and Amazon Delta: 3,596 km, one inside the other
* West Antarctica and Graham Land: 3,568 km, one inside the other
* Antarctic Peninsula and Graham Land: 3,327 km, overlapping
* Canadian Shield and Ungava Peninsula: 3,178 km, one inside the other
* West Antarctica and Ellsworth Land: 3,141 km, one inside the other
* East Antarctica and Queen Maud Land: 3,027 km, overlapping
* East Antarctica and Wilkes Land: 2,467 km, one inside the other
* Queen Maud Land and New Swabia: 2,444 km, one inside the other
* East Antarctica and Victoria Land: 2,242 km, one inside the other
* Alaska North Slope and Alaska: 2,182 km, one inside the other
* Yucatan Peninsula and Central America: 2,133 km, one inside the other
* West Antarctica and Queen Maud Land: 2,132 km, overlapping
* East Antarctica and Enderby Land: 1,964 km, one inside the other
* Alaska Peninsula and Alaska: 1,948 km, one inside the other
* Brittany and North European Plain: 1,716 km, one inside the other
* Karakum Desert and Turan Depression: 1,680 km, one inside the other
* Antarctic Peninsula and Palmer Land: 1,622 km, one inside the other
* West Antarctica and Palmer Land: 1,622 km, one inside the other
* Gran Chaco and Chaco Austral: 1,592 km, one inside the other
* Kenai Peninsula and Alaska: 1,403 km, one inside the other
* East Antarctica and New Swabia: 1,394 km, overlapping
* Canadian Shield and Laurentides: 1,382 km, one inside the other
* Jameson Land and King Christian X Land: 1,340 km, one inside the other
* Gran Chaco and Chaco Boreal: 1,307 km, one inside the other
* Kyzyl Kum and Turan Depression: 1,264 km, one inside the other
* Laurentian Upland and Canadian Shield: 1,259 km, one inside the other
* North European Plain and Bolshezemelskaya Tundra: 1,245 km, overlapping
* North European Plain and North-Estonian Coastal Plain: 1,222 km, one inside the other
* West Antarctica and New Swabia: 1,022 km, overlapping
* Eastern Desert and Sahara: 1,002 km, one inside the other
* Seward Peninsula and Alaska: 997 km, one inside the other
* Mississippi River Delta and Atlantic coastal plain: 947 km, one inside the other
* Mainland Southeast Asia and Irrawaddy Delta: 885 km, one inside the other
* Isthmus of Panama and Central America: 884 km, overlapping
* Arabian Peninsula and Tihāmah: 876 km, one inside the other
* Indus River Delta and Indian subcontinent: 869 km, one inside the other
* Kathiawar and Indian subcontinent: 765 km, one inside the other
* horn of Africa and Banadir: 662 km, overlapping
* Kaokoland and Namib: 642 km, overlapping
* Brazilian Highlands and Caatinga: 630 km, one inside the other
* Nyeboe Land and Knud Ramussen Land: 558 km, one inside the other
* Sahel and Sahara: 529 km, one inside the other
* Enderby Land and Queen Maud Land: 528 km, overlapping
* West Antarctica and King Edward VII Land: 507 km, one inside the other
* King Edward VII Land and Marie Byrd Land: 507 km, one inside the other
* Mekong Delta and Mainland Southeast Asia: 497 km, one inside the other
* West Antarctica and Antarctic Plateau: 487 km, overlapping
* East Antarctica and Mac. Robertson Land: 475 km, one inside the other
* Danakil Desert and Great Rift Valley: 465 km, overlapping
* Taitailei and Patagonia: 429 km, one inside the other
* West Siberian Plain and Siberia: 416 km, overlapping
* Arabian Peninsula and Hasa Plain: 385 km, overlapping
* Isthmus of Tehuantepec and Central America: 337 km, overlapping
* Normandy and North European Plain: 304 km, overlapping
* King Christian IX Land and King Christian X Land: 298 km, overlapping
* East Antarctica and Kemp Land: 278 km, one inside the other
* West Antarctica and Coats Land: 278 km, one inside the other
* Libyan Plateau and Libyan Desert: 277 km, one inside the other
* American Highland and Antarctic Plateau: 277 km, one inside the other
* Valdes Peninsula and Patagonia: 272 km, one inside the other
* King Frederick VIII Land and Crown Prince Christian Land: 268 km, overlapping
* Riiser-Larsen Peninsula and Queen Maud Land: 245 km, one inside the other
* North European Plain and Kanin Peninsula: 205 km, overlapping
* Musandam Peninsula and Arabian Peninsula: 186 km, overlapping
* West Antarctica and Martin Peninsula: 174 km, one inside the other
* Marie Byrd Land and Martin Peninsula: 174 km, one inside the other
* East Antarctica and Riiser-Larsen Peninsula: 173 km, overlapping
* Nubian Desert and Sahara: 158 km, one inside the other
* Nubian Desert and Sahel: 152 km, overlapping
* Canadian Shield and Melville Peninsula: 146 km, overlapping
* West Antarctica and King Peninsula: 137 km, one inside the other
* Ellsworth Land and King Peninsula: 137 km, overlapping
* Sonoran Desert and Baja California Peninsula: 119 km, overlapping
* West Antarctica and Canisteo Peninsula: 118 km, overlapping
* Ellsworth Land and Canisteo Peninsula: 118 km, overlapping
* Central America and Nicoya Peninsula: 106 km, overlapping
* Eastern Desert and Sahel: 100 km, overlapping
* Central America and Azuero Peninsula: 100 km, overlapping
* Cape Cà Mau and Mainland Southeast Asia: 97 km, one inside the other
* Cape Chelyuskin and Taymyr Peninsula: 95 km, overlapping
* West Antarctica and Kemp Peninsula: 91 km, one inside the other
* West Antarctica and Bear Peninsula: 86 km, one inside the other
* Marie Byrd Land and Bear Peninsula: 86 km, one inside the other
* Smith Peninsula and Palmer Land: 80 km, one inside the other
* Antarctic Peninsula and Smith Peninsula: 80 km, one inside the other
* West Antarctica and Smith Peninsula: 80 km, one inside the other
* West Antarctica and Fletcher Peninsula: 70 km, one inside the other
* Ellsworth Land and Fletcher Peninsula: 70 km, one inside the other
* Antarctic Peninsula and Kemp Peninsula: 67 km, overlapping
* Kemp Peninsula and Palmer Land: 64 km, overlapping
* North Siberian Lowland and Siberia: 60 km, overlapping
* Danube Delta and Pontic-Caspian steppe: 56 km, overlapping
* Enderby Land and Riiser-Larsen Peninsula: 49 km, overlapping
* North European Plain and Jutland: 48 km, overlapping
* Danube Delta and Balkans: 45 km, overlapping
* Volga Delta and Caspian Depression: 40 km, overlapping
* East Antarctica and Mawson Peninsula: 38 km, overlapping
* Central America and Osa Peninsula: 34 km, overlapping
* Balkans and Pontic-Caspian steppe: 34 km, overlapping
* Karelia and North European Plain: 16 km, overlapping
* Kra Isthmus and Malay Peninsula: 14 km, overlapping
* Taz Peninsula and Siberia: 6.26 km, overlapping
* Boothia Peninsula and Canadian Shield: 0.77 km, overlapping
* East Antarctica and Antarctic Plateau: 0.02 km, overlapping

### Lakes

103 pairs; the 20 with the longest stored border:

* Saimaa and Pihlajavesi: 2,547 km, one inside the other
* Haukivesi and Saimaa: 1,371 km, one inside the other
* Orivesi and Saimaa: 852 km, one inside the other
* Saimaa and Puruvesi: 618 km, one inside the other
* Pyhäselkä and Saimaa: 348 km, one inside the other
* Kallavesi and Northern Kallavesi: 292 km, one inside the other
* Joutenvesi and Saimaa: 274 km, one inside the other
* Lake Peipus and Lake Peipsi: 242 km, one inside the other
* Lake Cyohoha South and Lake Cohoha: 211 km, one inside the other
* Kolovesi and Saimaa: 210 km, overlapping
* Lake Peipus and Lake Pihkva: 166 km, one inside the other
* Тумчаозеро and Iovskoe Reservoir: 163 km, one inside the other
* Enonvesi and Saimaa: 150 km, overlapping
* MacIntosh Lake and MacIntosh Lake: 126 km, the same
* Sushozero lake and Iovskoe Reservoir: 124 km, one inside the other
* Pyttyvesi and Saimaa: 122 km, one inside the other
* Davy Lake and Davy Lake: 120 km, the same
* Nuyakuk Lake and Nuyakuk Lake: 119 km, the same
* 珠湖 and Poyang Lake: 116 km, one inside the other
* Ruvozero lake and Iovskoe Reservoir: 116 km, one inside the other

### Mountain ranges

10384 pairs; the 20 with the longest stored border:

* Great Basin Ranges and Intermountain West: 52,426 km, one inside the other
* Tibetan Plateau and Changtang: 42,668 km, one inside the other
* Ethiopian Highlands and Amhara Plateau: 41,858 km, one inside the other
* Putorana Plateau and Central Siberian Plateau: 39,015 km, one inside the other
* Zagros Mountains and Iranian Plateau: 37,688 km, one inside the other
* Patagonian Andes and Southern Patagonian Andes: 36,257 km, one inside the other
* Coast Mountains and Pacific Coast Ranges: 33,773 km, one inside the other
* Greater Khingan and Khingan Mountains: 32,713 km, one inside the other
* Scandinavian Mountains and Northern Scandes: 31,913 km, one inside the other
* Ethiopian Highlands and Northwest Ethiopian Highlands: 27,796 km, one inside the other
* Northwest Ethiopian Highlands and Amhara Plateau: 27,796 km, one inside the other
* Baffin Mountains and Arctic Cordillera: 27,622 km, one inside the other
* Chersky Range and Verkhoyansk Mountain System: 27,486 km, one inside the other
* Verkhoyansk Range and Verkhoyansk Mountain System: 25,666 km, one inside the other
* Thai Highlands and Central Highlands: 24,594 km, one inside the other
* Iranian Plateau and Central Iranian Range: 24,077 km, one inside the other
* Iranian Plateau and Eastern Iranian Ranges: 23,063 km, one inside the other
* Tibetan Plateau and Transhimalaya: 22,444 km, one inside the other
* Kunlun Mountains and Tibetan Plateau: 22,283 km, one inside the other
* Sahara Ranges and East Sahara Mountains: 21,777 km, one inside the other
