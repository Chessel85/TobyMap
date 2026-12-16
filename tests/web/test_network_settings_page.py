"""The Network tab of Settings in the web version (P5-T13s, P5-T13t; NAV-6, ACC-7), in Chromium and Firefox.

On the network test pack. The kinds of stop are in a group under "Stop at points of interest": while it is off each
is said "unavailable" (aria-disabled), stays in the Tab order and does nothing. "Stop beside the road at" has a check
box for each point layer of the packs open, such as Post boxes, benches and bins, and OK keeps the layers checked.
"""
import pytest

from tests.web.test_earcons_page import ok
from tests.web.test_shell_page import open_app

pytest.importorskip("playwright")

TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}
BUS = "#settings input[data-field=network_stop_bus_stop]"
SWITCH = "#settings input[data-field=network_stop]"
FURNITURE = "#settings [data-field=network_stop_beside] input[data-layer=street-furniture]"


def _open_network_tab(app):
    app.keyboard.press("Control+,")
    app.wait_for_function("document.getElementById('settings').open")
    app.click("#settings-tab-network")


def test_the_kinds_of_stop_are_grouped_and_unavailable_while_stopping_is_off(page, network_site_url):
    app = open_app(page, network_site_url, state=TOWN)
    _open_network_tab(app)
    assert app.evaluate(f"document.querySelector('{BUS}').closest('fieldset').querySelector('legend').textContent") \
        == "Stop on the road at"
    assert app.get_attribute(BUS, "aria-disabled") == "true"
    assert app.evaluate(f"document.querySelector('{BUS}').tabIndex") == 0   # still in the Tab order
    assert not app.evaluate(f"document.querySelector('{BUS}').disabled")
    assert app.is_checked(BUS)
    app.focus(BUS)
    app.keyboard.press("Space")
    app.click(BUS, force=True)   # a mouse click too
    assert app.is_checked(BUS)   # nothing changed
    app.click(SWITCH)
    assert app.get_attribute(BUS, "aria-disabled") is None
    app.focus(BUS)
    app.keyboard.press("Space")
    assert not app.is_checked(BUS)
    ok(app)
    _open_network_tab(app)
    assert app.is_checked(SWITCH) and not app.is_checked(BUS)


def test_stop_beside_the_road_lists_the_point_layers_and_ok_keeps_them(page, network_site_url):
    app = open_app(page, network_site_url, state=TOWN)
    _open_network_tab(app)
    legend = "#settings [data-field=network_stop_beside] legend"
    assert app.text_content(legend) == "Stop beside the road at"
    assert app.evaluate(f"document.querySelector('{FURNITURE}').parentElement.textContent.trim()") \
        == "Post boxes, benches and bins"
    assert app.evaluate("!document.querySelector('#settings [data-field=network_stop_beside] [data-layer=bookmarks]')")
    assert not app.is_checked(FURNITURE) and app.get_attribute(FURNITURE, "aria-disabled") == "true"
    app.click(SWITCH)
    app.click(FURNITURE)
    ok(app)
    _open_network_tab(app)
    assert app.is_checked(FURNITURE)
