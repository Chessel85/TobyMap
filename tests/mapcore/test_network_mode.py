"""Entering and leaving network mode (P5-T2c; NAV-5, NAV-12, DP274, DP275, DP283; user experience description 5.5).

On the made-up network town's west test pack: N enters only on the line that is the current feature, where you are
on it, and faces you along it towards the nearer junction in free facing; at a junction it says the junction. N
again, M, and a jump leave it, putting back the orientation you had. The orientation keys and turning are refused
while the network sets the facing.
"""
from __future__ import annotations

import re

import pytest

from mapcore.geo import geodesy
from mapcore.session import MapSession

TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}


def spoken(r):
    """What is said, by the screen reader or in the spatial voice, as a link chosen at a junction is (P5-T2j)."""
    said = [a["text"] for a in r.announcements if a["channel"] == "speech"]
    if r.voice is not None and r.voice["text"] not in said:
        said.append(r.voice["text"])
    return said


def after_moving(r):
    """What is said on arriving by travel, without the distance moved that leads it (P5-T13f): "Moved 94 metres to
    junction of A and B." is "Junction of A and B." """
    return [re.sub(r"^Moved [\d.,]+ \w+ to (.)", lambda m: m.group(1).upper(), t) for t in spoken(r)]


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _links(s, network_type="roads"):
    nets, out = s.store.network, {}
    for x, y in s.store.packs[0].network_tiles(network_type):
        rec = nets._record(0, network_type, x, y)
        for number in rec.links.tolist():
            out.setdefault(number, nets.link_near(0, network_type, number, x, y))
    return list(out.values())


def _link(s, name, network_type="roads"):
    return next(k for k in _links(s, network_type) if k.name == name)


def _on(s, link, along_m, feature=None):
    """Stand on a link, the distance along it, with its feature current, as Enter in the Information panel leaves
    you."""
    lat, lon = link.point_at(along_m)
    s._go_to(lat, lon, None, None)
    s.set_current_feature(feature or link.feature)


def _bearing_off(a, b):
    return abs((a - b + 180) % 360 - 180)


# Entering --------------------------------------------------------------------------------------------------------

def test_n_part_way_along_a_road_faces_the_nearer_junction_and_says_where_it_leads(town):
    # Beech Road, 283 metres, runs east from the junction with Ash and Cedar Road to a dead end. Arriving at the
    # junction going west, the other roads are said from left to right: Cedar Road, then Ash Road ahead.
    beech = _link(town, "Beech Road")
    _on(town, beech, 80)
    r = town.run("network.toggle")
    assert spoken(r) == ["Network mode. Beech Road, 80 metres ahead to Cedar Road and Ash Road."]
    w = town.world
    assert w.movement_mode == "network" and w.orientation == "free"
    state = w.network
    assert state.network_type == "roads" and not state.at_junction and not state.towards_end
    assert state.along_m == pytest.approx(80, abs=0.5)
    assert _bearing_off(w.heading, beech.bearing_at(80, False)) < 1e-6 and state.arrival == pytest.approx(w.heading)
    assert state.classes == ("road",)
    assert town.toggles()["network.toggle"]


def test_the_nearer_way_can_be_the_far_end(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, 250)
    assert spoken(town.run("network.toggle")) == ["Network mode. Beech Road, 33 metres ahead to a dead end."]
    assert town.world.network.towards_end


def test_entering_never_moves_you(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, 80)
    lat, lon = town.world.lat, town.world.lon
    town.run("network.toggle")
    assert (town.world.lat, town.world.lon) == (lat, lon)


def test_a_road_with_a_path_off_it_passes_the_path_by(town):
    """Long Road's junction with the footpath has only two roads, so on roads it is passed through (design 2.1)."""
    # Long Road's second link, 1,903 metres, runs east from the path to the pack's edge; its first, 1,552 metres,
    # runs from a dead end to the path. 400 metres past the path, the dead end behind is 1,952 metres away, so
    # the edge ahead, 1,503 metres away, is nearer; stopping at the path would have made it 400 metres behind.
    second = next(k for k in _links(town) if k.name == "Long Road" and k.length_m > 1600)
    _on(town, second, 400)
    text = spoken(town.run("network.toggle"))[0]
    assert "400 metres" not in text
    assert town.world.network.towards_end


def test_at_a_junction_n_says_the_junction_and_faces_along_the_line(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, 0)   # the junction of Ash, Beech and Cedar Road
    r = town.run("network.toggle")
    assert spoken(r) == ["Network mode. Junction of Beech Road, Cedar Road and Ash Road. Ash Road sharply to the left. "
                         "Beech Road ahead. Cedar Road on the right."]
    state = town.world.network
    assert state.at_junction and state.chosen.link.number == beech.id.number and state.chosen.at_start
    assert _bearing_off(town.world.heading, beech.bearing_at(0, True)) < 1


def test_a_dead_end_is_a_junction(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, beech.length_m)
    assert spoken(town.run("network.toggle")) == ["Network mode. Dead end. Beech Road ends here."]


def test_on_a_footpath_every_link_shows(town):
    path = next(k for k in _links(town) if k.link_class == "path")
    _on(town, path, 100)
    r = town.run("network.toggle")
    assert town.world.network is not None and town.world.network.classes is None
    assert spoken(r)[0].startswith("Network mode. ")


def test_a_river_is_its_own_network(town):
    river = _link(town, "Little River", "waterways")
    _on(town, river, 300)
    town.run("network.toggle")
    assert town.world.network.network_type == "waterways"


def test_a_county_is_entered_on_its_border_among_the_county_borders(town):
    # The pack's only county border is the edge of its sample box, which is also the edge of its coverage: a point
    # on it that the pack answers for.
    border = _links(town, "borders-counties")[0]
    along = next(a for a in range(0, int(border.length_m), 100)
                 if "borders-counties" in town.store.network.types_at(*(round(v, 6) for v in border.point_at(a))))
    _on(town, border, along, feature=border.left)
    r = town.run("network.toggle")
    assert town.world.network.network_type == "borders-counties"
    area = town.store.feature(border.left)
    assert spoken(r)[0].startswith(f"Network mode, border of {area.name}. ")   # the words are P5-T2l's


# Refused ---------------------------------------------------------------------------------------------------------

def _refused(s, r):
    assert r.earcons == ["blocked"] and spoken(r) == ["Not on a line."]
    assert s.world.network is None and s.world.movement_mode == "stepping" and s.world.orientation == "north-fixed"


def test_n_off_the_line_is_refused(town):
    beech = _link(town, "Beech Road")
    _on(town, beech, 80)
    north = geodesy.step_meridian(town.world.lat, town.world.lon, 60.0)   # 60 metres north of it
    lat, lon = north.lat, north.lon
    town._go_to(lat, lon, None, None)
    town.set_current_feature(beech.feature)
    _refused(town, town.run("network.toggle"))
    assert (town.world.lat, town.world.lon) == (round(lat, 6), round(geodesy.wrap_lon(lon), 6))


def test_n_where_the_current_feature_is_an_area_found_by_default_is_refused(town):
    """The first area Space says is current until you choose another; it is not a line you are on."""
    town._go_to(50.7987853, -1.5331124, None, None)   # on the junction of Ash, Beech and Cedar Road
    _refused(town, town.run("network.toggle"))


def test_n_where_no_pack_has_a_network(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 50.9, "lon": -1.4, "zoom_m": 5000, "step_m": 1000})
    s.start()
    try:
        if s.store.network.types_at(50.9, -1.4):
            pytest.skip("the test pack has a network here")
        r = s.run("network.toggle")
        assert r.earcons == ["blocked"] and spoken(r) == ["No network here."]
        assert s.world.network is None
    finally:
        s.store.close()


# Leaving ---------------------------------------------------------------------------------------------------------

def _enter(s):
    _on(s, _link(s, "Beech Road"), 80)
    s.run("network.toggle")
    assert s.world.network is not None


def test_n_again_puts_back_the_orientation(town):
    _enter(town)
    r = town.run("network.toggle")
    assert spoken(r) == ["Left network mode. North-fixed."]
    w = town.world
    assert w.network is None and w.movement_mode == "stepping" and w.orientation == "north-fixed" and w.heading == 0


def test_leaving_to_free_facing_keeps_the_way_you_face(town):
    town.run("orientation.cycle")
    town.run("orientation.cycle")
    assert town.world.orientation == "free"
    _enter(town)
    heading = town.world.heading
    r = town.run("network.toggle")
    assert town.world.orientation == "free" and town.world.heading == heading
    assert spoken(r)[0].startswith("Left network mode. Free facing, ")


def test_m_leaves_network_mode(town):
    _enter(town)
    r = town.run("mode.toggle")
    assert spoken(r) == ["Left network mode. North-fixed."]
    assert town.world.network is None and town.world.movement_mode == "stepping"


def test_a_jump_leaves_network_mode_and_says_so_first(town):
    _enter(town)
    r = town.run("goto.set", text="50.79, -1.51")
    assert town.world.network is None and town.world.orientation == "north-fixed"
    words = spoken(r)
    assert len(words) == 1 and words[0].startswith("Left network mode. ")


def test_back_through_the_location_history_leaves_network_mode(town):
    town.run("move.north")
    _enter(town)
    r = town.run("history.back")
    assert town.world.network is None
    words = spoken(r)
    assert len(words) == 1 and words[0].startswith("Left network mode. ")


def test_network_mode_is_not_saved(town):
    _enter(town)
    saved = town.world.to_dict()
    assert saved["movement_mode"] == "stepping" and saved["orientation"] == "north-fixed"


# The network sets the facing -------------------------------------------------------------------------------------

def test_the_orientation_keys_are_refused_in_network_mode(town):
    _enter(town)
    for command in ("orientation.cycle", "orientation.previous"):
        r = town.run(command)
        assert r.earcons == ["blocked"]
        assert spoken(r) == ["In network mode you face along the line. Press N to leave network mode."]
        assert town.world.orientation == "free" and town.world.network is not None


def test_type_a_bearing_says_the_bearing_in_network_mode(town):
    _enter(town)
    heading = town.world.heading
    r = town.run("bearing.type")
    assert not r.earcons and r.dialog is None
    assert spoken(r) == [f"Facing {round(heading) % 360} degrees."]
    assert town.world.heading == heading and town.world.network is not None


def test_turning_does_nothing_in_network_mode(town):
    """Shift+Left and Shift+Right choose on a scratch journey instead (P5-T2k, test_network_scratch.py)."""
    _enter(town)
    heading = town.world.heading
    for command in ("turn.fine_left", "turn.fine_right"):
        r = town.run(command)
        assert not r.earcons and not spoken(r) and town.world.heading == heading


def test_left_and_right_do_not_step_in_network_mode(town):
    """Left and Right only choose or turn (P5-T2e); Up and Down travel (P5-T2h, test_network_travel.py)."""
    _enter(town)
    lat, lon = town.world.lat, town.world.lon
    for command in ("move.east", "move.west"):
        town.run(command)
        assert (town.world.lat, town.world.lon) == (lat, lon)


def test_where_heading_says_network_mode(town):
    _enter(town)
    assert "Network mode." in spoken(town.run("where.heading"))[0]
