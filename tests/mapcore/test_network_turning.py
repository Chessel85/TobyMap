"""Turning in network mode (P5-T2i; NAV-5, SON-10, SON-2; architecture 7.7; user experience description 5.5).

Choosing a link with Left or Right, or turning round part way along one, turns you over the turn time, a setting in
the Network tab, 0.25 seconds at first, the same for any angle. The core faces the new way at once, so a key pressed
during the turn finishes it, and speech never waits for it; the response carries the beacon placed every
TURN_FRAME_S from the way you faced to the way you face now, for the shell's player to move through.

On the made-up network town's west test pack, at the junction of Ash, Beech and Cedar Road: Beech Road leaves at
45 degrees, Cedar Road at 135, Ash Road at 270.
"""
from __future__ import annotations

import pytest

from mapcore.session import TURN_FRAME_S

from tests.mapcore.test_network_choices import _at_ash_beech_cedar, town  # noqa: F401  (the fixture)
from tests.mapcore.test_network_mode import _link, _on, spoken


@pytest.fixture
def beacon_town(town):
    town.settings.set("beacon_on", True)
    return town


def _facings(turn):
    """The way each frame faces: the beacon comes from the North Pole, so its direction is north less the facing."""
    return [(360.0 - f["placed"]["relative_deg"]) % 360.0 for f in turn["frames"]]


def test_right_turns_over_the_turn_time(beacon_town):
    s = beacon_town
    _at_ash_beech_cedar(s)                     # facing Beech Road, 45 degrees
    r = s.run("move.east")                     # to Cedar Road, 135 degrees: 90 clockwise
    assert spoken(r) == ["Right, Cedar Road, 280 metres, to a dead end."]   # said at once, as before
    assert s.world.heading == pytest.approx(135, abs=1)                     # the core faces it at once
    turn = r.turn
    assert turn["seconds"] == 0.25
    assert len(turn["frames"]) == round(0.25 / TURN_FRAME_S) + 1
    assert [f["at_s"] for f in turn["frames"]][0] == 0 and turn["frames"][-1]["at_s"] == 0.25
    facings = _facings(turn)
    assert facings[0] == pytest.approx(45, abs=1) and facings[-1] == pytest.approx(135, abs=1)
    steps = [(b - a) % 360 for a, b in zip(facings, facings[1:])]
    assert all(x == pytest.approx(9, abs=0.2) for x in steps)                 # evenly, clockwise
    assert turn["frames"][-1]["placed"] == r.beacon["placed"]                 # it ends where the beacon is


def test_the_same_time_for_any_angle_the_shorter_way_round(beacon_town):
    s = beacon_town
    _at_ash_beech_cedar(s)
    s.run("move.east")                         # Cedar Road, 135
    r = s.run("move.east")                     # Ash Road, 270: 135 clockwise
    assert r.turn["seconds"] == 0.25
    r = s.run("move.east")                     # Beech Road, 45: 135 clockwise, the shorter way
    facings = _facings(r.turn)
    assert facings[0] == pytest.approx(270, abs=1) and facings[-1] == pytest.approx(45, abs=1)
    assert (facings[1] - facings[0]) % 360 == pytest.approx(13.5, abs=0.2)
    r = s.run("move.west")                     # back to Ash Road anticlockwise
    facings = _facings(r.turn)
    assert (facings[0] - facings[1]) % 360 == pytest.approx(13.5, abs=0.2)


def test_turning_round_part_way_goes_the_way_of_the_key(beacon_town):
    s = beacon_town
    link = _link(s, "Beech Road")
    _on(s, link, 100)
    s.run("network.toggle")
    start = s.world.heading
    r = s.run("move.east")                     # right round: clockwise
    facings = _facings(r.turn)
    assert (facings[1] - start) % 360 == pytest.approx(18, abs=0.5)
    assert facings[-1] == pytest.approx((start + 180) % 360, abs=1)
    r = s.run("move.west")                     # and back again anticlockwise
    facings = _facings(r.turn)
    assert (facings[0] - facings[1]) % 360 == pytest.approx(18, abs=0.5)


def test_the_turn_time_is_a_setting(beacon_town):
    s = beacon_town
    s.settings.set("network_turn_s", 0.5)
    _at_ash_beech_cedar(s)
    r = s.run("move.east")
    assert r.turn["seconds"] == 0.5 and len(r.turn["frames"]) == round(0.5 / TURN_FRAME_S) + 1
    s.settings.set("network_turn_s", 0)
    r = s.run("move.east")
    assert r.turn is None and s.world.heading == pytest.approx(270, abs=1)   # at once


def test_no_turn_without_the_beacon_or_when_nothing_turns(town):
    _at_ash_beech_cedar(town)
    assert town.run("move.east").turn is None          # the beacon is off: nothing to move
    town.settings.set("beacon_on", True)
    assert town.run("where.am_i").turn is None        # nothing turned
    town.settings.set("mute", True)
    assert town.run("move.east").turn is None          # muted: the beacon is silent


def test_a_key_during_a_turn_finishes_it(beacon_town):
    """The next response has the beacon where you now face and no turn, so the shell's player stops turning."""
    s = beacon_town
    _at_ash_beech_cedar(s)
    turning = s.run("move.east")
    nxt = s.run("where.am_i")
    assert nxt.turn is None and nxt.beacon["placed"] == turning.turn["frames"][-1]["placed"]
    assert s._turning is None


def test_joined_keys_keep_only_the_last_turn(beacon_town):
    """Keys that came faster than they were answered (ANN-3): a turn then Where am I is no turn; two turns, the
    last."""
    s = beacon_town
    _at_ash_beech_cedar(s)
    assert s.run_many([("move.east", {}), ("where.am_i", {})]).turn is None
    r = s.run_many([("move.east", {}), ("move.east", {})])
    assert r.turn is not None and r.turn["frames"][-1]["placed"] == r.beacon["placed"]


def test_the_turn_goes_to_the_shells(beacon_town):
    s = beacon_town
    _at_ash_beech_cedar(s)
    d = s.run("move.east").to_dict()
    assert d["turn"]["frames"][0]["placed"]["sound"] == "beacon"


def test_the_turn_time_is_in_the_network_tab_at_a_quarter_of_a_second(town):
    assert town.settings["network_turn_s"] == 0.25
    tab = next(t for t in town.settings_schema()["tabs"] if t["id"] == "network")
    assert "network_turn_s" in [f["id"] for f in tab["fields"]]
