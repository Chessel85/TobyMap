"""Draw the map, a setting, a command and a Map menu item (P4-T17ax, R9)."""
import pytest

from mapcore.commands import registry
from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


@pytest.fixture
def session(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(KENT))
    s.start()
    yield s
    s.store.close()


def spoken(response):
    return [a["text"] for a in response.announcements if a["channel"] == "speech"]


def test_it_is_on_at_first_and_in_the_map_menu(session):
    assert session.settings["draw_map"] is True and session.toggles()["map.draw"] is True
    assert registry.by_name("map.draw").toggle


def test_off_draws_a_plain_background_and_says_so(session):
    r = session.run("map.draw")
    assert spoken(r) == ["Map not drawn."] and r.redraw and r.settings_changed
    assert session.toggles()["map.draw"] is False
    frame = session.scene(800, 600)
    assert len(frame["line_coords"]) == 0 and frame["points"] == 0


def test_on_again_draws_the_map(session):
    full = session.scene(800, 600)["points"]
    assert full > 0
    session.run("map.draw")
    assert session.scene(800, 600)["points"] == 0
    assert spoken(session.run("map.draw")) == ["Map drawn."]
    assert session.scene(800, 600)["points"] == full


def test_reset_all_settings_switches_it_on(session):
    session.run("map.draw", on=False)
    session.run("settings.reset_confirm")
    assert session.settings["draw_map"] is True


def test_settings_dialog_has_the_field(session):
    fields = [f["id"] for t in session.settings_schema()["tabs"] for f in t["fields"]]
    assert "draw_map" in fields
