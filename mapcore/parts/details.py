"""Details: the facts of a feature, its type in words, its Wikipedia article and its source (INF-1).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from collections import Counter
from urllib.parse import quote

from mapcore import panel as panel_table, views as views_mod
from mapcore.describe import describer, say, templates, words
from mapcore.geo import geodesy
from mapcore.parts.base import Response


class DetailsText:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _details_feature(self):
        """The feature Details is about: the selected item, or the current feature, the smallest area here or
        the one hierarchy mode moved you to (DAT-9, DP170, LOC-4)."""
        return self.store.feature(self.selected) if self.selected else self.current_feature

    def _wikipedia(self, **a) -> Response:
        """Open the article of the feature Details is about in the browser (P3-T5b, INF-1). Says which
        feature (LOC-4); with no article, says so. A bookmark has none (P4-T8d)."""
        mark = self._details_bookmark()
        if mark is not None:
            return Response().speak(say("details.wikipedia_none", name=mark.name))
        return self._open_article(self._details_feature())

    def _wikipedia_current(self, **a) -> Response:
        """Ctrl+Alt+W, from anywhere: the article of the current feature, the one the panel and hierarchy
        mode treat as current, whatever item is selected (P3-T28l, INF-1)."""
        return self._open_article(self.current_feature)

    def _open_article(self, area) -> Response:
        if area is None:
            return Response().speak(say("details.nothing"))
        title = area.record.get("wikipedia")
        if not title:
            return Response().speak(say("details.wikipedia_none", name=area.name))
        r = Response().speak(say("details.wikipedia_opening", name=area.name))
        r.open_url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="_(),:;@$!*'~")
        return r

    def _open_line(self, line: int | None = None, **a) -> Response:
        """Enter in Details: on the Wikipedia article line, opens the article as W does (P3-T28g, INF-1); on
        any other line, nothing. `line` counts from 0."""
        lines = self.details().split(chr(10))
        if line is None or not 0 <= line < len(lines) or not lines[line].startswith(
                say("details.wikipedia", value="")):
            return Response()
        return self._wikipedia()

    def details(self) -> str:
        """Details of the selected item, or of the smallest area here (DAT-9)."""
        mark = self._details_bookmark()
        if mark is not None:
            return self._bookmark_details(mark)
        if not self.selected:   # in network mode, the junction or the link you are on (P5-T2o, NAV-11)
            place = self._network_place()
            if place is not None:
                return self._network_details(place)
        area = self._details_feature()
        if area is None:
            return say("details.nothing")
        rec = area.record
        lines = [area.name, say("details.type", value=self._type_text(area))]
        # The areas it is related to are named only from layers that are on (SCP-6, P3-T33b); the claimants and the
        # sovereign are facts about it, said whatever is on.
        parents = [p for p in (self.store.feature(i) for i in rec.get("parents", [])) if p and self._layer_on(p)]
        if parents:
            lines.append(say("details.part_of", value=say("place.list_separator").join(p.name for p in parents)))
        if rec.get("disputed"):
            lines.append(say("details.disputed"))
            if rec.get("claimants"):   # each with equal credit, in the order of their names (DP119)
                claimants = [self.store.feature(i) for i in rec["claimants"]]
                lines.append(say("details.claimants", value=say("place.list_separator").join(
                    c.name if c is not None else i for c, i in zip(claimants, rec["claimants"]))))
            if rec.get("dispute"):
                d = rec["dispute"]
                key = "details.dispute_view" if d["name"] == area.name else "details.dispute_view_named"
                lines.append(say(key, source=d["source"], name=d["name"], view=d["view"]))
        sep = say("place.list_separator")
        related = lambda ids: [a for a in (self.store.feature(i) for i in ids or ())   # noqa: E731
                               if a is not None and self._layer_on(a)]
        if rec.get("exclave"):   # P3-T24g, DP207: where it lies is a fact about it, said whatever is on
            lines.append(say("details.exclave_of", sovereign=rec["exclave"].get("sovereign", ""), where=sep.join(
                str(a.name) for a in (self.store.feature(i) for i in rec["exclave"].get("beside", ())) if a is not None)))
        if exclaves := related(rec.get("exclaves")):
            lines.append(say("details.exclaves", value=sep.join(str(a.name) for a in exclaves)))
        if enclaves := related(rec.get("enclaves")):
            lines.append(say("details.enclaves", value=sep.join(
                f"{a.name}, {a.record.get('exclave', {}).get('sovereign') or a.name}" if a.record.get("exclave")
                else str(a.name) for a in enclaves)))
        if enclave_in := related(rec.get("enclave_in")):
            lines.append(say("details.enclave_in", value=sep.join(str(a.name) for a in enclave_in)))
        if rec.get("status") and rec.get("sovereign"):   # from the territories list (P3-T24d, DP199)
            lines.append(say(f"details.status.{rec['status']}", sovereign=words.name_after_of(rec["sovereign"])))
            if rec.get("claimed_by"):
                lines.append(say("details.claimed_by", claimant=rec["claimed_by"]))
        if rec.get("also_held_as"):   # held twice in one layer (DP104), said as disputed only in disputed land
            other = rec["also_held_as"]
            lines.append(say("details.also_held_as", name=other.get("name_en") or other.get("name")))
        layer = self.layers.get(area.layer)
        if layer is None or layer.geometry == "area":   # a line or a point has no area (P2-T5)
            lines.append(say("details.area", value=words.area_text(area.area_km2, self.settings["units"])))
            if rec.get("bbox"):   # its width and height, from its bounding box (P6-T11, DP312)
                width, height = geodesy.box_size_m(rec["bbox"])
                lines.append(say("details.size_across", width=words.distance_text(width, self.settings["units"]),
                                 height=words.distance_text(height, self.settings["units"])))
            compared = self._reference_compared(area)
            if compared:
                lines.append(compared)
            lines += self._centre_lines(rec)
            rel = self.store.relationships(area.id)
            if rel.get("outline_km"):   # the whole border, land and coast (P3-T24f, DP201)
                units = self.settings["units"]
                land = sum(km for _i, km in self._next_of(rel, area.id))
                coast = self._coast_of(rel, visible_only=False)[2]
                whole = rel["outline_km"]
                key = ("details.border" if land and coast else "details.border_land" if land >= 0.99 * whole
                       else "details.border_coast" if coast >= 0.99 * whole else "details.border_whole")
                lines.append(say(key, whole=words.distance_text(rel["outline_km"] * 1000.0, units),
                                 land=words.distance_text(land * 1000.0, units),
                                 coast=words.distance_text(coast * 1000.0, units)))
        lines += self._fact_lines(rec, places_only_elevation=layer is not None and layer.geometry == "point")
        s = self.world
        if self.selected and (not self.areas or self.areas[0].id != self.selected):
            lines.append(say("details.centre", value=words.coordinates_text(s.lat, s.lon, self.settings["coordinates"],
                                                                          self._coordinate_step())))
        lines.append(self._source_line(area))
        return "\n".join(lines)

    def _fact_lines(self, rec: dict, places_only_elevation: bool = True) -> list[str]:
        """The facts of a feature, each with its source and date, in the order of templates.yaml, then its
        Wikipedia article (P3-T2b, INF-1). A pack written before P3-T2 has none."""
        facts, out = rec.get("facts") or {}, []
        names = templates()["details"]["facts"]
        for key, name in names.items():
            fact = facts.get(key)
            if not fact or fact.get("value") in (None, "", []):
                continue
            if key == "elevation_m" and not places_only_elevation:   # for places only (P3-T28g, Q1)
                continue
            if key == "capital" and fact["value"] == [rec.get("names", {}).get("en")]:   # a town is its own seat
                continue
            value = words.fact_value_text(key, fact["value"], self.settings["units"])
            if not self.settings["show_sources"]:
                out.append(say("details.fact_bare", name=name, value=value))
            else:   # the fact's own date, such as a census's, else when it was fetched
                out.append(say("details.fact", name=name, value=value, source=fact["source"],
                               date=words.date_text(fact.get("date") or fact["fetched"])))
        if rec.get("wikipedia"):
            out.append(say("details.wikipedia", value=rec["wikipedia"]))
        return out

    def _named_apart(self, areas) -> dict:
        """Each area's name as a list says it: with its kind where another in the list has the same name, so
        Within at Valletta says "Malta, island" and "Malta, country" (DP242). {id: name}."""
        counts = Counter(str(a.name).casefold() for a in areas)
        return {a.id: say("within.name_kind", name=a.name, kind=self._type_text(a))
                if counts[str(a.name).casefold()] > 1 else a.name for a in areas}

    def _heading_count(self, name: str, children: list[dict], total: int) -> str:
        """A group's heading for one kind, such as "Rivers 3", or when its list shows fewer than there are, "Rivers, 2
        of 23 shown", so the numbers always agree with what you hear (P5-T8f, DP253). The Run report line is not one of
        those shown."""
        shown = sum(1 for c in children if not c.get("report"))
        if shown >= total:
            return say("contains.heading", layer=name, count=f"{total:,}")
        return say("contains.heading_limited", layer=name, shown=f"{shown:,}", total=f"{total:,}")

    def _apart_items(self, items: list[dict]) -> None:
        """In one list, two features of one name each say their kind, such as "St Peter Port, town" and "St Peter
        Port, parish of Guernsey", for any two features (P5-T8c, DP248, following DP242). The kind goes after the name
        at the start of the item's words; a heading's children count as part of the list. Items are changed in
        place; an item that is not a feature, or the same feature twice, is left as it is."""
        flat, stack = [], list(items)
        while stack:   # an item's own children, such as a line's crossings, are not features of the list
            i = stack.pop(0)
            if panel_table.is_heading(i.get("id")):
                stack = list(i.get("children") or []) + stack
            elif i.get("name"):
                flat.append(i)
        twice: dict[str, set] = {}   # a name with two ids is looked at; no feature is read for the rest
        for i in flat:
            twice.setdefault(str(i["name"]).casefold(), set()).add(i["id"])
        flat = [i for i in flat if len(twice[str(i["name"]).casefold()]) > 1]
        features = {i["id"]: self.store.feature(i["id"]) for i in flat}
        ids: dict[str, set] = {}
        for i in flat:
            f = features[i["id"]]
            if f is not None and str(f.name) == str(i["name"]):
                ids.setdefault(str(i["name"]).casefold(), set()).add(i["id"])
        for i in flat:
            if len(ids.get(str(i["name"]).casefold(), ())) < 2 or not str(i["label"]).startswith(str(i["name"])):
                continue
            feature = features[i["id"]]
            if feature is None:
                continue
            named = say("within.name_kind", name=i["name"], kind=self._type_text(feature))
            i["label"] = named + i["label"][len(str(i["name"])):]

    def _type_text(self, area) -> str:
        """What an area is, wherever its kind is said: Details, search's results, the World list and Up's choices.
        An island and a political area of its name that are the same land are one place (P4-T17ab, R3), so either
        is said with both kinds, the island's first: "island and county of England"."""
        pair = self._island_and_area(area)
        if pair is None:
            return self._own_type_text(area)
        island, political = pair
        return say("details.kinds_joined", island=self._own_type_text(island),
                   political=self._own_type_text(political))

    def _same_named_land(self, area, layers) -> list:
        """The areas of the given layers that the build found to be the same land as an area (relationships
        "same"), under its name, and whose layer is on: the Isle of Wight the island, for the county. Only their
        layers' records are read. The area may be a search result, with its identifier and name."""
        same = self.store.relationships(area.id).get("same", ()) if area is not None else ()
        if not same:
            return []
        name, out = str(area.name).casefold(), []
        for identifier in same:
            if self.store.layer_of(identifier) not in layers:
                continue
            other = self.store.feature(identifier)
            if other is not None and str(other.name).casefold() == name and self._layer_on(other):
                out.append(other)
        return out

    def _island_and_area(self, area):
        """(island, political area) when an area is one of an island, or group of islands, and a political area
        of one name on the same land (P4-T17ab, R3), else None. Of several, the island before the group, and the
        smallest political area, as the Political view says it first: Sark's county before its region."""
        islands, political = views_mod.island_layers(), views_mod.political_layers()
        if area is None or area.layer not in (*islands, *political):
            return None
        if area.layer in political:
            # Most political areas have no island like them: the feature table says so with no record read.
            if not self.store.box_like((getattr(area, "record", None) or {}).get("bbox"), islands):
                return None
            found = self._same_named_land(area, islands)
            return (min(found, key=lambda o: islands.index(o.layer)), area) if found else None
        found = self._same_named_land(area, political)
        return (area, max(found, key=lambda o: political.index(o.layer))) if found else None

    def _own_type_text(self, area) -> str:
        """What an area is by itself: its tier and the area above it, such as "constituent country of
        the United Kingdom" or "region of France" (P3-T17); or, in a pack written before tiers, its layer's
        word. The area above is the nearest of its parents of a higher tier, so Berlin, a region used as its
        own county, is a region of Germany, not of Berlin."""
        words_for = templates()["details"]
        rec = area.record
        if rec.get("status") and rec["status"] != "integral part" and rec.get("sovereign"):
            # A territory, such as Jersey or Puerto Rico, by its status (P3-T24d, DP199): "Crown Dependency of the
            # British Crown", "overseas territory of the United States".
            return say("details.tier_of", tier=rec["status"], owner=words.name_after_of(rec["sovereign"]))
        if rec.get("type") in words_for["own_types"]:   # such as Crimea, "disputed land" (P3-T2c)
            return rec["type"]
        tier = rec.get("tier")
        sovereign = rec.get("sovereign")
        if (area.layer == describer.COUNTRY_LAYER and sovereign and sovereign != area.name
                and (rec.get("sovereign_id") or rec.get("type") not in (None, "country"))):
            # A country's distant part, an area of its own though not inside its country (DP191): its region's
            # tier, "region of the United States", or "part of" where it has none, such as Wake Island. A country
            # unit (DP86) by its type: "overseas region of France". Gibraltar, a country, is said as one.
            if rec.get("sovereign_id"):
                word = rec.get("tier_name") or (words_for["tiers"][tier] if tier in words_for["tiers"]
                                                and tier != "country" else words_for["distant_part"])
            else:
                word = rec["type"]
            return say("details.tier_of", tier=word, owner=words.name_after_of(sovereign))
        if tier not in words_for["tiers"]:
            return words_for["layers"].get(area.layer, area.layer)
        tiers = self.store.tiers
        mine = tiers.index(tier) if tier in tiers else len(tiers)
        above, seen = self.store.feature(area.record["parent"]) if area.record.get("parent") else None, 0
        while above is not None and seen < 4:
            if above.record.get("sovereign_id"):   # a region of a distant part: "region of France" (DP191)
                return say("details.tier_of", tier=area.record.get("tier_name") or words_for["tiers"][tier],
                           owner=words.name_after_of(above.record["sovereign"]))
            theirs = above.record.get("tier")
            if theirs in tiers and tiers.index(theirs) < mine:
                return say("details.tier_of", tier=area.record.get("tier_name") or words_for["tiers"][tier],
                           owner=words.name_after_of(above.name))
            parent = above.record.get("parent")
            above, seen = (self.store.feature(parent) if parent else None), seen + 1
        return area.record.get("tier_name") or words_for["tiers"][tier]

    # Which of a pack's sources each record's source code means, by words in the source's name (P3-T19j). A code
    # matched by its own letters alone went wrong: "ne", Natural Earth, is in "planet", and "part" and
    # "continent", made from OpenStreetMap's countries, are in no source's name, so Hawaii said "Source: part".
    # Natural Earth has several sources, so its code is matched by layer.
    _SOURCE_WORDS = {"osm": "openstreetmap", "part": "openstreetmap",
                     "continent": "openstreetmap", "island": "land polygons", "water": "land polygons",
                     "gmba": "gmba", "vliz": "vliz", "special": "geographic lines"}
    _NE_WORDS = {"seas": "marine areas", "physical-regions": "physical regions", "rivers": "rivers",
                 "special-lines": "geographic lines"}

    def _source_line(self, area) -> str:
        """Details' last line: where the shape and name come from (P3-T28g, Q2). OpenStreetMap's are "Shape and
        name: OpenStreetMap, ODbL licence"; any other source is "Source:" with its name and licence."""
        source = area.record.get("source", "")
        if source == "graticule":   # lines TobyMap draws itself
            return say("details.source", value=say("details.source_tobymap"))
        words_in = self._NE_WORDS.get(area.layer, "natural earth") if source == "ne" else self._SOURCE_WORDS.get(source)
        for pack in self.store.packs:
            for s in pack.manifest.get("sources", []):
                name = s["name"].lower()
                if (words_in and words_in in name) or (not words_in and source and source.lower() in name):
                    if words_in == "openstreetmap":
                        return say("details.source_osm", licence=str(s["licence"]).split()[0])
                    return say("details.source", value=f"{s['name']}, {s['licence']}")
        return say("details.source", value=source)
