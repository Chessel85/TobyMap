# P4-T17l: searching for Europe's capitals and largest towns

Your note in toDo.txt: "I can't find Edinburgh, Scotland."

## How it was checked

The new script `tools/check_search_places.py` searches for the capital and largest town of every country of Europe, and of England, Scotland, Wales and Northern Ireland. The list is in `tools/data/europe_places.yaml`. There are 62 places, and each one is searched for twice: by its name, such as "Edinburgh", and by its name and country, such as "Edinburgh, Scotland". That makes 124 searches.

A place is found if a town of that name in that country is among the first 5 results. An area that is the town also counts, such as Vienna the region or Monaco the country.

The script was run with the world pack alone, and with the England and world packs together. Both gave the same counts.

## Before

84 of the 124 searches found their town, and 40 did not.

* 34 searches with the country after the name found nothing of the place. Examples are "Paris, France", "Berlin, Germany", "London, England", "Glasgow, Scotland" and "Edinburgh, Scotland". The first result was usually the country, or a place elsewhere with a similar name, such as Edinburgh Island in Canada.
* 3 places were not found even by name alone: Edinburgh, Sarajevo and Belfast. Each was found only as its council area, such as "City of Edinburgh, found as Edinburgh". Each of the 3 was also missing with its country after the name, which makes 6 searches.

## Cause 1: the country after the name

Search compared every word you typed with the name. "Edinburgh, Scotland" was taken as one name, and no place is called that.

The fix is in the application, so it works with the packs you have now. When the words do not all match a name, the first words are taken as the name. The rest are looked for in the place's description, which says where it is, such as "Scotland, United Kingdom". So "Edinburgh, Scotland", "paris france" and "Athens, Greece" find the town you mean, and the comma is optional.

## Cause 2: a city and its council area as one Wikidata item

Wikidata is the database that gives each place one item number. Edinburgh the city and the City of Edinburgh council area share one item, and the council area's official name is Edinburgh. The search index lists one thing once, so it kept the council area and dropped the city. Belfast, with Belfast City District, and Sarajevo, with the City of Sarajevo, were the same.

The fix is in how the build makes the search index. When two features share a Wikidata item, the one whose own name was searched for is kept. So "Edinburgh" finds Edinburgh the city, and "City of Edinburgh" still finds the council area. Where both have the same name, such as Paris the department and Paris the city, nothing changes. This needs the world pack rebuilt, which comes later.

## After

With the fix in the application, on the packs you have now, 118 of the 124 searches find their town. Every search with the country after the name now works, except for the 3 places in cause 2.

The 6 still missing are Edinburgh, Sarajevo and Belfast, each by name and with its country. Each finds its council area first. Once the world pack is rebuilt, the city itself should be found, which makes all 124.
