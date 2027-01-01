"""Browser tests: serve web/ from a local server for Playwright (Chromium and Firefox).

Before serving, the core is staged into web/py (tools/stage_web.py). Pyodide
must already be in web/vendor (tools/fetch_vendor.py --web); continuous
integration fetches it in a set-up step, so the tests themselves never use the
network. Locally the tests are skipped with a message if it is missing; in
continuous integration they fail instead.
"""
import functools
import http.server
import json
import os
import re
import shutil
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "web"
sys.path.insert(0, str(ROOT / "tools"))

import stage_web  # noqa: E402


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}

    def log_message(self, *args):
        pass


class _IsolatedHandler(_QuietHandler):
    """Sends the two headers that make the page cross-origin isolated, as tools/serve_web.py does,
    so the spatial voice can use four threads (DP105)."""

    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        super().end_headers()


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, browser_name):
    """No sound from the browsers: Playwright mutes Chromium itself, but not Firefox, whose tests were heard through
    the PO's speakers (P6-T52). Web Audio still runs, so what the tests look at is the same."""
    if browser_name != "firefox":
        return browser_type_launch_args
    prefs = dict(browser_type_launch_args.get("firefox_user_prefs") or {}, **{"media.volume_scale": "0.0"})
    return dict(browser_type_launch_args, firefox_user_prefs=prefs)


def _serve(handler_class):
    handler = functools.partial(handler_class, directory=str(WEB_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture(scope="session")
def plain_site_url(site_url):
    """The same site with no isolating headers, as GitHub Pages serves it: the helper script,
    coi-serviceworker.js, has to make the page isolated (P2-T7b)."""
    server = _serve(_QuietHandler)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def _no_catalogue_address():
    """Empty the web catalogue's address in the staged core, so no test reads Hugging Face (P6-T111). A test that needs
    a catalogue gives the page its own with ?catalogue=."""
    staged = WEB_DIR / "py" / "mapcore" / "defaults.yaml"
    text, count = re.subn(r"(?m)^(  catalogue_url_web:).*$", r'\1 ""', staged.read_text(encoding="utf-8"))
    assert count == 1, "the web catalogue's address was not found in defaults.yaml"
    staged.write_text(text, encoding="utf-8")


@pytest.fixture(scope="session")
def site_url(test_pack):
    if not (WEB_DIR / "vendor" / "pyodide" / "pyodide.mjs").is_file():
        message = "Pyodide is not in web/vendor. Run: python tools/fetch_vendor.py --web"
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)
    stage_web.stage()
    _no_catalogue_address()
    # The test pack is served as the site's only pack (P1-T11), and removed afterwards.
    packs = WEB_DIR / "packs"
    packs.mkdir(exist_ok=True)
    shutil.copyfile(test_pack, packs / "test.pack")
    (packs / "packs.json").write_text(
        json.dumps({"packs": [{"file": "test.pack", "bytes": (packs / "test.pack").stat().st_size}]}), encoding="utf-8")
    server = _serve(_IsolatedHandler)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    shutil.rmtree(packs, ignore_errors=True)


class _TwoPacksHandler(_IsolatedHandler):
    """The site with the test pack and the regional test pack (P4-T3d): packs/ is read from its own folder, so
    the one-pack site of the other tests is not changed."""

    packs_dir: Path | None = None

    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/packs/"):
            return str(self.packs_dir / clean[len("/packs/"):])
        return super().translate_path(path)


@pytest.fixture(scope="session")
def two_packs_site_url(site_url, test_pack, test_region_pack, tmp_path_factory):
    """The web version with two packs: the test pack (a world pack) and test-region. A separate server, so a
    separate origin with its own private storage. The regional pack is listed first, so the order of packs.json
    is shown to make no difference (the store puts the most detailed first)."""
    folder = tmp_path_factory.mktemp("two_packs")
    shutil.copyfile(test_region_pack, folder / "test-region.pack")
    shutil.copyfile(test_pack, folder / "test.pack")
    (folder / "packs.json").write_text(json.dumps({"packs": [
        {"file": name, "bytes": (folder / name).stat().st_size} for name in ("test-region.pack", "test.pack")]}),
        encoding="utf-8")
    handler = type("_Handler", (_TwoPacksHandler,), {"packs_dir": folder})
    server = _serve(handler)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@pytest.fixture(scope="session")
def network_site_url(site_url, test_network_pack, tmp_path_factory):
    """The web version with the network test pack alone (P5-T2k), for network mode in the browser: a separate server
    and origin, as for two packs."""
    folder = tmp_path_factory.mktemp("network")
    shutil.copyfile(test_network_pack, folder / "test-network.pack")
    (folder / "packs.json").write_text(json.dumps({"packs": [
        {"file": "test-network.pack", "bytes": (folder / "test-network.pack").stat().st_size}]}), encoding="utf-8")
    handler = type("_Handler", (_TwoPacksHandler,), {"packs_dir": folder})
    server = _serve(handler)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
