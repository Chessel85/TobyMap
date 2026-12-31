"""The choices at a junction (P5-T2e; NAV-5, DP282; user experience description 5.5).

On the made-up network town's west test pack. A junction's links are in clockwise order; Right goes round them
clockwise and Left anticlockwise, the way you came among them as "Back"; Up's choice on arrival is the link with the
same name wherever it goes, else the link within 30 degrees of ahead, else none, and Up is then blocked. Part way
along a link, Left and Right turn you round.

The town's junctions used:

* Ash, Beech and Cedar Road: Beech Road leaves at 45 degrees, Cedar Road at 135, Ash Road at 270; each other end a
  dead end.
* Straight Road and Turn Street: Straight Road leaves north, Turn Street at 143 (a sharp turn) and south.
* Top Road and Bend Lane: Top Road east and west, Bend Lane south.
"""
from __future__ import annotations

import pytest

from mapcore import network_mode
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, _links, _on, spoken


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _off(a, b):
    return abs((a - b + 180) % 360 - 180)


def _junction(s, *names):
    """The junction where links of all these names meet."""
    nets = s.store.network
    for k in _links(s):
        for jid in (k.start, k.end):
            j = nets.junction(jid)
            if j is not None and set(names) <= {e.link.name for e in j.ends} and len(j.ends) >= 3:
                return j
    raise LookupError(names)


def _end(junction, name, bearing):
    return min((e for e in junction.ends if e.link.name == name), key=lambda e: _off(e.bearing, bearing))


def _at_ash_beech_cedar(s):
    """N at the junction, entering along Beech Road, so Beech Road is chosen and nothing is the way you came."""
    _on(s, _link(s, "Beech Road"), 0)
    s.run("network.toggle")
    assert s.world.network.at_junction


def _arrived_along_ash_road(s):
    """As if arrived from Ash Road's dead end, facing east: no road within 30 degrees of ahead."""
    _at_ash_beech_cedar(s)
    j = s.store.network.junction(s.world.network.junction)
    s._network_arrive(j, _end(j, "Ash Road", 270), 90.0)
    return j


# The choice on arrival (DP282) ---------------------------------------------------------------------------------

def test_the_same_name_is_chosen_even_round_a_sharp_turn(town):
    j = _junction(town, "Straight Road", "Turn Street")
    came = _end(j, "Turn Street", 180)        # along Turn Street from the south, heading north
    choice = network_mode.arrival_choice(j, came, 0.0, ("road",))
    assert choice.link.name == "Turn Street" and _off(choice.bearing, 143) < 1   # not Straight Road straight ahead


def test_with_no_same_name_the_link_within_30_degrees_of_ahead(town):
    j = _junction(town, "Straight Road", "Turn Street")
    came = _end(j, "Straight Road", 0)         # along Straight Road from the north, heading south
    choice = network_mode.arrival_choice(j, came, 180.0, ("road",))
    assert choice.link.name == "Turn Street" and _off(choice.bearing, 180) < 1   # 0 degrees off, not 37


def test_a_road_keeps_its_name_across_a_t_junction(town):
    j = _junction(town, "Top Road", "Bend Lane")
    came = _end(j, "Top Road", 270)            # along Top Road from the west, heading east
    choice = network_mode.arrival_choice(j, came, 90.0, ("road",))
    assert choice.link.name == "Top Road" and _off(choice.bearing, 90) < 1


def test_no_choice_when_nothing_is_within_30_degrees(town):
    j = _junction(town, "Top Road", "Bend Lane")
    came = _end(j, "Bend Lane", 180)           # up Bend Lane to the T-junction, heading north
    assert network_mode.arrival_choice(j, came, 0.0, ("road",)) is None
    j = _junction(town, "Ash Road", "Beech Road", "Cedar Road")
    assert network_mode.arrival_choice(j, _end(j, "Ash Road", 270), 90.0, ("road",)) is None   # 45 off each way


def test_a_dead_end_offers_no_choice(town):
    nets = town.store.network
    beech = _link(town, "Beech Road")
    dead = nets.junction(beech.end)
    came = network_mode.end_of(dead, beech, False)
    assert network_mode.arrival_choice(dead, came, beech.arrive, ("road",)) is None


def test_arriving_sets_the_choice_and_faces_the_last_stretch(town):
    j = _arrived_along_ash_road(town)
    state = town.world.network
    assert state.junction == j.id and state.chosen is None and state.arrival == pytest.approx(90)
    assert state.came.link.number == _end(j, "Ash Road", 270).link.id.number and not state.came.at_start
    assert town.world.heading == pytest.approx(90)


# Up with no choice ----------------------------------------------------------------------------------------------

def test_up_with_no_choice_plays_the_blocked_sound(town):
    _arrived_along_ash_road(town)
    r = town.run("move.north")
    assert r.earcons == ["blocked"] and not spoken(r)


def test_up_with_a_choice_is_not_blocked(town):
    """Up with a choice travels along it (P5-T2h)."""
    _at_ash_beech_cedar(town)
    assert "blocked" not in town.run("move.north").earcons


# Left and Right going round -------------------------------------------------------------------------------------

def test_right_goes_round_clockwise_and_faces_each_link(town):
    _at_ash_beech_cedar(town)            # Beech Road chosen, at 45 degrees
    r = town.run("move.east")
    assert spoken(r) == ["Right, Cedar Road, 280 metres, to a dead end."]
    assert town.world.heading == pytest.approx(135, abs=1)
    assert town.world.network.chosen.link.number == _link(town, "Cedar Road").id.number
    assert spoken(town.run("move.east")) == ["Sharply left, Ash Road, 250 metres, to a dead end."]
    assert town.world.heading == pytest.approx(270, abs=1)
    assert spoken(town.run("move.east")) == ["Ahead, Beech Road, 280 metres, to a dead end."]   # round again
    assert town.world.heading == pytest.approx(45, abs=1)


def test_left_goes_round_anticlockwise(town):
    _at_ash_beech_cedar(town)
    assert spoken(town.run("move.west")) == ["Sharply left, Ash Road, 250 metres, to a dead end."]
    assert spoken(town.run("move.west")) == ["Right, Cedar Road, 280 metres, to a dead end."]


def test_with_nothing_chosen_right_and_left_start_from_the_way_you_face(town):
    j = _arrived_along_ash_road(town)    # facing east, nothing chosen
    assert spoken(town.run("move.east"))[0].startswith("Slightly right, Cedar Road")    # 135, the first clockwise from 90
    town._network_arrive(j, _end(j, "Ash Road", 270), 90.0)
    assert spoken(town.run("move.west"))[0].startswith("Slightly left, Beech Road")    # 45, the first anticlockwise


def test_the_way_you_came_is_in_the_round_as_back(town):
    _arrived_along_ash_road(town)
    town.run("move.east")                # Cedar Road
    r = town.run("move.east")
    assert spoken(r) == ["Back, Ash Road, the way you came, 250 metres, to a dead end."]
    assert town.world.heading == pytest.approx(270, abs=1)
    assert town.world.network.chosen.same(town.world.network.came)


def test_choosing_keeps_the_arrival_heading(town):
    """Relative directions are measured from the way you faced on arrival while you turn (DP276)."""
    _arrived_along_ash_road(town)
    town.run("move.east")
    town.run("move.east")
    assert town.world.network.arrival == pytest.approx(90)


def test_choosing_never_moves_you(town):
    _at_ash_beech_cedar(town)
    lat, lon = town.world.lat, town.world.lon
    town.run("move.east")
    town.run("move.west")
    assert (town.world.lat, town.world.lon) == (lat, lon)


def test_a_held_arrow_does_not_go_round(town):
    _at_ash_beech_cedar(town)
    chosen = town.world.network.chosen
    r = town.run("move.east", held=True)
    assert not spoken(r) and not r.earcons and town.world.network.chosen is chosen


# Part way along a link -------------------------------------------------------------------------------------------

def test_part_way_along_left_and_right_turn_you_round(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, 80)
    town.run("network.toggle")           # facing back towards the junction
    assert not town.world.network.towards_end
    r = town.run("move.east")
    assert spoken(r) == ["Beech Road, 80 metres along, 200 metres to a dead end."]
    state = town.world.network
    assert state.towards_end and state.along_m == pytest.approx(80, abs=0.5)
    assert _off(town.world.heading, beech.bearing_at(80, True)) < 1e-6 and state.arrival == pytest.approx(
        town.world.heading)
    r = town.run("move.west")
    assert spoken(r) == ["Beech Road, 200 metres along, 80 metres to Cedar Road and Ash Road."]
    assert not town.world.network.towards_end


def test_up_part_way_along_is_not_blocked(town):
    """Part way along there is always a way on: Up travels (P5-T2h)."""
    _on(town, _link(town, "Beech Road"), 80)
    town.run("network.toggle")
    assert "blocked" not in town.run("move.north").earcons


# The coast's tripoints and mouths stop travel (P5-T1m, found on the England pack) --------------------------------

def _coast_junction(kind: str):
    """A junction of the coast with only its two coast links, as every tripoint and mouth of the coast network is:
    the border or river that meets it is in another network."""
    from types import SimpleNamespace as NS
    link = NS(link_class=None, partner=0, id=NS(number=1, pack=0), one_way=None)
    ends = (NS(link=link, at_start=True, bearing=90.0), NS(link=link, at_start=False, bearing=270.0))
    return NS(kind=kind, ends=ends, id=NS(network_type="coast"))


@pytest.mark.parametrize("kind", ["tripoint", "mouth"])
def test_travel_stops_at_a_tripoint_or_mouth_of_the_coast_with_only_two_links(kind):
    """England's coast was travelled 1,980 kilometres from Portsmouth to Norfolk without a stop: each place where a
    county's border or a river reaches the coast joins only two coast links, so was passed as a name change point."""
    assert network_mode.is_choice(_coast_junction(kind), None)


def test_a_name_change_point_of_the_coast_is_still_passed():
    assert not network_mode.is_choice(_coast_junction("name change point"), None)
