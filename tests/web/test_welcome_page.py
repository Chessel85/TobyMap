"""The welcome in the browser (P6-T115), in Chromium and Firefox: it follows the world pack's question, and "Do not
show this again" is kept. No tab is opened (window.tobymap.noOpen)."""
import json

import pytest

from tests.web.test_pack_download_page import HAMPSHIRE
from tests.web.test_pack_manager_page import _catalogue, manager_site  # noqa: F401
from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")


def _question(app, button):
    app.wait_for_function("(t) => document.getElementById('messagebox').open && "
                          "document.getElementById('messagebox-ok').textContent === t", arg=button, timeout=30_000)


def _focus(app):
    return app.evaluate("document.activeElement.id")


def test_the_welcome_after_the_world_question(page, manager_site):  # noqa: F811
    url, handler, stand = manager_site
    handler.catalogue = _catalogue(url, stand, name="world", title="World")
    app = open_app(page, url, state=HAMPSHIRE, query=f"?catalogue={url}/catalogue.json")
    app.evaluate("window.tobymap.noOpen = true")
    _question(app, "Download")
    assert app.locator("#messagebox-check").count() == 0
    app.keyboard.press("Enter")                       # Not now has the focus
    _question(app, "Open the guide")
    app.wait_for_timeout(200)                         # the first box's late close event leaves the focus here
    assert _focus(app) == "messagebox-ok"
    assert app.get_by_role("checkbox", name="Do not show this again").count() == 1
    app.keyboard.press("Enter")
    app.wait_for_function("(window.tobymap.opened || []).length === 1")
    assert app.evaluate("window.tobymap.opened[0]") == "help/getting-started.html"
    app.wait_for_function("!document.getElementById('messagebox').open && document.activeElement.id === 'map'")

    # The next start asks again; ticked, Escape ends it for good.
    app.reload()
    _question(app, "Download")
    app.click("#messagebox-cancel")
    _question(app, "Open the guide")
    app.check("#messagebox-check")
    app.keyboard.press("Escape")
    app.wait_for_function("!document.getElementById('messagebox').open && document.activeElement.id === 'map'")
    app.wait_for_function("JSON.parse(localStorage.getItem('tobymap')).settings.values.offer_guide === false")
    assert not app.evaluate("(window.tobymap.opened || []).length")

    app.reload()
    _question(app, "Download")
    app.click("#messagebox-cancel")
    app.wait_for_function("!document.getElementById('messagebox').open")
    app.wait_for_timeout(500)
    assert not app.evaluate("document.getElementById('messagebox').open")
