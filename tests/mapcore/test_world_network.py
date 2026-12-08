"""Where you are in network mode, in the world model (P5-T2b; NAV-5, NAV-12; architecture 7.7)."""
from pathlib import Path

import pytest
import yaml

from mapcore.store.network import JunctionId, LinkId
from mapcore.world import WorldState
from mapcore.world.network import NetworkState, Way, same_link

DEFAULTS = yaml.safe_load((Path(__file__).parents[2] / "mapcore" / "defaults.yaml").read_text("utf-8"))
J = JunctionId(0, "roads", 7, 100, 200)
L = LinkId(0, "roads", 3, 100, 200)
L_OTHER_RECORD = LinkId(0, "roads", 3, 101, 200)   # the same link, read from its other end's record


def world(orientation="cardinal", heading=90.0, mode="stepping"):
    w = WorldState.from_defaults(DEFAULTS)
    w.set_orientation(orientation)
    w.heading, w.movement_mode = heading, mode
    return w


def test_a_link_read_from_either_end_is_the_same_link():
    assert same_link(L, L_OTHER_RECORD) and not same_link(L, LinkId(0, "roads", 4, 100, 200))
    assert not same_link(L, LinkId(1, "roads", 3, 100, 200)) and not same_link(L, None) and same_link(None, None)
    assert Way(L, True).same(Way(L_OTHER_RECORD, True))
    assert not Way(L, True).same(Way(L, False))   # a loop's two ends are two ways out


def test_at_a_junction_or_on_a_link_never_both():
    with pytest.raises(ValueError):
        NetworkState("roads", "free")
    with pytest.raises(ValueError):
        NetworkState("roads", "free", junction=J, link=L)
    s = NetworkState("roads", "free", junction=J, arrival=400.0, came=Way(L, False), chosen=Way(L, True))
    assert s.at_junction
    s.on(L, 120.5, towards_end=False, arrival=10.0)
    assert not s.at_junction and s.junction is None and (s.along_m, s.towards_end) == (120.5, False)
    assert s.came is None and s.chosen is None   # part way along there is no choice
    s.at(J, 370.0, came=Way(L, False))
    assert s.at_junction and s.link is None and s.arrival == 10.0 and s.came == Way(L, False)


def test_a_copy_is_its_own():
    s = NetworkState("roads", "free", junction=J)
    c = s.copy()
    s.on(L, 5.0, True, 0.0)
    assert c.at_junction and c.junction == J


@pytest.mark.parametrize("orientation, heading, after", [
    ("north-fixed", 0.0, 0.0), ("cardinal", 90.0, 270.0), ("free", 33.0, 250.0)])
def test_entering_faces_freely_and_leaving_puts_the_orientation_back(orientation, heading, after):
    w = world(orientation, heading)
    w.enter_network(NetworkState("roads", "", junction=J), 250.0)
    assert (w.movement_mode, w.orientation, w.heading) == ("network", "free", 250.0)
    assert w.network.orientation_before == orientation and w.network.mode_before == "stepping"
    assert w.leave_network()
    assert (w.movement_mode, w.orientation, w.network) == ("stepping", orientation, None)
    assert w.heading == after   # cardinal: the nearest to 250; free goes on facing the way you do (5.5)
    assert not w.leave_network()


def test_entering_again_keeps_what_was_kept():
    w = world("cardinal", 180.0, "hierarchy")
    w.enter_network(NetworkState("roads", "", junction=J), 10.0)
    w.enter_network(NetworkState("roads", "", link=L, along_m=4.0), 20.0)   # another line of the same network
    assert w.network.orientation_before == "cardinal" and w.network.mode_before == "hierarchy"
    w.leave_network()
    assert (w.movement_mode, w.orientation, w.heading) == ("hierarchy", "cardinal", 0.0)   # 20 is nearest north


def test_network_mode_is_not_saved_but_what_it_puts_back_is():
    w = world("cardinal", 90.0)
    w.enter_network(NetworkState("roads", "", junction=J), 200.0)
    saved = w.to_dict()
    assert saved["orientation"] == "cardinal" and saved["movement_mode"] == "stepping"
    again = world("north-fixed", 0.0)
    again.restore(saved)
    assert again.network is None and again.movement_mode == "stepping" and again.heading == 180.0
    again.restore(dict(saved, movement_mode="network"))   # never written, but never restored as network mode
    assert again.movement_mode == "stepping"


@pytest.mark.parametrize("orientation, expected", [("north-fixed", 0.0), ("cardinal", 270.0), ("free", 280.0)])
def test_a_kept_facing_comes_back_within_the_orientation(orientation, expected):
    w = world(orientation, 0.0)
    w.face_again(280.0)
    assert w.heading == expected and w.orientation == orientation
