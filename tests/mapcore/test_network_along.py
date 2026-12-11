"""Distance along a line (P5-T5a and P5-T5b; INF-12).

On the made-up network town (tools/make_network_samples.py), drawn in metres east and north of its corner: Long Road
along the top, through the junction with a footpath at x 1700; Church Road north from y 50 to 650, through the
junctions with Quiet Close and both ends of Narrow Street; the Bypass, a dual carriageway between x 250 and 850;
Loop Road, a circle; and Ash, Beech and Cedar Road meeting at one junction. The fork is made by hand, as the town
has none.
"""
from __future__ import annotations

import numpy as np
import pytest

from mapcore import network_along
from mapcore.network_along import along
from mapcore.store.network import Junction, JunctionId, Link, LinkEnd, LinkId, OnLink, _sphere_m
from tests.mapcore.test_network_mode import spoken
from tests.mapcore.test_network_choices import town  # noqa: F401  (the fixture)
from tools.make_network_samples import at


def _ll(x, y):
    lon, lat = at(x, y)
    return lat, lon


def _go(s, x, y):
    lat, lon = _ll(x, y)
    s._go_to(lat, lon, None, None)


def _along(s, start, here):
    return along(s.store.network, *_ll(*start), *_ll(*here))


# The method (P5-T5a) ----------------------------------------------------------------------------------------------

def test_two_points_on_one_link(town):
    found = _along(town, (300, 2150), (1100, 2150))
    assert found.outcome == "along" and found.link.name == "Long Road"
    assert found.distance_m == pytest.approx(800, abs=3)


def test_through_a_junction_where_the_line_keeps_its_name(town):
    # Long Road's junction with the footpath at x 1700 is passed through, either way round.
    for start, here in (((1400, 2150), (2000, 2150)), ((2000, 2150), (1400, 2150))):
        found = _along(town, start, here)
        assert found.outcome == "along"
        assert found.distance_m == pytest.approx(600, abs=3)


def test_through_several_junctions(town):
    # Church Road from y 60 to y 600: past Quiet Close at 150 and Narrow Street at 250 and 450.
    found = _along(town, (2000, 60), (2000, 600))
    assert found.outcome == "along" and found.link.name == "Church Road"
    assert found.distance_m == pytest.approx(540, abs=3)


def test_two_roads_are_not_one_line(town):
    found = _along(town, (150, 1000), (500, 1150))   # from Ash Road to Beech Road
    assert found.outcome == "not_continuous"


def test_off_the_network_is_not_on_a_line(town):
    found = _along(town, (300, 2150), (700, 1700))
    assert found.outcome == "not_on_line"


def test_along_a_dual_carriageway_one_road(town):
    # From the single Bypass at x 150, round to the westbound carriageway at x 650: either carriageway is the road.
    # 501 metres as drawn; up to 16 more where Cross Road's two junctions, one on each carriageway, are merged.
    found = _along(town, (150, 350), (650, 358))
    assert found.outcome == "along" and found.link.name == "Bypass"
    assert 495 <= found.distance_m <= 520
    back = _along(town, (650, 358), (150, 350))
    assert back.outcome == "along" and 495 <= back.distance_m <= 520


def test_round_a_loop_both_ways(town):
    found = _along(town, (2700, 500), (2800, 400))   # Loop Road: the top, and the east, a quarter round
    assert found.outcome == "two_ways"
    assert found.distance_m == pytest.approx(156, abs=8)
    assert found.distance_m + found.other_m == pytest.approx(624, abs=10)


def test_at_the_start_is_here(town):
    assert _along(town, (300, 2150), (300.4, 2150)).outcome == "here"


def _link(number, name, points, start, end):
    lon = np.array([p[1] for p in points], float)
    lat = np.array([p[0] for p in points], float)
    length = float(_sphere_m(lat[:-1], lon[:-1], lat[1:], lon[1:]).sum())
    return Link(LinkId(0, "roads", number, 0, 0), name, None, "residential", "road", 0, 0, None, length,
                0.0, 0.0, None, None, start, end, np.stack([lon, lat], axis=1), ())


class _ForkNets:
    """A network by hand: High Street comes from the west to a junction and forks there, both ways High Street."""

    def __init__(self):
        j = [JunctionId(0, "roads", n, 0, 0) for n in range(4)]
        centre, west, ne, se = (51.0, 0.0), (51.0, -0.01), (51.005, 0.01), (50.995, 0.01)
        self.links = [_link(1, "High Street", [west, centre], j[1], j[0]),
                      _link(2, "High Street", [centre, ne], j[0], j[2]),
                      _link(3, "High Street", [centre, se], j[0], j[3])]
        a, b, c = self.links
        self.junctions = {
            j[0]: Junction(j[0], *centre, (0, 0), "junction",
                           (LinkEnd(b, True, 50.0), LinkEnd(c, True, 130.0), LinkEnd(a, False, 270.0)), 0, None),
            j[1]: Junction(j[1], *west, (0, 0), "dead end", (LinkEnd(a, True, 90.0),), 0, None),
            j[2]: Junction(j[2], *ne, (0, 0), "dead end", (LinkEnd(b, False, 230.0),), 0, None),
            j[3]: Junction(j[3], *se, (0, 0), "dead end", (LinkEnd(c, False, 310.0),), 0, None)}

    def types_at(self, lat, lon):
        return ["roads"]

    def nearest(self, lat, lon, t, within_m=50.0, accept=None, **_k):
        found = []
        for k in self.links:
            a, d = k.locate(lat, lon)
            if d <= within_m and (accept is None or accept(k)):
                found.append(OnLink(k, a, *k.point_at(a), d))
        return min(found, key=lambda o: o.away_m) if found else None

    def junction(self, jid):
        return self.junctions.get(jid)

    def join(self, junction, came_by=None):
        return None


def test_a_fork_with_the_same_name_both_ways_is_refused():
    nets = _ForkNets()
    start = nets.links[1].point_at(300)
    here = nets.links[0].point_at(200)
    found = along(nets, *start, *here)
    assert found.outcome == "fork" and found.link.name == "High Street"


def test_borders_and_the_coast_are_not_lines_to_measure_along():
    assert network_along.line_types(["roads", "borders-counties", "coast", "waterways"]) == ["roads", "waterways"]


# The command (P5-T5b) ---------------------------------------------------------------------------------------------

def _start_at_bookmark(s, name, x, y):
    lat, lon = _ll(x, y)
    s.bookmarks.add(0, name, lat, lon)
    mark = s.bookmarks.lists[0].bookmarks[-1]
    return s._start_measuring(mark.name, mark.lat, mark.lon, mark)


def test_two_bookmarks_on_one_road_give_its_length_along_it(town):
    _start_at_bookmark(town, "Church Road south", 2000, 60)
    _go(town, 2000, 600)
    assert spoken(town.run("measure.along")) == ["540 metres along Church Road from Church Road south."]


def test_two_bookmarks_on_different_roads_are_not_on_one_line(town):
    _start_at_bookmark(town, "Ash", 150, 1000)
    _go(town, 500, 1150)
    r = town.run("measure.along")
    assert spoken(r) == ["Not on one continuous line."]
    assert "blocked" in r.earcons


def test_round_a_loop_says_both_ways(town):
    _start_at_bookmark(town, "Top of the loop", 2700, 500)
    _go(town, 2800, 400)
    said = spoken(town.run("measure.along"))[0]
    assert said.endswith(" the other way round.") and " along Loop Road from Top of the loop, or " in said


def test_with_no_measure_start_it_says_how(town):
    _go(town, 2000, 600)
    r = town.run("measure.along")
    assert spoken(r) == ["No measure start. Start measuring from a bookmark, an item or a place first."]
    assert "blocked" in r.earcons


def test_off_a_line_it_says_so(town):
    _start_at_bookmark(town, "Church Road south", 2000, 60)
    _go(town, 700, 1700)
    assert spoken(town.run("measure.along")) == ["Not on a line."]


def test_at_the_start_it_says_here(town):
    _start_at_bookmark(town, "Church Road south", 2000, 60)
    _go(town, 2000, 60)
    assert spoken(town.run("measure.along")) == ["Church Road south, here"]


def test_in_network_mode_the_line_is_the_one_you_are_on(town):
    # At the junction of Ash, Beech and Cedar Road, having come along Beech Road: the start on Beech Road is found,
    # though all three roads meet where you are.
    _start_at_bookmark(town, "Beech end", 520, 1170)
    beech = next(k for k in _links_named(town, "Beech Road"))
    lat, lon = beech.point_at(100)
    town._go_to(lat, lon, None, None)
    town.set_current_feature(beech.feature)
    town.run("network.toggle")
    town.run("move.north")   # to the junction, the nearer end
    assert town.world.network.at_junction
    said = spoken(town.run("measure.along"))[0]
    assert said.endswith(" along Beech Road from Beech end.")


def _links_named(s, name):
    from tests.mapcore.test_network_mode import _links
    return [k for k in _links(s) if k.name == name]


def test_shift_n_is_the_key_and_it_is_in_the_tools_menu(town):
    from mapcore.commands import registry
    command = registry.by_name("measure.along")
    assert command.region == "map"
    assert registry.key_text(registry.key_of(command, town.keys()), town.system) == "Shift+N"
    tools = next(m for m in registry.menus("desktop") if m["label"] == "Tools")
    assert "measure.along" in [i["name"] for i in tools["items"]]
