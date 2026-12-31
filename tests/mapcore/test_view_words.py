"""The view, as said and shown: how much of the world is seen across, twice the distance kept (P6-T110; NAV-13)."""
from pathlib import Path

import pytest
import yaml

from mapcore.describe import words
from mapcore.world import state


@pytest.mark.parametrize("kept, units, said", [
    (100, "metric", "200 metres"), (500, "metric", "1 kilometre"), (2500, "metric", "5 kilometres"),
    (500_000, "metric", "1,000 kilometres"), (10_000_000, "metric", "20,000 kilometres"),
    (228.6, "imperial", "500 yards"), (804.672, "imperial", "1 mile"), (6000 * 1609.344, "imperial", "12,000 miles")])
def test_a_view_is_twice_the_distance_kept(kept, units, said):
    assert words.view_text(kept, units) == said


def test_every_view_in_the_lists_is_a_round_number_and_no_two_are_the_same():
    with open(Path(state.__file__).parents[1] / "defaults.yaml", encoding="utf-8") as f:
        d = yaml.safe_load(f)
    for units, zooms in (("metric", d["zoom_list_m"]), ("imperial", state._imperial_metres(d["zoom_list_imperial"]))):
        said = [words.view_text(z, units) for z in zooms]
        assert len(set(said)) == len(said) and not any("." in s for s in said), said


def test_the_hearing_range_is_half_the_view(test_pack):
    from mapcore.session import MapSession
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.2, "lon": 1.2, "zoom_m": 5000, "step_m": 250})
    s.start()
    assert "View 10 kilometres, step 250 metres." in s.press("H").announcements[0]["text"]
    assert s.world.zoom_m == 5000   # what is kept, and everything measures by, is as it was
    s.store.close()


def test_the_bookmark_managers_maximum_view_goes_down_from_the_largest(test_pack):
    from mapcore.session import MapSession
    s = MapSession(packs=[test_pack])
    s.start()
    d = s.run("bookmark.manager_open").dialog
    assert d["words"]["min_zoom"] == "Minimum view" and d["words"]["max_zoom"] == "Maximum view"
    assert d["zooms"][0]["value"] < d["zooms"][-1]["value"] and d["zooms_farthest"] == d["zooms"][::-1]
    s.store.close()
