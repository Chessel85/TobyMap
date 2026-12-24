"""Where am I, P within an area or on a road, At, On and Near, and coordinates (LOC-1, LOC-4, LOC-5, INF-1).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import math

from mapcore import network_mode
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M, ON_LINE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, TRAVELLED_BY_FEATURE, _unparished, centre_of
from mapcore.store.store import NEAR_COARSE_M

POSITION_CENTRE_SHARE = 0.02   # P says "At the centre" within this share of the area's width or height (P6-T10)
POSITION_CENTRE_MAX_M = 500.0  # and never further than this from it
ON_AGAIN_M = 50.0   # a line the search near finds this much beyond On's reach is measured again (P6-T21)
AT_ON_NEAR_LIMIT = 100   # the visible points and lines, nearest first, At, On and Near choose from (P6-T21)


class PositionCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _where_am_i(self, **_a) -> Response:
        """Space. In network mode, the junction you are at or the place along the link, as on arrival, then the place
        (P5-T2o, NAV-11): "Junction of Spring Road and Catherines Close. Spring Road continues ahead. Catherines Close
        on the right. Townhill Park, Southampton, Hampshire." """
        self.areas = self._here()
        said = self._network_here_said()
        if said is not None:
            return Response(panel_stale=True).speak(say("network.where", said=said, place=self._place_and_town()),
                                                    ASSERTIVE)
        return Response(panel_stale=True).speak(self._place_with_town(), ASSERTIVE)

    def _position(self, **_a) -> Response:
        """P (P6-T10, DP314, INF-1): where you are within an area. The area is the current feature, when it is an
        area; otherwise, as in network mode on a road, the smallest area you are in. "3.2 kilometres north-west of the
        centre of Jefferson County. Nearest edge 80 metres north." The centre is the one Enter goes to (centre_of);
        the nearest edge is the nearest point of the area's border or coast, on its real shape, as Nearby measures.
        Outside the area, after Enter on one whose centre is outside it: "Outside Jefferson County. Nearest edge ...".
        Said by the screen reader, as Space is, whatever the verbosity."""
        self.areas = self._here()
        text = self._position_in_area()
        road = self._position_on_road()
        if road is not None:   # P6-T22: on a road, railway or river, the line first
            text = say("position.road_with_area", road=road, area=text)
        return Response().speak(text, ASSERTIVE)

    def _position_in_area(self) -> str:
        """What P says of where you are within the area (P6-T10)."""
        area = self._position_area()
        if area is None:
            return say("position.none")
        w = self.world
        name = words.name_after_of(area.name)
        units = self._units()
        edge = self.store.measure(area, w.lat, w.lon, border=True)
        # Inside by the exact test "where am I" uses: Store.measure's own "inside" comes from the part of the shape
        # nearest you, which can be another tile's, and says outside where you are not.
        inside = any(a.id == area.id for a in self.store.at(w.lat, w.lon))
        if not inside:
            where = say("position.outside", name=area.name)
        else:
            distance, bearing, _ = geodesy.inverse(*centre_of(area.record), w.lat, w.lon)
            if distance <= self._position_centre_m(area):
                where = say("position.centre", name=name)
            else:
                where = say("position.from_centre", name=name, distance=words.distance_text(distance, units),
                            direction=words.direction_text(bearing, self.settings["bearing"]))
        if edge is None:
            return where
        edge_said = say("position.edge", distance=words.distance_text(edge.distance_m, units),
                        direction=words.direction_text(edge.bearing_deg, self.settings["bearing"],
                                                       describer.words_facing(w, self.settings)))
        return say("position.with_edge", where=where, edge=edge_said)

    def _position_on_road(self) -> str | None:
        """P on a road, a railway or a river (P6-T22, DP315, INF-1): in network mode on one, or outside it on the
        current feature when it is a line of the network you are on, as after choosing a road and jumping to it.
        "On the M3. Junction 3, 1.2 kilometres east. Junction 2, 3 kilometres west." At a junction, it is said first:
        "On Spring Road. Junction of Spring Road and Catherines Close, here. ...". Each way along the line, the next
        junction with a choice, as network mode finds it, by how far along the line it is and the direction to it;
        nearest first. Junctions are named as network mode names them: a motorway junction by its number and name,
        another by its roads, the end of a road as a dead end. None elsewhere, and on a border or the coast."""
        w, nets = self.world, self.store.network
        state = w.network
        feature = self.current_feature
        junction = None
        if state is not None:
            if state.network_type not in TRAVELLED_BY_FEATURE:
                return None
            classes = state.classes
            place = self._network_place()
            if place is None:
                return None
            what, it = place
            if what == "junction":
                junction, link, along = it, None, 0.0
            else:
                link, along = it, state.along_m
        else:
            if feature is None or self._geometry(feature) != "line" or not nets.types_at(w.lat, w.lon):
                return None
            found = network_mode.entry(nets, feature, w.lat, w.lon, False)
            if found is None or found.network_type not in TRAVELLED_BY_FEATURE:
                return None
            classes, link, along = found.classes, found.on.link, found.on.along_m
            here = network_mode.junction_here(nets, found.on, classes)
            if here is not None:
                junction = here[0]
        road_id = feature.id if feature is not None else (link.feature if link is not None else None)
        if junction is not None:
            ends = network_mode.choices(junction, classes)
            own = [e for e in ends if road_id is not None and e.link.feature == road_id]
            starts = [(e.link, 0.0 if e.at_start else e.link.length_m, e.at_start) for e in (own or ends)]
            link = link or (own or ends or [None])[0]
            link = getattr(link, "link", link)
        else:
            starts = [(link, along, True), (link, along, False)]
        if link is None:
            return None
        if feature is not None and feature.id == link.feature:
            name = str(feature.name or self._link_name(link))
        else:
            name = self._link_name(link)
        said = [say("position.road", name=words.name_after_at(name))]
        if junction is not None:
            said.append(say("position.road_at", junction=words.sentence_start(self._junction_words(junction, classes))))
        units, style, facing = self._units(), self.settings["bearing"], describer.words_facing(w, self.settings)
        ways, seen = [], []   # a list: two or three ids, compared as they are
        for start_link, start_along, forwards in starts:
            go = network_mode.ahead(nets, start_link, start_along, forwards, classes)
            if go.junction is None or go.junction.id in seen \
                    or (junction is not None and go.junction.id == junction.id):
                continue
            seen.append(go.junction.id)
            _d, bearing, _ = geodesy.inverse(w.lat, w.lon, go.junction.lat, go.junction.lon)
            ways.append((go.distance_m, say("position.road_way",
                                            junction=words.sentence_start(self._junction_words(go.junction, classes)),
                                            distance=words.distance_text(go.distance_m, units),
                                            direction=words.direction_text(bearing, style, facing))))
        said += [text for _m, text in sorted(ways, key=lambda x: x[0])]
        return " ".join(said)

    def _position_area(self):
        """The area P is about: the current feature, when it is an area; otherwise the smallest area here, leaving
        out land in no parish, as Within does. None where there is none."""
        current = self.current_feature
        if current is not None and self._geometry(current) == "area":
            return current
        areas = [a for a in self.areas if self._geometry(a) == "area" and not _unparished(a.id)]
        return min(areas, key=lambda a: getattr(a, "area_km2", 0.0)) if areas else None

    @staticmethod
    def _position_centre_m(area) -> float:
        """How near its centre P says "At the centre of" an area: within 2 percent of its width or height, whichever
        is more, and never more than 500 metres (P6-T10)."""
        bbox = area.record.get("bbox")
        if not bbox:
            return 0.0
        return min(POSITION_CENTRE_MAX_M, POSITION_CENTRE_SHARE * max(geodesy.box_size_m(bbox)))

    def _place_with_town(self) -> str:
        """The place as Space says it: "Near Winchester. Hampshire, England, ..." when a town is near. Space and
        Go to say it; a step says it only when it changes (P3-T28p, P4-T14b, P4-T17am). A current line or place
        you are at comes first, as Within lists it first: "River Itchen, here. Near Winchester. Hampshire, ..." (P4-T14d, the PO's note on
        checklist step 3.3). It is the most exact thing about where you are, and the PO asked that Space start
        with it; a town it is itself is not named again as near."""
        here = self.current_bookmark or self._current_here()   # a current bookmark: you are at it (P4-T8d)
        place = self._place_and_town([here.name] if here is not None else [])
        if here is not None:
            place = say("place.current_here", name=here.name, place=place)
        return place

    def _place_and_town(self, also_said=()) -> str:
        """The areas here, after At, On or Near when there is one (P6-T21): "Near Winchester. Hampshire, ..."."""
        place = self._place_text()
        spot = self._at_on_near(list(also_said))
        if spot is not None:
            place = describer.spot_text(spot, place)
        return place

    def _current_here(self):
        """The current feature when it is a line or a place you are at, under HERE_M from its nearest point, as
        Within says "River Itchen, here" (P3-T29h); otherwise None."""
        current = self.current_feature
        if current is None or self._geometry(current) == "area":
            return None
        distance, _bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, *self._nearest_point_of(current))
        return current if distance < HERE_M else None

    def _at_on_near(self, also_said=(), areas=None):
        """At, On or Near (P6-T21, DP315, LOC-5), by describer.at_on_near's rule, or None: from the visible points
        and lines only, those in a layer that is on, inside its scale range and drawn at this scale (DP160). Lines of
        latitude and longitude and bookmarks are never named. None in network mode, as what is said there names the
        roads or rivers you are on and at, and the points beside them (P5-T2o, P5-T13t); P says the road (P6-T22). The
        current feature said as "here", and a current bookmark, are not said again. `areas` are the areas here, when
        not yet self.areas."""
        w = self.world
        if w.network is not None:
            return None
        zoom = w.zoom_m
        shown = self.visible.shown_layers(zoom)
        widest, geometry = {}, {}
        for layer in self.layers.layers():
            if layer.id in shown and layer.geometry in ("point", "line") and not layer.own \
                    and layer.group != "Graticule":
                widest.setdefault(layer.id, layer.max_zoom_m)
                geometry.setdefault(layer.id, layer.geometry)
        if not widest:
            return None
        near_m = describer.NEAR_SHARE * zoom
        def accept(a) -> bool:
            return self.visible.big_enough(self.layers.get(a.layer), a.record, zoom) and self._interval_ok(a.record)

        nears = self.store.nearby(w.lat, w.lon, near_m, limit=AT_ON_NEAR_LIMIT, layers=frozenset(widest),
                                  shown_m=zoom, zoom_km=zoom / 1000.0, accept=accept)
        # From a near distance of NEAR_COARSE_M (a scale of 250 km) the search measures on the drawing's shapes, up to
        # a two-thousandth of the distance off (P4-T3h). The lines it finds close to On's reach are measured again
        # within that reach, where the shapes are exact.
        on_m = max(ON_LINE_M, describer.ON_SHARE * w.step_m)
        lines = frozenset(k for k, g in geometry.items() if g == "line")
        if lines and near_m >= NEAR_COARSE_M and any(n.area.layer in lines and n.distance_m < on_m + ON_AGAIN_M
                                                     for n in nears):
            ons = self.store.nearby(w.lat, w.lon, on_m, limit=AT_ON_NEAR_LIMIT, layers=lines, shown_m=zoom,
                                    zoom_km=zoom / 1000.0, accept=accept)
            again = {n.area.id: n for n in ons}
            nears = [again.get(n.area.id, n) for n in nears] + [n for n in ons if n.area.id not in
                                                                 {m.area.id for m in nears}]
        leave_out = {getattr(f, "id", None) for f in (self.current_bookmark, self._current_here()) if f is not None}
        said = self._said(self.areas if areas is None else areas)
        return describer.at_on_near(nears, lambda a: geometry.get(a.layer), widest.get, on_m=on_m, near_m=near_m,
                                    leave_out=leave_out, said_names=[a.name for a in said] + list(also_said))

    def _coordinates(self, **_a) -> Response:
        return Response().speak(words.coordinates_text(self.world.lat, self.world.lon, self.settings["coordinates"],
                                                       self._coordinate_step()), ASSERTIVE)

    def _coordinate_step(self) -> float | None:
        """The step the coordinates are rounded to, or None for every place (the setting)."""
        return self.world.step_m if self.settings["coordinate_places"] == "step" else None

    def _heading(self, **_a) -> Response:
        return Response().speak(describer.heading_report(self.world, self._units()), ASSERTIVE)

    def _visible(self, **_a) -> Response:
        """The size of the visible map, across and up and down the window (DP99).
        Measured along the ground through the centre; never more than the hemisphere."""
        width, height = self.map_size
        from mapcore.render import globe

        radius = globe._radius(self._view_scale(width, height), width, height)

        def across(pixels: float) -> float:
            return 2 * math.asin(min(1.0, pixels / 2 / radius)) * geodesy.R_MEAN_M

        units = self._units()
        return Response().speak(say("visible.area", width=words.distance_text(across(width), units),
                                    height=words.distance_text(across(height), units)), ASSERTIVE)
