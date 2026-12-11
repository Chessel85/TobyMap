"""Time the network in the store (P5-T2a; NFR-1): a walk of junction to junction moves on real packs.

Each move, as network mode will make it: from a junction, choose a link other than the way you came (at random,
the same each run), find the next stop point or junction along it, read that junction with its links, and ask
whether travel carries on in another pack. Also the nearest point on a road to the walk's points, as entering
network mode asks. The time of each is said: the median, the 95th percentile and the slowest, for the first moves
into new pack tiles and for all.

A move must leave most of the 150 milliseconds for speech (NFR-1).

Then, with --desktop (P5-T2t), the whole of each move through the desktop window, as the keys are pressed: the
window made off the screen, with no sound or speech; N on the road at the starting point, and at each junction
Right once or twice (at random, the same each run, so sometimes the way you came) and Up. Each key is timed from
its press to the first word handed to the screen reader or the spatial voice; the spatial voice's own time to
make each label (Right's words, P5-T2j) is said apart. After each Up the walk waits --gap
milliseconds (500), and 150 after each Right, as someone listening would, so the map's drawing runs between keys as
it does in use. 95% of moves must take under 150 milliseconds (NFR-1). tools/time_network_web.py makes the same walk in Chromium and Firefox.

    .venv\\Scripts\\python.exe tools\\time_network.py <pack>... [--moves 200] [--at lat,lon] [--type roads] [--desktop] [--gap 500]
"""
from __future__ import annotations

import argparse
import os
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mapcore.packs.pack import Pack  # noqa: E402
from mapcore.store.store import Store  # noqa: E402

AT = (50.9285, -1.3770)   # Spring Road and Chessel Avenue, Southampton (a P5-T1k check place)
STOPS = ("bus stop", "pedestrian crossing", "level crossing", "station", "bridge", "tunnel", "culvert")


def _said(name: str, times: list[float]) -> str:
    if not times:
        return f"{name}: none."
    ms = sorted(t * 1000 for t in times)
    p95 = ms[min(len(ms) - 1, int(round(0.95 * (len(ms) - 1))))]
    return (f"{name}: {len(ms)} times. Median {statistics.median(ms):.2f} ms, "
            f"95th percentile {p95:.2f} ms, slowest {ms[-1]:.2f} ms.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--moves", type=int, default=200)
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--type", default="roads")
    ap.add_argument("--desktop", action="store_true", help="walk through the desktop window instead (P5-T2t)")
    ap.add_argument("--gap", type=int, default=500, help="milliseconds waited after each Up (--desktop)")
    args = ap.parse_args(argv)
    lat, lon = (float(v) for v in args.at.split(","))
    if args.desktop:
        return desktop_walk(args.packs, lat, lon, args.moves, args.gap)

    t0 = time.perf_counter()
    store = Store([Pack(p) for p in args.packs])
    print(f"Packs opened in {(time.perf_counter() - t0) * 1000:.0f} ms.")
    nets = store.network
    rng = random.Random(5)

    t0 = time.perf_counter()
    on = nets.nearest(lat, lon, args.type, within_m=200)
    first = time.perf_counter() - t0
    if on is None:
        print("No link within 200 metres of the starting point.")
        return 1
    print(f"Nearest link to the start: {on.link.name or on.link.kind}, {on.away_m:.0f} metres away, "
          f"in {first * 1000:.1f} ms, reading its first records.")
    junction = nets.junction(nets.next_along(on.link, on.along_m, True).junction)
    came = on.link
    moves, new_tiles, nearest_times, joins = [], [], [], 0
    seen: set = set()
    names: list[str] = []
    for _ in range(args.moves):
        t0 = time.perf_counter()
        ends = [e for e in junction.ends if e.link.id.number != came.id.number] or list(junction.ends)
        end = rng.choice(ends)
        nxt = nets.next_along(end.link, 0.0 if end.at_start else end.link.length_m, end.at_start, stops=STOPS)
        if nxt.junction is not None:
            arrived = nets.junction(nxt.junction)
            joined = nets.join(arrived, end.link) if arrived is not None else None
            if joined is not None and joined.junction is not None:
                arrived = joined.junction
                joins += 1
        else:
            # A stop point: carry on to the junction beyond it, as Up again would.
            arrived = nets.junction(nets.next_along(end.link, nxt.along_m, end.at_start).junction)
        took = time.perf_counter() - t0
        tile = (arrived.id.pack, arrived.id.x, arrived.id.y) if arrived is not None else None
        (new_tiles if tile not in seen else moves).append(took)
        seen.add(tile)
        if arrived is None:
            print("A junction could not be read; the walk stops.")
            break
        names.append(end.link.name or end.link.kind)
        t0 = time.perf_counter()
        nets.nearest(arrived.lat + 0.0002, arrived.lon, args.type)
        nearest_times.append(time.perf_counter() - t0)
        junction, came = arrived, end.link
    print(f"Walked {len(names)} moves over {len(seen)} pack tiles, joining another pack {joins} times; "
          f"the last roads: {', '.join(names[-5:])}.")
    print(_said("Moves into a pack tile not read before", new_tiles))
    print(_said("Moves within pack tiles already read", moves))
    print(_said("All moves", new_tiles + moves))
    print(_said("Nearest point on a link, 20 metres from each junction", nearest_times))
    if store.problems:
        print("Problems: " + "; ".join(store.problems))
    store.close()
    return 0


RIGHT_GAP_MS = 150   # waited after each Right, on the desktop and in the browsers


def walk_keys(moves: int, seed: int = 5) -> list[int]:
    """How many times Right is pressed before each Up: once or twice, the same each run, on the desktop and in the
    browsers."""
    rng = random.Random(seed)
    return [rng.choice((1, 2)) for _ in range(moves)]


def nfr1(name: str, ms: list[float]) -> str:
    """The NFR-1 check: 95% under 150 milliseconds."""
    if not ms:
        return f"{name}: none."
    under = sum(m < 150 for m in ms)
    return (f"{name}: {under} of {len(ms)} under 150 ms ({100 * under / len(ms):.1f}%), "
            f"{'meets' if under >= 0.95 * len(ms) else 'does not meet'} NFR-1.")


def desktop_walk(packs, lat: float, lon: float, moves: int, gap_ms: int) -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.audio.player import SpatialPlayer
    from desktop.audio.voice import SpatialVoice
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow
    from mapcore.session import MapSession

    app = QApplication.instance() or QApplication([sys.argv[0]])
    t0 = time.perf_counter()
    session = MapSession(packs=[Path(p) for p in packs],
                         saved_state={"lat": lat, "lon": lon, "zoom_m": 1000, "step_m": 100})
    announcer = RecordingAnnouncer()
    # The real spatial voice, its words made by Piper, with no sound device opened: its own record says how long
    # each label took from being asked for to being ready to play.
    spatial = SpatialPlayer(open_stream=False)
    voice = SpatialVoice(spatial)
    first = [None]

    def noted(f):
        def wrapped(*a, **k):
            if first[0] is None:
                first[0] = time.perf_counter()
            return f(*a, **k)
        return wrapped
    announcer.speak = noted(announcer.speak)
    voice.say = noted(voice.say)
    with tempfile.TemporaryDirectory() as folder:
        w = MainWindow(session=session, announcer=announcer, sounds=RecordingSounds(), data_folder=Path(folder),
                       spatial=spatial, voice=voice)
        w.show()
        w.map.setFocus()
        app.processEvents()
        print(f"Window made in {(time.perf_counter() - t0) * 1000:.0f} ms.", flush=True)

        def press(key, wait_ms: int = 0) -> float | None:
            first[0] = None
            t = time.perf_counter()
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(w.map, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier, "", False))
            took = None if first[0] is None else (first[0] - t) * 1000
            voice.wait()   # the spatial voice's words made, as in the browsers, so none is cut short
            until = time.perf_counter() + wait_ms / 1000
            while True:   # the window's own events, the drawing's frames among them, while you listen
                app.processEvents()
                if time.perf_counter() >= until:
                    break
                time.sleep(0.005)
            return took

        while voice.state == "loading":
            app.processEvents()
            time.sleep(0.05)
        print(f"Spatial voice {voice.state}.", flush=True)
        on = session.store.network.nearest(lat, lon, "roads", within_m=200)
        if on is None:
            print("No road within 200 metres of the starting point.")
            return 1
        at = on.link.point_at(on.along_m)
        session._go_to(at[0], at[1], None, None)   # as Enter on the road in Nearby leaves you
        session.set_current_feature(on.link.feature)
        entered = press(Qt.Key.Key_N, gap_ms)
        if session.world.network is None:
            print(f"N did not enter network mode: {session.last_spoken}")
            return 1
        print(f"N: {entered:.0f} ms to the first word, \"{session.last_spoken}\"", flush=True)
        if not session.world.network.at_junction:
            press(Qt.Key.Key_Up, gap_ms)   # to the first junction
        ups, rights, silent, names = [], [], 0, []
        for r in walk_keys(moves):
            for _ in range(r):
                ms = press(Qt.Key.Key_Right, RIGHT_GAP_MS)
                if ms is not None:
                    rights.append(ms)
            ms = press(Qt.Key.Key_Up, gap_ms)
            if ms is None:
                silent += 1
            else:
                ups.append(ms)
                names.append(session.last_spoken)
        print(f"Walked {len(ups)} moves; {silent} Up presses said nothing. The last said: "
              f"\"{names[-1] if names else ''}\"")
        print(_said("Up, to the next junction, press to the first word", [m / 1000 for m in ups]))
        print(nfr1("Up", ups))
        print(_said("Right, a link chosen, press to its words handed to the spatial voice", [m / 1000 for m in rights]))
        print(_said("The spatial voice, each label from being asked for to ready to play",
                    [t["ms"] / 1000 for t in voice.timings]))
        w.close()
    session.store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
