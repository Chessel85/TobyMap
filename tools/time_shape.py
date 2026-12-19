r"""How long shape mode takes to open on large areas, in the desktop version and the browsers (P6-T25c, P6-T26).

    .venv\Scripts\python.exe tools\time_shape.py desktop <world.pack> [--areas canada,russia,usa]
    .venv\Scripts\python.exe tools\time_shape.py web <world.pack> [--browser chromium] [--browser firefox]

Each area is opened at a scale wide enough that the country is the current area, then Ctrl+I is pressed. Two times
are given: until shape mode is said, and until the measures are worked out, which for a large area happens in the
background (the core says "The shape of ... is worked out."). The web version downloads the pack into a new
browser profile first, as a first visit does, then opens each area from storage.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# (name, lat, lon): a point inside each country, at a scale where the country is the area said first.
AREAS = {"canada": ("Canada", 56.0, -100.0), "russia": ("Russia", 60.0, 90.0),
         "usa": ("United States", 39.0, -98.0), "norway": ("Norway", 61.0, 9.0)}
ZOOM_M = 2_500_000


def _state(lat: float, lon: float) -> dict:
    return {"lat": lat, "lon": lon, "zoom_m": ZOOM_M, "step_m": 100000}


def run_desktop(pack: Path, areas: list[str]) -> None:
    from mapcore.session import MapSession

    for key in areas:
        name, lat, lon = AREAS[key]
        s = MapSession(packs=[pack], saved_state=_state(lat, lon))
        s.start()
        s.map_size = (1200, 800)
        t = time.perf_counter()
        r = s.press("Ctrl+I")
        said = time.perf_counter() - t
        while r.background:
            job = s.crossed_job()
            if job is None:
                break
            r = s.crossed_finish(job, s.crossed_search(job))
        done = time.perf_counter() - t
        area = s.shape.area.name if s.shape is not None else "no area"
        print(f"Desktop, {name} ({area}): shape mode said in {said:.2f} s, measures worked out in {done:.2f} s.",
              flush=True)
        s.store.close()


def run_web(pack: Path, areas: list[str], browsers: list[str]) -> None:
    import functools
    import http.server
    import threading

    sys.path.insert(0, str(ROOT / "tools"))
    import quiet_browser
    import serve_web
    import stage_web
    from playwright.sync_api import sync_playwright

    stage_web.stage()
    serve_web.Handler.pack, serve_web.Handler.packs = pack.resolve(), []
    handler = functools.partial(serve_web.Handler, directory=str(serve_web.WEB))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    try:
        with sync_playwright() as p:
            for browser in browsers:
                profile = tempfile.mkdtemp()
                context = getattr(p, browser).launch_persistent_context(
                    profile, viewport={"width": 1200, "height": 800}, **quiet_browser.launch_options(browser))
                try:
                    page = context.new_page()
                    t = time.perf_counter()
                    page.goto(url)
                    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)",
                                           timeout=1_800_000, polling=200)
                    print(f"{browser.capitalize()}: the pack downloaded and ready in {time.perf_counter() - t:.0f} s.",
                          flush=True)
                    page.close()
                    for key in areas:
                        name, lat, lon = AREAS[key]
                        saved = json.dumps({"settings": {"values": {}, "keys": {}}, "state": _state(lat, lon)})
                        page = context.new_page()
                        page.add_init_script(f"localStorage.setItem('tobymap', {json.dumps(saved)});")
                        page.goto(url)
                        page.wait_for_function("window.tobymap && window.tobymap.ready", timeout=600_000, polling=100)
                        page.wait_for_timeout(3000)   # the voice and sounds load after the start
                        page.focus("#map")
                        before = page.evaluate("window.tobymap.announcements.length")
                        t = time.perf_counter()
                        page.keyboard.press("Control+i")
                        try:
                            page.wait_for_function(f"window.tobymap.announcements.slice({before})"
                                                   ".some(a => a.text.startsWith('Shape mode: '))", timeout=120_000,
                                                   polling=20)
                        except Exception:
                            said = page.evaluate("window.tobymap.announcements.slice(-5).map(a => a.text)")
                            print(f"{browser.capitalize()}, {name}: shape mode was not said in 2 minutes. "
                                  f"Said last: {said}. Error: {page.evaluate('window.tobymap.error')}", flush=True)
                            page.close()
                            continue
                        said = time.perf_counter() - t
                        page.wait_for_function(
                            f"window.tobymap.announcements.slice({before}).some(a => a.text.startsWith('The shape of')"
                            " || (a.text.startsWith('Shape mode: ') && !a.text.includes('Working out')))",
                            timeout=600_000, polling=20)
                        done = time.perf_counter() - t
                        first = page.evaluate(f"window.tobymap.announcements.slice({before})"
                                              ".find(a => a.text.startsWith('Shape mode: ')).text")
                        print(f"{browser.capitalize()}, {name}: shape mode said in {said:.2f} s, measures worked out "
                              f"in {done:.2f} s. {first[:60]}", flush=True)
                        page.close()
                finally:
                    context.close()
                    import shutil

                    shutil.rmtree(profile, ignore_errors=True)
    finally:
        server.shutdown()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version", choices=("desktop", "web"))
    ap.add_argument("pack", type=Path)
    ap.add_argument("--areas", default="canada,russia,usa")
    ap.add_argument("--browser", action="append", choices=("chromium", "firefox"))
    a = ap.parse_args(argv)
    areas = [x.strip() for x in a.areas.split(",") if x.strip()]
    if a.version == "desktop":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        run_desktop(a.pack, areas)
    else:
        run_web(a.pack, areas, a.browser or ["chromium", "firefox"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
