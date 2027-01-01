"""Search: finding, the search dialog and the Search group (SRB-1, SRB-2, NAV-8, INF-8).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import dataclasses

import numpy as np

from mapcore import names as names_mod, panel as panel_table, search as search_rules
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, SEARCH_LIMIT
from mapcore.report import PANEL_FIRST
from mapcore.store import contents
from mapcore.store.store import listed_as, special_kind

# A search by name's best matches kept for the Search group, whose report holds them all (P4-T17ba4, DP235).
# Browse by category and the query builder keep all they find.
SEARCH_REPORT_LIMIT = 500
# An island and a political area of one name on the same land are one row of the search index (P4-T17ab, R3). The
# build keeps a country's, region's or county's row over an island's, and an island's over a district's or parish's
# (mapdata.stages.search_index: ADMIN, then the layer's rank). So search narrowed to a layer also asks for the
# layers whose row may stand in for it, and only those, as asking for more makes it slow.
SEARCH_KEPT_FOR = {"islands": ("countries", "regions", "counties"),
                   "island-groups": ("countries", "regions", "counties"),
                   "districts": ("islands", "island-groups"), "parishes": ("islands", "island-groups")}
# How far the Search group measures its items to their nearest point (P3-T32l); beyond it, towards their own point,
# so the thousands browsing can list are quick (2,000 lakes of Europe took 1.6 seconds measured to half the world).
SEARCH_MEASURE_M = 100_000.0
SEARCH_DELAY_MS = 300   # the pause in typing before the search dialog searches (P3-T8c)


class SearchCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Search in the core (P3-T8b; SRB-1, SRB-2, NAV-8, INF-8) ---------------------------------------------
    # The search dialog (P3-T8c) and its narrowing choice (P3-T8d) call these; every word is from the templates.

    def search(self, text: str, limit: int = SEARCH_LIMIT, layers=None, near_m: float | None = None,
               inside: str | None = None) -> list[dict]:
        """The features whose names match what was typed, best first (Store.search), each as a dict: id, name,
        description, layer, and label, the line said and shown, such as "Paris, Île-de-France, France, city or
        town". Narrowing (SRB-2): layers, a collection of layer ids; near_m, within that many metres of where
        you are; inside, a feature's identifier, such as the current feature's. The results are kept, so
        search_go and search_measure say the same description.

        The Search group keeps more than are given back: the best SEARCH_REPORT_LIMIT, so its report holds them
        (P4-T17ba4, DP235). Only the first are put into words, reading their records; the rest are kept as the
        search index gives them, with no record read, so typing stays quick."""
        w = self.world
        # A layer that is off is in no list, search's results too (SCP-6, DP186, P3-T33b): the store is asked only
        # for the layers that are on, so the results it gives are not used up by features that would be left out.
        on = self.layers.active()
        if any(not layer.on for layer in self.layers.layers()):
            layers = on if layers is None else set(layers) & on
        # Ranked from where you are, so of equals the nearest comes first (P3-T32f).
        # Twice as many are put into words, so results listed once for being said alike leave no gap (P3-T32j);
        # the best SEARCH_REPORT_LIMIT are asked for, for the Search group's report (P4-T17ba4).
        worded = 2 * limit
        # An island and a political area of one name on the same land are one row of the search index, the build's
        # choice of the two, so narrowed to one kind the other kind's rows are asked for too, and such a row found
        # in its partner's place (P4-T17ab, R3): Sark narrowed to the islands is found through its region.
        asked = layers
        if layers is not None:
            asked = set(layers).union(*(SEARCH_KEPT_FOR.get(layer, ()) for layer in layers))
        found = self.store.search(text, max(worded, SEARCH_REPORT_LIMIT + limit), asked,
                                  None if near_m is None else (w.lat, w.lon, near_m), inside, here=(w.lat, w.lon))
        # "disputed" or "unclaimed" lists those areas first (P3-T16a), within the narrowing chosen.
        word = text.strip().casefold()
        for kind in ("disputed", "unclaimed"):
            if word in (say("search.word_" + kind), say("tree." + kind).casefold()) and layers is None and near_m is None:
                special = self.store.special_areas(kind, inside)
                have = {f.id for f in special}
                found = special + [f for f in found if f.id not in have]
        out = []
        kept = []
        areas = []   # the area of each of kept
        rest = []   # beyond those put into words: for the report only, as the index gives them
        listed: set[str] = set()
        looked = 0   # results of the other kind looked at for their partner: the best `limit`, so a search stays quick
        for f in found:
            if len(kept) >= worded:
                if layers is None or f.layer in layers:
                    rest.append(f)
                continue
            if layers is not None and f.layer not in layers:   # asked for only to find an island or area through it
                looked += 1
                partner = self._same_named_land(f, layers) if looked <= limit else []
                if not partner:
                    continue
                f = dataclasses.replace(f, id=partner[0].id, layer=partner[0].layer)
            area = self.store.feature(f.id)
            if area is None or not self._layer_on(area):   # disputed and unclaimed land is listed apart
                continue
            if listed_as(area) in listed:
                continue   # a street whose parts are in two layers, such as Church Lane, is listed once (P4-T17c)
            listed.add(listed_as(area))
            row = self.store.tree_row(contents.DISPUTE_PREFIX + f.name) if special_kind(area.record) else None
            if row is not None:   # one dispute, named by it, going to its largest area (P3-T26a)
                f = dataclasses.replace(f, description=f.name)
            else:
                f = self._found_named(f, area)
            kept.append(f)
            areas.append(area)
            key = "search.result_via" if f.via else "search.result"
            label = say(key, description=f.description, type=self._type_text(area), via=f.via)
            if special_kind(area.record):   # disputed and unclaimed land says its claimants (P3-T16a)
                label = self._dispute_label(row) if row else self._special_label(area)
            out.append({"id": f.id, "name": f.name, "description": f.description, "layer": f.layer,
                        "label": label})
        full = len(kept) >= worded
        out, kept = self._said_once(*self._one_place(out, kept, areas))
        group = {f.id: f for f in kept[:max(limit, SEARCH_REPORT_LIMIT)]}
        unworded = []
        if full:   # more may follow: the rest, to the report's limit, after the worded
            for f in rest:
                if len(group) >= SEARCH_REPORT_LIMIT:
                    break
                if f.id not in group:
                    group[f.id] = f
                    unworded.append(f.id)
        self.search_found = group
        self._search_unworded = frozenset(unworded)
        self.search_title, self.search_order = None, "relevance"
        return out[:limit]

    def _one_place(self, out: list[dict], kept: list, areas: list) -> tuple[list[dict], list]:
        """One place that OpenStreetMap has as a point and as an area listed once, as the area, in the better of
        their two places in the list (P6-T123, SRB-1). Louisville is a point in the World pack and an area in its
        own. The build joins the two within a pack; across packs nothing did, as a node and a relation never share
        an identifier. They are one when they have the same name, the point is inside the area, and their
        Wikidata numbers agree; if either has none, they must be of the same type, as a post office named
        Louisville in Louisville is not the city."""
        by_name: dict[str, list[int]] = {}
        for i, area in enumerate(areas):
            by_name.setdefault(search_rules.normalise(kept[i].name), []).append(i)
        shown = list(range(len(kept)))   # which result each line of the list shows; None for none
        for same in by_name.values():
            if len(same) < 2:
                continue
            kinds = {i: self._geometry(areas[i]) for i in same}
            for p in (i for i in same if kinds[i] == "point"):
                point = kept[p]
                if point.lat is None or point.lon is None:
                    continue
                for a in (i for i in same if kinds[i] == "area"):
                    one, other = areas[p].record, areas[a].record
                    if one.get("wikidata") and other.get("wikidata"):
                        alike = one["wikidata"] == other["wikidata"]
                    else:
                        alike = bool(one.get("type")) and one.get("type") == other.get("type")
                    if not alike:
                        continue
                    if any(h.id == areas[a].id for h in self.store.at(point.lat, point.lon, {areas[a].layer})):
                        lines = sorted((shown.index(p), shown.index(a)))
                        shown[lines[0]], shown[lines[1]] = a, None
                        break
        shown = [i for i in shown if i is not None]
        return [out[i] for i in shown], [kept[i] for i in shown]

    def _said_once(self, out: list[dict], kept: list) -> tuple[list[dict], list]:
        """Search results said with the same words told apart, or listed once (P3-T32j, SRB-1, ACC-9). Features
        of one name and the same description, such as the two points and the relation OpenStreetMap has for
        Winchester Inlet, or two islands of one name in one province, would sound the same. Each such result
        gets its distance and direction from where you are; those still said alike are at the same place in
        words, and only the best ranked is kept."""
        counts: dict[str, int] = {}
        for item in out:
            key = item["label"].casefold()
            counts[key] = counts.get(key, 0) + 1
        w = self.world
        said_out, said_kept, seen = [], [], set()
        for item, f in zip(out, kept):
            label = item["label"]
            if counts[label.casefold()] > 1 and f.lat is not None and f.lon is not None:
                distance, bearing, _ = geodesy.inverse(w.lat, w.lon, f.lat, f.lon)
                label = say("search.result_apart", label=label,
                            distance=words.distance_text(distance, self._units()),
                            direction=words.direction_text(bearing, self.settings["bearing"]))
            if label.casefold() in seen:
                continue
            seen.add(label.casefold())
            said_out.append({**item, "label": label})
            said_kept.append(f)
        return said_out, said_kept

    def _found_named(self, f, area):
        """A search result with its own name as the Names setting chooses (P3-T12a). The search index holds the
        English name and a description that starts with it, made by the build, so under "local" that start is
        put in the local name; the names of the areas after it stay as the build made them."""
        import dataclasses

        name = area.name
        names_mod.hear(name)
        if str(name) == f.name:
            return f
        description = f.description
        if description.startswith(f.name):
            description = str(name) + description[len(f.name):]
        via = "" if f.via == str(name) else f.via
        return dataclasses.replace(f, name=name, description=description, via=via)

    def search_go(self, identifier: str) -> Response:
        """Enter on a search result (NAV-8): a jump to it, as hierarchy mode moves, so Alt+comma comes back.
        An area is zoomed to fit; a place keeps the zoom. It becomes the current feature (LOC-4), and its
        description is said, with the zoom."""
        area = self.store.feature(identifier)
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        found = self.search_found.get(identifier)
        return self._hierarchy_go(area, say("search.gone", description=found.description if found else area.name))

    def search_measure(self, identifier: str) -> Response:
        """The distance and bearing to a search result, without moving (INF-8): "Distance to" (P3-T7)."""
        area = self.store.feature(identifier)
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return self.measure_to(area)

    def _group_search(self, current, heading) -> tuple[list[dict], str]:
        """Search (P3-T8c): the last search's results, in the order they came, each with its direction from where
        you are. Empty until you have searched. Those within SEARCH_MEASURE_M are measured to their nearest point, as
        Overlapping's are (_measured), so a place or line you stand at, as after Enter on it, is "here", and an area
        you are in "you are inside" (P3-T32l); the rest are said towards their own point (_spot_of), which is quick
        for the thousands browsing can list.

        More than PANEL_FIRST: the first PANEL_FIRST in the group's order, then Run report holding them all
        (P4-T17ba4, DP235). Those first are picked with no record read (_search_first), so only they are read and
        measured, however many browsing or a query found."""
        # A result whose layer has been switched off since is left out, until it is on again (SCP-6, P3-T33b).
        ids = [i for i in self.search_found if self._on(i)]
        every = ids if len(ids) > PANEL_FIRST else None
        if every is not None:
            ids = self._search_first(ids)
        areas = [a for a in (self.store.feature(i) for i in ids) if a is not None and self._layer_on(a)]
        nears = self._measured(areas, reach=SEARCH_MEASURE_M)
        items = []
        for area in areas:
            lat, lon, distance, bearing, inside = self._nearest_of(area, nears.get(area.id))
            is_area = self._geometry(area) == "area"
            if is_area and inside:
                where = say("overlapping.where_inside")
            elif not is_area and distance < HERE_M:
                where = say("overlapping.where_here")
            else:
                where = words.direction_text(bearing, self.settings["bearing"], heading)
            self._spots[("search", area.id)] = (area, lat, lon)
            found = self.search_found[area.id]
            if area.id in self._search_unworded:   # kept as the index gave it: its name as the Names setting says
                found = self._found_named(found, area)
            items.append(self._item_at("search", area, area.id, "search.item", lat, lon, heading, distance, bearing,
                                       description=found.description, where=where))
        if every is not None:
            items.append(self._reports.line("search", "all", every, "report.title_search", level=1,
                                            name=self._heading_name("search", None)))
        return items, say("search.none")

    def _search_first(self, ids: list[str]) -> list[str]:
        """The first PANEL_FIRST of the Search group's features in its order (P4-T17ba4, DP235), so Ctrl+S changes
        which are shown: as found, by name, or nearest or by direction to each feature's box in the feature table.
        No record is read, so a query's thousands are quick; only those picked are then measured to their shape."""
        how, w = self._sort_of("search"), self.world
        if how == "distance":
            return [ids[k] for k in self.store.nearest_boxes(ids, w.lat, w.lon, PANEL_FIRST)]
        return self._whole_order(ids, how, [self.search_found[i].name for i in ids])[:PANEL_FIRST]

    # The search dialog (P3-T8c, P3-T8d; SRB-1, SRB-2, NAV-8) -----------------------------------------------

    def _search_open(self, **_a) -> Response:
        """Ctrl+F: a field, a choice of where to search, and the results as you type. The shell waits delay_ms
        after typing stops, then runs search.query with the text and the chosen scope; Enter on a result runs
        search.go with its identifier. Every word is from the templates; Cancel runs nothing (ACC-7).
        Opened afresh, it ends any wait of the query builder for a feature (P3-T28q)."""
        self._query_form = None
        self._search_before = (self.search_found, self.search_title, self.search_order)   # for Cancel (P4-T17ah)
        return self._search_dialog()

    def _search_cancel(self, **_a) -> Response:
        """Cancel in the search dialog: the Search group is as it was when the dialog opened, so results seen
        while typing are not kept (P4-T17ah, checklist 8.5)."""
        if self._search_before is not None:
            self.search_found, self.search_title, self.search_order = self._search_before
            self._search_before = None
        return Response(panel_stale=True)

    def _search_dialog(self, back: str = "") -> Response:
        scopes = [{"id": "all", "label": say("search.scope_all")}]
        current = self.current_feature
        if current is not None:
            scopes.append({"id": "inside", "label": say("search.scope_inside", name=current.name)})
        scopes.append({"id": "near", "label": say("search.scope_near",
                                                  distance=words.distance_text(self._near_m(), self._units()))})
        for group in self.layer_list()["groups"]:
            scopes.extend({"id": "layer:" + layer["id"], "label": say("search.scope_layer", layer=layer["name"])}
                          for layer in group["layers"] if layer["on"])
        return Response(dialog={
            "kind": "search", "title": say("search.title"), "label": say("search.label"),
            "scope_label": say("search.scope_label"), "scopes": scopes, "results_label": say("search.results_label"),
            "help": say("search.help"), "delay_ms": SEARCH_DELAY_MS, "query": "search.query", "go": "search.go",
            "cancel_command": "search.cancel",
            "text": "", "cancel": say("ui.cancel"), "go_label": say("search.go_button"),
            **({"back": back} if back else {})})

    def _near_m(self) -> float:
        """How far "near where you are" reaches (SRB-2): the view's radius, so what is on the map is near."""
        return max(1000.0, float(self.world.zoom_m))

    def _search_query(self, text: str = "", scope: str = "all", **_a) -> Response:
        """The results for what has been typed, in the chosen scope: found gives their lines and identifiers,
        or the words for none. Nothing typed gives no lines and no words. The Search group is refilled."""
        text = (text or "").strip()
        kwargs: dict = {}
        if scope == "inside":
            current = self.current_feature
            if current is not None:
                kwargs["inside"] = current.id
        elif scope == "near":
            kwargs["near_m"] = self._near_m()
        elif scope.startswith("layer:"):
            kwargs["layers"] = {scope[len("layer:"):]}
        found = self.search(text, **kwargs) if text else []
        if not text:
            self.search_found, self.search_title = {}, None
        r = Response(panel_stale=True)
        r.found = {"lines": [f["label"] for f in found], "ids": [f["id"] for f in found],
                   "none": say("search.nothing", text=text) if text and not found else ""}
        return r

    def _search_go(self, id: str = "", **_a) -> Response:
        """Enter on a result: go there (search_go). An unknown identifier is refused, so the box stays open."""
        if id not in self.search_found:
            return Response(error=say("place.none"))
        self._search_before = None   # chosen: what the search found stays
        form = self._query_form
        if form is not None:   # searching for the query builder's feature: back to the form, nothing moves
            self._query_form = None
            return self._query_open(form=form, chosen=id)
        return self.search_go(id)

    def _layer_on(self, area) -> bool:
        layer = self.layers.get(area.layer)
        return layer is None or layer.on

    @staticmethod
    def _sorted(gid: str, items: list[dict], how: str | None = None) -> list[dict]:
        """Items in a sort order: name, distance, or bearing clockwise from ahead; nearest
        first when how is None. "natural" keeps them as made."""
        how = how or panel_table.DEFAULT_SORT
        if how == "natural":
            return items
        key = {"name": lambda i: (i["name"].casefold(), i["id"]),
               "distance": lambda i: (i["distance_m"], i["id"]),
               "bearing": lambda i: (i["bearing_deg"], i["id"])}[how]
        return sorted(items, key=key)
