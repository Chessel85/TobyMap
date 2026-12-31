"""The report's orders by size: a list of areas largest first, one of lines longest first (P6-T65; INF-10)."""
import pytest

import mapcore.report as report_mod
from mapcore.describe import say
from mapcore.report import Report
from mapcore.session import MapSession

WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 1000}


@pytest.fixture
def s(test_pack, test_region_pack):
    s = MapSession(packs=[test_pack, test_region_pack], saved_state=dict(WINCHESTER))
    s.start()
    yield s
    s.store.close()


def of(s, geometry: str) -> list[str]:
    ids = dict.fromkeys(i for index in s.store._indexes for i in index.ids.tolist())
    return [i for i in ids if s.store._geometry_of(s.store.layer_of(i)) == geometry][:60]


def open_report(s, ids):
    line = s._reports.line("search", "all", ids, "report.title_search", name="Things")
    return s._reports.open(line["id"])


def said(r) -> list[str]:
    return [a["text"] for a in r.announcements]


def in_order(s) -> list[str]:
    rep = s._reports.report
    return [rep.ids[k] for k in rep.order]


def finish(s, r):
    """The background work as the web version does it: again for as long as the answer asks."""
    out = []
    while r.report_names:
        r = s.report_names_now()
        out += said(r)
    return r, out


def test_areas_only_can_be_largest_first_and_lines_only_longest_first(s):
    areas, lines, points = of(s, "area"), of(s, "line"), of(s, "point")
    assert min(len(areas), len(lines), len(points)) >= 2

    def by_size(ids):
        return [(o["id"], o["label"]) for o in open_report(s, ids).dialog["sorts"]][3:]

    assert by_size(areas) == [("area", "Largest first"), ("area_up", "Smallest first")]
    assert by_size(lines) == [("length", "Longest first"), ("length_up", "Shortest first")]
    assert by_size(points) == by_size(areas + lines) == by_size(areas + points) == []


def test_a_short_list_of_areas_is_sorted_at_once(s):
    open_report(s, of(s, "area"))
    r = s.run("report.sort", sort="area")
    assert r.report["sort"] == "area" and not r.report["waiting"] and not said(r)
    sizes = [s.store.feature(i).area_km2 for i in in_order(s)]
    assert sizes == sorted(sizes, reverse=True) and sizes[0] > sizes[-1]


def test_a_long_list_of_areas_waits_and_comes_out_the_same(s, monkeypatch):
    monkeypatch.setattr(report_mod, "AREAS_AT_ONCE", 1)
    open_report(s, of(s, "area"))
    r = s.run("report.sort", sort="area")
    assert said(r) == [say("report.waiting_area")] and r.report["waiting"] and r.report["sort"] == "distance"
    r, words = finish(s, r)
    n = s._reports.report.count
    assert r.report["sort"] == "area" and words == [say("report.ready_area", shown=str(n), count=str(n))]
    sizes = [s.store.feature(i).area_km2 for i in in_order(s)]
    assert sizes == sorted(sizes, reverse=True)


def test_a_list_can_be_smallest_or_shortest_first(s):
    """P6-T104: the same sizes, the other way round, and the words said when they come name the order chosen."""
    open_report(s, of(s, "area"))
    s.run("report.sort", sort="area_up")
    sizes = [s.store.feature(i).area_km2 for i in in_order(s)]
    assert sizes == sorted(sizes) and sizes[0] < sizes[-1]
    open_report(s, of(s, "line"))
    r, words = finish(s, s.run("report.sort", sort="length_up"))
    n = s._reports.report.count
    assert r.report["sort"] == "length_up" and words == [say("report.ready_length_up", shown=str(n), count=str(n))]
    lengths = [s.store.length_km(s.store.feature(i)) for i in in_order(s)]
    assert lengths == sorted(lengths)


@pytest.mark.parametrize("slice_s", [0.0, 0.25])
def test_lines_are_measured_in_the_background_a_slice_at_a_time(s, monkeypatch, slice_s):
    monkeypatch.setattr(report_mod, "SLICE_S", slice_s)
    open_report(s, of(s, "line"))
    r = s.run("report.sort", sort="length")
    assert said(r) == [say("report.waiting_length")]
    r, words = finish(s, r)
    n = s._reports.report.count
    assert r.report["sort"] == "length" and words == [say("report.ready_length", shown=str(n), count=str(n))]
    lengths = [s.store.length_km(s.store.feature(i)) for i in in_order(s)]
    assert lengths == sorted(lengths, reverse=True) and lengths[0] > 0
    s.run("report.sort", sort="distance")
    r = s.run("report.sort", sort="length")   # worked out already: nothing to wait for
    assert not said(r) and not r.report_names and r.report["sort"] == "length"


def test_one_job_at_a_time_and_choosing_again_asks_for_no_second(s):
    """The desktop's thread is still reading the names when the order is chosen: the answer that ends it asks for
    the next job, so two never run together."""
    open_report(s, of(s, "line"))
    names = s.report_names_job()
    assert not s.run("report.sort", sort="length").report_names
    s.run("report.sort", sort="distance")
    s.run("report.sort", sort="length")
    assert s.report_names_job() is None
    r = s.report_names_finish(names, s.report_names_read(names))
    assert r.report_names and r.report["waiting"]
    job = s.report_names_job()
    r = s.report_names_finish(job, s.report_names_read(job))
    assert r.report["sort"] == "length" and not r.report_names and s.report_names_job() is None


def test_another_order_chosen_while_measuring_is_kept(s):
    open_report(s, of(s, "line"))
    r = s.run("report.sort", sort="length")
    s.run("report.sort", sort="bearing")
    r, words = finish(s, r)
    assert r.report["sort"] == "bearing" and not words


def test_the_filter_keeps_the_order_by_size(s):
    open_report(s, of(s, "line"))
    r, _words = finish(s, s.run("report.sort", sort="length"))
    every = in_order(s)
    r = s.run("report.filter", text="a")
    kept = in_order(s)
    assert 0 < len(kept) and kept == [i for i in every if i in kept] and r.report["sort"] == "length"


def test_closing_stops_the_measuring(s):
    open_report(s, of(s, "line"))
    s.report_names_now()
    s.run("report.sort", sort="length")
    job = s.report_names_job()
    s.run("report.close")
    assert s.report_names_read(job) is None and s.report_names_finish(job, [0]).report is None


def test_when_it_cannot_be_measured_the_list_stays_and_can_be_asked_again(s):
    open_report(s, of(s, "line"))
    s.report_names_now()
    s.run("report.sort", sort="length")
    r = s.report_names_finish(s.report_names_job(), None)
    assert not r.report["waiting"] and r.report["sort"] == "distance"
    assert s.run("report.sort", sort="length").report_names


def test_beyond_those_measured_lines_are_in_the_order_of_how_far_they_reach(s, monkeypatch):
    monkeypatch.setattr(type(s.store), "MEASURED", 3)
    ids = of(s, "line")
    order = [got for got in s.store.size_order(ids, "length") if got is not None][-1]
    assert sorted(order) == list(range(len(ids)))
    widest = s.store.largest_first(ids, "length")
    assert {ids[k] for k in order[:3]} == set(widest[:3]) and [ids[k] for k in order[3:]] == widest[3:]


def test_an_order_by_size_a_report_does_not_have_changes_nothing():
    rep = Report(["a", "b"], [0.0, 1.0], [0.0, 1.0], 0.0, 0.0)
    assert rep.choose(sort="area") and rep.sort == "distance"
