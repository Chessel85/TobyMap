"""Motorways and slip roads in network mode (P5-T13d, P5-T13e; NAV-5, DP293, DP295; user experience description
5.5, Awkward places on roads).

On made-up junctions like the M27's junction 5 and the M4's at Magor, the core's words and travel:

* a slip road is said by where its signs say it goes, not as the motorway it is numbered as;
* a junction where a slip road leaves is said by its number, its name first, and where the slip road goes;
* travel along the motorway passes through a junction where a slip road only joins;
* in the world pack, a slip road's end where the road it leads to is not held is "End of the main roads".

The approved wording is held in tests/mapcore/test_session.py.
"""
from __future__ import annotations

from itertools import count
from types import SimpleNamespace

import pytest

from mapcore import network_mode
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN

_n = count(1)


def _end(bearing, at_start, *, ref="M27", name=None, one_way="forwards", slip=False, to=(), partner=0):
    link = SimpleNamespace(name=name, ref=ref, link_class="road", kind="motorway", partner=partner, flows=False,
                           id=SimpleNamespace(number=next(_n), pack=0, network_type="roads"), one_way=one_way,
                           slip=slip, to=tuple(to))
    return SimpleNamespace(link=link, at_start=at_start, bearing=bearing, far=link.id.number)


def _junction(*ends, kind="junction", ref=None, name=None):
    return SimpleNamespace(kind=kind, ends=tuple(ends), ref=ref, name=name, main=0,
                           id=SimpleNamespace(network_type="roads", pack=0, number=next(_n)))


def _exit_five(ref="5", name=None, to=("Eastleigh", "Southampton Airport")):
    """The M27 eastbound: arriving from the west, the M27 going on east, the off-slip leaving to the south-east."""
    came = _end(270, False)
    on = _end(90, True)
    off = _end(110, True, ref="M27", slip=True, to=to)
    return _junction(on, off, came, ref=ref, name=name), came, on, off


def _merge():
    """The M27 eastbound, where an on-slip joins from the south-west."""
    came = _end(270, False)
    on = _end(90, True)
    joins = _end(250, False, slip=True, to=("Portsmouth",))
    return _junction(on, joins, came), came, on, joins


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def test_a_slip_road_is_said_by_where_it_goes(town):
    _j, _came, _on, off = _exit_five()
    assert town._link_name(off.link) == "Slip road to Eastleigh and Southampton Airport"
    assert town._link_name_with(off.link, True) == "Slip road to Eastleigh and Southampton Airport"
    assert town._link_name(_end(0, True, slip=True).link) == "Slip road"


def test_a_motorway_junction_is_said_by_its_number_and_where_its_exit_goes(town):
    j, came, _on, _off = _exit_five()
    assert town._junction_said(j, came, 90.0, ("road",)) == (
        "Junction 5, exit to Eastleigh and Southampton Airport. M27 continues ahead. "
        "Slip road to Eastleigh and Southampton Airport slightly to the right.")


def test_its_name_comes_first(town):
    j, _came, _on, _off = _exit_five(name="Stoneham")
    assert town._junction_words(j, ("road",)) == "Stoneham, junction 5, exit to Eastleigh and Southampton Airport"


def test_after_the_distance_moved_its_name_keeps_its_capital(town):
    """P5-T13as (Phase 5 desktop checklist 5.6): Up said "1.3 kilometres to stoneham, junction 5", and "hedge End",
    "park Gate". A name keeps its capital; the application's own words still start small."""
    j, _came, _on, _off = _exit_five(name="Stoneham")
    said = town._junction_words(j, ("road",))
    assert town._moved_said(1300.0, said, name=j.name).startswith("Moved 1.3 kilometres to Stoneham, junction 5, exit to ")
    j, _came, _on, _off = _exit_five(ref=None, name="Hedge End", to=())
    said = town._junction_words(j, ("road",))
    assert town._moved_said(1300.0, said, name=j.name) == "Moved 1.3 kilometres to Hedge End, exit"
    j, _came, _on, _off = _exit_five()
    assert town._moved_said(1300.0, town._junction_words(j, ("road",)), name=j.name).startswith(
        "Moved 1.3 kilometres to junction 5, exit to ")


def test_with_no_number_the_exit_alone(town):
    j, _came, _on, _off = _exit_five(ref=None)
    assert town._junction_words(j, ("road",)) == "Exit to Eastleigh and Southampton Airport"
    j, _came, _on, _off = _exit_five(to=())
    assert town._junction_words(j, ("road",)) == "Junction 5, exit"


def test_up_on_arrival_follows_the_motorway_not_the_slip_road_numbered_as_it(town):
    j, came, on, _off = _exit_five()
    assert network_mode.arrival_choice(j, came, 90.0, ("road",)) is on


def test_travel_passes_through_where_a_slip_road_only_joins():
    """Along the motorway, a junction where an on-slip joins has nothing to choose going that way (DP293)."""
    j, came, on, _joins = _merge()
    assert network_mode.way_on(j, came, ("road",)) is on


def test_travel_stops_at_a_junction_with_an_exit():
    j, came, _on, _off = _exit_five()
    assert network_mode.way_on(j, came, ("road",)) is None


def test_travel_along_a_slip_road_stops_where_it_joins_the_motorway():
    """Coming down an on-slip, the motorway goes both ways: Up chooses, as at any junction."""
    j, _came, _on, joins = _merge()
    assert network_mode.way_on(j, joins, ("road",)) is None


def test_a_slip_road_is_never_an_arm_of_its_motorway():
    """Numbered M27 as the motorway is, one way, one in and one out: still not a road split by a traffic island."""
    j, came, on, off = _exit_five()
    assert network_mode.choices(j, ("road",), came) == [on, off, came]


def test_the_end_of_the_main_roads_in_the_world_pack(town):
    """At Magor the off-slip and on-slip meet the services' road, which the world pack does not hold (P5-T13d)."""
    came = _end(200, False, slip=True)
    j = _junction(came, kind="road left out", name="B4245")
    assert town._junction_said(j, came, 20.0, ("road",)) == "End of the main roads. B4245 is not in your packs."
    j = _junction(came, kind="road left out")
    assert town._junction_said(j, came, 20.0, ("road",)) == \
        "End of the main roads. The road here is not in your packs."
    assert network_mode.way_on(_junction(came, _end(20, True, slip=True), kind="road left out"), came,
                               ("road",)) is None
    go = SimpleNamespace(junction=j, distance_m=200.0)
    assert town._leads_to(go, "Slip road", ("road",)) == "the end of the main roads"


def test_against_the_traffic_the_exit_behind_is_not_said_and_travel_goes_on(town):
    """Entered on the westbound carriageway and travelling east along it: its exit leads back behind you, so the
    junction is said by its number and travel goes on through it (the M27 at Junction 5, Southampton trial)."""
    # As the trial pack has it: the westbound carriageway arrives from the south-east at 147 degrees and leaves
    # north-west at 324, its off-slip at 313. Travelling south-east, you came along the carriageway leaving at 324.
    came = _end(324, True)
    off = _end(313, True, slip=True, to=("Eastleigh",))
    on_ahead = _end(147, False)
    j = _junction(on_ahead, off, came, ref="5")
    assert town._junction_words(j, ("road",), came) == "Junction 5"
    assert network_mode.way_on(j, came, ("road",)) is on_ahead
