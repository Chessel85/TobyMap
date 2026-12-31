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
from tests.mapcore.test_network_mode import TOWN, _link, _on, after_moving, spoken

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
    assert spoken(town.run("move.east")) == ["Back, South Avenue, the way you came, 250 metres, to a dead end."]
    assert spoken(town.run("move.east")) == ["First exit, left, West Avenue, 250 metres, to a dead end."]
    assert spoken(town.run("move.west")) == ["Back, South Avenue, the way you came, 250 metres, to a dead end."]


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
    said = after_moving(town.run("move.north"))
    assert said[0].startswith(ROUNDABOUT)


def test_an_exit_takes_you_round_and_out_in_one_move(town):
    _at_roundabout_from_south(town)
    town.run("move.west")                             # the first exit, West Avenue
    said = after_moving(town.run("move.north"))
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
        link = SimpleNamespace(name=name, ref=None, link_class="road", partner=0, id=SimpleNamespace(number=0, pack=0),
                               one_way=None)
        return SimpleNamespace(link=link, at_start=True, bearing=bearing, far=name)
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


def _split_arms_roundabout():
    """The roundabout of West End Road and Townhill Way (P5-T13b), traffic clockwise: Townhill Way north, two-way;
    then West End Road from the south as two one-way arms, out then in, split by a traffic island, with no partner;
    then Mousehole Lane from the west the same way; and Bramble Way east, two-way, two arms of one name that are
    a road going through, not a split road."""
    n = iter(range(1, 100))

    def end(name, bearing, one_way=None, at_start=True):
        link = SimpleNamespace(name=name, ref=None, link_class="road", partner=0,
                               id=SimpleNamespace(number=next(n), pack=0, network_type="roads"), one_way=one_way)
        return SimpleNamespace(link=link, at_start=at_start, bearing=bearing, far=link.id.number)
    ends = (end("Townhill Way", 0), end("Bramble Way", 80), end("Bramble Way", 100),
            end("West End Road", 190, "forwards", True), end("West End Road", 170, "forwards", False),
            end("Mousehole Lane", 280, "forwards", True), end("Mousehole Lane", 260, "forwards", False))
    return SimpleNamespace(kind="roundabout", ends=ends)


def test_a_road_split_by_a_traffic_island_is_one_exit(town):
    """Two arms of one name, next to each other round the roundabout, one in and one out, are one exit (P5-T13b)."""
    j = _split_arms_roundabout()
    names = [e.link.name for e in network_mode.choices(j, ("road",))]
    assert names == ["Townhill Way", "Bramble Way", "Bramble Way", "West End Road", "Mousehole Lane"]


def test_the_split_road_offered_is_the_arm_leaving_with_the_traffic(town):
    j = _split_arms_roundabout()
    kept = [e for e in network_mode.choices(j, ("road",)) if e.link.name == "Mousehole Lane"]
    assert kept == [j.ends[5]]


def test_exits_are_counted_from_either_arm_of_the_split_road_you_came_in_on(town):
    j = _split_arms_roundabout()
    for came in (j.ends[3], j.ends[4]):              # in along West End Road, by either arm
        numbers = {e.link.id.number: network_mode.exit_number(j, came, e, ("road",))
                   for e in network_mode.choices(j, ("road",), came)}
        assert sorted(n for n in numbers.values() if n is not None) == [1, 2, 3, 4]
        assert [k for k, v in sorted(numbers.items()) if v == 1] == [j.ends[5].link.id.number]   # Mousehole Lane


def test_an_arm_of_the_split_road_is_not_said_as_one_way(town):
    """The arm is one way only for its few metres, so the exit is said as the road (P5-T13b)."""
    j = _split_arms_roundabout()
    assert [network_mode.is_split_arm(j, e, ("road",)) for e in j.ends] == [False] * 3 + [True] * 4


def test_where_the_split_road_joins_again_is_passed_through(town):
    """40 metres out along Mousehole Lane's arm, where its two arms join again: both lead to the roundabout, so
    they are one way, and with the lane onward there is no choice to make (P5-T13b)."""
    def end(one_way, at_start, bearing, far):
        link = SimpleNamespace(name="Mousehole Lane", ref=None, link_class="road", partner=0,
                               id=SimpleNamespace(number=bearing, pack=0), one_way=one_way)
        return SimpleNamespace(link=link, at_start=at_start, bearing=bearing, far=far)
    lane, out_arm, in_arm = end(None, True, 280, "Montgomery Road"), end("forwards", False, 90, "roundabout"), \
        end("forwards", True, 110, "roundabout")
    j = SimpleNamespace(kind="junction", ends=(out_arm, in_arm, lane), id=SimpleNamespace(network_type="roads"))
    assert network_mode.choices(j, ("road",), came=out_arm) == [out_arm, lane]
    assert not network_mode.is_choice(j, ("road",))


# Staggered crossroads (DP268) ---------------------------------------------------------------------------------

def test_a_staggered_crossroads_is_said_as_one(town):
    _in_network(town)
    j = _junction(town, "North Lane", "South Lane")
    assert j.kind == "merged" and network_mode.is_staggered(j, ("road",))
    said = town._network_arrive(j, _end(j, "Market Street", 270), 90.0)
    assert said == ("Staggered crossroads of North Lane, Market Street and South Lane. North Lane on the left. "
                    "Market Street continues ahead. South Lane on the right.")


def test_arriving_at_a_staggered_crossroads_never_says_behind(town):
    """The road you came along is not said as behind, nor is another link of it leaving behind you (P5-T13g)."""
    _in_network(town)
    j = _junction(town, "North Lane", "South Lane")
    for name, heading in (("Market Street", 90.0), ("Market Street", 270.0)):
        said = town._network_arrive(j, _end(j, name, (heading + 180) % 360), heading)
        assert "behind" not in said


def test_a_second_link_of_the_road_you_came_along_leaving_behind_is_not_said(town):
    """The staggered crossroads of West End Road and Mersham Gardens on England (P5-T13av): West End Road is two
    links behind you there, the one you came along and another 5 degrees from it. Neither is said; Up said
    "West End Road behind." as the rule P5-T13g added compared the direction's key, "back", with "behind"."""
    n = iter(range(1, 100))

    def end(name, bearing):
        link = SimpleNamespace(name=name, ref=None, link_class="road", partner=0, slip=False, flows=False,
                               id=SimpleNamespace(number=next(n), pack=0, network_type="roads"), one_way=None)
        return SimpleNamespace(link=link, at_start=True, bearing=bearing, far=link.id.number)
    ends = (end("West End Road", 23), end("West End Road", 199), end("West End Road", 204),
            end("Mersham Gardens", 289))
    j = SimpleNamespace(kind="merged", ends=ends, id=SimpleNamespace(network_type="roads", pack=0, number=0))
    said = town._junction_said(j, ends[2], 24.0, ("road",))
    assert said.endswith("Mersham Gardens on the left. West End Road continues ahead.")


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
    assert heard == ["Right, Cross Road, 200 metres, to a dead end.",
                     "Back, Bypass, the way you came, 410 metres, to a dead end.",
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
    said = after_moving(town.run("move.north"))
    assert said[0].startswith("Dead end. Bypass ends here.")


def _thomas_lewis_way(a_partner: int, b_partner: int):
    """Where Thomas Lewis Way splits into its two carriageways (P5-T13c): the single road south, the northbound
    carriageway (link 1) leaving with the traffic at 10 degrees, the southbound (link 2) arriving at 34 degrees.
    The build gives each link its best partner, so the two need not name each other: at 50.93687,-1.37964 link 1
    names link 2, but link 2 names a link further along."""
    def end(number, one_way, at_start, bearing, partner):
        link = SimpleNamespace(name="Thomas Lewis Way", ref="A335", link_class="road", partner=partner,
                               id=SimpleNamespace(number=number, pack=0, network_type="roads"), one_way=one_way)
        return SimpleNamespace(link=link, at_start=at_start, bearing=bearing, far=number)
    north, south, single = end(1, "forwards", True, 10, a_partner), end(2, "forwards", False, 34, b_partner), \
        end(3, None, True, 202, 0)
    return SimpleNamespace(kind="junction", ends=(north, south, single), id=SimpleNamespace(network_type="roads"))


@pytest.mark.parametrize("partners", [(2, 9), (9, 1), (8, 9)])
def test_where_a_road_splits_into_its_carriageways_is_passed_through_whichever_names_the_other(partners):
    """Up stopped several times on Thomas Lewis Way with only the road ahead and behind (checklist 2.14): one
    carriageway named the other as its partner, but not the other way round, so the pair was offered as two roads.
    Either naming the other, or both naming other links, the pair is one road and there is no choice (P5-T13c)."""
    j = _thomas_lewis_way(*partners)
    north, south, single = j.ends
    assert network_mode.choices(j, ("road",)) == [north, single]
    assert network_mode.choices(j, ("road",), came=south) == [south, single]
    assert not network_mode.is_choice(j, ("road",))
