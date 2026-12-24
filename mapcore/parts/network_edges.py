"""Network mode on borders and on the coast (NAV-5; user experience description 5.5).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import network_mode
from mapcore.describe import say, words
from mapcore.world.network import Way

COAST_MOUTH_M = 150.0   # a mouth of the coast is named by the waterway this near it (P5-T13r)


class BorderAndCoast:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Borders (P5-T2l; DP275, DP279; user experience description 5.5) ------------------------------------------
    # You go round the area you chose, keeping it on the same side; each border is said by the area on the other
    # side, the area you go round once on entering. At a tripoint you hear what changes; a third border, said by
    # the two areas it separates, takes you off round the area on the same side of it.

    def _area_name(self, identifier) -> str:
        feature = self.store.feature(identifier) if identifier is not None else None
        return feature.name if feature is not None and feature.name else say("network.border_nothing")

    def _border_where(self, go, area, area_left: bool, classes) -> str:
        """Where a border leads, going round an area: "where Kent begins", the next tripoint where the area on
        the other side stays the same, where the mapped areas end, or the end of the border."""
        junction = go.junction
        if junction is None:
            return say("network.border_end")
        came = network_mode.end_of(junction, go.by, not go.forwards)
        on = network_mode.round_end(junction, came, area, area_left, classes)
        if on is None:
            return say("network.border_end")
        before = network_mode.other_side(area, area_left, go.by, go.forwards)
        after = network_mode.other_side(area, area_left, on.link, on.at_start)
        if after is None:
            return say("network.border_where_none")
        if after == before:
            return say("network.border_next_tripoint")
        return say("network.border_where_begins", name=self._area_name(after))

    def _facing_words(self, heading: float) -> str:
        """The way you face, "south-west", in the Directions setting's words; the clock face, which is measured
        from the way you face, as a compass point (P5-T13o)."""
        style = self.settings["bearing"]
        return words.bearing_text(heading, "points8" if style == "clock" else style)

    @staticmethod
    def _side_word(left: bool) -> str:
        return say("network.sides.left" if left else "network.sides.right")

    def _border_sides(self, area, area_left: bool, link, forwards: bool) -> str:
        """The two areas beside you going along a border link, the one on the other side first: "Hampshire on the
        right, West Sussex on the left." (P5-T13o)."""
        area, area_left = network_mode.kept(area, area_left, link, forwards)
        other = network_mode.other_side(area, area_left, link, forwards)
        return say("network.border_sides", other=words.sentence_start(self._area_name(other)),
                   other_side=self._side_word(not area_left), area=self._area_name(area),
                   area_side=self._side_word(area_left))

    def _border_entered(self, state, feature, link, forwards: bool, go, heading: float) -> str:
        """Entering on a border: the area chosen is the one you go round, on whichever side it is the way you face,
        said once: "Network mode, border of West Sussex. Facing south-west. Hampshire on the right, West Sussex on
        the left. 19 kilometres to where English Channel begins." (P5-T13o)."""
        state.area, state.area_left = network_mode.kept(feature.id, True, link, forwards)
        return say("network.entered_border", area=self._area_name(state.area), facing=self._facing_words(heading),
                   sides=self._border_sides(state.area, state.area_left, link, forwards),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._border_where(go, state.area, state.area_left, state.classes))

    def _border_part_way(self, link) -> str:
        """Part way along a border: "Border of West Sussex. Facing north. Surrey on the right, West Sussex on the
        left. 3 kilometres along, 37 kilometres to where Kent begins." """
        state, nets = self.world.network, self.store.network
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        units = self._units()
        return say("network.border_part_way", area=self._area_name(state.area),
                   facing=self._facing_words(link.bearing_at(state.along_m, state.towards_end)),
                   sides=self._border_sides(state.area, state.area_left, link, state.towards_end),
                   along=words.sentence_start(words.distance_text(behind.distance_m, units)),
                   distance=words.distance_text(go.distance_m, units),
                   where=self._border_where(go, state.area, state.area_left, state.classes))

    def _border_arrived(self, came, choice, area_before) -> str:
        """Arriving at a tripoint going round an area: what changes, "Now Kent on the right."; after a third
        border, the area you now go round first; where the border goes no further round it, that it ends."""
        state = self.world.network
        if choice is None:
            return say("network.border_ends_here")
        after = network_mode.other_side(state.area, state.area_left, choice.link, choice.at_start)
        name = self._area_name(after)
        side = self._side_word(not state.area_left)
        if area_before is not None and area_before != state.area:
            return say("network.border_now_round", area=self._area_name(state.area), other=name, side=side)
        if came is not None and after == network_mode.other_side(state.area, state.area_left, came.link,
                                                                   not came.at_start):
            return say("network.border_still", other=words.sentence_start(name), side=side)
        return say("network.border_now", other=name, side=side)

    def _border_choice(self, end) -> tuple[str, str, bool]:
        """A link at a tripoint, going round the area: its name, where it leads, and whether it is the way you
        came. The way on round the area is said by the area on the other side, on its side going along that link,
        "Kent on the right"; a third border by the two areas it separates, the one it takes you round first,
        "between Surrey and Kent"."""
        state = self.world.network
        area, area_left = network_mode.kept(state.area, state.area_left, end.link, end.at_start)
        other = self._area_name(network_mode.other_side(area, area_left, end.link, end.at_start))
        back = state.came is not None and state.came.same(Way(end.link.id, end.at_start))
        if area == state.area:
            name = say("network.border_other", other=other, side=self._side_word(not area_left))
        else:
            name = say("network.border_between", one=self._area_name(area), two=other)
        if back:
            return name, "", True
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return name, self._border_where(go, area, area_left, state.classes), False

    # The coast (P5-T13o, P5-T13r) ---------------------------------------------------------------------------------
    # Each coast link has its land on its left and its sea on its right, going forwards. The land and the sea are said
    # by the side they are on, from the way you face, as the areas of a border are; its junctions are tripoints, where
    # a border reaches the coast, said by the two areas, and mouths, said by the river there. Up goes on along the
    # coast, however sharply it turns.

    def _coast_sides(self, link, forwards: bool) -> str:
        """"Hampshire on the left, English Channel on the right." """
        land, sea = link.left, link.right
        return say("network.coast_sides", land=words.sentence_start(self._area_name(land)),
                   land_side=self._side_word(forwards), sea=self._area_name(sea), sea_side=self._side_word(not forwards))

    def _coast_on(self, junction, came):
        """The way on along the coast at a junction: the one other coast link; None at its end, or where more than
        one leaves, as where an island touches, which Right and Left choose between."""
        others = [e for e in network_mode.choices(junction, None) if e is not came]
        return others[0] if len(others) == 1 else None

    def _coast_mouth_river(self, junction) -> str | None:
        """The name of the river or stream that reaches the coast at a mouth, by the waterway there: the coast's
        mouth is where the waterway crosses the coast, which the waterways network goes on past."""
        nets = self.store.network
        if "waterways" not in nets.types_at(junction.lat, junction.lon):
            return None
        on = nets.nearest(junction.lat, junction.lon, "waterways", within_m=COAST_MOUTH_M)
        if on is None or not (on.link.name or on.link.ref):
            return None
        return self._the_river(self._link_name(on.link))

    def _coast_junction_words(self, junction, came=None) -> str:
        """A tripoint of the coast by its two areas, "Where Portsmouth and Hampshire meet on the coast", the land
        you came along first; a mouth by its river and sea, "Mouth of Eastney Lake, English Channel"."""
        ends = network_mode.choices(junction, None)   # the coast network holds only the coast
        if junction.kind == "mouth":
            # The sea beside the coast, not the mouth's own water, which on the coast is often the creek itself.
            seas = [self._area_name(e.link.right) for e in ends if e.link.right is not None]
            river, water = self._coast_mouth_river(junction), (seas[0] if seas else None)
            if river:
                return say("network.mouth_of", name=river, water=water) if water \
                    else say("network.mouth_of_only", name=river)
            return say("network.coast_river_mouth", water=water) if water else say("network.coast_river_mouth_only")
        lands = list(dict.fromkeys(e.link.left for e in sorted(ends, key=lambda e: e is not came)))
        if len(lands) >= 2:
            return say("network.coast_tripoint", one=self._area_name(lands[0]), two=self._area_name(lands[1]))
        if len(ends) <= 1:
            return say("network.coast_ends")
        return say("network.junction", names=say("network.coast"))

    def _coast_where(self, go) -> str:
        """Where the coast leads: "where West Sussex begins", "the mouth of Eastney Lake", "a river mouth", the end
        of the coast, or what the next junction is."""
        junction = go.junction
        if junction is None:
            return say("network.coast_end")
        if junction.kind == "mouth":
            river = self._coast_mouth_river(junction)
            return say("network.coast_to_mouth", name=river) if river else say("network.coast_to_river_mouth")
        came = network_mode.end_of(junction, go.by, not go.forwards)
        on = self._coast_on(junction, came)
        if on is not None and on.link.left != go.by.left:
            return say("network.border_where_begins", name=self._area_name(on.link.left))
        if len(network_mode.choices(junction, None)) <= 1:
            return say("network.coast_end")
        what = self._coast_junction_words(junction, came)
        return what[:1].lower() + what[1:]

    def _coast_entered(self, link, forwards: bool, go, heading: float) -> str:
        """Entering on the coast: "Network mode, coast. Facing east. Hampshire on the left, English Channel on the
        right. 6.8 kilometres to where West Sussex begins." """
        return say("network.entered_coast", facing=self._facing_words(heading), sides=self._coast_sides(link, forwards),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._coast_where(go))

    def _coast_part_way(self, link) -> str:
        state, nets = self.world.network, self.store.network
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        units = self._units()
        return say("network.coast_part_way",
                   facing=self._facing_words(link.bearing_at(state.along_m, state.towards_end)),
                   sides=self._coast_sides(link, state.towards_end),
                   along=words.sentence_start(words.distance_text(behind.distance_m, units)),
                   distance=words.distance_text(go.distance_m, units), where=self._coast_where(go))

    def _coast_arrived(self, junction, came, choice) -> str:
        """Arriving at a tripoint or mouth of the coast: what it is, then what changes: "Where Portsmouth and
        Hampshire meet on the coast. Now Hampshire on the left." """
        what = self._coast_junction_words(junction, came)
        if choice is None or came is None:
            return say("network.at_junction", junction=what)
        said = [say("network.at_junction", junction=what)]
        if choice.link.left != came.link.left:
            said.append(say("network.coast_now", land=self._area_name(choice.link.left),
                            side=self._side_word(choice.at_start)))
        elif choice.link.right != came.link.right:
            said.append(say("network.coast_now", land=self._area_name(choice.link.right),
                            side=self._side_word(not choice.at_start)))
        return " ".join(said)

    def _coast_here(self, junction) -> str:
        """Space at a tripoint or mouth of the coast: what it is, and the way on, Up's choice."""
        state = self.world.network
        came = network_mode.end_of_way(junction, state.came)
        what = self._coast_junction_words(junction, came)
        end = network_mode.end_of_way(junction, state.chosen)
        if end is None:
            return say("network.at_junction", junction=what)
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return say("network.coast_at", junction=what, facing=self._facing_words(end.bearing),
                   sides=self._coast_sides(end.link, end.at_start),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._coast_where(go))

    def _coast_link(self, link, forwards: bool) -> str:
        """A coast link among the choices, by the land beside it going along it: "coast, Portsmouth on the left"."""
        return say("network.coast_link", land=self._area_name(link.left), side=self._side_word(forwards))

    def _border_here(self, junction) -> str:
        """Space at a tripoint going round an area: "Border of West Sussex. Facing east. Kent on the right, West
        Sussex on the left. 30 kilometres to where Sussex begins.", by the way on round it, Up's choice."""
        state = self.world.network
        end = network_mode.end_of_way(junction, state.chosen)
        if end is None:
            return say("network.border_at_end", area=self._area_name(state.area))
        area, left = network_mode.kept(state.area, state.area_left, end.link, end.at_start)
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return say("network.border_at", area=self._area_name(area), facing=self._facing_words(end.bearing),
                   sides=self._border_sides(area, left, end.link, end.at_start),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._border_where(go, area, left, state.classes))
