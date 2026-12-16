r"""Record a drive's sound through a virtual sound cable, and find the crackles (P5-T13v; NAV-14, NFR-1).

    .venv\Scripts\python.exe tools\record_drive.py <pack> [--at lat,lon] [--speed 2] [--seconds 15]
                                                   [--cable "CABLE Two"] [--latency 0.03] [--out folder]

The desktop window is made off the screen, with no speech, on the pack given, with the real sound player and its
earcons. Its sound goes to the virtual cable's input, not to the speakers, and the cable's output is recorded at the
same time, so nothing is heard. N puts you on the road nearest --at in network mode, and Ctrl+Up drives along it,
with the beacon on, every half second; where the drive stops, Right and Ctrl+Up drive on, for --seconds.

It says:

* dropouts: places where the recording jumps, though the mixer's own sound there was smooth, so the sound card ran
  dry. Only stretches with the hum alone and the beacon are looked at, away from the clicks and the other sounds,
  whose own edges are sharp;
* how many of the mixer's samples were at full loudness, so cut off flat.

It needs a virtual sound cable such as VB-Audio's: its input as a playback device and its output as a recording
device under Windows WASAPI. On the PO's laptop "CABLE Two" carries sound; "CABLE One" records silence. --latency
is the sound card buffer asked for, in seconds, or "low"; the player's own is LATENCY_S. --out keeps the mixer's
sound and the recording as WAV files.
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RATE = 44100
AT = (50.9133, -1.3646)   # the Phase 5 checklist's driving place, step 11.1


def _device(sd, name: str, kind: str) -> int:
    for i, d in enumerate(sd.query_devices()):
        if name in d["name"] and sd.query_hostapis(d["hostapi"])["name"] == "Windows WASAPI" and d[kind] > 0:
            return i
    raise SystemExit(f"No WASAPI device named {name}.")


def dropouts(hum_only: np.ndarray, recorded: np.ndarray, mixed: np.ndarray) -> list[float]:
    """The seconds into the mixer's sound of each jump in the recording where only the hum and the beacon played."""
    n = 1 << int(np.ceil(np.log2(len(mixed) + len(recorded))))
    lag = int(np.argmax(np.fft.irfft(np.fft.rfft(recorded[:, 0], n) * np.conj(np.fft.rfft(mixed[:, 0], n)), n)
                        [:len(recorded)]))
    quiet = np.convolve(~hum_only, np.ones(1764), "same") == 0   # 20 ms from any other sound
    idx = np.nonzero(quiet)[0]
    idx = idx[(idx > 2) & (idx + lag + 2 < len(recorded))]
    found: list[int] = []
    for ch in (0, 1):
        x = recorded[:, ch]
        jump = np.abs(x[idx + lag + 1] - 2 * x[idx + lag] + x[idx + lag - 1])
        found += list(idx[jump > 0.01])
    places: list[int] = []
    for i in sorted(found):
        if not places or i - places[-1] > 4410:
            places.append(i)
    return [round(i / RATE, 2) for i in places]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--speed", type=float, default=2)
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--cable", default="CABLE Two")
    ap.add_argument("--latency", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    lat, lon = (float(v) for v in args.at.split(","))

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    import sounddevice as sd
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.audio.player import LATENCY_S, Mixer, SpatialPlayer
    from desktop.sounds import SoundPlayer
    from desktop.window import MainWindow
    from mapcore.session import MapSession

    latency = LATENCY_S if args.latency is None else args.latency if args.latency == "low" else float(args.latency)
    out_dev = _device(sd, f"{args.cable} input", "max_output_channels")
    in_dev = _device(sd, f"{args.cable} output", "max_input_channels")

    # The mixer's sound, and beside it whether anything but the hum and the beacon sounded in each frame.
    mixed: list[np.ndarray] = []
    others: list[np.ndarray] = []
    recorded: list[np.ndarray] = []
    mix = Mixer.mix

    def kept(self, frames):
        with self._lock:
            busy = np.zeros(frames, bool)
            for samples, at, tag, _fade in self._playing:
                if tag != "beacon":
                    busy[max(0, -at):max(0, -at) + max(0, len(samples) - max(0, at))] = True
        block = mix(self, frames)
        mixed.append(block.copy())
        others.append(busy)
        return block

    Mixer.mix = kept
    app = QApplication.instance() or QApplication([sys.argv[0]])
    session = MapSession(packs=[Path(args.pack)], saved_state={"lat": lat, "lon": lon, "zoom_m": 1000, "step_m": 100},
                         settings={"values": {"drive_speed": args.speed, "beacon_on": True, "beacon_interval_s": 0.5}})
    player = SpatialPlayer(open_stream=False)
    wasapi = sd.WasapiSettings(auto_convert=True)
    listen = sd.InputStream(samplerate=RATE, channels=2, dtype="float32", device=in_dev, extra_settings=wasapi,
                            callback=lambda data, _f, _t, _s: recorded.append(data.copy()))
    play = sd.OutputStream(samplerate=RATE, channels=2, dtype="float32", blocksize=256, latency=latency,
                           device=out_dev, extra_settings=wasapi,
                           callback=lambda data, frames, _t, _s: data.__setitem__(slice(None), player.mixer.mix(frames)))
    listen.start()
    play.start()
    player.stream = play
    print(f"The sound card holds {play.latency * 1000:.1f} ms.", flush=True)
    try:
        with tempfile.TemporaryDirectory() as folder:
            w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=SoundPlayer(player),
                           data_folder=Path(folder), spatial=player)
            w.show()
            w.map.setFocus()
            app.processEvents()

            def press(key, mods=Qt.KeyboardModifier.NoModifier) -> None:
                for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                    QApplication.sendEvent(w.map, QKeyEvent(kind, key, mods, "", False))

            on = session.store.network.nearest(lat, lon, "roads", within_m=200)
            if on is None:
                print("No road within 200 metres of the starting point.")
                return 1
            at = on.link.point_at(on.along_m)
            session._go_to(at[0], at[1], None, None)
            session.set_current_feature(on.link.feature)
            press(Qt.Key.Key_N)
            print(session.last_spoken, flush=True)
            end = time.perf_counter() + args.seconds
            while time.perf_counter() < end:
                if session.driving is None:
                    press(Qt.Key.Key_Right)
                    press(Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
                app.processEvents()
                time.sleep(0.001)
            press(Qt.Key.Key_Down)
            end = time.perf_counter() + 1
            while time.perf_counter() < end:
                app.processEvents()
                time.sleep(0.001)
            w.close()
    finally:
        play.stop()
        listen.stop()
        session.store.close()
        Mixer.mix = mix
    m, r = np.concatenate(mixed), np.concatenate(recorded)
    hum_only = ~np.concatenate(others)
    if args.out:
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in (("mixed.wav", m), ("recorded.wav", r)):
            with wave.open(str(folder / name), "wb") as f:
                f.setnchannels(2)
                f.setsampwidth(2)
                f.setframerate(RATE)
                f.writeframes((np.clip(data, -1, 1) * 32767).astype("<i2").tobytes())
    if not np.abs(r).max():
        print(f"The recording is silent: {args.cable} carries no sound. Try another cable with --cable.")
        return 1
    gaps = dropouts(hum_only, r, m)
    full = int((np.abs(m) >= 0.999).sum())
    print(f"Dropouts: {len(gaps)}" + (f", at {', '.join(f'{g:g}' for g in gaps)} seconds." if gaps else "."))
    print(f"Samples at full loudness: {full}.")
    return 1 if gaps or full else 0


if __name__ == "__main__":
    sys.exit(main())
