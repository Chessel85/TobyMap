"""Long bookmark lists (P4-T17ba5; DP236, INF-10, USR-3, USR-5): under each list's heading the first 25 in the
group's order, then Run report holding the whole list; bookmarks join the drawing's limit, and a name that would
overlap another is left out; a file of more than 1,000 bookmarks says how many and suggests a scale range."""
import pytest

from mapcore import bookmark_files as bf
from mapcore import bookmarks as bm
from mapcore.describe import say
from mapcore.geo import geodesy
from mapcore.render import scene as scene_mod
from mapcore.report import PANEL_FIRST, is_report_line
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 100000, "step_m": 1000}
W, H = 800, 600


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    s.start()
    yield s
    s.store.close()


def said(r) -> str:
    return " ".join(a["text"] for a in r.announcements)


def stocked(s, count=60):
    """Walks: count bookmarks on a line running east from far away to where you are, named so that name order,
    list order and distance order all differ: W59 is the nearest, the list starts with the furthest."""
    b = s.bookmarks
    b.lists[0].name = "Walks"
    for k in range(count):
        b.add(0, f"W{(k * 7) % count:02d}", 51.06, -1.31 - 0.02 * (count - 1 - k))
    s.bookmarks_changed(s.start())


def walks(s) -> dict:
    g = next(g for g in s.panel(open={"bookmarks"}) if g["id"] == "bookmarks")
    return g["items"][0]


def shown(heading) -> list[dict]:
    return [c for c in heading["children"] if not is_report_line(c["id"])]


def test_a_long_list_shows_its_first_25_nearest_first_then_run_report(s):
    stocked(s)
    h = walks(s)
    assert [c["id"] for c in shown(h)] == [f"bookmark:0:{k}" for k in range(59, 59 - PANEL_FIRST, -1)]
    assert is_report_line(h["children"][-1]["id"])


def test_a_long_route_shows_its_first_25_in_route_order_then_run_report(s):
    stocked(s)
    s.bookmarks.set_route(0, True)
    s.bookmarks_changed(s.start())
    h = walks(s)
    assert h["label"] == "Walks, 60 items"   # the count is of the whole list
    assert [c["id"] for c in shown(h)] == [f"bookmark:0:{k}" for k in range(PANEL_FIRST)]
    line = h["children"][-1]
    assert is_report_line(line["id"]) and line["label"] == say("report.line", count="60")


def test_a_short_list_has_no_run_report(s):
    stocked(s, count=PANEL_FIRST)
    assert not any(is_report_line(c["id"]) for c in walks(s)["children"])


def test_ctrl_s_changes_which_25_are_shown(s):
    stocked(s)
    marks = s.bookmarks.lists[0].bookmarks
    s.panel_sorts["bookmarks"] = "distance"
    near = shown(walks(s))
    every = sorted(range(len(marks)), key=lambda k: geodesy.inverse(51.06, -1.31, marks[k].lat, marks[k].lon)[0])
    assert [c["id"] for c in near] == [f"bookmark:0:{k}" for k in every[:PANEL_FIRST]]
    s.panel_sorts["bookmarks"] = "name"
    by_name = [c["name"] for c in shown(walks(s))]
    assert by_name == sorted(m.name for m in marks)[:PANEL_FIRST]
    s.panel_sorts["bookmarks"] = "bearing"
    assert len(shown(walks(s))) == PANEL_FIRST and is_report_line(walks(s)["children"][-1]["id"])


def test_run_report_holds_the_whole_list_with_its_names_and_goes_to_a_bookmark(s):
    stocked(s)
    line = walks(s)["children"][-1]
    r = s.run("panel.go", item=line["id"])
    assert r.dialog["kind"] == "report" and r.dialog["title"] == "Walks, 60 items" and r.dialog["count"] == 60
    assert r.report_names is False   # the names are in the list already: nothing waits
    r = s.run("report.sort", sort="name")
    assert not r.announcements and r.report["sort"] == "name"
    rows = s.report_rows(0, 3)
    assert [row["label"].split(",")[0] for row in rows] == ["W00", "W01", "W02"]
    r = s.run("report.go", row=0)
    mark = s._bookmark_of_id(rows[0]["id"])
    assert mark.name == "W00" and (s.world.lat, s.world.lon) == pytest.approx((mark.lat, mark.lon))
    assert s.current_bookmark is mark
    assert r.focus == {"region": "panel", "group": "bookmarks", "heading": True} and r.report == {"open": False}


def test_a_change_to_the_bookmarks_is_seen_at_once(s):
    stocked(s)
    s.bookmarks.lists[0].bookmarks[-1].name = "Renamed"   # the nearest, so among the first 25
    s.bookmarks_changed(s.start())
    assert shown(walks(s))[0]["name"] == "Renamed"


# The map ---------------------------------------------------------------------------------------------------

def test_bookmarks_join_the_drawing_limit_nearest_the_centre(s, monkeypatch):
    monkeypatch.setattr(scene_mod, "BOOKMARK_DRAW_LIMIT", 10)
    stocked(s)
    frame = s.scene(W, H)
    assert len(frame["bookmarks"]) == 10 and frame["trimmed"] is True
    xs = sorted(m["x"] for m in frame["bookmarks"])
    assert xs[-1] == pytest.approx(W / 2, abs=1)   # the one where you are is kept
    assert s.status_text().endswith("Some bookmarks are not drawn at this scale.")
    monkeypatch.setattr(scene_mod, "BOOKMARK_DRAW_LIMIT", 2000)
    s.bookmarks_changed(s.start())
    frame = s.scene(W, H)
    assert frame["trimmed"] is False and len(frame["bookmarks"]) > 10


def test_a_name_that_would_overlap_another_is_left_out(s):
    b = s.bookmarks
    for k in range(5):   # five in a row, a pixel or two apart: one name only
        b.add(0, f"Crowded {k}", 51.06, -1.31 + 0.0001 * k)
    b.add(0, "Alone", 50.9, -1.31)
    s.bookmarks_changed(s.start())
    marks = s.scene(W, H)["bookmarks"]
    assert len(marks) == 6
    names = [m["text"] for m in marks if m["text"]]
    assert "Alone" in names and sum(n.startswith("Crowded") for n in names) == 1


def test_the_selected_bookmark_keeps_its_name(s):
    b = s.bookmarks
    for k in range(5):
        b.add(0, f"Crowded {k}", 51.06, -1.31 + 0.0001 * k)
    s.bookmarks_changed(s.start())
    s.selected = "bookmark:0:4"
    marks = s.scene(W, H)["bookmarks"]
    assert next(m for m in marks if m["selected"])["text"] == "Crowded 4"


# Opening a large file ----------------------------------------------------------------------------------------

def test_a_file_of_more_than_1000_bookmarks_says_how_many_and_suggests_a_scale_range(s):
    b = bm.Bookmarks(lists=[bm.BookmarkList("Trig points")])
    for k in range(1001):
        b.add(0, f"T{k}", 51.0 + k / 10000, -1.3)
    r = s.run("bookmark.manager_file_opened", text=bf.geojson_text(b, 0))
    assert said(r) == ("Opened 1,001 bookmarks into Trig points. " + say("bookmark_files.large", count="1,001"))
    b.lists[0].bookmarks.pop()
    assert said(s.run("bookmark.manager_file_opened", text=bf.geojson_text(b, 0))) == \
        "Opened 1,000 bookmarks into Trig points 2."


@pytest.mark.parametrize("name", ["Côtes-d'Armor", "  Hello,  World! ", "O`Neil's  Bar", "ABC_def-12", "x\ty\x7fz",
                                  "Ærø", "", "Straße", "Point 00001 Oak"])
def test_the_reports_quick_plain_name_is_the_searchs(name):
    """The report makes plain-ASCII names plain its own quicker way (P4-T17ba5): the same words as search's."""
    from mapcore.report import plain
    from mapcore.search import normalise

    assert plain(name) == normalise(name)
