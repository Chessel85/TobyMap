"""Hierarchy mode, and the switch between the ways of moving (NAV-4, NAV-11; architecture 7.6).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore.describe import describer, say, words
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, _touches, centre_of
from mapcore.panel import HEADING_PREFIX
from mapcore.report import PANEL_FIRST
from mapcore.world.state import nearest_index

MAIN_LAND_FIT = 0.9   # how much of the way to its main land's far edge the view must reach (DP335)


class HierarchyCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Hierarchy mode (P3-T6a; NAV-4, NAV-11, LOC-4, DP77, architecture 7.6) ---------------------------
    # The arrow keys move between features: Up to the area that holds the current feature, Down into what
    # it holds, Left and Right round its neighbours. Each move is a jump to the feature's own point, zoomed
    # to fit it, so Alt+comma comes back with the zoom as it was.

    def _mode_toggle(self, **_a) -> Response:
        """M: stepping or hierarchy mode, and back (NAV-11, the PO's key list). Neither moves you. Entering
        hierarchy mode names the current feature, the smallest area here at first."""
        w = self.world
        if w.network is not None:   # M leaves network mode too, as N does (DP283)
            return self._network_leave(Response(panel_stale=True, details_stale=True, settings_changed=True))
        w.movement_mode = "stepping" if w.movement_mode == "hierarchy" else "hierarchy"
        self._across = None
        r = Response(panel_stale=True, settings_changed=True)
        if w.movement_mode == "stepping":
            return r.speak(say("hierarchy.stepping"), ASSERTIVE)
        current = self.current_feature
        return r.speak(say("hierarchy.on", name=current.name) if current else say("hierarchy.on_nothing"), ASSERTIVE)

    def _hierarchy_key(self, direction: str, held: bool) -> Response:
        if held:   # a held arrow does not repeat in hierarchy mode: each move is a jump
            return Response()
        if self.current_feature is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return {"north": self._hierarchy_up, "south": self._hierarchy_down,
                "west": lambda: self._hierarchy_across(-1), "east": lambda: self._hierarchy_across(+1)}[direction]()

    def _parents(self, feature) -> list:
        """The next areas up from a feature (NAV-4): of the areas that hold it fully, from layers that are on,
        those holding none of the others. One is the way up; two or more, neither inside the other, are the
        ambiguous up. Areas that are the same land as the feature are not its parents (DP71), and of two
        parents that are the same land only the first is kept."""
        rel = self.store.relationships(feature.id)
        same = set(rel.get("same", ()))
        parents = [a for a in (self.store.feature(i) for i in rel.get("in", ()) if i not in same)
                   if a is not None and self._layer_on(a)]
        holders: set = set()
        for a in parents:
            holders.update(self.store.relationships(a.id).get("in", ()))
        out, seen = [], set()
        for a in parents:
            if a.id in holders or a.id in seen:
                continue
            out.append(a)
            seen.update(self.store.relationships(a.id).get("same", ()))
        return out

    def _hierarchy_up(self) -> Response:
        current = self.current_feature
        parents = self._parents(current)
        if not parents:
            return Response().earcon("blocked").speak(say("hierarchy.top", name=current.name), ASSERTIVE)
        if len(parents) == 1:
            return self._hierarchy_go(parents[0], parents[0].name)
        r = self._choose(say("hierarchy.up_title", name=current.name), say("hierarchy.up_help", name=current.name),
                         [say("hierarchy.choice", name=p.name, type=self._type_text(p)) for p in parents],
                         [("feature", p.id) for p in parents])
        return r.earcon("ambiguous_up")

    def _hierarchy_down(self) -> Response:
        """Down: the kinds of visible feature inside the current one, each with its count, the same list as
        Contains (INF-4); then, once a kind is chosen, its features. Cities and towns are there whatever the view,
        their first PANEL_FIRST in Contains' order, found when chosen (P6-T123)."""
        current = self.current_feature
        counts, held = self.store.contents_counts(current.id)   # with the islands in a water (P3-T32g)
        places = self._whole_places(current, held or {})
        kinds = self._contained_upto(current, None, apart=places)[0]
        if places:
            order = [layer.id for layer in self.layers.layers()]
            kinds = {k: kinds.get(k) for k in sorted({*kinds, *places}, key=order.index)}   # None: not found yet
        if not kinds:
            return Response().earcon("blocked").speak(say("contains.none", name=current.name), ASSERTIVE)
        # Only the counts are said now; a kind's items are made when it is chosen, so Down from Europe does not
        # make tens of thousands of items to list 41 countries (P3-T20b). Each is measured already (P3-T29c).
        self._down = {"name": current.name, "id": current.id,
                      "kinds": {k: (self.layers.get(k).name, nears) for k, nears in kinds.items()}}
        # Each line says what it counts: those shown at this zoom, and all inside, from the stored counts, when
        # the size rule leaves some out (P3-T25a, DP204, DP188): "Islands: 11 shown at this zoom, 109,292 in all".
        # The totals are "held", those wholly inside, as Down lists (item 4a); a pack written before it has only
        # "counts", which take in those partly inside too, so it says those, as before, until it is rebuilt.
        totals = held if held is not None else counts
        lines = []
        for k, (name, areas) in self._down["kinds"].items():
            if k in places:
                total = places[k]
                lines.append(say("contains.heading", layer=name, count=total) if total <= PANEL_FIRST else
                             say("hierarchy.down_first", layer=name, count=PANEL_FIRST, total=f"{total:,}",
                                 order=self._order_words("contains", self.order_of("contains", HEADING_PREFIX + k))))
                continue
            total = self._inside_total(current, k, totals)[1]
            lines.append(say("hierarchy.down_line", layer=name, count=f"{len(areas):,}", total=f"{total:,}") if total > len(areas)
                         else say("contains.heading", layer=name, count=len(areas)))
        return self._choose(say("hierarchy.down_title", name=current.name), say("hierarchy.down_help"), lines,
                            [("kind", k) for k in kinds])

    def _hierarchy_across(self, step: int) -> Response:
        """Left and Right: round the current feature's neighbours, clockwise from ahead (NAV-4, INF-2): first
        those sharing a border, with its length, then those that nearly touch. The neighbours are those of
        the feature you started from, so Right after Right goes on round it; any other move starts again
        from the feature you are on. Each is said as Bordering says it, from where you started."""
        w = self.world
        cycle = self._across
        if cycle is None or cycle["at"] != (w.lat, w.lon):
            cycle = self._across_cycle()
            if not cycle["items"]:
                return Response().earcon("blocked").speak(say("bordering.none", name=cycle["name"]), ASSERTIVE)
        n = len(cycle["items"])
        cycle["index"] = (step - 1) // 2 % n if cycle["index"] is None else (cycle["index"] + step) % n
        area, text = cycle["items"][cycle["index"]]
        r = self._hierarchy_go(area, text)
        cycle["at"] = (w.lat, w.lon)
        self._across = cycle
        return r

    def _across_cycle(self) -> dict:
        current = self.current_feature
        w = self.world
        heading = describer.words_facing(w, self.settings)
        ahead = describer.facing(w) or 0.0
        units, style = self._units(), self.settings["bearing"]
        neighbours = self._neighbours(self.store.relationships(current.id), current.id)
        # The direction of each neighbour's nearest point, as Bordering says it, and in the same order (P3-T32m).
        nears = self._measured([a for _k, a, _km in neighbours])
        found = []
        for key, area, km in neighbours:
            *_, bearing, inside = self._nearest_of(area, nears.get(area.id))
            direction = say("overlapping.where_inside") if inside else words.direction_text(bearing, style, heading)
            if key == "bordering.near" and _touches(km):
                text = say("hierarchy.across_touches", name=area.name, direction=direction)
            else:
                field = "length" if key == "bordering.item" else "across"
                text = say("hierarchy.across" if key == "bordering.item" else "hierarchy.across_near",
                           name=area.name, direction=direction, **{field: words.distance_text(km * 1000.0, units)})
            found.append(((bearing - ahead) % 360.0, area.name.casefold(), area, text))
        found.sort(key=lambda f: f[:2])
        return {"name": current.name, "items": [(a, t) for *_, a, t in found], "index": None, "at": None}

    def _point_of(self, area) -> tuple[float, float]:
        """Where hierarchy mode puts you for a feature: its centre (centre_of). As (lat, lon)."""
        return centre_of(area.record)

    def _fit_zoom(self, area, lat: float, lon: float) -> float | None:
        """The closest zoom whose view, round the feature's point, reaches its bounding box's edges north,
        south, east and west of it (DP77). None for a place, which keeps the zoom."""
        if self._geometry(area) == "point" or not area.record.get("bbox"):
            return None
        # A country's main land only: the United States without Alaska and Hawaii (DP335). It may run over the
        # view by a tenth, or the United States, 2,740 km to its far edge, would be shown at 10,000 km, not 2,500.
        main = area.record.get("main_box")
        west, south, east, north = main or area.record["bbox"]
        far = max(geodesy.inverse(lat, lon, edge_lat, edge_lon)[0]
                  for edge_lat, edge_lon in ((north, lon), (south, lon), (lat, west), (lat, east)))
        if main:
            far *= MAIN_LAND_FIT
        zooms = self.world.zoom_list
        return next((z for z in zooms if z >= far), zooms[-1])

    def _hierarchy_go(self, area, text: str) -> Response:
        """Move to a feature, as a jump: to its point, zoomed to fit it (DP77). The step changes only when it
        is linked to the zoom. It becomes the current feature (LOC-4), and is said, with the zoom."""
        lat, lon = self._point_of(area)
        r = self._jump(lat, lon, zoom_m=self._fit_zoom(area, lat, lon))
        w = self.world
        if w.link:
            w.step_index = nearest_index(w.step_list, w.zoom_m / 4)
        self.areas = self._here()
        self.set_current_feature(area.id)
        self._across = None
        if self.settings["say_zoom_step"]:
            text = say("hierarchy.moved", text=text,
                       zoom=say("movement.zoom_only", zoom=words.view_text(w.zoom_m, self._units())))
        return r.speak(text, ASSERTIVE)

    def _choose(self, title: str, help_text: str, lines: list[str], choices: list[tuple],
                go: str = "hierarchy.choose") -> Response:
        """A list to choose from, with Cancel (ACC-7): the ambiguous up and the down lists. The shell runs
        hierarchy.choose with the index of the line chosen; Cancel runs nothing, so you stay."""
        self._choices = choices
        return Response(dialog={"kind": "choose", "title": title, "help": help_text, "lines": lines,
                                "text": "\n".join(lines), "go": go, "current": 0,
                                "cancel": say("ui.cancel")})

    def _hierarchy_choose(self, index: int = -1, **_a) -> Response:
        """A line chosen in the ambiguous up or a down list: go to that feature, or list that kind's
        features."""
        if not 0 <= index < len(self._choices):
            return Response().earcon("blocked")
        kind, value = self._choices[index]
        if kind == "kind":
            label, nears = self._down["kinds"][value]
            heading = describer.words_facing(self.world, self.settings)
            if nears is None:   # cities and towns, in their order already (P6-T123)
                holder = self.store.feature(self._down["id"])
                children = self._near_items("contains", self._places_inside(holder, value), heading)
            else:
                children = self._sorted("contains", self._near_items("contains", nears, heading),
                                        self.panel_sorts.get("contains"))
            return self._choose(say("hierarchy.kind_title", kind=label, name=self._down["name"]),
                                say("hierarchy.kind_help"), [c["label"] for c in children],
                                [("feature", c["id"]) for c in children])
        area = self.store.feature(value)
        if area is None:
            return Response().earcon("blocked")
        return self._hierarchy_go(area, area.name)

    def _focus_back(self, item: str | None = None) -> dict | None:
        """Where the focus goes once Go to's or the bearing's box has its answer: back to the
        Information panel or Details if it was opened there (P2-T17k, desktop checklist 10.5). In
        the panel, after a jump, the first item of the same group, as its items have changed. From
        the map or a menu, None: the shell's box closes into the map."""
        if self._answer_to == "details":
            return {"region": "details"}
        if self._answer_to == "panel":
            return {"region": "panel", "group": self.panel_at_group or "within", "item": item}
        return None
