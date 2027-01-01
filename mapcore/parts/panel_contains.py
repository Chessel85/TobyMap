"""The Contained by group: what the current feature holds (INF-4).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import numpy as np

from mapcore import panel as panel_table
from mapcore.describe import say
from mapcore.geo import geodesy
from mapcore.parts.base import _unparished
from mapcore.report import PANEL_FIRST
from mapcore.store import contents

OUTSIDE_ZOOM_M = 100_000.0   # Contains leaves out boxes outside the area's shape first only at this zoom or closer (P4-T17q)
# Contains' and Down's kinds that hold another layer too (P3-T29c, INF-4): bays and straits that are only places
# are listed with the seas, bays and straits drawn as areas, under "Seas, bays and straits".
CONTAINS_KIND = {"sea-places": "seas"}
WHOLE_PLACES = ("towns",)   # listed whatever the view (P6-T123, _places_inside)


class ContainsGroup:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _contained(self, current, limit: int | None = None) -> dict[str, list]:
        """What Contains lists and hierarchy mode's Down counts (P3-T29c, INF-4, the PO's answer R2): the visible
        features wholly inside the current feature whose nearest point, measured on their real shapes, is within
        the zoom distance of you; and, whatever the view, the areas the World list puts under it and wholly inside
        it (P4-T17i, _world_list_inside). Each is Store.nearest_many's Near: the feature, with its nearest point and
        the distance and bearing to it. By kind, a layer id, in the layer order; bays and straits that are only places
        are under the seas, bays and straits drawn as areas (CONTAINS_KIND). With a limit, at most that many
        (_contained_upto)."""
        return self._contained_upto(current, limit)[0]

    def _contained_upto(self, current, limit: int | None, closed=None, apart=()) -> tuple[dict[str, list], dict[str, list]]:
        """_contained, with at most `limit` features of each kind measured (None: no limit), and by kind, those left
        out (P4-T17a, P4-T17ba1).

        Within a kind the features come in its order (P6-T103), nearest box first by distance, so the limit stops the work early: once it
        is reached, no later feature's record is read or measured. Those left out are found inside by what the packs
        store or by their boxes (Store.wholly_in_ids), not measured, for the kind's Run report line.

        `closed(kind, ids)`, if given, says whether a kind's subgroup is a long one that is closed: none of it is then
        read, measured or given (P6-T104). Nor is any of the kinds `apart`, which the caller lists (P6-T123)."""
        lat, lon, zoom = self.world.lat, self.world.lon, self.world.zoom_m
        window = self._window()   # only what has some part in the map window is listed (P4-T17az, DP230)
        box = current.record.get("bbox")
        # Area layers outside their zoom range count, as the PO chose, so Down from England, fitted at 250 km,
        # still lists its counties; the size rule still leaves out what is too small to see (DP188). Line and point
        # layers, which the size rule does not thin, keep their zoom ranges (P4-T17a): Somerset at 100 km listed
        # some 70,000 streets, paths and shops, and took over a minute.
        # A feature whose bounding box does not meet the current feature's cannot be inside it, and one whose box
        # does not reach the window's farthest corner cannot be in it, so the boxes are a first filter only (P3-T20b);
        # the window's edge is decided by each feature's nearest point and, past the window's nearest edge, its
        # shape (Store.in_window), below.
        layer_of: list[str] = []   # each candidate's layer, from the feature table, as it is found (P4-T17q)
        # A feature whose shown from scale is closer than the zoom is not listed, but its report holds it (P4-T17bh).
        hidden: list[tuple[str, str]] = []
        candidates = (self.visible.features_meeting(lat, lon, zoom, box, layer_of, reach_m=window.reach_m,
                                                    hidden=hidden)
                      if box is not None
                      else self.visible.features(lat, lon, zoom, any_zoom_range=True))
        if len(layer_of) != len(candidates):
            layer_of = [self.store.layer_of(i) for i in candidates]
        rank: dict[str, int] = {}
        for k, layer in enumerate(self.layers.layers()):
            rank.setdefault(layer.id, k)
        by_kind: dict = {}
        listed_ids = set()
        for identifier, layer_id in zip(candidates, layer_of):   # nearest box first (features_meeting)
            if identifier == current.id or identifier in listed_ids or _unparished(identifier):
                continue   # land in no parish is never listed (P5-T13ab, DP243)
            listed_ids.add(identifier)
            if contents.water_may_hold(current.layer, layer_id):
                by_kind.setdefault(CONTAINS_KIND.get(layer_id, layer_id), []).append(identifier)
        not_shown: dict = {}
        for identifier, layer_id in hidden:
            if identifier == current.id or identifier in listed_ids or _unparished(identifier):
                continue
            listed_ids.add(identifier)
            if contents.water_may_hold(current.layer, layer_id):
                not_shown.setdefault(CONTAINS_KIND.get(layer_id, layer_id), []).append(identifier)
        for kind in apart:
            by_kind.pop(kind, None)
            not_shown.pop(kind, None)
        held = self.store.held_numbers(current)   # read once, for every candidate (P4-T17q)
        if box is not None and current.layer not in contents.HOLDER_LAYERS and zoom <= OUTSIDE_ZOOM_M:
            # With nothing stored of what it holds, as for a national park, a feature whose box does not meet the
            # current feature's shape at all is left out before its relationships are read (P4-T17q). Only at a
            # close zoom, as the shape is read from the exact pack tiles across the view: England's, at 500 km, took
            # 18 seconds.
            outside = self.store.boxes_outside(current, [i for k, ids in by_kind.items() if k in rank for i in ids])
            by_kind = {k: [i for i in ids if i not in outside] for k, ids in by_kind.items()}
        found: dict[str, list] = {}
        seen: set[str] = set()
        # The packs holding the current feature: a feature no pack holds with it, such as a village of the England
        # pack inside Exmoor of the world pack's mountain ranges, has nothing stored about it, so its shape decides
        # (P4-T17g).
        holder_packs = self.store.packs_of(current.id)
        listed_nears = self._world_list_inside(current, seen, holder_packs, held, closed)
        rest: dict[str, list[str]] = {}
        for kind in sorted(set(by_kind) | set(not_shown), key=lambda k: rank.get(k, len(rank))):
            if kind not in rank:
                continue   # a layer the catalogue does not have is never listed
            ids, i, nears = by_kind.get(kind, []), 0, []
            if closed is not None and closed(kind, ids + not_shown.get(kind, [])):
                continue
            how = self.order_of("contains", "heading:" + kind)
            if limit is not None and how != "distance" and len(ids) > limit:   # sorted whole (DP338, P6-T103)
                inside = self._whole_order(self.store.wholly_in_ids(current, ids, held), how)
                kept = set(inside)
                ids = inside + [x for x in ids if x not in kept]
            # Read and measured in batches no bigger than the room left, as some are not wholly inside and some
            # are beyond the view's edge; with no limit, all in one batch.
            while i < len(ids) and (limit is None or len(nears) < limit):
                room = None if limit is None else limit - len(nears)
                batch, by_shape = [], []
                while i < len(ids) and (room is None or len(batch) + len(by_shape) < room):
                    area, stored = self._wholly_in_current(current, ids[i], seen, holder_packs, held)
                    i += 1
                    if area is not None:
                        (batch if stored else by_shape).append(area)
                if by_shape:
                    inside = self.store.wholly_in_by_shape(current, by_shape)
                    for area in by_shape:
                        if area.id in inside and area.id not in seen:
                            seen.add(area.id)
                            batch.append(area)
                if batch:
                    got = self.store.nearest_many(batch, lat, lon, window.reach_m)
                    nears.extend(got[a.id] for a in batch if a.id in got and self.store.in_window(got[a.id], window))
            left = [identifier for identifier in ids[i:] + not_shown.get(kind, [])
                    if contents.water_may_hold(current.layer, self.store.layer_of(identifier))]
            if left:
                rest[kind] = left
            listed_nears.extend(nears)
        if rest:
            # Every kind's together, so each pack record of relationships is read once (P4-T17au).
            inside = set(self.store.wholly_in_ids(current, [i for ids in rest.values() for i in ids], held))
            rest = {kind: [i for i in ids if i in inside] for kind, ids in rest.items()}
        # Each under its kind by its record's layer, which the feature table's gave in the order above.
        for near in listed_nears:
            found.setdefault(CONTAINS_KIND.get(near.area.layer, near.area.layer), []).append(near)
        found = {k: found[k] for k in sorted(found, key=lambda k: rank.get(k, len(rank))) if k in rank}
        return found, {k: ids for k, ids in rest.items() if ids}

    def _whole_places(self, current, totals: dict) -> dict[str, int]:
        """The kinds of place listed whatever the view, by how many the packs store as inside the current feature,
        where it has any (P6-T123)."""
        counts = {k: self._inside_total(current, k, totals)[1] for k in WHOLE_PLACES}
        return {k: n for k, n in counts.items() if n}

    def _places_inside(self, current, kind: str) -> list:
        """The first PANEL_FIRST of the cities and towns wholly inside the current feature, in their order, each
        measured at any distance (P6-T123): listed whatever the view, as the World list's areas are. Kentucky,
        fitted at a view of 1,000 kilometres, where no town is drawn, did not say that it held any, so Louisville
        could not be found in it. By population at first; any other order is of them all."""
        how = self.order_of("contains", panel_table.HEADING_PREFIX + kind)
        if how == "population":
            ids = self.store.largest_places(current, kind)
        else:
            ids = self._whole_order(self.store.places_inside(current, kind), how)
            if how == "distance":   # the callers of _whole_order give the nearest first
                lats, lons, _found = self.store.centres_of(ids)
                away, _bearings = geodesy.inverse_many(self.world.lat, self.world.lon, lats, lons)
                ids = [ids[k] for k in np.argsort(np.asarray(away), kind="stable").tolist()]
        areas = [a for a in (self.store.feature(i) for i in ids[:PANEL_FIRST]) if a is not None]
        nears = self._measured(areas)
        return [nears[a.id] for a in areas if a.id in nears]

    def _world_list_inside(self, current, seen: set, holder_packs, held: dict | None = None, closed=None) -> list:
        """The areas the World list puts under the current feature (Store.tree_children) and wholly inside it, of
        layers that are on, each measured to its nearest point at any distance (P4-T17i): Contains and Down list
        them whatever the view, so they agree with the World list. Malaysia, under Asia, was left out of Asia's
        Contains at Asia's point at 2,500 kilometres, beyond the view; Liechtenstein, under Europe, even at the zoom
        that fits Europe, by the size rule. One only partly inside, such as Russia in Europe, is left to
        Overlapping. Each is added to `seen`, so the view's search does not list it again. `closed` is
        _contained_upto's."""
        areas, by_shape = [], []
        shut: dict[str, bool] = {}
        for identifier, _name in self.store.tree_children(current.id):
            if identifier == current.id or not self._on(identifier) or _unparished(identifier):
                continue
            if closed is not None:
                kind = self.store.layer_of(identifier)
                if kind not in shut:
                    shut[kind] = closed(kind, [])
                if shut[kind]:
                    continue
            area, stored = self._wholly_in_current(current, identifier, seen, holder_packs, held)
            if area is not None:
                (areas if stored else by_shape).append(area)
        if by_shape:
            inside = self.store.wholly_in_by_shape(current, by_shape)
            for area in by_shape:
                if area.id in inside and area.id not in seen:
                    seen.add(area.id)
                    areas.append(area)
        if not areas:
            return []
        nears = self._measured(areas)
        return [nears[a.id] for a in areas if a.id in nears]

    def _wholly_in_current(self, current, identifier: str, seen: set, holder_packs=None, held: dict | None = None):
        """(the feature, True) if it may be listed in Contains of the current feature: wholly inside it, the
        stored "in", made by the build from the real shapes, allowing 0.5 percent, or, for an island, a water round
        it, by its shore (P3-T32g). A feature only partly inside ("partly" for a line, "overlaps" for an area) is not
        listed here: Overlapping lists it (P3-T29e). One already listed under another identifier is not again.
        (the feature, False) for one that no pack holds together with the current feature, of `holder_packs`, so
        nothing stored says: Store.wholly_in_by_shape decides (P4-T17g). Else (None, False).
        One that what each pack stores as inside the current feature leaves out is not inside, so neither its record
        nor its relationships are read (Store.not_held, P4-T17q); `held` is Store.held_numbers of it, if read."""
        held = self.store.held_numbers(current) if held is None else held
        if self.store.not_held(held, identifier):
            return None, False
        # An area or a place it stores as inside it, not only partly, and not the same land, is wholly inside with no
        # relationships of its own read: a line stored so may only cross it (P4-T17q).
        surely = (self.store.surely_held(held, identifier)
                  and self.store._geometry_of(self.store.layer_of(identifier) or "") != "line"
                  and identifier not in self.store.relationships(current.id).get("same", ()))
        area = self.store.feature(identifier)
        if area is None or area.id in seen:
            return None, False
        if not contents.water_may_hold(current.layer, area.layer):   # P3-T29d
            return None, False
        if surely:
            seen.add(area.id)
            return area, True
        if not contents.wholly_in(self.store.relationships(identifier), current.id, area.layer):
            if holder_packs is not None and self.store.packs_of(identifier).isdisjoint(holder_packs):
                return area, False
            return None, False
        seen.add(area.id)
        return area, True

    def _group_contains(self, current, heading) -> tuple[list[dict], str]:
        """Contains (INF-4, ANN-7): what _contained finds, under a heading for each kind, such as "Regions 13", in
        the catalogue's layer order, only for kinds with something listed. Under each its first PANEL_FIRST in its order, then
        a last line, Run report, holding every one found (P4-T17ba1, DP227, DP230), which is not a feature."""
        items = []
        totals = self.store.contents_counts(current.id)[1] or {}   # all wholly inside, whatever the scale (DP338)
        long: dict[str, int] = {}   # the long subgroups, which are always listed, open or closed: how many each has
        shut: set[str] = set()      # those closed

        def closed(kind: str, ids: list[str]) -> bool:
            """Whether a kind's subgroup is long and closed, counted as the pack stores it, or else from `ids`."""
            total = self._inside_total(current, kind, totals)[1]
            if not total and len(ids) > panel_table.LONG:
                total = len(self.store.wholly_in_ids(current, ids))
            if total <= panel_table.LONG:
                return False
            long[kind] = max(total, long.get(kind, 0))
            if not self._subgroup_open("contains", panel_table.HEADING_PREFIX + kind, total):
                shut.add(kind)
            return kind in shut

        # Cities and towns are listed whatever the view, where the packs store how many there are (P6-T123).
        places = self._whole_places(current, totals)
        kinds, more = self._contained_upto(current, PANEL_FIRST, closed, places)
        for kind in places:
            if not closed(kind, []):
                nears = self._places_inside(current, kind)
                if nears:
                    kinds[kind] = nears
        # A kind with none shown at this scale, only some its shown from scale leaves out, is listed too, with only
        # its Run report (P4-T17bh).
        order = {layer.id: k for k, layer in enumerate(self.layers.layers())}
        for layer_id in sorted(set(kinds) | set(more) | set(long), key=lambda k: order.get(k, len(order))):
            nears = kinds.get(layer_id, [])
            layer = self.layers.get(layer_id)
            if layer is None:
                continue
            if layer_id in shut:
                label = self._heading_all(layer.name, long[layer_id])   # closed: nothing was listed (P6-T104)
                items.append(panel_table.heading(layer.id, label, [], name=layer.name, total=long[layer_id],
                                                 unlisted=True))
                continue
            children = self._near_items("contains", nears, heading)
            every = [n.area.id for n in nears] + more.get(layer_id, [])
            # beyond: a Run report line also when only features the scale hides are left out (P4-T17bh). The total is
            # all of them, those too small for the scale or outside the map window too: "Islands, 5 of 86 shown" (DP338).
            layers, total = self._inside_total(current, layer_id, totals)
            total = max(total, len(set(every)))
            children = self._reports.capped(
                "contains", layer.id, self._sorted("contains", children), every, "report.title_contains", beyond=True,
                more=(total, lambda layers=layers: [i for i in self.store.held_ids(current, layers) if not _unparished(i)]),
                layer=layer.name, name=current.name)
            items.append(panel_table.heading(layer.id, self._heading_count(layer.name, children, total),
                                             children, name=layer.name, total=total,
                                             closed_label=self._heading_all(layer.name, total)))
        return items, say("contains.none", name=current.name)

    def _inside_total(self, current, kind: str, totals: dict) -> tuple[list[str], int]:
        """The layers that are on listed under a kind of Contained by and Down, and how many of their features the
        stored totals say the current feature holds (P3-T25a, DP204, DP338)."""
        layers = [x for x in (kind, *(x for x, k in CONTAINS_KIND.items() if k == kind))
                  if contents.water_may_hold(current.layer, x) and self.layers.is_on(x)]   # P3-T33b
        return layers, sum(totals.get(x, 0) for x in layers)
