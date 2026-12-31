"""Where you are in network mode (P5-T2o; NAV-11, NAV-5; user experience description 5.5, "Where you are").

The current place is the junction you are at, or the link you are part way along. Space (Where am I) says it as on
arrival, then the area; Details lists the roads at the junction with their kind, length, direction and where each
leads, or describes the link; Ctrl+Enter names a bookmark after the junction. On the made-up network town's west
test pack, and the borders test pack for a tripoint. The approved wording is held in tests/mapcore/test_session.py.
"""
from __future__ import annotations

import re

import pytest

from mapcore.session import MapSession

from tests.mapcore.test_network_choices import _end, _junction
from tests.mapcore.test_network_mode import TOWN, _link, _on, after_moving, spoken
from tests.mapcore.test_network_borders import EAST_HAMPSHIRE, _enter_by_west_sussex

PLACE = "Hampshire, England, United Kingdom"
BEECH_JUNCTION = "Junction of Beech Road, Cedar Road and Ash Road"


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _enter(s, name, along):
    k = _link(s, name)
    _on(s, k, k.length_m if along == "end" else along)
    s.run("network.toggle")
    return k


# Space ------------------------------------------------------------------------------------------------------------

def test_space_at_a_junction_says_it_as_on_arrival_with_the_area(town):
    _enter(town, "Beech Road", 0)
    assert spoken(town.run("where.am_i")) == [f"{BEECH_JUNCTION}. Ash Road sharply to the left. Beech Road ahead. "
                                              f"Cedar Road on the right. {PLACE}"]


def test_space_after_choosing_keeps_the_arrival_directions(town):
    """Right faces Cedar Road, but the roads are still said from the way you faced on arrival (DP276)."""
    _enter(town, "Beech Road", 0)
    before = spoken(town.run("where.am_i"))
    town.run("move.east")
    assert spoken(town.run("where.am_i")) == before


def test_space_after_travel_says_the_junction_arrived_at(town):
    _enter(town, "Beech Road", 0)
    town.run("move.east")   # Cedar Road
    arrived = after_moving(town.run("move.north"))[0]
    assert arrived.startswith("Dead end. Cedar Road ends here.")
    assert spoken(town.run("where.am_i")) == [f"Dead end. Cedar Road ends here. {PLACE}"]


def test_space_part_way_along_says_where_you_are_on_the_link(town):
    _enter(town, "Beech Road", 80)
    assert spoken(town.run("where.am_i")) == [f"Beech Road, 200 metres along, 80 metres to Cedar Road and Ash Road. "
                                              f"{PLACE}"]


def test_space_at_a_roundabout_numbers_the_exits_from_the_way_in(town):
    _enter(town, "Beech Road", 0)
    j = _junction(town, "North Avenue", "South Avenue")
    town._network_arrive(j, _end(j, "South Avenue", 180), 0.0)
    assert spoken(town.run("where.am_i")) == [
        "Roundabout, 4 exits. First exit, West Avenue on the left. Second exit, North Avenue ahead. "
        f"Third exit, East Avenue on the right. {PLACE}"]


def test_space_outside_network_mode_is_unchanged(town):
    k = _link(town, "Beech Road")
    _on(town, k, 80)
    assert spoken(town.run("where.am_i"))[0].startswith("Beech Road, here.")


# Details ----------------------------------------------------------------------------------------------------------

def test_details_at_a_junction_lists_its_roads_with_kind_and_length(town):
    _enter(town, "Beech Road", 0)
    assert town.details().split("\n") == [
        BEECH_JUNCTION,
        "Ash Road, residential street, 250 metres, sharply to the left, to a dead end.",
        "Beech Road, residential street, 280 metres, ahead, to a dead end.",
        "Cedar Road, residential street, 280 metres, on the right, to a dead end."]


def test_details_says_the_way_you_came(town):
    _enter(town, "Beech Road", 0)
    town.run("move.east")
    town.run("move.north")
    assert town.details().split("\n") == ["Dead end",
                                          "Cedar Road, residential street, 280 metres, behind, the way you came, "
                                          "to Ash Road and Beech Road."]


def test_details_with_absolute_directions(town):
    town.settings.set("network_directions", "absolute")
    _enter(town, "Beech Road", 0)
    lines = town.details().split("\n")
    assert all(re.search(r", (north|south|east|west)[a-z-]*, to ", line) for line in lines[1:])


def test_details_at_a_loop(town):
    _enter(town, "Stem Road", "end")
    assert town.details().split("\n") == [
        "Junction of Loop Road and Stem Road",
        "Loop Road, residential street, 620 metres, on the left, to the other end of Loop Road.",
        "Stem Road, residential street, 200 metres, ahead, to a dead end.",
        "Loop Road, residential street, 620 metres, on the right, to the other end of Loop Road."]


def test_details_at_a_roundabout_numbers_the_exits(town):
    _enter(town, "Beech Road", 0)
    j = _junction(town, "North Avenue", "South Avenue")
    town._network_arrive(j, _end(j, "South Avenue", 180), 0.0)
    lines = town.details().split("\n")
    assert lines[0] == "Roundabout, 4 exits"
    assert "First exit, West Avenue, tertiary road, 250 metres, on the left, to a dead end." in lines
    assert "South Avenue, tertiary road, 250 metres, behind, the way you came, to a dead end." in lines
    assert len(lines) == 5


def test_details_part_way_along_a_link(town):
    """Entered 100 metres along Narrow Street, you face the way the traffic goes, not the nearer end (P5-T13at)."""
    _enter(town, "Narrow Street", 100)
    assert town.details().split("\n") == [
        "Narrow Street, one way, with the traffic",
        "Type: residential street",
        "Length: 400 metres",
        "Ahead, 300 metres to Church Road.",
        "Behind, 100 metres to Church Road."]
    town.run("move.east")   # turned round: no other carriageway, so against the traffic on Narrow Street
    assert town.details().split("\n")[0] == "Narrow Street, one way, against the traffic"


def test_details_follow_turning_round(town):
    _enter(town, "Beech Road", 80)
    r = town.run("move.east")
    assert r.details_stale
    assert town.details().split("\n")[3:] == ["Ahead, 200 metres to a dead end.",
                                              "Behind, 80 metres to Cedar Road and Ash Road."]


def test_moving_to_an_item_of_the_panel_keeps_the_junctions_details(town):
    """P6-T83: Details is about where you are, not the item the focus is on."""
    k = _enter(town, "Beech Road", 0)
    town.run("panel.select", item=k.feature, group="nearby")
    assert town.details().split("\n")[0] == BEECH_JUNCTION


def test_leaving_network_mode_gives_the_feature_details_again(town):
    _enter(town, "Beech Road", 0)
    r = town.run("network.toggle")
    assert r.details_stale
    assert town.details().split("\n")[0] != BEECH_JUNCTION


# Bookmarks --------------------------------------------------------------------------------------------------------

def test_ctrl_enter_at_a_junction_names_the_bookmark_after_it(town):
    _enter(town, "Beech Road", 0)
    assert town.run("bookmark.open").dialog["name"] == BEECH_JUNCTION


def test_ctrl_enter_at_a_dead_end_or_part_way_names_it_after_the_road(town):
    _enter(town, "Beech Road", "end")
    assert town.run("bookmark.open").dialog["name"] == "Beech Road"
    town.run("network.toggle")
    _enter(town, "Beech Road", 80)
    assert town.run("bookmark.open").dialog["name"] == "Beech Road"


# Borders ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def borders(test_borders_pack):
    s = MapSession(packs=[test_borders_pack], saved_state=dict(EAST_HAMPSHIRE))
    s.start()
    yield s
    s.store.close()


def test_space_and_details_at_a_tripoint(borders):
    _enter_by_west_sussex(borders)
    borders.run("move.north")
    said = spoken(borders.run("where.am_i"))[0]
    assert re.match(r"Border of Hampshire\. Facing [a-z-]+\. Surrey on the right, Hampshire on the left\. "
                    r"[\d.]+ kilometres to where Bracknell Forest begins\. ", said)
    lines = borders.details().split("\n")
    assert lines[0] == "Border of Hampshire"
    assert len(lines) == 4
    assert sum(bool(re.fullmatch(r"West Sussex on the left, .+, the way you came, to .+\.", line))
               for line in lines) == 1


def test_details_part_way_along_a_border(borders):
    _enter_by_west_sussex(borders)
    lines = borders.details().split("\n")
    assert lines[0] == "Border of Hampshire"
    assert lines[1].startswith("Length: ")
    assert lines[2] == "Ahead, 2 kilometres to where Surrey begins."
    assert lines[3].startswith("Behind, ")
