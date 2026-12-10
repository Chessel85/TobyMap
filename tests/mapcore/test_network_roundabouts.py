"""Roundabouts, staggered crossroads and dual carriageways in network mode (P5-T2m; NAV-5, DP267, DP268; user
experience description 5.5; design docs/plan/p5-t1-design.md 5.1 to 5.3).

On the made-up network town's west test pack:

* the roundabout: a ring round which the traffic goes clockwise, made one junction, with North, East, South and West
  Avenue leaving it at its north, east, south and west points, each to a dead end;
* the staggered crossroads: North Lane and South Lane join Market Street 15 metres apart, merged into one junction;
* the dual carriageway: the Bypass splits into two one-way carriageways, crossed by Cross Road at one merged junction,
  and comes back together; each end of the Bypass is a dead end.

The approved wording is held in tests/mapcore/test_session.py.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from mapcore import network_mode
from mapcore.session import MapSession

from tests.mapcore.test_network_choices import _end, _junction
from tests.mapcore.test_network_mode import TOWN, _link, _on, spoken

ROUNDABOUT = ("Roundabout, 4 exits. First exit, West Avenue on the left. Second exit, North Avenue ahead. "
              "Third exit, East Avenue on the right.")


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _in_network(s):
    _on(s, _link(s, "Beech Road"), 0)
    s.run("network.toggle")


def _at_roundabout_from_south(s):
    _in_network(s)
    j = _junction(s, "North Avenue", "South Avenue")
    return j, s._network_arrive(j, _end(j, "South Avenue", 180), 0.0)


# Roundabouts (DP267) --------------------------------------------------------------------------------------------

def test_a_roundabout_is_one_junction_with_its_exits_numbered(town):
    j, said = _at_roundabout_from_south(town)
    assert j.kind == "roundabout"
    assert said == ROUNDABOUT


def test_right_and_left_go_round_the_exits_with_their_numbers(town):
    _at_roundabout_from_south(town)   # North Avenue, ahead, is Up's choice
    assert spoken(town.run("move.east")) == ["Third exit, right, East Avenue, 250 metres, to a dead end."]
    assert spoken(town.run("move.east")) == ["Back, South Avenue, the way you came."]
    assert spoken(town.run("move.east")) == ["First exit, left, West Avenue, 250 metres, to a dead end."]
    assert spoken(town.run("move.west")) == ["Back, South Avenue, the way you came."]


def test_absolute_directions_at_a_roundabout(town):
    town.settings.set("network_directions", "absolute")
    _at_roundabout_from_south(town)
    assert spoken(town.run("move.west")) == ["First exit, West Avenue, west, 250 metres, to a dead end."]


def test_travelling_into_a_roundabout_numbers_its_exits(town):
    """In along South Avenue from its dead end: the exits are counted from it."""
    south = _link(town, "South Avenue")
    from_start = town.store.network.junction(south.start).kind == "roundabout"
    _on(town, south, south.length_m if from_start else 0.0)   # its dead end, facing the roundabout
    town.run("network.toggle")
    said = spoken(town.run("move.north"))
    assert said[0].startswith(ROUNDABOUT)


def test_an_exit_takes_you_round_and_out_in_one_move(town):
    _at_roundabout_from_south(town)
    town.run("move.west")                             # the first exit, West Avenue
    said = spoken(town.run("move.north"))
    assert said[0].startswith("Dead end. West Avenue ends here.")
    assert town.world.network.at_junction


def test_entering_at_a_roundabout_numbers_no_exits(town):
    """With no way in, the exits cannot be counted from it: the roads are said from the way you face."""
    north = _link(town, "North Avenue")
    rb = town.store.network.junction(north.start)
    assert rb.kind == "roundabout"
    _on(town, north, 0.0)
    said = spoken(town.run("network.toggle"))[0]
    assert said.startswith("Network mode. Roundabout, 4 exits. ")
    assert "exit," not in said


def _fake_roundabout(clockwise: bool):
    """A roundabout whose traffic goes anticlockwise, as where it keeps right: its links north, west, south, east."""
    def end(name, bearing):
        link = SimpleNamespace(name=name, link_class="road", partner=0, id=SimpleNamespace(number=0, pack=0),
                               one_way=None)
        return SimpleNamespace(link=link, at_start=True, bearing=bearing)
    bearings = (0, 90, 180, 270) if clockwise else (0, 270, 180, 90)
    ends = tuple(end(f"Road {b}", b) for b in bearings)
    return SimpleNamespace(kind="roundabout", ends=ends)


def test_exits_are_numbered_the_way_the_traffic_goes_where_it_keeps_right(town):
    j = _fake_roundabout(clockwise=False)
    came = j.ends[2]                                  # in from the south
    numbers = {e.bearing: network_mode.exit_number(j, came, e, ("road",)) for e in j.ends}
    assert numbers == {90: 1, 0: 2, 270: 3, 180: None}   # the first exit is on the right


def test_right_still_goes_clockwise_where_the_traffic_goes_anticlockwise(town):
    j = _fake_roundabout(clockwise=False)
    nxt = network_mode.next_choice(j, j.ends[0], 0.0, True, ("road",))
    assert nxt.bearing == 90


# Staggered crossroads (DP268) ---------------------------------------------------------------------------------

def test_a_staggered_crossroads_is_said_as_one(town):
    _in_network(town)
    j = _junction(town, "North Lane", "South Lane")
    assert j.kind == "merged" and network_mode.is_staggered(j, ("road",))
    said = town._network_arrive(j, _end(j, "Market Street", 270), 90.0)
    assert said == ("Staggered crossroads of North Lane, Market Street and South Lane. North Lane on the left. "
                    "Market Street continues ahead. South Lane on the right.")


def test_a_road_crossing_a_dual_carriageway_is_not_a_staggered_crossroads(town):
    j = _junction(town, "Cross Road", "Bypass")
    assert j.kind == "merged" and not network_mode.is_staggered(j, ("road",))


# Dual carriageways (DP268, design 5.2) ------------------------------------------------------------------------

def test_the_other_carriageway_is_not_said_behind_you(town):
    """Arriving along the eastbound carriageway: the westbound one, leaving back the way you came, is not said."""
    _in_network(town)
    j = _junction(town, "Cross Road", "Bypass")
    said = town._network_arrive(j, _end(j, "Bypass", 270), 90.0)
    assert said == ("Junction of Cross Road and Bypass. Cross Road on the left. Bypass continues ahead. "
                    "Cross Road on the right.")


def test_left_and_right_offer_the_dual_carriageway_once_each_way(town):
    _in_network(town)
    j = _junction(town, "Cross Road", "Bypass")
    town._network_arrive(j, _end(j, "Bypass", 270), 90.0)
    heard = [spoken(town.run("move.east"))[0] for _ in range(4)]
    assert heard == ["Right, Cross Road, 200 metres, to a dead end.", "Back, Bypass, the way you came.",
                     "Left, Cross Road, 200 metres, to a dead end.",
                     "Ahead, Bypass, dual carriageway, 510 metres, to a dead end."]


def test_up_takes_the_carriageway_that_goes_with_the_traffic(town):
    _in_network(town)
    j = _junction(town, "Cross Road", "Bypass")
    town._network_arrive(j, _end(j, "Cross Road", 180), 0.0)
    for _ in range(4):
        spoken(town.run("move.east"))
        chosen = network_mode.end_of_way(j, town.world.network.chosen)
        if chosen.link.name == "Bypass":
            assert chosen.link.one_way == "forwards" and chosen.at_start


def test_where_the_road_splits_into_the_pair_is_passed_through(town):
    """From Cross Road west along the Bypass: through where its carriageways come together, to its dead end."""
    _in_network(town)
    j = _junction(town, "Cross Road", "Bypass")
    town._network_arrive(j, _end(j, "Cross Road", 180), 0.0)
    while network_mode.end_of_way(j, town.world.network.chosen).link.name != "Bypass" \
            or abs((network_mode.end_of_way(j, town.world.network.chosen).bearing - 270 + 180) % 360 - 180) > 30:
        town.run("move.east")
    said = spoken(town.run("move.north"))
    assert said[0].startswith("Dead end. Bypass ends here.")
