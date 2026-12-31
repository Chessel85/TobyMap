"""Crossed by, under "Crossings of River Itchen" (P4-T17au, DP231, DP240; INF-6).

The build stores where each line is crossed by another (the line-crossings stage, written by the writing stage),
each point with its kind: bridge, tunnel, culvert, ford or level crossing, and where it joins another: junction,
flows into, or meets (the PO, 11 December 2026). A line's Overlapping group lists them
under "Crossed by", nearest first, said with the kind: "B3330, on a bridge over it, 40 metres north". Only those
in the map window, of lines shown at this zoom level; the Run report holds every line crossing it. The test pack has
only two lines, the River Itchen and the Rhine, so the stored crossings are made up here.
"""
import pytest

from mapcore import panel as panel_table
from mapcore.session import MapSession

ITCHEN = "osm:r7703089"
RHINE = "osm:r123924"
IN_SOUTHAMPTON = {"lat": 50.91, "lon": -1.40, "zoom_m": 25000, "step_m": 5000}
NEAR = (50.912, -1.40)       # about 220 metres north
FURTHER = (50.92, -1.39)     # about 1.3 kilometres north-east
FAR = (51.5, -0.1)           # London, beyond the map window


def _session(test_pack, crossings, monkeypatch):
    s = MapSession(packs=[test_pack], saved_state=dict(IN_SOUTHAMPTON))
    s.start()
    monkeypatch.setattr(s.store, "crossings", lambda identifier: crossings if identifier == ITCHEN else [])
    s.set_current_feature(ITCHEN)
    return s


def _crossed(s):
    g = next(g for g in s.panel(open={"overlapping"}) if g["id"] == "overlapping")
    return next((i for i in g["items"] if panel_table.is_heading(i["id"]) and i["label"].startswith("Crossed by")),
                None), g


def test_each_crossing_in_the_window_is_listed_nearest_first_with_its_kind(test_pack, monkeypatch):
    s = _session(test_pack, [[RHINE, FURTHER[1], FURTHER[0], "tunnel", 1],
                             [RHINE, NEAR[1], NEAR[0], "bridge", 2],
                             [RHINE, FAR[1], FAR[0], None, 0]], monkeypatch)
    heading, g = _crossed(s)
    assert g["label"].startswith("Crossings of River Itchen")
    assert heading["label"] == "Crossed by 2, by distance"
    labels = [c["label"] for c in heading["children"]]
    assert labels[0].startswith("Rhine, on a bridge over it, ")
    assert labels[0].endswith(" north")
    assert labels[1].startswith("Rhine, over its tunnel, ")
    s.store.close()


@pytest.mark.parametrize("kind, by, words", [
    ("bridge", 1, "under its bridge"), ("bridge", 0, "bridge"), ("tunnel", 2, "in a tunnel under it"),
    ("culvert", 2, "in a culvert under it"), ("culvert", 1, "over its culvert"), ("ford", 0, "ford"),
    ("level crossing", 0, "level crossing"), (None, 0, "crosses it"),
    # The joinings (the PO, 11 December 2026): a junction, a waterway flowing in or flowed into, a line ending on it.
    ("junction", 0, "junction"), ("flows into", 2, "flows into it"), ("flows into", 1, "which it flows into"),
    ("meets", 0, "meets it")])
def test_each_kind_is_said(test_pack, monkeypatch, kind, by, words):
    s = _session(test_pack, [[RHINE, NEAR[1], NEAR[0], kind, by]], monkeypatch)
    heading, _g = _crossed(s)
    assert heading["children"][0]["label"].startswith(f"Rhine, {words}, ")
    s.store.close()


def test_a_junction_where_you_are_is_said_here(test_pack, monkeypatch):
    """At a junction in network mode, Crossed by says the road joining there "here", not "0 metres north" (the PO,
    11 December 2026)."""
    s = _session(test_pack, [[RHINE, IN_SOUTHAMPTON["lon"], IN_SOUTHAMPTON["lat"], "junction", 0],
                             [RHINE, NEAR[1], NEAR[0], "junction", 0]], monkeypatch)
    heading, _g = _crossed(s)
    assert [c["label"] for c in heading["children"]][0] == "Rhine, junction, here"
    assert heading["children"][1]["label"].startswith("Rhine, junction, ") and \
        heading["children"][1]["label"].endswith(" north")
    s.store.close()


def test_a_junction_where_you_are_is_listed_at_a_scale_where_its_line_is_not_shown(test_pack, monkeypatch):
    """The PO, 11 December 2026: at 1 kilometre, where streets are not drawn, the junction you are at is still listed;
    one further away is not."""
    s = _session(test_pack, [[RHINE, IN_SOUTHAMPTON["lon"], IN_SOUTHAMPTON["lat"], "junction", 0],
                             [RHINE, NEAR[1], NEAR[0], "junction", 0]], monkeypatch)
    monkeypatch.setattr(s, "_shown_at_scale", lambda feature: False)
    heading, _g = _crossed(s)
    assert [c["label"] for c in heading["children"] if not c["label"].startswith("Run report")] \
        == ["Rhine, junction, here"]
    s.store.close()


def test_enter_goes_to_the_crossing(test_pack, monkeypatch):
    s = _session(test_pack, [[RHINE, FURTHER[1], FURTHER[0], "bridge", 2]], monkeypatch)
    heading, _g = _crossed(s)
    s.run("panel.go", item=heading["children"][0]["id"], group="overlapping")
    assert (s.world.lat, s.world.lon) == pytest.approx(FURTHER)
    s.store.close()


def test_none_in_the_window_leaves_only_the_run_report(test_pack, monkeypatch):
    s = _session(test_pack, [[RHINE, FAR[1], FAR[0], "bridge", 2]], monkeypatch)
    heading, g = _crossed(s)
    assert heading is None
    report = [i for i in g["items"] if i["label"].startswith("Run report")]
    assert report and report[-1]["label"] == "Run report, 1 item"
    s.store.close()


def test_a_layer_that_is_off_is_left_out(test_pack, monkeypatch):
    s = _session(test_pack, [[RHINE, NEAR[1], NEAR[0], "bridge", 2]], monkeypatch)
    s.run("layers.set", layer="rivers", field="on", value=False)
    heading, _g = _crossed(s)
    assert heading is None
    s.store.close()


def test_no_crossings_stored_adds_nothing(test_pack, monkeypatch):
    s = _session(test_pack, [], monkeypatch)
    heading, g = _crossed(s)
    assert heading is None
    assert g["items"][0]["label"].startswith("Passes through")
    s.store.close()


def test_every_crossing_listed_has_no_run_report_but_one_left_out_does(test_pack, monkeypatch):
    s = _session(test_pack, [[RHINE, NEAR[1], NEAR[0], "bridge", 2]], monkeypatch)
    heading, _g = _crossed(s)
    assert [c["label"] for c in heading["children"] if c["label"].startswith("Run report")] == []
    s.store.close()
    s = _session(test_pack, [[RHINE, NEAR[1], NEAR[0], "bridge", 2], [RHINE, FAR[1], FAR[0], "bridge", 2]],
                 monkeypatch)
    heading, _g = _crossed(s)
    assert heading["children"][-1]["label"] == "Run report, 1 item"
    s.store.close()
