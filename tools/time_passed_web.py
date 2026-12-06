"""Time Passed over in the web version (P4-T17bf, DP233, DP234), in Chromium and Firefox: the walks of
tools/time_passed.py, held keys and a key pressed while the search runs.

    .venv\\Scripts\\python.exe tools\\time_passed_web.py <pack>... [--browser chromium] [--tries 3]

The packs are served from where they are; the first page in each browser downloads them into its private storage.
Holding is at 30 steps a second, after 100 ms, so 120 steps take about 4 seconds. For each browser:

* A tap of Right with nothing running: from the key to its answer (the tick or the place said).
* The 30 km hold from Winchester west at Scale 2.5 kilometres, 120 steps of 250 metres: from the release to the
  earcon that says the list is made. Then the hold again, and a tap 100 ms after the release, while the search
  runs: from the key to its answer.
* 20 held steps west at Scale 25, 250 and 1,000 kilometres: from the release to the earcon.

"Release to the list made" includes the drawing of the map after the release, as the drawing's parts and the
search's take turns when the worker is idle.
* The 30 km hold with Passed over closed and its earcon off: from the release to the answer, then Shift+6, which goes
  to the group, to its heading with its count.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))


START = (51.063, -1.316)
WATCH = """() => {
  const t = window.tobymap;
  window.__key = 0; window.__answer = 0; window.__added = 0;
  document.addEventListener("keydown", () => { window.__key = performance.now(); window.__answer = 0; }, true);
  // The release, on the page's clock: the search is the release's, so an earcon before it is not counted.
  document.addEventListener("keyup", () => { window.__released = performance.now(); window.__added = 0; }, true);
  let said = t.announcements.length, played = t.earcons.length;
  setInterval(() => {
    const now = performance.now();
    if (t.announcements.length > said || t.earcons.length > played) {
      if (!window.__answer && window.__key) window.__answer = now;
      if (t.earcons.slice(played).includes("crossed_added")) window.__added = now;
    }
    said = t.announcements.length; played = t.earcons.length;
  }, 2);
}"""


def open_page(context, url, zoom_m, step_m, earcon=True):
    page = context.new_page()
    values = {"repeat_rate": 30, "repeat_delay_ms": 100}
    if not earcon:
        values["earcon_on_crossed_added"] = False
    state = {"settings": {"values": values, "keys": {}},
             "state": {"lat": START[0], "lon": START[1], "zoom_m": zoom_m, "step_m": step_m}}
    page.add_init_script(f"localStorage.setItem('tobymap', {json.dumps(json.dumps(state))});")
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{url}/index.html")
    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)", timeout=1_800_000)
    if page.evaluate("window.tobymap.error"):
        raise RuntimeError(page.evaluate("window.tobymap.error"))
    page.evaluate(WATCH)
    page.focus("#map")
    page.wait_for_timeout(3000)   # the first drawing
    return page


def tap(page, key="ArrowRight") -> float:
    page.keyboard.press(key)
    page.wait_for_function("window.__answer > 0", timeout=60_000)
    return page.evaluate("window.__answer - window.__key")


def hold(page, steps: int, key="ArrowLeft") -> float:
    """Hold the key for this many steps and let it go; the page's time of the release."""
    count = page.evaluate("window.tobymap.clicks.length")
    for _ in range(1200):   # down again every 50 ms: the repeats a held key sends, without which the page lets go
        page.keyboard.down(key)
        if page.evaluate("window.tobymap.clicks.length") >= count + steps - 1:
            break
        page.wait_for_timeout(50)
    page.keyboard.up(key)
    return page.evaluate("window.__released")


def until_added(page, released: float) -> float | None:
    """From the release to the earcon that says the list is made; None when none came in 60 seconds, as for a move
    that passed nothing."""
    try:
        page.wait_for_function("window.__added > 0", timeout=60_000)
    except Exception:
        return None
    return page.evaluate("window.__added") - released


def summary(values) -> str:
    missing = sum(v is None for v in values)
    values = [v for v in values if v is not None]
    if not values:
        return "no earcon at all"
    return (f"{missing} of {missing + len(values)} with no earcon; " if missing else "") + f"median {statistics.median(values):,.0f} ms, slowest {max(values):,.0f} ms"


def run(context, url, tries: int) -> list[str]:
    out = []
    page = open_page(context, url, 2500, 250)
    alone = [tap(page) for _ in range(tries)]
    out.append(f"A tap with nothing running: {summary(alone)}.")
    searched, during, running = [], [], 0
    for k in range(tries):
        key = "ArrowLeft" if k % 2 == 0 else "ArrowRight"
        released = hold(page, 120, key)
        searched.append(until_added(page, released))
        page.wait_for_timeout(500)
        released = hold(page, 120, "ArrowRight" if key == "ArrowLeft" else "ArrowLeft")
        page.wait_for_timeout(100)
        running += page.evaluate("window.__added") == 0   # the search still running as the key is pressed
        during.append(tap(page, key))
        page.wait_for_timeout(2000)
    out.append(f"30 km hold at Scale 2.5 km: release to the list made {summary(searched)}; a tap 100 ms after the "
               f"release {summary(during)}, the search still running at {running} of {tries}.")
    page.close()
    for zoom_m in (25000, 250000, 1000000):
        page = open_page(context, url, zoom_m, zoom_m // 4)
        times = []
        for k in range(tries):
            released = hold(page, 20, "ArrowLeft" if k % 2 == 0 else "ArrowRight")
            times.append(until_added(page, released))
            page.wait_for_timeout(500)
        out.append(f"20 held steps at Scale {zoom_m // 1000:,} km: release to the list made {summary(times)}.")
        page.close()
    page = open_page(context, url, 2500, 250, earcon=False)
    releases, opens = [], []
    for k in range(tries):
        page.focus("#map")
        page.wait_for_timeout(300)
        hold(page, 120, "ArrowLeft" if k % 2 == 0 else "ArrowRight")
        page.wait_for_timeout(1000)
        page.evaluate("window.__opened = 0")
        started = page.evaluate("performance.now()")
        page.keyboard.press("Shift+Digit6")
        page.wait_for_function("""() => {
            const g = document.querySelector('[data-id="group:crossed"]');
            return g && /\\d/.test(g.getAttribute('aria-label') || g.firstChild.textContent);
        }""", timeout=60_000)
        opens.append(page.evaluate("performance.now()") - started)
    out.append(f"30 km hold with Passed over closed and its earcon off, then Shift+6 to its heading with its count: "
               f"{summary(opens)}.")
    page.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--browser", action="append", choices=["chromium", "firefox"])
    ap.add_argument("--tries", type=int, default=3)
    args = ap.parse_args(argv)
    import functools
    import http.server
    import threading

    import serve_web
    import stage_web
    from playwright.sync_api import sync_playwright
    import quiet_browser

    stage_web.stage()
    serve_web.Handler.packs = [p.resolve() for p in args.packs]
    handler = functools.partial(serve_web.Handler, directory=str(serve_web.WEB))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with sync_playwright() as p:
            for name in args.browser or ["chromium", "firefox"]:
                browser = getattr(p, name).launch(**quiet_browser.launch_options(name))
                context = browser.new_context()
                print(f"In {name.capitalize()}, packs {', '.join(x.name for x in args.packs)}:", flush=True)
                for line in run(context, url, args.tries):
                    print(f"* {line}", flush=True)
                browser.close()
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
