"""The World list, browsing by category and the query builder (SRB-3, SRB-4, INF-9).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import math
from dataclasses import replace

from mapcore.describe import say, words
from mapcore.geo import formats
from mapcore.parts.base import ASSERTIVE, Response, SEARCH_LIMIT
from mapcore.store import contents
from mapcore.store.store import Found

QUERY_RELATIONS = ("inside", "crossing", "bordering", "near")   # the query builder's relations (P3-T10a, INF-9)
QUERY_SEARCH = "search"   # the Of entry that opens search for the feature (P3-T28q)


class BrowseCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # The world tree (P3-T9a; SRB-3) and browsing by category (P3-T9b; SRB-4) ------------------------------------

    def _tree_node(self, identifier: str, name: str) -> dict:
        area = self.store.feature(identifier)
        label = say("tree.item", name=name, type=self._type_text(area)) if area is not None else name
        # An item with nothing under it is shown as one, so it is not said as "collapsed" (P3-T19e, P3-T20c).
        return {"id": identifier, "label": label, "leaf": not self._tree_has_items(identifier)}

    def _tree_on(self, identifier: str) -> list[tuple[str, str]]:
        """The world tree's items under one, as (identifier, name), by name: an item of a layer that is off is passed
        over, and what is under it is listed in its place (SCP-6, P3-T33b), so with Countries off Europe lists
        England and Brittany."""
        children = self.store.tree_children(identifier)
        if all(self._on(i) for i, _n in children):
            return children
        out = []
        for i, n in children:
            out.extend([(i, n)] if self._on(i) else self._tree_on(i))
        return sorted(dict(out).items(), key=lambda t: (t[1].casefold(), t[0]))

    def _tree_has_items(self, identifier: str) -> bool:
        """Whether an item of the world tree has anything under it from layers that are on."""
        return any(self._on(i) or self._tree_has_items(i) for i, _n in self.store.tree_children(identifier))

    def _special_label(self, area) -> str:
        """An item of Disputed areas or Unclaimed areas, with its claimants or "no claimant" (P3-T16a)."""
        rec, kind = area.record, self._type_text(area)
        if rec.get("claimants"):
            names = [c.name if c is not None else i for c, i in
                     ((self.store.feature(i), i) for i in rec["claimants"])]
            return say("tree.special_claimed", name=area.name, type=kind, claimants=say("place.list_separator").join(names))
        if rec.get("dispute"):
            return say("tree.special_view", name=area.name, type=kind, view=rec["dispute"]["view"])
        return say("tree.special_unclaimed", name=area.name, type=kind)

    def _special_nodes(self) -> list[dict]:
        return [{"id": "special:" + k, "label": say("tree." + k), "leaf": not self.store.has_tree_children("special:" + k)}
                for k in ("disputed", "unclaimed")]

    def _dispute_label(self, row: dict) -> str:
        """A dispute's item in Disputed areas (P3-T26a, DP205): its name, its claimants or Natural Earth's note,
        and how many areas it holds, "Jammu and Kashmir, claimed by India and Pakistan, 82 areas"."""
        name = row["names"]["en"]
        if row.get("claimants"):
            names = [c.name if c is not None else i for c, i in ((self.store.feature(i), i) for i in row["claimants"])]
            return say("tree.dispute_claimed", name=name, count=row["count"],
                       claimants=say("place.list_separator").join(names))
        if row.get("view"):
            return say("tree.dispute_view", name=name, count=row["count"], view=row["view"])
        return say("tree.dispute", name=name, count=row["count"])

    def _special_items(self, parent: str) -> list[dict]:
        """The items of Disputed areas, Unclaimed areas or a dispute, by parent id."""
        out = []
        for identifier, name in self.store.tree_children(parent):
            if identifier.startswith(contents.DISPUTE_PREFIX):
                row = self.store.tree_row(identifier)
                out.append({"id": identifier, "label": self._dispute_label(row) if row else name, "leaf": False})
                continue
            if not self._on(identifier):   # P3-T33b
                continue
            area = self.store.feature(identifier)
            out.append({"id": identifier, "label": self._special_label(area) if area is not None else name, "leaf": True})
        return out

    def _tree_open(self, **_a) -> Response:
        """W: the world as a tree, World, then its continents, which each open to their countries, and so on
        (SRB-3). The shell reads each branch as it is opened with tree.children, and Enter on an item runs
        tree.go. The shells' own tree gives the screen reader each item's level and position."""
        continents = [self._tree_node(i, n) for i, n in self._tree_on("world")] + self._special_nodes()
        # Where you were when it last closed: each branch from World down to the item focused is opened again,
        # with its items, and the focus goes back to that item (P3-T19e, checklist 11.5).
        reopen, at = [], "world"
        for identifier in self._tree_path[1:-1]:
            items = self._branch_items(identifier)
            if not items:
                break
            reopen.append({"id": identifier, "items": items})
        if self._tree_path and len(reopen) == len(self._tree_path[1:-1]):
            at = self._tree_path[-1]
        return Response(dialog={
            "kind": "tree", "title": say("tree.title"), "help": say("tree.help"),
            "root": {"id": "world", "label": say("tree.world"), "items": continents},
            "open": reopen, "focus": at if self._tree_path else None,
            "children": "tree.children", "go": "tree.go", "at": "tree.at", "go_label": say("tree.go_button"),
            "cancel": say("ui.cancel")})

    def _tree_at(self, path: list | None = None, **_a) -> Response:
        """The shell tells the core which item of the world tree has the focus, as its path of ids from World,
        so W opens the tree there again until TobyMap closes (P3-T19e). Nothing is said."""
        self._tree_path = [str(i) for i in (path or [])]
        return Response()

    def _branch_items(self, id: str) -> list[dict]:
        if id.startswith(("special:", contents.DISPUTE_PREFIX)):
            return self._special_items(id)
        return [self._tree_node(i, n) for i, n in self._tree_on(id)]

    def _tree_children(self, id: str = "world", **_a) -> Response:
        """One branch of the tree, opened: its items by name, or the words for a branch with none."""
        items = self._branch_items(id)
        if id.startswith("special:"):
            kind = say("tree." + id[len("special:"):]).lower()
            return Response(branch={"id": id, "items": items,
                                    "none": "" if items else say("tree.special_none", kind=kind)})
        if id.startswith(contents.DISPUTE_PREFIX):
            return Response(branch={"id": id, "items": items, "none": ""})
        area = self.store.feature(id)
        return Response(branch={"id": id, "items": items,
                                "none": "" if items else say("tree.leaf", name=area.name if area else say("tree.world"))})

    def _tree_go(self, id: str = "", **_a) -> Response:
        """Enter on a tree item: go there, as hierarchy mode moves. The World is the top, not a place."""
        if id == "world":
            return Response(error=say("tree.world_go"))
        if id.startswith("special:"):
            return Response(error=say("tree.special_go", name=say("tree." + id[len("special:"):])))
        if id.startswith(contents.DISPUTE_PREFIX):   # a dispute is a list of areas (P3-T26a)
            return Response(error=say("tree.special_go", name=id[len(contents.DISPUTE_PREFIX):]))
        area = self.store.feature(id)
        if area is None:
            return Response(error=say("place.none"))
        return self._hierarchy_go(area, say("tree.gone", name=area.name))

    def _browse_open(self, **_a) -> Response:
        """Ctrl+Shift+F: a list of the kinds of feature inside the current feature, each with its count from
        the stored relationships, whatever the zoom (SRB-4). Choosing one lists every feature of that kind in
        the Search group."""
        current = self.current_feature
        if current is None:
            return Response().earcon("blocked").speak(say("browse.none_here"), ASSERTIVE)
        counts, _held = self.store.contents_counts(current.id)   # with the islands in a water (P3-T32g)
        # Only the layers that are on are counted and offered (SCP-6, P3-T33b).
        layers = [layer for layer in self.layers.layers() if layer.on and counts.get(layer.id)]
        lines = [say("contains.heading", layer=layer.name, count=counts[layer.id]) for layer in layers]
        choices = [("layer", layer.id) for layer in layers]
        for kind in ("disputed", "unclaimed"):   # categories of their own (P3-T16a)
            inside = self._special_on(kind, current.id)
            if inside:
                lines.append(say("contains.heading", layer=say("tree." + kind), count=len(inside)))
                choices.append(("special", kind))
        if not choices:
            return Response().earcon("blocked").speak(say("browse.nothing_inside", name=current.name), ASSERTIVE)
        return self._choose(say("browse.title", name=current.name), say("browse.help", name=current.name),
                            lines, choices, go="browse.choose")

    def _special_on(self, kind: str, inside: str | None = None) -> list:
        """The disputed or unclaimed areas (Store.special_areas), less those of a layer that is off (P3-T33b)."""
        return [f for f in self.store.special_areas(kind, inside) if self._on(f.id)]

    def _browse_choose(self, index: int = -1, **_a) -> Response:
        """A kind chosen: every feature of it inside the current feature goes into the Search group, by name: its
        first PANEL_FIRST, then Run report holding them all (P4-T17ba4, DP235)."""
        current = self.current_feature
        if current is None or not 0 <= index < len(self._choices):
            return Response().earcon("blocked")
        kind, which = self._choices[index]
        if kind == "special":
            found, label = self._special_on(which, current.id), say("tree." + which)
        else:
            layer = self.layers.get(which)
            found, label = self.store.browse(layer.id, current.id), layer.name
        self.search_found = {f.id: f for f in found}
        self._search_unworded = frozenset()
        self.search_title, self.search_order = None, "name"
        text = say("browse.done", count=f"{len(found):,}", layer=label, name=current.name)
        return Response(panel_stale=True).speak(text, ASSERTIVE)

    # The query builder (P3-T10a; INF-9) -----------------------------------------------------------------------
    # Three parts: find (a layer), the relation (inside, crossing, bordering, or within a distance of), and of
    # what (the current feature, or a feature in the Search group; later a bookmark). Each is answered from the
    # stored relationships; "within a distance of" reads only the pack tiles near the feature. The answer goes
    # into the Search group under a heading such as "Rivers crossing Germany". No field names from the data.

    def _query_open(self, form: dict | None = None, chosen: str = "", **_a) -> Response:
        """The form's three lists, with OK and Cancel (ACC-7): the layers that are on, the relations, and the
        features to ask about, the current one first, then the Search group's, up to SEARCH_LIMIT. A distance
        field is for "within a distance of" only, in the user's units. The shell runs query.run on OK.
        The last entry of "Of" is "Search for a feature" (P3-T28q): OK with it chosen opens search, and the
        feature chosen there comes back here, in "Of", with the other fields as they were. `form` (layer,
        relation, distance) and `chosen` are for that return, and for Cancel of that search (query.back)."""
        self._query_form = None
        form = form or {}
        of = []
        current = self.current_feature
        if current is not None:
            of.append({"id": current.id, "label": say("query.of_current", name=current.name)})
        for identifier, found in self.search_found.items():
            if len(of) > SEARCH_LIMIT:
                break
            if not self._on(identifier):   # a result of a layer switched off since (P3-T33b)
                continue
            if current is None or identifier != current.id:
                of.append({"id": identifier, "label": say("query.of_found", description=found.description)})
        if chosen and all(o["id"] != chosen for o in of):
            area = self.store.feature(chosen)
            if area is not None:
                of.append({"id": chosen, "label": say("query.of_found", description=area.name)})
        of.append({"id": QUERY_SEARCH, "label": say("query.of_search")})
        layers = [{"id": layer.id, "label": layer.name} for layer in self.layers.layers() if layer.on and not layer.own]
        relations = [{"id": r, "label": say("query.relation_" + r), "distance": r == "near"} for r in QUERY_RELATIONS]
        unit = "mi" if self._units() == "imperial" else "km"
        return Response(dialog={
            "kind": "query", "title": say("query.title"), "help": say("query.help"),
            "find_label": say("query.find_label"), "layers": layers,
            "relation_label": say("query.relation_label"), "relations": relations,
            "of_label": say("query.of_label"), "of": of,
            "distance_label": say("query.distance_label_" + unit), "distance": str(form.get("distance") or "10"),
            "chosen": {"layer": form.get("layer") or "", "relation": form.get("relation") or "",
                       "of": chosen or (of[0]["id"] if of[0]["id"] != QUERY_SEARCH else "")} if form else {},
            "run": "query.run", "ok": say("ui.ok"), "cancel": say("ui.cancel")})

    def _query_back(self, **_a) -> Response:
        """Cancel on the search opened for the query builder: the form again, as it was (P3-T28q)."""
        form, self._query_form = self._query_form, None
        if form is None:
            return Response()
        return self._query_open(form=form)

    def _query_run(self, layer: str = "", relation: str = "", of: str = "", distance="", **_a) -> Response:
        """OK on the form: the answer into the Search group, said with its count. A choice missing, a distance
        that is not a number above 0, or nothing found, is an error, so the form stays open to change it.
        With "Search for a feature" as the Of, it opens search instead, and the form waits for the choice."""
        if of == QUERY_SEARCH:
            self._query_form = {"layer": layer, "relation": relation, "distance": str(distance or "")}
            return self._search_dialog(back="query.back")
        chosen = self.layers.get(layer)
        if chosen is None or not chosen.on or relation not in QUERY_RELATIONS or self.store.feature(of) is None:
            return Response(error=say("query.bad_choice"))
        metres = None
        if relation == "near":
            try:
                value = float(str(distance).strip().replace(",", ""))
            except ValueError:
                value = 0.0
            if not math.isfinite(value) or value <= 0:
                return Response(error=say("query.bad_distance"))
            metres = value * (formats.METRES_PER_MILE if self._units() == "imperial" else 1000.0)
        heading, found = self.query(layer, relation, of, metres)
        if not found:
            return Response(error=say("query.nothing", heading=heading[:1].lower() + heading[1:]))
        self.search_found = {f.id: f for f in found}   # all of it: Run report holds them (P4-T17ba4, DP235)
        self._search_unworded = frozenset()
        self.search_title = heading
        # The order the answer came in (P3-T32k): nearest first, a line's areas from its start, else by name.
        line = relation == "crossing" and self._geometry(self.store.feature(of)) == "line"
        self.search_order = "nearest" if relation == "near" else "from_start" if line else "name"
        text = say("query.done", heading=heading, count=f"{len(found):,}")
        return Response(panel_stale=True).speak(text, ASSERTIVE)

    def query(self, layer: str, relation: str, identifier: str, metres: float | None = None) -> tuple[str, list[Found]]:
        """A query's heading and answer (INF-9): the features of a layer that are inside, crossing, bordering,
        or within `metres` of the feature, as search results.

        * inside: the features the stored relationships put inside it, fully or partly, or crossing it (as
          browsing does, SRB-4).
        * crossing: for an area, the lines that cross it or run along its border, by name; for a line, the
          areas it passes through, in order from its start, said as "crossed by".
        * bordering: for an area, the areas of its layer sharing a border with it, and the lines along its
          border, by name; for a line, the areas it runs along the border of.
        * near: everything within the distance, inside counting as 0, nearest first (Store.within_distance).

        A point has nothing inside, crossing or bordering it, so only "near" finds anything for one."""
        holder = self.store.feature(identifier)
        name = words.name_after_of(holder.name)
        layer_name = self.layers.get(layer).name
        kind = self._geometry(holder)
        rel = self.store.relationships(identifier)
        if relation == "near":
            distance = words.distance_text(metres, self._units())
            heading = say("query.heading_near", layer=layer_name, distance=distance, name=name)
            found = []
            for f, apart in self.store.within_distance(layer, identifier, metres):
                text = f.name if apart <= 0 else say("query.item_near", name=f.name, of=name,
                                                     distance=words.distance_text(apart, self._units()))
                found.append(replace(f, description=text))
            return heading, found
        if relation == "inside":
            found = self.store.browse(layer, identifier) if kind == "area" else []
            return say("query.heading_inside", layer=layer_name, name=name), found
        if relation == "crossing":
            if kind == "line":
                return (say("query.heading_crossed_by", layer=layer_name, name=name),
                        self._found_of(rel.get("crosses", ()), layer, by_name=False))
            ids = [*rel.get("crossed_by", ()), *rel.get("along", ())] if kind == "area" else []
            return say("query.heading_crossing", layer=layer_name, name=name), self._found_of(ids, layer)
        heading = say("query.heading_bordering", layer=layer_name, name=name)
        if kind == "area":
            return heading, self._found_of([i for i, _km in self._next_of(rel, identifier)] + list(rel.get("along", ())),
                                           layer)
        if kind == "line":   # the areas whose border it runs along, among those it passes through or is in
            near = [*rel.get("crosses", ()), *(x[0] for x in rel.get("partly", ())), *rel.get("in", ())]
            ids = [i for i in near if identifier in self.store.relationships(i).get("along", ())]
            return heading, self._found_of(ids, layer)
        return heading, []

    def _found_of(self, identifiers, layer: str, by_name: bool = True) -> list[Found]:
        """The features of a layer among the identifiers, each once, as search results: by name, or as given."""
        out, seen = [], set()
        for identifier in identifiers:
            if identifier in seen:
                continue
            seen.add(identifier)
            if self.store.layer_of(identifier) != layer:   # from the table in memory: no record read
                continue
            area = self.store.feature(identifier)
            if area is None or area.layer != layer:
                continue
            point = area.record.get("point")
            out.append(Found(area.pack, area.id, area.name, layer, 0, point[1] if point else None,
                             point[0] if point else None, area.name, "", 0, 1.0))
        if by_name:
            out.sort(key=lambda f: (f.name.casefold(), f.id))
        return out
