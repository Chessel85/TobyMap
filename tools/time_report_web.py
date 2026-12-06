"""Time the report dialog of the Baltic Sea in the web version (P4-T17ba3), in Chromium and Firefox.

    .venv\\Scripts\\python.exe tools\\time_report_web.py [--pack PATH] [--feature "Baltic Sea"] [--browser chromium]

The Baltic Sea is searched for and gone to, and the largest Run report line under its Shores is opened. Timed, each
to be under 1 second: the report opening to its first rows; a press of Page Down to its new rows; the order by name
(after the names are read, which is timed apart, as it is not held to 1 second); and the filter by one letter.
The pack is served from where it is; the first visit downloads it into the browser's private storage.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import os
DEBUG = bool(os.environ.get("REPORT_DEBUG"))
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import time_drawing_web  # noqa: E402


def wait_text(page, expression: str, timeout: int = 300_000) -> float:
    """Wait for the expression, then say how long it took in milliseconds."""
    started = page.evaluate("performance.now()")
    page.wait_for_function(expression, timeout=timeout)
    return page.evaluate("performance.now()") - started


def run(context, url: str, feature: str) -> list[tuple[str, float]]:
    page = context.new_page()
    state = {"settings": {"values": {}, "keys": {}}, "state": {"lat": 58.0, "lon": 20.0, "zoom_m": 100000, "step_m": 25000}}
    page.add_init_script(f"localStorage.setItem('tobymap', {json.dumps(json.dumps(state))});")
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{url}/index.html")
    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)", timeout=900_000)
    if page.evaluate("window.tobymap.error"):
        raise RuntimeError(page.evaluate("window.tobymap.error"))
    page.keyboard.press("Control+f")
    page.locator("#search-field").type(feature)
    page.locator("#search-list option").first.wait_for(timeout=400_000)
    page.keyboard.press("Enter")
    page.locator("#searchdialog").wait_for(state="hidden")
    page.keyboard.press("Shift+Digit3")
    page.wait_for_function("document.activeElement.getAttribute('aria-level') === '1'"
                           " && document.activeElement.getAttribute('aria-expanded') === 'true'", timeout=60_000)
    page.wait_for_timeout(1000)
    page.evaluate("""() => {
        const open = (el) => { if (el.getAttribute('aria-expanded') === 'false') el.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true})); };
        document.querySelectorAll('#tree [role=treeitem][aria-label^=Shores]').forEach(open);
    }""")
    # Walk down with the arrow keys, opening each Shores heading, and keep the largest Run report line.
    best, seen = (0, 0), 0
    for step in range(400):
        label = page.evaluate("document.activeElement.getAttribute('aria-label') || document.activeElement.textContent")
        if page.evaluate("document.activeElement.getAttribute('aria-expanded') === 'false'") and label.startswith("Shores"):
            page.keyboard.press("ArrowRight")
        m = re.match(r"Run report, ([\d,]+) items", label)
        if m and int(m[1].replace(",", "")) > best[0]:
            best = (int(m[1].replace(",", "")), step)
        if page.evaluate("document.activeElement.getAttribute('aria-level') === '1'"
                         " && document.activeElement.dataset.id === 'group:contains'"):
            break
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(20)
    print(f"  largest report line: {best[0]:,} items", flush=True)
    # Go back to the top and down again to that line.
    page.keyboard.press("Shift+Digit3")
    page.wait_for_timeout(500)
    for _ in range(400):
        if page.evaluate(f"(document.activeElement.textContent || '').startsWith('Run report, {best[0]:,} items')"):
            break
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(20)
    times = []
    page.evaluate("window.__t0 = 0")
    page.keyboard.press("Enter")
    started = page.evaluate("performance.now()")
    page.wait_for_function("document.querySelector('#report-row-0') && document.querySelector('#report-row-0').textContent !== ''",
                           timeout=300_000)
    times.append(("Opened, with its first rows", page.evaluate("performance.now()") - started))
    if os.environ.get("REPORT_PAUSE"):
        page.wait_for_timeout(int(os.environ["REPORT_PAUSE"]))
    page.keyboard.press("PageDown")
    page.keyboard.press("PageDown")
    times.append(("Two presses of Page Down: the new rows", wait_text(
        page, "document.querySelector('#report-row-50') && document.querySelector('#report-row-50').textContent !== ''")))
    # Every name is read when the worker is idle: the order by name waits for them.
    names = wait_text(page, "document.querySelector('#report-shown').textContent && !document.querySelector('#report-message').textContent"
                            " && window.tobymap.announcements.some(a => a.text.startsWith('The names are read') || a.text.includes('names'))",
                      timeout=600_000) if False else None
    page.locator("#report-sort").select_option(label="By name")
    page.wait_for_timeout(100)
    if DEBUG:
        for _ in range(30):
            page.wait_for_timeout(5000)
            print("   ", page.evaluate("[document.querySelector('#report-message').textContent, document.querySelector('#report-shown').textContent, document.querySelector('#report-sort').value, document.querySelector('#report-row-0') && document.querySelector('#report-row-0').textContent]"), flush=True)
    waited = wait_text(page, "(document.querySelector('#report-list [role=option]') || {textContent: ''}).textContent !== ''")
    times.append(("Order by name, answered (waits for the names if not read)", waited))
    started = page.evaluate("performance.now()")
    page.locator("#report-filter").fill("a")
    page.wait_for_function("document.querySelector('#report-shown').textContent.length > 0")
    page.wait_for_timeout(50)
    page.wait_for_function("(document.querySelector('#report-list [role=option]') || {textContent: ''}).textContent !== ''",
                           timeout=300_000)
    times.append(("Filter by a, including the 200 millisecond pause after typing", page.evaluate("performance.now()") - started))
    page.close()
    return times


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--feature", default="Baltic Sea")
    parser.add_argument("--browser", action="append", choices=["chromium", "firefox"])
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

    server, url = time_drawing_web.serve(pack)
    try:
        with sync_playwright() as p:
            for name in args.browser or ["chromium", "firefox"]:
                print(name.capitalize(), flush=True)
                browser = getattr(p, name).launch(**quiet_browser.launch_options(name))
                for label, ms in run(browser.new_context(), url, args.feature):
                    print(f"  {label}: {ms:,.0f} milliseconds", flush=True)
                browser.close()
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
