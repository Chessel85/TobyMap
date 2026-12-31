"""Roaming in shape mode (P6-T45, P6-T46; TCH-5, TCH-1, AD-3, AD-10): a cursor moved about the raster scan's cells by
the arrow keys and the number pad's digits, the map still; each cell heard as the scan plays it, or as the settings say;
a beep for each move, or a pulse that quickens near an edge; the cursor kept at its place when the view changes."""
import pytest

from mapcore.commands import registry
from mapcore.session import MapSession
from mapcore.shape import roam, scan

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600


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


def cell(s):
    return s._shape_roam_cell()


def ground_xy(s, ground):
    return s._shape_roam_screen(s._shape_roam_view(), ground)


def set_to(s, setting, value):
    return s.run("shape.drive_set_apply", values={setting: value})


def test_it_starts_at_the_top_left_and_each_move_is_a_scan_cell(s):
    assert (roam.S.SAMPLES % 3, s._shape_rows() % 3) == (0, 0)
    assert cell(s) == (0, 0)
    x0, y0, x1, y1 = s.shape.frame(W, H)
    s.press("Right")
    x, y = ground_xy(s, s._shape_roam_ground())
    assert (x, y) == pytest.approx((x0 + 1.5 * (x1 - x0) / scan.SAMPLES, y0 + 0.5 * (y1 - y0) / s._shape_rows()), abs=0.01)


@pytest.mark.parametrize("key, across, down", [
    ("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1), ("Num 7", -1, -1), ("Num 8", 0, -1),
    ("Num 9", 1, -1), ("Num 4", -1, 0), ("Num 6", 1, 0), ("Num 1", -1, 1), ("Num 2", 0, 1), ("Num 3", 1, 1)])
def test_each_key_moves_the_cursor_its_own_way_and_the_map_stays_still(s, key, across, down):
    s._shape_roam_put(10, 10)
    view = s._shape_roam_view()
    r = s.press(key)
    assert cell(s) == (10 + across, 10 + down)
    assert len(r.sweep) == 1 and r.sweep[0]["at_s"] == 0.0 and not spoken(r) and r.redraw
    assert s._shape_roam_view() == view


def test_every_cell_sounds_as_the_raster_scan_plays_it(s):
    """The same cells and the same sounds, at the scale on arrival and closer in."""
    for _ in range(2):
        for number in (1, 8, 15, s._shape_rows()):
            row = s._shape_scan_row(number)
            notes = [n for n in s._shape_notes([row], 1.0, 0.0) if n["sound"] != scan.EDGE]
            for col in range(0, scan.SAMPLES, 4):
                s._shape_roam_put(col, number - 1)
                [note] = s.press("Space").sweep
                assert note["sound"] == notes[col]["sound"], (number, col)
                assert note["pitch"] == pytest.approx(notes[col]["pitch"], rel=0.01)
                assert note["pan"] == pytest.approx(notes[col]["pan"], abs=1e-4)
        s.press("Page Down")


def test_the_land_reaches_every_side_of_the_cells(s):
    """The PO went round the outside of Chad and met no land: the cells cover the land's box, not the window."""
    s.map_resized(2 * W, H)
    rows = [s._shape_scan_row(n).inside for n in range(1, s._shape_rows() + 1)]
    assert rows[0].any() and rows[-1].any() and any(r[0] for r in rows) and any(r[-1] for r in rows)


def test_a_cell_is_3_by_3_cells_one_step_closer_in(s):
    s._shape_roam_put(20, 12)
    before = s._shape_roam_ground()
    share = s._shape_roam_share(20, 12)
    s.press("Page Down")
    s.shape.fine[(s.shape.level, s.shape.grid_col, s.shape.grid_row)] = s._shape_land()   # the same outline as before
    assert (s.shape.grid_col, s.shape.grid_row) == (20 // 11, 12 // 7)
    col, row = cell(s)
    assert (col, row) == (20 % 11 * 3 + 1, 12 % 7 * 3 + 1)
    shares = [s._shape_roam_share(col + i, row + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    assert sum(shares) / 9 == pytest.approx(share, abs=0.03)
    assert s._shape_roam_ground() == before


def test_the_sound_is_a_choice_of_the_point_the_cell_or_how_much_is_land(s, monkeypatch):
    monkeypatch.setattr(s, "_shape_roam_share", lambda col, row: s.share)
    monkeypatch.setattr(s, "_shape_roam_on_land", lambda: s.on_land)
    s._shape_roam_put(5, s._shape_rows() // 2)

    def heard(share, on_land):
        s.share, s.on_land = share, on_land
        return [(n["sound"], round(n["pitch"], 3)) for n in s.press("Space").sweep]

    assert s.settings["shape_roam_heard"] == "share"
    assert heard(1.0, True) == [(scan.LAND, 1.0)] and heard(0.0, False) == [(scan.OUTSIDE, 1.0)]
    assert heard(0.5, False) == [(scan.LAND, round(scan.pitch_of(0.5), 3))]
    r = set_to(s, "shape_roam_heard", "point")
    assert spoken(r) == ["What you hear: land at the middle of the cell."]
    assert heard(0.5, True) == [(scan.LAND, 1.0)] and heard(0.5, False) == [(scan.OUTSIDE, 1.0)]
    set_to(s, "shape_roam_heard", "cell")
    assert heard(0.01, False) == [(scan.LAND, 1.0)] and heard(0.0, False) == [(scan.OUTSIDE, 1.0)]


@pytest.mark.parametrize("heard", ["point", "cell"])
def test_off_the_land_a_beep_and_the_pulse_play_the_low_tone(s, monkeypatch, heard):
    monkeypatch.setattr(s, "_shape_roam_share", lambda col, row: 0.0)
    monkeypatch.setattr(s, "_shape_roam_on_land", lambda: False)
    set_to(s, "shape_roam_heard", heard)
    assert [n["sound"] for n in s.press("Right").sweep] == [scan.OUTSIDE]
    set_to(s, "shape_roam_sound", "pulse")
    assert s.press("Right").beacon["placed"]["sound"] == scan.OUTSIDE


def test_a_held_key_waits_a_little_then_repeats_at_its_own_rate(s):
    """P6-T47, P6-T48: a fifth of a second from the press to the first repeat, then 12 moves a second."""
    now = [100.0]
    s.clock = lambda: now[0]
    s.press("Right")
    assert s.hold_due() == pytest.approx(0.2)
    info = s.hold_info()
    assert (info["delay_ms"], info["every_ms"]) == pytest.approx((200, 1000 / 12)) and info["unlimited"] and not info["tick"]
    for n in range(2, 5):
        now[0] += s.hold_due()
        assert s.run("shape.roam_right", held=True, repeat=True).sweep and cell(s) == (n, 0)
        assert s.hold_due() == pytest.approx(1 / 12)
    s.release()
    assert s.hold_due() is None and s.hold_info() is None and cell(s) == (4, 0)
    s.settings.set("shape_roam_speed", 2)
    s.press("Num 3")
    assert s.hold_due() == pytest.approx(1 / 2)   # never shorter than one move
    s.release()
    s.settings.set("mute", True)
    assert spoken(s.press("Right")) and s.hold_due() is None   # said once


def test_at_a_side_the_blocked_sound_plays_once_for_each_press_and_a_diagonal_move_slides_along_it(s):
    s._shape_roam_put(0, 10)
    r = s.press("Left")
    assert not spoken(r) and cell(s) == (0, 10)
    [note] = r.sweep   # P6-T50
    assert note["sound"] == "blocked" and note["pan"] < 0 and note["at_s"] == 0.0
    r = s.run("shape.roam_left", held=True, repeat=True)   # still held: once is enough, and it is not cut off
    assert r.sweep is None
    assert [n["sound"] for n in s.press("Num 7").sweep] != ["blocked"] and cell(s) == (0, 9)
    s._shape_roam_put(3, s._shape_rows() - 1)
    r = s.press("Down")
    assert not spoken(r) and [n["sound"] for n in r.sweep] == ["blocked"]


def test_ctrl_home_and_ctrl_end_go_to_the_corners_and_say_so(s):
    r = s.press("Ctrl+End")
    assert spoken(r) == ["Bottom right."] and cell(s) == (scan.SAMPLES - 1, s._shape_rows() - 1) and r.sweep
    assert spoken(s.press("Ctrl+Home")) == ["Top left."] and cell(s) == (0, 0)


def test_the_cursor_keeps_its_place_on_the_ground_when_the_view_changes(s):
    s._shape_roam_put(29, 3)
    before = s._shape_roam_ground()
    s.press("Page Down")
    assert (s.shape.grid_col, s.shape.grid_row) == (2, 0) and s._shape_roam_ground() == before
    x, y = ground_xy(s, before)
    x0, y0, x1, y1 = s.shape.frame(W, H)
    assert x0 < x < x1 and y0 < y < y1
    s.press("Page Up")
    assert cell(s) == (29, 3)
    s.press("V")
    assert s._shape_roam_ground() == before
    s.press("V")
    s.press("End")
    assert s._shape_roam_ground() == pytest.approx(before, abs=1e-6)
    s.press("Home")
    assert cell(s) == (29, 3)


def test_the_next_grid_position_is_entered_at_the_side_you_left(s):
    s._shape_roam_put(16, 10)
    s.press("Page Down")
    s._shape_roam_put(scan.SAMPLES - 1, 9)
    r = s.press("Shift+Right")
    assert spoken(r) == ["3 across, 2 down."] and cell(s)[0] == 0 and abs(cell(s)[1] - 9) <= 1


def test_p_says_the_grid_position_whatever_is_chosen(s):
    assert spoken(s.press("P")) == ["1 across, 1 down in grid 1 by 1."]
    s.press("Page Down")
    s.press("Page Down")
    for value in ("roam", "scan", "drive", "follow"):
        s.run("panel.go", item=f"shape:listen:{value}", group="shape_listen")
        assert spoken(s.press("P")) == ["1 across, 1 down in grid 9 by 9."]


# The pulse --------------------------------------------------------------------------------------------------------

def test_the_pulse_is_steady_far_from_an_edge_and_quickens_near_it():
    assert roam.pulse_s(500, 100) == roam.pulse_s(100, 100) == pytest.approx(roam.PULSE_FAR_S)
    assert roam.pulse_s(0, 100) == pytest.approx(roam.PULSE_NEAR_S)
    times = [roam.pulse_s(d, 100) for d in range(0, 101, 10)]
    assert times == sorted(times) and len(set(times)) == len(times)
    lowest = scan.pitch_of(0.0) * scan.row_pitch(scan.ROWS_DEFAULT, scan.ROWS_DEFAULT)
    assert roam.PULSE_NEAR_S >= 0.05 / lowest   # a pulse ends before the next


def test_the_pulse_goes_on_by_itself_from_the_first_move_until_space(s):
    s._shape_roam_put(16, 10)
    assert spoken(set_to(s, "shape_roam_sound", "pulse")) == ["Sound: pulses, faster near an edge."]
    r = s.press("Right")
    assert not r.sweep and r.beacon["placed"]["sound"] in (scan.LAND, scan.OUTSIDE)
    assert roam.PULSE_NEAR_S <= r.beacon["interval_s"] <= roam.PULSE_FAR_S
    assert s.press("P").beacon["placed"] is not None   # other keys leave it going
    r = s.press("Space")
    assert spoken(r) == ["Stopped."] and r.beacon["placed"] is None   # P6-T53
    r = s.press("Space")
    assert not spoken(r) and r.beacon["placed"] is not None
    assert spoken(s.press("Ctrl+Space")) == ["Paused."]
    s.press("Left")
    r = set_to(s, "shape_roam_sound", "beep")
    assert r.beacon["placed"] is None
    assert s.press("Left").sweep


def test_at_a_side_the_blocked_sound_takes_the_place_of_one_pulse_for_each_press(s):
    set_to(s, "shape_roam_sound", "pulse")
    s._shape_roam_put(1, 10)
    assert "once" not in s.press("Left").beacon
    r = s.run("shape.roam_left", held=True, repeat=True)   # held into the side
    assert r.beacon["once"]["sound"] == "blocked" and r.beacon["once"]["pan"] < 0 and not spoken(r)
    assert r.beacon["placed"]["sound"] in (scan.LAND, scan.OUTSIDE)
    assert "once" not in s.run("shape.roam_left", held=True, repeat=True).beacon   # still held: once is enough
    s.release()
    assert "once" in s.press("Left").beacon      # pressed again
    assert "once" not in s.press("Num 7").beacon   # it slides along the side
    s.press("Space")
    r = s.press("Left")                            # paused, it starts again, so the side is heard
    assert r.beacon["placed"] is not None and "once" in r.beacon
    set_to(s, "shape_roam_sound", "beep")
    r = s.press("Left")
    assert [n["sound"] for n in r.sweep] == ["blocked"] and "once" not in r.beacon


@pytest.mark.parametrize("stop", ["leave", "scan", "mute"])
def test_the_pulse_stops_with_roaming(s, stop):
    set_to(s, "shape_roam_sound", "pulse")
    assert s.press("Right").beacon["placed"] is not None
    if stop == "leave":
        r = s.press("Ctrl+I")
    elif stop == "scan":
        r = s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    else:
        s.settings.set("mute", True)
        r = s.press("P")
    assert r.beacon["placed"] is None


@pytest.mark.parametrize("closer", [0, 1])
def test_the_pulse_is_faster_the_nearer_the_edge(s, closer):
    """Along a row, from the pixels to the nearest edge measured another way: on the edge lines' own points."""
    set_to(s, "shape_roam_sound", "pulse")
    s._shape_roam_put(0, 0)   # closer in at the corner, as the middle of the made-up Kent has no edge in view
    for _ in range(closer):
        s.press("Page Down")
    seen = []
    for col in range(scan.SAMPLES):
        s._shape_roam_put(col, 9)
        s.shape.pulsing = True
        at = s._shape_roam_point()
        far = s._shape_roam_edges().distance(roam.shapely.Point(*at))
        seen.append((far, s.beacon()["interval_s"]))
    seen.sort()
    assert [i for _far, i in seen] == sorted(i for _far, i in seen) and seen[0][1] < seen[-1][1]


def test_the_cursor_is_drawn(s):
    s.press("Num 3")
    x, y = s.scene(W, H)["network"]["junction"]
    assert (x, y) == pytest.approx(ground_xy(s, s._shape_roam_ground()), abs=0.5)
    s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    assert s.scene(W, H)["network"] is None


def test_the_scans_keys_say_roaming_is_chosen_and_the_digits_still_say_the_measures(s):
    for key in ("Enter", "W"):
        assert spoken(s.press(key)) == ["Roaming is chosen in the Listen group, not the raster scan."]
    assert spoken(s.press("1")) == [s.shape.described[0]["words"]]


def test_muted_it_says_so(s):
    s.settings.set("mute", True)
    r = s.press("Num 6")
    assert spoken(r) == ["Sound is muted, so roaming has nothing to play."] and not r.sweep


def test_without_roaming_the_number_pad_is_the_digits_as_before(s):
    s.run("panel.go", item="shape:listen:scan", group="shape_listen")
    assert s.command_for_key("Num 1").name == "shape.measure_1"
    assert s.command_for_key("Left").name == "shape.steer_left"
    s.press("Ctrl+I")
    assert s.command_for_key("Num 1").name == "move.pad_1" and s.command_for_key("Left").name == "move.west"


@pytest.mark.parametrize("platform", ["desktop", "web"])
def test_the_key_map_for_the_shells_agrees_with_the_core(platform):
    table = registry.keymap(platform)
    assert table["shape_roam"]["Num 1"] == "shape.roam_pad_1" and table["shape"]["Num 1"] == "shape.measure_1"
    assert table["shape_roam"]["Left"] == "shape.roam_left" and table["shape_roam"]["1"] == "shape.measure_1"
    for region, keys in table.items():
        for key, name in keys.items():
            assert registry.command_for_key(platform, key, region).name == name, (region, key)


def test_the_key_describer_and_f1_have_roamings_keys(s):
    assert s._describe_key("Num 9") == "Number pad 9: Number pad: move the roaming cursor up and right"
    text = s.press("F1").dialog["text"]
    assert "Move the roaming cursor left" in text and "Steer left" not in text and "Say the measure Shape and outline" in text


def test_roaming_uses_the_columns_set(s):
    """P6-T68: the far side is the last of the columns set, and a place is kept as they change."""
    s.settings.set("shape_scan_columns", 60)
    s.press("Ctrl+End")
    assert cell(s) == (59, s._shape_rows() - 1)
    s._shape_roam_put(30, 9)
    s.settings.set("shape_scan_columns", 30)
    assert cell(s) == (15, 9)


def test_the_roaming_speed_is_set_in_the_listen_group(s):
    """P6-T69: with Roaming chosen, in a box with OK and Cancel; it is no longer in Settings."""
    from mapcore import settings as settings_mod

    assert "Speed: 12 positions a second, holding a key" in [i["label"] for i in s.panel()[1]["items"]]
    d = s.run("panel.go", item="shape:listen:speed", group="shape_listen").dialog
    assert d["title"] == "Roaming speed" and [f["id"] for f in d["fields"]] == ["shape_roam_speed"]
    r = s.run("shape.drive_set_apply", values={"shape_roam_speed": 31})
    assert r.error == "Enter a number from 1 to 30." and s.settings["shape_roam_speed"] == 12
    r = s.run("shape.drive_set_apply", values={"shape_roam_speed": 20})
    assert spoken(r) == ["Speed: 20 positions a second, holding a key."] and r.settings_changed
    s.press("Right")
    assert s.hold_info()["every_ms"] == pytest.approx(50)
    s.release()
    assert "shape_roam_speed" not in [f["id"] for tab in settings_mod.schema()["tabs"] for f in tab["fields"]]
