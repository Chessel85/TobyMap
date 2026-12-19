"""P6-T13a and P6-T13d: the named-centres stage and the quality report's areas whose centroid is outside them (DP313, DP330).

The stage gives each area from an OpenStreetMap relation its "label" member (named centre) and "admin_centre" member,
from the planet file or a sample file; the writing stage keeps them and gives the centre by the PO's rule. On the test
pack, whose sample file is tests/samples/named-centres.json, and on a stand-in for GeoDesk for the planet's reading.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from mapcore.packs.pack import Pack
from mapdata.pipeline import report
from mapdata.stages import named_centres

HAMPSHIRE, KENT = "osm:r172799", "osm:r172385"


def _records(pack: Path) -> dict:
    with Pack(pack, check_app=False) as p:
        return {f["id"]: f for f in (p.feature(n) for n in range(p.manifest["features"]["count"]))}


def test_the_test_pack_keeps_each_areas_named_and_admin_centre(test_pack):
    records = _records(test_pack)
    assert records[HAMPSHIRE]["named_centre"] == {"point": [-1.2513, 51.0751], "name": "Hampshire"}
    assert records[HAMPSHIRE]["admin_centre"] == {"point": [-1.3134, 51.0629], "name": "Winchester"}
    assert records[KENT]["admin_centre"]["name"] == "Maidstone" and records[KENT]["named_centre"]["name"] is None
    # an area whose centroid is inside it keeps the centroid, whatever its named centre
    assert "centre_from" not in records[HAMPSHIRE] and records[HAMPSHIRE]["point"] != [-1.2513, 51.0751]
    assert not any(r.get("named_centre", {}).get("name") == "Not in the test pack" for r in records.values())


def test_an_area_whose_centroid_is_outside_it_takes_the_nearest_point_inside_and_says_why(test_pack):
    norway = _records(test_pack)["ne:NOR"]   # Natural Earth's Norway: no relation, so no named centre
    assert norway["centre_from"] == "nearest inside" and len(norway["centroid"]) == 2


def test_the_quality_report_lists_the_areas_whose_centroid_is_outside_them(test_pack):
    text = (test_pack.parent / "test quality report.txt").read_text(encoding="utf-8")
    assert "\nAreas whose centroid is outside them\n" in text
    assert "Norway (ne:NOR, Countries): it has no named or admin centre, so the nearest point inside is used, " in text
    assert " from its centroid." in text
    rows = (test_pack.parent / "test quality areas whose centroid is outside them.csv").read_text(encoding="utf-8-sig")
    assert rows.splitlines()[0] == "identifier,name,layer,centre,metres from the centroid" and "ne:NOR" in rows


def _row(identifier, name, layer, rule, metres=None):
    return {"identifier": identifier, "name": name, "layer": layer, "rule": rule, "metres": metres}


def test_the_section_says_plainly_what_each_centre_is():
    """P6-T13g: the PO found "For 0, the named or admin centre inside is the centre; ..." hard to follow."""
    rows = [_row("osm:r1", "Bay", "Seas", "named centre", 4_200.0),
            _row("osm:r2", "Park", "Parks", "nearest inside, outside too", 31.0),
            _row("osm:r3", "Pond", "Lakes", "nearest inside", 12.0)]
    short, lines = report.centres_section(rows, "the csv")
    assert short == ("Areas whose centroid is outside them: 3. 1 takes its named or admin centre, 2 the nearest point "
                     "inside.")
    assert lines[:4] == [
        "3 areas have a centroid that falls outside them.",
        "For 1 of them, the named or admin centre is inside, and is the centre. For the other 2, the centre is the "
        "nearest point inside, a little in from the edge.",
        "By layer: Lakes 1, Parks 1, Seas 1.",
        "How far each centre is from its centroid: 2 within 50 metres, 1 more than 1 kilometre."]
    assert "Bay (osm:r1, Seas): its named centre is used, 4.2 kilometres from its centroid." in lines
    assert ("Park (osm:r2, Parks): its named or admin centre is outside it too, so the nearest point inside is used, "
            "31 metres from its centroid.") in lines


def test_with_no_named_or_admin_centre_inside_it_says_none_has_one():
    rows = [_row(f"osm:w{n}", "Pond", "Lakes", "nearest inside", 10.0 * n) for n in range(1, 8)]
    short, lines = report.centres_section(rows, "the csv")
    assert short == "Areas whose centroid is outside them: 7. None takes a named or admin centre; all 7 the nearest " \
                    "point inside."
    assert lines[1] == ("None of them has a named or admin centre inside it, so for all of them the centre is the "
                        "nearest point inside, a little in from the edge.")
    assert lines[2] == "By layer: Lakes 7."
    assert lines[3] == "How far each centre is from its centroid: 4 within 50 metres, 3 from 50 to 200 metres."


def test_all_with_a_named_or_admin_centre_and_one_area_alone():
    lines = report.centres_section([_row("osm:r1", "Bay", "Seas", "admin centre", 300.0)], "the csv")[1]
    assert lines[:2] == ["1 area has a centroid that falls outside it.",
                         "It has a named or admin centre inside it, which is its centre."]
    assert report.centres_section([], "the csv")[1] == ["No area's centroid is outside it."]


def test_a_pack_written_before_the_nearest_point_inside_says_its_centroid_is_kept():
    rows = [_row("osm:r2", "Park", "Parks", "neither"), _row("osm:r3", "Bay", "Seas", "named centre", 900.0)]
    lines = report.centres_section(rows, "the csv")[1]
    assert lines[1] == ("For 1 of them, the named or admin centre is inside, and is the centre. For the other 1, "
                        "written before the nearest point inside, the centroid is the centre, so Enter goes just "
                        "outside them.")
    assert "Park (osm:r2, Parks): it has no named or admin centre, so its centroid is used, outside it." in lines


# The planet file's reading, on a stand-in for GeoDesk -----------------------------------------------------------

class _Member(SimpleNamespace):
    pass


def _node(role, lon, lat, **tags):
    return _Member(role=role, lon=lon, lat=lat, tags=tags, is_node=True)


class _Selection(list):
    def __call__(self, _box):
        return self


def test_the_reading_job_keeps_the_first_node_of_each_role_for_the_wanted_relations(tmp_path):
    relations = [
        SimpleNamespace(id=1, is_node=False, is_way=False, members=[
            _Member(role="outer", is_node=False), _node("label", -85.75, 38.25, name="Louisville"),
            _node("label", 0.0, 0.0, name="Second"), _node("admin_centre", -85.76, 38.26, **{"name:en": "City Hall"})]),
        SimpleNamespace(id=2, is_node=False, is_way=False, members=[_node("label", 1.0, 2.0)]),   # not wanted
        SimpleNamespace(id=3, is_node=False, is_way=True, members=[]),   # a way, not a relation
    ]
    source = SimpleNamespace(planet=True, _geodesk=SimpleNamespace(Box=lambda **k: k),
                             world=lambda _query: _Selection(relations))
    request = {"wanted": ["osm:r1", "osm:r3"], "queries": ["a[boundary]"], "reading_boxes": [[-90, 30, -80, 40]]}
    named_centres.read_job(source, request, tmp_path)
    found = named_centres.load_found(tmp_path)
    assert found == {"osm:r1": {"named_centre": {"point": [-85.75, 38.25], "name": "Louisville"},
                                "admin_centre": {"point": [-85.76, 38.26], "name": "City Hall"}}}


def test_a_sample_file_gives_only_the_packs_areas(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"osm:r1": {"named_centre": {"point": [0, 0]}}, "osm:r9": {}}), encoding="utf-8")
    assert named_centres.read_sample(path, {"osm:r1"}) == {"osm:r1": {"named_centre": {"point": [0, 0]}}}
