"""The official-names stage (P4-T17aa, DP242): an area that shares its name with an island in it, not the same land,
keeps its name and gets its English official name in Details, such as the Bailiwick of Guernsey."""
from __future__ import annotations

import json
import types

import pytest
import shapely

from mapdata.pipeline import features
from mapdata.pipeline.build import STAGES
from mapdata.pipeline.errors import BuildStopped
from mapdata.pipeline.settings import load_pack
from mapdata.stages import official_names as on
from mapdata.stages.relationships import FILE as REL_FILE

# As the Western Europe trial has them: the Bailiwick of Guernsey holds the island of Guernsey, which is only part of
# its land; Jersey, the country, is the same land as Jersey, the island; the region of Guernsey is the same land as
# the island; the Isle of Wight is a county and an island, the same land.
RECORDS = [
    {"id": "osm:r270009", "layer": "countries", "name": "Guernsey", "local_name": "Guernsey"},
    {"id": "osm:r367988", "layer": "countries", "name": "Jersey", "local_name": "Jersey"},
    {"id": "osm:r1711291", "layer": "regions", "name": "Guernsey", "local_name": "Guernsey"},
    {"id": "osm:r154350", "layer": "counties", "name": "Isle of Wight", "local_name": "Isle of Wight"},
    {"id": "osm:r3064410", "layer": "islands", "name": "Guernsey", "local_name": "Guernsey"},
    {"id": "osm:r6956667", "layer": "islands", "name": "Jersey", "local_name": "Jersey"},
    {"id": "osm:r3955402", "layer": "islands", "name": "Isle of Wight", "local_name": "Isle of Wight"},
    {"id": "place:1", "layer": "towns", "name": "Guernsey"},
]
REL = {
    0: {"in": []}, 1: {"in": [], "same": [5]}, 2: {"in": [0], "same": [4]}, 3: {"in": [], "same": [6]},
    4: {"in": [0, 2], "same": [2]}, 5: {"in": [], "same": [1]}, 6: {"in": [3], "same": [3]}, 7: {"in": [0, 2]},
}
TAGS = {"r270009": {"name": "Guernsey", "official_name": "Bailiwick of Guernsey"},
        "r367988": {"name": "Jersey", "official_name": "Bailiwick of Jersey"}}


def copy():
    return [dict(r) for r in RECORDS]


def test_only_an_area_holding_an_island_of_its_name_that_is_not_the_same_land_is_found():
    assert on.candidates(copy(), REL, ["countries", "regions", "counties"], "islands") == [(0, 4)]


def test_guernsey_keeps_its_name_with_its_official_name_in_details_and_jersey_is_not_changed():
    records = copy()
    found = on.candidates(records, REL, ["countries", "regions", "counties"], "islands")
    lines, n = on.give_official(records, found, TAGS, "2026-10-26")
    assert n == 1 and [r["name"] for r in records] == [r["name"] for r in RECORDS]
    assert [r.get("local_name") for r in records] == [r.get("local_name") for r in RECORDS]
    assert records[0]["facts"] == {"official_name": {"value": "Bailiwick of Guernsey", "source": "OpenStreetMap",
                                                     "fetched": "2026-10-26"}}
    assert all("facts" not in r for r in records[1:])
    assert lines == ["Official name: Guernsey (osm:r270009, countries), with the island Guernsey (osm:r3064410) in "
                     "it: Bailiwick of Guernsey."]


def test_malta_keeps_its_name_and_its_english_official_name_replaces_wikidatas_maltese_one():
    # DP242: a search for Malta finds the country first, and Details says Republic of Malta.
    records = [{"id": "osm:r365307", "layer": "countries", "name": "Malta", "local_name": "Malta",
                "facts": {"official_name": {"value": "Repubblika ta' Malta", "source": "Wikidata",
                                            "fetched": "2026-11-13"}, "population": {"value": 1}}},
               {"id": "osm:r7118334", "layer": "islands", "name": "Malta", "local_name": "Malta"}]
    tags = {"r365307": {"official_name": "Repubblika ta' Malta", "official_name:en": "Republic of Malta"}}
    lines, n = on.give_official(records, [(0, 1)], tags, "2026-10-26")
    assert n == 1 and records[0]["name"] == "Malta" and records[0]["local_name"] == "Malta"
    assert records[0]["facts"]["official_name"]["value"] == "Republic of Malta"
    assert records[0]["facts"]["population"] == {"value": 1}
    assert lines[0].endswith(": Republic of Malta, where Wikidata's was Repubblika ta' Malta.")


def test_the_english_official_name_comes_first():
    rec = {"id": "osm:r365307", "name": "Malta", "local_name": "Malta"}
    tags = {"official_name": "Repubblika ta' Malta", "official_name:en": "Republic of Malta"}
    assert on.official(rec, tags) == "Republic of Malta"
    assert on.official({"name": "Guernsey", "local_name": "Guernsey"},
                       {"official_name": "Bailiwick of Guernsey"}) == "Bailiwick of Guernsey"


def test_an_official_name_in_another_language_or_without_the_name_is_not_used():
    assert on.official({"name": "Cyprus", "local_name": "Κύπρος"}, {"official_name": "Κυπριακή Δημοκρατία"}) is None
    assert on.official({"name": "Ireland", "local_name": "Ireland"}, {"official_name": "Éire"}) is None
    assert on.official({"name": "Guernsey", "local_name": "Guernsey"}, {"official_name": "Guernsey"}) is None
    assert on.official({"name": "Guernsey", "local_name": "Guernsey"}, {}) is None


def test_an_area_with_no_official_name_is_left_as_it_was_and_the_log_says_so():
    records = copy()
    lines, n = on.give_official(records, [(0, 4)], {}, "")
    assert n == 0 and records == RECORDS
    assert lines[0].endswith("OpenStreetMap gives it no official name.")


def test_an_identifier_names_its_openstreetmap_object():
    assert on.osm_key("osm:r270009") == "r270009" and on.osm_key("osm:r1973199#county") == "r1973199"
    assert on.osm_key("group:osm:r6031891") is None and on.osm_key("territory:antarctica") is None


class Lines:
    def __init__(self):
        self.lines, self.logged = [], []

    def line(self, text):
        self.lines.append(text)

    def log(self, text):
        self.logged.append(text)


def test_the_stage_gives_the_official_name_and_passes_the_shapes_and_relationships_on(tmp_path, monkeypatch):
    before, out = tmp_path / "before", tmp_path / "here"
    before.mkdir()
    out.mkdir()
    features.save(before, copy(), [shapely.box(0, 0, 1, 1)] * len(RECORDS))
    (before / REL_FILE).write_text(json.dumps({str(k): v for k, v in REL.items()}), encoding="utf-8")
    asked = []
    monkeypatch.setattr(on, "read_planet", lambda ctx, gol, boxes: asked.append(boxes) or TAGS)
    (tmp_path / "planet.gol").write_bytes(b"")
    ctx = types.SimpleNamespace(settings={"source": "planet"}, previous=before, folder=out, progress=Lines(),
                                claim=lambda p: p, source=lambda key: (None, tmp_path / "planet.gol"))
    on.run(ctx)
    records, geoms = features.load(out)
    assert asked == [{"r270009": [0.0, 0.0, 1.0, 1.0]}]
    assert [r["name"] for r in records][:2] == ["Guernsey", "Jersey"] and len(geoms) == len(RECORDS)
    assert records[0]["facts"]["official_name"]["value"] == "Bailiwick of Guernsey"
    assert records[0]["facts"]["official_name"]["fetched"] == on.source_date(tmp_path / "planet.gol")
    assert (out / REL_FILE).read_bytes() == (before / REL_FILE).read_bytes()
    assert ctx.progress.lines[-1].startswith("Official names: 1 areas share their name") and ctx.progress.logged


def test_the_stage_needs_the_relationships(tmp_path):
    features.save(tmp_path, copy(), [shapely.box(0, 0, 1, 1)] * len(RECORDS))
    ctx = types.SimpleNamespace(settings={}, previous=tmp_path, progress=Lines())
    with pytest.raises(BuildStopped, match="needs the relationships stage"):
        on.run(ctx)


def test_the_world_and_the_trial_name_them_just_before_the_corrections():
    for name in ("world", "trial-western-europe"):
        kinds = [s["stage"] for s in load_pack(name).stages]
        assert kinds.index("official-names") == kinds.index("corrections") - 1
        assert kinds.index("official-names") > kinds.index("relationships")
    assert STAGES["official-names"].module == "mapdata.stages.official_names"


def test_a_small_island_of_the_name_does_not_rename_a_large_area():
    # The world's data: an islet named Australia in Australia; the island of Guernsey, about 83% of the Bailiwick.
    km2 = {0: 7_700_000.0, 1: 0.01, 2: 78.0, 3: 65.0, 4: 0.5}
    assert on.large_enough([(0, 1), (2, 3), (2, 4)], km2, 0.5) == [(2, 3)]
