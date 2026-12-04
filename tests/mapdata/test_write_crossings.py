"""The writing stage reads the line-crossings stage's points into the pack (P4-T17au, DP240).

Only the points where two lines cross are kept, each under both lines, with its kind and which of the two is on
the bridge or in the tunnel; the joinings are left for Phase 5's driving. A point of a line not in the pack is
left out and counted.
"""
import json

from mapdata.stages import write


def test_crossings_are_kept_under_both_lines_and_joinings_left_out(tmp_path):
    found = [
        {"a": "osm:r1", "b": "osm:w2", "at": [-1.3, 51.06], "kind": "bridge", "relation": "crosses", "by": "osm:w2"},
        {"a": "osm:r1", "b": "osm:w3", "at": [-1.4, 51.07], "kind": None, "relation": "crosses", "by": None},
        {"a": "osm:w2", "b": "osm:w3", "at": [-1.5, 51.08], "kind": "junction", "relation": "joins", "by": None},
        {"a": "osm:r1", "b": "osm:w9", "at": [-1.6, 51.09], "kind": "tunnel", "relation": "crosses", "by": "osm:r1"},
    ]
    (tmp_path / write.CROSSINGS_FILE).write_text(json.dumps({"crossings": found}), encoding="utf-8")
    index_of = {"osm:r1": 0, "osm:w2": 1, "osm:w3": 2}
    got, left_out = write.load_crossings(tmp_path, index_of)
    assert left_out == 1
    assert got == {"osm:r1": [["osm:w2", -1.3, 51.06, "bridge", 2], ["osm:w3", -1.4, 51.07, None, 0]],
                   "osm:w2": [["osm:r1", -1.3, 51.06, "bridge", 1]],
                   "osm:w3": [["osm:r1", -1.4, 51.07, None, 0]]}
