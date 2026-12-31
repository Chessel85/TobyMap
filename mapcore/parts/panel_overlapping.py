"""The Overlapping and Crossed by groups, and measuring their items (INF-5, INF-6).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import math

from mapcore import panel as panel_table
from mapcore.describe import say, templates, words
from mapcore.describe.describer import HERE_M, ON_LINE_M
from mapcore.geo import geodesy
from mapcore.store.store import Near

HALF_WORLD_M = geodesy.A_M * math.pi   # no point on the Earth is further than this: Overlapping measures to it (P3-T29e)


class OverlappingGroup:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _group_overlapping(self, current, heading) -> tuple[list[dict], str]:
        """Overlapping (INF-5, INF-6, P3-T29e, P4-T17bd), from the stored relationships only, which the build made
        from the real shapes: a bounding box never puts anything here. Every distance is to the item's nearest point
        on its real shape, or, for a line crossing the border, to its nearest crossing in the map window.

        * For an area, "Overlapping Somerset": the areas that cover part of it ("overlaps"), under a heading for each
          layer, each with how much each covers of the other, leaving out the land round a lake or sea and the
          waters on a coast, which are in Bordering; then "Lines crossing its border", the lines partly inside it
          ("partly_by"; in a pack written before it, "crossed_by" and "crossed_at", less any line whose "in" holds
          the area), each with how many times it crosses and its nearest crossing, opening to each crossing; then
          "Lines along its border" ("along"), such as the Rhine for Switzerland.
        * For a line, "Crossings of River Itchen": _areas_of_line.
        * For a place: nothing, as a place is either inside an area or not.

        The panel lists only what is shown here (_overlap_shown, DP231): of a layer that is on and in its scale
        range, passing the size rule, with some part in the map window, tested as Nearby tests it (P4-T17az); a line
        crossing the border when one of its crossings is in the window, and opened, only those crossings. Each
        subgroup with nothing shown is left out. Each subgroup's Run report holds all of it, of layers that are on,
        with no window or scale limit, whenever it holds more than is listed; and when a subgroup is left out, a
        last Run report line holds everything the group would hold."""
        empty = say("overlapping.none", name=current.name)
        kind = self._geometry(current)
        if kind == "line":
            return self._areas_of_line(current, heading), say("overlapping.none_line", name=current.name)
        if kind != "area":
            return [], empty
        rel = self.store.relationships(current.id)
        # The land round a lake or sea is in Bordering's Shores, and the waters of a coast in its Coast (P3-T24e).
        bordering = {i for i, _km in (*rel.get("shores", ()), *rel.get("coast", ()))}
        areas = []
        for identifier, mine, theirs in rel.get("overlaps", ()):
            if identifier not in bordering and self._on(identifier):
                area = self.store.feature(identifier)
                if area is not None:
                    areas.append((area, mine, theirs))
        along_ids = [i for i in dict.fromkeys(rel.get("along", ())) if self._on(i)]
        crossed_at = {i: pts for i, pts in rel.get("crossed_at", ())}   # stored by the build (P3-T24f)
        along_at = {i: pts for i, pts in rel.get("along_at", ())}   # where each runs along the border (P5-T13ac)
        crossing = []
        # The lines partly inside it, kept by the build (item 4b), so no line's own relationships are read; a pack
        # written before has none, so each crossing line's "in" is read, as before.
        partly_by = rel.get("partly_by")
        for identifier in dict.fromkeys(partly_by if partly_by is not None
                                        else (*rel.get("crossed_by", ()), *crossed_at)):
            if identifier in along_ids or not self._on(identifier):
                continue   # a line along the border weaves across it, so it is said as along, not crossing
            line = self.store.feature(identifier)
            if line is None or self._geometry(line) != "line":
                continue
            if partly_by is None and current.id in self.store.relationships(identifier).get("in", ()):
                continue   # all of it is inside, allowing 0.5 percent: Contains lists it
            # Crossings metres apart, such as one on each carriageway, are one (P3-T32d); a pack written before
            # the build kept one for them stores both.
            crossing.append((line, geodesy.merge_close(crossed_at.get(identifier, ()), geodesy.ONE_CROSSING_M)))
        along = [a for a in (self.store.feature(i) for i in along_ids) if a is not None]
        window = self._window()
        every_crossing = [ln.id for ln, _p in crossing]
        # A crossing line is shown by its crossings in the window; one with no crossing stored, by its shape.
        crossing = [(line, [p for p in points if window.contains(p[0], p[1])] if points else None)
                    for line, points in crossing if self._shown_at_scale(line)]
        # A line along the border is listed where its stretch along the border is in the window, measured to that
        # stretch (P5-T13ac): near Monmouth the Severn, the Teme and the Camlad follow England's border 50 to 100
        # kilometres north, so only the Wye, the Monnow and those whose stretch is in view are listed. A pack
        # written before keeps no stretch: the line is listed by its shape, as before.
        stretches = {line.id: self._stretch_near(line, along_at[line.id]) for line in along
                     if along_at.get(line.id) and any(window.contains(p[0], p[1]) for p in along_at[line.id])}
        nears = self._overlap_shown([a for a, _m, _t in areas] + [a for a in along if not along_at.get(a.id)]
                                    + [ln for ln, pts in crossing if pts is None], window)
        nears.update(stretches)
        everything = [a.id for a, _m, _t in areas] + every_crossing + [a.id for a in along]
        items, left_out = [], False
        by_layer: dict[str, list] = {}
        every_of_layer: dict[str, list] = {}
        for area, mine, theirs in areas:
            every_of_layer.setdefault(area.layer, []).append(area.id)
            if area.id in nears:
                by_layer.setdefault(area.layer, []).append(self._measured_item(
                    area, nears[area.id], "overlapping.item", heading, mine=self._percent(mine),
                    theirs=self._percent(theirs), current=current.name))
        for layer in self.layers.layers():
            children = by_layer.get(layer.id)
            if not children:
                left_out = left_out or bool(every_of_layer.get(layer.id))
                continue
            count = len(children)
            children = self._reports.capped("overlapping", layer.id, self._sorted("overlapping", children),
                                            every_of_layer[layer.id], "report.title_overlapping", beyond=True,
                                            layer=layer.name, name=current.name)
            items.append(panel_table.heading("overlapping:" + layer.id, self._heading_count(
                layer.name, children, count), children, name=layer.name, total=count,
                closed_label=self._heading_all(layer.name, count)))
        lines = [self._crossing_item(line, points, heading) if points else
                 self._measured_item(line, nears[line.id], "overlapping.crosses", heading)
                 for line, points in crossing if points or line.id in nears]
        if lines:
            count = len(lines)
            label = say("overlapping.crossing_heading", count=f"{count:,}")
            lines = self._reports.capped("overlapping", "crossing", self._sorted("overlapping", lines),
                                         every_crossing, "report.title_crossing", beyond=True,
                                         name=current.name)
            items.append(panel_table.heading("overlapping:crossing", label, lines, total=count))
            for line in lines:   # each crossing point, one level below its line
                for point in line.get("children", ()):
                    point["level"] = 3
        else:
            left_out = left_out or bool(every_crossing)
        alongside = [self._measured_item(line, nears[line.id], "overlapping.along", heading)
                     for line in along if line.id in nears and (line.id in stretches or not along_at.get(line.id))]
        if alongside:
            count = len(alongside)
            label = say("overlapping.along_heading", count=f"{count:,}")
            alongside = self._reports.capped("overlapping", "along", self._sorted("overlapping", alongside),
                                             [a.id for a in along], "report.title_along", beyond=True,
                                             name=current.name)
            items.append(panel_table.heading("overlapping:along", label, alongside, total=count))
        else:
            left_out = left_out or bool(along)
        if left_out:
            items.append(self._reports.line("overlapping", "all", everything, "report.title_overlapping_all", 1,
                                            name=current.name))
        return items, say("overlapping.none_shown", name=current.name) if everything else empty

    def _areas_of_line(self, line, heading) -> list[dict]:
        """Overlapping for a line, "Crossings of River Itchen" (INF-6, P3-T29e, P4-T17bd): under "Passes through",
        the areas it passes through, in the order it meets them from its start (the stored "crosses"), then any
        other area it is partly inside, each with its share of the line. An area that holds all of it is left out:
        Up in hierarchy mode reaches it. Only those shown here are listed (_overlap_shown), and the Run report holds
        them all, of layers that are on. Then "Crossed by", the lines crossing it, where the pack stores them
        (_crossed_by, P4-T17au)."""
        rel = self.store.relationships(line.id)
        holds_all = set(rel.get("in", ()))
        share = {i: s for i, s in rel.get("partly", ())}
        ids = [i for i in dict.fromkeys((*rel.get("crosses", ()), *share))
               if i not in holds_all and i != line.id and self._on(i)]
        areas = [a for a in (self.store.feature(i) for i in ids) if a is not None]
        nears = self._overlap_shown(areas, self._window())
        out = []
        for area in areas:
            if area.id not in nears:
                continue
            if area.id in share:
                out.append(self._measured_item(area, nears[area.id], "overlapping.partly", heading,
                                               share=self._percent(share[area.id]), current=line.name))
            else:   # it passes through, but less than 0.5 percent of the line is inside
                out.append(self._measured_item(area, nears[area.id], "overlapping.partly_little", heading,
                                               current=line.name))
        crossed = self._crossed_by(line, heading)
        if not areas:
            return crossed
        if not out:
            return [self._reports.line("overlapping", "all", [a.id for a in areas], "report.title_passes_through",
                                       1, name=line.name)] + crossed
        count = len(out)
        out = self._reports.capped("overlapping", "passes", out, [a.id for a in areas],
                                   "report.title_passes_through", beyond=True, name=line.name)
        return [panel_table.heading("overlapping:passes", say("overlapping.passes_heading", count=f"{count:,}"),
                                    out, total=count)] + crossed

    # The words of each kind of crossing, by (kind, by), in templates overlapping.crossed_kinds; a kind with no
    # "by" is the same at each.
    CROSSED_KEYS = {("bridge", 2): "bridge_over", ("bridge", 1): "bridge_under", ("bridge", 0): "bridge",
                    ("tunnel", 2): "tunnel_under", ("tunnel", 1): "tunnel_over", ("tunnel", 0): "tunnel",
                    ("culvert", 2): "culvert_under", ("culvert", 1): "culvert_over", ("culvert", 0): "culvert",
                    # The joinings (the PO, 11 December 2026): by 2, the other flows into this line; 1, this into it.
                    ("flows into", 2): "flows_in", ("flows into", 1): "flows_into", ("flows into", 0): "flows_in"}
    CROSSED_PLAIN = {"ford": "ford", "level crossing": "level_crossing", "junction": "junction", "meets": "meets"}

    def _crossed_by(self, line, heading) -> list[dict]:
        """"Crossed by" under "Crossings of River Itchen" (P4-T17au, DP231, DP240): each point where another line
        crosses or joins it, as the build stored them (Store.crossings), said with its kind, such as "B3330, on a
        bridge over it, 40 metres north" or "Musgrove Road, junction, here" (the PO, 11 December 2026), nearest first. Only crossings in the map window, of lines whose layer is on and
        in its scale range and which pass the size rule and their shown from scale, are listed; Enter goes to the
        crossing. The Run report holds every line crossing it, of layers that are on, with no window or scale
        limit. Empty for a line with none stored."""
        stored = self.store.crossings(line.id)
        if not stored:
            return []
        window = self._window()
        kinds = templates()["overlapping"]["crossed_kinds"]
        every: list[str] = []
        shown: dict[str, bool] = {}
        features: dict = {}
        out = []
        of_lines_on = 0   # the crossings of lines whose layer is on, listed or not
        for k, (other_id, lon, lat, kind, by) in enumerate(stored):
            if other_id not in shown:
                other = self.store.feature(other_id) if self._on(other_id) else None
                features[other_id] = other
                shown[other_id] = other is not None and self._shown_at_scale(other)
                if other is not None:
                    every.append(other_id)
            of_lines_on += features[other_id] is not None
            # One where you are is listed whatever the scale, as the line you are on is in Within, if its layer is
            # on: a junction at 1 kilometre, where streets are not drawn (the PO, 11 December 2026).
            here = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)[0] < ON_LINE_M
            if not (here and features[other_id] is not None) and (not shown[other_id] or not window.contains(lat, lon)):
                continue
            key = self.CROSSED_PLAIN.get(kind) or self.CROSSED_KEYS.get((kind, int(by or 0)), "crossed")
            out.append(self._point_item("overlapping", features[other_id], f"crossedby:{line.id}:{k}",
                                        "overlapping.crossed_here" if here else "overlapping.crossed_item",
                                        lat, lon, heading, what=kinds[key]))
        if not every:
            return []
        if not out:
            return [self._reports.line("overlapping", "crossedby", every, "report.title_crossed_by", 1,
                                       name=line.name)]
        count = len(out)
        # The items are crossing points and the report holds lines, so the report's line comes when a crossing is
        # not listed, or there are more than the panel lists.
        out = self._reports.capped("overlapping", "crossedby", self._sorted("overlapping", out, "distance"),
                                   every, "report.title_crossed_by", beyond=count < of_lines_on, name=line.name)
        return [panel_table.heading("overlapping:crossedby",
                                    say("overlapping.crossed_heading", count=f"{count:,}"), out, total=count)]

    def _shown_at_scale(self, feature) -> bool:
        """Whether a feature's layer is on and in its scale range, and it passes the size rule (DP80, DP231)."""
        layer = self.layers.get(feature.layer)
        zoom = self.world.zoom_m
        return (layer is None or (layer.on and layer.in_zoom(zoom))) and \
            self.visible.big_enough(layer, feature.record, zoom)

    def _overlap_shown(self, features: list, window) -> dict:
        """Of Overlapping's features, those shown here (P4-T17bd, DP231), each with its nearest point to you, by
        identifier: of a layer on and in its scale range, passing the size rule, and with some part in the map
        window, cheapest test first: the bounding box against the window's reach, then the nearest point within
        the window's farthest corner, then the window's own test (Store.in_window), as Nearby's (P4-T17az)."""
        keep = []
        for f in features:
            box = f.record.get("bbox")
            if self._shown_at_scale(f) and (box is None or window.box_may_meet(box)):
                keep.append(f)
        if not keep:
            return {}
        got = self.store.nearest_many(keep, self.world.lat, self.world.lon, window.reach_m)
        return {i: near for i, near in got.items() if self.store.in_window(near, window)}

    def _on(self, identifier: str) -> bool:
        """Whether a feature's layer is on, from the feature table, so no record of a layer that is off is read."""
        layer = self.layers.get(self.store.layer_of(identifier) or "")
        return layer is None or layer.on

    def _measured(self, features: list, reach: float = HALF_WORLD_M) -> dict:
        """Each feature's nearest point to you on its real shape, by identifier (Store.nearest_many), at any
        distance, as Overlapping is not limited by the view (P3-T29e): first within the view, then in circles
        four times as wide each time, to half the world, so each is measured on a drawing as fine as its distance
        asks for, as Contains measures. reach stops the circles sooner, leaving out what is farther (P3-T32l)."""
        lat, lon = self.world.lat, self.world.lon
        reach = min(reach, HALF_WORLD_M)
        radius, out = min(max(self.world.zoom_m, 1000.0), reach), {}
        left = list(features)
        while left:
            out.update(self.store.nearest_many(left, lat, lon, radius))
            left = [f for f in left if f.id not in out]
            if radius >= reach:
                break
            radius = min(radius * 4.0, reach)
        return out

    def _nearest_of(self, area, near) -> tuple[float, float, float, float, bool]:
        """A feature's nearest point as _measured found it, (lat, lon, distance, bearing, inside); for a feature
        whose shape is not found, its own point (_spot_of)."""
        if near is None:
            lat, lon = self._spot_of(area)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
            return lat, lon, distance, bearing, False
        return near.lat, near.lon, near.distance_m, near.bearing_deg, near.inside

    def _measured_item(self, area, near, label_key: str, heading, gid: str = "overlapping", **fields) -> dict:
        """An item of Overlapping, or of Bordering (P3-T32m), about a whole feature, said at its nearest point: "you
        are inside" for an area you are in, "here" for a line you are on, else its distance and direction, as
        {where}. Space hears it from that point; Enter goes to an area's own point (_go_to_item), a line's nearest
        point. A feature whose shape is not found is said at its own point."""
        lat, lon, distance, bearing, inside = self._nearest_of(area, near)
        is_area = self._geometry(area) == "area"
        if is_area and inside:
            where = say("overlapping.where_inside")
        elif not is_area and distance < HERE_M:
            where = say("overlapping.where_here")
        else:
            where = say("overlapping.where", distance=words.distance_text(distance, self._units()),
                        direction=words.direction_text(bearing, self.settings["bearing"], heading))
        self._spots[(gid, area.id)] = (area, lat, lon)
        return self._item_at(gid, area, area.id, label_key, lat, lon, heading, distance, bearing, where=where,
                             **fields)

    def _stretch_near(self, line, points: list) -> Near:
        """A line along the current feature's border, measured to the nearest of the points the build kept along
        its stretch on the border, about every 500 metres (P5-T13ac)."""
        w = self.world
        dist, bear = geodesy.inverse_many(w.lat, w.lon, [p[0] for p in points], [p[1] for p in points])
        k = min(range(len(points)), key=lambda j: float(dist[j]))
        return Near(line, float(dist[k]), float(bear[k]) % 360.0, points[k][0], points[k][1], False)

    def _crossing_item(self, line, points: list, heading) -> dict:
        """A line crossing the current feature's border (P3-T24f, DP201): "A8, crosses twice, nearest 6
        kilometres south-west", opening to each crossing point, nearest first. Enter goes to the nearest crossing,
        and on a crossing point to that point."""
        w = self.world
        dist, _bear = geodesy.inverse_many(w.lat, w.lon, [p[0] for p in points], [p[1] for p in points])
        order = sorted(range(len(points)), key=lambda k: float(dist[k]))
        n = len(points)
        times = say("overlapping.times_1") if n == 1 else say("overlapping.times_2") if n == 2 else \
            say("overlapping.times_n", count=n)
        lat, lon = points[order[0]]
        item = self._point_item("overlapping", line, line.id, "overlapping.crosses_border", lat, lon, heading,
                                times=times)
        item["name"] = str(line.name)
        if line.id in self.panel_open:
            # One crossing has no number: "Crossing of M3", not "Crossing 1 of M3" (P3-T32k).
            key = "overlapping.point_one" if n == 1 else "overlapping.point"
            item["children"] = [self._point_item("overlapping", line, f"crossing:{line.id}:{k}", key,
                                                 points[j][0], points[j][1], heading, number=k + 1)
                                for k, j in enumerate(order)]
        item["expandable"] = True
        return item

    @staticmethod
    def _percent(share: float) -> str:
        """A share as said (P3-T32a): a whole percentage, at most 100, or "less than 1 percent" for a share under 1
        percent, so a small share is neither said as none nor rounded up to 1, as Burrow Island's of Hampshire was.
        The build stores shares to 4 decimal places, and an overlap is stored only when one of its two shares is
        large enough, so a share stored as 0 is still a real one."""
        if share < 0.01:
            return say("share.little")
        return say("share.percent", share=min(100, round(share * 100)))
