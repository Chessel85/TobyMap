# P4-T17i: every country against its continent

From toDo.txt: Malaysia is in Asia in the World list and in search, but Asia's Bordering, Contains and Overlapping did not list it.

## What was found for Malaysia

The stored data was right all along.

* Malaysia's stored relationships put it wholly inside Asia, as the continents stage made Asia from its countries' land, Malaysia among them.
* The world tree puts it under Asia by the same relationships.
* Bordering is right not to list it: it is inside Asia, not beside it.
* Overlapping is right not to list it: it is wholly inside, not partly.

So Malaysia belonged in Contains, and Contains left it out because of the view.

* Contains lists only what is within the zoom distance of you, and only what the size rule lets you see at that zoom (the PO's answer R2, DP188).
* Find took you to Malaysia at the zoom that fits it, 2,500 kilometres.
* Enter on Asia in Within went to Asia's own point, in Xinjiang, and kept the zoom.
* Malaysia's nearest point is 3,890 kilometres from there, beyond the view, so it was not listed. Of Asia's 51 countries, 17 were listed.

The size rule left out small countries even when the view held the whole continent.

* Choosing Europe in the World list fits Europe, yet Contains left out Liechtenstein, Monaco, San Marino, Vatican City, Andorra, Malta and others, too small to see at that zoom.

## The rule after the fix

Contains lists every area the World list puts under the current area and wholly inside it, whatever the zoom, wherever you are, and however small. Each is said with the distance and direction to its nearest point, as before.

* So a continent's Contains always lists all its countries that are wholly in it, and a country's lists all its regions under it in the World list.
* Hierarchy mode's Down lists the same.
* Everything else in Contains is as before: within the zoom distance, by the size rule, at most 500 items. The World list's areas come first in that 500.
* A country only partly in a continent, such as Russia, Turkey or Kazakhstan, stays in Overlapping, with how much of it is there.
* A layer that is off is still left out.

The fix is in the core (mapcore/session.py). No rebuild is needed.

## Countries that differed before the fix

The world pack has 291 areas in its Countries layer. 220 of them are under a continent in the World list and wholly inside it.

### The PO's way: found, then Enter on the continent in Within

186 of the 220 were missing from their continent's Contains. The ones marked "also when chosen" were missing even when the continent was chosen in the World list, which fits it in the view: 53 in all.

#### Africa, 51

* Algeria, Angola, Benin, Botswana, Burkina Faso, Burundi, Cameroon, Cape Verde, Chad, Equatorial Guinea, Eritrea, Ethiopia, Gabon, Ghana, Guinea, Guinea-Bissau, Ivory Coast, Lesotho, Liberia, Libya, Madagascar, Malawi, Mali, Mauritania, Mauritius, Morocco, Mozambique, Namibia, Nigeria, Rwanda, Sahrawi Arab Democratic Republic, Senegal, Sierra Leone, Somalia, South Africa, The Gambia, Togo, Tunisia, Zambia, Zimbabwe.
* Also when chosen: Bir Tawil, Comoros, Djibouti, Eswatini, Ilemi Triangle, Land claimed by Mauritania and Morocco, Land claimed by Morocco and Spain, São Tomé and Príncipe, Unclaimed land near Doumeira, Unclaimed land near Grande Glorieuse, Unclaimed land near Tantéga.

#### Asia, 41

* Afghanistan, Armenia, Bangladesh, Bhutan, Cambodia, East Timor, Iran, Iraq, Israel, Japan, Jordan, Kuwait, Kyrgyzstan, Laos, Malaysia, Maldives, Nepal, North Korea, Oman, Philippines, Saudi Arabia, South Korea, Sri Lanka, Syria, Taiwan, Tajikistan, Thailand, Turkmenistan, United Arab Emirates, Uzbekistan, Vietnam, Yemen.
* Also when chosen: Bahrain, Brunei, Land claimed by Greece and Turkey, Land claimed by Myanmar and Thailand, Lebanon, Qatar, Singapore, Unclaimed land near Diaoyu Island, West Bank.

#### Europe, 52

* Albania, Austria, Belgium, Bosnia and Herzegovina, Bulgaria, Crimea, Croatia, Cyprus, Czechia, Denmark, Estonia, France, Germany, Greece, Hungary, Iceland, Ireland, Italy, Latvia, Lithuania, Moldova, Netherlands, North Macedonia, Poland, Portugal, Romania, Serbia, Slovakia, Slovenia, Spain, Sweden, Switzerland, United Kingdom.
* Also when chosen: Akrotiri and Dhekelia, Andorra, Faroe Islands, Guernsey, Isle of Man, Jersey, Kosovo, Land claimed by Croatia and Serbia, Land claimed by France and Italy, Land claimed by Germany and Netherlands, Land claimed by Kosovo and Serbia, Liechtenstein, Luxembourg, Malta, Monaco, Montenegro, San Marino, Unclaimed land near Donja Siga, Vatican City.

#### North America, 22

* Bahamas, Belize, Costa Rica, Cuba, Dominican Republic, El Salvador, Greenland, Guatemala, Haiti, Honduras, Jamaica, Nicaragua, Panama.
* Also when chosen: Antigua and Barbuda, Barbados, Dominica, Grenada, Navassa Island, Saint Kitts and Nevis, Saint Lucia, Saint Vincent and the Grenadines, Trinidad and Tobago.

#### Oceania, 12

* Federated States of Micronesia, Fiji, Marshall Islands, New Zealand, Palau, Solomon Islands, Tonga, Tuvalu, Vanuatu.
* Also when chosen: Nauru, Samoa, Tokelau.

#### South America, 8

* Colombia, Ecuador, Guyana, Suriname, Uruguay, Venezuela.
* Also when chosen: Land claimed by Bolivia and Brazil, Southern Patagonian Ice Field.

## Countries that differ after the fix

None. The same check on the world pack, after the fix:

* The PO's way, found then Enter on the continent in Within: 0 of the 220 missing.
* The continent chosen in the World list: 0 missing.
* Malaysia, at Asia's own point at 2,500 kilometres: "Malaysia, 3,890 kilometres south-east", under Countries, 46.
* Asia's other 5 countries wholly in it are distant parts under their sovereign, such as Christmas Island under Australia; see below.
* Each continent's Contains took about a fifth of a second longer, as its countries far away are measured too.

## Differences that are by design, unchanged

These were the same before and after. They follow the World list's own rules, and nothing in them is wrong.

### Under their sovereign, not under the continent: 63

A distant part, such as Hawaii, is under its sovereign in the World list, such as the United States, not under its continent. The continent's Contains still lists it, as it is wholly inside. For example:

* Hawaii, Guam, Puerto Rico and the other United States territories: under the United States; in Oceania's or North America's Contains.
* French Guiana, Réunion, Martinique, New Caledonia and the other French territories: under France.
* The Falkland Islands, Gibraltar, Bermuda and the other British territories: under the United Kingdom.
* Ceuta, Melilla and the Canary Islands: under Spain, in Africa's Contains. Madeira: under Portugal.
* The Moselle condominium: under Germany and Luxembourg, in Europe's Contains.

### Across two continents: 5

A country with most of its land in one continent is under that one only, unless a tenth of it is in the other. The other continent's Overlapping lists it, with its share.

* Georgia, Kazakhstan, Turkey and Azerbaijan: under Asia; in Europe's Overlapping.
* Egypt: under Africa; in Asia's Overlapping.

### Antarctica

Antarctica, the area in the Countries layer, is the same land as the continent Antarctica, so the World list has no countries under Antarctica. Within says it, as the same land. This is unchanged.

## Tests

* tests/mapcore/test_contains_world_list.py: four tests on the test pack with continents. The first two failed before the fix and pass after.
