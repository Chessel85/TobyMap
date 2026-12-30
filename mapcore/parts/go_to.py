"""Enter in the Information panel: going to an item, onto a line, a border or the coast (INF-10, NAV-5).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import bookmarks as bookmarks_mod, network_mode, panel as panel_table
from mapcore.commands import registry
from mapcore.describe import say
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response
from mapcore.report import is_report_line


class GoToCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _panel_spot(self, item: str | None, group: str | None, nearest: bool = False):
        """The item focused in the Information panel (or the one given), as (group, area, lat, lon, point): where
        Enter goes for it, and whether that is one point the item is about, such as an end of a shared border. None
        for a group heading. nearest keeps the point an item is heard from where it is gone to elsewhere."""
        self.panel()   # the items' places are kept as the panel is made
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        groups = [group] if group else registry.panel_groups()
        found = next(((g, self._spots[(g, item)]) for g in groups if (g, item) in self._spots), None)
        if found is None:
            return None
        group, (area, lat, lon, *point) = found
        if len(point) == 3 and not nearest:   # heard from one point, gone to another: a stretch of coast's half way (P3-T30b)
            lat, lon = point[1], point[2]
        return group, area, lat, lon, bool(point)

    def _panel_opener(self, item: str | None, group: str | None) -> dict | None:
        """The item that opens, {"group", "item"}: what the focus is on, or the item given, when it is a group's
        heading, a heading inside a group, or any other item that opens, such as a neighbour in Bordering (P6-T83).
        None for an item that does not open. The same feature can open in one group and not in another, so it is
        looked for in its own."""
        if not item:
            if not self.panel_on_item:
                return {"group": self.panel_at_group, "item": None}
            item, group = self.panel_item, self.panel_group
        for g in self.panel():
            if group is None or g["id"] == group:
                found = next((i for i in panel_table.walk(g["items"]) if i["id"] == item), None)
                if found is not None:
                    return {"group": g["id"], "item": item} if panel_table.opens(found) else None
        return None

    def _only_opens(self, opener: dict) -> bool:
        """Whether an item that opens has nothing for Enter to do: a heading, a measure, Colours and brightness. A
        neighbour, a stretch of coast, a line in Overlapping, and in shape mode the area and a group of islands, are
        also gone to or shown (P6-T83)."""
        item = opener["item"]
        if self.shape is not None:
            return not str(item).startswith(("shape:choice:", "shape:group:"))
        return (opener["group"], item) not in self._spots

    def _panel_go(self, item: str | None = None, group: str | None = None, click: bool = False, **_a) -> Response:
        """Enter on an item of the Information panel: go there, as a jump, so Alt+comma comes back
        (P2-T17k, INF-10, DP155). A point goes to the point; an area to its centre (centre_of), the
        one Within's distance is measured to (P4-T17ad); a line to the place its item is about, the
        nearest point or where it was crossed. The focus stays in the panel, on the heading of the
        group the item was in, as the group's items change with the place (P4-T14e). Right and Left open and
        close items, never Enter, which does nothing on one that only opens. A double click or double tap (click) does
        what Enter does, but opens or closes an item that only opens, as touch has no arrow keys (P6-T83)."""
        opener = self._panel_opener(item, group)
        if opener is not None and self._only_opens(opener):
            return Response(toggle_items=[opener] if click else [])
        if self.shape is not None:   # shape mode's panel (P6-T26)
            chosen = item or (self.panel_item if self.panel_on_item else None) or ""
            if is_report_line(chosen):   # the rest of a level of the Show group's tree (P6-T35)
                return self._reports.open(item=chosen)
            return self._shape_panel_go(chosen) if chosen.startswith("shape:") else Response()
        if is_report_line(item or (self.panel_item if self.panel_on_item else None)):   # P4-T17ba1, DP227
            return self._reports.open(item=item or self.panel_item)
        item_id = item or (self.panel_item if self.panel_on_item else None) or ""
        # A stretch of coast is gone to at its nearest point, on the coast, not half way along (P5-T2d).
        found = self._panel_spot(item, group, nearest=item_id.startswith("stretch:"))
        if found is None:   # an empty group's words, such as "Nothing nearby."
            return Response()
        group, area, lat, lon, point = found
        focus = self._heading_focus(group, item or self.panel_item)
        if isinstance(area, bookmarks_mod.Spot):   # a bookmark: its point (P4-T8c)
            r = self._go_to_bookmark(area)
            r.focus = focus
            return r
        was = self.world.network.network_type if self.world.network is not None else None
        if item_id.startswith("border:"):   # the nearest point of a neighbour's border (P5-T2d, DP274)
            r = self._go_to_border(area, lat, lon)
        elif item_id.startswith("stretch:"):
            r = self._go_to_coast(item_id, lat, lon)
        # A point of a line, such as a crossing, makes its line the current feature, as Enter on any other item of
        # a line does (P4-T14d, the PO's notes on checklist steps 6.5 and 7.4). A point about an area, such as an
        # end of a shared border, leaves the current feature as it is there.
        elif point and self._geometry(area) == "area":
            r = self._jump_to_point(area, lat, lon)
        else:
            r = self._go_to_item(area, lat, lon)
        if was is not None and self._network_left:   # onto another line of the same network: stay in it (DP283)
            r = self._network_stay(r, was)
        r.focus = focus   # the item's nearest heading (P4-T14e, P4-T17u)
        return r

    def _onto_network(self, feature, lat: float, lon: float, area: bool, coast: bool = False) -> tuple[float, float]:
        """The point on the network's own line nearest to (lat, lon), for a line or an area's border or the coast,
        so N can enter network mode there (P5-T2d, DP274): the item's place is measured on the map's drawing, which
        can be a little off the real line, or more at a wide scale. Where no network has the line within SNAP_M,
        the place is kept."""
        nets = self.store.network
        if not nets.types_at(lat, lon):
            return lat, lon
        found = network_mode.entry(nets, feature, lat, lon, area, within_m=network_mode.SNAP_M, coast=coast)
        return (found.on.lat, found.on.lon) if found is not None else (lat, lon)

    def _border_point(self, area) -> tuple[float, float, float, float] | None:
        """The nearest point of an area's border from where you are, on its own border's line in the network where
        there is one: (lat, lon, distance, bearing), or None where its shape is not found (P5-T2d)."""
        w = self.world
        near = self.store.measure(area, w.lat, w.lon, border=True)
        if near is None:
            return None
        lat, lon = self._onto_network(area, near.lat, near.lon, True)
        distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, lon)
        return lat, lon, distance, bearing

    def _its_border_item(self, area, heading) -> list[dict]:
        """A neighbour's first item when it is opened in Bordering (P5-T2d, DP274): the nearest point of its border,
        "Nearest point, 23 miles east". Enter goes there and makes the neighbour current, so N goes round it."""
        found = self._border_point(area)
        if found is None:
            return []
        lat, lon, distance, _bearing = found
        key = "bordering.its_border_here" if distance < HERE_M else "bordering.its_border"
        return [self._point_item("bordering", area, f"border:{area.id}", key, lat, lon, heading)]

    def _go_to_border(self, area, lat: float, lon: float) -> Response:
        """Enter on a neighbour's "Nearest point": a jump to that point, the neighbour made current, so N enters network
        mode on its border among the borders of its layer (P5-T2d, DP274)."""
        r = self._jump(lat, lon)
        self.areas = self._here()
        self.set_current_feature(area.id)
        r.panel_stale = r.details_stale = True
        return r.speak(say("panel.border_gone", name=area.name, place=self._place_text()), ASSERTIVE)

    def _go_to_coast(self, item_id: str, lat: float, lon: float) -> Response:
        """Enter on a stretch of coast in Bordering: a jump to its nearest point, on the coast's own line where the
        network has it, with the land Bordering is about made current and the coast chosen, so N enters network mode
        on the coast (P5-T2d)."""
        land = self.store.feature(item_id[len("stretch:"):].rsplit(":", 1)[0])
        if land is not None:
            lat, lon = self._onto_network(land, lat, lon, True, coast=True)
        r = self._jump(lat, lon)
        self.areas = self._here()
        if land is not None:
            self.set_current_feature(land.id)
            self._coast_chosen = self._current
        r.panel_stale = r.details_stale = True
        return r.speak(say("panel.coast_gone", place=self._place_text()), ASSERTIVE)

    def _heading_focus(self, group: str, item: str | None) -> dict:
        """Where the focus goes after Enter on an item: the heading nearest above it, the subgroup's, such as Walks
        or a bookmark list's, or the group's own heading when the item is straight under the group (P4-T17u)."""
        focus = {"region": "panel", "group": group, "heading": True}
        shown = next((g for g in self.panel(open=self.panel_open | {group}) if g["id"] == group), None)

        def find(items, near):
            for i in items:
                if i["id"] == item:
                    return near
                found = find(i.get("children") or [], i["id"] if panel_table.is_heading(i["id"]) else near)
                if found is not None:
                    return found
            return None
        near = find(shown["items"], None) if shown and item else None
        if near:
            focus["item"] = near
        return focus

    def _jump_to_point(self, area, lat: float, lon: float) -> Response:
        """Enter on an item about one point, such as an end of a shared border (P3-T24f): go to that point, as a
        jump, and say the place there. The current feature stays as it was there."""
        r = self._jump(lat, lon)
        self.areas = self._here()
        r.panel_stale = r.details_stale = True
        return r.speak(self._place_text(), ASSERTIVE)

    def _own_point(self, area, lat: float, lon: float) -> tuple[float, float]:
        """The point Enter goes to for an item's feature: a point or line, the item's place; an area, its centre
        (centre_of, P4-T17ad), as search and hierarchy mode use: the centre of its bounding box can be outside it, as for the
        Moselle condominium, a long strip of river (P3-T19g, checklist 13.2)."""
        layer = self.layers.get(area.layer)
        if (layer is None or layer.geometry == "area") and area.record.get("bbox"):
            return self._point_of(area)
        return lat, lon

    def _go_to_item(self, area, lat: float, lon: float) -> Response:
        """Go to an item's feature as a jump: a point or line to the item's place, an area to its own point. It
        becomes the current feature, as after search or hierarchy mode, and its name is said before the place
        there, so Enter on Winchester says "Winchester", not only "Hampshire" (P3-T19a, LOC-4)."""
        lat, lon = self._own_point(area, lat, lon)
        if self._geometry(area) == "line":   # onto the network's own line, ready for N (P5-T2d, DP274)
            lat, lon = self._onto_network(area, lat, lon, False)
        r = self._jump(lat, lon)
        self.areas = self._here()
        self.set_current_feature(area.id)
        r.panel_stale = r.details_stale = True
        place = self._place_text()
        text = place if self.areas and self.areas[0].id == area.id else say("panel.gone", name=area.name, place=place)
        return r.speak(text, ASSERTIVE)
