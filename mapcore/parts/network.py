"""Network mode: entering and leaving it, travelling, arriving, scratch journeys and turning round
(NAV-5, NAV-6, NAV-12; user experience description 5.5).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import network_mode
from mapcore.describe import describer, say, templates, words
from mapcore.parts.base import ASSERTIVE, Response, SPEECH, TRAVELLED_BY_FEATURE, centre_of
from mapcore.store.network import BESIDE
from mapcore.world.network import NetworkState, Way

TRAIL_LIMIT = 1000   # junctions kept in the route behind you in network mode, for Down (P5-T13h)


class NetworkCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Network mode (P5-T2c; NAV-5, NAV-12, DP274, DP275, DP283; user experience description 5.5) ------------
    # N enters network mode on the line that is the current feature, where you are on it, and leaves it again.
    # Entering never moves you: it faces you along the line towards the nearer junction, in free facing. Leaving
    # with N or M puts back the orientation you had; a jump leaves it too, and says so first.

    def _network_toggle(self, **_a) -> Response:
        if self.world.network is not None:
            return self._network_leave(Response(panel_stale=True, details_stale=True, settings_changed=True))
        return self._network_enter()

    def _not_on_a_line(self) -> Response:
        return Response().earcon("blocked").speak(say("network.not_on_line"), ASSERTIVE)

    def _network_enter(self) -> Response:
        w = self.world
        nets = self.store.network
        if not nets.types_at(w.lat, w.lon):
            return Response().earcon("blocked").speak(say("network.none"), ASSERTIVE)
        feature = self.current_feature
        if feature is None:
            return self._not_on_a_line()
        layer = self.layers.get(feature.layer)
        area = layer is None or layer.geometry == "area"
        # An area is entered only on its border, and only when chosen, as Enter in Bordering chooses it (DP274):
        # the first area Space says, current by default, is not a line you are on.
        if area and self._current is None:
            return self._not_on_a_line()
        found = network_mode.entry(nets, feature, w.lat, w.lon, area, coast=self._coast_is_chosen())
        if found is None:
            return self._not_on_a_line()
        text = self._network_begin(found, feature)
        return Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True).speak(text, ASSERTIVE)

    def _coast_is_chosen(self) -> bool:
        """Whether Enter on a stretch of coast chose the coast where you are now (P5-T2d)."""
        return self._coast_chosen is not None and self._coast_chosen == self._current

    def _network_stay(self, r: Response, network_type: str) -> Response:
        """Enter in the Information panel on another line of the network you were in keeps you in network mode, on
        that line (DP283): the jump's words, then what entering says. Any other item leaves it, as a jump does."""
        w = self.world
        feature = self.current_feature
        if feature is None or self._current is None:
            return r
        area = self._geometry(feature) == "area"
        found = network_mode.entry(self.store.network, feature, w.lat, w.lon, area, only=network_type,
                                   coast=self._coast_is_chosen())
        if found is None:
            return r
        self._network_left = False
        text = self._network_begin(found, feature)
        r.redraw = r.panel_stale = r.details_stale = r.settings_changed = True
        for a in r.announcements:
            if a["channel"] == SPEECH:
                a["text"] = f"{a['text']} {text}"
                return r
        return r.speak(text, ASSERTIVE)

    def _network_begin(self, found, feature) -> str:
        """Start network mode on the line found, where you are, and give what entering says."""
        w = self.world
        nets = self.store.network
        on, classes = found.on, found.classes
        line = self._network_line_name(found.network_type, feature, on.link)
        here = network_mode.junction_here(nets, on, classes)
        if here is not None:
            junction, end = here
            state = NetworkState(found.network_type, w.orientation, junction=junction.id, classes=classes)
            heading = end.bearing
            state.at(junction.id, heading, chosen=Way(end.link.id, end.at_start))
            if network_mode.is_border(found.network_type):
                go = network_mode.ahead(nets, end.link, 0.0 if end.at_start else end.link.length_m, end.at_start,
                                        classes)
                text = self._border_entered(state, feature, end.link, end.at_start, go, heading)
            elif found.network_type == "coast":   # P5-T13r
                go = network_mode.ahead(nets, end.link, 0.0 if end.at_start else end.link.length_m, end.at_start,
                                        classes)
                text = self._coast_entered(end.link, end.at_start, go, heading)
            else:
                text = say("network.entered_at", said=self._junction_said(junction, None, heading, classes))
        else:
            onward = network_mode.ahead(nets, on.link, on.along_m, True, classes)
            back = network_mode.ahead(nets, on.link, on.along_m, False, classes)
            towards_end = onward.distance_m <= back.distance_m
            if on.link.one_way is not None and found.network_type == "roads" and classes is not None:
                towards_end = on.link.one_way == "forwards"   # a one-way road faces the traffic's way (P5-T13at)
            go = onward if towards_end else back
            heading = on.link.bearing_at(on.along_m, towards_end)
            state = NetworkState(found.network_type, w.orientation, link=on.link.id, along_m=on.along_m,
                                 towards_end=towards_end, arrival=heading, classes=classes)
            if network_mode.is_border(found.network_type):
                text = self._border_entered(state, feature, on.link, towards_end, go, heading)
            elif found.network_type == "coast":   # P5-T13r
                text = self._coast_entered(on.link, towards_end, go, heading)
            else:
                text = say("network.entered_on", line=self._flowing(line, on.link, towards_end),
                           where=self._leads_to(go, line, classes),
                           distance=words.distance_text(go.distance_m, self._units()))
        w.enter_network(state, heading)
        self._panel_cache = None
        return text

    def _network_leave(self, r: Response) -> Response:
        """Leave network mode with N or M: the orientation you had is put back, and said with the way you face."""
        self.world.leave_network()
        self._panel_cache = None
        r.redraw = True
        orientation = say(f"movement.orientation_changed.{self.world.orientation}",
                          heading=describer.facing_text(self.world))
        return r.speak(say("network.left_to", orientation=orientation), ASSERTIVE)

    def _network_leave_on_jump(self) -> None:
        """A jump leaves network mode (DP283); run() says so before the jump's own words."""
        if self.world.leave_network():
            self._network_left = True
            self._panel_cache = None

    def _left_network_said(self, r: Response) -> Response:
        """"Left network mode." before the first thing a jump says, in one announcement, so neither cuts off the
        other."""
        left = say("network.left")
        for a in r.announcements:
            if a["channel"] == SPEECH:
                a["text"] = f"{left} {a['text']}"
                return r
        return r.speak(left, ASSERTIVE)

    # Scratch journeys (P5-T2k, DP280, architecture 7.7) -------------------------------------------------------------
    # Moves with Shift held try a route: the first keeps where you are, and letting go of Shift goes back there.

    @property
    def scratch_open(self) -> bool:
        """A scratch journey is open: Shift let go now goes back (network.scratch_end). The shells ask, so a Shift
        let go with none open sends nothing."""
        return self._scratch is not None

    def _scratch_move(self, direction: str, held: bool = False, repeat: bool = False, **_a) -> Response:
        """An arrow with Shift held in network mode: the first keeps a copy of the network state, the place and the
        way you face; each is then the arrow as usual, but does not go into Passed over or the location history and
        does not change the current feature. Outside network mode it does nothing and plays nothing. A held key does
        not repeat, as in network mode."""
        w = self.world
        if w.network is None or held or repeat:
            return Response()
        if self._scratch is None:
            self._scratch = {"network": w.network.copy(), "lat": w.lat, "lon": w.lon, "heading": w.heading,
                             "current": (self._current, self._current_bookmark, self._coast_chosen)}
        return self._network_key(direction, False, scratch=True)

    def _scratch_end(self, **_a) -> Response:
        """Shift let go after a scratch journey: back where it began, facing the same way, with no sound, and where
        you are said as Space says it. The shells send it each time Shift is let go; run() answers nothing when no
        scratch journey is open."""
        if self._scratch is None or self.world.network is None:
            self._scratch = None
            return Response()
        self._scratch_put_back()
        r = self._where_am_i()
        r.redraw = r.details_stale = True
        return r

    def _scratch_put_back(self) -> None:
        start, self._scratch = self._scratch, None
        w = self.world
        self._go_to(start["lat"], start["lon"], None, None)
        w.network = start["network"]
        w.face(start["heading"])
        # The current feature is kept with its place, and a move away forgets it: back at the place, it is put back.
        self._current, self._current_bookmark, self._coast_chosen = start["current"]
        self._turning = None
        self._panel_cache = None

    def _network_key(self, direction: str, held: bool, scratch: bool = False) -> Response:
        """The arrow keys in network mode (P5-T2e). At a junction, Right and Left go round its links, clockwise and
        anticlockwise, the way you came among them; part way along a link, either turns you round. Up travels
        along the chosen link, or on the way you face; Down back the way you came (P5-T2h). Up with no choice, and
        Down at a junction you did not arrive at, play the blocked sound. A held arrow does not repeat."""
        if held:
            return Response()
        if not scratch and self._scratch is not None:   # Shift was let go unheard: the journey goes back first
            self._scratch_put_back()
        state = self.world.network
        if direction in ("west", "east"):
            if state.at_junction:
                return self._network_round(clockwise=direction == "east")
            return self._network_turn_round(clockwise=direction == "east")
        return self._network_travel(back=direction == "south", scratch=scratch)

    # The setting names of the stop point categories (P5-T3a, NAV-6); a culvert goes with the tunnels.
    STOP_SETTINGS = {"bus stop": "network_stop_bus_stop", "pedestrian crossing": "network_stop_crossing",
                     "level crossing": "network_stop_level_crossing", "station": "network_stop_station",
                     "bridge": "network_stop_bridge", "tunnel": "network_stop_tunnel",
                     "culvert": "network_stop_tunnel"}

    def stop_categories(self) -> frozenset:
        """The stop point categories that stop travel in network mode: none while "Stop at points of interest" is
        off, else those chosen in the Network tab (P5-T3a). Each layer checked in "Stop beside the road at" that a
        pack open holds is one more, as "beside:" and its id (P5-T13t)."""
        if not self.settings["network_stop"]:
            return frozenset()
        chosen = [c for c, name in self.STOP_SETTINGS.items() if self.settings[name]]
        offered = {layer.id for layer in self.beside_layers()}
        chosen += [BESIDE + lid for lid in self.settings["network_stop_beside"] if lid in offered]
        return frozenset(chosen)

    def _network_travel(self, back: bool, scratch: bool = False) -> Response:
        """Up or Down in network mode (P5-T2h, user experience description 5.5). From a junction, Up goes along the
        chosen link and Down back along the way you came; part way along a link, Up goes on the way you face and
        Down goes back. Down keeps the way you face, as stepping backwards does (P5-T13h), except on a border or the
        coast, where it turns you round. Travel stops at the next junction with a choice, passing through bends and
        name changes, or part way at the step distance when "Respect step distance on networks" is on (DP284).

        As after a step: the place before is kept in the location history, the crossing sounds play, what changed
        is said after the junction or the place part way along, and the search for what you passed runs in the
        background along the real shape travelled, for Passed over. The current feature becomes the line travelled
        along: a road, railway or river by its own feature; on a border or the coast, the area chosen stays. On a scratch journey none of these three is touched (P5-T2k)."""
        w, state, nets = self.world, self.world.network, self.store.network
        border = network_mode.is_border(state.network_type)
        # Down keeps the way you face (P5-T13h), but on a border or the coast, where it goes back the way you came
        backwards = back and not border and state.network_type != "coast"
        leaving = None   # the junction Up leaves, kept in the route behind you for Down to go back over
        if state.at_junction:
            if not back:
                leaving = (state.junction, state.came, state.chosen)
            junction = nets.junction(state.junction)
            end = network_mode.end_of_way(junction, state.came if back else state.chosen) \
                if junction is not None else None
            if end is None:
                return Response().earcon("blocked")
            link, along, forwards = end.link, (0.0 if end.at_start else end.link.length_m), end.at_start
            # Up back the way you came along a carriageway of a pair: along the other one, with its traffic (P5-T13at)
            other = network_mode.other_carriageway(nets, link, along, forwards) \
                if not back and self._keeps_to_traffic(state) else None
            if other is not None:
                link, along, forwards = other[0].link, other[0].along_m, other[1]
        else:
            link = nets.link(state.link)
            if link is None:
                return Response().earcon("blocked")
            along, forwards = state.along_m, state.towards_end != back
        limit = w.step_m if self.settings["network_step_distance"] else None
        went = network_mode.travel(nets, link, along, forwards, state.classes, limit_m=limit,
                                   stops=self.stop_categories())
        if went.junction is None and went.distance_m < 0.5:   # nowhere to go, such as a damaged record ahead
            return Response().earcon("blocked")
        if leaving is not None:
            state.trail.append(leaving)
            del state.trail[:-TRAIL_LIMIT]
        area_before = state.area
        if border:   # round the same area, or off round another along a third border (P5-T2l, DP279)
            state.area, state.area_left = network_mode.kept(state.area, state.area_left, went.link, went.forwards)
        before = self._place_now()
        kept = self.current_feature
        coast = self._coast_is_chosen()
        if not scratch:
            self._remember_place(before)
        self._held_path = []
        if went.junction is not None:
            lat, lon = went.junction.lat, went.junction.lon
        else:
            lat, lon = went.link.point_at(went.along_m)
        self._go_to(lat, lon, None, None)
        if state.network_type in TRAVELLED_BY_FEATURE:
            feature = went.link.feature
        elif border and state.area is not None:   # the area you go round, which a third border changes
            feature = state.area
        else:
            feature = kept.id if kept is not None else None
        if feature is not None and not scratch:
            self.set_current_feature(feature)
            if coast:
                self._coast_chosen = self._current
        if went.junction is not None:
            if backwards:
                said = self._network_arrive_backwards(went.junction, went.came, went.heading)
            else:
                said = self._network_arrive(went.junction, went.came, went.heading, area_before=area_before)
            if not border:
                said = self._moved_said(went.distance_m, said, name=getattr(went.junction, "name", None))
        else:
            facing = (went.heading + 180.0) % 360.0 if backwards else went.heading
            state.on(went.link.id, went.along_m, went.forwards != backwards, facing)
            w.face(facing)
            self._panel_cache = None
            state.stop = went.stop
            if went.stop is not None and went.stop.feature and not scratch \
                    and self.store.feature(went.stop.feature) is not None:
                self.set_current_feature(went.stop.feature)   # a bus stop is the current feature (P5-T3c)
            said = self._stop_said(went.link, went.stop, went.distance_m) if went.stop is not None \
                else self._part_way_said(went.link)
        r = self._moved()
        changed = self._changes_said()
        r.speak(f"{said} {changed}" if changed else said, ASSERTIVE)
        path = list(went.path)
        along = went.features   # the lines travelled along are not crossed or passed
        r = self._crossing_sounds(r, path, along)
        return r if scratch else self._crossed_after(r, path, along)

    def _changes_said(self, always: bool | None = None) -> str:
        """What changed since the last place described, as a step says it (ANN-1), for travel in network mode to
        say after where it stops; "" when nothing did. always=False says nothing where nothing changed, even with
        "say the place after every step" on, as for each move of a drive (P5-T6c)."""
        old_near = self.near
        new = self._here()
        always = self.settings["say_place_always"] if always is None else always
        text = describer.announcement(self._said(self.areas), self._said(new), self.why_none_here,
                                      self.settings["say_area"], always,
                                      old_near=old_near, new_near=self.near)
        self.areas = new
        return text or ""

    def _network_arrive(self, junction, came, arrival: float, area_before=None) -> str:
        """Arrive at a junction along came (the junction's end of the link you came along), facing arrival, the
        last stretch of the real line: Up's choice is set as DP282 says (network_mode.arrival_choice), and what is
        said there is given (P5-T2g). Travel calls it (_network_travel, P5-T2h). On a border, Up's choice is the
        way on round the area, and what is said is what changes (P5-T2l); area_before is the area you went round
        before this journey."""
        state = self.world.network
        border = network_mode.is_border(state.network_type)
        coast = state.network_type == "coast"
        if border:
            choice = network_mode.round_end(junction, came, state.area, state.area_left, state.classes)
        elif coast:   # on along the coast, however sharply it turns (P5-T13r)
            choice = self._coast_on(junction, came)
        else:
            choice = network_mode.arrival_choice(junction, came, arrival, state.classes)
        state.at(junction.id, arrival, came=None if came is None else Way(came.link.id, came.at_start),
                 chosen=None if choice is None else Way(choice.link.id, choice.at_start))
        self.world.face(arrival)
        self._panel_cache = None
        if border:
            return self._border_arrived(came, choice, area_before)
        if coast:
            return self._coast_arrived(junction, came, choice)
        return self._junction_said(junction, came, arrival, state.classes)

    def _network_arrive_backwards(self, junction, came, heading: float) -> str:
        """Arrive at a junction by Down, going backwards along came (the junction's end of the link travelled),
        the last stretch of it running heading: you still face the way you did, back along that link, and it is
        Up's choice, so Up takes you forward again (P5-T13h). The way behind you, which Down goes on along, is the
        way you had come into this junction, where the route behind you says so; else the link Up would choose
        were you to turn round, if any. The roads are said from the way you face, every one of them, the way behind
        you among them, as the road you came back along is ahead (P5-T13au)."""
        state = self.world.network
        facing = (heading + 180.0) % 360.0
        ahead = Way(came.link.id, came.at_start)
        if state.trail and state.trail[-1][0] == junction.id and ahead.same(state.trail[-1][2]):
            behind = state.trail.pop()[1]
            behind_end = network_mode.end_of_way(junction, behind)
        else:
            behind_end = network_mode.arrival_choice(junction, came, heading, state.classes)
            behind = None if behind_end is None else Way(behind_end.link.id, behind_end.at_start)
        state.at(junction.id, facing, came=behind, chosen=ahead, backwards=True)
        self.world.face(facing)
        self._panel_cache = None
        return self._junction_said(junction, None, facing, state.classes)

    def _network_round(self, clockwise: bool) -> Response:
        """Right or Left at a junction: the next link round, chosen, faced and said (user experience description
        5.5). The world faces the link at once; the beacon follows over the turn time (_turn, P5-T2i)."""
        w, state, nets = self.world, self.world.network, self.store.network
        junction = nets.junction(state.junction)
        chosen = network_mode.end_of_way(junction, state.chosen) if junction is not None else None
        came = network_mode.end_of_way(junction, state.came) if junction is not None else None
        nxt = None if junction is None else network_mode.next_choice(junction, chosen, w.heading, clockwise,
                                                                      state.classes, came=came)
        if nxt is None:
            return Response().earcon("blocked")
        state.chosen = Way(nxt.link.id, nxt.at_start)
        self._turning = (w.heading, clockwise)
        w.face(nxt.bearing)
        self._panel_cache = None
        return self._link_heard(Response(redraw=True, panel_stale=True), nxt.bearing, self._choice_words(nxt))

    def _network_turn_round(self, clockwise: bool | None = None) -> Response:
        """Left or Right part way along a link: turn round to face the other way along it, and hear where it leads
        now (user experience description 5.5). The beacon goes round over the turn time, clockwise for Right
        (P5-T2i). On one carriageway of a dual carriageway or motorway you cross to the other, at the point beside
        you, going with its traffic, so the exits ahead are the ones you can take (P5-T13at)."""
        w, state, nets = self.world, self.world.network, self.store.network
        link = nets.link(state.link)
        if link is None:
            return Response().earcon("blocked")
        towards_end = not state.towards_end
        along = state.along_m
        other = network_mode.other_carriageway(nets, link, along, towards_end) \
            if self._keeps_to_traffic(state) else None
        if other is not None:
            on, towards_end = other
            feature = self.current_feature
            link, along = on.link, on.along_m
            lat, lon = link.point_at(along)
            self._go_to(lat, lon, None, None)
            if feature is not None:   # the road stays current: its other carriageway's own feature, if it has one
                self.set_current_feature(link.feature if link.feature and self.store.feature(link.feature)
                                         is not None else feature.id)
        heading = link.bearing_at(along, towards_end)
        state.on(link.id, along, towards_end, heading)
        if network_mode.is_border(state.network_type):   # the area you go round is now on your other side
            state.area, state.area_left = network_mode.kept(state.area, state.area_left, link, towards_end)
        self._turning = (w.heading, clockwise)
        w.face(heading)
        self._panel_cache = None
        return Response(redraw=True, panel_stale=True, details_stale=True).speak(self._part_way_said(link), ASSERTIVE)

    @staticmethod
    def _keeps_to_traffic(state) -> bool:
        """Whether travel keeps to the way the traffic goes on one-way roads (P5-T13at): on roads, where only roads
        show. Entered on a footpath, every link shows and you may walk either way along a one-way street."""
        return state.network_type == "roads" and state.classes is not None

    def _moved_said(self, distance_m: float, said: str, name: str | None = None) -> str:
        """What is said on arriving, led by the distance moved (P5-T13f): "Moved 94 metres to junction of Peartree
        Avenue and Brownlow Avenue. ..." The application's own first word starts small; name, when said starts with it,
        keeps its capital: "Moved 1.3 kilometres to Stoneham, junction 5, ..." (P5-T13as)."""
        place = said if name and said.startswith(str(name)) else said[:1].lower() + said[1:]
        return say("network.moved", distance=words.distance_text(distance_m, self._units()), place=place)

    def _stop_said(self, link, stop, moved_m: float | None = None) -> str:
        """A stop point travel stopped at (P5-T3b, NAV-6): "Bus stop, Spring Road (Stop B), 60 metres along Spring
        Road." or "Bridge over the River Itchen, 120 metres along Bridge Street."""
        state = self.world.network
        feature = self.current_feature
        if feature is None or (state.network_type in TRAVELLED_BY_FEATURE and feature.id != link.feature):
            line = self._link_name(link)
        else:
            line = self._network_line_name(state.network_type, feature, link)
        behind = network_mode.ahead(self.store.network, link, state.along_m, not state.towards_end, state.classes)
        t = templates()["network"]["stop_kinds"]
        key = stop.category.replace(" ", "_")
        name = None   # a name of its own, which keeps its capital after the distance moved (P5-T13as)
        if stop.category == "beside":   # a point beside the road, by its name as the Names setting says it (P5-T13t)
            area = self.store.feature(stop.feature) if stop.feature else None
            what = str(area.name) if area is not None else (stop.words or "")
            if area is not None and what.casefold() != str(area.record.get("type") or "").casefold():
                name = what   # not a point named only by its kind, such as "Post box"
        elif stop.category == "pedestrian crossing":
            what = t["crossing_kinds"].get(stop.words or "", t["pedestrian_crossing"])
        elif stop.words:
            on_waterway = state.network_type == "waterways"
            what = say("network.stop_with_" + ("on" if on_waterway else "over"), kind=t[key], words=stop.words) \
                if stop.category in ("bridge", "tunnel", "culvert") else say("network.stop_named", kind=t[key],
                                                                             words=stop.words)
        else:
            what = t[key]
        side = self._stop_side(link, stop, state.towards_end)
        if side is not None:   # a bus stop's or a point's side of the road, the way you travel (P5-T13k, P5-T13t)
            what = say("network.stop_side", what=what, side=templates()["network_sides"][side])
        if moved_m is not None:   # travel stopped here: the distance moved first (P5-T13f)
            return self._moved_said(moved_m, f"{what}.", name=name)
        return say("network.stop", what=what, along=words.distance_text(behind.distance_m, self._units()), line=line)

    def _stop_side(self, link, stop, forwards: bool) -> str | None:
        """"left" or "right": which side of the road a bus stop or a point beside the road is on, going along the
        link forwards or back (P5-T13k, P5-T13t), from the stop's own point, so no build is needed. None for another
        kind of stop point, a bus stop with no point of interest, or one mapped on the road itself."""
        if stop.category not in ("bus stop", "beside") or not stop.feature:
            return None
        area = self.store.feature(stop.feature)
        if area is None:
            return None
        lat, lon = centre_of(area.record)
        return network_mode.side_of(link, stop.along_m, forwards, lat, lon)

    def _part_way_said(self, link) -> str:
        """Where you are part way along a link, facing along it: "Spring Road, 100 metres along, 40 metres to
        Catherines Close." (P5-T2g): how far behind the last junction is, how far ahead the next, and where it
        leads. Travel says it when it stops part way (P5-T2h); turning round says it too."""
        state, nets = self.world.network, self.store.network
        if network_mode.is_border(state.network_type):
            return self._border_part_way(link)
        if state.network_type == "coast":   # P5-T13r
            return self._coast_part_way(link)
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        feature = self.current_feature
        own = state.network_type in TRAVELLED_BY_FEATURE   # a road is named by its own feature, if it is current
        if feature is None or (own and feature.id != link.feature):
            line = self._link_name(link)
        else:
            line = self._network_line_name(state.network_type, feature, link)
        units = self._units()
        return say("network.part_way", line=self._flowing(line, link, state.towards_end),
                   along=words.distance_text(behind.distance_m, units),
                   distance=words.distance_text(go.distance_m, units), where=self._leads_to(go, line, state.classes))
