"""Which subgroups of the Information panel are open (P6-T104, the PO, 31 December 2026; INF-10, NFR-1): one of more
than LONG items closes when what it lists or its order changes, but not the one the focus is in, and lists nothing
while it is closed."""
import pytest

from mapcore.panel import is_heading
from mapcore.session import MapSession

HAMPSHIRE_ID = "osm:r172799"


@pytest.fixture
def s(test_pack, test_region_pack, replace_in_core):
    replace_in_core("LONG", 3)
    s = MapSession(packs=[test_pack, test_region_pack],
                   saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 1000})
    s.start()
    s.set_current_feature(HAMPSHIRE_ID)
    yield s
    s.store.close()


def contains(s) -> dict:
    return next(g for g in s.panel(open={"contains"}) if g["id"] == "contains")


def again(s, heading) -> dict:
    return next(h for h in contains(s)["items"] if h["id"] == heading["id"])


def two_long(s) -> list[dict]:
    long = [h for h in contains(s)["items"] if h["total"] > 3]
    assert len(long) >= 2
    return long[:2]


def step(s) -> None:
    """A move that leaves Hampshire current, as hierarchy mode does."""
    s.run("move.north")
    s.release()
    s.set_current_feature(HAMPSHIRE_ID)


def test_a_long_subgroup_lists_nothing_until_it_is_opened(s, monkeypatch):
    listed = []
    real = s._near_items
    monkeypatch.setattr(s, "_near_items", lambda gid, nears, heading: listed.append(len(nears)) or real(gid, nears, heading))
    long = two_long(s)
    for h in long:
        assert not h["open"] and h["expandable"] and h["children"] == []
        assert h["label"].endswith(f" {h['total']:,}, by distance")   # "Islands 86": how many there are
    before = len(listed)
    s.open_subgroup("contains", long[0]["id"], True)
    h = again(s, long[0])
    assert h["open"] and h["children"] and not again(s, long[1])["open"] and len(listed) > before


def test_a_short_subgroup_stays_open_and_lists_its_items_when_closed(s):
    h = next(h for h in contains(s)["items"] if 0 < h["total"] <= 3)
    assert h["children"] and not h["open"]
    s.open_subgroup("contains", h["id"], True)
    contains(s)
    s.panel_sorts["contains/" + h["id"]] = "name"
    assert again(s, h)["open"]


def test_a_move_closes_the_long_ones_but_not_the_one_the_focus_is_in(s):
    first, second = two_long(s)
    for h in (first, second):
        s.open_subgroup("contains", h["id"], True)
    item = next(c["id"] for c in again(s, first)["children"] if not is_heading(c["id"]))
    s.run("panel.select", item=item, group="contains")
    step(s)
    assert again(s, first)["open"] and again(s, first)["children"]
    assert not again(s, second)["open"] and again(s, second)["children"] == []
    s.run("panel.select", group="contains")   # the focus leaves it: it stays until the next change
    assert again(s, first)["open"]
    step(s)
    assert not again(s, first)["open"]
    s.open_subgroup("contains", first["id"], True)   # and it can be opened again
    assert again(s, first)["children"]


def test_a_new_order_closes_the_long_ones_it_changes(s):
    first, second = two_long(s)
    for h in (first, second):
        s.open_subgroup("contains", h["id"], True)
    contains(s)
    s.run("panel.select", item=first["id"], group="contains")
    s.run("panel.sort")   # this subgroup alone, with the focus on it
    assert again(s, first)["open"] and again(s, second)["open"]
    s.run("panel.select", group="contains")   # an order changed while the focus is elsewhere
    s.panel_sorts = {f"contains/{h['id']}": "name" for h in (first, second)}
    assert not again(s, first)["open"] and not again(s, second)["open"]


def test_opening_another_group_changes_nothing(s):
    first, _second = two_long(s)
    s.open_subgroup("contains", first["id"], True)
    contains(s)
    g = next(g for g in s.panel(open={"contains", "bordering"}) if g["id"] == "contains")
    assert next(h for h in g["items"] if h["id"] == first["id"])["open"]


def test_ctrl_s_on_a_closed_long_subgroup_sorts_it_and_leaves_it_closed(s):
    first, _second = two_long(s)
    s.run("panel.select", item=first["id"], group="contains")
    r = s.run("panel.sort")
    now = again(s, first)
    assert not now["open"] and now["label"].endswith("clockwise from north")
    assert [a["text"] for a in r.announcements] == [now["label"]]
