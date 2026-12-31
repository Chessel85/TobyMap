"""Search results: the first 25, then Run report (P4-T17ba4, DP235, INF-10, SRB-1, SRB-4, INF-9).

* Search by name, Browse by category and the query builder fill the Search group; more than PANEL_FIRST shows its
  first PANEL_FIRST in the group's order, then Run report, holding them all. The heading counts them all.
* Browse and the query builder keep everything they find: there is no limit of 2,000 (BROWSE_LIMIT went).
* A search by name keeps its best SEARCH_REPORT_LIMIT for the group; the search dialog lists SEARCH_LIMIT, 25.
* The first PANEL_FIRST follow the group's order, so Ctrl+S changes which are shown; they are picked with no
  record read, and only they are read and measured.
"""
import pytest

import mapcore.session as session_mod
from mapcore.report import PANEL_FIRST, is_report_line
from mapcore.session import MapSession

EUROPE = "continent:europe"   # 45 countries in the test pack with continents
SWITZERLAND = {"lat": 46.95, "lon": 7.45, "zoom_m": 1000000, "step_m": 10000}


@pytest.fixture
def europe(continents_pack):
    s = MapSession(packs=[continents_pack], saved_state=dict(SWITZERLAND))
    s.start()
    s.run("tree.go", id=EUROPE)
    yield s
    s.store.close()


def search_group(s) -> dict:
    return next(g for g in s.panel(open={"search"}) if g["id"] == "search")


def browse_countries(s):
    r = s.run("browse.open")
    index = next(i for i, line in enumerate(r.dialog["lines"]) if line.startswith("Countries "))
    return s.run("browse.choose", index=index)


def features(group) -> list[dict]:
    return [i for i in group["items"] if not is_report_line(i["id"])]


def test_the_search_dialog_lists_25():
    assert session_mod.SEARCH_LIMIT == 25 and PANEL_FIRST == 25


def test_browsing_more_than_25_shows_the_first_25_by_name_then_run_report(europe):
    said = browse_countries(europe)
    assert said.announcements[-1]["text"] == "Countries: 45 inside Europe, in the Search group."
    assert len(europe.search_found) == 45
    europe.panel_sorts["search"] = "name"
    group = search_group(europe)
    assert group["label"].startswith("Search, 45 items")
    shown = features(group)
    assert len(shown) == PANEL_FIRST
    names = [i["name"].casefold() for i in shown]
    assert names == sorted(names)
    every = sorted((f.name.casefold() for f in europe.search_found.values()))
    assert names == every[:PANEL_FIRST]   # the first 25 by name of all 45, not any 25
    line = group["items"][-1]
    assert is_report_line(line["id"]) and line["label"] == "Run report, 45 items"
    r = europe.run("panel.go", item=line["id"])
    assert r.dialog["kind"] == "report" and r.dialog["title"] == "Search, 45 items"
    assert r.dialog["count"] == 45


def test_ctrl_s_changes_which_25_are_shown(europe):
    browse_countries(europe)
    europe.panel_sorts["search"] = "name"
    by_name = {i["id"] for i in features(search_group(europe))}
    europe.panel_sorts["search"] = "distance"
    shown = features(search_group(europe))
    ids = list(europe.search_found)
    nearest = {ids[k] for k in europe.store.nearest_boxes(ids, europe.world.lat, europe.world.lon, PANEL_FIRST)}
    assert {i["id"] for i in shown} == nearest != by_name
    assert [i["distance_m"] for i in shown] == sorted(i["distance_m"] for i in shown)
    assert is_report_line(search_group(europe)["items"][-1]["id"])   # Run report stays last
    europe.panel_sorts["search"] = "bearing"
    assert len(features(search_group(europe))) == PANEL_FIRST


def test_only_the_25_shown_are_read(europe, monkeypatch):
    browse_countries(europe)
    read = []
    feature = europe.store.feature

    def counted(identifier):
        if identifier in europe.search_found:
            read.append(identifier)
        return feature(identifier)

    monkeypatch.setattr(europe.store, "feature", counted)
    search_group(europe)
    assert 0 < len(set(read)) <= PANEL_FIRST


def test_a_query_keeps_everything_it_finds(europe):
    said = europe.run("query.run", layer="countries", relation="inside", of=EUROPE)
    assert said.announcements[-1]["text"] == "Countries inside Europe: 45, in the Search group."
    assert len(europe.search_found) == 45
    group = search_group(europe)
    assert group["label"].startswith("Countries inside Europe, 45 items")
    assert len(features(group)) == PANEL_FIRST
    r = europe.run("panel.go", item=group["items"][-1]["id"])
    assert r.dialog["title"] == "Countries inside Europe, 45 items"


def test_a_search_by_name_lists_25_and_the_group_keeps_its_best_matches(europe):
    r = europe.run("search.query", text="a")
    assert len(r.found["lines"]) == 25
    kept = list(europe.search_found)
    assert len(kept) > 25 and kept[:25] == r.found["ids"]   # the dialog's 25 first, in the same order
    europe.panel_sorts["search"] = "natural"   # best match first
    group = search_group(europe)
    shown = features(group)
    assert [i["id"] for i in shown] == r.found["ids"]   # as found: the best 25
    assert group["items"][-1]["label"] == f"Run report, {len(kept)} items"


def test_a_search_by_name_keeps_at_most_its_limit(europe, replace_in_core):
    replace_in_core("SEARCH_REPORT_LIMIT", 30)
    europe.run("search.query", text="a")
    assert len(europe.search_found) == 30
    replace_in_core("SEARCH_REPORT_LIMIT", 500)
    europe.run("search.query", text="a")
    every = set(europe.search_found)
    # 31 with the word list (P5-T13aw): the names with a word starting with "a". The prefix records also gave 8
    # whose only such word is a small word, such as Trinidad and Tobago, which shared a record with "a" by chance.
    assert len(every) == 31
    # Only 10 put into words: the rest are kept as the index gives them, the same 31.
    assert len(europe.search("a", limit=5)) == 5
    assert set(europe.search_found) == every


def test_a_short_search_has_no_run_report(europe):
    r = europe.run("search.query", text="la")
    assert 0 < len(r.found["lines"]) <= PANEL_FIRST
    assert not any(is_report_line(i["id"]) for i in search_group(europe)["items"])
