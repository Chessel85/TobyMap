"""The words of network mode (P5-T2g; NAV-5, DP269, DP273; user experience description 5.5).

On the made-up network town's west test pack: what a junction says on arrival and on entering, each link's words
(one way, dual carriageway, a loop, a long link, an unnamed path), and part way along a link. The approved wording is
held in tests/mapcore/test_session.py; these tests check the session puts it together right.
"""
from __future__ import annotations

import pytest

from mapcore import network_mode
from mapcore.session import MapSession

from tests.mapcore.test_network_choices import _end, _junction
from tests.mapcore.test_network_mode import TOWN, _link, _links, _on, spoken


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _enter_at(s, name, end=True):
    """N at a junction at one end of a named road, facing along it."""
    k = _link(s, name)
    _on(s, k, k.length_m if end else 0)
    return spoken(s.run("network.toggle"))


def _in_network(s):
    """Network mode on, anywhere, so a junction can be arrived at by hand."""
    _enter_at(s, "Beech Road", end=False)


# Arriving at a junction ---------------------------------------------------------------------------------------

def test_the_road_you_came_along_continues_ahead(town):
    _in_network(town)
    j = _junction(town, "Top Road", "Bend Lane")
    said = town._network_arrive(j, _end(j, "Top Road", 270), 90.0)
    assert said == "Junction of Top Road and Bend Lane. Top Road continues ahead. Bend Lane on the right."


def test_a_road_that_turns_is_said_like_any_other(town):
    """Turn Street keeps its name round a sharp turn, so it does not continue ahead: Straight Road is ahead."""
    _in_network(town)
    j = _junction(town, "Straight Road", "Turn Street")
    said = town._network_arrive(j, _end(j, "Turn Street", 180), 0.0)
    assert said == "Junction of Straight Road and Turn Street. Straight Road ahead. Turn Street sharply to the right."


def test_the_roads_are_said_from_left_to_right(town):
    _in_network(town)
    j = _junction(town, "Top Road", "Bend Lane")
    said = town._network_arrive(j, _end(j, "Bend Lane", 180), 0.0)
    assert said == "Junction of Top Road and Bend Lane. Top Road on the left. Top Road on the right."


def test_arriving_at_a_dead_end(town):
    _in_network(town)
    beech = _link(town, "Beech Road")
    dead = town.store.network.junction(beech.end)
    said = town._network_arrive(dead, network_mode.end_of(dead, beech, False), beech.arrive)
    assert said == "Dead end. Beech Road ends here."


def test_absolute_directions_on_arrival(town):
    town.settings.set("network_directions", "absolute")
    _in_network(town)
    j = _junction(town, "Top Road", "Bend Lane")
    said = town._network_arrive(j, _end(j, "Top Road", 270), 90.0)
    assert said == "Junction of Top Road and Bend Lane. Top Road continues ahead. Bend Lane, south."


# Entering at a junction -----------------------------------------------------------------------------------------

def test_entering_at_a_junction_says_every_road_from_the_way_you_face(town):
    said = _enter_at(town, "Beech Road", end=False)
    assert said == ["Network mode. Junction of Beech Road, Cedar Road and Ash Road. Ash Road sharply to the left. "
                    "Beech Road ahead. Cedar Road on the right."]


def test_entering_at_a_dead_end(town):
    assert _enter_at(town, "Top Road", end=False) == ["Network mode. Dead end. Top Road ends here."]


# Each link -------------------------------------------------------------------------------------------------------

def test_a_loop_leads_to_its_other_end(town):
    _enter_at(town, "Stem Road")
    assert spoken(town.run("move.east")) == ["Right, Loop Road, 620 metres, to the other end of Loop Road."]


def test_a_one_way_street_says_which_way_the_traffic_goes(town):
    """Narrow Street is one way, drawn the way the traffic goes, from Church Road at y 250 round to Church Road at
    y 450; at the junction at y 250 it leaves with the traffic, at y 450 against it."""
    narrow = _link(town, "Narrow Street")
    assert narrow.one_way == "forwards"
    assert town._link_name_with(narrow, True) == "Narrow Street, one way, with the traffic"
    assert town._link_name_with(narrow, False) == "Narrow Street, one way, against the traffic"
    _on(town, narrow, narrow.length_m)
    town.set_current_feature(_link(town, "Church Road").feature)
    town.run("network.toggle")
    said = [spoken(town.run("move.east"))[0] for _ in range(3)]
    assert said[0] == "Right, Narrow Street, one way, against the traffic, 400 metres, to Church Road."


def test_a_dual_carriageway_is_one_road(town):
    """Cross Road crosses the Bypass's two carriageways at one merged junction: the Bypass is said once each way,
    as a dual carriageway. Where the two carriageways come back together is passed through (P5-T2m), so it leads
    on to the Bypass's dead end."""
    said = _enter_at(town, "Cross Road")
    assert said == ["Network mode. Junction of Cross Road and Bypass. Cross Road behind. Bypass on the left. "
                    "Cross Road ahead. Bypass on the right."]
    assert spoken(town.run("move.east")) == ["Right, Bypass, dual carriageway, 510 metres, to a dead end."]


def test_an_unnamed_path_is_said_by_its_kind(town):
    """The footpath off Long Road, entered at its Long Road end, where every link shows (DP273, DP275)."""
    path = next(k for k in _links(town) if k.name is None and k.kind == "footway")
    _on(town, path, 0)
    said = spoken(town.run("network.toggle"))[0]
    assert said.startswith("Network mode. Junction of ") and "footpath" in said and "Footpath ahead." in said


def test_a_long_link_says_the_place_it_reaches(town, monkeypatch):
    """A link of LONG_LINK_M or more to another place: "to Cedar Road and Ash Road, in West End"."""
    _enter_at(town, "Beech Road")
    town.run("move.east")
    monkeypatch.setattr(network_mode, "LONG_LINK_M", 100.0)
    places = {}

    def smallest(lat, lon):
        return places.get(round(lat, 4))
    monkeypatch.setattr(town, "_smallest_place", smallest)
    assert spoken(town.run("move.west")) == ["Ahead, Beech Road, 280 metres, to Cedar Road and Ash Road."]
    j = town.store.network.junction(_link(town, "Beech Road").start)

    class Place:
        id, name = "west-end", "West End"
    places[round(j.lat, 4)] = Place
    town.run("move.east")
    assert spoken(town.run("move.west")) == ["Ahead, Beech Road, 280 metres, to Cedar Road and Ash Road, in West End."]


def test_a_short_link_does_not_say_the_place(town, monkeypatch):
    """Under LONG_LINK_M, the place is not said even where it differs."""
    _enter_at(town, "Beech Road")
    calls = []

    def smallest(lat, lon):
        calls.append((lat, lon))
        return type("Place", (), {"id": len(calls), "name": f"Place {len(calls)}"})
    monkeypatch.setattr(town, "_smallest_place", smallest)
    assert spoken(town.run("move.east")) == ["Ahead, Beech Road, 280 metres, to Cedar Road and Ash Road."]
    assert not calls


# Part way along -------------------------------------------------------------------------------------------------

def test_part_way_along_says_both_distances(town):
    _on(town, _link(town, "Beech Road"), 80)
    town.run("network.toggle")
    assert spoken(town.run("move.east")) == ["Beech Road, 80 metres along, 200 metres to a dead end."]
    assert spoken(town.run("move.east")) == ["Beech Road, 200 metres along, 80 metres to Cedar Road and Ash Road."]
