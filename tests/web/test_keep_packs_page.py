"""P6-T118 in Chromium and Firefox: the browser is asked to keep the packs at an install, and at a later start with a
pack stored, at most once a week. The request is a stand-in that never answers, as Firefox's does until the user has."""
import pytest

from tests.web.test_pack_download_page import HAMPSHIRE, _stored
from tests.web.test_pack_manager_page import _catalogue, _open_manager, _wait_text, manager_site  # noqa: F401
from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")

STAND_IN = """window.keepAsked = 0;
StorageManager.prototype.persist = () => { window.keepAsked += 1; return new Promise(() => {}); };"""
READY = "window.tobymap && window.tobymap.ready"


def test_the_browser_is_asked_to_keep_the_packs(page, manager_site):  # noqa: F811
    url, handler, stand = manager_site
    handler.catalogue = _catalogue(url, stand)
    page.add_init_script(STAND_IN)
    app = open_app(page, url, state=HAMPSHIRE, query=f"?catalogue={url}/catalogue.json")
    app.wait_for_timeout(300)
    assert app.evaluate("window.keepAsked") == 0      # nothing stored, so nothing to keep
    _open_manager(app)
    app.click("#pm-install")
    _wait_text(app, "Test world is downloaded and open.")   # the install does not wait for the answer
    assert app.evaluate("window.keepAsked") == 1 and _stored(app) == ["test.pack"]
    app.reload()
    app.wait_for_function(READY, timeout=120_000)
    app.wait_for_timeout(300)
    assert app.evaluate("window.keepAsked") == 0      # asked less than a week ago
    app.evaluate("localStorage.setItem('tobymap-keep-asked', String(Date.now() - 8 * 24 * 3600 * 1000))")
    app.reload()
    app.wait_for_function(READY, timeout=120_000)
    app.wait_for_function("window.keepAsked === 1")
