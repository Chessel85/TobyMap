"""Rivers in network mode's words (P5-T4a, P5-T4b; NAV-5).

On the made-up network town: the Little River flows 900 metres to a confluence, where it joins the Wide River. The
town has no mouth, so one is made by changing the Wide River's last junction.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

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


def test_going_back_up_a_river_says_upstream(town):
    _in_river(town, "Wide River")
    k = next(x for x in _links(town, "waterways") if x.name == "Wide River" and x.start.number == 2)
    j = town.store.network.junction(k.end)
    end = next(e for e in j.ends if e.link.id == k.id)
    assert "Wide River, upstream" in town._choice_words(end)


