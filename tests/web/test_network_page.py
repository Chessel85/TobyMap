"""Scratch journeys in the web version (P5-T2k; NAV-5, DP280), in Chromium and Firefox.

On the network test pack: Enter on North Avenue in Nearby, F2 to the map, and N enters network mode. Shift+Up then
travels with Shift held, and letting go of Shift sends the release to the core at once, which goes back and says
where you are, as Space does.
"""
import pytest

from tests.web.test_shell_page import open_app, said

pytest.importorskip("playwright")

TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}
NEARBY = "[...document.querySelectorAll('#tree > [role=treeitem]')].find(g => g.dataset.id === 'group:nearby')"
ROAD = f"[...{NEARBY}.querySelectorAll('[role=treeitem]')].find(i => i.textContent.startsWith('North Avenue,'))"


def _wait_said(app, n):
    app.wait_for_function(f"window.tobymap.announcements.length > {n}", timeout=30_000)


def _press(app, key):
    n = app.evaluate("window.tobymap.announcements.length")
    app.keyboard.press(key)
    _wait_said(app, n)
    return said(app)[-1]


def test_letting_go_of_shift_goes_back_and_says_where_you_are(page, network_site_url):
    app = open_app(page, network_site_url, state=TOWN)
    app.keyboard.press("Shift+Digit2")
    app.wait_for_function(f"document.activeElement === {NEARBY} && {NEARBY}.getAttribute('aria-expanded') === 'true'"
                          f" && {ROAD} !== undefined", timeout=30_000)
    app.evaluate(f"{ROAD}.focus()")
    app.wait_for_function(f"document.activeElement === {ROAD}")
    assert _press(app, "Enter").startswith("North Avenue. ")
    app.keyboard.press("F2")
    app.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    assert _press(app, "n").startswith("Network mode. North Avenue, ")
    here = _press(app, "Space")
    n = app.evaluate("window.tobymap.announcements.length")
    app.keyboard.down("Shift")
    app.keyboard.press("ArrowUp")
    _wait_said(app, n)
    assert said(app)[-1] != here                       # travelled with Shift held
    n = app.evaluate("window.tobymap.announcements.length")
    app.keyboard.up("Shift")
    _wait_said(app, n)
    assert said(app)[-1] == here
    assert _press(app, "Space") == here                # and you are there


def _enter_network(app):
    app.keyboard.press("Shift+Digit2")
    app.wait_for_function(f"document.activeElement === {NEARBY} && {NEARBY}.getAttribute('aria-expanded') === 'true'"
                          f" && {ROAD} !== undefined", timeout=30_000)
    app.evaluate(f"{ROAD}.focus()")
    app.wait_for_function(f"document.activeElement === {ROAD}")
    assert _press(app, "Enter").startswith("North Avenue. ")
    app.keyboard.press("F2")
    app.wait_for_function("document.getElementById('map').contains(document.activeElement)")
    assert _press(app, "n").startswith("Network mode. North Avenue, ")


def test_n_enters_and_leaves_and_the_map_shows_the_junction_and_link(page, network_site_url):
    """P5-T2r, VIS-1: N goes to the core; the canvas gets the core's marks while in network mode and none after."""
    app = open_app(page, network_site_url, state=TOWN)
    assert app.evaluate("window.tobymap.networkMarks") is None
    _enter_network(app)
    app.wait_for_function("window.tobymap.networkMarks !== null", timeout=30_000)
    marks = app.evaluate("window.tobymap.networkMarks")
    assert len(marks["runs"]) >= 2 and len(marks["link"]) >= 4
    assert marks["style"]["stroke"] and marks["style"]["halo"]
    assert _press(app, "n").startswith("Left network mode")
    app.wait_for_function("window.tobymap.networkMarks === null", timeout=30_000)
