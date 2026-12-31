"""Rivers in network mode's words (P5-T4a, P5-T4b; NAV-5).

On the made-up network town: the Little River flows 900 metres to a confluence, where it joins the Wide River. The
town has no mouth, so one is made by changing the Wide River's last junction.
"""
from __future__ import annotations

from itertools import count
from types import SimpleNamespace

import pytest

from mapcore import network_mode
from mapcore.session import MapSession
from mapcore.world.network import Way

from tests.mapcore.test_network_mode import TOWN, _link, _links, _on, spoken


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _in_river(s, name="Little River", end=False):
    k = _link(s, name, "waterways")
    _on(s, k, k.length_m if end else 0)
    return spoken(s.run("network.toggle")), k


def _ends(s, k, at_start):
    """The choice words of the link k leaving the junction at its start or end."""
    j = s.store.network.junction(k.start if at_start else k.end)
    return j, [e for e in j.ends if e.link.id == k.id]


def test_a_river_link_says_downstream_going_with_the_water(town):
    _in_river(town)
    k = _link(town, "Little River", "waterways")
    j, ends = _ends(town, k, True)
    said = town._choice_words(ends[0])
    assert "Little River, downstream" in said


def test_the_tributary_leads_to_where_it_joins_the_main_river(town):
    _in_river(town)
    k = _link(town, "Little River", "waterways")
    _, ends = _ends(town, k, True)
    assert town._choice_words(ends[0]).endswith("to where it joins Wide River.")


def test_the_main_river_leads_to_where_the_other_joins(town):
    _in_river(town, "Wide River")
    k = next(x for x in _links(town, "waterways") if x.name == "Wide River" and x.start.number == 1)
    _, ends = _ends(town, k, True)
    assert town._choice_words(ends[0]).endswith("to where Little River joins.")


def test_going_back_up_a_river_says_upstream(town):
    _in_river(town, "Wide River")
    k = next(x for x in _links(town, "waterways") if x.name == "Wide River" and x.start.number == 2)
    j = town.store.network.junction(k.end)
    end = next(e for e in j.ends if e.link.id == k.id)
    assert "Wide River, upstream" in town._choice_words(end)


def test_a_confluence_is_said_by_its_rivers_main_first(town):
    _in_river(town)
    k = _link(town, "Little River", "waterways")
    j = town.store.network.junction(k.end)
    assert town._junction_words(j, town.world.network.classes) == "Confluence of Wide River and Little River"


def _make_mouth(town, k, water):
    nets = town.store.network
    j = nets.junction(k.end)
    j.kind, j.water = "mouth", water
    nets.junction = lambda jid, _j=j, _was=nets.junction: _j if jid == _j.id else _was(jid)
    return j


@pytest.mark.parametrize("water, leads, mouth", [
    ("area", "to the mouth, {name}.", "Mouth of Wide River, {name}"),
    (None, "to the mouth.", "Mouth of Wide River"),
    # a sea the packs open do not hold is never said by its identifier (P5-T4c)
    ("ne:marine:0", "to the mouth.", "Mouth of Wide River")])
def test_the_mouth_is_said_at_the_sea(town, water, leads, mouth):
    _in_river(town, "Wide River")
    k = next(x for x in _links(town, "waterways") if x.name == "Wide River" and x.start.number == 2)
    if water == "area":   # the pack stores the sea's identifier, said by its name (P5-T4c)
        area = next(a for a in town.store.at(town.world.lat, town.world.lon) if a.name)
        water, leads, mouth = area.id, leads.format(name=area.name), mouth.format(name=area.name)
    j = _make_mouth(town, k, water)
    start = town.store.network.junction(k.start)
    end = next(e for e in start.ends if e.link.id == k.id)
    assert town._choice_words(end).endswith(leads)
    assert town._junction_words(j, town.world.network.classes) == mouth


# Which way you face on a river (P5-T13l) -----------------------------------------------------------------------

def _part_way(s, along_m):
    k = _link(s, "Little River", "waterways")
    _on(s, k, along_m)
    return spoken(s.run("network.toggle"))[0]


def test_entering_part_way_says_downstream_facing_the_water_s_way(town):
    # 700 metres along the 900, the nearer junction is the confluence, downstream
    assert _part_way(town, 700).startswith("Network mode. Little River, downstream, ")


def test_entering_part_way_says_upstream_facing_the_source(town):
    assert _part_way(town, 200).startswith("Network mode. Little River, upstream, ")


def test_turning_round_part_way_says_the_new_way(town):
    _part_way(town, 700)
    assert spoken(town.run("move.east"))[0].startswith("Little River, upstream, ")


def test_the_way_back_at_a_confluence_says_upstream(town):
    _part_way(town, 700)
    town.run("move.north")   # down to the confluence
    state = town.world.network
    assert state.at_junction
    j = town.store.network.junction(state.junction)
    back = next(e for e in j.ends if state.came.same(Way(e.link.id, e.at_start)))
    assert town._choice_words(back) == "Back, Little River, upstream, the way you came, 900 metres, to a dead end."


# Side channels of the same name (P5-T13m) ------------------------------------------------------------------------
# A made-up river like the Itchen below Twyford: at a junction, two links of the River Itchen leave. A side channel
# that flows back towards you leaves nearer straight ahead; the river going on downstream leaves further to the
# right. Up follows the water the way you were going, never a side channel back upstream.

_numbers = count(1)


def _water(bearing, at_start, name="River Itchen", flows=True):
    """A link of a waterway as seen from the junction: at_start says it starts there, so leaving along it goes
    downstream when it flows."""
    link = SimpleNamespace(name=name, ref=None, link_class="river", kind="river", partner=0, flows=flows,
                           one_way=None, slip=False, id=SimpleNamespace(number=next(_numbers), pack=0,
                                                                        network_type="waterways"))
    return SimpleNamespace(link=link, at_start=at_start, bearing=bearing)


def _side_channels(came_at_start):
    came = _water(0, came_at_start)               # arrived along it from the north, heading south
    back_up = _water(175, False)                  # a side channel flowing in towards you, 5 degrees off ahead
    down = _water(215, True)                      # the river going on downstream, 35 degrees to the right
    j = SimpleNamespace(kind="junction", ends=(came, back_up, down), main=0, ref=None, name=None,
                        id=SimpleNamespace(network_type="waterways", pack=0, number=next(_numbers)))
    return j, came, back_up, down


def test_going_downstream_up_follows_the_water_not_a_side_channel_back_upstream():
    j, came, _back_up, down = _side_channels(came_at_start=False)   # came along it forwards: downstream
    assert network_mode.arrival_choice(j, came, 180.0, ("river",)) is down


def test_going_upstream_up_follows_the_river_on_upstream():
    came = _water(180, True)                      # arrived from the south going upstream, heading north
    on_up = _water(30, False)                     # the river on upstream, 30 degrees to the right
    joins_down = _water(355, True)                # a channel of the same name leaving downstream, nearer ahead
    j = SimpleNamespace(kind="junction", ends=(joins_down, on_up, came), main=0, ref=None, name=None,
                        id=SimpleNamespace(network_type="waterways", pack=0, number=next(_numbers)))
    assert network_mode.arrival_choice(j, came, 0.0, ("river",)) is on_up


def test_with_no_link_going_the_same_way_the_same_name_nearest_ahead_is_still_chosen():
    came = _water(0, False)
    a = _water(170, False)
    b = _water(220, False)
    j = SimpleNamespace(kind="junction", ends=(came, a, b), main=0, ref=None, name=None,
                        id=SimpleNamespace(network_type="waterways", pack=0, number=next(_numbers)))
    assert network_mode.arrival_choice(j, came, 180.0, ("river",)) is a


# Where a river divides (P5-T13n) ---------------------------------------------------------------------------------
# A made-up place like the one where the Upper Carrier leaves the River Test: the Test flows in from the north, and
# both the Test and the Upper Carrier flow away to the south.

def _divide():
    came = _water(0, False, name="River Test")        # flows in from the north, ending here
    on = _water(200, True, name="River Test")         # flows on, slightly to the right going south
    carrier = _water(90, True, name="Upper Carrier")   # a side channel flowing away, on the left
    j = SimpleNamespace(kind="junction", ends=(came, carrier, on), main=0, ref=None, name=None,
                        id=SimpleNamespace(network_type="waterways", pack=0, number=next(_numbers)))
    return j, came, on, carrier


def test_a_divide_is_one_river_flowing_in_and_two_flowing_away():
    j, came, _on, _carrier = _divide()
    assert network_mode.divides(j, ("river",)) is came


def test_a_confluence_is_not_a_divide():
    a, b = _water(0, False), _water(90, False, name="Stream")
    out = _water(180, True)
    j = SimpleNamespace(kind="confluence", ends=(a, b, out), main=0, ref=None, name=None,
                        id=SimpleNamespace(network_type="waterways", pack=0, number=next(_numbers)))
    assert network_mode.divides(j, ("river",)) is None


def test_a_divide_is_said_as_such_with_each_channel_s_way(town):
    j, came, _on, _carrier = _divide()
    assert town._junction_words(j, ("river",)) == "Where the River Test divides"
    assert town._junction_said(j, came, 180.0, ("river",)) == (
        "Where the River Test divides. Upper Carrier on the left, downstream. "
        "River Test slightly to the right, downstream.")


def test_going_down_through_a_divide_up_keeps_to_the_river(town):
    j, came, on, _carrier = _divide()
    assert network_mode.arrival_choice(j, came, 180.0, ("river",)) is on


def test_a_river_is_named_with_the_in_front_of_river(town):
    assert town._the_river("River Thames") == "the River Thames"
    assert town._the_river("Foudry Brook") == "Foudry Brook"
