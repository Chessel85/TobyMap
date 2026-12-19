"""P6-T13a and P6-T13d: the named-centres stage and the quality report's areas whose centre is outside them (DP313).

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


def test_an_area_whose_centroid_is_outside_it_keeps_it_and_says_why(test_pack):
    norway = _records(test_pack)["ne:NOR"]   # Natural Earth's Norway: no relation, so no named centre
    assert norway["centre_from"] == "neither"


def test_the_quality_report_lists_the_areas_whose_centre_is_outside_them(test_pack):
    text = (test_pack.parent / "test quality report.txt").read_text(encoding="utf-8")
    assert "\nAreas whose centre is outside them\n" in text
    assert "Norway (ne:NOR, Countries): it has no named or admin centre, so its centroid is used, outside it." in text
    assert "Areas whose centroid is outside them: " in text
    rows = (test_pack.parent / "test quality areas whose centre is outside them.csv").read_text(encoding="utf-8-sig")
    assert rows.splitlines()[0] == "identifier,name,layer,centre" and "ne:NOR" in rows


def test_the_section_says_which_rule_gave_each_centre():
    rows = [{"identifier": "osm:r1", "name": "Bay", "layer": "Seas", "centre": report.CENTRE_WORDS["named centre"]},
            {"identifier": "osm:r2", "name": "Park", "layer": "Parks", "centre": report.CENTRE_WORDS["outside too"]}]
    short, lines = report.centres_section(rows, "the csv")
    assert short == "Areas whose centroid is outside them: 2, of which 1 have a named or admin centre inside."
    assert lines[1] == "Park (osm:r2, Parks): its named or admin centre is outside it too, so its centroid is used, outside it."
    assert report.centres_section([], "the csv")[1] == ["No area's centroid is outside it."]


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
