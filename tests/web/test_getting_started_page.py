"""P6-T114 in the browser: Getting started, in the Help menu, asks for the page that comes with TobyMap, and the
site serves it. The page records the address and opens nothing (window.tobymap.noOpen)."""
import pytest

from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")


def test_getting_started_is_in_help_and_served(page, site_url):
    app = open_app(page, site_url)
    app.evaluate("window.tobymap.noOpen = true")
    app.evaluate("document.querySelector('[data-command=\"help.getting_started\"]').click()")
    app.wait_for_function("(window.tobymap.opened || []).length === 1")
    address = app.evaluate("window.tobymap.opened[0]")
    page.goto(f"{site_url}/{address}")
    assert page.title() == "Getting started with TobyMap"
    assert page.locator("h1").count() == 1 and page.locator("h2").count() >= 5
