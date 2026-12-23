"""Tracing the edge in shape mode (P6-T51; TCH-5, TCH-1, AD-3, AD-10): once round one part from 12 o'clock, clockwise,
heard as the raster scan is, from the left or right for where the edge is across, and higher for further up; closer in,
only the edge in the grid cell in view (P6-T54); one sound that goes on; Space and Ctrl+Space; the time it takes; the neighbours named, and nothing else said."""
import sys
from pathlib import Path

import numpy as np
import pytest

from mapcore.session import MapSession
from mapcore.shape import drive as D
from mapcore.shape import trace as T
from tools import make_placeholder_sounds

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
W, H = 800, 600


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


def voiced(response):
    return [response.voice["text"]] if response.voice else []


def choose(s, value):
    return s.run("panel.go", item=f"shape:listen:{value}", group="shape_listen")


def set_to(s, setting, value):
    return s.run("shape.drive_set_apply", values={setting: value})


def beat(s):
    s.clock.now += s.drive_due()
    return s.run("drive.step")


def lap(s):
    """Every beat's response, from Space to the end."""
    out = [s.press("Space")]
    while s.drive_due() is not None:
        out.append(beat(s))
        assert len(out) < 2000
    return out


@pytest.fixture
def s(test_pack):
    session = MapSession(packs=[test_pack], saved_state=dict(KENT))
    session.clock = Clock()
    session.start()
    session.map_size = (W, H)
    session.press("Ctrl+I")
    while session.shape.working:
        job = session.crossed_job()
        session.crossed_finish(job, session.crossed_search(job))
    if len(session.shape.shape.parts) > 1:
        session.run("panel.go", item="shape:tree:1", group="shape_choice")
    assert spoken(choose(session, "trace")) == ["Tracing the edge. Space starts and stops, and Ctrl+Space pauses."]
    yield session
    session.store.close()


def labels(s):
    [group] = [g for g in s.panel() if g["id"] == "shape_listen"]
    return [i["label"] for i in group["items"]]


def test_it_is_in_the_listen_group_after_roaming_with_its_time(s):
    assert labels(s) == ["Raster scan", "Roaming", "Selected, Tracing the edge", "Driving", "Following a beacon",
                         "Speed: 10 seconds for a circle filling the view"]


def test_the_tone_follows_the_edge_by_pan_and_pitch(s):
    s.press("Space")
    drive = s.shape.drive
    heard = []
    while True:
        r = beat(s)
        if not (r.tones and r.tones["placed"]):
            break
        [p] = r.tones["placed"]
        assert p["sound"] == "trace_edge" and r.sweep is None
        heard.append((drive.at_m, p["pan"], p["pitch"]))
    xy = np.array([drive.xy_at(m) for m, _pan, _pitch in heard])
    pans, pitches = np.array([h[1] for h in heard]), np.array([h[2] for h in heard])
    # North is at the top, so the shape's own flat map lies as the screen does.
    assert np.corrcoef(xy[:, 0], pans)[0, 1] > 0.98
    assert np.corrcoef(xy[:, 1], np.log2(pitches))[0, 1] > 0.99
    assert pans.min() < -0.9 and pans.max() > 0.9   # the whole width and height are used
    assert np.log2(pitches.max() / pitches.min()) == pytest.approx(T.SPAN_OCTAVES, abs=0.1)


def screen_length(s, drive):
    """How far the tone goes across and up what the sound covers, each 1 from end to end, stretch by stretch."""
    _key, across, up = drive.screen
    steps = np.hypot(np.diff(across), np.diff(up))
    if drive.starts is not None:
        steps[np.flatnonzero(np.diff(drive.along) == 0)] = 0.0
    return steps.sum()


def test_the_speed_is_a_circle_filling_the_view_in_the_time_set_however_late_the_beats_are(s):
    for seconds in (10, 25):
        set_to(s, "shape_trace_lap_s", seconds)
        s.press("Space")
        wanted, start = seconds * screen_length(s, s.shape.drive) / np.pi, s.clock.now
        while s.drive_due() is not None:
            beat(s)
        assert s.clock.now - start == pytest.approx(wanted, abs=0.3)
    s.press("Space")
    start = s.clock.now
    while s.drive_due() is not None:
        s.clock.now += 0.07   # as in a busy browser
        beat(s)
    assert s.clock.now - start == pytest.approx(wanted, abs=0.4)


def test_turned_while_it_goes_it_keeps_its_place_and_its_speed(s):
    s.press("Space")
    for _ in range(30):
        beat(s)
    drive = s.shape.drive
    before, six = drive.xy_at(drive.at_m), drive.xy_at(drive.six_m)
    s.shape.heading = 90.0
    s._shape_trace_reckon(drive)
    assert drive.xy_at(drive.at_m) == pytest.approx(before, abs=1.0)
    assert drive.xy_at(drive.six_m) == pytest.approx(six, abs=1.0)
    assert drive.length_m == pytest.approx(screen_length(s, drive))


def test_the_time_is_set_in_its_dialog(s):
    [field] = choose(s, "time").dialog["fields"]
    assert (field["id"], field["value"], field["min"], field["step"]) == ("shape_trace_lap_s", 10, 3, 1)
    assert spoken(set_to(s, "shape_trace_lap_s", 15)) == ["Speed: 15 seconds for a circle filling the view."]
    assert set_to(s, "shape_trace_lap_s", 2).error == "The time must be from 3 to 600 seconds."


def test_only_the_neighbours_are_said_by_name_alone(s, monkeypatch):
    third = []

    def edge(_shape, drive, *_a):
        third.append(drive.at_m / drive.length_m)
        return ["France", "", "Central African Republic"][min(int(third[-1] * 3), 2)]

    monkeypatch.setattr(D, "edge_at", edge)
    rs = lap(s)
    assert [t for r in rs for t in voiced(r)] == ["France.", "Coast.", "The Central African Republic."]
    assert not any(spoken(r) for r in rs) and "shape_finished" in rs[-1].earcons


def test_a_neighbour_already_passed_is_not_said_late(s, monkeypatch):
    names = iter(["A", "A", "B", "B", "C", "C"])
    monkeypatch.setattr(D, "edge_at", lambda *_a: next(names, "C"))
    said = [t for r in lap(s) for t in voiced(r)]
    assert said == ["A.", "C."]


def test_ctrl_space_pauses_and_space_goes_on(s):
    s.press("Space")
    for _ in range(10):
        beat(s)
    at = s.shape.drive.at_m
    r = s.press("Ctrl+Space")
    assert spoken(r) == ["Paused."] and r.tones["placed"] == [] and s.drive_due() is None
    assert spoken(s.press("Ctrl+Space")) == ["Not tracing."]
    s.clock.now += 30   # the time paused is not travelled
    s.press("Space")
    beat(s)
    assert 0 <= s.shape.drive.at_m - at < s.shape.drive.length_m / 50


@pytest.mark.parametrize("key", ["Ctrl+Home", "Ctrl+End"])
def test_space_while_it_goes_stops_it_back_at_its_start(s, key):
    s.press(key)
    start = s.shape.drive.at_m
    s.press("Space")
    for _ in range(10):
        beat(s)
    assert s.shape.drive.at_m > start
    r = s.press("Space")
    assert spoken(r) == ["Stopped."] and r.tones["placed"] == [] and s.drive_due() is None
    assert s.shape.drive.at_m == start
    s.press("Space")
    assert voiced(beat(s)) == [] and s.shape.drive.at_m == pytest.approx(start)


def test_ctrl_end_starts_from_6_o_clock(s):
    assert spoken(s.press("Ctrl+End"))[0].startswith("6 o'clock, ")
    six = s.shape.drive.six_m
    s.press("Space")
    beat(s)
    assert s.shape.drive.at_m >= six


def test_a_turned_view_is_traced_as_drawn(s):
    s.press("Space")
    for _ in range(30):
        beat(s)
    drive = s.shape.drive
    before = s._shape_trace_at(drive)
    s.shape.heading = (s.shape.heading + 90.0) % 360.0
    across, up = s._shape_trace_at(drive)
    # Turned a quarter clockwise, east is at the top, and what was up is on the left.
    assert (across, up) == pytest.approx((1.0 - before[1], before[0]), abs=0.05)


# Only the edge in view (P6-T54) ----------------------------------------------------------------------------------------

def to_cell(s, level, col, row):
    s.shape.level, s.shape.grid_col, s.shape.grid_row = level, col, row
    s.shape.place(W, H)


def cells(s, level):
    """Every grid cell of a level, with the trace of the edge in it, or None."""
    [part] = s._shape_chosen()
    n = 3 ** level
    for row in range(n):
        for col in range(n):
            to_cell(s, level, col, row)
            yield col, row, s._shape_trace_make(part)


SQUARE = np.array([[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]], float)   # clockwise, y up


def cut(xy, frame, seen=None):
    seen = np.ones(len(xy), bool) if seen is None else seen
    return [p.tolist() for p, _x, _y in T.stretches(xy, xy[:, 0], xy[:, 1], seen, frame)]


def test_a_ring_is_cut_to_its_stretches_in_the_frame():
    assert cut(SQUARE, (-1, 5, 4, 12)) == [[[0, 5], [0, 10], [4, 10]]]   # over the corner, as one, in the ring's order
    assert cut(SQUARE, (2, -1, 4, 12)) == [[[2, 10], [4, 10]], [[4, 0], [2, 0]]]   # right across, twice
    assert cut(SQUARE, (2, 2, 4, 4)) == [] and cut(SQUARE, (20, 20, 30, 30)) == []   # all inside it, and all outside
    [whole] = cut(SQUARE, (-1, -1, 11, 11))
    assert len(whole) == 5 and whole[0] == whole[-1]
    assert cut(SQUARE, (-1, 5, 4, 12), np.zeros(5, bool)) == []   # the far side of the globe
    # Wherever the ring's points begin, the join is not a cut.
    for k in range(4):
        turned = np.roll(SQUARE[:-1], k, axis=0)
        assert cut(np.vstack([turned, turned[:1]]), (-1, 5, 4, 12)) == [[[0, 5], [0, 10], [4, 10]]]


def test_the_cells_of_a_scale_share_out_the_whole_edge(s):
    from mapcore.render import globe

    seen = 0
    for col, row, drive in cells(s, 1):
        if drive is None:
            continue
        seen += 1
        _view, across, up = drive.screen
        assert min(across.min(), up.min()) > -1e-6 and max(across.max(), up.max()) < 1 + 1e-6
        # Where it sounds from is where it is drawn: in the view on arrival, this cell's own share of the land's box.
        lat, lon = drive.projection.inverse_many(drive.xy)
        px, py, _d = globe.project_points(s._shape_arrival_view(), lat, lon)
        r = globe._radius(s._shape_arrival_view(), W, H)
        x0, y0, x1, y1 = s.shape.extent
        assert np.allclose(3 * (W / 2 + r * px - x0) / (x1 - x0) - col, across, atol=0.03)
        assert np.allclose(3 * (H / 2 - r * py - y0) / (y1 - y0) - row, 1 - up, atol=0.03)
    assert seen >= 4


def test_the_scan_and_the_trace_agree_on_which_cells_have_an_edge(s):
    """Where the scan hears both land and none, there is an edge to trace; where there is none, it is all one."""
    from mapcore.shape import scan as S

    none = 0
    for _col, _row, drive in cells(s, 2):
        shares = np.concatenate([s._shape_scan_row(n).share for n in range(1, 22)])
        if drive is None:
            none += 1
            assert np.mean((shares > 0.02) & (shares < 0.98)) < 0.02
        elif len(s.shape.shape.parts) == 1:
            assert ((shares > S.SPECK) & (shares < 1 - 1e-6)).any()
    assert none


def test_no_perimeter_visible_is_said(s):
    empty = [(c, r) for c, r, drive in cells(s, 2) if drive is None]
    to_cell(s, 2, *empty[0])
    for key in ("Space", "Ctrl+Home", "Ctrl+End"):
        assert spoken(s.press(key)) == ["No perimeter visible."]
        assert s.drive_due() is None and s.shape.drive is None


def test_the_tone_goes_as_fast_in_a_cell_as_over_the_whole_edge(s):
    """Heard speed is the same at every scale (P6-T55), and the edge in view ends with the fanfare."""
    col, row = next((c, r) for c, r, drive in cells(s, 1) if drive is not None)
    to_cell(s, 1, col, row)
    start = s.clock.now
    s.press("Space")
    drive = s.shape.drive
    wanted = 10 * screen_length(s, drive) / np.pi
    while s.drive_due() is not None:
        r = beat(s)
    assert wanted - 0.3 <= s.clock.now - start <= wanted + 2 * T.TONE_S * len(drive.starts) + 0.3
    assert "shape_finished" in r.earcons and not spoken(r)


def test_closer_in_from_a_paused_trace_goes_to_where_it_had_reached(s):
    s.press("Space")
    for _ in range(23):
        beat(s)
    s.press("Ctrl+Space")
    ground = s._shape_trace_reached()
    for _ in range(3):
        r = s.press("Page Down")
        assert "Position" in spoken(r)[0] and s.drive_due() is None
        # In view, near where it was, and still paused, so the next step closer goes on in.
        at = s._shape_roam_screen(s._shape_roam_view(), s._shape_trace_reached())
        x0, y0, x1, y1 = s.shape.frame(W, H)
        assert x0 - 1 <= at[0] <= x1 + 1 and y0 - 1 <= at[1] <= y1 + 1
        was = s._shape_roam_screen(s._shape_roam_view(), ground)
        assert np.hypot(at[0] - was[0], at[1] - was[1]) < 60
        ground = s._shape_trace_reached()
    at_m = s.shape.drive.at_m
    s.press("Space")
    beat(s)
    assert s.shape.drive.at_m == pytest.approx(at_m) and s.drive_due() is not None


def test_end_from_a_paused_trace_goes_in_to_the_edge_there(s):
    s.press("Space")
    for _ in range(23):
        beat(s)
    s.press("Ctrl+Space")
    s.press("End")
    assert not s.shape.grid_in() and s._shape_trace_reached() is not None and s.shape.drive.view[0] == s.shape.level


@pytest.mark.parametrize("keys", [["Page Down"] * 3 + ["Page Up"] * 3, ["End", "Home"], ["End", "Page Up"]])
def test_a_trace_going_keeps_sounding_through_every_change_of_scale(s, keys):
    s.press("Space")
    for _ in range(23):
        beat(s)
    for key in keys:
        ground = s._shape_trace_reached()
        r = s.press(key)
        assert r.tones is None and s.drive_due() == 0 and spoken(r)   # nothing stops the tone, and the next beat is due
        assert s.shape.drive.view == s._shape_trace_view()
        was = s._shape_roam_screen(s._shape_roam_view(), ground)
        now = s._shape_roam_screen(s._shape_roam_view(), s._shape_trace_reached())
        x0, y0, x1, y1 = s.shape.frame(W, H)
        assert x0 - 1 <= now[0] <= x1 + 1 and y0 - 1 <= now[1] <= y1 + 1
        if key != "End":   # that is many steps at once, each nearer the edge
            assert np.hypot(now[0] - was[0], now[1] - was[1]) < 60
        [tone] = s.run("drive.step").tones["placed"]
        assert tone["gain"] > 0


def test_a_paused_trace_stays_paused_further_out(s):
    s.press("Space")
    for _ in range(23):
        beat(s)
    s.press("Ctrl+Space")
    for key in ("Page Down", "Page Up", "Page Down", "Home"):
        s.press(key)
        assert s.drive_due() is None and s._shape_trace_reached() is not None
    s.press("Space")
    assert s.drive_due() is not None and s.shape.drive.at_m > 0


def test_no_neighbour_is_said_over_the_position_nor_said_again(s, monkeypatch):
    monkeypatch.setattr(D, "edge_at", lambda _shape, _drive, *_a: "France")
    set_to(s, "shape_trace_lap_s", 600)   # so the edge in the cell lasts longer than the position takes to say
    s.press("Space")
    assert [t for _ in range(23) for t in voiced(beat(s))] == ["France."]
    s.press("Page Down")
    monkeypatch.setattr(D, "edge_at", lambda _shape, _drive, *_a: "Spain")
    start = s.clock.now
    while not voiced(beat(s)):
        assert s.clock.now - start < 10
    assert s.clock.now - start > 2   # once the position has been said


def test_closer_in_from_a_trace_not_begun_goes_to_the_middle(s):
    s.press("Ctrl+Home")
    s.press("Page Down")
    assert (s.shape.grid_col, s.shape.grid_row) == (1, 1) and s.shape.drive is None


def test_the_first_sound_is_due_at_once(s):
    s.press("Space")
    assert s.drive_due() == 0 and s.run("drive.step").tones["placed"][0]["gain"] > 0


def test_a_cell_reads_no_more_of_the_outline_than_is_traced(s, monkeypatch):
    """The whole outline as fine as it is drawn took seconds to join before the first sound (P6-T56)."""
    read, outline = [], s.store.outline
    monkeypatch.setattr(s.store, "outline", lambda a, tolerance=None, within=None: (
        read.append((tolerance, within)), outline(a, tolerance, within=within))[1])
    for _ in range(4):
        if not s.shape.grid_in():
            break
    s.shape.place(W, H)
    s._shape_trace_make(s._shape_chosen()[0])
    pixel = s.shape.across_m(W) / W
    assert all(w is not None and t == pytest.approx(T.READ_PIXELS * pixel) for t, w in read) and len(read) <= 1


def test_between_stretches_the_tone_is_silent_and_does_not_glide(s):
    col, row = next((c, r) for c, r, drive in cells(s, 1) if drive is not None)
    to_cell(s, 1, col, row)
    s.press("Space")
    drive = s.shape.drive
    # Two stretches: along the bottom left, then along the top right.
    drive.along, drive.starts = np.array([0.0, 1.0, 1.0, 2.0]), np.array([0.0, 1.0])
    drive.xy = np.zeros((4, 2))
    drive.screen = (drive.view, np.array([0.0, 0.2, 0.8, 1.0]), np.array([0.0, 0.0, 1.0, 1.0]))
    heard = []
    while (r := beat(s)).tones["placed"]:
        [p] = r.tones["placed"]
        heard.append((p["pan"], p["pitch"], p["gain"] > 0))
    silent = [i for i, h in enumerate(heard) if not h[2]]
    assert len(silent) == 2 and silent[1] == silent[0] + 1
    before, there = (heard[i] for i in silent)
    assert before[:2] == heard[silent[0] - 1][:2] and before[0] < 0 < there[0] and there[1] > 2 * before[1]
    assert heard[silent[1] + 1][0] == pytest.approx(there[0], abs=0.05)


def test_going_to_another_cell_stops_it_and_space_traces_what_is_there(s):
    edges = [(c, r) for c, r, drive in cells(s, 1) if drive is not None]
    to_cell(s, 0, 0, 0)
    s.press("Space")
    beat(s)
    s.press("Page Down")
    # On to a cell beside it that has an edge, by its keys, with the trace of this one going.
    here = s.shape.grid_col, s.shape.grid_row
    keys = {(-1, 0): "Shift+Left", (1, 0): "Shift+Right", (0, -1): "Shift+Up", (0, 1): "Shift+Down"}
    way, key = next((w, k) for w, k in keys.items() if (here[0] + w[0], here[1] + w[1]) in edges)
    beat(s)
    r = s.press(key)
    assert r.tones["placed"] == [] and s.drive_due() is None and s.shape.drive is None
    s.press("Space")
    beat(s)
    assert s.shape.drive.view[:3] == (1, here[0] + way[0], here[1] + way[1])
    s.press("Home")
    assert s.shape.drive.view is None and s.drive_due() is not None


def test_the_start_and_half_way_along_the_edge_in_view(s):
    col, row = next((c, r) for c, r, drive in cells(s, 1) if drive is not None)
    to_cell(s, 1, col, row)
    assert spoken(s.press("Ctrl+End")) == ["Half way along the edge in view."]
    assert s.shape.drive.at_m == pytest.approx(s.shape.drive.length_m / 2)
    assert spoken(s.press("Ctrl+Home")) == ["Start of the edge in view."]
    assert s.shape.drive.at_m == 0


def test_the_drives_still_go_round_the_whole_edge_closer_in(s):
    choose(s, "drive")
    s.press("Page Down")
    s.press("Space")
    assert s.shape.drive.view is None
    s.press("Page Up")
    assert s.drive_due() is not None


def test_muted_it_says_so(s):
    s.settings.set("mute", True)
    assert spoken(s.press("Space")) == ["Sound is muted, so tracing has nothing to play."]


def test_the_loop_is_steady_and_joins_end_to_start():
    sys.path.insert(0, str(Path(make_placeholder_sounds.__file__).parent))
    import make_shape_beacons as loops

    x = loops.make("trace_edge")
    n = 44100 // 10
    level = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1))
    assert level.max() < 1.05 * level.min() and np.abs(x).max() < 0.95
    jumps = np.abs(np.diff(np.concatenate([x, x[:1]])))
    assert jumps[-1] <= jumps[:-1].max() * 1.01
