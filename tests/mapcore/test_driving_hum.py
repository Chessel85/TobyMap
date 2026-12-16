"""The driving hum (P5-T6f; NAV-14, UX 5.6): while driving, a low, quiet hum from straight ahead, its pitch rising with
the speed. It starts and stops with the drive, changes pitch at once with Ctrl+Page Up and Ctrl+Page Down, has its own
switch and volume in the Earcons tab, and Ctrl+M silences it. The click of each move stays."""
import wave

import pytest

from mapcore import settings as settings_mod
from mapcore.session import DRIVE_SPEEDS, HUM_BASE_SPEED, HUM_GAIN, HUM_PITCH, HUM_STOP_FALL, HUM_STOP_S, MapSession
from tools import make_hum_samples
from tools import make_placeholder_sounds

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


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


def step(s, clock):
    clock.now += s.drive_due()
    return s.run("drive.step")


def test_no_hum_until_driving_then_one_from_straight_ahead(session):
    r = session.press("Right")
    assert r.hum == {"placed": None}
    r = session.press("Ctrl+Up")
    placed = r.hum["placed"]
    assert placed["sound"] == "drive_hum" and placed["file"]["default"] == "drive-hum.wav"
    assert placed["relative_deg"] == 0 and placed["pan"] == 0 and not placed["behind"]
    assert placed["pitch"] == 0.5   # at 2 steps a second, an octave below its file (P5-T13w)
    assert placed["gain"] == pytest.approx(0.5)   # and half as loud
    assert HUM_PITCH == 0.5 and HUM_GAIN == 0.5


def test_each_move_keeps_the_hum_and_still_ticks(session, clock):
    first = session.press("Ctrl+Up").hum["placed"]
    r = step(session, clock)
    assert r.hum["placed"] == first
    assert "tick" in r.earcons


def test_it_stops_with_the_drive_falling_in_pitch_as_it_fades(session, clock):
    """P5-T13z: like an electric car slowing, over half a second, from the pitch it had; said once only."""
    session.press("Ctrl+Up")
    step(session, clock)
    r = session.press("Down")
    assert session.drive_due() is None
    assert r.hum == {"placed": None, "stop": {"seconds": HUM_STOP_S, "pitch": 0.5 * HUM_STOP_FALL}}
    assert HUM_STOP_S == 0.5
    assert session.press("Space").hum == {"placed": None}


def test_a_stop_at_a_faster_speed_falls_from_that_pitch(session, clock):
    session.press("Ctrl+Up")
    session.press("Ctrl+Page Up")
    pitch = MapSession.hum_pitch(3)
    r = session.press("Down")
    assert r.hum["stop"]["pitch"] == pytest.approx(pitch * HUM_STOP_FALL, abs=1e-6)


def test_switched_off_or_muted_the_hum_stops_at_once_and_the_stop_after_has_no_fall(session):
    session.press("Ctrl+Up")
    assert session.run("sound.mute").hum == {"placed": None}
    assert session.press("Down").hum == {"placed": None}
    session.run("sound.mute")
    session.press("Ctrl+Up")
    assert session.run("settings.set", field="earcon_on_drive_hum", value=False).hum == {"placed": None}
    assert session.press("Down").hum == {"placed": None}


def test_a_jump_ends_the_drive_and_the_hum(session):
    session.press("Ctrl+Up")
    r = session.run("goto.set", text="51.5, -0.1")
    assert session.drive_due() is None
    assert r.hum["placed"] is None


def test_the_pitch_rises_with_the_speed_at_once(session):
    session.press("Ctrl+Up")
    faster = session.press("Ctrl+Page Up").hum["placed"]["pitch"]
    assert faster > 0.5
    slower = session.press("Ctrl+Page Down").hum["placed"]["pitch"]
    assert slower == 0.5
    assert session.press("Ctrl+Page Down").hum["placed"]["pitch"] < 0.5


def test_every_speed_has_a_higher_pitch_than_the_one_below():
    pitches = [MapSession.hum_pitch(v) for v in DRIVE_SPEEDS]
    assert pitches == sorted(pitches) and len(set(pitches)) == len(pitches)
    assert MapSession.hum_pitch(HUM_BASE_SPEED) == HUM_PITCH
    # one to four semitones apart, so each step of speed is heard; never more than an octave from its base pitch
    for low, high in zip(pitches, pitches[1:]):
        assert 2 ** (0.9 / 12) < high / low < 2 ** (4 / 12)
    assert 0.5 * HUM_PITCH < pitches[0] and pitches[-1] <= 2.0 * HUM_PITCH


def test_its_own_switch_in_the_earcons_tab_silences_it(session):
    session.run("settings.set", field="earcon_on_drive_hum", value=False)
    r = session.press("Ctrl+Up")
    assert r.hum == {"placed": None}
    assert session.drive_due() is not None   # still driving
    r = session.run("settings.set", field="earcon_on_drive_hum", value=True)
    assert r.hum["placed"] is not None


def test_its_own_volume(session):
    session.run("settings.set", field="earcon_volume_drive_hum", value=40)
    assert session.press("Ctrl+Up").hum["placed"]["gain"] == pytest.approx(0.4 * HUM_GAIN)


def test_mute_silences_it_and_unmute_brings_it_back(session):
    session.press("Ctrl+Up")
    assert session.run("sound.mute").hum == {"placed": None}
    assert session.run("sound.mute").hum["placed"] is not None


def test_it_is_in_the_earcons_tab():
    tab = next(t for t in settings_mod.schema()["tabs"] if t["id"] == "earcons")
    row = next(e for e in tab["earcons"] if e["event"] == "drive_hum")
    assert row["label"] == "Driving hum"
    assert row["on"] == "earcon_on_drive_hum" and row["volume"] == "earcon_volume_drive_hum"


def _strongest_hz(mono, count):
    import numpy as np
    spectrum = np.abs(np.fft.rfft(mono))
    freqs = np.fft.rfftfreq(len(mono), 1 / make_hum_samples.RATE)
    return sorted(round(float(f)) for f in freqs[np.argsort(spectrum)[-count:]])


def test_three_low_samples_each_a_quiet_loop_with_no_join(tmp_path):
    """P5-T13x: from the deep drone, a single tone, an octave, and a fifth, an octave up in the file, so heard at
    75 Hz while driving at 2 steps a second, as the deep drone was."""
    assert make_hum_samples.main(["--out", str(tmp_path)]) == 0
    names = sorted(p.name for p in tmp_path.glob("hum-*.wav"))
    assert names == ["hum-low-1-single-tone.wav", "hum-low-2-octave.wav", "hum-low-3-fifth.wav"]
    made = make_hum_samples.samples()
    assert _strongest_hz(made["hum-low-1-single-tone.wav"], 1) == [150]
    assert _strongest_hz(made["hum-low-2-octave.wav"], 2) == [150, 300]
    assert _strongest_hz(made["hum-low-3-fifth.wav"], 2) == [150, 225]
    assert make_hum_samples.LOW_FILE_HZ * HUM_PITCH == make_hum_samples.LOW_HEARD_HZ == 75
    for mono in made.values():
        assert abs(mono).max() <= make_hum_samples.PEAK + 1e-6   # quiet
        # the end runs into the start: the jump across the join is no bigger than between neighbours
        steps = abs(mono[1:] - mono[:-1]).max()
        assert abs(mono[0] - mono[-1]) <= steps * 1.01


def test_the_default_hum_is_sample_one(tmp_path):
    make_placeholder_sounds.main(["--out", str(tmp_path)])
    with wave.open(str(tmp_path / "drive-hum.wav")) as w:
        made = w.readframes(w.getnframes())
    make_hum_samples.write(tmp_path / "whine.wav", make_hum_samples.soft_whine())
    with wave.open(str(tmp_path / "whine.wav")) as w:
        assert w.readframes(w.getnframes()) == made
