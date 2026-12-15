"""Scratch journeys (P5-T2k; NAV-5, DP280; user experience description 5.5; architecture 7.7).

In network mode, the arrows with Shift held work as usual: Shift+Left and Shift+Right choose, Shift+Up and
Shift+Down travel. The first keeps where you were and the way you faced. Letting go of Shift, which each shell
reports as the command network.scratch_end, goes back there with no sound and says where you are, as Space does.
The moves made with Shift held do not go into Passed over or the location history, and do not change the current
feature. On the made-up network town's test packs, as in test_network_travel.py.
"""
from __future__ import annotations

import pytest

from mapcore.commands import registry

from tests.mapcore.test_network_mode import _link, _on, after_moving, spoken
from tests.mapcore.test_network_choices import town  # noqa: F401  (the fixture)
from tests.mapcore.test_network_travel import _at_bend_lane_dead_end, _names_at, _off, _search


def _where(s):
    return (s.world.lat, s.world.lon, s.world.heading)


def _state(s):
    n = s.world.network
    return (n.junction, n.link, n.along_m, n.arrival, n.chosen, n.came)


# The keys -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("platform", ["desktop", "web"])
@pytest.mark.parametrize("system", ["windows", "mac"])
def test_shift_up_and_down_are_the_scratch_journey_keys_and_letting_go_has_none(platform, system):
    keys = registry.keymaps.resolve(None, platform, system)
    assert keys["network.scratch_north"] == "Shift+Up" and keys["network.scratch_south"] == "Shift+Down"
    assert keys["turn.left"] == "Shift+Left" and keys["turn.right"] == "Shift+Right"
    assert not keys.get("network.scratch_end")
    end = registry.by_name("network.scratch_end")
    assert end.pointer and not end.menu


# Moving with Shift held -----------------------------------------------------------------------------------------

def test_shift_up_travels_as_up_does(town):
    _at_bend_lane_dead_end(town)
    r = town.run("network.scratch_north")
    assert town.scratch_open
    assert town.world.network.at_junction and _names_at(town) == {"Bend Lane", "Top Road"}
    assert after_moving(r) == ["Junction of Top Road and Bend Lane. Top Road on the left. Top Road on the right."]


def test_shift_right_chooses_as_right_does(town):
    _on(town, _link(town, "Beech Road"), 0)
    town.run("network.toggle")
    plain = spoken(town.run("move.east"))
    town.run("move.west")
    assert spoken(town.run("turn.right")) == plain and town.scratch_open


def test_shift_with_the_arrows_does_nothing_outside_network_mode(town):
    town.run("orientation.cycle")
    town.run("orientation.cycle")                     # free facing
    lat, lon, heading = _where(town)
    for command in ("network.scratch_north", "network.scratch_south"):
        r = town.run(command)
        assert not r.earcons and not spoken(r) and not r.sounds
    assert _where(town) == (lat, lon, heading) and not town.scratch_open
    town.run("turn.right")                            # still the large turn in free facing
    assert _off(town.world.heading, heading + town.settings["large_turn_deg"]) < 0.01


def test_a_held_shift_up_does_not_travel(town):
    _at_bend_lane_dead_end(town)
    lat, lon, _h = _where(town)
    town.run("network.scratch_north", held=True)
    assert (town.world.lat, town.world.lon) == (lat, lon)


# What the moves leave alone -------------------------------------------------------------------------------------

def test_the_moves_are_not_in_the_location_history(town):
    _at_bend_lane_dead_end(town)
    n = len(town.back_places)
    town.run("network.scratch_north")
    town.run("network.scratch_south")
    town.run("network.scratch_end")
    assert len(town.back_places) == n


def test_the_moves_do_not_change_the_current_feature(town):
    _on(town, _link(town, "Beech Road"), 0)
    town.run("network.toggle")
    town.run("move.east")                             # choose another road
    chosen = town.store.network.link(town.world.network.chosen.link)
    assert chosen.feature != _link(town, "Beech Road").feature
    town.run("network.scratch_north")
    assert town.current_feature is None or town.current_feature.id != chosen.feature   # not the road travelled
    town.run("network.scratch_end")
    assert town.current_feature.id == _link(town, "Beech Road").feature


def test_the_moves_leave_passed_over_alone_but_the_crossings_are_heard(town):
    _on(town, _link(town, "Long Road"), 0)
    town.run("network.toggle")
    town.run("move.north")                            # a real journey: its Passed over
    found = _search(town)
    assert ("Little River", "crossed") in found
    r = town.run("network.scratch_south")             # back over the river and the footpath, with Shift held
    assert not r.background and r.earcons.count("line_crossing") == 2
    assert _search(town) == found
    town.run("network.scratch_end")
    assert _search(town) == found


# Letting go of Shift --------------------------------------------------------------------------------------------

def test_letting_go_goes_back_facing_the_same_way_with_no_sound(town):
    _on(town, _link(town, "Beech Road"), 0)
    town.run("network.toggle")
    town.run("move.east")                             # a chosen link, to be put back
    where, state = _where(town), _state(town)
    town.run("turn.right")
    town.run("network.scratch_north")
    town.run("turn.left")
    assert _where(town) != where
    r = town.run("network.scratch_end")
    assert _where(town) == where and _state(town) == state
    assert not town.scratch_open
    assert not r.earcons and not r.sounds and r.turn is None and r.redraw


def test_letting_go_says_where_you_are_as_space_does(town):
    _at_bend_lane_dead_end(town)
    town.run("network.scratch_north")
    said = spoken(town.run("network.scratch_end"))
    assert said and said == spoken(town.run("where.am_i"))


def test_then_up_travels_from_where_you_were(town):
    _at_bend_lane_dead_end(town)
    town.run("network.scratch_north")
    town.run("network.scratch_end")
    town.run("move.north")
    assert _names_at(town) == {"Bend Lane", "Top Road"}
    assert town.current_feature.id == _link(town, "Bend Lane").feature


def test_letting_go_with_no_scratch_journey_does_nothing_and_is_not_timed(town):
    _at_bend_lane_dead_end(town)
    where, n = _where(town), len(town.trace)
    r = town.run("network.scratch_end")
    assert not r.announcements and not r.earcons and not r.redraw and r.beacon is None and not r.stop_voice
    assert _where(town) == where and len(town.trace) == n


def test_an_arrow_without_shift_during_a_journey_goes_back_first(town):
    """Shift let go unheard, such as behind another window: the plain arrow is from where the journey began."""
    _at_bend_lane_dead_end(town)
    lat, lon, _h = _where(town)
    town.run("network.scratch_north")
    town.run("move.north")                            # from the dead end again, to Top Road
    assert not town.scratch_open and _names_at(town) == {"Bend Lane", "Top Road"}
    place = town.back_places[-1]
    assert (place["lat"], place["lon"]) == (lat, lon)


def test_leaving_network_mode_ends_the_journey_where_you_are(town):
    _at_bend_lane_dead_end(town)
    town.run("network.scratch_north")
    where = _where(town)
    town.run("network.toggle")
    r = town.run("network.scratch_end")
    assert not r.announcements and _where(town)[:2] == where[:2] and not town.scratch_open


def test_saved_part_way_through_a_journey_keeps_where_it_began(town):
    _at_bend_lane_dead_end(town)
    lat, lon, heading = _where(town)
    town.run("network.scratch_north")
    state = town.save()["state"]
    assert (state["lat"], state["lon"], state["heading"]) == (lat, lon, heading)
