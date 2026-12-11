"""Time network mode in the web version (P5-T2t; NFR-1), in Chromium and Firefox: the walk of
tools/time_network.py --desktop, key by key.

    .venv\\Scripts\\python.exe tools\\time_network_web.py <pack>... [--road "Manor Farm Road"] [--moves 200]
        [--browser chromium] [--gap 500]

The packs are served from where they are; the first page in each browser downloads them into its private storage.
The page starts at Spring Road and Chessel Avenue, Southampton, at Scale 1 kilometre. Shift+2 opens Nearby, Enter on
the road named puts you on it, F2 goes back to the map and N enters network mode. Then, at each junction, Right once
or twice (the same choices as on the desktop) and Up. Each key is timed on the page's own clock, from the key going
down to the first word handed to the screen reader or the spatial voice. After each Up the walk waits --gap
milliseconds, and 150 after each Right, so the drawing runs between keys as it does in use.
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

from time_network import AT, RIGHT_GAP_MS, nfr1, walk_keys  # noqa: E402

NEARBY = "[...document.querySelectorAll('#tree > [role=treeitem]')].find(g => g.dataset.id === 'group:nearby')"
# The first word after a key: a message to the screen reader, or a label for the spatial voice.
WATCH = """() => {
  const t = window.tobymap;
  window.__key = 0; window.__first = 0;
  document.addEventListener("keydown", () => { window.__key = performance.now(); window.__first = 0; }, true);
  for (const list of [t.announcements, t.labels]) {
    const push = list.push.bind(list);
    list.push = (...items) => { if (window.__key && !window.__first) window.__first = performance.now(); return push(...items); };
  }
}"""


def open_page(context, url):
    page = context.new_page()
    state = {"settings": {"values": {}, "keys": {}},
             "state": {"lat": AT[0], "lon": AT[1], "zoom_m": 1000, "step_m": 100}}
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


def press(page, key, wait_ms: int) -> float | None:
    """The key, and the time from it going down to the first word; None when nothing was said in 10 seconds."""
    page.keyboard.press(key)
    try:
        page.wait_for_function("window.__first > 0", timeout=10_000)
        took = page.evaluate("window.__first - window.__key")
    except Exception:
        took = None
    page.wait_for_timeout(wait_ms)
    return took


def last_said(page) -> str:
    return page.evaluate("(window.tobymap.announcements.at(-1) || {}).text || ''")


def enter(page, road: str, gap_ms: int) -> str:
    item = f"[...{NEARBY}.querySelectorAll('[role=treeitem]')].find(i => i.textContent.startsWith({json.dumps(road + ',')}))"
    page.keyboard.press("Shift+Digit2")
    page.wait_for_function(f"document.activeElement === {NEARBY} && {NEARBY}.getAttribute('aria-expanded') === 'true'"
                           f" && {item} !== undefined", timeout=60_000)
    page.evaluate(f"{item}.focus()")
    page.wait_for_function(f"document.activeElement === {item}")
    press(page, "Enter", 500)
    page.keyboard.press("F2")
    page.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    took = press(page, "n", gap_ms)
    said = last_said(page)
    if not said.startswith("Network mode"):
        raise RuntimeError(f"N did not enter network mode: {said}")
    if " ahead to " in said:   # part way along: on to the first junction, as on the desktop
        press(page, "ArrowUp", gap_ms)
    return f"N: {took:.0f} ms to the first word, \"{said}\""


def summary(name: str, ms: list[float]) -> str:
    if not ms:
        return f"{name}: none."
    ms = sorted(ms)
    p95 = ms[min(len(ms) - 1, int(round(0.95 * (len(ms) - 1))))]
    return (f"{name}: {len(ms)} times. Median {statistics.median(ms):.0f} ms, 95th percentile {p95:.0f} ms, "
            f"slowest {ms[-1]:.0f} ms.")


def run(context, url, road: str, moves: int, gap_ms: int) -> list[str]:
    page = open_page(context, url)
    out = [enter(page, road, gap_ms)]
    ups, rights, silent = [], [], 0
    for r in walk_keys(moves):
        for _ in range(r):
            ms = press(page, "ArrowRight", RIGHT_GAP_MS)
            if ms is not None:
                rights.append(ms)
        ms = press(page, "ArrowUp", gap_ms)
        if ms is None:
            silent += 1
        else:
            ups.append(ms)
    out.append(f"Walked {len(ups)} moves; {silent} Up presses said nothing. The last said: \"{last_said(page)}\"")
    out.append(summary("Up, to the next junction, press to the first word", ups))
    out.append(nfr1("Up", ups))
    out.append(summary("Right, a link chosen, press to its words", rights))
    page.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--road", default="Manor Farm Road", help="the road in Nearby to enter network mode on")
    ap.add_argument("--moves", type=int, default=200)
    ap.add_argument("--gap", type=int, default=500)
    ap.add_argument("--browser", action="append", choices=["chromium", "firefox"])
    args = ap.parse_args(argv)
    import functools
    import http.server
    import threading

    import quiet_browser
    import serve_web
    import stage_web
    from playwright.sync_api import sync_playwright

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
                for line in run(context, url, args.road, args.moves, args.gap):
                    print(f"* {line}", flush=True)
                browser.close()
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
