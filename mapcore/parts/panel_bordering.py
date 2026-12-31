"""The Bordering group: neighbours, the ends of shared borders, shores and coast (INF-2, INF-5).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import panel as panel_table
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import _touches
from mapcore.report import PANEL_FIRST
from mapcore.store.store import END_PROBE_M

SAME_END_M = 100.0   # ends of a shared border closer than this are one end, said once (P3-T32c)
ISLAND_LEAST_KM = 1.0   # Coast of islands opens to the islands with at least this much coast (P3-T30b)


def stored_line(values):
    """A stretch of coast's stored line (P3-T30b) as a line; a single point as a point."""
    import shapely

    from mapcore.packs.coords import decode_stretch

    pts = decode_stretch(values)
    return shapely.LineString(pts) if len(pts) >= 2 else shapely.Point(pts[0])


def _related(rel: dict) -> set[str]:
    """The areas a feature's stored relationships put it inside, the same as it, or overlapping it (P4-T17j)."""
    return {i if isinstance(i, str) else i[0] for k in ("in", "same", "overlaps") for i in rel.get(k, ())}


class BorderingGroup:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # The groups' fillers (P3-T4). Each takes the current feature and the heading directions are said
    # from, and gives (items, the words for an empty group). ---------------------------------------

    def _group_bordering(self, current, heading) -> tuple[list[dict], str]:
        """Bordering (INF-2): the current feature's neighbours in its layer, from the stored relationships,
        each with its shared border; then the areas that only nearly touch, with the distance across. Not
        limited by the zoom (DP80), but only from layers that are on. Each is said at its nearest point from where
        you are, as Overlapping says its items (P3-T32m, the PO's decision of 20 November 2026), and sorted by that
        bearing at first; Enter goes to its own point, as on an Overlapping item."""
        rel = self.store.relationships(current.id)
        units = self._units()
        whole = rel.get("outline_km")
        neighbours = self._neighbours(rel, current.id)
        _listed, kept, coast_km = self._coast_of(rel)
        shores, shores_more = self._nearest_shores(rel.get("shores", ()))
        nears = self._measured([a for _k, a, _km in neighbours] + [a for a, _km in shores] + [a for a, _km in kept])
        items = []
        for key, area, km in neighbours:
            near = nears.get(area.id)
            text = words.distance_text(km * 1000.0, units)
            if key == "bordering.item" and whole:   # its share of the whole border (P3-T24f, DP201)
                item = self._measured_item(area, near, "bordering.item_share", heading, gid="bordering", length=text,
                                           share=self._percent(km / whole))
            elif key == "bordering.near" and _touches(km):
                item = self._measured_item(area, near, "bordering.touches", heading, gid="bordering")
            else:
                field = "length" if key == "bordering.item" else "across"
                item = self._measured_item(area, near, key, heading, gid="bordering", **{field: text})
            # Each opens to the nearest point of its border (P5-T2d, DP274), then, sharing a border, to the ends of
            # the shared border (P3-T24f, DP201).
            item["expandable"] = True
            if area.id in self.panel_open:
                children = self._its_border_item(area, heading)
                if key == "bordering.item":
                    children += self._border_ends(current, area, heading)
                item["children"] = [dict(c, level=2) for c in children]
            items.append(item)
        items = self._sorted("bordering", items)
        return items + self._shores_and_coast(shores, kept, coast_km, nears, heading, current, rel, shores_more), \
            say("bordering.none", name=current.name)

    def _nearest_shores(self, stored) -> tuple[list, dict[str, list]]:
        """The land round a lake or sea, as (area, km), of layers that are on, at most PANEL_FIRST of each layer:
        the first in its order, by distance those whose boxes come nearest you, kept in their stored order (P4-T17q, P4-T17ba1, P6-T103). The Baltic Sea's 29,972 islands took
        over 30 seconds to read and measure, and as long again in the shell's tree. Also how many of each layer are
        left out: by layer, every id of a layer with more, for its Run report line. Each feature's layer is from the
        feature table, so no record of one left out is read."""
        by_layer: dict[str, list] = {}
        on: dict[str, bool] = {}
        for n, (identifier, km) in enumerate(stored):
            layer_id = self.store.layer_of(identifier) or ""
            if layer_id not in on:
                on[layer_id] = self.layers.is_on(layer_id)
            if on[layer_id]:
                by_layer.setdefault(layer_id, []).append((n, identifier, km))
        w = self.world
        kept, more = [], {}
        for layer_id, rows in by_layer.items():
            ids = [i for _n, i, _km in rows]
            heading = "heading:shores:" + layer_id
            if len(ids) > panel_table.LONG and not self._subgroup_open("bordering", heading, len(ids)):
                more[layer_id] = ids   # closed: only counted (P6-T104)
                continue
            how = self.order_of("bordering", heading)
            if how != "distance" and len(ids) > PANEL_FIRST:   # the first of them all (DP338, P6-T103)
                first = set(self._whole_order(ids, how)[:PANEL_FIRST])
                places = [k for k, i in enumerate(ids) if i in first]
            else:
                places = self.store.nearest_boxes(ids, w.lat, w.lon, PANEL_FIRST)
            if len(places) < len(rows):
                more[layer_id] = [i for _n, i, _km in rows]
            kept.extend(rows[k] for k in places)
        kept.sort(key=lambda row: row[0])
        return [(area, km) for area, km in (self._on_feature(i, km) for _n, i, km in kept) if area], more

    def _neighbours(self, rel: dict, identifier: str) -> list[tuple[str, object, float]]:
        """The current feature's neighbours in layers that are on, as (template, area, km): those sharing a border,
        with its length, then those that nearly touch, with the distance across. Bordering and hierarchy mode's
        Left and Right both list these.

        An area it is inside, that is inside it, that is the same land or that overlaps it is not a neighbour
        (P4-T17j): the build counts where two outlines run together as a shared border, so a mountain range and
        the range it is part of, such as the Northern Scandes in the Arctic Scandes, "shared" 19,096 km, most of it
        the coast both reach. Overlapping and Contains list those."""
        out = []
        for key, entries in (("bordering.item", self._next_of(rel, identifier)), ("bordering.near", rel.get("near", []))):
            for other, km in entries:
                area, km = self._on_feature(other, km)
                if area is not None:
                    out.append((key, area, km))
        return out

    def _next_of(self, rel: dict, identifier: str) -> list:
        """A feature's stored neighbours sharing a border, [(identifier, km)], but those it is inside, that are
        inside it, the same land or overlapping it (see _neighbours). Bordering, Details' land border and the
        query builder's "bordering" use these."""
        own = _related(rel)
        return [(other, km) for other, km in rel.get("next", ())
                if other not in own and identifier not in _related(self.store.relationships(other))]

    def _on_feature(self, identifier: str, km: float) -> tuple:
        """A stored (identifier, km) as (area, km), with area None when it is not found or its layer is off."""
        area = self.store.feature(identifier)
        return (area if area is not None and self._layer_on(area) else None), km

    def _border_ends(self, current, other, heading) -> list[dict]:
        """The ends of the border two areas share, each an item with its direction and distance, saying what is
        there: the coast and its sea, or the area of their layer where three borders meet (P3-T24f, DP201). A
        stretch with no ends, as round an enclave, is one item, with its length round and its nearest point."""
        import shapely

        units = self._units()
        out, said = [], []
        # Parts whose ends meet, or with only water or a break in the shapes between, are one border, so where they
        # meet is not an end (P3-T32c, P4-T17h).
        for k, line in enumerate(self.store.border_stretches(current, other)):
            coords = shapely.get_coordinates(line)
            if shapely.is_closed(line) or len(coords) < 2:
                from mapcore.store.projection import Flat

                flat = Flat(self.world.lat, self.world.lon)   # its nearest point to where you are
                x, y = shapely.get_coordinates(shapely.shortest_line(flat.transform(line), shapely.Point(0.0, 0.0)))[0]
                lat, lon = (float(v) for v in flat.inverse(x, y))
                length = sum(geodesy.inverse(a[1], a[0], b[1], b[0])[0] for a, b in zip(coords[:-1], coords[1:]))
                out.append(self._point_item("bordering", other, f"end:{other.id}:{k}:ring", "bordering.ring", lat, lon,
                                            heading, length=words.distance_text(length, units)))
                continue
            for e, (lon, lat) in enumerate((coords[0], coords[-1])):
                lat, lon = float(lat), float(lon)
                if any(geodesy.inverse(lat, lon, p, q)[0] < SAME_END_M for p, q in said):
                    continue   # an end at the same place as one listed, as where a border forks, is said once (P3-T32c)
                said.append((lat, lon))
                key, extra = self._what_is_at_end(current, other, lat, lon)
                out.append(self._point_item("bordering", other, f"end:{other.id}:{k}:{e}", key, lat, lon, heading,
                                            **extra))
        if not out:
            return [panel_table.item(f"heading:no-ends:{other.id}", say("bordering.no_ends"), "", 0.0, 0.0)]
        # Clockwise from north, or from ahead when the words are said from the way you face (P3-T28i): the same
        # bearing the words are made from. An item's bearing_deg is from ahead (0 in north-fixed), so a compass
        # order adds the facing back. Equal bearings keep the nearest first.
        base = 0.0 if heading is not None else (describer.facing(self.world) or 0.0)
        return sorted(out, key=lambda i: ((i["bearing_deg"] + base) % 360.0, i["distance_m"]))

    def _what_is_at_end(self, a, b, lat: float, lon: float) -> tuple[str, dict]:
        """What is at an end of the border of a and b: the sea, or a third area of their layer, found just round
        the end; else nothing named."""
        seas, others = {}, {}
        for bearing in range(0, 360, 45):
            probe = geodesy.WGS84.Direct(lat, lon, bearing, END_PROBE_M)
            plat, plon = probe["lat2"], geodesy.wrap_lon(probe["lon2"])
            for area in self.store.at(plat, plon):
                if area.id in (a.id, b.id) or not self._layer_on(area):   # P3-T33b
                    continue
                if area.layer in ("oceans", "seas"):
                    seas[area.id] = seas.get(area.id, 0) + 1 + (area.layer == "seas")
                elif area.layer == a.layer:
                    others[area.id] = others.get(area.id, 0) + 1
        if others:
            third = self.store.feature(max(others, key=others.get))
            return "bordering.end_meets", {"other": third.name}
        if seas:
            sea = self.store.feature(max(seas, key=seas.get))
            return "bordering.end_coast", {"sea": sea.name}
        return "bordering.end", {}

    def _coast_of(self, rel: dict, visible_only: bool = True) -> tuple[list, list, float]:
        """The coast of an area, one rule for Bordering's Coast heading and Details' whole border (P3-T28b,
        P3-T28g): the waters it touches with their lengths, the most detailed only (a water is left out when
        another listed water is inside it, by the pack's "in" and, for a partial overlap, when most of the other
        water lies in it and less than half of it in the other), and the whole coast's length, counted once.
        Returns (all listed, kept, whole km). Details counts every water, whatever layers are on."""
        listed = []
        for identifier, km in rel.get("coast", []):
            area = self.store.feature(identifier)
            if area is not None and (not visible_only or self._layer_on(area)):
                listed.append((area, km))
        ids = {a.id for a, _km in listed}
        outer = set()
        for area, _km in listed:
            rel_w = self.store.relationships(area.id)
            outer.update(i for i in rel_w.get("in", ()) if i in ids)
            if any(o[0] in ids and o[2] >= 0.5 > o[1] for o in rel_w.get("overlaps", ())):
                outer.add(area.id)
        kept = [(a, km) for a, km in listed if a.id not in outer]
        whole = max(sum(km for _a, km in kept), max((km for _a, km in listed), default=0.0))   # the outer water holds it all
        return listed, kept, whole

    def _shores_and_coast(self, shores: list, kept: list, whole: float, nears: dict, heading, current=None,
                          rel: dict | None = None, shores_more: dict | None = None) -> list[dict]:
        """Bordering's two headings for land and water (P3-T24e, DP200): for a lake or sea, "Shores", the land
        round it, a heading for each layer, with its length of shore; for land, "Coast", the oceans and seas it
        touches (_coast_of's kept, and its whole length), with its length of coast. Longest first. Each is said at
        its nearest point in nears, as the neighbours are (P3-T32m). For an area whose pack stores its stretches of
        coast (P3-T30b), Coast lists those instead, west to east, then the coast of its islands."""
        units = self._units()
        out = []
        by_layer: dict[str, list] = {}
        for area, km in shores:
            by_layer.setdefault(area.layer, []).append(
                self._measured_item(area, nears.get(area.id), "bordering.shore", heading, gid="bordering",
                                    length=words.distance_text(km * 1000.0, units)))
        for layer in self.layers.layers():
            children = by_layer.get(layer.id)
            every = (shores_more or {}).get(layer.id)
            if every and not children:   # a long one that is closed (P6-T104)
                out.append(panel_table.heading("shores:" + layer.id, say(
                    "bordering.shores_heading", layer=layer.name, count=f"{len(every):,}"), [], total=len(every),
                    unlisted=True))
            if children:
                total = len(every or children)
                shown_here = len(children)
                if every:   # the first PANEL_FIRST, then Run report holding them all (P4-T17ba1, DP227)
                    children = children + [self._reports.line(
                        "bordering", "shores:" + layer.id, every, "report.title_shores", layer=layer.name,
                        name=current.name if current is not None else "")]
                label = (say("bordering.shores_heading", layer=layer.name, count=f"{total:,}") if shown_here == total
                         else say("bordering.shores_heading_limited", layer=layer.name, shown=f"{shown_here:,}",
                                  total=f"{total:,}"))
                out.append(panel_table.heading("shores:" + layer.id, label, children, total=total, closed_label=say(
                    "bordering.shores_heading", layer=layer.name, count=f"{total:,}")))
        stretches = (rel or {}).get("coast_stretches") or {}
        if stretches.get("stretches") and current is not None and whole > 0:
            coast = self._coast_stretch_items(current, stretches, whole, heading)
        else:
            coast = [self._measured_item(a, nears.get(a.id), "bordering.coast", heading, gid="bordering",
                                         length=words.distance_text(km * 1000.0, units)) for a, km in kept]
        if coast:
            length = words.distance_text(whole * 1000.0, units)
            border = (rel or {}).get("outline_km")   # its share of the whole border (P4-T17ae)
            label = (say("bordering.coast_heading_share", length=length, share=self._percent(min(whole / border, 1.0)))
                     if border else say("bordering.coast_heading", length=length))
            out.append(panel_table.heading("coast", label, coast))
        return out

    def _coast_stretch_items(self, current, stored: dict, whole: float, heading) -> list[dict]:
        """The Coast heading's items from the stored stretches of coast (P3-T30b, INF-2): each stretch, west to east,
        said like a neighbour, at its nearest point from where you are, with its length and its share of the whole
        coast: "Coast from Southampton to Portsmouth, English Channel, 33 kilometres south, 53 kilometres, 28
        percent". It opens to its two ends, as a shared border does. Space and Shift+M use its nearest point; Enter
        goes there too, on the coast, ready for network mode (_go_to_coast, P5-T2d), not to its point half way along.
        Then "Coast of islands", the rest of the coast with no ends, which opens to the islands."""
        units = self._units()
        out = []
        for k, s in enumerate(stored["stretches"]):
            item_id = f"stretch:{current.id}:{k}"
            west, east = (self._name_of(e[2]) for e in s["ends"])
            water = self.store.feature(s["water"]) if s.get("water") else None
            water = water if water is not None and self._layer_on(water) else None
            if west and east:
                key = "bordering.stretch_both" if west == east else "bordering.stretch_from_to"
            else:
                key = "bordering.stretch_from" if west else "bordering.stretch_to" if east else "bordering.stretch_none"
            name = say(key, west=west, east=east)
            if water is not None:
                name = say("bordering.stretch_sea", name=name, sea=water.name)
            lat, lon, distance, bearing = self._nearest_on(stored_line(s["line"]))
            where = (say("overlapping.where_here") if distance < HERE_M else
                     say("overlapping.where", distance=words.distance_text(distance, units),
                         direction=words.direction_text(bearing, self.settings["bearing"], heading)))
            label = say("bordering.stretch", name=name, where=where,
                        length=words.distance_text(s["km"] * 1000.0, units), share=self._percent(s["km"] / whole))
            ahead = describer.facing(self.world) or 0.0
            item = panel_table.item(item_id, label, name, distance, bearing - ahead)
            half_lon, half_lat = s["half"]
            # Heard from its nearest point, gone to half way along; heard with its water's sound, else the area's.
            self._spots[("bordering", item_id)] = (water or current, lat, lon, True, half_lat, half_lon)
            item["expandable"] = True
            if item_id in self.panel_open:
                item["children"] = [dict(c, level=3) for c in self._stretch_ends(item_id, water or current, s, heading)]
            out.append(item)
        islands = float(stored.get("islands_km") or 0.0)
        if islands > 0:
            item_id = f"coast-islands:{current.id}"
            label = say("bordering.islands", length=words.distance_text(islands * 1000.0, units),
                        share=self._percent(islands / whole))
            item = panel_table.item(item_id, label, label, 0.0, 0.0)
            item["expandable"] = True
            if item_id in self.panel_open:
                item["children"] = [dict(c, level=3) for c in self._coast_islands(current, heading)]
            out.append(item)
        return out

    def _name_of(self, identifier: str | None) -> str | None:
        """A feature's name, or None when it is not found or its layer is off (P3-T33b)."""
        area = self.store.feature(identifier) if identifier else None
        return area.name if area is not None and self._layer_on(area) else None

    def _stretch_ends(self, item_id: str, area, stretch: dict, heading) -> list[dict]:
        """The two ends of a stretch of coast, west then east, each with what meets it there (P3-T30b)."""
        out = []
        for e, (lon, lat, other) in enumerate(stretch["ends"]):
            name = self._name_of(other)
            key, extra = ("bordering.stretch_end_meets", {"other": name}) if name else ("bordering.stretch_end", {})
            out.append(self._point_item("bordering", area, f"{item_id}:end:{e}", key, float(lat), float(lon), heading,
                                        **extra))
        return out

    def _coast_islands(self, current, heading) -> list[dict]:
        """Coast of islands, opened (P3-T30b): the islands in the current area, fully or partly, with at least
        ISLAND_LEAST_KM of coast, longest first, each said at its nearest point with its length round."""
        units = self._units()
        found = []
        for f in self.store.browse("islands", current.id):
            area = self.store.feature(f.id)
            if area is None or not self._layer_on(area):
                continue
            km = max((km for _w, km in self.store.relationships(area.id).get("coast", ())), default=0.0)
            if km >= ISLAND_LEAST_KM:
                found.append((area, km))
        if not found:
            return [panel_table.item(f"heading:no-islands:{current.id}",
                                     say("bordering.islands_none",
                                         length=words.distance_text(ISLAND_LEAST_KM * 1000.0, units)), "", 0.0, 0.0)]
        found.sort(key=lambda x: (-x[1], x[0].name))
        nears = self._measured([a for a, _km in found])
        return [self._measured_item(a, nears.get(a.id), "bordering.island", heading, gid="bordering",
                                    length=words.distance_text(km * 1000.0, units)) for a, km in found]

    def _nearest_on(self, line) -> tuple[float, float, float, float]:
        """A line's nearest point to where you are, (lat, lon, distance, bearing), found in a flat view round you."""
        import shapely

        from mapcore.store.projection import Flat

        flat = Flat(self.world.lat, self.world.lon)
        x, y = shapely.get_coordinates(shapely.shortest_line(flat.transform(line), shapely.Point(0.0, 0.0)))[0]
        lat, lon = (float(v) for v in flat.inverse(x, y))
        distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
        return lat, lon, distance, bearing
