"""The Information panel: its groups, their headings, counts and orders, and the items chosen in it
(INF-1, INF-3, INF-10; user experience description section 6).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from mapcore import panel as panel_table
from mapcore.commands import registry
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M, ON_LINE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, _unparished, centre_of
from mapcore.shape.commands import SHAPE_GROUPS


class PanelCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def panel(self, open: Iterable[str] | None = None) -> list[dict]:
        """The Information panel groups (UX section 6, P3-T4a), as plain data, in the registry's order.

        open is the set of groups the shell has open; it is kept until the next call that gives it.
        A lazy group (mapcore/panel.py) is filled only when it is open or the focus is in it; otherwise
        it comes with "filled" False, no items and a heading with no count, and the shell shows it as a
        group that can be opened. Opening it, the shell asks again with it in open."""
        if open is not None:
            self.panel_open = frozenset(open)
        if self.shape is not None:   # shape mode's groups (P6-T26)
            return self._shape_groups()
        wanted = self.panel_open | ({self.panel_at_group} if self.panel_at_group else set())
        if self._crossed_waiting is not None and self._crossed_wanted():
            # Passed over opened: the last move's search, kept while it was closed, is done now (DP234).
            self._crossed_job, self._crossed_waiting = self._crossed_waiting, None
        current = self.current_feature
        base = self._panel_base()
        out, cached = [], base["lazy"]
        # A lazy group is made again when the place, a setting, the current feature or the way you face
        # changes, as its bearing order is clockwise from ahead.
        context = (base["key"], current.id if current else None, describer.facing(self.world),
                   frozenset(layer.id for layer in self.layers.layers() if layer.on), tuple(self.search_found),
                   self.search_title, self.panel_open.difference(panel_table.GROUPS), self._bookmarks_rev,
                   id(self.current_bookmark))
        for gid in registry.panel_groups():
            g = panel_table.GROUPS[gid]
            if g.lazy and gid not in wanted:
                out.append(self._closed_group(gid, current))
                continue
            if gid in base["groups"]:
                out.append(base["groups"][gid])
                continue
            hit = cached.get(gid)
            # Which of a long list are shown follows its order, so a group with one cut short, or of bookmarks, which
            # are ordered where they are made, is made again for a new order; any other is only sorted (P6-T103).
            orders = self._orders_of(gid)
            if hit is None or hit[0] != context or (hit[1] != orders and (
                    gid == "bookmarks" or any(i.get("report") for i in panel_table.walk(hit[2]["items"])))) or any(
                    i.get("unlisted") and (gid, i["id"]) in self._subgroups for i in hit[2]["items"]):   # now open
                hit = cached[gid] = (context, orders, self._fill_group(gid, current, base["heading"]))
            out.append(hit[2])
        self._in_subgroup = {}
        return [self._with_subgroups(self._in_chosen_order(self._with_active(g))) for g in out]

    # Subgroups open and closed (P6-T104) ------------------------------------------------------------

    def open_subgroup(self, group: str, heading: str, open: bool) -> None:
        """The shell says the user, or the focus going to an item, opened or closed a subgroup. The core keeps it, as
        the core also closes them; each heading's "open" is what the shell then shows."""
        if self.shape is not None:
            return   # shape mode's own groups stay as the shell has them
        if open:
            self._subgroups.setdefault((group, heading), None)
        else:
            self._subgroups.pop((group, heading), None)

    def _subgroup_open(self, gid: str, heading: str, total: int) -> bool:
        """Whether a subgroup is open. One of more than LONG items that is open is closed here when what it lists, or
        its order, has changed since it was listed, as listing it again at every move is slow; but not the one the
        panel's focus is in (the PO, 31 December 2026). Asked before a list is made, so one that closes is not made."""
        key = (gid, heading)
        if key not in self._subgroups:
            return False
        now = self._subgroup_made_from(gid, heading)
        was = self._subgroups[key]
        if was is not None and was != now and total > panel_table.LONG and key != self._focus_subgroup:
            del self._subgroups[key]
            return False
        self._subgroups[key] = now
        return True

    def _subgroup_made_from(self, gid: str, heading: str) -> tuple:
        """What a subgroup's list and its order depend on: a difference is a change to it."""
        how, w, current = self.order_of(gid, heading), self.world, self.current_feature
        own = {"crossed": (self._crossed_gen, id(self.crossed)), "bookmarks": self._bookmarks_rev}.get(gid)
        return (how, w.lat, w.lon, w.zoom_m, describer.facing(w) if how == "bearing" else None,
                current.id if current is not None else None, id(self.current_bookmark), tuple(self.map_size),
                frozenset(layer.id for layer in self.layers.layers() if layer.on), own)

    def _with_subgroups(self, g: dict) -> dict:
        """The group with each heading inside it saying whether it is open, and a long closed one with no items, only
        how many there are: the shell shows it can be opened, and opening it lists them."""
        items = []
        for i in g["items"]:
            if panel_table.is_heading(i["id"]) and "total" in i:
                is_open = self._subgroup_open(g["id"], i["id"], i["total"])
                i = dict(i, open=is_open)
                if not is_open and i["total"] > panel_table.LONG:
                    i.update(label=i["closed_label"], children=[], expandable=True)
                for c in panel_table.walk(i["children"]):
                    self._in_subgroup[(g["id"], c["id"])] = i["id"]
            items.append(i)
        return dict(g, items=items)

    def _with_active(self, g: dict) -> dict:
        """Within with the current feature said first as Active, and bold, and its name in the
        heading, "Within: England, 8 items" (P6-T83, INF-10, LOC-4), as a copy. None is marked at a current bookmark, or where the current feature is not in the list."""
        current = self.current_feature if g["id"] == "within" and self.current_bookmark is None else None
        active = next((i for i in g["items"] if current is not None and i["id"] == current.id), None)
        if active is None:
            return g
        heading = say("panel.active_heading", group=say("panel.within"), name=active["name"])
        return dict(g, label=self._count_label(heading, g["items"]), items=[dict(i, label=say("panel.active", what=i["label"]), bold=True) if i["id"] == current.id
                              else i for i in g["items"]])

    def _orders_of(self, gid: str) -> tuple:
        """A group's order and those chosen for its subgroups alone, as which items a long list shows follows them
        (DP338, P6-T103)."""
        return (self._sort_of(gid),) + tuple(sorted((k, v) for k, v in self.panel_sorts.items() if k.startswith(gid + "/")))

    def _sort_cycle(self, gid: str) -> tuple[str, ...]:
        """The orders Ctrl+S goes through for a group: name, distance, bearing, with "natural" first for a
        group with an order of its own (P3-T4d, UX 6.1). Within has only its own, smallest first (P6-T104). The Bookmarks group has "route" first while a list is a
        route (P4-T17bg)."""
        if gid == "within":
            return ("natural",)
        if gid == "bookmarks":
            return (("route",) if self._has_route() else ()) + panel_table.SORTS
        return (("natural",) if self._natural_order(gid) else ()) + panel_table.SORTS + \
            panel_table.sizes_of(self._flat_size(gid))

    def _flat_size(self, gid: str) -> str | None:
        """The order by size of a group whose own items are all areas or all lines (DP338): Bordering's neighbours,
        and Search when everything found is one or the other, as after browsing Hawaii's islands."""
        if gid == "bordering":
            return "area"
        if gid != "search":
            return None
        found = {self._size_of_layer(layer) for layer in {f.layer for f in self.search_found.values()}}
        return found.pop() if len(found) == 1 else None

    def _size_of_layer(self, layer_id: str) -> str | None:
        layer = self.layers.get(layer_id)
        return {"area": "area", "line": "length"}.get(layer.geometry) if layer is not None else None

    def _subgroup_cycle(self, gid: str, heading: str) -> tuple[str, ...]:
        """The orders Ctrl+S goes through for one subgroup (DP338): its group's, with largest and
        smallest first for a layer of areas, and longest and shortest first for lines (P6-T104). `heading` is the subgroup's id, such as "heading:islands"."""
        if gid == "bookmarks":
            li = int(heading.rsplit(":", 1)[1])
            route = li < len(self.bookmarks.lists) and self.bookmarks.lists[li].route
            return (("route",) if route else ()) + panel_table.SORTS
        key = heading.rsplit(":", 1)[1]
        size = {"heading:overlapping:crossing": "length", "heading:overlapping:along": "length",
                "heading:overlapping:passes": "area"}.get(heading) or self._size_of_layer(key)
        return tuple(how for how in self._sort_cycle(gid) if how not in panel_table.SIZES) + \
            panel_table.sizes_of(size)

    def subgroup_sort(self, gid: str, heading: str) -> str | None:
        """The order chosen for one subgroup alone, or None where it follows its group's (DP338)."""
        how = self.panel_sorts.get(f"{gid}/{heading}")
        return how if how is not None and how in self._subgroup_cycle(gid, heading) else None

    def _subgroup_at(self) -> str | None:
        """The id of the subgroup the focus is in, on its heading or on an item under it; None on the group's own
        heading or an item straight under the group."""
        if self.shape is not None or not self.panel_on_item:
            return None
        items = next((g["items"] for g in self.panel() if g["id"] == self.panel_at_group), [])
        for i in items:
            if panel_table.is_heading(i["id"]) and panel_table.opens(i) and (
                    i["id"] == self.panel_item
                    or any(c["id"] == self.panel_item for c in panel_table.walk(i["children"]))):
                return i["id"]
        return None

    def largest_items(self, gid: str, items: list[dict], how: str, most: int | None = None) -> list[dict]:
        """Items by size, largest or smallest first (P6-T104): by area, or by length measured on the line's shape
        (DP338). One with no size comes last, as it was made. With `most`, that many: for lines, those reaching
        farthest end to end, or least far, so only their lengths are measured."""
        up = how.endswith(panel_table.SIZE_UP)
        def feature(i):
            spot = self._spots.get((gid, i["id"]))
            return spot[0] if spot else self.store.feature(i["id"])

        def record(i):
            return getattr(feature(i), "record", None) or {}

        def in_order(size):
            sized = [(float(size(i) or 0.0), i) for i in items]
            return [i for _s, i in sorted(sized, key=lambda x: (x[0] <= 0.0, x[0] if up else -x[0]))]

        if how.startswith("area"):
            return in_order(lambda i: record(i).get("area_km2"))[:most]
        if most is not None and len(items) > most:
            items = in_order(lambda i: record(i).get("width_km"))[:most]
        return in_order(lambda i: self.store.length_km(feature(i)) if record(i) else 0.0)

    def _ordered(self, gid: str, items: list[dict], how: str) -> list[dict]:
        return self.largest_items(gid, items, how) if how in panel_table.SIZES else self._sorted(gid, items, how)

    def _has_route(self) -> bool:
        return any(lst.route and lst.on for lst in self.bookmarks.lists)

    def _natural_order(self, gid: str) -> bool:
        """Whether a group's items are made in an order of their own, for Ctrl+S to offer:
        for Overlapping about a line, the order the line meets the areas from its start (P3-T29e, INF-6); Search's
        best match first, a line's areas from its start, or a query's nearest to the feature it asks about, which
        is not nearest to you (P3-T32k)."""
        if gid == "overlapping":
            current = self.current_feature
            return current is not None and self._geometry(current) == "line"
        return gid == "search" and self.search_order != "name"

    def _sort_of(self, gid: str) -> str:
        """A group's order: the one chosen with Ctrl+S, kept until TobyMap closes, else nearest first (P6-T103), but
        route order while a bookmark list is a route (P4-T17bg, DP236)."""
        how = self.panel_sorts.get(gid)
        if how is not None and how in self._sort_cycle(gid):
            return how
        if gid == "within":
            return "natural"
        return "route" if gid == "bookmarks" and self._has_route() else panel_table.DEFAULT_SORT

    def order_of(self, gid: str, heading: str) -> str:
        """A subgroup's order: its own, if one was chosen for it, else its group's."""
        return self.subgroup_sort(gid, heading) or self._sort_of(gid)

    def _whole_order(self, ids: list[str], how: str, names: list | None = None) -> list[str]:
        """A whole list of features in an order, however long, so that a list too long to show starts with the first
        of them all (P6-T103): by name; clockwise from ahead by each one's centre, as Run report has it; or by size.
        "natural" is as given, and so is "distance", as the callers have the features nearest first. `names` are
        theirs, if known; else they are read."""
        if how in panel_table.SIZES:
            return self.store.largest_first(ids, how)
        if how == "name":
            names = self.store.names_of(ids) if names is None else names
            return [i for _n, i in sorted((str(n or "").casefold(), i) for n, i in zip(names, ids))]
        if how == "bearing":
            w = self.world
            lats, lons, _found = self.store.centres_of(ids)   # from the feature table (P4-T17ad)
            distances, bearings = geodesy.inverse_many(w.lat, w.lon, lats, lons)
            clockwise = (np.asarray(bearings) - (describer.facing(w) or 0.0)) % 360.0
            return [ids[k] for k in np.lexsort((np.asarray(distances), clockwise)).tolist()]
        return list(ids)

    def _in_chosen_order(self, g: dict) -> dict:
        """The group with its items in its order, as a copy, so the cache keeps them as they were made. Items under a
        heading are sorted within it; the headings stay in the layers' order."""
        if not g["items"]:
            return g   # no items, no order: "Nearby, no items"
        how = None if g["id"] == "bookmarks" else self._sort_of(g["id"])   # Bookmarks is ordered where it is made
        # The heading says the order after its count, made here so that it follows Ctrl+S and the cache is
        # kept (P3-T29g, INF-10). Headings inside the group keep their own words.
        label = say("panel.ordered", label=g["label"], order=self._order_words(g["id"], self._sort_of(g["id"])))
        g = dict(g, label=label)
        items = [self._subgroup_in_order(g["id"], i, how) if i.get("children") is not None else i for i in g["items"]]
        if how is None:
            return dict(g, items=items)
        # Items not under a heading are sorted among themselves, before the headings, as Bordering's neighbours
        # come before its Shores and Coast (P3-T24e).
        plain = [i for i in items if not panel_table.is_heading(i["id"])]
        if plain:
            items = self._ordered(g["id"], plain, how) + [i for i in items if panel_table.is_heading(i["id"])]
        return dict(g, items=items)

    def _subgroup_in_order(self, gid: str, item: dict, how: str | None) -> dict:
        """A heading's items in the order chosen for it alone, which its heading then says, "Islands, 5 of 86 shown,
        largest first" (DP338); else in the group's."""
        own = self.subgroup_sort(gid, item["id"]) if panel_table.is_heading(item["id"]) else None
        if own is not None:
            order = self._order_words(gid, own)
            item = dict(item, label=say("panel.ordered", label=item["label"], order=order),
                        closed_label=say("panel.ordered", label=item["closed_label"], order=order))
            how = None if gid == "bookmarks" else own   # a bookmark list is put in order where it is made
        elif not panel_table.is_heading(item["id"]) and gid not in self.panel_sorts:
            how = None   # what an item opens to, such as a border's nearest point and ends, stays as made until Ctrl+S
        return item if how is None else dict(item, children=self._sorted_lines_last(gid, item["children"], how))

    def _sorted_lines_last(self, gid: str, items: list[dict], how: str) -> list[dict]:
        """Items sorted, with a line that is not a feature, such as Shores' "29,472 more", kept last (P4-T17q)."""
        lines = [i for i in items if panel_table.is_heading(i["id"])]
        return self._ordered(gid, [i for i in items if not panel_table.is_heading(i["id"])], how) + lines

    def _order_words(self, gid: str, how: str) -> str:
        """The words for a group's order: "by distance", "smallest first" (P3-T29g)."""
        if how == "natural":
            key = f"panel.order_natural_{gid}"
            if gid == "overlapping" or (gid == "search" and self.search_order == "from_start"):
                return say("overlapping.order_from_start")
            if gid == "search":   # as the search ranked them, or nearest first (P3-T32k)
                return say("panel.order_natural_nearest" if self.search_order == "nearest"
                           else "panel.order_natural_search")
            return say(key) if gid == "within" else say("panel.order_natural")
        if how == "route":
            return say("panel.order_route" if all(l.route for l in self.bookmarks.lists if l.on and l.bookmarks)
                       else "panel.order_route_mixed")
        if how == "bearing" and describer.facing(self.world) is None:
            return say("panel.order_bearing_north")
        return say(f"panel.order_{how}")

    def _sort(self, step: int, **_a) -> Response:
        """Ctrl+S and Ctrl+Shift+S in the Information panel: the next or the previous order for the group
        the focus is in. The focus goes to the group's heading, which now says the order (P3-T29g, INF-10).
        From an item the focus moving makes the screen reader say the heading, so nothing is spoken. With
        the focus already on the heading nothing moves, so the heading is said here, once.

        In a subgroup, such as Contained by's Islands, only that subgroup is sorted, and the focus goes to its heading
        (DP338). On the group's heading, every subgroup takes the group's order again."""
        gid = self.panel_at_group or "within"
        heading = self._subgroup_at()
        if heading is not None:
            return self._sort_subgroup(gid, heading, step)
        cycle = self._sort_cycle(gid)
        if len(cycle) == 1:   # Within: nothing to change, so the focus stays (P6-T104)
            return Response().speak(say("panel.one_order", group=say(f"panel.{gid}"),
                                        order=self._order_words(gid, cycle[0])), ASSERTIVE)
        how = cycle[(cycle.index(self._sort_of(gid)) + step) % len(cycle)]
        self.panel_sorts = {k: v for k, v in self.panel_sorts.items() if not k.startswith(gid + "/")}
        self.panel_sorts[gid] = how
        on_heading = not self.panel_on_item
        response = self._go_to_group(gid)
        if on_heading:
            label = next(g["label"] for g in self.panel() if g["id"] == gid)
            response.speak(label, ASSERTIVE)
        return response

    def _sort_subgroup(self, gid: str, heading: str, step: int) -> Response:
        cycle = self._subgroup_cycle(gid, heading)
        now = self.subgroup_sort(gid, heading) or self._sort_of(gid)
        # A group's order its subgroup does not have, as route order for a list that is not a route: from the start.
        how = cycle[(cycle.index(now) + step) % len(cycle)] if now in cycle else cycle[0 if step > 0 else -1]
        self.panel_sorts[f"{gid}/{heading}"] = how
        response = Response(focus={"region": "panel", "group": gid, "item": heading}, panel_stale=True)
        if self.panel_item == heading:   # the focus does not move, so its heading is said here
            items = next(g["items"] for g in self.panel() if g["id"] == gid)
            response.speak(next((i["label"] for i in items if i["id"] == heading), ""), ASSERTIVE)
        return response

    def _step_group(self, step: int) -> Response:
        """Ctrl+Down and Ctrl+Up in the Information panel: the next or previous group's heading, from an item or
        a heading (P4-T17ak). At the last or first group the focus stays on that heading and it is said, as the
        focus would not move to make the screen reader say it."""
        ids = registry.panel_groups() if self.shape is None else list(SHAPE_GROUPS)   # P6-T66
        here = self.panel_at_group if self.panel_at_group in ids else ids[0]
        there = ids.index(here) + step
        if not 0 <= there < len(ids):
            response = self._go_to_group(here)
            response.speak(next(g["label"] for g in self.panel() if g["id"] == here), ASSERTIVE)
            return response
        return self._go_to_group(ids[there])

    def _go_to_group(self, group: str) -> Response:
        """Shift and a number: go to that group (INF-10, DP109). The focus is then in it, so a lazy
        group is filled, whether or not the shell has it open yet."""
        if self.shape is not None:
            return self._shape_go_to_group(group)
        self.panel_at_group = group
        # On the group's heading, opened, so its count is heard first (P3-T19c, checklist 6.3).
        return Response(focus={"region": "panel", "group": group, "heading": True}, panel_stale=True)

    def _closed_group(self, gid: str, current) -> dict:
        """A lazy group not yet opened: its heading, with no count, and no items."""
        return {"id": gid, "label": self._heading_name(gid, current), "items": [], "empty": None,
                "filled": False}

    def _heading_name(self, gid: str, current) -> str:
        """The group's name, with the current feature's for a group about it: "Bordering France"."""
        name = say(f"panel.{gid}")
        if gid == "search" and self.search_title:   # after a query: "Rivers crossing Germany" (P3-T10a)
            return self.search_title
        if panel_table.GROUPS[gid].about_current and current is not None and self.current_bookmark is None:
            if gid == "overlapping" and self._geometry(current) == "line":   # DP231, P4-T17bd
                return say("overlapping.heading_line", name=current.name)
            return say("panel.about", group=name, name=current.name)
        return name

    def _fill_group(self, gid: str, current, heading: float | None) -> dict:
        """A lazy group, filled. Each filler gives its items, and keeps each item's place for Enter and
        Space in self._spots, under (group, item id). A group about the current feature is empty where
        there is none, as at a place in no area."""
        name = self._heading_name(gid, current)
        mark = self.current_bookmark
        if panel_table.GROUPS[gid].about_current and mark is not None:   # a point has no relationships (P4-T8d)
            items, empty = [], say("bookmark_current.group", name=mark.name)
        elif panel_table.GROUPS[gid].about_current and current is None:
            items, empty = [], say("place.none")
        else:
            items, empty = getattr(self, f"_group_{gid}")(current, heading)
        if gid != "search":
            self._apart_items(items)
        label = self._count_label(name, items)
        if items and items[-1].get("report"):   # the first PANEL_FIRST, then Run report: the count is of them all
            label = self._count_label(name, self._reports.lists[items[-1]["id"]][3])
        return {"id": gid, "label": label, "items": items, "empty": empty, "filled": True}

    def _spot_of(self, area) -> tuple[float, float]:
        """Where Enter goes for a feature in a group about the current feature, and where Space hears it
        from: an area's centre, as Within's (DP155, P4-T17ad); a point's own point; a line's point on it."""
        return centre_of(area.record)

    def _near_items(self, gid: str, nears: list, heading: float | None) -> list[dict]:
        """Items for many features at once, each already measured to its nearest point (Store.nearest_many), as
        Contains and Down list them (P3-T29c, INF-4): "River Itchen, 4.5 kilometres north-west"; an area you are
        in, "Hampshire, you are inside"; a line or a place where you are, "River Itchen, here". Enter and Space use
        that nearest point."""
        out = []
        for near in nears:
            area = near.area
            if self._geometry(area) == "area":
                key = "contains.inside" if near.inside else "contains.item"
            else:
                key = "contains.here" if near.distance_m < HERE_M else "contains.item"
            self._spots[(gid, area.id)] = (area, near.lat, near.lon)
            out.append(self._item_at(gid, area, area.id, key, near.lat, near.lon, heading, near.distance_m,
                                     near.bearing_deg))
        return out

    def _item_at(self, gid: str, area, item_id: str, label_key: str, lat: float, lon: float, heading,
                 distance: float, bearing: float, **fields) -> dict:
        label = say(label_key, name=area.name, distance=words.distance_text(distance, self._units()),
                    direction=words.direction_text(bearing, self.settings["bearing"], heading), **fields)
        ahead = describer.facing(self.world) or 0.0
        return panel_table.item(item_id, label, area.name, distance, bearing - ahead)

    def _point_item(self, gid: str, area, item_id: str, label_key: str, lat: float, lon: float, heading,
                    **fields) -> dict:
        """An item about one point, such as the end of a shared border or a crossing (P3-T24f): Space hears it
        from there, and Enter goes there, not to the feature's own point."""
        distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
        self._spots[(gid, item_id)] = (area, lat, lon, True)
        return self._item_at(gid, area, item_id, label_key, lat, lon, heading, distance, bearing, **fields)

    def _panel_base(self) -> dict:
        """Within, Nearby, and Crossed and passed, made as in Phase 2, at every refresh: their headings
        keep their counts at every step. Kept until the place, the zoom or a setting they use changes."""
        zoom = self.world.zoom_m
        shown = self.visible.shown_layers(zoom)
        heading = describer.words_facing(self.world, self.settings)
        # A line or a place that is the current feature is Within's first item (P3-T29h, INF-10, LOC-4), so
        # the key holds the current feature: the item appears and goes at once.
        current = self.current_feature
        current = current if current is not None and self._geometry(current) != "area" else None
        key = (self.world.lat, self.world.lon, self.settings["units"], self.settings["bearing"],
               self.settings["nearby_count"], zoom, shown, heading, self._interval(), self._crossed_gen,
               id(self.crossed), self._crossed_waiting is not None, current.id if current is not None else None,
               tuple(self.map_size),
               self._window().view.up, self._orders_of("crossed"))
        if self._panel_cache and self._panel_cache["key"] == key:
            return self._panel_cache
        units = self.settings["units"]
        within = []
        within_spots = {}
        if current is not None:
            near_lat, near_lon = self._nearest_point_of(current)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, near_lat, near_lon)
            within.append(panel_table.item(current.id, say(
                "within.current_here" if distance < HERE_M else "within.current_item", name=current.name,
                distance=words.distance_text(distance, units),
                direction=words.direction_text(bearing, self.settings["bearing"], heading)),
                current.name, distance, bearing - (describer.facing(self.world) or 0.0)))
            within_spots[("within", current.id)] = (current, near_lat, near_lon)
        listed = []
        # Smallest first by the area's size alone, whatever its layer: the Territorial waters of France, smaller
        # than the North Atlantic Ocean, come before it (P4-T17ac). "Where am I" keeps the view's layer order.
        for a in sorted(self.areas, key=lambda a: getattr(a, "area_km2", 0.0)):   # stable: ties and unsized keep their order
            if _unparished(a.id):
                continue   # land in no parish is left out of Within (P5-T8a, DP243)
            if self._same_as_one_before(a, listed):
                continue   # the same land under the same name, listed once, as Space says it (P4-T14k, DP198)
            listed.append(a)
        named = self._named_apart(listed)
        area_items = []
        for a in listed:   # the distance and direction to its centre, as Nearby has (P2-T17k, DP155)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, *centre_of(a.record))
            area_items.append(panel_table.item(a.id, say(
                "within.here" if distance < HERE_M else "within.item", name=named[a.id],
                distance=words.distance_text(distance, units),
                direction=words.direction_text(bearing, self.settings["bearing"], heading)),
                a.name, distance, bearing - (describer.facing(self.world) or 0.0)))
        inside = {a.id for a in self.areas}   # Contains is never limited by the zoom (ANN-7)
        count = self.settings["nearby_count"]
        # Nearby searches the map window, never listing a feature wholly outside it (P4-T17az, NAV-13), and lists
        # only visible features.
        window = self._window()
        limit = count + len(inside) + 1
        while True:
            near = self.store.nearby(self.world.lat, self.world.lon, window.reach_m, limit=limit, exclude=inside,
                                     window=window, shown_m=zoom,
                                     layers=shown, zoom_km=zoom / 1000.0, accept=lambda a: not _unparished(a.id)
                                     and self.visible.big_enough(self.layers.get(a.layer), a.record, zoom)
                                     and self._interval_ok(a.record))
            # A line you are on, such as the graticule's 100 degrees west at 100 degrees west, is not
            # nearby, as an area you are in is not: it was listed as "0 metres north" (P2-T18e); Within lists it,
            # "On A2" (the PO, 11 December 2026). Nor is a place you are at, such as Winchester on its point
            # (P3-T29b, INF-7).
            found = len(near)
            near = [n for n in near if self._geometry(n.area) == "area"
                    or n.distance_m >= (ON_LINE_M if self._geometry(n.area) == "line" else HERE_M)]
            if len(near) >= count or found < limit:   # enough, or there are no more to ask for
                break
            limit += count   # some were left out: ask for more so that Nearby still has its count
        # The lines you are on, after the current feature and before the areas; Enter on one makes it current, so N
        # can enter network mode on it. The current feature is not listed again. As the areas you are in, they are
        # not limited by the scale (ANN-7): a street you are on at 1 kilometres, where streets are not drawn, is
        # listed, but only from layers that are on (the PO, 11 December 2026).
        line_layers = {layer.id for layer in self.layers.layers() if layer.on and layer.geometry == "line"}
        on_lines = [n for n in self.store.nearby(self.world.lat, self.world.lon, ON_LINE_M, limit=20,
                                                 layers=line_layers, exclude=inside,
                                                 accept=lambda a: self._interval_ok(a.record))
                    if self._geometry(n.area) == "line" and n.distance_m < ON_LINE_M]
        on_items = []
        for n in on_lines:
            if current is not None and n.area.id == current.id:
                continue
            on_items.append(panel_table.item(n.area.id, say("within.on", name=n.area.name), n.area.name,
                                             n.distance_m, n.bearing_deg - (describer.facing(self.world) or 0.0)))
            within_spots[("within", n.area.id)] = (n.area, n.lat, n.lon)
        within += on_items + area_items
        # Within: you are inside, so its place is the centre of the area (the PO's answer, 8 November 2026): the
        # centre the build stored, where Enter in hierarchy mode and search go too (P4-T17ad).
        self._spots = {("within", a.id): (a, *centre_of(a.record)) for a in self.areas}
        self._spots.update(within_spots)
        self._spots.update({("nearby", n.area.id): (n.area, n.lat, n.lon) for n in near[:count]})
        self._spots.update({("crossed", c.area.id): (c.area, c.lat, c.lon) for c in self.crossed})
        ahead = describer.facing(self.world) or 0.0
        nearby = [panel_table.item(n.area.id, describer.nearby_label(n, units, self.settings["bearing"], heading),
                                   n.area.name, n.distance_m, n.bearing_deg - ahead) for n in near[:count]]
        self._apart_items(nearby)
        crossed = self._crossed_items(heading)
        self._apart_items(crossed)
        groups = {g["id"]: dict(g, filled=True) for g in [
            {"id": "within", "label": self._group_label("within", within), "items": within, "empty": say("place.none")},
            {"id": "nearby", "label": self._group_label("nearby", nearby), "items": nearby, "empty": say("nearby.none")},
            {"id": "crossed", "label": self._group_label("crossed", self.crossed), "items": crossed,
             "empty": say("crossed.none")},
        ]}
        if self._crossed_waiting is not None:   # kept until the group is opened: no count yet (DP234)
            groups["crossed"] = self._closed_group("crossed", None)
        # "lazy" keeps the lazy groups once filled, by group: (what they were made from, the group).
        self._panel_cache = {"key": key, "groups": groups, "heading": heading, "lazy": {}}
        return self._panel_cache

    def _nearest_point_of(self, feature) -> tuple[float, float]:
        """The point of a line or a place that Within's first item measures to and Enter goes to: its nearest
        point to where you are, measured on its real shape by Store.measure, as Nearby measures it, not to its
        bounding box. For a place that is its point, the same one a search or Enter on Nearby arrives at
        (P3-T29h)."""
        near = self.store.measure(feature, self.world.lat, self.world.lon)
        if near is not None:
            return near.lat, near.lon
        return self._spot_of(feature)

    def _geometry(self, area) -> str:
        layer = self.layers.get(area.layer)
        return layer.geometry if layer is not None else "area"

    @classmethod
    def _group_label(cls, group: str, items: list) -> str:
        """A group heading with how many items it holds, such as "Nearby, 5 items" (P2-T17k,
        desktop checklist 10.4). Go to Nearby and the like keep the plain name."""
        return cls._count_label(say(f"panel.{group}"), items)

    @staticmethod
    def _count_label(name: str, items: list) -> str:
        """A heading's name with how many items it holds: "Bordering France, 8 items". A heading inside the
        group counts as one item, as NVDA's "1 of 3" does."""
        n = len(items)
        return say("panel.count_none", group=name) if n == 0 else (
            say("panel.count_one", group=name) if n == 1 else say("panel.count", group=name, count=f"{n:,}"))

    def _crossed_items(self, heading: float | None) -> list[dict]:
        """The list's items under a heading for each layer, in the layer order, such as "Rivers 3" (P4-T17bf, DP233),
        each nearest first (P4-T14h), with its distance and direction from where you are now, relative to the way
        you face (ANN-2, NAV-12). Under each its first PANEL_FIRST in its order, then Run report holding every one of the move's
        of that layer."""
        units, style, w = self.settings["units"], self.settings["bearing"], self.world
        by_layer: dict[str, list[dict]] = {}
        for c in self.crossed:
            distance, bearing, _ = geodesy.inverse(w.lat, w.lon, c.lat, c.lon)
            fields = {"name": c.area.name, "distance": words.distance_text(distance, units),
                      "direction": words.direction_text(bearing, style, heading),
                      "closest": words.distance_text(c.closest_m, units)}
            kind = {"crossed": "crossed", "passed over": "passed_over", "passed": "passed"}[c.kind]
            if distance < HERE_M:   # the step ended on it: "here", not "0 metres north" (P2-T18e)
                kind += "_here"
            by_layer.setdefault(c.area.layer, []).append(panel_table.item(
                c.area.id, say(f"crossed.{kind}", **fields), c.area.name, distance,
                bearing - (describer.facing(w) or 0.0)))
        out = []
        for layer in self._layers_in_order(by_layer):
            items = sorted(by_layer[layer.id], key=lambda i: (i["distance_m"], i["id"]))
            children = self._reports.capped("crossed", layer.id, items, [i["id"] for i in items],
                                            "report.title_crossed", layer=layer.name)
            out.append(panel_table.heading("crossed:" + layer.id,
                                           self._heading_count(layer.name, children, len(items)),
                                           children, name=layer.name, total=len(items),
                                           closed_label=self._heading_all(layer.name, len(items))))
        return out

    def _focus_panel(self, **_a) -> Response:
        item, group = self.panel_item, self.panel_group
        known = {(g["id"], i["id"]) for g in self.panel() for i in panel_table.walk(g["items"])}
        if (group, item) not in known:
            group = next((g for g, i in known if i == item), None)
        if group is None:
            item = self.areas[0].id if self.areas else None
        return Response(focus={"region": "panel", "group": group or "within", "item": item}, panel_stale=True)

    def _select(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """The item focused in the Information panel, and its group (within, nearby or crossed). Moving through the
        list does nothing else, as it is only Enter that activates (P6-T83, INF-10): Details and the map stay with
        the current feature. In shape mode's Show group a tone says where the item lies (P6-T30). Outside it, the
        spatial voice says the item from its direction, if that setting is on (P6-T94).
        A group heading comes with no item: F3 still goes back to the item last focused, but
        Hear its direction is then on the heading, not on that item (P2-T17f)."""
        moved = not self.panel_on_item or item != self.panel_item
        new_place = moved or group != self.panel_group   # a feature can be in two groups
        self._selected_again = bool(item) and not new_place
        self.panel_on_item = bool(item)
        self.panel_at_group = group or self.panel_at_group
        if item:
            self.panel_item, self.panel_group = item, group
        # The subgroup the focus is in, on its heading or an item under it, stays open (P6-T104).
        under = item if panel_table.is_heading(item) else self._in_subgroup.get((group, item))
        self._focus_subgroup = (group, under) if group and under else None
        r = Response()
        if self.shape is not None and item and moved:
            r.sweep = self._shape_item_beep(item)   # where the part or group lies (P6-T30, P6-T33)
        elif self.shape is None and item and new_place:
            r.voice = self._voice_for_item(item, group)
        return r
