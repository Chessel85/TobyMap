"""The edge of the street detail (P5-T2n; NAV-5, DP271; user experience description 5.5; design
docs/plan/p5-t1-design.md section 7).

Where a regional pack ends, only the world pack's main roads go on. Arriving at the edge on a road the world pack does
not hold, you hear "End of the street detail. Only main roads beyond here."; a road it holds carries on into it, and
coming back, travel joins the regional pack's road again where its coverage begins, not at the world pack's next
junction.

On the made-up network town: the west pack (test-network), whose Long Road runs east off its coverage to an edge
point at its T-junction with Far Lane, about 580 metres beyond; and a world pack of the town's main roads alone
(test-network-main), built two ways: with Long Road and Far Lane, and with only the primary roads, the Bypass.
"""
from __future__ import annotations

import pytest

from mapcore import network_mode
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, _on, after_moving, spoken

EDGE = "End of the street detail. Only main roads beyond here."


def _session(*packs):
    s = MapSession(packs=list(packs), saved_state=dict(TOWN))
    s.start()
    return s


@pytest.fixture
def primary(test_network_pack, test_network_primary_pack):
    s = _session(test_network_pack, test_network_primary_pack)
    yield s
    s.store.close()


@pytest.fixture
def main(test_network_pack, test_network_main_pack):
    s = _session(test_network_pack, test_network_main_pack)
    yield s
    s.store.close()


def _off(a, b):
    return abs((a - b + 180) % 360 - 180)


def _long_road_east(s):
    """The west pack's link of Long Road that runs off its coverage, to the edge point."""
    from tests.mapcore.test_network_mode import _links

    nets = s.store.network
    return next(k for k in _links(s) if k.name == "Long Road" and nets.junction(k.end).kind == "edge point")


def _along_long_road(s):
    _on(s, _link(s, "Long Road"), 0)
    s.run("network.toggle")
    return s.run("move.north")


# Only main roads beyond --------------------------------------------------------------------------------------

def test_arriving_at_the_edge_of_the_street_detail(primary):
    r = _along_long_road(primary)
    state = primary.world.network
    junction = primary.store.network.junction(state.junction)
    assert state.at_junction and junction.kind == "edge point" and junction.id.pack == 0
    assert after_moving(r)[0].startswith(EDGE)
    assert "ends here" not in spoken(r)[0]
    assert _off(primary.world.heading, 90) < 2


def test_up_at_the_edge_is_blocked_and_down_goes_back(primary):
    _along_long_road(primary)
    r = primary.run("move.north")
    assert r.earcons == ["blocked"]
    r = primary.run("move.south")
    assert after_moving(r)[0].startswith("Dead end. Long Road ends here.")


def test_where_a_road_leads_says_the_edge(primary):
    link = _long_road_east(primary)
    _on(primary, link, link.length_m - 700)   # facing the nearer end, the edge point
    r = primary.run("network.toggle")
    assert spoken(r)[0].startswith("Network mode. Long Road, ")
    assert spoken(r)[0].endswith(" ahead to the end of the street detail.")


def test_with_no_pack_beyond_the_edge_is_a_dead_end(test_network_pack):
    """Where no other pack has a network beyond, the edge point is a dead end, as design 7 says."""
    s = _session(test_network_pack)
    try:
        r = _along_long_road(s)
        assert after_moving(r)[0].startswith("Dead end. Long Road ends here.")
    finally:
        s.store.close()


def test_detail_ends_only_at_an_edge_point(primary):
    nets = primary.store.network
    assert network_mode.detail_ends(nets, nets.junction(_long_road_east(primary).end))
    start = nets.junction(_link(primary, "Long Road").start)   # its dead end, inside the coverage
    assert start.kind != "edge point" and not network_mode.detail_ends(nets, start)
    assert not network_mode.detail_ends(nets, None)


# A main road carries on ----------------------------------------------------------------------------------------

def test_a_main_road_carries_on_into_the_world_pack(main):
    r = _along_long_road(main)
    state = main.world.network
    junction = main.store.network.junction(state.junction)
    assert state.at_junction and junction.id.pack == 1 and junction.kind != "edge point"
    assert {e.link.name for e in junction.ends} == {"Long Road", "Far Lane"}
    assert after_moving(r)[0].startswith("Junction of Far Lane and Long Road.")
    assert EDGE not in spoken(r)[0]


def test_coming_back_joins_the_regional_pack_where_its_coverage_begins(main):
    """From the world pack's T-junction, going back west along Long Road, travel is on the west pack's Long Road
    from where the west pack's coverage begins, about 580 metres on, not from the world pack's next junction."""
    _along_long_road(main)
    nets = main.store.network
    state = main.world.network
    junction = nets.junction(state.junction)
    back = next(e for e in junction.ends if e.link.name == "Long Road")
    assert back.link.id.pack == 1
    cov = main.store.coverage(0)
    for limit, pack in ((400.0, 1), (1000.0, 0)):
        t = network_mode.travel(nets, back.link, 0.0 if back.at_start else back.link.length_m, back.at_start,
                                state.classes, limit_m=limit)
        assert t.link.id.pack == pack and t.distance_m == pytest.approx(limit)
        assert cov.covers(*t.link.point_at(t.along_m)) == (pack == 0)
    into = nets.into_detail(back.link, 0.0 if back.at_start else back.link.length_m,
                            back.link.length_m if back.at_start else 0.0)
    assert into is not None
    at_m, joined = into
    assert joined.on.link.id.pack == 0 and joined.on.link.name == "Long Road"
    assert 500.0 < abs(at_m - (0.0 if back.at_start else back.link.length_m)) < 650.0
    assert not joined.forwards   # west, towards the west pack's Long Road's start


def test_into_detail_leaves_a_link_of_the_most_detailed_pack_alone(main):
    nets = main.store.network
    link = _link(main, "Long Road")
    assert nets.into_detail(link, 0.0, link.length_m) is None


def test_the_whole_journey_back_ends_at_the_west_pack_dead_end(main):
    _along_long_road(main)
    r = main.run("move.south")
    state = main.world.network
    assert state.junction.pack == 0
    assert after_moving(r)[0].startswith("Dead end. Long Road ends here.")
