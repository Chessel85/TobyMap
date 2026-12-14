"""Time a drive with the beacon and the driving hum on (P5-T6f; NAV-14, NFR-1): does it ever fall behind?

The desktop window is made off the screen, with no speech, on the packs given. The sound player is the real one, with
its mixer, but no sound device: a thread of this tool stands in for the sound card, asking the mixer for a block of
256 frames every 5.8 milliseconds, as the card would, and timing each. The beacon is switched on, repeating every half
second, and N puts you on the road nearest --at in network mode; Ctrl+Up drives along it at --speed steps a second.
Where the drive stops at a junction with a choice, Right and Ctrl+Up drive on, so the drive lasts --seconds. Each
drive from Ctrl+Up to where it stops is a stretch. --stepping drives north in stepping mode instead, 100 metre steps.

It says:

* the moves made against the moves due, within each stretch after its first move;
* each move's time in the window, and the gaps between moves in a stretch against the interval;
* the mixer's time for each block, with the beat and the hum in it, against the 5.8 milliseconds a block lasts, and
  how often the sound card's thread fell four blocks behind its clock, past what a sound card's buffer holds;
* in how many blocks mixed while driving the hum was looping, and the pitches handed over.

Falling behind is: fewer than 95% of the moves due, a gap between moves over twice the interval, the sound card's
thread four blocks behind, or a block mixed while driving with no hum. --quiet (beacon and hum off) and --no-beacon
(the hum alone) make the same drive to compare with.

    .venv\\Scripts\\python.exe tools\\time_drive.py <pack>... [--at lat,lon] [--speed 20] [--seconds 20] [--stepping]
                                                         [--quiet] [--no-beacon]
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

AT = (50.9285, -1.3770)   # Spring Road and Chessel Avenue, Southampton (a P5-T1k check place)
BLOCK = 256


def _ms(values: list[float]) -> str:
    if not values:
        return "none"
    s = sorted(values)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return f"median {statistics.median(s):.2f} ms, 95th percentile {p95:.2f} ms, slowest {s[-1]:.2f} ms"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--speed", type=float, default=20)
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--stepping", action="store_true", help="drive in stepping mode, not along the network")
    ap.add_argument("--quiet", action="store_true", help="the beacon and the hum off: the same drive to compare with")
    ap.add_argument("--no-beacon", action="store_true", help="the hum alone, the beacon off")
    args = ap.parse_args(argv)
    lat, lon = (float(v) for v in args.at.split(","))

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.audio import spatial
    from desktop.audio.player import SpatialPlayer
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow
    from mapcore.session import MapSession

    app = QApplication.instance() or QApplication([sys.argv[0]])
    session = MapSession(packs=[Path(p) for p in args.packs],
                         saved_state={"lat": lat, "lon": lon, "zoom_m": 1000, "step_m": 100},
                         settings={"values": {"drive_speed": args.speed, "beacon_on": not (args.quiet or args.no_beacon),
                                              "beacon_interval_s": 0.5, "earcon_on_drive_hum": not args.quiet}})
    player = SpatialPlayer(open_stream=False)
    player.stream = object()   # as if a sound device were open: this tool's thread plays the card's part

    # The sound card: a block every BLOCK frames' time, each timed by the mixer itself (block_ms).
    stop = threading.Event()
    late_blocks = [0, None]   # times the card's thread fell four blocks behind its clock; set once it has begun
    humming = [0, 0]   # blocks mixed while driving, of those with the hum looping
    stretch = [0]      # each stretch of driving, from Ctrl+Up to where it stops, has its number

    def card() -> None:
        period = BLOCK / spatial.RATE
        due = time.perf_counter()
        while not stop.is_set():
            player.mixer.mix(BLOCK)
            if session.driving is not None and moves and moves[-1][2] == stretch[0]:   # once its first move is made
                humming[0] += 1
                humming[1] += player.mixer.looping is not None
            if late_blocks[1] is not None and time.perf_counter() - due > 4 * period:
                late_blocks[0] += 1   # four blocks behind: past what the card's buffer holds, so a gap is heard
            late_blocks[1] = True
            due += period
            wait = due - time.perf_counter()
            if wait > 0:
                time.sleep(wait)

    moves: list[tuple[float, float, int]] = []   # (start, ms, stretch) of each drive.step in the window
    hums: list[float] = []
    run = session.run

    def timed(name, **kw):
        t = time.perf_counter()
        r = run(name, **kw)
        if name == "drive.step":
            moves.append((t, (time.perf_counter() - t) * 1000, stretch[0]))
        if r.hum and r.hum["placed"]:
            hums.append(r.hum["placed"]["pitch"])
        return r
    session.run = timed

    with tempfile.TemporaryDirectory() as folder:
        w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(),
                       data_folder=Path(folder), spatial=player)
        w.show()
        w.map.setFocus()
        app.processEvents()

        def press(key, mods=Qt.KeyboardModifier.NoModifier) -> None:
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(w.map, QKeyEvent(kind, key, mods, "", False))

        if not args.stepping:
            on = session.store.network.nearest(lat, lon, "roads", within_m=200)
            if on is None:
                print("No road within 200 metres of the starting point.")
                return 1
            at = on.link.point_at(on.along_m)
            session._go_to(at[0], at[1], None, None)
            session.set_current_feature(on.link.feature)
            press(Qt.Key.Key_N)
            if session.world.network is None:
                print(f"N did not enter network mode: {session.last_spoken}")
                return 1
            print(f"In network mode: {session.last_spoken}", flush=True)
        threading.Thread(target=card, name="sound card", daemon=True).start()
        driving_s, restarts = 0.0, 0
        end = time.perf_counter() + args.seconds
        while time.perf_counter() < end:
            if session.driving is None:
                if restarts and not args.stepping:
                    press(Qt.Key.Key_Right)
                stretch[0] += 1
                press(Qt.Key.Key_Up, Qt.KeyboardModifier.ControlModifier)
                restarts += 1
                started = time.perf_counter()
            app.processEvents()
            time.sleep(0.001)
            if session.driving is not None:
                driving_s += time.perf_counter() - started
                started = time.perf_counter()
        press(Qt.Key.Key_Up)
        app.processEvents()
        stop.set()
        w.close()
    session.store.close()

    interval_ms = 1000 / args.speed
    # Within each stretch: the first move comes one interval after Ctrl+Up, then one each interval.
    gaps = [(b[0] - a[0]) * 1000 for a, b in zip(moves, moves[1:]) if a[2] == b[2]]
    long_gaps = [g for g in gaps if g > 2 * interval_ms]
    due = len(gaps) and sum(gaps) / interval_ms   # the moves due in the time between each stretch's first and last
    blocks = list(player.mixer.block_ms)
    block_budget = BLOCK / spatial.RATE * 1000
    print(f"Drove {driving_s:.1f} seconds at {args.speed:g} steps a second, in {restarts} stretches: "
          f"{len(moves)} moves; after each stretch's first, {len(gaps)} made of {due:.0f} due.")
    print(f"Each move in the window: {_ms([m for _t, m, _s in moves])}.")
    print(f"Gaps between moves, against {interval_ms:.0f} ms: {_ms(gaps)}; over twice the interval: {len(long_gaps)}.")
    print(f"The mixer, each block with the beat and the hum, against {block_budget:.1f} ms: {_ms(blocks)}; "
          f"blocks slower than they play: {sum(b > block_budget for b in blocks)}; the sound card's thread four "
          f"blocks behind: {late_blocks[0]} times.")
    print(f"The hum looping in {humming[1]} of {humming[0]} blocks mixed while driving; pitch handed over "
          f"{len(hums)} times, at {sorted(set(hums))}.")
    behind = (len(gaps) < 0.95 * due or long_gaps or late_blocks[0]
              or (not args.quiet and humming[1] < humming[0]))
    print("Fell behind." if behind else "Never fell behind.")
    return 1 if behind else 0


if __name__ == "__main__":
    sys.exit(main())
