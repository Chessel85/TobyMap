"""Contained by lists an area's cities and towns whatever the view, by population (P6-T123, INF-4).

The PO went to Kentucky from a search, which fits it in a view of 1,000 kilometres, and could not find Louisville in
it: cities and towns are shown only at views of 500 kilometres or closer, so Contained by did not say there were any.
"""
import pytest

import mapcore.report as report_mod
from mapcore.describe.describer import population
from mapcore.session import MapSession

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")

EUROPE = "continent:europe"
TOWNS = "heading:towns"


@pytest.fixture
def s(continents_pack):
    s = MapSession(packs=[continents_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 1_000_000, "step_m": 1000})
    s.start()
    s.set_current_feature(EUROPE)
    assert len(every(s)) > 2, "the test needs towns in Europe"
    yield s
    s.store.close()


def towns(s) -> dict | None:
    items = next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")["items"]
    return next((h for h in items if h["id"] == TOWNS), None)


def listed(heading) -> list[str]:
    return [c["id"] for c in heading["children"] if not report_mod.is_report_line(c["id"])]


def every(s) -> list[str]:
    return s.store.held_ids(s.current_feature, ["towns"])


def people(s, identifier) -> float:
    return population(s.store.feature(identifier).record) or 0.0


def test_towns_are_listed_in_a_view_too_wide_to_show_them(s):
    assert s.world.zoom_m > s.layers.get("towns").max_zoom_m
    got = towns(s)
    assert got is not None
    assert set(listed(got)) == set(every(s))
    assert got["label"] == f"Cities and towns {len(every(s))}, by population"


def test_the_most_people_come_first_and_only_the_first_are_shown(s, replace_in_core):
    want = sorted((people(s, i) for i in every(s)), reverse=True)
    assert [people(s, i) for i in listed(towns(s))] == want
    replace_in_core("PANEL_FIRST", 2)
    s._panel_cache = None
    got = towns(s)
    assert [people(s, i) for i in listed(got)] == want[:2]
    assert report_mod.is_report_line(got["children"][-1]["id"])
    assert set(s._reports.lists[got["children"][-1]["id"]][3]()) == set(every(s))   # the report holds them all


@pytest.mark.parametrize("how, key", [("name", "name"), ("distance", "distance_m")])
def test_any_other_order_is_of_them_all(s, replace_in_core, how, key):
    s.panel_sorts["contains/" + TOWNS] = how
    whole = [c[key] for c in towns(s)["children"]]
    replace_in_core("PANEL_FIRST", 2)
    s._panel_cache = None
    got = [c[key] for c in towns(s)["children"] if not report_mod.is_report_line(c["id"])]
    assert len(got) == 2 and sorted(got) == sorted(whole)[:2]


def test_the_layer_switched_off_lists_none(s):
    s.run("layers.set", layer="towns", field="on", value=False)
    assert towns(s) is None


def test_the_places_inside_are_those_the_pack_stores(s):
    assert set(s.store.places_inside(s.current_feature, "towns")) == set(every(s))
    assert set(s.store.largest_places(s.current_feature, "towns")) == set(every(s))


def test_down_lists_the_same_first_towns_as_contained_by(s, replace_in_core):
    def down() -> tuple[str, list[str]]:
        r = s.run("move.south")
        k = next(k for k, line in enumerate(r.dialog["lines"]) if line.startswith("Cities and towns"))
        line = r.dialog["lines"][k]
        s.run("hierarchy.choose", index=k)
        return line, [identifier for _kind, identifier in s._choices]

    s.run("mode.toggle")
    s.set_current_feature(EUROPE)
    n = len(every(s))
    assert down() == (f"Cities and towns {n}", listed(towns(s)))
    replace_in_core("PANEL_FIRST", 2)
    s._panel_cache = None
    assert down() == (f"Cities and towns: first 2 of {n}, by population", listed(towns(s)))
    s.panel_sorts["contains/" + TOWNS] = "name"
    s._panel_cache = None
    assert down() == (f"Cities and towns: first 2 of {n}, by name", listed(towns(s)))
