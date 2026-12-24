"""The drive round a shape's edge (P6-T37; TCH-5, SON-10, SON-6, AD-10): the Listen group chooses the raster scan or
driving; Space starts and pauses the drive, clockwise from 12 o'clock; Ctrl+Home and Ctrl+End go to 12 and 6 o'clock;
beacons at any of north, east, south and west, each a sound of its own that never stops; the speed; the neighbours named; the fanfare back at the start."""
import math

import numpy as np
import pytest
import shapely

from mapcore.session import MapSession
from mapcore.shape import drive as D
from mapcore.shape import measures as M
from tools import make_placeholder_sounds

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 100000, "step_m": 25000}
FIJI = {"lat": -16.5, "lon": 179.99, "zoom_m": 1000000, "step_m": 1000}
W, H = 800, 600


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


def voiced(response):
    return [response.voice["text"]] if response.voice else []


def turn_between(a, b):
    return abs((a - b + 180) % 360 - 180)


# Made-up shapes ---------------------------------------------------------------------------------------------------

def _diamond(neighbours=(), names=()):
    return M.prepare([shapely.Polygon([(0, 1), (1, 0), (0, -1), (-1, 0)])], list(neighbours), list(names))


def test_a_drive_goes_clockwise_from_12_o_clock_and_ends_there():
    shape = _diamond()
    drive = D.make(shape, shape.parts[0], 1000.0)
    lat, lon = shape.projection.inverse(*drive.xy[0])
    assert lat == pytest.approx(1.0, abs=0.01) and lon == pytest.approx(0.0, abs=0.01)
    assert np.allclose(drive.xy[0], drive.xy[-1])
    # Clockwise: a quarter of the way round is the east corner, and three quarters the west.
    assert shape.projection.inverse(*drive.xy_at(drive.length_m / 4))[1] == pytest.approx(1.0, abs=0.02)
    assert shape.projection.inverse(*drive.xy_at(drive.length_m * 3 / 4))[1] == pytest.approx(-1.0, abs=0.02)
    assert drive.length_m == pytest.approx(4 * math.hypot(111_195, 111_195), rel=0.01)
    headings = []
    for quarter in range(4):
        drive.at_m = drive.length_m * (quarter + 0.5) / 4
        headings.append(drive.heading(1000.0))
    assert all(turn_between(h, want) < 2 for h, want in zip(headings, (135, 225, 315, 45)))


def test_the_heading_is_true_on_the_ground_far_from_the_shapes_middle():
    # A wide box at 60 north: along its south side, near its west end, the drive goes due west.
    shape = M.prepare([shapely.box(0, 59, 60, 65)], [])
    drive = D.make(shape, shape.parts[0], 1000.0)
    lats, lons = shape.projection.inverse_many(drive.xy)
    k = int(np.argmin(np.hypot(lats - 59.0, lons - 5.0)))
    drive.at_m = float(drive.along[k])
    assert turn_between(drive.heading(1000.0), 270) < 3


def test_12_and_6_o_clock_are_due_north_and_south_of_the_middle_not_the_furthest_points():
    # A box with a tall spike at its west end: the most northerly point is the spike's tip, far from 12 o'clock.
    shape = M.prepare([shapely.Polygon([(0, 0), (0, 2), (0.1, 2), (0.1, 1), (4, 1), (4, 0)])], [])
    part = shape.parts[0]
    middle = shape.projection.inverse(part.geom.centroid.x, part.geom.centroid.y)
    drive = D.make(shape, part, 500.0)
    twelve, six = (shape.projection.inverse(*drive.xy_at(m)) for m in (0.0, drive.six_m))
    assert twelve == pytest.approx((1.0, middle[1]), abs=0.01)
    assert six == pytest.approx((0.0, middle[1]), abs=0.01)
    assert np.allclose(drive.xy[0], drive.xy[-1]) and drive.length_m == pytest.approx(12 * 111_195, rel=0.02)


def test_12_o_clock_across_the_180_degree_line_and_round_a_pole():
    shape = M.prepare([shapely.box(178, 0, 180, 2), shapely.box(-180, 0, -178, 2)], [])
    drive = D.make(shape, shape.parts[0], 500.0)
    lat, lon = shape.projection.inverse(*drive.xy_at(0.0))
    assert lat == pytest.approx(2.0, abs=0.01) and abs(lon) == pytest.approx(180.0, abs=0.01)
    assert drive.six_m == pytest.approx(drive.length_m / 2, rel=0.02)
    circle = [(lon, -70.0 + 5 * math.sin(math.radians(lon))) for lon in range(-180, 181, 5)]
    polar = M.prepare([shapely.Polygon(circle + [(180, -90), (-180, -90)])], [])
    drive = D.make(polar, polar.parts[0], 5000.0)
    assert 0 < drive.six_m < drive.length_m


def test_the_edge_is_coast_or_the_neighbours_border():
    shape = _diamond([shapely.Polygon([(0, 1), (1, 0), (1, 1)])], ["Eastland"])
    drive = D.make(shape, shape.parts[0], 1000.0)
    drive.at_m = drive.length_m / 8
    assert D.edge_at(shape, drive) == "Eastland"
    drive.at_m = drive.length_m * 5 / 8
    assert D.edge_at(shape, drive) == ""
    alone = _diamond()
    assert D.edge_at(alone, D.make(alone, alone.parts[0], 1000.0)) == ""


# In shape mode ------------------------------------------------------------------------------------------------------

@pytest.fixture
def make(test_pack):
    made = []

    def _make(state=KENT):
        s = MapSession(packs=[test_pack], saved_state=dict(state))
        s.clock = Clock()
        s.start()
        s.map_size = (W, H)
        s.press("Ctrl+I")
        while s.shape.working:
            job = s.crossed_job()
            s.crossed_finish(job, s.crossed_search(job))
        made.append(s)
        return s

    yield _make
    for s in made:
        s.store.close()


@pytest.fixture
def s(make):
    """Shape mode with driving chosen and one part shown."""
    session = make()
    choose(session, "drive")
    if len(session.shape.shape.parts) > 1:
        session.run("panel.go", item="shape:tree:1", group="shape_choice")
        assert not session.shape.working
    return session


def choose(s, value):
    return s.run("panel.go", item=f"shape:listen:{value}", group="shape_listen")


def beat(s):
    s.clock.now += s.drive_due()
    return s.run("drive.step")   # what the shells' driving clock sends


def listen(s):
    [group] = [g for g in s.panel() if g["id"] == "shape_listen"]
    return [i["label"] for i in group["items"]]


def test_the_first_group_chooses_the_raster_scan_or_driving(make):
    s = make()
    assert s.panel()[1]["id"] == "shape_listen" and s.panel()[1]["label"] == "Listen"
    assert listen(s) == ["Selected, Raster scan", "Roaming", "Tracing the edge", "Driving", "Following a beacon",
                         "Rows: 21", "Columns: 33"]
    r = choose(s, "drive")
    assert spoken(r) == ["Driving. Space starts and stops, and Ctrl+Space pauses."] and r.settings_changed and r.panel_stale
    assert listen(s) == ["Raster scan", "Roaming", "Tracing the edge", "Selected, Driving", "Following a beacon", "Beacon north: on", "Beacon east: off",
                         "Beacon south: off", "Beacon west: off", "Time to go round: 60 seconds",
                         "Directions in: degrees"]
    r = s.press("Down")
    assert not r.sweep and spoken(r) == ["Driving is chosen in the Listen group, not the raster scan."]
    choose(s, "scan")
    assert s.press("Down").sweep


def test_space_starts_and_goes_on_after_ctrl_space_pauses(s):
    assert s.drive_due() is None
    r = s.press("Space")
    [said] = voiced(r)
    assert said.startswith("Travelling ") and said.endswith(" degrees.") and not spoken(r)
    assert r.hum["placed"] is None and s.drive_due() == pytest.approx(D.BEAT_S)
    for _ in range(5):
        beat(s)
    at = s.shape.drive.at_m
    assert at > 0
    r = s.press("Ctrl+Space")
    assert spoken(r) == ["Paused."] and s.drive_due() is None and r.hum["placed"] is None
    assert not s.run("drive.step").tones and s.shape.drive.at_m == at   # a late beat does nothing
    r = s.press("Space")
    assert spoken(r) == [] and s.drive_due() == 0.0
    beat(s)
    assert s.shape.drive.at_m > at
    s.press("Ctrl+Space")
    assert s.drive_due() is None


@pytest.mark.parametrize("kind", ["drive", "follow"])
@pytest.mark.parametrize("key", ["Ctrl+Home", "Ctrl+End"])
def test_space_while_driving_stops_it_back_at_its_start(s, kind, key):   # P6-T53
    choose(s, kind)
    s.press(key)
    start = s.shape.drive.at_m
    s.press("Space")
    for _ in range(10):
        beat(s)
    r = s.press("Space")
    drive = s.shape.drive
    assert spoken(r) == ["Stopped."] and r.tones["placed"] == [] and s.drive_due() is None
    assert drive.at_m == start and drive.car is None
    assert voiced(s.press("Space"))[0].startswith("Travelling ")   # afresh, not going on


def test_space_works_in_the_listen_group_too(s):
    s.run("panel.hear", item="shape:listen:drive", group="shape_listen")
    assert s.drive_due() is not None
    s.run("panel.hear", item="shape:listen:time", group="shape_listen")
    assert s.drive_due() is None


def test_the_beacons_sound_together_each_with_its_sound_and_from_its_direction(s):
    for name in ("east", "south", "west"):
        assert spoken(choose(s, name)) == [f"Beacon {name}: on."]
    s.press("Space")
    for _ in range(3):
        drive = s.shape.drive
        heading = drive.heading(2 * s._shape_drive_speed(drive.length_m) * D.BEAT_S)
        tones = beat(s).tones
        assert tones["glide_s"] == D.BEAT_S and len(tones["placed"]) == 4
        for name, placed in zip(D.BEACONS, tones["placed"]):
            assert placed["sound"] == f"beacon_{name}" and placed["file"]["default"] == f"beacon-{name}.wav"
            assert turn_between(placed["relative_deg"], D.BEACONS[name] - heading) < 0.01
    # Switched off while driving, a beacon drops out at the next move.
    for name in ("north", "east", "south"):
        choose(s, name)
    assert [p["sound"] for p in beat(s).tones["placed"]] == ["beacon_west"]


def test_the_beacons_stop_with_the_drive_or_when_muted(s):
    def going():
        s.press("Space")
        assert beat(s).tones["placed"]

    going()
    assert s.press("1").tones is None   # another key leaves them sounding
    stopped = {"glide_s": D.STOP_S, "placed": []}
    assert s.press("Space").tones == stopped and s.press("1").tones is None   # stopped once
    going()
    s.settings.set("mute", True)   # mute has no key in shape mode (P6-T67)
    assert not (beat(s).tones or stopped)["placed"]
    s.settings.set("mute", False)
    assert beat(s).tones["placed"]
    assert s.press("Ctrl+I").tones == stopped


def test_a_tone_is_lower_and_duller_the_further_behind_with_no_jump():
    from mapcore.sound.scene import place_tone

    round_ = [place_tone("beacon_north", b, 0.0) for b in range(0, 181, 5)]
    pitches, cutoffs = [p.pitch for p in round_], [p.cutoff_hz for p in round_]
    assert pitches == sorted(pitches, reverse=True) and cutoffs == sorted(cutoffs, reverse=True)
    assert pitches[0] == 1.0 and pitches[-1] == pytest.approx(0.6)
    assert all(b / a > 0.97 for a, b in zip(pitches, pitches[1:]))   # under half a semitone each 5 degrees
    ahead_left, behind_left = place_tone("b", 321, 0), place_tone("b", 219, 0)
    assert ahead_left.pan == pytest.approx(behind_left.pan) and behind_left.pitch < 0.72 * ahead_left.pitch


def test_the_loops_never_fall_silent_and_join_end_to_start():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(make_placeholder_sounds.__file__).parent))
    import make_shape_beacons as loops

    for event in loops.SOUNDS:
        x = loops.make(event)
        assert np.abs(x).max() < 0.95
        n = 44100 // 10   # a tenth of a second
        level = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1))
        assert level.min() > 0.35 * level.mean(), event          # heard at all times
        assert level.max() > 1.25 * level.min(), event           # but not one flat tone
        jumps = np.abs(np.diff(np.concatenate([x, x[:1]])))
        assert jumps[-1] <= jumps[:-1].max(), event              # no click where it goes round


def test_ctrl_home_and_ctrl_end_go_to_12_and_6_o_clock(s):
    r = s.press("Ctrl+End")   # before any drive: Space then starts from there
    drive = s.shape.drive
    percent = round(100 * drive.six_m / drive.length_m)
    assert spoken(r) == [f"6 o'clock, {percent} percent of the way round."] and s.drive_due() is None
    assert voiced(s.press("Space"))[0].startswith("Travelling ") and drive.at_m == drive.six_m
    beat(s)
    assert drive.at_m > drive.six_m
    r = s.press("Ctrl+Home")   # while driving, it drives on from there
    assert spoken(r) == ["12 o'clock."] and drive.at_m == 0.0 and s.drive_due() is not None
    beat(s)
    assert 0 < drive.at_m < drive.six_m
    s.press("Space")
    s.press("Ctrl+Home")
    assert voiced(s.press("Space"))[0].startswith("Travelling ") and drive.at_m == 0.0
    choose(s, "scan")
    assert spoken(s.press("Ctrl+End")) == ["Bottom row."]


def test_back_at_the_start_a_fanfare_and_the_drive_is_over(s):
    s.press("Space")
    beats = 0
    while True:
        r = beat(s)
        beats += 1
        assert beats < 400
        if "shape_finished" in r.earcons:
            break
    assert voiced(r) == ["Back at the start."] and r.tones["placed"] == []
    assert s.drive_due() is None and s.shape.drive is None and r.hum["placed"] is None
    assert 55 < beats * D.BEAT_S < 66   # the time at first
    assert voiced(s.press("Space"))[0].startswith("Travelling ")   # and round again


def test_the_time_to_go_round_is_set_in_its_dialog_one_for_each_kind_of_drive(s):
    d = choose(s, "time").dialog
    [field] = d["fields"]
    assert d["kind"] == "fields" and d["ok"] and d["cancel"]
    assert (field["id"], field["value"], field["step"]) == ("shape_drive_lap_s", 60, 10)
    s.press("Space")
    beat(s)
    r = s.run(d["submit"], values={"shape_drive_lap_s": 100})
    assert spoken(r) == ["Time to go round: 100 seconds."] and "Time to go round: 100 seconds" in listen(s)
    drive = s.shape.drive
    before = drive.at_m
    beat(s)
    assert drive.at_m - before == pytest.approx(drive.length_m / 100 * D.BEAT_S)   # a drive going on changes
    assert s.run(d["submit"], values={"shape_drive_lap_s": 5}).error == "The time must be from 30 to 3600 seconds."
    assert s.settings["shape_drive_lap_s"] == 100
    choose(s, "follow")
    [field] = choose(s, "time").dialog["fields"]
    assert (field["id"], field["value"]) == ("shape_follow_lap_s", 150)


def test_a_speed_saved_before_is_passed_over():
    from mapcore.settings import Settings

    assert Settings({"shape_drive_speed": 5000, "shape_listen": "follow"})["shape_follow_lap_s"] == 150


def test_more_than_one_part_asks_for_one(make):
    s = make(FIJI)
    choose(s, "drive")
    assert len(s.shape.shape.parts) > 1
    for key in ("Space", "Ctrl+Home", "Ctrl+End"):
        assert spoken(s.press(key)) == ["Choose one part in the Show group first."] and s.drive_due() is None


def test_muted_no_beacons_and_the_orientation_beacon(s):
    s.settings.set("beacon_on", True)
    assert s.beacon()["placed"] is not None
    s.press("Space")
    assert s.beacon()["placed"] is None   # the drive's own beacons are heard alone
    s.press("Space")
    choose(s, "north")
    s.shape.drive = None
    s.press("Space")
    assert beat(s).tones["placed"] == []
    assert ["No beacon is on."] in [voiced(beat(s)) for _ in range(30)]   # after the way it sets off
    s.press("Space")
    s.settings.set("mute", True)
    assert spoken(s.press("Space")) == ["Sound is muted, so the drive has nothing to play."]


def test_choosing_the_raster_scan_another_part_or_leaving_ends_the_drive(s):
    s.press("Space")
    choose(s, "scan")
    assert s.drive_due() is None and s.shape.drive is None
    choose(s, "drive")
    s.press("Space")
    s.run("panel.go", item="shape:choice:whole", group="shape_choice")
    assert s.drive_due() is None and s.shape.drive is None
    s.run("panel.go", item="shape:tree:1", group="shape_choice")
    s.press("Space")
    assert s.drive_due() is not None
    r = s.press("Ctrl+I")
    assert s.shape is None and s.drive_due() is None and r.hum["placed"] is None


def test_the_coast_or_border_is_said_where_it_changes_once(s, monkeypatch):
    edges = iter(["", "", "", "France", "", "France", "France", "France", ""])
    monkeypatch.setattr(D, "edge_at", lambda *_a: next(edges, ""))
    monkeypatch.setattr(D, "WORDS_LETTER_S", 0.0)
    monkeypatch.setattr(D, "WORDS_START_S", 0.0)
    s.press("Space")
    said = [t for _ in range(9) for t in voiced(beat(s)) if "o'clock" not in t]
    assert said == ["Coast.", "Border with France."]   # a single beat of something else is passed over


# Following a beacon (P6-T40) -----------------------------------------------------------------------------------------

@pytest.fixture
def f(s):
    choose(s, "follow")
    return s


def off_the_nose(s):
    """Where the beacon is off the car's nose, right positive."""
    drive = s.shape.drive
    return (drive.car.bearing_to(drive.xy_at(drive.at_m)) - drive.car.heading + 180) % 360 - 180


def test_following_is_a_choice_of_its_own_with_only_its_speed(s):
    r = choose(s, "follow")
    assert spoken(r) == ["Following a beacon. Space starts and stops, and Ctrl+Space pauses. Hold Left or Right to steer, and keep the "
                         "beacon ahead of you."]
    assert listen(s) == ["Raster scan", "Roaming", "Tracing the edge", "Driving", "Selected, Following a beacon",
                         "Time to go round: 150 seconds", "Beacon ahead by: 3.5 seconds", "Directions in: degrees"]
    assert spoken(s.press("Down")) == ["Following a beacon is chosen in the Listen group, not the raster scan."]
    assert spoken(s.press("Left")) == ["Not moving. Space starts."]
    choose(s, "drive")
    assert spoken(s.press("Right")) == ["To steer, choose Following a beacon in the Listen group."]


def test_the_car_starts_facing_the_beacon_which_sounds_alone(f):
    assert voiced(f.press("Space"))[0].startswith("Travelling ")
    r = beat(f)
    [placed] = r.tones["placed"]
    assert placed["sound"] == "beacon_follow" and placed["pan"] == pytest.approx(0, abs=0.01) and placed["pitch"] > 0.99
    assert r.hum["placed"] is None and f.drive_due() == pytest.approx(D.FOLLOW_BEAT_S)


def test_holding_right_brings_a_beacon_on_the_right_to_the_centre_and_past_it(f):
    f.press("Space")
    beat(f)
    f.shape.drive.car.heading -= 60
    assert beat(f).tones["placed"][0]["pan"] > 0.7   # heard on the right
    f.press("Right")
    offs = []
    for _ in range(35):
        beat(f)
        offs.append(off_the_nose(f))
    assert offs[-1] < -20 and offs == sorted(offs, reverse=True)
    f.release()
    assert f.shape.drive.steer == 0


def test_the_wheel_builds_up_to_full_lock_and_straightens_quickly():
    car = D.Car(0.0, 0.0, 0.0, 1.0, 0.0)
    car.move(1, 1.0, D.LOCK_S / 2)
    assert car.lock == pytest.approx(0.5)
    for _ in range(3):
        car.move(1, 1.0, D.LOCK_S / 2)
    assert car.lock == 1.0
    before = car.heading
    car.move(1, 1.0, 0.1)
    assert car.heading - before == pytest.approx(D.FULL_LOCK_DEG_S * 0.1)
    car.move(0, 1.0, D.STRAIGHTEN_S)
    assert car.lock == pytest.approx(0.0)
    before = car.heading
    car.move(0, 1.0, 1.0)
    assert car.heading == before
    car.move(1, 1.0, 1.0)
    car.move(-1, 1.0, 0.1)
    assert car.lock == pytest.approx(-0.25)   # the other key does not first unwind this one


def test_a_tap_between_two_beats_counts_for_as_long_as_it_was_held(f):
    f.press("Space")
    beat(f)
    turned = []
    for held in (0.03, 0.06):
        before = f.shape.drive.car.heading
        f.press("Left")
        f.clock.now += held
        f.release()
        f.clock.now += 0.3
        f.run("drive.step")
        turned.append(turn_between(f.shape.drive.car.heading, before))
    assert 0 < turned[0] < turned[1]


def test_a_steered_lap_ends_with_the_fanfare_and_keeps_near_the_beacon(f):
    f.press("Space")
    beats, held, offs, gaps = 0, None, [], []
    while True:
        r = beat(f)
        beats += 1
        assert beats < 2000
        if "shape_finished" in r.earcons:
            break
        car, at = f.shape.drive.car, f.shape.drive.xy_at(f.shape.drive.at_m)
        off = off_the_nose(f)
        offs.append(abs(off))
        gaps.append(car.distance_to(at) / car.lead_m)
        want = None if abs(off) < 10 else "Right" if off > 0 else "Left"
        if want != held:
            f.press(want) if want else f.release()
            held = want
    assert 135 < beats * D.FOLLOW_BEAT_S < 157
    assert np.median(offs) < 20 and max(gaps) < 1.5
    assert f.shape.drive is None and r.tones["placed"] == [] and not f.release().announcements


def test_pausing_straightens_the_wheel_and_the_time_paused_is_not_driven(f):
    f.press("Space")
    beat(f)
    f.press("Right")
    beat(f)
    f.press("Ctrl+Space")
    drive = f.shape.drive
    at = (drive.at_m, drive.car.x, drive.car.y)
    assert drive.steer == 0 and drive.car.lock == 0 and not f.release().announcements
    f.clock.now += 60
    f.press("Space")
    f.run("drive.step")
    assert (drive.at_m, drive.car.x, drive.car.y) == pytest.approx(at)


def test_ctrl_end_moves_the_car_with_the_beacon(f):
    f.press("Space")
    beat(f)
    f.press("Ctrl+End")
    beat(f)
    drive = f.shape.drive
    assert drive.at_m > drive.six_m and abs(off_the_nose(f)) < 0.01


def test_starting_from_the_listen_group_goes_to_the_map_where_the_arrows_steer(f):
    r = f.run("panel.hear", item="shape:listen:follow", group="shape_listen")
    assert f.drive_due() is not None and r.focus == {"region": "map"}
    assert f.run("panel.hear", item="shape:listen:follow", group="shape_listen").focus is None


# What is said on the way, and the hours (P6-T41) ---------------------------------------------------------------------

def test_the_hours_are_the_lines_out_from_the_middle_said_at_every_crossing():
    shape = _diamond()
    drive = D.make(shape, shape.parts[0], 1000.0)
    hours = [drive.hour_crossed(drive.xy_at(drive.length_m * k / 500)) for k in range(500)]
    assert [h for h in hours if h] == list(range(1, 12))
    at_three = next(k for k, h in enumerate(hours) if h == 3)
    assert at_three / 500 == pytest.approx(0.25, abs=0.01)   # the east corner
    drive.jump(0.0)

    def go(bearing):
        r = math.radians(bearing)
        return drive.hour_crossed(shape.projection.forward(np.array([[math.sin(r) / 2, math.cos(r) / 2]]))[0])

    assert [go(b) for b in (5, 29, 31, 29, 31, 61, 59, 31, 29, 5, 355, 325)] == [
        None, None, 1, 1, 1, 2, 2, None, 1, None, 12, 11]
    drive.jump(0.0)   # beside the line started from, it is not said again; once clear of it, it is
    assert [go(b) for b in (359.99, 0.01, 359.99, 0.01, 5, 355)] == [None, None, None, None, None, 12]


def test_from_6_o_clock_the_next_hour_is_7(s):
    s.press("Ctrl+End")
    s.press("Space")
    said = [t for _ in range(130) for t in voiced(beat(s))]
    hours = [t for t in " ".join(said).replace("'", "").split(". ") if "oclock" in t]
    assert hours and hours[0].startswith("7")


def test_steering_keys_and_beats_do_not_cut_off_what_is_said_and_other_keys_do(f, monkeypatch):
    monkeypatch.setattr(D, "edge_at", lambda *_a: None)
    f.press("Space")
    f.shape.drive.to_say.append("Border with France.")
    assert not voiced(beat(f))   # not over the words said as it starts
    f.shape.drive.voice_free = 0.0
    r = beat(f)
    assert voiced(r) == ["Border with France."] and not r.stop_voice and not spoken(r)
    assert not f.press("Right").stop_voice and not beat(f).stop_voice and not f.release().stop_voice
    # One sentence at a time, each after the one before it has been heard.
    f.shape.drive.to_say += ["1 o'clock.", "Coast."]
    f.shape.drive.quiet_from = None   # not the way it travels, tested on its own
    waited = 0
    while not (now := voiced(beat(f))):
        waited += 1
    assert now == ["1 o'clock."] and waited * D.FOLLOW_BEAT_S > 1
    f.shape.drive.quiet_from = None
    assert not voiced(beat(f)) and ["Coast."] in [voiced(beat(f)) for _ in range(20)]
    assert f.press("Space").stop_voice


def test_two_seconds_without_steering_says_the_way_once(f, monkeypatch):
    monkeypatch.setattr(D, "edge_at", lambda *_a: None)
    monkeypatch.setattr(D.Drive, "hour_crossed", lambda *_a: None)
    f.press("Space")
    f.shape.drive.voice_free = 0.0
    f.shape.drive.quiet_from = f.clock()   # as after steering: the way it set off has just been said
    beat(f)

    def until_said(limit=100):
        for k in range(1, limit):
            if said := voiced(beat(f)):
                return k * D.FOLLOW_BEAT_S, said[0]
        return None

    drive = f.shape.drive
    seconds, said = until_said()
    seconds += 2 * D.FOLLOW_BEAT_S   # the beats before the count
    lat, lon = drive.projection.inverse(drive.car.x, drive.car.y)
    f.clock.now += 0.1
    f.run("drive.step")
    on = drive.projection.inverse(drive.car.x, drive.car.y)
    from mapcore.geo import geodesy
    degrees = int(said.split()[1])
    assert seconds == pytest.approx(2.0, abs=0.15) and said == f"Travelling {degrees} degrees."
    assert turn_between(degrees, geodesy.bearing_deg(lat, lon, *on)) < 1.1
    assert until_said() is None   # once, until it is steered again
    f.press("Right")
    assert until_said(40) is None   # not while the key is held
    f.release()
    assert until_said()[0] == pytest.approx(2.0, abs=0.15)
    f.press("Left")
    f.release()
    f.press("Ctrl+Space")
    f.clock.now += 30
    f.press("Space")
    assert until_said()[0] == pytest.approx(2.0, abs=0.15)   # the time paused does not count


def test_what_is_said_comes_from_half_way_to_the_left(s):
    s.press("Space")
    s.shape.drive.to_say, s.shape.drive.voice_free = ["Coast."], 0.0
    placed = beat(s).voice["placed"]
    assert placed["pan"] == pytest.approx(-0.5, abs=0.005) and not placed["behind"]


def test_it_sets_off_with_the_way_it_goes_said_only_once(f, monkeypatch):
    monkeypatch.setattr(D, "edge_at", lambda *_a: None)
    monkeypatch.setattr(D.Drive, "hour_crossed", lambda *_a: None)
    r = f.press("Space")
    [said] = voiced(r)
    assert r.voice["queue_s"] == D.SENTENCE_PAUSE_S and not spoken(r)
    assert abs(int(said.split()[1]) - f.shape.drive.car_bearing()) <= 1
    assert not any(voiced(beat(f)) for _ in range(80))   # not again after 2 seconds, as nothing has been steered


@pytest.mark.parametrize("style, item, said", [
    ("exact", "degrees", "170 degrees"), ("clock", "clock face", "6 o'clock"), ("points4", "4 compass points", "south"),
    ("points8", "8 compass points", "south"), ("points16", "16 compass points", "south")])
def test_the_units_of_directions_are_chosen_in_the_listen_group(f, style, item, said):
    d = choose(f, "bearing").dialog
    [field] = d["fields"]
    assert [c[0] for c in field["choices"]] == ["exact", "clock", "points4", "points8", "points16"]
    assert spoken(f.run(d["submit"], values={"shape_bearing": style})) == [f"Directions in: {item}."]
    assert f"Directions in: {item}" in listen(f)
    assert f._shape_travelling(170.0) == f"Travelling {said}."


def test_the_beacons_gap_is_set_in_tenths_from_nothing_to_ten_seconds(f):
    d = choose(f, "gap").dialog
    [field] = d["fields"]
    assert (field["value"], field["min"], field["max"], field["step"]) == (3.5, 0, 10, 0.1)
    assert spoken(f.run(d["submit"], values={"shape_follow_gap_s": 2.4})) == ["Beacon ahead by: 2.4 seconds."]
    assert f.run(d["submit"], values={"shape_follow_gap_s": 10.1}).error
    f.press("Space")
    drive = f.shape.drive
    assert drive.at_m == pytest.approx(drive.length_m / 150 * 2.4)


@pytest.mark.parametrize("gap", [0, 0.3, 1, 10])
def test_no_gap_ever_loses_the_beacon(f, gap):
    """Under about a second a turn is wider than the gap, so bends are missed, but the beacon is always met again."""
    f.settings.set("shape_follow_gap_s", gap)
    f.press("Space")
    held, offs, away = None, [], []
    for _ in range(1000):
        beat(f)
        drive = f.shape.drive
        off = drive.off_the_nose()
        offs.append(abs(off))
        away.append(drive.car.distance_to(drive.xy_at(drive.at_m)) / drive.speed_m_s)
        want = None if abs(off) < 10 else "Right" if off > 0 else "Left"
        if want != held:
            f.press(want) if want else f.release()
            held = want
    assert max(away) < 11 and (gap < 1 or np.median(offs) < 25)


def test_a_voice_still_loading_does_not_lose_the_way_it_sets_off(f):
    [said] = voiced(f.press("Space"))
    assert spoken(f.voice_problem("loading"))[0].endswith(said)


def test_without_the_spatial_voice_or_with_sound_muted_the_screen_reader_says_it(f):
    f.press("Space")
    beat(f)
    f.voice_problem("missing")
    f.shape.drive.to_say, f.shape.drive.voice_free = ["Coast."], 0.0
    r = beat(f)
    assert spoken(r) == ["Coast."] and r.voice is None


def test_the_tool_makes_the_fanfare(tmp_path):
    make_placeholder_sounds.main(["--out", str(tmp_path)])
    assert (tmp_path / "shape-finished.wav").stat().st_size > 40_000
