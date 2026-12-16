"""Time moves round an area's border in network mode (P5-T13q; NFR-1): Up after Up through the session, as the keys
are pressed, round Hampshire from near Emsworth unless told otherwise.

The area is chosen as Enter in Bordering leaves it: its border nearest the starting point among the borders of its
layer, the area made current, then N. Each Up is timed from the key to the words handed back, the core's whole work
for the move. The search along the move's path for Passed over, which the shells run in the background, is timed
apart, after each move. A move must take under 150 milliseconds (NFR-1).

With --profile, the slowest moves are run again under the profiler and the functions that took the most time are
listed.

    .venv\\Scripts\\python.exe tools\\time_border.py <pack>... [--area Hampshire] [--at lat,lon] [--moves 40]
        [--type borders-counties] [--profile] [--quiet]
"""
from __future__ import annotations

import argparse
import cProfile
import io
import pstats
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

AT = (50.8460, -0.9450)   # near Emsworth, on Hampshire's border with West Sussex (checklist 9.1)
ALLOWED_MS = 150.0


def spoken(response) -> str:
    said = [a["text"] for a in response.announcements if a["channel"] == "speech"]
    if response.voice is not None and response.voice["text"] not in said:
        said.append(response.voice["text"])
    return " ".join(said)


def _summary(name: str, ms: list[float]) -> str:
    if not ms:
        return f"{name}: none."
    s = sorted(ms)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return (f"{name}: {len(s)} moves. Median {statistics.median(s):.1f} ms, 95th percentile {p95:.1f} ms, "
            f"slowest {s[-1]:.1f} ms. Over {ALLOWED_MS:.0f} ms: {sum(1 for v in s if v > ALLOWED_MS)}.")


def enter(session, area_name: str, network_type: str, lat: float, lon: float) -> str:
    """Put the session on the area's border nearest (lat, lon), the area current, and press N."""
    nets = session.store.network
    found = {}

    def accept(k):
        for side in (k.left, k.right):
            f = session.store.feature(side) if side is not None else None
            if f is not None and f.name == area_name:
                found["id"] = f.id
                return True
        return False

    on = nets.nearest(lat, lon, network_type, within_m=20000.0, accept=accept)
    if on is None:
        raise SystemExit(f"No border of {area_name} in {network_type} within 20 kilometres of {lat}, {lon}.")
    area = on.link.left if accept_name(session, on.link.left, area_name) else on.link.right
    session._go_to(on.lat, on.lon, None, None)
    session.set_current_feature(area)
    r = session.run("network.toggle")
    if session.world.network is None:
        raise SystemExit(f"Network mode did not start: {spoken(r)}")
    return spoken(r)


def accept_name(session, identifier, name: str) -> bool:
    f = session.store.feature(identifier) if identifier is not None else None
    return f is not None and f.name == name


def background_ms(session) -> float | None:
    """The search along the last move's path, run to the end as the desktop's thread runs it; None if none."""
    if session.crossed_job() is None:
        return None
    t = time.perf_counter()
    session.crossed_more(budget_s=1e9)
    return (time.perf_counter() - t) * 1000.0


def desktop_walk(args, lat: float, lon: float) -> int:
    """The same walk through the desktop window, off the screen, with no sound or speech: each Up timed from its
    press to the first word handed to the screen reader or the spatial voice, and to when the window has handled
    the key, then --gap milliseconds of the window's own events, the drawing among them, as someone listening."""
    import os
    import tempfile
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    from desktop.announcer import RecordingAnnouncer
    from desktop.sounds import RecordingSounds
    from desktop.window import MainWindow
    from mapcore.session import MapSession

    app = QApplication.instance() or QApplication([sys.argv[0]])
    session = MapSession(packs=list(args.packs), saved_state={"lat": lat, "lon": lon, "zoom_m": 25000,
                                                               "step_m": 1000})
    announcer = RecordingAnnouncer()
    first = [None]
    speak = announcer.speak

    def noted(*a, **k):
        if first[0] is None:
            first[0] = time.perf_counter()
        return speak(*a, **k)
    announcer.speak = noted
    core = [0.0]
    run = session.run
    prof = cProfile.Profile() if args.profile else None

    def timed_run(*a, **k):
        t = time.perf_counter()
        if prof is not None and a and a[0] == "move.north":
            prof.enable()
        try:
            return run(*a, **k)
        finally:
            if prof is not None:
                prof.disable()
            core[0] += (time.perf_counter() - t) * 1000.0
    session.run = timed_run
    with tempfile.TemporaryDirectory() as folder:
        w = MainWindow(session=session, announcer=announcer, sounds=RecordingSounds(), data_folder=Path(folder))
        w.show()
        w.map.setFocus()
        app.processEvents()

        busy = [""]

        def press(key) -> tuple[float | None, float]:
            first[0] = None
            core[0] = 0.0
            import threading
            names = sorted(t.name for t in threading.enumerate() if t is not threading.main_thread()
                           and t.name not in ("map drawing", "problem watch"))
            busy[0] = ", ".join(names + ([] if w.map.drawing_done() else ["a drawing"])) or "nothing"
            t = time.perf_counter()
            for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QApplication.sendEvent(w.map, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier, "", False))
            handled = (time.perf_counter() - t) * 1000.0
            took = None if first[0] is None else (first[0] - t) * 1000.0
            until = time.perf_counter() + args.gap / 1000.0
            while time.perf_counter() < until:
                app.processEvents()
                time.sleep(0.005)
            return took, handled

        lat0, lon0 = lat, lon
        enter_words = enter_only(session, args.area, args.type, lat0, lon0)
        took, _h = press(Qt.Key.Key_N)
        print(f"N: {took if took is not None else float('nan'):.0f} ms to the first word: {session.last_spoken}")
        firsts, handled, cores = [], [], []
        for n in range(1, args.moves + 1):
            took, h = press(Qt.Key.Key_Up)
            if took is None:
                print(f"Move {n}: nothing said.")
                continue
            firsts.append(took)
            handled.append(h)
            cores.append(core[0])
            if not args.quiet or took > ALLOWED_MS:
                print(f"Move {n}, {took:.0f} ms to the first word, {h:.0f} ms to handle the key, of which the "
                      f"core {core[0]:.0f} ms; running when pressed: {busy[0]}: {session.last_spoken}", flush=True)
        print(_summary("Up in the desktop window, press to the first word", firsts))
        print(_summary("Up in the desktop window, press to the key handled", handled))
        print(_summary("Up in the desktop window, the core's part", cores))
        if prof is not None:
            out = io.StringIO()
            pstats.Stats(prof, stream=out).sort_stats("cumulative").print_stats(45)
            print(out.getvalue())
        w.close()
    session.store.close()
    return 0 if enter_words is not None else 1


def enter_only(session, area_name: str, network_type: str, lat: float, lon: float):
    """Put the session on the area's border nearest (lat, lon), the area current, ready for N."""
    nets = session.store.network
    on = nets.nearest(lat, lon, network_type, within_m=20000.0,
                      accept=lambda k: accept_name(session, k.left, area_name) or accept_name(session, k.right,
                                                                                               area_name))
    if on is None:
        raise SystemExit(f"No border of {area_name} in {network_type} within 20 kilometres of {lat}, {lon}.")
    area = on.link.left if accept_name(session, on.link.left, area_name) else on.link.right
    session._go_to(on.lat, on.lon, None, None)
    session.set_current_feature(area)
    return area


def main(argv=None) -> int:
    from mapcore.session import MapSession

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--area", default="Hampshire")
    ap.add_argument("--type", default="borders-counties")
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--moves", type=int, default=40)
    ap.add_argument("--profile", action="store_true", help="run the slowest moves again under the profiler")
    ap.add_argument("--quiet", action="store_true", help="leave out the line for each move")
    ap.add_argument("--desktop", action="store_true", help="walk through the desktop window instead")
    ap.add_argument("--gap", type=int, default=500, help="milliseconds waited after each Up (--desktop)")
    args = ap.parse_args(argv)
    lat, lon = (float(v) for v in args.at.split(","))
    if args.desktop:
        return desktop_walk(args, lat, lon)
    session = MapSession(packs=list(args.packs), saved_state={"lat": lat, "lon": lon, "zoom_m": 25000,
                                                               "step_m": 1000})
    session.start()
    print(f"Entered: {enter(session, args.area, args.type, lat, lon)}")
    moves, searches, places = [], [], []
    for n in range(1, args.moves + 1):
        before = (session.world.network.junction, session.world.network.link, session.world.network.along_m,
                  session.world.network.chosen, session.world.network.came, session.world.network.area,
                  session.world.network.area_left, session.world.network.towards_end)
        t = time.perf_counter()
        r = session.run("move.north")
        ms = (time.perf_counter() - t) * 1000.0
        if "blocked" in r.earcons and not spoken(r):
            print(f"Move {n}: blocked.")
            break
        bg = background_ms(session)
        moves.append(ms)
        if bg is not None:
            searches.append(bg)
        places.append((ms, n, before, (session.world.lat, session.world.lon)))
        if not args.quiet:
            extra = "" if bg is None else f", Passed over search {bg:.0f} ms"
            print(f"Move {n}, {ms:.0f} ms{extra}, at {session.world.lat:.5f}, {session.world.lon:.5f}: {spoken(r)}")
    print(_summary("Up, key to words", moves))
    print(_summary("Passed over's search, in the background", searches))
    if args.profile and places:
        slowest = sorted(places, key=lambda p: p[0], reverse=True)[:3]
        prof = cProfile.Profile()
        for _ms, n, before, _at in slowest:
            state = session.world.network
            (state.junction, state.link, state.along_m, state.chosen, state.came, state.area, state.area_left,
             state.towards_end) = before
            session._panel_cache = None
            prof.enable()
            session.run("move.north")
            prof.disable()
            print(f"Move {n} again under the profiler.")
        out = io.StringIO()
        pstats.Stats(prof, stream=out).sort_stats("cumulative").print_stats(40)
        print(out.getvalue())
    session.store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
