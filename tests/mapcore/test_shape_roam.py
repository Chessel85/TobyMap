"""Roaming in shape mode (P6-T45; TCH-5, TCH-1, AD-3, AD-10): a cursor moved about the screen by the arrow keys and
the number pad's digits, the map still; the scan's land tone or outside tone where it is, panned across and a little
higher towards the top; the cursor kept at its place on the ground when the view changes."""
import pytest

from mapcore.commands import registry
from mapcore.render import globe
from mapcore.session import MapSession
from mapcore.shape import roam, scan

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600
STEP = W / roam.STEPS


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


@pytest.fixture
def s(test_pack):
    session = MapSession(packs=[test_pack], saved_state=dict(KENT))
    session.start()
    session.map_size = (W, H)
    session.press("Ctrl+I")
    while session.shape.working:
        job = session.crossed_job()
        session.crossed_finish(job, session.crossed_search(job))
    r = session.run("panel.go", item="shape:listen:roam", group="shape_listen")
    assert spoken(r) == ["Roaming. The arrow keys, or the number pad with Num Lock on, move over the map."]
    yield session
    session.store.close()


def place_at(s, x, y):
    s.shape.roam = (x, y, s._shape_roam_view(), (W, H))


@pytest.mark.parametrize("key, across, down", [
    ("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1), ("Num 7", -1, -1), ("Num 8", 0, -1),
    ("Num 9", 1, -1), ("Num 4", -1, 0), ("Num 6", 1, 0), ("Num 1", -1, 1), ("Num 2", 0, 1), ("Num 3", 1, 1)])
def test_each_key_moves_the_cursor_its_own_way_and_the_map_stays_still(s, key, across, down):
    view = s._shape_roam_view()
    r = s.press(key)
    assert s._shape_roam_at() == pytest.approx((W / 2 + across * STEP, H / 2 + down * STEP))
    assert len(r.sweep) == 1 and r.sweep[0]["at_s"] == 0.0 and not spoken(r) and r.redraw
    assert s._shape_roam_view() == view


def test_land_and_outside_have_the_scans_sounds(s, monkeypatch):
    for land, sound in ((True, scan.LAND), (False, scan.OUTSIDE)):
        monkeypatch.setattr(s, "_shape_roam_on_land", lambda x, y, land=land: land)
        [note] = s.press("Space").sweep
        assert note["sound"] == sound and note["file"]["event"] == sound
        assert note["pitch"] == pytest.approx(1.0)   # half way down, the land tone as for a cell all land


def test_the_cursor_is_on_land_where_the_scan_hears_land(s):
    frame = s._shape_land_screen()
    rows = s._shape_rows()
    agreed = 0
    for number in range(1, rows + 1):
        row = s._shape_scan_row(number, frame)
        y = frame[1] + (number - 0.5) * (frame[3] - frame[1]) / rows
        for i, share in enumerate(row.share):
            if share in (0.0, 1.0):
                x = frame[0] + (i + 0.5) * (frame[2] - frame[0]) / len(row.share)
                assert s._shape_roam_on_land(x, y) == bool(share), (number, i)
                agreed += 1
    assert agreed > 100


def test_the_sound_is_panned_across_and_higher_towards_the_top(s):
    def heard(x, y):
        place_at(s, x, y)
        return s.press("Space").sweep[0]

    assert heard(0, H / 2)["pan"] < -0.9 and heard(W, H / 2)["pan"] > 0.9 and abs(heard(W / 2, H / 2)["pan"]) < 0.01
    assert roam.pitch(0.0) == scan.row_pitch(1, 20) and roam.pitch(1.0) == scan.row_pitch(20, 20)
    assert roam.pitch(0.0) > roam.pitch(0.5) > roam.pitch(1.0)


def test_the_side_of_the_screen_is_said_and_a_diagonal_move_slides_along_it(s):
    place_at(s, 0.0, H / 2)
    r = s.press("Left")
    assert spoken(r) == ["The left of the screen."] and not r.sweep
    assert s.press("Num 7").sweep and s._shape_roam_at() == pytest.approx((0.0, H / 2 - STEP))
    place_at(s, W / 2, H)
    assert spoken(s.press("Down")) == ["The bottom of the screen."]


def test_a_closer_scale_goes_in_where_the_cursor_is_and_keeps_its_place(s):
    place_at(s, W * 0.8, H * 0.2)
    before = s._shape_roam_ground()
    s.press("Page Down")
    assert (s.shape.grid_col, s.shape.grid_row) == (2, 0)
    x, y = s._shape_roam_at()
    assert 0 < x < W and 0 < y < H
    assert globe.from_screen(s._shape_roam_view(), W, H, x, y) == pytest.approx(before, abs=1e-6)
    s.press("Page Up")
    assert s._shape_roam_at() == pytest.approx((W * 0.8, H * 0.2), abs=0.5)
    s.press("End")
    x, y = s._shape_roam_at()
    assert 0 <= x <= W and 0 <= y <= H and s.press("Space").sweep


def test_the_next_grid_position_is_entered_at_the_side_you_left(s):
    s.press("Page Down")
    place_at(s, W, H / 2)
    s.press("Shift+Right")
    assert s._shape_roam_at()[0] < W * 0.1


def test_the_cursor_is_drawn(s):
    s.press("Num 9")
    x, y = s.scene(W, H)["network"]["junction"]
    assert (x, y) == pytest.approx((W / 2 + STEP, H / 2 - STEP), abs=0.5)
    s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    assert s.scene(W, H)["network"] is None


def test_the_scans_keys_say_roaming_is_chosen_and_the_digits_still_say_the_measures(s):
    for key in ("Enter", "Ctrl+Home", "W"):
        assert spoken(s.press(key)) == ["Roaming is chosen in the Listen group, not the raster scan."]
    assert spoken(s.press("1")) == [s.shape.described[0]["words"]]


def test_muted_it_says_so(s):
    s.settings.set("mute", True)
    r = s.press("Num 6")
    assert spoken(r) == ["Sound is muted, so roaming has nothing to play."] and not r.sweep


def test_without_roaming_the_number_pad_is_the_digits_as_before(s):
    s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    assert s.command_for_key("Num 3").name == "shape.measure_3"
    assert s.command_for_key("Left").name == "shape.steer_left"
    s.press("Ctrl+I")
    assert s.command_for_key("Num 3") is None and s.command_for_key("Left").name == "move.west"


@pytest.mark.parametrize("platform", ["desktop", "web"])
def test_the_key_map_for_the_shells_agrees_with_the_core(platform):
    table = registry.keymap(platform)
    assert table["shape_roam"]["Num 7"] == "shape.roam_pad_7" and table["shape"]["Num 7"] == "shape.measure_7"
    assert table["shape_roam"]["Left"] == "shape.roam_left" and table["shape_roam"]["7"] == "shape.measure_7"
    for region, keys in table.items():
        for key, name in keys.items():
            assert registry.command_for_key(platform, key, region).name == name, (region, key)


def test_the_key_describer_and_f1_have_roamings_keys(s):
    assert s._describe_key("Num 9") == "Number pad 9: Number pad: move the roaming cursor up and right"
    text = s.press("F1").dialog["text"]
    assert "Move the roaming cursor left" in text and "Steer left" not in text and "Say every measure" in text
