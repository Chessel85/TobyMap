"""Measuring from where you are, from the measure start and along a line (INF-3, INF-12, USR-4).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import bookmarks as bookmarks_mod, network_along, network_mode, panel as panel_table
from mapcore.commands import registry
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, SPEECH


class MeasureCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _measure_start_set(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Ctrl+Shift+M on an item or bookmark of the Information panel: its own point, the one Enter goes to,
        becomes where Shift+M measures from (USR-4, DP214, R1 of P4-T17x). On a group heading, nothing."""
        found = self._panel_spot(item, group)
        if found is None:
            return Response()
        _group, area, lat, lon, point = found
        mark = None
        if isinstance(area, bookmarks_mod.Spot):
            mark = self._bookmark_of_id(area.id)
        elif not point:
            lat, lon = self._own_point(area, lat, lon)
        return self._start_measuring(area.name, lat, lon, mark)

    def _measure_start_here(self, **_a) -> Response:
        """Ctrl+Shift+M on the map: where you are becomes the measure start, named for the current bookmark or the
        current feature (P4-T17x, R1). Moving away from it, Shift+M on the map says where you are from it."""
        mark = self.current_bookmark
        feature = self.current_feature
        name = mark.name if mark is not None else (feature.name if feature is not None and feature.name else None)
        return self._start_measuring(name, self.world.lat, self.world.lon, None)

    def _start_measuring(self, name: str | None, lat: float, lon: float, mark) -> Response:
        """The measure start set, or ended by Ctrl+Shift+M a second time in the same place (P4-T17x, R1): then
        Shift+M measures from where you are again."""
        st = self._measure_start
        if st is not None and geodesy.inverse(st["lat"], st["lon"], lat, lon)[0] < HERE_M:
            self._measure_start = None
            return Response().speak(say("measure.end"), ASSERTIVE)
        self._measure_start = {"name": name, "lat": lat, "lon": lon, "mark": mark}
        return Response().speak(say("measure.start", name=name) if name else say("measure.start_here"), ASSERTIVE)

    def _start_name(self, name: str | None) -> str:
        return name if name else say("measure.the_start")

    def _measure_origin(self) -> tuple[float, float, str | None]:
        """Where Shift+M measures from: (lat, lon, the start's name, or None for where you are). A start that is
        a bookmark since deleted is dropped, and _measure_lost keeps its name to be said once."""
        st = self._measure_start
        if st is not None and st["mark"] is not None and self._bookmark_place(st["mark"]) is None:
            self._measure_start, self._measure_lost = None, st["name"]
            st = None
        if st is None:
            return self.world.lat, self.world.lon, None
        return st["lat"], st["lon"], self._start_name(st["name"])

    def _with_start(self, text: str, start: str | None) -> str:
        return say("measure.from_start", text=text, name=start) if start else text

    def _measure(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Shift+M, and when the start was a bookmark since deleted, said once first (P4-T9a). On the map, with a
        measure start, it is from the start to where you are (P4-T17x, R1); in the Information panel, or with no
        start, to the item or the current feature."""
        self._measure_lost = None
        self._measure_origin()
        lost, self._measure_lost = self._measure_lost, None
        if not item and self._pressed_in != "panel" and self._measure_start is not None:
            r = self._measure_to_you()
        else:
            r = self._measure_from(item, group)
        if lost:
            r.announcements.insert(0, {"text": say("measure.start_gone", name=lost), "channel": SPEECH,
                                       "priority": ASSERTIVE})
        return r

    def _measure_to_you(self) -> Response:
        """Shift+M on the map with a measure start: the distance and compass direction from the start to where you
        are, "4.3 kilometres south of High Street", or "High Street, here" at the start itself (P4-T17x, R1). The
        direction is from the start, so it is never from the way you face."""
        olat, olon, start = self._measure_origin()
        distance, bearing, _ = geodesy.inverse(olat, olon, self.world.lat, self.world.lon)
        if distance < HERE_M:
            return Response().speak(say("measure.at_start", name=start), ASSERTIVE)
        return Response().speak(say("measure.to_you", distance=words.distance_text(distance, self._units()),
                                    direction=words.direction_text(bearing, self.settings["bearing"]),
                                    name=start), ASSERTIVE)

    def _measure_from(self, item: str | None, group: str | None) -> Response:
        """Shift+M: the distance and bearing from where you are (or from the measure start, USR-4) to the item
        focused in the Information panel, else to the current feature (INF-3, P3-T7a). To its nearest point, or to
        its centre if the Units tab says so; inside an area, to its border. It never moves you."""
        self.panel()
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        groups = [group] if group else registry.panel_groups()
        spot = next((self._spots[(g, item)] for g in groups if (g, item) in self._spots), None)
        w = self.world
        olat, olon, start = self._measure_origin()
        if spot is not None and len(spot) > 3:   # one point, such as an end of a shared border (P3-T24f)
            distance, bearing, _ = geodesy.inverse(olat, olon, spot[1], spot[2])
            if isinstance(spot[0], bookmarks_mod.Spot):   # a bookmark, said with its name (P4-T8c)
                if distance < HERE_M:
                    text = say("measure.bookmark_here", name=spot[0].name)
                else:
                    text = say("measure.bookmark", name=spot[0].name,
                               distance=words.distance_text(distance, self._units()),
                               direction=words.direction_text(bearing, self.settings["bearing"],
                                                              describer.words_facing(w, self.settings)))
                return Response().speak(self._with_start(text, start), ASSERTIVE)
            text = say("measure.point", distance=words.distance_text(distance, self._units()),
                       direction=words.direction_text(bearing, self.settings["bearing"],
                                                      describer.words_facing(w, self.settings)))
            return Response().speak(self._with_start(text, start), ASSERTIVE)
        area = spot[0] if spot else (self.store.feature(item) if item and not panel_table.is_heading(item) else None)
        if area is None and self.current_bookmark is not None:   # you are at it (P4-T8d)
            mark = self.current_bookmark
            if start is None:
                return Response().speak(say("measure.bookmark_here", name=mark.name), ASSERTIVE)
            distance, bearing, _ = geodesy.inverse(olat, olon, mark.lat, mark.lon)
            text = say("measure.bookmark_here", name=mark.name) if distance < HERE_M else say(
                "measure.bookmark", name=mark.name, distance=words.distance_text(distance, self._units()),
                direction=words.direction_text(bearing, self.settings["bearing"],
                                               describer.words_facing(w, self.settings)))
            return Response().speak(self._with_start(text, start), ASSERTIVE)
        if area is None:
            area = self.current_feature
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return self.measure_to(area)

    def _measure_along(self, **_a) -> Response:
        """Shift+N on the map: the distance along the line from the measure start to where you are (P5-T5b, INF-12),
        "1.4 kilometres along Spring Road from Buttercross.", by network_along.along(). The line is the one network
        mode is on, else the current feature where it is a line you are on, else the nearest line. Refused, with
        the blocked sound, with no measure start, off a line, or where the start is not on one continuous line."""
        self._measure_lost = None
        olat, olon, start = self._measure_origin()
        lost, self._measure_lost = self._measure_lost, None
        r = self._along_said(olat, olon, start)
        if lost:
            r.announcements.insert(0, {"text": say("measure.start_gone", name=lost), "channel": SPEECH,
                                       "priority": ASSERTIVE})
        return r

    def _along_said(self, olat: float, olon: float, start: str | None) -> Response:
        if start is None:
            return Response().earcon("blocked").speak(say("measure.along_no_start"), ASSERTIVE)
        w = self.world
        nets = self.store.network
        if not network_along.line_types(nets.types_at(w.lat, w.lon)):
            return Response().earcon("blocked").speak(say("network.none"), ASSERTIVE)
        types, prefer = None, None
        state = w.network
        if state is not None:   # the line network mode is on: the link you are on, or came along, or chose
            types = [state.network_type]
            way = state.link if state.link is not None else (state.came or state.chosen)
            lid = way if state.link is not None else (way.link if way is not None else None)
            if lid is not None:
                prefer = lambda k, lid=lid: network_mode.same_link(k.id, lid)
        else:
            feature = self.current_feature
            if feature is not None and self._geometry(feature) != "area":
                prefer = lambda k, fid=feature.id: k.feature == fid
        found = network_along.along(nets, olat, olon, w.lat, w.lon, types=types, prefer=prefer)
        if found.outcome == "not_on_line":
            return self._not_on_a_line()
        if found.outcome == "not_continuous":
            return Response().earcon("blocked").speak(say("measure.along_not_one_line"), ASSERTIVE)
        line = self._link_name(found.link)
        if found.outcome == "fork":
            return Response().earcon("blocked").speak(say("measure.along_fork", line=line), ASSERTIVE)
        if found.outcome == "here":
            return Response().speak(say("measure.at_start", name=start), ASSERTIVE)
        units = self._units()
        if found.outcome == "two_ways":
            return Response().speak(say("measure.along_two_ways", line=line, name=start,
                                        distance=words.distance_text(found.distance_m, units),
                                        other=words.distance_text(found.other_m, units)), ASSERTIVE)
        return Response().speak(say("measure.along", line=line, name=start,
                                    distance=words.distance_text(found.distance_m, units)), ASSERTIVE)

    def measure_to(self, area) -> Response:
        """Say the distance and bearing from here to a feature, without moving (INF-3, INF-8). Search
        results use this too (P3-T8b)."""
        w = self.world
        olat, olon, start = self._measure_origin()
        if self.settings["measure_to"] == "centre":
            lat, lon = self._spot_of(area)
            distance, bearing, _ = geodesy.inverse(olat, olon, lat, lon)
            key = "measure.centre"
        else:
            border = self._geometry(area) == "area"
            found = self.store.measure(area, olat, olon, border=border)
            if found is None:
                return Response().earcon("blocked").speak(say("measure.none", name=area.name), ASSERTIVE)
            distance, bearing = found.distance_m, found.bearing_deg
            key = "measure.border" if found.inside else "measure.item"
            if distance < 1.0:
                key = "measure.here"
        text = say(key, name=area.name, distance=words.distance_text(distance, self._units()),
                   direction=words.direction_text(bearing, self.settings["bearing"], describer.words_facing(w, self.settings)))
        return Response().speak(self._with_start(text, start), ASSERTIVE)
