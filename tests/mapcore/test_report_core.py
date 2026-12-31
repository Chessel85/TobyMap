"""The report of a long list (P4-T17ba1, DP227, INF-10, ACC-7): the core's side.

* An Information panel list of more than PANEL_FIRST items shows its first PANEL_FIRST, then Run report; Enter on
  it opens the report dialog with every item, nearest first, each measured to its centre.
* The report opens with no name read; the rows in view read their own; the rest are read in the background.
* Name order and the filter, asked for before the names are read, wait for them and say so; they are made when the
  names come.
* Go to moves to the chosen item as Enter in the panel does; Close lets the report go, and a names read still
  running is thrown away.
"""
import threading

import pytest

import mapcore.report as report_mod
from mapcore import panel as panel_table
from mapcore.describe import say
from mapcore.report import Report, is_report_line
from mapcore.session import MapSession

# What the lists hold: every subgroup open, as a long one lists nothing while it is closed (P6-T104).
pytestmark = pytest.mark.usefixtures("subgroups_open")

ATLANTIC = "vliz:goas:north-atlantic-ocean"   # 48 countries on its shores
AZORES = {"lat": 38.5, "lon": -28.0, "zoom_m": 1000000, "step_m": 25000}


@pytest.fixture
def atlantic(test_pack, replace_in_core):
    replace_in_core("PANEL_FIRST", 5)
    s = MapSession(packs=[test_pack], saved_state=dict(AZORES))
    s.start()
    s.set_current_feature(ATLANTIC)
    yield s
    s.store.close()


def said(r) -> list[str]:
    return [a["text"] for a in r.announcements]


def run_report_line(s) -> dict:
    group = next(g for g in s.panel(open={"bordering"}) if g["id"] == "bordering")
    countries = next(i for i in group["items"] if i["id"] == panel_table.HEADING_PREFIX + "shores:countries")
    last = countries["children"][-1]
    assert is_report_line(last["id"])
    return last


def open_report(s):
    line = run_report_line(s)
    return s.run("panel.go", item=line["id"])


# The Report itself, with made-up items. ----------------------------------------------------------------------

def made_up(names=None) -> Report:
    lats, lons = [0.0, 0.0, 2.0, -3.0], [1.0, -0.5, 0.0, 0.0]
    return Report(["a", "b", "c", "d"], lats, lons, 0.0, 0.0, names=names)


def test_nearest_and_bearing_need_no_names():
    rep = made_up()
    assert not rep.names_read
    assert [rep.ids[k] for k in rep.order] == ["b", "a", "c", "d"]
    assert rep.choose(sort="bearing")
    assert [rep.ids[k] for k in rep.order] == ["c", "a", "d", "b"]   # north, east, south, west


def test_name_order_and_the_filter_wait_for_the_names():
    rep = made_up()
    before = list(rep.order)
    assert not rep.choose(sort="name")
    assert rep.waiting and list(rep.order) == before and rep.sort == "distance"
    assert not rep.choose(text="éco")   # the filter waits too, and is kept with the order
    assert rep.pending == {"sort": "name", "text": "éco"}
    assert rep.give_all_names(["Zed", "Écosse", "Ecole", "Aire"])
    assert not rep.waiting and rep.sort == "name"
    assert [rep.ids[k] for k in rep.order] == ["c", "b"]   # Ecole, Écosse: "eco", accents ignored, by name


def test_an_empty_filter_does_not_wait():
    rep = made_up()
    assert rep.choose(text="   ")
    assert not rep.waiting


def test_names_read_for_rows_are_kept():
    rep = made_up()
    rep.give_names([1], ["Bay"])
    assert rep.unnamed([0, 1]) == [0]
    assert not rep.give_all_names(["A", "other", "C", "D"])   # nothing waited
    assert rep.names == ["A", "Bay", "C", "D"]


# The dialog, from the panel. --------------------------------------------------------------------------------

def test_a_long_shores_list_ends_in_run_report(atlantic):
    line = run_report_line(atlantic)
    assert line["label"] == say("report.line", count="48")
    assert not line.get("children")


def test_run_report_opens_the_report_with_no_name_read(atlantic, monkeypatch):
    s = atlantic
    read = []
    real = s.store.names_of
    monkeypatch.setattr(s.store, "names_of", lambda ids, *a, **k: read.extend(ids) or real(ids, *a, **k))
    r = open_report(s)
    assert r.dialog["kind"] == "report"
    layer = s.layers.get("countries").name
    assert r.dialog["title"] == say("report.title_shores", name=s.current_feature.name, layer=layer, count="48")
    assert r.dialog["close"] == "report.close" and r.dialog["go"] == "report.go"
    assert [o["id"] for o in r.dialog["sorts"]] == ["distance", "bearing", "name", "area", "area_up"]
    assert r.report["count"] == 48 and r.report["shown"] == 48 and not r.report["names_read"]
    assert r.report_names
    assert read == []
    # The rows in view read only their own names.
    rows = s.report_rows(0, 10)
    assert [row["row"] for row in rows] == list(range(10))
    assert len(read) == 10
    assert all(row["label"] and not row["label"].startswith(",") for row in rows)
    # Nearest first.
    rep = s._reports.report
    distances = [rep.distances[rep.ids.index(row["id"])] for row in s.report_rows(0, 48)]
    assert distances == sorted(distances)
    assert s.report_rows(46, 10)[-1]["row"] == 47


def test_the_report_measures_to_each_features_stored_centre(atlantic):
    """P4-T17ad: the centre Within and Enter use, the point the build stored, from the feature table."""
    s = atlantic
    open_report(s)
    rep = s._reports.report
    for k, identifier in enumerate(rep.ids):
        lon, lat = s.store.feature(identifier).record["point"]
        assert (rep.lats[k], rep.lons[k]) == pytest.approx((lat, lon))


def test_name_order_waits_then_comes_with_the_names(atlantic):
    s = atlantic
    open_report(s)
    r = s.run("report.sort", sort="name")
    assert say("report.waiting") in said(r)
    assert r.report["waiting"] and r.report["sort"] == "distance"
    r = s.report_names_now()
    assert r.report["names_read"] and not r.report["waiting"] and r.report["sort"] == "name"
    assert say("report.ready", shown="48", count="48") in said(r)
    labels = [row["label"] for row in s.report_rows(0, 48)]
    names = [s._reports.report.names[s._reports.report.ids.index(row["id"])] for row in s.report_rows(0, 48)]
    assert names == sorted(names, key=lambda n: (report_mod.normalise(n)))
    assert len(labels) == 48


def test_the_filter_narrows_the_list(atlantic):
    s = atlantic
    open_report(s)
    s.report_names_now()
    r = s.run("report.filter", text="FRANCE")
    assert r.report["shown"] >= 1 and r.report["shown_text"] == say(
        "report.shown", shown=f"{r.report['shown']}", count="48")
    assert all("france" in row["label"].lower() for row in s.report_rows(0, 48))
    r = s.run("report.filter", text="")
    assert r.report["shown"] == 48


def test_a_names_read_in_the_background(atlantic):
    s = atlantic
    open_report(s)
    s.run("report.filter", text="a")
    job = s.report_names_job()
    assert job is not None and s.report_names_job() is None   # taken once
    got = {}
    t = threading.Thread(target=lambda: got.update(names=s.report_names_read(job)))
    t.start()
    t.join()
    r = s.report_names_finish(job, got["names"])
    assert r.report["filter"] == "a" and not r.report["waiting"] and r.report["shown"] < 48


def test_closing_throws_a_names_read_away(atlantic):
    s = atlantic
    open_report(s)
    job = s.report_names_job()
    r = s.run("report.close")
    assert r.report == {"open": False}
    assert s.report_names_read(job) is None
    assert s.report_names_finish(job, ["x"] * 48).report is None


def test_go_to_moves_to_the_item_and_closes(atlantic):
    s = atlantic
    open_report(s)
    row = s.report_rows(0, 1)[0]
    r = s.run("report.go", row=0)
    assert r.report == {"open": False}
    assert s.current_feature.id == row["id"]
    assert r.focus == {"region": "panel", "group": "bordering", "heading": True}
    assert s._reports.report is None


def test_the_report_commands_are_in_the_registry():
    from mapcore.commands import registry
    names = {c.name for c in registry.load()}
    assert {"report.open", "report.sort", "report.filter", "report.go", "report.close"} <= names
