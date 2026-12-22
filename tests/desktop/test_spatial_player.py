"""The desktop's player for placed sounds (P2-T6b; AD-10, SON-1, SON-7, NFR-1). No sound device is opened."""
import math
import sys
import time

import numpy as np
import pytest

from desktop.audio import spatial
from desktop.audio.player import LATENCY_S, LIMIT, Mixer, RecordingSpatial, SpatialPlayer, read_mono
from desktop.sounds import SOUNDS
from mapcore.sound.scene import place


def loop_lowpass(x, cutoff_hz):
    """The original filter, one sample at a time, to check the quick one against."""
    a = math.exp(-2 * math.pi * cutoff_hz / spatial.RATE)
    y = x.astype(np.float64)
    for _ in range(2):
        out = np.empty_like(y)
        state = 0.0
        for i, v in enumerate(y):
            state = (1 - a) * v + a * state
            out[i] = state
        y = out
    return y


@pytest.mark.parametrize("cutoff", [600.0, 1500.0, 9000.0])
def test_the_quick_muffling_filter_gives_the_same_samples(cutoff):
    x = np.random.default_rng(3).standard_normal(3000).astype(np.float32)
    assert np.allclose(spatial.lowpass(x, cutoff), loop_lowpass(x, cutoff), atol=1e-5)


def level(x):
    return float(np.sqrt((x ** 2).mean()))


def info(sound="ding"):
    return {"event": sound, "custom": None, "default": f"{sound.replace('_', '-')}.wav"}


def scene(bearing, distance, mode="stereo"):
    p = place("ding", bearing, distance, 0.0, 1000.0, mode=mode).to_dict()
    p["file"] = info()
    return p


@pytest.fixture(scope="module")
def mono():
    return spatial.noise_bursts(count=1)


def test_the_pan_is_the_cores_equal_power_pan_as_web_audios_stereo_panner(mono):
    p = scene(60, 10)
    out = spatial.placed(mono, p)
    x = (p["pan"] + 1) / 2   # Web Audio: left gain cos(x pi / 2), right gain sin(x pi / 2)
    ratio = level(out[:, 1]) / level(out[:, 0])
    assert ratio == pytest.approx(math.sin(x * math.pi / 2) / math.cos(x * math.pi / 2), rel=1e-3)


@pytest.mark.parametrize("mode", ["stereo", "hrtf"])
def test_right_is_right_left_is_left_and_behind_is_lower(mono, mode):
    if mode == "hrtf" and not spatial.hrtf_available():
        pytest.skip("the KEMAR responses are not fetched")
    right, left = spatial.placed(mono, scene(90, 10, mode)), spatial.placed(mono, scene(270, 10, mode))
    assert level(right[:, 1]) > 2 * level(right[:, 0]) and level(left[:, 0]) > 2 * level(left[:, 1])
    assert len(spatial.placed(mono, scene(180, 10, mode))) > len(spatial.placed(mono, scene(0, 10, mode)))


def test_loudness_is_the_cores_gain(mono):
    near, far = spatial.placed(mono, scene(0, 10)), spatial.placed(mono, scene(0, 900))
    assert level(far) / level(near) < 0.5


@pytest.mark.parametrize("mode", ["stereo", "hrtf"])
def test_an_earcon_is_ready_to_play_well_within_50_ms(mode):
    if mode == "hrtf" and not spatial.hrtf_available():
        pytest.skip("the KEMAR responses are not fetched")
    player = SpatialPlayer(folder=SOUNDS, open_stream=False)
    path = SOUNDS / "bump.wav"
    p = scene(135, 500, mode)
    p["file"] = {"event": "blocked", "custom": None, "default": str(path)}
    player.render(p)   # the file read once, as the window does at the first sound
    times = []
    for _ in range(5):
        started = time.perf_counter()
        samples, failed = player.render(p)
        times.append((time.perf_counter() - started) * 1000)
    assert samples is not None and not failed
    assert sorted(times)[2] < 25, times


def test_several_sounds_play_at_once_each_at_its_own_loudness():
    mixer = Mixer()
    a = np.full((600, 2), 0.1, np.float32)
    b = np.full((300, 2), 0.3, np.float32)
    mixer.add(a)
    mixer.add(b)
    first = mixer.mix(256)
    assert np.allclose(first, 0.4)
    second = mixer.mix(256)
    assert np.allclose(second[:44], 0.4) and np.allclose(second[44:], 0.1)
    mixer.mix(256)
    assert not mixer.busy
    assert len(mixer.block_ms) == 3


def test_a_mix_past_full_loudness_is_turned_down_smoothly_not_cut_off_flat():
    """The crackle while driving (P5-T13v): the click, crossing sounds, the hum and the beacon together went past
    full loudness, and the mix was cut off flat. The limiter turns it down over a few frames instead, and back up."""
    mixer = Mixer()
    t = np.arange(4410) / 44100
    tone = np.sin(2 * np.pi * 220 * t).astype(np.float32)
    mixer.set_loop(np.stack([tone, tone], 1) * 0.4, 1.0, 1.0)
    for _ in range(4):
        mixer.mix(256)
    for _ in range(3):   # three loud sounds at once, as a click and two crossings
        mixer.add(np.stack([tone, tone], 1)[:2000] * 0.5)
    out = np.concatenate([mixer.mix(256) for _ in range(40)])[:, 0]
    assert np.abs(out).max() <= LIMIT + 1e-4      # turned down before it goes past
    assert (np.abs(out) >= 0.999).sum() < 8          # never a flat run at full loudness
    assert mixer.limit_gain == pytest.approx(1.0)    # and back up once they have finished
    steady = np.abs(np.diff(out[2500:]))
    assert steady.max() < 0.4 * 2 * np.pi * 220 / 44100 * 1.05   # the hum alone again, smooth


def test_the_limiter_changes_nothing_below_full_loudness():
    mixer = Mixer()
    mixer.add(np.full((600, 2), 0.9, np.float32))
    assert np.allclose(mixer.mix(256), 0.9) and mixer.limit_gain == 1.0


def test_mixing_eight_sounds_takes_a_small_part_of_each_block():
    mixer = Mixer()
    for k in range(8):
        mixer.add(np.random.default_rng(k).standard_normal((44100, 2)).astype(np.float32) * 0.05)
    for _ in range(100):
        mixer.mix(256)
    assert sorted(mixer.block_ms)[50] < 1.0   # a block lasts 5.8 ms


def test_with_no_sound_device_the_player_is_silent_and_says_so(monkeypatch):
    monkeypatch.setitem(sys.modules, "sounddevice", None)   # importing it now fails, as with no PortAudio
    player = SpatialPlayer(folder=SOUNDS)
    assert player.missing and player.stream is None
    p = scene(0, 10)
    p["file"] = {"event": "blocked", "custom": None, "default": "bump.wav"}
    assert player.play(p) == (False, False)


class FakeSoundDevice:
    """Stands in for sounddevice, so no sound device is opened (rule 5). `refuse` lists the
    host API names whose streams fail to open."""

    def __init__(self, apis, refuse=()):
        self._apis = apis
        self.refuse = set(refuse)
        self.opened: list[dict] = []

        fake = self

        class WasapiSettings:
            def __init__(self, auto_convert=False, exclusive=False):
                self.auto_convert, self.exclusive = auto_convert, exclusive

        class OutputStream:
            def __init__(self, device=None, extra_settings=None, **kw):
                api = "default" if device is None else fake._apis[0]["name"]
                if api in fake.refuse:
                    raise RuntimeError("Invalid sample rate")
                fake.opened.append({"api": api, "device": device, "extra": extra_settings, **kw})
                self.latency = 0.0235 if api != "default" else 0.1045

            def start(self):
                pass

        self.WasapiSettings, self.OutputStream = WasapiSettings, OutputStream

    def query_hostapis(self, index=None):
        return self._apis if index is None else self._apis[index]


WASAPI = [{"name": "Windows WASAPI", "default_output_device": 20}]


def test_the_player_uses_wasapi_shared_with_rate_conversion_when_there_is_one(monkeypatch):
    """MME, the route Windows picks by default, holds sound back about 105 ms; WASAPI about 24 ms
    (P2-T17e, NFR-1). Shared, so NVDA and other programs still play; Windows converts the rate. The
    buffer asked for is 30 ms, not "low", so the card never runs dry while a move is made (P5-T13v)."""
    fake = FakeSoundDevice(WASAPI)
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS)
    assert not player.missing
    [opened] = fake.opened
    assert opened["device"] == 20 and opened["latency"] == LATENCY_S == 0.03
    assert opened["extra"].auto_convert and not opened["extra"].exclusive
    assert player.route == "Windows WASAPI" and round(player.latency_ms) == 24


def test_if_wasapi_will_not_open_the_player_uses_the_default_route(monkeypatch):
    fake = FakeSoundDevice(WASAPI, refuse={"Windows WASAPI"})
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS)
    assert not player.missing
    [opened] = fake.opened
    assert opened["device"] is None and opened["extra"] is None
    assert player.route == "default"


def test_with_no_wasapi_the_player_uses_the_default_route(monkeypatch):
    """As on a Mac, where there is no WASAPI."""
    fake = FakeSoundDevice([{"name": "Core Audio", "default_output_device": 1}])
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS)
    assert [o["device"] for o in fake.opened] == [None] and player.route == "default"


def test_if_no_route_will_open_the_player_is_silent(monkeypatch):
    fake = FakeSoundDevice(WASAPI, refuse={"Windows WASAPI", "default"})
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS)
    assert player.missing and player.stream is None


def test_a_wav_file_is_read_as_mono_at_the_players_rate():
    mono = read_mono(SOUNDS / "bump.wav")
    assert mono.ndim == 1 and np.abs(mono).max() <= 1.0


def test_the_window_plays_placed_sounds_and_says_once_if_there_is_no_device(qtbot, test_pack, tmp_path):
    from desktop.announcer import RecordingAnnouncer
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow
    from mapcore.session import MapSession, Response

    spatial_player = RecordingSpatial()
    session = MapSession(packs=[test_pack], saved_state={"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000})
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path,
                   spatial=spatial_player)
    qtbot.addWidget(w)
    placed = session.place_sound("ding", 51.3, 1.2)
    w.handle(Response(sounds=[placed]))
    assert spatial_player.played == [placed]
    spatial_player.missing = True
    w.handle(Response(sounds=[placed]))
    w.handle(Response(sounds=[placed]))
    told = [t for t in w.announcer.texts if t.startswith("No sound device")]
    assert len(told) == 1


# The beacon's beat and the earcons, in the mixer (P2-T16h) ------------------------------------

def run_blocks(mixer, blocks, frames=256):
    return np.concatenate([mixer.mix(frames) for _ in range(blocks)])


def onsets(out, threshold=0.05):
    """The frames where a sound starts after silence."""
    loud = np.abs(out[:, 0]) > threshold
    return [i for i in range(len(loud)) if loud[i] and (i == 0 or not loud[max(0, i - 50):i].any())]


def test_the_beat_starts_at_the_next_block_and_keeps_exact_time():
    m = Mixer()
    m.mix(256)                                         # some time has passed
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 1000)
    out = run_blocks(m, 20)
    assert m.beats == [256, 1256, 2256, 3256, 4256, 5256]
    assert onsets(out) == [0, 1000, 2000, 3000, 4000, 5000]  # out starts at frame 256


def test_a_new_place_keeps_the_beat_and_is_heard_at_the_next_one():
    m = Mixer()
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 1000)
    run_blocks(m, 2)                                   # the first beat, at 0
    m.set_beat(np.ones((100, 2), np.float32) * -0.5, 1000)
    out = run_blocks(m, 6)                             # frames 512 to 2048
    assert m.beats == [0, 1000, 2000]
    assert out[1000 - 512, 0] == pytest.approx(-0.5)


def test_a_slow_window_never_delays_a_beat():
    """The beats are set by the frames mixed, not by any timer on the window's thread."""
    m = Mixer()
    m.set_beat(np.ones((10, 2), np.float32), 441)
    run_blocks(m, 100, frames=441)
    assert np.diff(m.beats).tolist() == [441] * 99


def test_stopping_the_beat_lets_the_last_one_finish():
    m = Mixer()
    m.set_beat(np.ones((600, 2), np.float32) * 0.5, 2000)
    m.mix(256)
    m.stop_beat()
    out = run_blocks(m, 10)
    assert m.beats == [0] and np.abs(out[:600 - 256, 0]).min() > 0.4 and not np.abs(out[600:, 0]).any()


def test_a_sound_in_place_of_a_beat_is_played_whole_then_the_beat_goes_on():
    # P6-T49: roaming's blocked sound, longer than the time between pulses.
    m = Mixer()
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 1000)
    m.mix(256)
    m.beat_once(np.ones((2500, 2), np.float32) * -0.4)
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 800)   # the next key's pulse does not take it away
    out = run_blocks(m, 22)                                # from frame 256
    assert m.beats == [0, 800, 3300, 4100, 4900, 5700]
    assert out[800 - 256:3300 - 256, 0] == pytest.approx(-0.4) and out[3300 - 256, 0] == pytest.approx(0.5)
    m.stop_beat()
    m.beat_once(np.ones((100, 2), np.float32))
    run_blocks(m, 1)
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 1000)
    assert run_blocks(m, 1)[0, 0] == pytest.approx(0.5)    # none kept from before it stopped


def test_a_beat_replaces_the_last_still_sounding():
    m = Mixer()
    m.set_beat(np.ones((3000, 2), np.float32) * 0.5, 1000)
    out = run_blocks(m, 12)
    assert out[:, 0].max() == pytest.approx(0.5)       # never two at once


def _level(value):
    return np.ones((20000, 2), np.float32) * value


def test_a_turn_moves_the_beat_sounding_through_its_places_on_time():
    """A turn in network mode (P5-T2i): each place is put in at its frame, the long beat sounding carries on from
    the same point in the new place, faded across one block, and is never louder than one beat."""
    m = Mixer()
    m.set_beat(_level(0.1), 100000)
    m.mix(256)                                         # the beat is sounding
    turn = m.start_turn()
    for i, value in enumerate((0.1, 0.2, 0.3)):
        assert m.steer(turn, i * 1024, _level(value), last=i == 2)
    out = run_blocks(m, 16)                            # frames 256 to 4352
    assert m.steered == [256, 1280, 2304]
    assert out[1280 - 256 + 256 + 10, 0] == pytest.approx(0.2)   # the block after the change: the new place
    assert out[2304 - 256 + 256 + 10, 0] == pytest.approx(0.3)
    fade = out[1280 - 256:1280, 0]                     # the block of the change: from 0.1 to 0.2, smoothly
    assert fade[0] == pytest.approx(0.1, abs=0.001) and np.all(np.diff(fade) >= -1e-6) and fade.max() <= 0.2001
    assert m.beats == [0]                              # the turn starts no beat of its own


def test_a_beat_during_a_turn_starts_from_where_the_turn_has_reached():
    m = Mixer()
    m.set_beat(np.ones((100, 2), np.float32) * 0.1, 2048)
    turn = m.start_turn()
    m.steer(turn, 0, np.ones((100, 2), np.float32) * 0.1)
    m.steer(turn, 1024, np.ones((100, 2), np.float32) * 0.2)
    m.steer(turn, 4096, np.ones((100, 2), np.float32) * 0.3, last=True)
    out = run_blocks(m, 12)
    assert out[2048, 0] == pytest.approx(0.2)          # the second beat, half way through the turn


def test_a_new_beat_finishes_a_turn_at_once():
    """A key pressed during a turn: its beacon replaces the turn's places, the one sounding too, and any places
    still to come are refused."""
    m = Mixer()
    m.set_beat(_level(0.1), 100000)
    m.mix(256)
    turn = m.start_turn()
    m.steer(turn, 0, _level(0.1))
    m.steer(turn, 2048, _level(0.2))
    m.mix(256)
    m.set_beat(_level(0.5), 100000)                    # the next key's beacon
    out = run_blocks(m, 12)
    assert out[300, 0] == pytest.approx(0.5) and out[:, 0].max() <= 0.5001   # at once, never the turn's 0.2
    assert not m.steer(turn, 4096, _level(0.3), last=True)


def test_the_player_hands_the_turn_to_the_mixer(tmp_path):
    """The places are made on a thread of their own, each from the core's placed sound."""
    import wave
    with wave.open(str(tmp_path / "beacon.wav"), "wb") as f:   # sounds/*.wav are not in git, so CI has none
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(spatial.RATE)
        f.writeframes(np.zeros(4410, dtype="<i2").tobytes())
    player = SpatialPlayer(folder=tmp_path, open_stream=False)
    player.stream = object()                           # as if the sound device were open
    frames = [{"at_s": i * 0.025, "placed": dict(place("beacon", 0, 0, i * 9.0, 1000).to_dict(),
                                                   file={"default": "beacon.wav", "gain": 1.0})} for i in range(11)]
    player.steer({"seconds": 0.25, "frames": frames})
    deadline = time.time() + 5
    while time.time() < deadline and len(player.mixer._steer) < 11:
        time.sleep(0.01)
    assert [s[0] for s in player.mixer._steer] == [round(i * 0.025 * spatial.RATE) for i in range(11)]


def test_an_earcon_plays_in_both_ears_at_its_volume_through_the_mixer():
    player = SpatialPlayer(folder=SOUNDS, open_stream=False)
    player.stream = object()                           # as if a device were open; none is
    played, failed = player.play_earcon({"event": "tick", "custom": None, "default": "click.wav", "gain": 0.5})
    assert played and not failed
    out = run_blocks(player.mixer, 40)
    mono = read_mono(SOUNDS / "click.wav")
    assert np.allclose(out[:, 0], out[:, 1])
    assert np.allclose(out[:len(mono), 0], np.clip(mono * 0.5, -1, 1), atol=1e-6)


def test_an_own_earcon_file_that_cannot_be_played_falls_back_and_says_so(tmp_path):
    bad = tmp_path / "mine.wav"
    bad.write_text("not a sound")
    player = SpatialPlayer(folder=SOUNDS, open_stream=False)
    player.stream = object()
    info = {"event": "tick", "custom": str(bad), "default": "click.wav"}
    assert player.play_earcon(info) == (True, True)
    assert player.play_earcon(info) == (True, True)    # its failure is kept, not read again


def test_ticks_close_together_each_play_whole():
    """A tick started again before the last has ended: both play in full, added together (15, 14.4)."""
    player = SpatialPlayer(folder=SOUNDS, open_stream=False)
    player.stream = object()
    info = {"event": "tick", "custom": None, "default": "click.wav"}
    player.play_earcon(info)
    player.mixer.mix(256)
    player.play_earcon(info)
    mono = read_mono(SOUNDS / "click.wav")
    out = run_blocks(player.mixer, 40)
    expected = np.zeros(len(out), np.float32)
    expected[:len(mono) - 256] += mono[256:]
    expected[:len(mono)] += mono
    assert np.allclose(out[:, 0], np.clip(expected, -1, 1), atol=1e-6)


def test_opened_in_the_background_anything_that_needs_the_device_waits_for_it(monkeypatch):
    """At a quick start the device is opened on a thread of its own (P4-T17r): the stream, and whether it is missing,
    are given only once it is open, so a sound at the start is never lost nor told as a missing device."""
    import threading

    fake = FakeSoundDevice(WASAPI)
    gate = threading.Event()
    opening = fake.OutputStream

    def slow(*a, **kw):
        gate.wait(5)
        return opening(*a, **kw)

    fake.OutputStream = slow
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS, open_stream="background")
    assert not player.wait_open(0.05)   # still opening
    threading.Timer(0.1, gate.set).start()
    assert player.stream is not None and not player.missing and player.route == "Windows WASAPI"


def test_opened_in_the_background_with_no_device_it_is_missing(monkeypatch):
    fake = FakeSoundDevice(WASAPI, refuse={"Windows WASAPI", "default"})
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    player = SpatialPlayer(folder=SOUNDS, open_stream="background")
    assert player.missing and player.stream is None


# The driving hum's loop, in the mixer (P5-T6f, NAV-14) -------------------------------------------

def _loop_tone(cycles=10, n=1000):
    """A sine that loops cleanly: cycles whole cycles in n frames, the same in both ears."""
    mono = np.sin(2 * np.pi * cycles * np.arange(n) / n).astype(np.float32)
    return np.stack([mono, mono], axis=1)


def _cycles_per_frame(out):
    """The tone's frequency in cycles a frame, from its upward zero crossings."""
    x = out[:, 0]
    ups = np.nonzero((x[:-1] < 0) & (x[1:] >= 0))[0]
    return (len(ups) - 1) / (ups[-1] - ups[0])


def test_the_loop_fades_in_plays_on_without_a_join_and_fades_out():
    m = Mixer()
    m.set_loop(_loop_tone(), 1.0, 0.5)
    out = run_blocks(m, 40)                          # 10,240 frames: the loop of 1,000 ten times over
    assert abs(out[0, 0]) < 0.01                       # faded in, no click
    steady = out[1000:, 0]
    assert np.abs(steady).max() == pytest.approx(0.5, abs=0.01)
    assert np.abs(np.diff(steady)).max() < 0.5 * 2 * np.pi * 10 / 1000 * 1.05   # no jump at any join
    m.stop_loop()
    out = run_blocks(m, 6)
    assert np.abs(out[-256:]).max() == 0 and m.looping is None   # faded out and gone
    assert np.abs(np.diff(out[:, 0])).max() < 0.05


def test_a_new_rate_raises_the_pitch_at_the_next_block_from_where_it_was():
    m = Mixer()
    m.set_loop(_loop_tone(), 1.0, 1.0)
    run_blocks(m, 10)
    assert _cycles_per_frame(run_blocks(m, 20)) == pytest.approx(0.01, rel=0.01)
    m.set_loop(_loop_tone(), 1.5, 1.0)                 # Ctrl+Page Up
    first = m.mix(256)
    out = run_blocks(m, 20)
    assert _cycles_per_frame(out) == pytest.approx(0.015, rel=0.01)
    assert np.abs(np.diff(np.concatenate([first, out])[:, 0])).max() < 2 * np.pi * 0.015 * 1.05   # no jump
    assert m.looping == {"rate": 1.5, "gain": 1.0, "stop": False}


def test_a_stop_with_a_glide_falls_in_pitch_as_it_fades_out_then_ends():
    """P5-T13z: like an electric car slowing, the loop falls to the rate given as it fades out over the seconds."""
    m = Mixer()
    m.set_loop(_loop_tone(), 1.0, 1.0)
    run_blocks(m, 20)
    m.stop_loop(0.5, 0.5)
    glide = run_blocks(m, round(0.5 * 44100 / 256) + 2)
    first, last = glide[:4410], glide[-6000:-1500]
    assert _cycles_per_frame(first) > _cycles_per_frame(last) * 1.3   # lower as it goes
    assert np.abs(first).max() > 3 * np.abs(last).max()                 # and quieter
    assert np.abs(np.diff(glide[:, 0])).max() < 2 * np.pi * 0.01 * 1.05  # smooth all the way
    assert m.looping is None and np.abs(glide[-256:]).max() == 0        # then gone


def test_a_new_drive_during_the_glide_carries_the_loop_on():
    m = Mixer()
    m.set_loop(_loop_tone(), 1.0, 1.0)
    run_blocks(m, 10)
    m.stop_loop(0.5, 0.5)
    run_blocks(m, 20)
    m.set_loop(_loop_tone(), 1.0, 0.5)
    out = run_blocks(m, 20)
    assert m.looping == {"rate": 1.0, "gain": 0.5, "stop": False}
    assert np.abs(out[-1000:, 0]).max() == pytest.approx(0.5, abs=0.02)


def test_the_hum_beside_a_beat_and_an_earcon():
    m = Mixer()
    m.set_loop(_loop_tone() * 0.1, 1.0, 1.0)
    m.set_beat(np.ones((100, 2), np.float32) * 0.5, 1000)
    m.add(np.ones((50, 2), np.float32) * 0.2)
    out = run_blocks(m, 20)
    assert m.beats[:3] == [0, 1000, 2000]
    assert out[2010, 0] == pytest.approx(0.5 + 0.1 * np.sin(2 * np.pi * 10 * 2010 / 1000), abs=0.01)


def test_the_player_loops_the_hum_placed_straight_ahead(tmp_path):
    import wave
    with wave.open(str(tmp_path / "drive-hum.wav"), "wb") as f:   # sounds/*.wav are not in git, so CI has none
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(spatial.RATE)
        f.writeframes((np.sin(2 * np.pi * 110 * np.arange(17640) / spatial.RATE) * 8000).astype("<i2").tobytes())
    player = SpatialPlayer(folder=tmp_path, open_stream=False)
    player.stream = object()                           # as if the sound device were open
    placed = dict(place("drive_hum", 0, 0, 0, 1000).to_dict(), file={"default": "drive-hum.wav", "gain": 0.6})
    placed.update(pitch=1.2, gain=0.6)
    assert player.hum(placed) == (True, False)
    assert player.mixer.looping == {"rate": 1.2, "gain": 0.6, "stop": False}
    loop = player.mixer._loop["samples"]
    assert len(loop) == 17640 and np.allclose(loop[:, 0], loop[:, 1])   # straight ahead: the same in both ears
    out = run_blocks(player.mixer, 80)[2000:]
    assert np.abs(np.diff(out[:, 0])).max() < 0.03   # smooth through the join
    player.stop_hum()
    assert player.mixer.looping["stop"]


def test_a_sweep_is_mixed_with_each_note_at_its_time_and_stopped_by_no_notes():
    # Shape mode's scan (P6-T27): the notes of a sweep, each at its at_s, as one sound that replaces a sweep playing.
    player = SpatialPlayer(folder=SOUNDS, open_stream=False)
    player.stream = object()   # as if the device were open; nothing is played
    notes = []
    for at_s in (0.0, 0.25):
        p = scene(90, 0, "stereo")
        p["file"] = {"event": "blocked", "custom": None, "default": str(SOUNDS / "bump.wav")}
        p["at_s"] = at_s
        notes.append(p)
    played, failed = player.sweep(notes)
    assert played and not failed and player.mixer.playing("sweep")
    one, _ = player.render(notes[0])
    sweep = next(s for s, _start, tag, _x in player.mixer._playing if tag == "sweep")
    assert len(sweep) == round(0.25 * spatial.RATE) + len(one)
    assert np.allclose(sweep[:len(one) // 2], one[:len(one) // 2])
    player.sweep([])
    assert not player.mixer.playing("sweep")


# The tones, sounds that never stop (P6-T39) -----------------------------------------------------------------------

def _tone_going_round(mode, steps=40, blocks=34):
    """A tone taken right round in steps of 0.2 seconds, as a drive's beacon: the mix, and the slowest block in ms."""
    from desktop.audio import player as player_mod, spatial as sp
    from mapcore.sound.scene import place_tone

    mixer = player_mod.Mixer()
    t = np.arange(sp.RATE) / sp.RATE
    mono = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    out = []
    for k in range(steps):
        p = place_tone("beacon_north", 360.0 * k / steps, 0.0, mode).to_dict()
        mixer.set_tones({"beacon_north": (mono, p["pitch"], sp.tone_response(p, player_mod.TONE_TAPS))}, round(0.2 * sp.RATE))
        out += [mixer.mix(256) for _ in range(blocks)]
    return mixer, np.concatenate(out)


@pytest.mark.parametrize("mode", ["stereo", "hrtf"])
def test_a_tone_glides_round_with_no_gap_and_no_click(mode):
    from desktop.audio import spatial as sp

    if mode == "hrtf" and not sp.hrtf_available():
        pytest.skip("no KEMAR responses here")
    mixer, out = _tone_going_round(mode)
    body = out[sp.RATE // 2:]
    level = np.sqrt((body[:len(body) // 1024 * 1024].reshape(-1, 1024, 2) ** 2).mean(axis=(1, 2)))
    assert level.min() > 0.4 * level.max()                 # heard at every moment
    # A 440 Hz tone moves at most 2 pi 440 / 44100 of its height a sample; a click would jump further.
    assert np.abs(np.diff(body, axis=0)).max() < 0.08 * np.abs(body).max()
    quarter, three = len(out) // 4, 3 * len(out) // 4      # to the right, then to the left
    for at, loud, quiet in ((quarter, 1, 0), (three, 0, 1)):
        part = np.abs(out[at - 2000:at + 2000]).mean(axis=0)
        # At 440 Hz the head shades the far ear only a little, so the KEMAR responses differ less than the pan.
        assert part[loud] > (1.2 if mode == "hrtf" else 1.5) * part[quiet]


def test_tones_left_out_fade_and_end():
    mixer, _out = _tone_going_round("stereo", steps=3)
    assert mixer.toning == {"beacon_north"}
    mixer.set_tones({}, 2000)
    assert mixer.toning == set()
    tail = np.concatenate([mixer.mix(256) for _ in range(10)])
    assert np.abs(tail[:256]).max() > 0.05 and np.abs(tail[2304:]).max() == 0.0
    assert np.abs(np.diff(tail, axis=0)).max() < 0.05


def test_a_held_keys_sounds_replace_each_other_without_a_click():
    # P6-T46: each new sound cut the last off part way through its wave, heard as a click with every beep.
    rate, block = 44100, 441
    t = np.arange(int(0.05 * rate)) / rate
    tone = np.sin(2 * np.pi * 880 * t) * np.minimum(1.0, np.minimum(t, 0.05 - t) / 0.005)
    tone = np.stack([tone, tone], axis=1).astype(np.float32) * 0.3

    def steepest(fade):
        mixer = Mixer()
        out = []
        for i in range(60):
            if i % 3 == 0:   # a key repeating every 30 ms
                mixer.add(tone, "sweep", fade=fade)
            out.append(mixer.mix(block))
        return float(np.abs(np.diff(np.concatenate(out)[:, 0])).max())

    smooth = 0.3 * 2 * np.pi * 880 / rate   # the steepest the tone itself goes
    assert steepest(True) < 2.1 * smooth   # two at once, one going and one coming
    assert steepest(False) > steepest(True) * 1.5


def test_a_sound_stopped_with_a_fade_ends_in_a_block():
    mixer = Mixer()
    mixer.add(np.ones((4410, 2), dtype=np.float32) * 0.5, "sweep")
    mixer.mix(441)
    mixer.stop("sweep", fade=True)
    last = mixer.mix(441)[:, 0]
    assert last[0] == pytest.approx(0.5) and last[-1] < 0.01 and not mixer.playing("sweep")
