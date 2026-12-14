"""What you hear while driving (P5-T6c; NAV-14, ANN-3, SON-10, user experience description 5.6).

* Each move says what changed in the place, as after a step, and nothing where nothing changed. Each change is said
  at once, cutting off the one before, so speech never falls behind (ANN-3).
* A ding for each point of interest the drive passes within the passed nearby distance, found by a search in the
  background as Passed over's is, which puts the point into Passed over.
* With the beacon on, it swings round along each move as the road bends.

In stepping mode on the test pack from Kent, and in network mode on the made-up network town's pack, where Long Road
runs east past a zebra crossing, a point of the Stops layer, and Bend Lane bends north to Top Road.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

from tests.mapcore.test_driving import KENT, FakeClock, drive, spoken
from tests.mapcore.test_driving_network import _enter
from tests.mapcore.test_network_mode import TOWN


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def kent(test_pack, clock):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    yield s
    s.store.close()


@pytest.fixture
def town(test_network_pack, clock):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN), clock=clock)
    s.start()
    yield s
    s.store.close()


def _drive_searching(s, clock, searches: bool = True):
    """Drive until the drive stops, running each search for points of interest as the shell does, when the move
    asks for it, and the moves' responses and the dings heard, in order."""
    moves, dings = [], 0
    while s.drive_due() is not None:
        assert len(moves) < 60
        r = drive(s, clock, 1)[0]
        moves.append(r)
        while searches and r.background:
            r = s.crossed_now()
            dings += r.earcons.count("ding")
    return moves, dings


# Area changes (ANN-1, ANN-3) ---------------------------------------------------------


def test_a_move_says_what_changed_and_nothing_where_nothing_did(kent, clock):
    kent.press("Ctrl+Up")
    said = [spoken(r) for r in drive(kent, clock, 6)]
    assert ["North Atlantic Ocean"] in said and ["United Kingdom"] in said
    assert [] in said   # a move with no change only ticks
    for r in drive(kent, clock, 1) + [kent.run("drive.step")]:
        assert "tick" in r.earcons


def test_each_change_is_said_at_once_so_the_latest_cuts_the_one_before_off(kent, clock):
    kent.press("Ctrl+Up")
    for r in drive(kent, clock, 6):
        assert all(a["priority"] == "assertive" for a in r.announcements)


def test_with_the_place_said_after_every_step_a_drive_still_says_only_changes(kent, clock):
    kent.run("settings.set", field="say_place_always", value=True)
    kent.press("Ctrl+Up")
    said = [spoken(r) for r in drive(kent, clock, 6)]
    assert [] in said


def test_the_stop_says_only_stopped_when_the_place_was_said_during_the_drive(kent, clock):
    kent.press("Ctrl+Up")
    moves = drive(kent, clock, 6)
    assert not spoken(moves[-1])   # the last move changed nothing, so its place was said already
    assert spoken(kent.press("Up")) == ["Stopped."]


def test_a_network_drive_says_what_changed_too(town, clock):
    _enter(town, "Long Road")
    town.areas = []   # as if the place had not been said: the first move says it
    town.press("Ctrl+Up")
    first = drive(town, clock, 1)[0]
    assert spoken(first) and all(a["priority"] == "assertive" for a in first.announcements)
    assert not spoken(drive(town, clock, 1)[0])


# The ding (NAV-14, ANN-2) --------------------------------------------------------------


def test_passing_a_point_of_interest_dings_once_and_puts_it_in_passed_over(town, clock):
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    moves, dings = [], 0
    while town.drive_due() is not None and not dings:
        r = drive(town, clock, 1)[0]
        moves.append(r)
        if r.background:
            dings += town.crossed_now().earcons.count("ding")
    assert dings == 1 and town.drive_due() is not None   # heard during the drive
    assert [c.area.name for c in town.crossed if c.kind == "passed"] == ["Crossing"]
    rest, more = _drive_searching(town, clock)
    assert more == 0   # dinged for once only
    final = town.crossed_now()
    assert "ding" not in final.earcons   # the search after the drive does not ding for it again
    assert "Crossing" in [c.area.name for c in town.crossed]


def test_a_slow_search_loses_no_point_the_path_driven_meanwhile_is_searched_next(town, clock):
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    first = drive(town, clock, 1)[0]
    assert first.background
    job = town.crossed_job()   # the shell takes it; it is slow, and the drive goes on
    later = drive(town, clock, 10)
    assert not any(r.background for r in later)   # one search at a time
    r = town.crossed_finish(job, town.crossed_search(job))
    assert r.background   # the path driven meanwhile, at once
    dings = 0
    while r.background:
        r = town.crossed_now()
        dings += r.earcons.count("ding")
    assert dings == 1


def test_points_passed_but_not_yet_dinged_ding_when_the_drive_stops(town, clock):
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    moves, _ = _drive_searching(town, clock, searches=False)
    assert moves[0].background
    final = town.crossed_now()   # the search after the drive, wanted for the ding though Passed over is closed
    assert final.earcons.count("ding") == 1


def test_with_the_ding_switched_off_nothing_is_searched_while_driving(town, clock):
    town.run("settings.set", field="earcon_on_ding", value=False)
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    moves, dings = _drive_searching(town, clock)
    assert dings == 0
    assert not any(r.background for r in moves[:-1])


def test_a_drive_empties_the_last_moves_passed_over(town, clock):
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    _drive_searching(town, clock)
    town.crossed_now()
    assert town.crossed
    town.press("Ctrl+Up")   # at the end of Long Road there is no way on, or a new drive begins
    if town.drive_due() is not None:
        assert town.crossed == []


# The beacon's swing (SON-10) ---------------------------------------------------------------


def _beacon_on(s):
    s.run("settings.set", field="beacon_on", value=True)


def test_the_beacon_swings_as_the_road_bends(town, clock):
    _beacon_on(town)
    _enter(town, "Bend Lane")
    town.press("Ctrl+Up")
    swings = [r.turn for r in _drive_searching(town, clock)[0] if r.turn is not None]
    assert swings
    turn = swings[0]
    pans = {round(f["placed"]["relative_deg"], 1) for f in turn["frames"]}
    assert len(pans) > 1   # the beacon moves during the move
    assert turn["seconds"] == pytest.approx(0.5)   # over the time until the next move, at 2 steps a second
    assert turn["frames"][0]["at_s"] == 0 and turn["frames"][-1]["at_s"] == pytest.approx(0.5)


def test_on_a_straight_road_the_beacon_does_not_swing(town, clock):
    _beacon_on(town)
    _enter(town, "Long Road")
    town.press("Ctrl+Up")
    moves = drive(town, clock, 3)
    assert all(r.turn is None for r in moves) and all(r.beacon["placed"] is not None for r in moves)


def test_with_the_beacon_off_nothing_swings(town, clock):
    _enter(town, "Bend Lane")
    town.press("Ctrl+Up")
    assert all(r.turn is None for r in _drive_searching(town, clock)[0])
