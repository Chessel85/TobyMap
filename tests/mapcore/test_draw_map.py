"""Map curtain (was Draw the map), a setting, a command and a Map menu item (P4-T17ax, R9; P5-T13aj)."""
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


def test_it_is_open_at_first_and_in_the_map_menu(session):
    assert session.settings["map_curtain"] is False and session.toggles()["map.curtain"] is False
    assert registry.by_name("map.curtain").toggle


def test_closed_draws_a_plain_background_and_says_so(session):
    r = session.run("map.curtain")
    assert spoken(r) == ["Map not drawn."] and r.redraw and r.settings_changed
    assert session.toggles()["map.curtain"] is True
    frame = session.scene(800, 600)
    assert len(frame["line_coords"]) == 0 and frame["points"] == 0


def test_open_again_draws_the_map(session):
    full = session.scene(800, 600)["points"]
    assert full > 0
    session.run("map.curtain")
    assert session.scene(800, 600)["points"] == 0
    assert spoken(session.run("map.curtain")) == ["Map drawn."]
    assert session.scene(800, 600)["points"] == full


def test_reset_all_settings_opens_it(session):
    session.run("map.curtain", on=True)
    session.run("settings.reset_confirm")
    assert session.settings["map_curtain"] is False


def test_settings_dialog_has_the_field(session):
    fields = [f["id"] for t in session.settings_schema()["tabs"] for f in t["fields"]]
    assert "map_curtain" in fields


def test_a_saved_draw_the_map_is_kept_turned_round():   # P5-T13aj
    from mapcore.settings import Settings
    assert Settings({"draw_map": False}).values["map_curtain"] is True
    assert Settings({"draw_map": True}).values["map_curtain"] is False
    assert "draw_map" not in Settings({"draw_map": True}).values
