"""Time Overlapping in the web version (P4-T17bd, DP231), in Chromium and Firefox: the walks of
tools/time_overlapping.py, run in the browser's worker, in Pyodide.

    .venv\\Scripts\\python.exe tools\\time_overlapping_web.py <pack>... [--steps 10] [--browser chromium]

The packs are served from where they are; the first page in each browser downloads them into its private storage.
Only the staged copy of the core is changed: the walk is added to its bridge, and asked for through the search the
page already offers, so nothing of it is in the web version itself. The next staging puts it back.
"""
from __future__ import annotations

import argparse
import functools
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import time_overlapping  # noqa: E402

ASK = "__time_overlapping__"


def added(steps: int) -> str:
    """The code added to the staged bridge: the walk, and a search that runs it when asked for by ASK."""
    return f"""

# Added by tools/time_overlapping_web.py: the walks of tools/time_overlapping.py, in the worker.
SCALES_M = {time_overlapping.SCALES_M!r}
FEATURES = {time_overlapping.FEATURES!r}
{inspect.getsource(time_overlapping.walk)}
_real_search = search


def search(text, scope_json="{{}}"):
    if text == {ASK!r}:
        return _js({{"lines": walk(_session, {steps})}})
    return _real_search(text, scope_json)
"""


def run(context, url: str) -> list[str]:
    page = context.new_page()
    page.set_viewport_size({"width": 1200, "height": 800})
    page.goto(f"{url}/index.html")
    page.wait_for_function("window.tobymap && (window.tobymap.ready || window.tobymap.error)", timeout=1_800_000)
    if page.evaluate("window.tobymap.error"):
        raise RuntimeError(page.evaluate("window.tobymap.error"))
    # The map region's own size reaches the core, as on the desktop; the walk says it.
    out = page.evaluate(f"window.tobymap.search({json.dumps(ASK)}).then(r => r.lines)")
    page.close()
    return [f"  {line}" for line in out]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--browser", action="append", choices=["chromium", "firefox"])
    args = ap.parse_args(argv)
    import http.server
    import threading

    import serve_web
    import stage_web
    from playwright.sync_api import sync_playwright
    import quiet_browser

    stage_web.stage()
    bridge = serve_web.WEB / "py" / "tobymap_bridge.py"
    bridge.write_text(bridge.read_text(encoding="utf-8") + added(args.steps), encoding="utf-8")
    serve_web.Handler.packs = [p.resolve() for p in args.packs]
    handler = functools.partial(serve_web.Handler, directory=str(serve_web.WEB))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Packs: {', '.join(p.name for p in args.packs)}. {args.steps} steps a walk.", flush=True)
    try:
        with sync_playwright() as p:
            for name in args.browser or ["chromium", "firefox"]:
                print(name.capitalize(), flush=True)
                browser = getattr(p, name).launch(**quiet_browser.launch_options(name))
                for line in run(browser.new_context(), url):
                    print(line, flush=True)
                browser.close()
    finally:
        server.shutdown()
        stage_web.stage()   # the staged copy as it was
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
