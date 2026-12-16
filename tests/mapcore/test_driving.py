"""Driving in stepping mode (P5-T6a; NAV-14, ANN-3, UX 5.6): Ctrl+Up starts, any movement key stops, Ctrl+Page Up
and Ctrl+Page Down change the speed in steps a second. The shell's clock sends drive.step when drive_due() says."""
import copy

import pytest

from mapcore.session import DRIVE_SPEEDS, MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def session(test_pack, clock):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock)
    s.start()
    yield s
    s.store.close()


def drive(s, clock, moves: int) -> list:
    """Make `moves` drive steps at the times drive_due() gives, as the shell's clock does."""
    out = []
    for _ in range(moves):
        due = s.drive_due()
        assert due is not None
        clock.now += due
        out.append(s.run("drive.step"))
    return out


def test_ctrl_up_starts_driving_and_says_the_way_and_the_speed(session):
    assert session.drive_due() is None
    r = session.press("Ctrl+Up")
    assert spoken(r) == ["Driving north, 2 steps a second."]
    assert session.drive_due() == pytest.approx(0.5)   # the first move one interval later


def test_in_north_fixed_driving_goes_the_way_of_the_last_arrow_key(session, clock):
    session.press("Left")
    lon = session.world.lon
    assert spoken(session.press("Ctrl+Up")) == ["Driving west, 2 steps a second."]
    lat = session.world.lat
    drive(session, clock, 3)
    assert session.world.lon < lon - 0.9 and session.world.lat == pytest.approx(lat)


def test_each_move_ticks_and_keeps_the_beat(session, clock):
    session.press("Ctrl+Up")
    times, moves = [], drive(session, clock, 4)
    for r in moves:   # what each move says, only what changed, is tests/mapcore/test_driving_hearing.py's (P5-T6c)
        assert "tick" in r.earcons
    clock.now += 0.6   # a late clock keeps to the beat: the next is still due on it
    session.run("drive.step")
    assert session.drive_due() == pytest.approx(0.4)
    clock.now += 5.0   # very late: the next is half an interval from now, never two moves at once
    session.run("drive.step")
    assert session.drive_due() == pytest.approx(0.25)


def test_in_free_facing_driving_goes_ahead_along_a_great_circle(session, clock):
    session.run("bearing.set", text="45")
    probe = copy.deepcopy(session.world)
    assert spoken(session.press("Ctrl+Up")) == ["Driving ahead, 2 steps a second."]
    drive(session, clock, 4)
    for _ in range(4):
        probe.forward(1)
    assert (session.world.lat, session.world.lon) == pytest.approx((probe.lat, probe.lon))
    assert session.world.heading == pytest.approx(probe.heading) and session.world.heading != 45.0   # it bends


def test_a_movement_key_only_stops_and_the_place_is_said(session, clock):
    session.press("Ctrl+Up")
    drive(session, clock, 4)   # to land, in the United Kingdom
    lat = session.world.lat
    session.areas = []   # as if the place had changed since it was last said, as each move says changes (P5-T6c)
    r = session.press("Down")
    assert spoken(r)[0].startswith("Stopped. ") and len(spoken(r)) == 1   # one announcement, so nothing is cut off
    assert "tick" not in r.earcons and r.redraw
    assert session.world.lat == lat and session.drive_due() is None   # Down did not step
    assert session.run("drive.step").announcements == []   # a late move from the clock does nothing


@pytest.mark.parametrize("key", ["Up", "Right", "Shift+Left", "Ctrl+Right"])
def test_any_movement_key_stops(session, key):
    session.press("Ctrl+Up")
    assert spoken(session.press(key)) == ["Stopped."]
    assert session.drive_due() is None


def test_ctrl_up_while_driving_changes_nothing_and_says_nothing(session, clock):
    """P5-T13y: pressed again while driving, Ctrl+Up neither stops the drive nor starts it again, so pressing it ten
    times in a second leaves the clicks as even as they were."""
    session.press("Ctrl+Up")
    times = []
    for k in range(40):   # 20 seconds at 2 steps a second, Ctrl+Up ten times in the second second
        if 2 <= k < 4:
            for _ in range(5):
                r = session.press("Ctrl+Up")
                assert r.announcements == [] and r.earcons == [] and not r.redraw
                clock.now += 0.1 * min(1.0, session.drive_due() / 0.5)
        clock.now += session.drive_due()
        times.append(clock.now)
        assert "tick" in session.run("drive.step").earcons
    gaps = {round(b - a, 9) for a, b in zip(times, times[1:])}
    assert gaps == {0.5}


def test_scale_and_step_keys_do_not_stop_the_drive(session):
    session.press("Ctrl+Up")
    session.press("Page Up")
    session.press("Shift+Page Down")
    assert session.drive_due() is not None


def test_a_jump_ends_the_drive_and_says_only_where_it_went(session, clock):
    session.press("Ctrl+Up")
    drive(session, clock, 2)
    r = session.run("goto.set", text="51.5, -0.1")
    assert session.drive_due() is None
    assert not any(t.startswith("Stopped") for t in spoken(r))


def test_a_new_orientation_ends_the_drive(session):
    session.press("Ctrl+Up")
    session.press("O")
    assert session.drive_due() is None


def test_a_drive_is_one_place_in_the_location_history(session, clock):
    start = (session.world.lat, session.world.lon)
    session.press("Ctrl+Up")
    drive(session, clock, 4)
    session.press("Up")
    session.run("history.back")
    assert (session.world.lat, session.world.lon) == pytest.approx(start)


def test_blocked_at_a_pole_the_drive_stops(test_pack, clock):
    s = MapSession(packs=[test_pack], saved_state={"lat": 89.9, "lon": 0.0, "zoom_m": 25000, "step_m": 25000},
                   clock=clock)
    s.start()
    s.press("Ctrl+Up")
    r = drive(s, clock, 1)[0]
    assert "blocked" in r.earcons and spoken(r) == ["Stopped."]
    assert s.drive_due() is None


def test_ctrl_page_up_and_down_change_the_speed_in_steps_a_second(session, clock):
    assert spoken(session.press("Ctrl+Page Up")) == ["3 steps a second."]
    assert session.settings["drive_speed"] == 3
    session.press("Ctrl+Page Down")
    session.press("Ctrl+Page Down")
    assert spoken(session.press("Ctrl+Page Down")) == ["1 step a second."]
    assert spoken(session.press("Ctrl+Page Down")) == ["0.5 steps a second."]
    assert spoken(session.press("Ctrl+Page Down")) == ["Slowest speed, 0.5 steps a second."]
    for _ in DRIVE_SPEEDS:
        session.press("Ctrl+Page Up")
    assert spoken(session.press("Ctrl+Page Up")) == ["Fastest speed, 20 steps a second."]


def test_a_speed_between_the_listed_ones_goes_to_the_next(session):
    session.run("settings.set", field="drive_speed", value=2.5)
    assert spoken(session.press("Ctrl+Page Up")) == ["3 steps a second."]
    session.run("settings.set", field="drive_speed", value=2.5)
    assert spoken(session.press("Ctrl+Page Down")) == ["2 steps a second."]


def test_a_new_speed_reaches_the_clicks_at_the_next_click_never_sooner(session, clock):
    """P5-T13y: the next move comes when it was due at the old speed, and the moves after it at the new one, so the
    clicks stay even however quickly Ctrl+Page Up and Ctrl+Page Down are pressed."""
    session.press("Ctrl+Up")   # due in 0.5 s
    for _ in range(5):
        session.press("Ctrl+Page Up")   # 8 steps a second
    assert session.drive_due() == pytest.approx(0.5)
    clock.now += session.drive_due()
    session.run("drive.step")
    assert session.drive_due() == pytest.approx(0.125)
    times = [clock.now]
    for k in range(10):   # ten presses in about a second, slower and faster in turn
        session.press("Ctrl+Page Down" if k % 2 == 0 else "Ctrl+Page Up")
        clock.now += session.drive_due()
        times.append(clock.now)
        session.run("drive.step")
    gaps = [round(b - a, 6) for a, b in zip(times, times[1:])]
    assert gaps == [0.125 if k % 2 == 0 else round(1 / 6, 6) for k in range(10)]   # each the speed before it
    assert spoken(session.press("Down")) == ["Stopped."]


def test_no_driving_in_hierarchy_mode(session):
    session.press("M")
    r = session.press("Ctrl+Up")
    assert spoken(r) == ["No driving in hierarchy mode."] and "blocked" in r.earcons
    assert session.drive_due() is None


@pytest.mark.parametrize("system, start, faster, slower", [("windows", "Ctrl+Up", "Alt+Page Up", "Alt+Page Down"),
                                                             ("mac", "Cmd+Up", "Alt+Page Up", "Alt+Page Down")])
def test_driving_in_the_web_version_has_its_keys(test_pack, clock, system, start, faster, slower):
    """P5-T6d: the browsers keep Ctrl+Page Up and Ctrl+Page Down for their tabs, so the speed is Alt with Page Up and
    Page Down there (docs/plan/p5-t0e-keys.md); Ctrl+Up starts, as on the desktop. drive.step has no key: the page
    sends it when the worker is free."""
    from mapcore.commands import registry

    web = {c.name for c in registry.for_platform("web")}
    assert {"drive.start", "drive.faster", "drive.slower", "drive.step"} <= web
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=clock, platform="web", system=system)
    s.start()
    try:
        assert spoken(s.press(start)) == ["Driving north, 2 steps a second."]
        assert spoken(s.press(faster)) == ["3 steps a second."]
        assert spoken(s.press(slower)) == ["2 steps a second."]
        assert s.drive_due() == pytest.approx(0.5)   # the next move when it was due; the new speed after it (P5-T13y)
        clock.now += 0.5
        before = s.world.lat
        assert "tick" in s.run("drive.step").earcons and s.world.lat > before
    finally:
        s.store.close()
