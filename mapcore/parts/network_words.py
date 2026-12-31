"""What network mode says: links, junctions, choices, exits, and where you are (NAV-5, NAV-11).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import network_mode
from mapcore.describe import say, templates, words
from mapcore.geo import formats
from mapcore.parts.base import ASSERTIVE, Response
from mapcore.world.network import Way


class NetworkWords:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _link_heard(self, r: Response, bearing: float, text: str) -> Response:
        """A link chosen at a junction heard from its direction (P5-T2j, DP270, roadRoaming.md 5.4): a short tone,
        then its words in the spatial voice from the same place, as Hear its direction does, so each link's words
        move round you as you press Right. Its direction is measured from the way you faced on arrival, as the
        words are (DP276): you face the link at once, so from the way you face it would always be ahead. The tone
        is the earcon network_link, which can be switched off; the words are still said. Muted, the screen reader
        says them, as before."""
        from mapcore.sound.scene import place

        if self.settings["mute"]:
            return r.speak(text, ASSERTIVE)
        arrival = self.world.network.arrival
        sound = place("network_link", bearing, 0.0, arrival, self.world.zoom_m, self.curve(),
                      self.settings["sound_mode"]).to_dict()
        sound["file"] = self.earcon_file("network_link")
        sound["gain"] *= sound["file"]["gain"]   # the earcon's own volume (P2-T17p)
        r.sounds.append(sound)
        r.voice = self._spatial_voice(text, bearing, 0.0, arrival)
        return self._label_out(r, text)

    def _choice_words(self, end) -> str:
        """A link at a junction: "Chessel Avenue, 220 metres, to Westfield Road and Hill Lane.", or the way you
        came, "Back, Spring Road, the way you came, 140 metres, to Catherines Close." (P6-T101). The direction by the setting Network mode directions (P5-T2f,
        DP277): relative, first, "Right, Chessel Avenue, ...", measured from the way you faced on arrival (DP276);
        absolute, after the name, "Chessel Avenue, north-east, ...". A one-way street says which way the traffic
        goes, a dual carriageway says so (DP269, P5-T2g). At a roundabout, an exit says its number first, counted
        from the one after the way you came in, the way the traffic goes: "First exit, left, Station Road, ..."
        (P5-T2m, DP267)."""
        state = self.world.network
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        if network_mode.is_border(state.network_type):   # P5-T2l
            name, where, back = self._border_choice(end)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, self._units()), where=where)
            if back:
                return say("network.choice_back", **fields)
        elif state.network_type == "coast":   # P5-T13r
            name = self._coast_link(end.link, end.at_start)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, self._units()),
                          where=self._coast_where(go))
            if state.came is not None and state.came.same(Way(end.link.id, end.at_start)):
                return say("network.choice_back", **fields)
        else:
            name = self._link_name(end.link)
            if state.came is not None and state.came.same(Way(end.link.id, end.at_start)):
                return say("network.choice_back", name=self._flowing(name, end.link, end.at_start),
                           distance=words.distance_text(go.distance_m, self._units()),
                           where=self._leads_to(go, name, state.classes, here=state.junction))
            here = self.store.network.junction(state.junction) if state.at_junction else None
            split = here is not None and network_mode.is_split_arm(here, end, state.classes)
            fields = dict(name=self._link_name_with(end.link, end.at_start, split),
                          distance=words.distance_text(go.distance_m, self._units()),
                          where=self._leads_to(go, name, state.classes, here=state.junction))
        setting = self.settings["network_directions"]
        direction = words.network_direction_text(end.bearing, setting, self.settings["bearing"], state.arrival)
        number = self._exit_number(end)
        if number is not None:
            fields["exit"] = self._exit_words(number)
            if setting == "absolute":
                return say("network.exit_choice_absolute", direction=direction, **fields)
            return say("network.exit_choice", direction=direction, **fields)
        if setting == "absolute":
            return say("network.choice_absolute", direction=direction, **fields)
        return say("network.choice", direction=words.sentence_start(direction), **fields)

    def _exit_number(self, end) -> int | None:
        """The roundabout exit a link at the junction you are at is, counted from the way you came in; None
        elsewhere, or with no way in (P5-T2m)."""
        state = self.world.network
        if not state.at_junction or state.came is None:
            return None
        junction = self.store.network.junction(state.junction)
        if junction is None or not network_mode.is_roundabout(junction):
            return None
        return network_mode.exit_number(junction, network_mode.end_of_way(junction, state.came), end, state.classes)

    @staticmethod
    def _exit_words(number: int) -> str:
        """"First exit", ..., "Tenth exit", then "Exit 11"."""
        named = say("network.exits")
        return named[number - 1] if number <= len(named) else say("network.exit_number", number=number)

    # Where you are in network mode (P5-T2o, NAV-11, user experience description 5.5) ------------------------------
    # The current place is the junction you are at, or the link you are part way along: Space says it as on arrival,
    # with the area; Details lists the roads at the junction, or describes the link. The line's own feature stays the
    # current feature for the Information panel's groups, so Overlapping still gives a road's crossings.

    def _network_place(self):
        """("junction", Junction) or ("link", Link) in network mode; None outside it, or where the record cannot be
        read."""
        state = self.world.network
        if state is None:
            return None
        nets = self.store.network
        if state.at_junction:
            junction = nets.junction(state.junction)
            return None if junction is None else ("junction", junction)
        link = nets.link(state.link)
        return None if link is None else ("link", link)

    def _network_here_said(self) -> str | None:
        """What Space says of the junction or link you are at, as on arrival, measured from the way you faced then
        (DP276); None outside network mode."""
        place = self._network_place()
        if place is None:
            return None
        what, it = place
        if what == "link":
            stop = self.world.network.stop
            return self._stop_said(it, stop) if stop is not None else self._part_way_said(it)
        state = self.world.network
        if network_mode.is_border(state.network_type):
            return self._border_here(it)
        if state.network_type == "coast":   # P5-T13r
            return self._coast_here(it)
        # after Down, every road, as Down said them (P5-T13au)
        came = None if state.backwards else network_mode.end_of_way(it, state.came)
        return self._junction_said(it, came, state.arrival, state.classes)

    def _network_kind(self, link) -> str | None:
        """A link's kind in words, "residential street", "railway line"; None for a border or the coast, whose kind
        its name says, and for a link with no name or number, which is named by its kind."""
        if network_mode.is_border(self.world.network.network_type) or self.world.network.network_type == "coast":
            return None
        if not link.name and not link.ref:
            return None
        d = templates().get("details", {})
        return d.get("street_types", {}).get(link.kind) or d.get("network_kinds", {}).get(link.kind) \
            or link.kind.replace("_", " ") or None

    def _network_details(self, place) -> str:
        """Details in network mode (P5-T2o, UX 5.5). At a junction: what it is, then each road there from left to
        right, from the way you faced on arrival, with its kind, its length to the next junction, its direction and
        where it leads. Part way along a link: its name, kind, length from junction to junction, and how far each
        way to where it leads."""
        what, it = place
        state, nets, units = self.world.network, self.store.network, self._units()
        border = network_mode.is_border(state.network_type)
        if what == "link":
            go = network_mode.ahead(nets, it, state.along_m, state.towards_end, state.classes)
            behind = network_mode.ahead(nets, it, state.along_m, not state.towards_end, state.classes)
            if border:
                name = say("network.border_of", name=self._area_name(state.area))
                back_area, back_left = network_mode.kept(state.area, state.area_left, it, not state.towards_end)
                ahead_to = self._border_where(go, state.area, state.area_left, state.classes)
                behind_to = self._border_where(behind, back_area, back_left, state.classes)
            else:
                name = say("network.coast") if state.network_type == "coast" \
                    else self._link_name_with(it, state.towards_end)
                line = self._link_name(it)
                ahead_to = self._leads_to(go, line, state.classes)
                behind_to = self._leads_to(behind, line, state.classes)
            lines = [name] if state.stop is None else [self._stop_said(it, state.stop), name]   # P5-T3c
            kind = self._network_kind(it)
            if kind:
                lines.append(say("details.type", value=kind))
            lines.append(say("details.network_length",
                             value=words.distance_text(go.distance_m + behind.distance_m, units)))
            lines.append(say("details.network_ahead", distance=words.distance_text(go.distance_m, units),
                             where=ahead_to))
            lines.append(say("details.network_behind", distance=words.distance_text(behind.distance_m, units),
                             where=behind_to))
            return "\n".join(lines)
        came = network_mode.end_of_way(it, state.came)
        head = say("network.border_of", name=self._area_name(state.area)) if border \
            else self._junction_words(it, state.classes)
        lines = [head]
        behind_bearing = (state.arrival + 180.0) % 360.0
        ends = sorted(network_mode.choices(it, state.classes, came),
                      key=lambda e: ((e.bearing - behind_bearing) % 360.0, e.bearing))
        setting, style = self.settings["network_directions"], self.settings["bearing"]
        for e in ends:
            go = network_mode.ahead(nets, e.link, 0.0 if e.at_start else e.link.length_m, e.at_start, state.classes)
            back = state.came is not None and state.came.same(Way(e.link.id, e.at_start))
            if border:
                name, where, _back = self._border_choice(e)
            elif state.network_type == "coast":   # P5-T13r
                name = self._coast_link(e.link, e.at_start)
                where = "" if back else self._coast_where(go)
            else:
                name = self._link_name_with(e.link, e.at_start, network_mode.is_split_arm(it, e, state.classes))
                where = "" if back else self._leads_to(go, self._link_name(e.link), state.classes, here=state.junction)
            kind = self._network_kind(e.link)
            if kind:
                name = say("details.network_name_kind", name=name, kind=kind)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, units),
                          direction=words.network_side_text(e.bearing, setting, style, state.arrival))
            line = say("details.network_road_back", **fields) if back \
                else say("details.network_road", where=where, **fields)
            number = None if back else self._exit_number(e)
            if number is not None:
                line = say("details.network_exit", exit=self._exit_words(number), line=line)
            lines.append(line)
        return "\n".join(lines)

    def _network_line_name(self, network_type: str, feature, link) -> str:
        """The line you enter on, by its feature: a road or river by its name, an area's border as its border."""
        if network_type.startswith("borders-"):
            return say("network.border_of", name=feature.name)
        if network_type == "coast":
            return say("network.coast")
        return feature.name or self._link_name(link)

    @classmethod
    def _link_name(cls, link) -> str:
        """A link by its name, else its number, else its kind: "footpath" (DP273). A slip road by where its signs
        say it goes, "Slip road to Eastleigh and Southampton Airport", as it is numbered as its motorway (P5-T13e);
        one with no signs by its name, else "Slip road"."""
        if getattr(link, "slip", False):
            to = list(getattr(link, "to", ()) or ())
            if to:
                return say("network.slip_road_to", places=cls._names_listed(to))
            return link.name or say("network.slip_road")
        if link.name:
            return link.name
        if link.ref:
            return link.ref
        return templates().get("details", {}).get("street_types", {}).get(link.kind) or link.kind

    @staticmethod
    def _flowing(name: str, link, forwards: bool) -> str:
        """A river's name with which way you face along it, going along the link forwards (towards its end) or not:
        "River Test, downstream" (P5-T13l); any other line's name as it is."""
        if not link.flows:
            return name
        return say("network.downstream" if forwards else "network.upstream", name=name)

    def _link_name_with(self, link, forwards: bool, split: bool = False) -> str:
        """A link's name with what it is, going along it forwards or not (DP269, P5-T2g): "Market Street, one way,
        against the traffic"; "Bypass, dual carriageway", said once, as one road. split says the link is one arm of
        a road split by a traffic island, said by its name alone, as the arm is one way only for its few metres
        (P5-T13b)."""
        name = self._link_name(link)
        if link.flows:   # a river, said by which way the water goes (P5-T4a)
            return self._flowing(name, link, forwards)
        if getattr(link, "slip", False):   # a slip road is one way and never a carriageway (P5-T13e)
            return name
        if link.partner:
            return say("network.dual_carriageway", name=name)
        if link.one_way is not None and not split:
            key = "one_way_with" if (link.one_way == "forwards") == forwards else "one_way_against"
            return say(f"network.{key}", name=name)
        return name

    def _junction_said(self, junction, came, arrival: float, classes) -> str:
        """What is said at a junction (P5-T2g, user experience description 5.5): what it is, then each road leading
        away, from left to right, measured from arrival, the way you came left out. The road you came along
        "continues ahead" only when it carries on within 15 degrees of ahead; a dead end says the road ends here.
        With came None, as on entering, every road is said, from the way you face. The other carriageway of a dual
        carriageway is not said again. At a roundabout you came into, the exits are said in the order the traffic
        goes, each with its number: "Roundabout, 4 exits. First exit, West Avenue on the left. ..." (P5-T2m)."""
        what = self._junction_words(junction, classes, came)
        ends = network_mode.choices(junction, classes, came)
        if len(ends) <= 1 and junction.kind == "road left out":   # the end of the main roads (P5-T13d)
            return say("network.at_junction", junction=what)
        if len(ends) <= 1:
            ending = self._detail_ends(junction, "detail_ends")
            if ending is not None:   # the edge of the street detail, not a dead end (P5-T2n)
                return ending
            only = came if came is not None else (ends[0] if ends else None)
            if only is None:
                return say("network.at_junction", junction=what)
            return say("network.at_junction_roads", junction=what,
                       roads=say("network.ends_here", name=words.sentence_start(self._link_name(only.link))))
        setting, style = self.settings["network_directions"], self.settings["bearing"]
        if came is not None and came in ends and network_mode.is_roundabout(junction):
            i = ends.index(came)
            said = []
            for n, e in enumerate(ends[i + 1:] + ends[:i], start=1):
                key = "network.exit_away_absolute" if setting == "absolute" else "network.exit_away"
                said.append(say(key, exit=self._exit_words(n), name=self._link_name(e.link),
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
            return say("network.at_junction_roads", junction=what, roads=" ".join(said))
        behind = (arrival + 180.0) % 360.0
        came_name = network_mode._line_name(came.link) if came is not None else None
        # The road you came along is not said, nor another link of it that leaves behind you, as at a staggered
        # crossroads (P5-T13g); it stays in Details and among the links Right and Left go round, as "Back".
        away = sorted((e for e in ends if e is not came and not (
            came_name is not None and network_mode._line_name(e.link) == came_name
            and formats.turn_word(formats.relative_bearing(e.bearing, arrival)) == "back")),
            key=lambda e: (e.bearing - behind) % 360.0)
        said = []
        divide = network_mode.divides(junction, classes) is not None   # each channel with its way (P5-T13n)
        for e in away:
            name = words.sentence_start(self._link_name(e.link))
            turn = formats.turn_word(formats.relative_bearing(e.bearing, arrival))
            if divide:
                way = say("network.ways.downstream" if e.at_start else "network.ways.upstream")
                if came_name is not None and network_mode._line_name(e.link) == came_name and turn == "ahead":
                    said.append(say("network.continues_flowing", name=name, way=way))
                else:
                    key = "network.flowing_away_absolute" if setting == "absolute" else "network.flowing_away"
                    said.append(say(key, name=name, way=way,
                                    direction=words.network_side_text(e.bearing, setting, style, arrival)))
            elif came_name is not None and network_mode._line_name(e.link) == came_name and turn == "ahead":
                said.append(say("network.continues", name=name))
            elif setting == "absolute":
                said.append(say("network.leads_away_absolute", name=name,
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
            else:
                said.append(say("network.leads_away", name=name,
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
        if not said:
            return say("network.at_junction", junction=what)
        return say("network.at_junction_roads", junction=what, roads=" ".join(said))

    @staticmethod
    def _names_listed(names: list[str]) -> str:
        if len(names) == 1:
            return names[0]
        return say("network.list_and", rest=", ".join(names[:-1]), last=names[-1])

    def _junction_words(self, junction, classes, came=None) -> str:
        """What a junction is: "Junction of Spring Road and Catherines Close", or "Dead end". The roads leading away
        are _junction_said's (P5-T2g). A roundabout by its exits, "Roundabout, 4 exits", and a staggered crossroads
        as one, "Staggered crossroads of High Street, Mill Lane and Church Road" (P5-T2m, DP267, DP268)."""
        ends = network_mode.choices(junction, classes)
        if junction.kind == "road left out":   # P5-T13d
            road = getattr(junction, "name", None)
            return say("network.left_out", road=words.sentence_start(road)) if road else \
                say("network.left_out_unnamed")
        if junction.id.network_type == "coast":   # P5-T13r
            return self._coast_junction_words(junction, came)
        motorway = self._motorway_junction_words(junction, ends, came)
        if motorway is not None:
            return motorway
        if junction.kind == "mouth" and len(ends) == 1:   # P5-T4b
            water = self._water_name(junction)
            return say("network.mouth_of", name=self._the_river(self._link_name(ends[0].link)), water=water) \
                if water else say("network.mouth_of_only", name=self._the_river(self._link_name(ends[0].link)))
        if len(ends) <= 1:
            return say("network.dead_end")
        into = network_mode.divides(junction, classes)
        if into is not None:   # P5-T13n
            return say("network.divides", name=self._the_river(self._link_name(into.link)))
        if junction.kind == "confluence" and junction.main:
            main = next((e.link for e in ends if e.link.id.number == junction.main), None)
            if main is not None:
                rest = list(dict.fromkeys(self._link_name(e.link) for e in ends if e.link.id.number != junction.main
                                          and self._link_name(e.link) != self._link_name(main)))
                if rest:
                    return say("network.confluence", names=self._names_listed(
                        [self._link_name(main)] + rest))
        if network_mode.is_roundabout(junction):
            key = "network.roundabout" if junction.kind == "roundabout" else "network.mini_roundabout"
            return say(key, count=len(ends))
        names = list(dict.fromkeys(self._link_name(e.link) for e in ends))
        if network_mode.is_staggered(junction, classes):
            return say("network.staggered", names=self._names_listed(names))
        return say("network.junction", names=self._names_listed(names))

    def _motorway_junction_words(self, junction, ends, came=None) -> str | None:
        """A junction where a slip road leaves a main road (P5-T13e, DP293): by its number, its name first where it
        has one, and where the slip roads leaving it go: "Junction 5, exit to Eastleigh and Southampton Airport",
        "Stoneham, junction 5, exit to Eastleigh"; with no number or name, "Exit to Eastleigh". A numbered junction
        with no exit, where a slip road only joins, by its number alone. Arriving along came, an exit behind you,
        as when you travel a carriageway against the traffic, is not said. None for any other junction."""
        ref, name = getattr(junction, "ref", None), getattr(junction, "name", None)
        if ref and name:
            label = say("network.motorway_junction_named", name=name, ref=ref)
        elif ref:
            label = say("network.motorway_junction", ref=ref)
        else:
            label = name
        main = any(not getattr(e.link, "slip", False) for e in ends)
        exits = [e for e in ends if getattr(e.link, "slip", False) and e.link.one_way is not None
                 and network_mode._with_traffic(e) and (came is None or not network_mode.slip_behind(e, came))] \
            if main else []
        if not exits:
            return label
        places = list(dict.fromkeys(p for e in exits for p in (getattr(e.link, "to", ()) or ())))
        if label and places:
            return say("network.exit_to", junction=label, places=self._names_listed(places))
        if label:
            return say("network.exit_unsigned", junction=label)
        if places:
            return say("network.exit_only_to", places=self._names_listed(places))
        return None

    def _leads_to(self, go, line: str, classes, here=None) -> str:
        """Where the way you face leads: the other roads at the next junction ("Spring Road and Chessel Avenue"),
        or "a dead end". here is the junction you are at, if any: a loop back to it leads "to the other end of Loop
        Road". A link of LONG_LINK_M or more reaching another place says it: "Moorgreen Road, in West End"
        (P5-T2g)."""
        junction = go.junction
        by = getattr(go, "by", None)
        if by is not None and by.id.network_type == "coast":   # P5-T13r
            return self._coast_where(go)
        if junction is None:
            return say("network.to_dead_end")
        if junction.kind == "road left out":   # P5-T13d
            return say("network.to_left_out")
        ending = self._detail_ends(junction, "to_detail_end")
        if ending is not None:
            return ending
        if here is not None and (here.pack, here.network_type, here.number) == \
                (junction.id.pack, junction.id.network_type, junction.id.number):
            return say("network.to_other_end", name=line)
        where = self._leads_to_names(go, line, classes)
        if go.distance_m >= network_mode.LONG_LINK_M and where != say("network.to_dead_end"):
            there = self._smallest_place(junction.lat, junction.lon)
            now = self._smallest_place(self.world.lat, self.world.lon)
            if there is not None and (now is None or there.id != now.id) and there.name:
                return say("network.in_place", where=where, place=there.name)
        return where

    def _detail_ends(self, junction, key: str) -> str | None:
        """At the edge of the street detail (network_mode.detail_ends, P5-T2n, DP271), the words for it: key
        detail_ends on arrival, "End of the street detail. Only main roads beyond here.", or to_detail_end for
        where a line leads, "the end of the street detail"; None elsewhere, or for a network type with no words
        for it, which is said as a dead end."""
        words_for = say(f"network.{key}")
        t = junction.id.network_type
        if t not in words_for or not network_mode.detail_ends(self.store.network, junction):
            return None
        return words_for[t]

    def _smallest_place(self, lat: float, lon: float):
        """The smallest area said at a point, or None."""
        areas, _why = self._said_at(lat, lon)
        said = self._said(areas)
        return said[0] if said else None

    @staticmethod
    def _the_river(name: str) -> str:
        """"the River Thames", but "Foudry Brook" as it is (P5-T4b)."""
        return f"the {name}" if name.startswith("River ") else name

    def _water_name(self, junction) -> str | None:
        """The name of the sea or lake a mouth reaches: the pack stores its feature identifier, said by the
        feature's name (P5-T4c); None where no open pack holds it, or it has no name, so an identifier is never
        said."""
        feature = self.store.feature(junction.water) if junction.water else None
        return feature.name if feature is not None and feature.name else None

    def _river_joins(self, go, line: str) -> str | None:
        """Where a river flowing down reaches a confluence or its mouth (P5-T4b): "where Foudry Brook joins" for the
        main river, "where it joins the River Thames" for the one that joins it, "the mouth, North Sea" at the sea;
        None elsewhere."""
        junction = go.junction
        if not go.by.flows or not go.forwards:
            return None
        if junction.kind == "mouth":
            water = self._water_name(junction)
            return say("network.to_mouth", water=water) if water else say("network.to_mouth_only")
        if junction.kind != "confluence" or not junction.main:
            return None
        if go.by.id.number == junction.main:
            others = list(dict.fromkeys(
                self._link_name(e.link) for e in junction.ends
                if not e.at_start and e.link.flows and e.link.id.number != junction.main))
            if not others:
                return None
            return say("network.where_joins" if len(others) == 1 else "network.where_join",
                       names=self._names_listed(others))
        main = next((e.link for e in junction.ends if e.link.id.number == junction.main), None)
        if main is None:
            return None
        return say("network.where_it_joins", name=self._the_river(self._link_name(main)))

    def _leads_to_names(self, go, line: str, classes) -> str:
        junction = go.junction
        into = network_mode.divides(junction, classes)
        if into is not None:   # P5-T13n
            return say("network.to_divide", name=self._the_river(self._link_name(into.link)))
        river = self._river_joins(go, line)
        if river is not None:
            return river
        came = network_mode.end_of(junction, go.by, not go.forwards)
        ends = network_mode.choices(junction, classes, came)
        if came in ends:   # clockwise from the way you arrive by, so from left to right
            i = ends.index(came)
            ends = ends[i + 1:] + ends[:i]
        others = [e for e in ends if e is not came]
        if not others:
            return say("network.to_dead_end")
        names = list(dict.fromkeys(self._link_name(e.link) for e in others))
        names = [n for n in names if n != line] or names
        return self._names_listed(names)
