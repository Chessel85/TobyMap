"""Tracing the edge in shape mode (P6-T51; TCH-5, TCH-1, AD-3, AD-10): once round one part from 12 o'clock, clockwise,
heard as the raster scan is, from the left or right for where the edge is across, and higher for further up; one sound
that goes on, or beeps; the time it takes; the neighbours named, and nothing else said."""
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
    assert spoken(choose(session, "trace")) == ["Tracing the edge. Space starts and pauses."]
    yield session
    session.store.close()


def labels(s):
    [group] = [g for g in s.panel() if g["id"] == "shape_listen"]
    return [i["label"] for i in group["items"]]


def test_it_is_in_the_listen_group_after_roaming_with_its_time_and_sound(s):
    assert labels(s) == ["Raster scan", "Roaming", "Selected, Tracing the edge", "Driving", "Following a beacon",
                         "Time to go round: 10 seconds", "Sound: continuous"]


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


def test_once_round_takes_the_time_set_however_late_the_beats_are(s):
    for seconds in (10, 25):
        set_to(s, "shape_trace_lap_s", seconds)
        start = s.clock.now
        lap(s)
        assert s.clock.now - start == pytest.approx(seconds, abs=0.3)
    s.press("Space")
    start = s.clock.now
    while s.drive_due() is not None:
        s.clock.now += 0.07   # as in a busy browser
        beat(s)
    assert s.clock.now - start == pytest.approx(25, abs=0.4)


def test_the_time_is_set_in_its_dialog(s):
    [field] = choose(s, "time").dialog["fields"]
    assert (field["id"], field["value"], field["min"], field["step"]) == ("shape_trace_lap_s", 10, 3, 1)
    assert spoken(set_to(s, "shape_trace_lap_s", 15)) == ["Time to go round: 15 seconds."]
    assert set_to(s, "shape_trace_lap_s", 2).error == "The time must be from 3 to 600 seconds."


def test_beeps_are_the_scans_land_sound_one_at_a_time(s):
    [field] = choose(s, "trace_sound").dialog["fields"]
    assert [c[0] for c in field["choices"]] == ["tone", "beep"]
    assert spoken(set_to(s, "shape_trace_sound", "beep")) == ["Sound: beeps."]
    rs = lap(s)
    beeps = [r.sweep for r in rs if r.sweep]
    assert all(len(b) == 1 and b[0]["sound"] == "scan_land" and b[0]["at_s"] == 0.0 for b in beeps)
    assert len(beeps) == pytest.approx(10 / T.BEEP_S, abs=3)
    assert not any(r.tones and r.tones["placed"] for r in rs)
    # No beep is cut off by the next: the lowest is 50 ms at the lowest pitch.
    assert 0.05 / T.pitch_at(0.0) <= T.BEEP_S


def test_changing_the_sound_on_the_way_stops_the_other_one(s):
    s.press("Space")
    assert beat(s).tones["placed"]
    set_to(s, "shape_trace_sound", "beep")
    r = beat(s)
    assert r.tones["placed"] == [] and r.sweep
    set_to(s, "shape_trace_sound", "tone")
    assert beat(s).tones["placed"]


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


def test_space_pauses_and_the_time_paused_is_not_travelled(s):
    s.press("Space")
    for _ in range(10):
        beat(s)
    at = s.shape.drive.at_m
    r = s.press("Space")
    assert spoken(r) == ["Paused."] and r.tones["placed"] == [] and s.drive_due() is None
    s.clock.now += 30
    s.press("Space")
    beat(s)
    assert 0 <= s.shape.drive.at_m - at < s.shape.drive.length_m / 50
    assert spoken(s.press("Ctrl+Space")) == ["Paused."]


def test_ctrl_end_starts_from_6_o_clock(s):
    assert spoken(s.press("Ctrl+End"))[0].startswith("6 o'clock, ")
    six = s.shape.drive.six_m
    s.press("Space")
    beat(s)
    assert s.shape.drive.at_m >= six


def test_a_closer_view_and_a_turned_one(s):
    """The whole edge is traced from any grid position; with the view turned, up and across are the screen's."""
    s.press("Page Down")
    s.press("Space")
    pans = [beat(s).tones["placed"][0]["pan"] for _ in range(90)]
    assert min(pans) < -0.9 and max(pans) > 0.9
    drive = s.shape.drive
    before = s._shape_trace_at(drive)
    s.shape.heading = (s.shape.heading + 90.0) % 360.0
    across, up = s._shape_trace_at(drive)
    # Turned a quarter clockwise, east is at the top, and what was up is on the left.
    assert (across, up) == pytest.approx((1.0 - before[1], before[0]), abs=0.05)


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
