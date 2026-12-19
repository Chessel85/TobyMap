"""P on a road (P6-T22, DP315, INF-1, NAV-5).

In network mode on a road, railway or river, or outside it on the current feature when it is a line of the network
you are on, as after choosing a road and jumping to it, P says the line, the junction you are at if any, and the next
junction each way, nearest first, then where you are within the area as before (P6-T10).
"""
from types import SimpleNamespace

import pytest

from mapcore import network_mode
from mapcore.describe import say
from mapcore.session import MapSession

from tests.mapcore.test_network_motorways import _exit_five

ON_NORTH_AVENUE = (50.7935, -1.5189024)   # the network test pack: on North Avenue, north of the roundabout
AREA = "830 metres south of the centre of Hampshire. Nearest edge 410 metres south."


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def s(test_network_pack):
    session = MapSession(packs=[test_network_pack], saved_state={"lat": ON_NORTH_AVENUE[0], "lon": ON_NORTH_AVENUE[1],
                                                                 "zoom_m": 1000, "step_m": 50})
    session.start()
    yield session
    session.store.close()


def _choose_north_avenue(s):
    road = next(n.area for n in s.store.nearby(*ON_NORTH_AVENUE, 5, layers=["streets"])
                if n.area.name == "North Avenue")
    s.set_current_feature(road.id)


def test_the_approved_words():
    assert say("position.road", name="the M3") == "On the M3."
    assert say("position.road_at", junction="Junction 3") == "Junction 3, here."
    assert say("position.road_way", junction="Junction 3", distance="1.2 kilometres", direction="east") \
        == "Junction 3, 1.2 kilometres east."
    assert say("position.road_with_area", road="On the M3.", area="Outside Hampshire.") == "On the M3. Outside Hampshire."


def test_p_off_a_road_says_only_the_area(s):
    assert spoken(s.press("P")) == [AREA]


def test_p_in_network_mode_part_way_between_two_junctions(s):
    _choose_north_avenue(s)
    s.press("N")
    assert spoken(s.press("P")) == [
        "On North Avenue. Roundabout, 4 exits, 62 metres south. Dead end, 190 metres north. " + AREA]


def test_p_after_choosing_a_road_and_jumping_to_it_outside_network_mode(s):
    _choose_north_avenue(s)
    assert s.world.network is None
    assert spoken(s.press("P")) == [
        "On North Avenue. Roundabout, 4 exits, 62 metres south. Dead end, 190 metres north. " + AREA]


def test_p_at_a_junction_says_it_is_here_and_the_next_junction_along_the_road(s):
    _choose_north_avenue(s)
    s.press("N")
    s.press("Up")   # to the roundabout
    assert spoken(s.press("P")) == [
        "On North Avenue. Roundabout, 4 exits, here. Dead end, 250 metres north. "
        "890 metres south of the centre of Hampshire. Nearest edge 350 metres south."]


def test_p_at_a_dead_end(s):
    _choose_north_avenue(s)
    s.press("N")
    s.press("Up")
    s.press("Up")   # on along South Avenue to its end
    assert spoken(s.press("P")) == [
        "On South Avenue. Dead end, here. Roundabout, 4 exits, 250 metres north. "
        "1.1 kilometres south of the centre of Hampshire. Nearest edge 100 metres south."]


def test_p_on_a_motorway_says_its_numbered_junctions(s, monkeypatch):
    """The junctions are named as network mode names them (P5-T13e): by number and where the exit goes."""
    _choose_north_avenue(s)
    s.press("N")
    five, *_ = _exit_five()
    four, *_ = _exit_five(ref="4", to=("Chandler's Ford",))
    five.lat, five.lon = ON_NORTH_AVENUE[0], ON_NORTH_AVENUE[1] + 0.017    # about 1.2 km east
    four.lat, four.lon = ON_NORTH_AVENUE[0], ON_NORTH_AVENUE[1] - 0.042    # about 3 km west
    link = s.store.network.link(s.world.network.link)

    def ahead(_nets, _link, _along, forwards, _classes):
        return network_mode.Ahead(five, 1_200.0, link, True) if forwards \
            else network_mode.Ahead(four, 3_000.0, link, False)

    monkeypatch.setattr(network_mode, "ahead", ahead)
    said = spoken(s.press("P"))[0]
    assert said.startswith("On North Avenue. Junction 5, exit to Eastleigh and Southampton Airport, 1.2 kilometres "
                           "east. Junction 4, exit to Chandler's Ford, 3 kilometres west. ")


def test_a_road_number_takes_the(s, monkeypatch):
    _choose_north_avenue(s)
    road = s.current_feature
    monkeypatch.setattr(type(road), "name", property(lambda self: "M3"))
    assert spoken(s.press("P"))[0].startswith("On the M3. ")
