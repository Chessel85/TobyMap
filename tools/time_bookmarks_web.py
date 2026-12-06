"""Time long bookmark lists in the web version (P4-T17ba5, DP236), in Chromium and Firefox: the made-up lists of
tools/time_bookmarks.py, 50,000 bookmarks in each of three layouts, opened with Load a file in the bookmark manager.

    .venv\\Scripts\\python.exe tools\\time_bookmarks_web.py [--pack PATH] [--count 50000] [--steps 10] [--browser chromium]

For each layout, in a fresh page: the file opened, to its list in the manager; then, with the Bookmarks group open
in the Information panel, each tap of Right on the map, from the key to the map painted, and each drawing's
times from Help, Copy diagnostics; then the list's Run report opened to its first rows. The pack is served from where
it is; the first visit downloads it into the browser's private storage.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import time_bookmarks  # noqa: E402
import time_drawing_web  # noqa: E402


def summary(values: list[float]) -> str:
    if not values:
        return "none"
    return f"median {statistics.median(values):,.0f} ms, slowest {max(values):,.0f} ms"


def since(page, started: float) -> float:
    return page.evaluate("performance.now()") - started


def run(context, url: str, path: Path | None, steps: int) -> list[str]:
    page = context.new_page()
    start = time_bookmarks.START
    state = {"settings": {"values": {}, "keys": {}},
             "state": {"lat": start["lat"], "lon": start["lon"], "zoom_m": start["zoom_m"], "step_m": start["step_m"]}}
    page.add_init_script(f"localStorage.setItem('tobymap', {json.dumps(json.dumps(state))});"
                         "localStorage.removeItem('tobymap-bookmarks');")
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{url}/index.html")
    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)", timeout=900_000)
    if page.evaluate("window.tobymap.error"):
        raise RuntimeError(page.evaluate("window.tobymap.error"))
    out = []
    if path is not None:
        page.focus("#map")
        page.keyboard.press("Control+Shift+B")
        page.wait_for_function("document.getElementById('bookmarkmanagerdialog').open"
                               " && document.activeElement.closest('#bm-list')")
        with page.expect_file_chooser() as chooser:
            page.click("#bm-open-file")
        started = page.evaluate("performance.now()")
        chooser.value.set_files(str(path))
        page.wait_for_function("document.querySelectorAll('#bm-list [role=option]').length === 2", timeout=600_000)
        out.append(f"* File opened, to its list in the manager: {since(page, started):,.0f} ms")
        said = page.evaluate("window.tobymap.announcements.map(a => a.text).filter(t => t.startsWith('Opened')).at(-1)")
        out.append(f"* Said: {said}")
        started = page.evaluate("performance.now()")
        page.click("#bm-ok")
        page.wait_for_function("!document.getElementById('bookmarkmanagerdialog').open", timeout=600_000)
        out.append(f"* OK, the manager closed: {since(page, started):,.0f} ms")
        kept = page.evaluate("(localStorage.getItem('tobymap-bookmarks') || '').length")
        out.append(f"* Kept in the browser's storage: {kept:,} characters"
                   + (" (not kept: too large for local storage)" if kept < 1000 else ""))
    # The Bookmarks group open, so each step makes it again; then back to the map.
    page.keyboard.press("Shift+Digit8")
    page.wait_for_function("document.activeElement.dataset.id === 'group:bookmarks'"
                           " && document.activeElement.getAttribute('aria-expanded') === 'true'", timeout=120_000)
    page.wait_for_timeout(500)
    page.focus("#map")
    page.wait_for_timeout(500)
    keys = []
    for _ in range(steps):
        before = page.evaluate("[window.tobymap.paints, performance.now()]")
        page.keyboard.press("ArrowRight")
        page.wait_for_function(f"window.tobymap.paints > {before[0]}", timeout=120_000)
        keys.append(since(page, before[1]))
        page.wait_for_timeout(150)
    out.append(f"* Tap of Right, from the key to the map painted: {summary(keys)}")
    page.wait_for_timeout(300)
    if path is not None:
        page.keyboard.press("Shift+Digit8")
        page.wait_for_function("document.activeElement.dataset.id === 'group:bookmarks'", timeout=120_000)
        heading = page.evaluate("[...document.querySelectorAll('#tree [data-id^=\"heading:bookmarks:\"]')]"
                                ".map(e => e.dataset.id).at(-1)")
        page.evaluate(f"document.querySelector('[data-id=\"{heading}\"]').focus()")
        page.keyboard.press("ArrowRight")   # the list's heading opened, so its Run report line is in the page
        line = "heading:report:bookmarks:" + heading.split(":")[-1]
        page.wait_for_function(f"document.querySelector('[data-id=\"{line}\"]') !== null", timeout=60_000)
        page.evaluate(f"document.querySelector('[data-id=\"{line}\"]').focus()")
        page.wait_for_function(f"document.activeElement.dataset.id === '{line}'", timeout=10_000)
        if line:
            started = page.evaluate("performance.now()")
            page.keyboard.press("Enter")
            page.wait_for_function("document.querySelector('#report-row-0')"
                                   " && document.querySelector('#report-row-0').textContent !== ''", timeout=300_000)
            out.append(f"* Run report opened, to its first rows: {since(page, started):,.0f} ms")
            started = page.evaluate("performance.now()")
            page.locator("#report-sort").select_option(label="By name")
            page.wait_for_function("document.querySelector('#report-row-0')"
                                   " && document.querySelector('#report-row-0').textContent.startsWith('Point 00001')",
                                   timeout=300_000)
            out.append(f"* Report by name, its first rows: {since(page, started):,.0f} ms")
            page.keyboard.press("Escape")
        else:
            out.append("* Run report line: not found")
    page.focus("#map")
    page.get_by_role("menuitem", name="Help").click()
    page.get_by_role("menuitem", name="Copy diagnostics").click()
    page.wait_for_function("document.getElementById('dialog').open && document.getElementById('dialog-text').value")
    text = page.input_value("#dialog-text")
    page.close()
    draws = [m for m in time_drawing_web.DRAW.finditer(text)][-steps:]
    out.append(f"* Drawing in the core, choosing and projecting: {summary([float(m[1]) + float(m[2]) for m in draws])}")
    out.append(f"* Painting on the page: {summary([float(m[3]) for m in draws])}")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--count", type=int, default=50_000)
    parser.add_argument("--steps", type=int, default=10)
    parser.add_argument("--browser", action="append", choices=["chromium", "firefox"])
    parser.add_argument("--layout", action="append", choices=list(time_bookmarks.LAYOUTS))
    args = parser.parse_args(argv)
    pack = args.pack
    if pack is None:
        from desktop import storage

        found = storage.find_packs()
        if not found:
            print("No pack found. Give one with --pack.")
            return 1
        pack = found[0]
    from playwright.sync_api import sync_playwright
    import quiet_browser

    folder = Path(tempfile.mkdtemp(prefix="tobymap-bookmarks-"))
    layouts = args.layout or list(time_bookmarks.LAYOUTS)
    for layout in layouts:
        (folder / f"{layout}.geojson").write_text(time_bookmarks.file_text(layout, args.count), encoding="utf-8")
    server, url = time_drawing_web.serve(pack)
    lines = []
    try:
        with sync_playwright() as p:
            for name in args.browser or ["chromium", "firefox"]:
                browser = getattr(p, name).launch(**quiet_browser.launch_options(name))
                context = browser.new_context()
                for layout in [None] + layouts:
                    title = f"{name.capitalize()}, {'no bookmarks' if layout is None else layout}"
                    got = run(context, url, None if layout is None else folder / f"{layout}.geojson", args.steps)
                    lines += [f"## {title}", ""] + got + [""]
                    print("\n".join([f"## {title}"] + got), flush=True)
                browser.close()
    finally:
        server.shutdown()
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
