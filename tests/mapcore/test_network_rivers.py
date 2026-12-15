"""Rivers in network mode's words (P5-T4a, P5-T4b; NAV-5).

On the made-up network town: the Little River flows 900 metres to a confluence, where it joins the Wide River. The
town has no mouth, so one is made by changing the Wide River's last junction.
"""
from __future__ import annotations

import pytest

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
    assert town._choice_words(back) == "Back, Little River, upstream, the way you came."


def test_a_river_is_named_with_the_in_front_of_river(town):
    assert town._the_river("River Thames") == "the River Thames"
    assert town._the_river("Foudry Brook") == "Foudry Brook"
