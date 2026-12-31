"""The number pad's digits on the map, with Num Lock on: eight directions in north-fixed (P6-T108; NAV-1)."""
import pytest

from mapcore.geo import geodesy
from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def now():
    return [100.0]


@pytest.fixture
def s(test_pack, now):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT), clock=lambda: now[0])
    s.start()
    yield s
    s.store.close()


def place(s):
    return s.world.lat, s.world.lon


@pytest.mark.parametrize("digit, bearing", [(7, 315), (8, 0), (9, 45), (4, 270), (6, 90), (1, 225), (2, 180), (3, 135)])
def test_each_digit_steps_its_own_way_by_the_step_size(s, digit, bearing):
    before = place(s)
    s.press(f"Num {digit}")
    assert geodesy.distance_m(*before, *place(s)) == pytest.approx(25000, rel=1e-3)
    off = (geodesy.bearing_deg(*before, *place(s)) - bearing + 180) % 360 - 180
    assert abs(off) < 0.3
    assert s.world.heading == 0   # north-fixed still faces north


def test_5_does_nothing(s):
    before = place(s)
    assert s.press("Num 5") is None and place(s) == before


@pytest.mark.parametrize("there, back", [(7, 3), (9, 1)])
def test_a_diagonal_and_its_opposite_come_back(s, there, back):
    s.press(f"Num {there}")
    s.press(f"Num {back}")
    assert place(s) == pytest.approx((51.2, 1.2), abs=1e-7)


def test_a_held_corner_goes_on_stepping_and_is_described_on_release(s, now):
    s.press("Num 7")
    first = place(s)
    now[0] += s.hold_due()
    assert s.hold_info()["left"] > 0
    r = s.run("move.pad_7", held=True, repeat=True)
    assert "tick" in r.earcons and not spoken(r)
    assert s.world.lat > first[0] and s.world.lon < first[1]
    s.release()
    assert s.hold_due() is None


def test_facing_the_corners_do_nothing_and_the_others_are_the_arrows(s):
    s.world.set_orientation("cardinal")
    before = place(s)
    for digit in (7, 9, 1, 3):
        r = s.press(f"Num {digit}")
        assert place(s) == before and not spoken(r) and not r.earcons and s.hold_due() is None
    s.press("Num 6")
    assert s.world.heading == 90 and place(s) == before
    s.press("Num 8")
    assert s.world.lon > before[1]


def test_in_hierarchy_mode_the_corners_do_nothing(s):
    s.press("M")
    before = place(s)
    r = s.press("Num 9")
    assert place(s) == before and not spoken(r) and not r.earcons


def test_driving_goes_on_the_way_of_the_last_corner_and_any_digit_stops_it(s):
    s.press("Num 7")
    s.release()
    assert spoken(s.press("Ctrl+Up")) == ["Driving north-west, 2 steps a second."]
    before = place(s)
    s.run("drive.step")
    assert s.world.lat > before[0] and s.world.lon < before[1]
    at = place(s)
    assert spoken(s.press("Num 3"))[0].startswith("Stopped.")
    assert s.driving is None and place(s) == at


def test_the_key_describer_says_the_digits(s):
    assert s._describe_key("Num 9") == "Number pad 9: Number pad: step north-east in north-fixed"


def test_a_diagonal_is_blocked_at_a_pole_and_crosses_the_180_degree_line():
    assert geodesy.step_diagonal(89.9, 0.0, 45.0, 100_000) is None
    assert geodesy.step_diagonal(90.0, 0.0, 225.0, 1000) is None
    move = geodesy.step_diagonal(-17.0, 179.9, 45.0, 100_000)
    assert move.lon < 0 and move.path[-1][1] > 180


@pytest.mark.parametrize("lat, heading", [(0.0, 45.0), (60.0, 315.0), (-70.0, 135.0)])
def test_a_long_diagonal_keeps_its_length_and_its_path_points_close(lat, heading):
    move = geodesy.step_diagonal(lat, 0.0, heading, 1_000_000)
    gaps = [geodesy.distance_m(*a, *b) for a, b in zip(move.path, move.path[1:])]
    assert sum(gaps) == pytest.approx(1_000_000, rel=1e-3) and max(gaps) <= geodesy.PATH_SPACING_M
