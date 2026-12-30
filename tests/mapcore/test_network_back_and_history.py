"""Down keeps the way you face, and the location history keeps network mode (P5-T13h, P5-T13i, P5-T13j; NAV-5,
NAV-10, DP291; user experience description 5.5, Travelling).

On the made-up network town's test pack:

* Bend Lane sets off east from a dead end and bends north to a T-junction with Top Road.
* Ash, Beech and Cedar Road meet at a junction, each other end a dead end; Beech Road leaves it at 45 degrees.
"""
from __future__ import annotations

import json

import pytest

from tests.mapcore.test_network_choices import town  # noqa: F401  (the fixture)
from tests.mapcore.test_network_mode import _link, _on, after_moving, spoken


def _off(a, b):
    return abs((a - b + 180) % 360 - 180)


def _names_at(s):
    state = s.world.network
    return {e.link.name for e in s.store.network.junction(state.junction).ends}


def _chosen_name(s):
    state = s.world.network
    return s.store.network.link(state.chosen.link).name if state.chosen is not None else None


def _at_bend_lane_dead_end(s):
    _on(s, _link(s, "Bend Lane"), 0)
    s.run("network.toggle")
    assert s.world.network.at_junction


# Down keeps the way you face (P5-T13h) ---------------------------------------------------------------------------

def test_down_goes_back_to_the_junction_you_left_still_facing_the_same_way(town):
    _at_bend_lane_dead_end(town)
    left = town.world.network.junction
    town.run("move.north")                         # to Top Road, facing north
    r = town.run("move.south")
    state = town.world.network
    assert state.at_junction and state.junction == left
    assert _off(town.world.heading, 90) < 2 and _off(state.arrival, 90) < 2   # still facing along Bend Lane
    assert _chosen_name(town) == "Bend Lane"       # Up takes you forward again
    assert after_moving(r) == ["Dead end. Bend Lane ends here."]
    assert spoken(r)[0].startswith("Moved 480 metres to ")


def test_up_after_down_goes_forward_again(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    top = town.world.network.junction
    town.run("move.south")
    town.run("move.north")
    assert town.world.network.junction == top and _off(town.world.heading, 0) < 2


def test_down_again_goes_back_over_the_route(town):
    """Bend Lane, then along Top Road: Down twice goes back to Top Road's junction and then Bend Lane's dead end,
    facing the way you went all the while."""
    _at_bend_lane_dead_end(town)
    start = town.world.network.junction
    town.run("move.north")
    tee = town.world.network.junction
    town.run("move.east")                          # Top Road, one way or the other
    town.run("move.north")
    facing = town.world.heading
    assert town.world.network.junction not in (start, tee)
    town.run("move.south")
    state = town.world.network
    assert state.junction == tee and _chosen_name(town) == "Top Road"
    assert state.came is not None and town.store.network.link(state.came.link).name == "Bend Lane"
    assert _off(town.world.heading, (facing + 180) % 360) > 90   # not turned round
    town.run("move.south")
    assert town.world.network.junction == start and _off(town.world.heading, 90) < 2


def test_down_says_every_road_at_the_junction_it_goes_back_to(town):
    """Down back to Top Road's junction says Bend Lane too, the road you had first come into it along, as the
    road you came back along is ahead of you; Space says the same (P5-T13au, checklist 2.13)."""
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    town.run("move.east")
    town.run("move.north")
    r = town.run("move.south")
    assert after_moving(r) == ["Junction of Top Road and Bend Lane. Top Road behind. Top Road ahead. "
                               "Bend Lane on the right."]
    assert spoken(town.run("where.am_i"))[0].startswith(
        "Junction of Top Road and Bend Lane. Top Road behind. Top Road ahead. Bend Lane on the right.")
    assert town.store.network.link(town.world.network.came.link).name == "Bend Lane"   # Down still goes on back
    r = town.run("move.north")                     # Up says the way you came into the dead end as before
    assert after_moving(r) == ["Dead end. Top Road ends here."]


def test_down_part_way_along_goes_back_facing_the_same_way(town):
    _on(town, _link(town, "Beech Road"), 250)       # facing the dead end, 33 metres ahead
    town.run("network.toggle")
    r = town.run("move.south")
    state = town.world.network
    assert _names_at(town) == {"Ash Road", "Beech Road", "Cedar Road"}
    assert _off(town.world.heading, 45) < 2        # still facing up Beech Road
    assert _chosen_name(town) == "Beech Road"
    assert after_moving(r) == ["Junction of Beech Road, Cedar Road and Ash Road. Ash Road sharply to the left. "
                               "Beech Road ahead. Cedar Road on the right."]
    assert state.came is None   # nothing leads straight on behind you, so Down is blocked
    assert town.run("move.south").earcons == ["blocked"]


def test_down_with_the_step_distance_goes_back_a_step_facing_the_same_way(town):
    town.run("settings.set", field="network_step_distance", value=True)
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    town.run("move.north")                         # 200 metres along
    r = town.run("move.south")
    state = town.world.network
    assert not state.at_junction and state.along_m == pytest.approx(100, abs=0.5) and state.towards_end
    assert _off(town.world.heading, 90) < 2
    assert spoken(r) == ["Bend Lane, 100 metres along, 380 metres to Top Road."]
    town.run("move.south")
    assert town.world.network.at_junction and _off(town.world.heading, 90) < 2


def test_a_scratch_journey_back_puts_the_route_back(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    trail = list(town.world.network.trail)
    town.run("network.scratch_south")
    assert town.world.network.trail != trail
    town.run("network.scratch_end")
    assert town.world.network.trail == trail


# The location history keeps network mode (P5-T13i, P5-T13j) ------------------------------------------------------

def test_back_after_travel_stays_in_network_mode_where_you_were(town):
    _at_bend_lane_dead_end(town)
    start, heading = town.world.network.junction, town.world.heading
    town.run("move.north")
    r = town.run("history.back")
    state = town.world.network
    assert state is not None and state.at_junction and state.junction == start
    assert _off(town.world.heading, heading) < 0.01 and _chosen_name(town) == "Bend Lane"
    words = spoken(r)
    assert len(words) == 1 and words[0].startswith("Dead end. Bend Lane ends here. ")
    assert "network mode" not in words[0].lower()


def test_forward_again_is_in_network_mode_too(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    tee, heading = town.world.network.junction, town.world.heading
    town.run("history.back")
    town.run("history.forward")
    assert town.world.network is not None and town.world.network.junction == tee
    assert _off(town.world.heading, heading) < 0.01


def test_back_puts_the_facing_and_the_chosen_link_back_as_you_left_them(town):
    """DP291: turned to a road without moving, jumped away and back, you face that road again with it chosen."""
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    town.run("move.east")                          # turned to one way along Top Road
    tee, heading, chosen = town.world.network.junction, town.world.heading, town.world.network.chosen
    assert _off(heading, 0) > 45
    r = town.run("goto.set", text="50.79, -1.51")
    assert town.world.network is None
    r = town.run("history.back")
    state = town.world.network
    assert state is not None and state.junction == tee
    assert _off(town.world.heading, heading) < 0.01 and state.chosen.same(chosen)
    assert town.world.orientation == "free"
    words = spoken(r)
    assert len(words) == 1 and words[0].startswith("Network mode. Junction of ")
    town.run("network.toggle")                     # leaving puts back the orientation you had: north-fixed
    assert town.world.orientation == "north-fixed"


def test_back_to_a_place_out_of_network_mode_leaves_it(town):
    town.run("move.north")
    _on(town, _link(town, "Beech Road"), 80)
    town.run("network.toggle")
    r = town.run("history.back")
    assert town.world.network is None
    assert spoken(r)[0].startswith("Left network mode. ")


def test_back_part_way_along_a_link(town):
    town.run("settings.set", field="network_step_distance", value=True)
    _at_bend_lane_dead_end(town)
    town.run("move.north")                         # 100 metres along
    link, along = town.world.network.link, town.world.network.along_m
    town.run("move.north")
    town.run("history.back")
    state = town.world.network
    assert state is not None and not state.at_junction and state.link == link and state.along_m == along


def test_the_kept_network_mode_is_not_changed_by_later_moves(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    kept = town.back_places[-1]["network"]
    junction = kept.junction
    town.run("move.east")
    town.run("move.north")
    assert town.back_places[-2]["network"].junction == junction and kept.junction == junction


def test_network_mode_in_the_history_is_not_saved(town):
    _at_bend_lane_dead_end(town)
    town.run("move.north")
    saved = town.save()
    json.dumps(saved)
    assert all("network" not in p for p in saved["state"]["jumps"]["back"])
    assert "network" in town.back_places[-1]   # still kept while TobyMap runs


def test_a_place_whose_network_is_gone_is_put_back_without_it(town):
    from dataclasses import replace

    _at_bend_lane_dead_end(town)
    town.run("move.north")
    kept = town.back_places[-1]["network"]
    kept.junction = replace(kept.junction, number=10 ** 9)   # no such junction in the packs open
    r = town.run("history.back")
    assert town.world.network is None
    assert spoken(r)[0].startswith("Left network mode. ")
