"""The search word list (P5-T13aw, SRB-1, NFR-1): a search reads only the names of the rarest words typed."""
from __future__ import annotations

import io
import time

import pytest

from mapcore import search
from mapcore.packs.pack import Pack, PackWriter
from mapcore.packs.source import MemorySource
from mapcore.store.store import Store
from mapdata.stages import search_index


# The rules ----------------------------------------------------------------------------------------------------

def test_a_name_is_filed_under_its_first_word_and_its_later_long_words():
    assert search.words_filed("isle of wight") == ["isle", "wight"]
    assert search.words_filed("m3") == ["m3"]
    assert search.words_filed("st marys road road") == ["st", "marys", "road"]
    assert search.words_filed("") == []


def entries(*words):
    return sorted([w, c, 0, 0] for w, c in words)


def test_close_words_are_those_it_starts_and_those_close_to_it_with_its_first_letter():
    got = {e[0] for e in search.close_words("spr", entries(("spring", 5), ("sprint", 2), ("spa", 1), ("road", 9)))}
    assert {"spring", "sprint"} <= got and "road" not in got   # "spa" is close to "spr" too: its names are read
    got = {e[0] for e in search.close_words("sping", entries(("spring", 5), ("sling", 1), ("pring", 1),
                                                              ("springfieldian", 1)))}
    assert "spring" in got and "pring" not in got and "springfieldian" not in got
    assert search.close_words("st", entries(("st", 3), ("stone", 1), ("sty", 1))) == entries(("st", 3), ("stone", 1),
                                                                                           ("sty", 1))


def test_the_rarest_word_is_read_and_the_rarest_of_each_name_before_a_place():
    counts = {"spring": 7000, "road": 970000, "southampton": 300, "river": 50000, "thames": 40, "of": 0}
    cost = lambda w: counts.get(w, 0)   # noqa: E731
    assert search.words_to_read(["spring", "road"], cost) == ["spring"]
    # "southampton" may be where Spring Road is, in its description, so the name's rarest word is read too.
    assert search.words_to_read(["spring", "road", "southampton"], cost) == ["southampton", "spring"]
    assert search.words_to_read(["river", "thames"], cost) == ["thames"]   # a kind word is never needed
    assert search.words_to_read(["river"], cost) == ["river"]
    assert search.words_to_read(["sping", "road"], lambda w: 0 if w == "sping" else cost(w)) == ["road"]
    assert search.words_to_read(["m3"], lambda w: 5) == ["m3"]


# The same results on the test pack ----------------------------------------------------------------------------

QUERIES = ["Paris", "Pariss", "paris france", "London", "londn", "isle of wight", "river thames", "thames",
           "new york", "new yrok", "winchester", "winch", "southampton", "itchen", "hampshire", "m3", "a33",
           "edinburgh scotland", "muenchen", "sao paulo", "st", "lake michigan", "the hague", "high street",
           "church lane", "sping road", "spring road", "river", "york", "Saint", "x"]


def test_the_test_pack_has_a_word_list(test_pack):
    with Pack(test_pack, check_app=False) as p:
        words = p.search_words
        assert words and words["lists"] >= 1 and words["groups"] >= 1
        assert any(k.startswith("searchl/") for k in p.keys()) and any(k.startswith("searchw/") for k in p.keys())


@pytest.mark.parametrize("text", QUERIES)
def test_the_word_list_gives_the_same_results_as_the_prefix_records(test_pack, text):
    """Every name that matches as well as by its words is found, in the same order. A name only close to all that
    was typed, through a word that is not the rarest, may be left out: for "paris france", France the country,
    close to it in groups of three letters, which the prefix records find under "fra"."""
    store = Store([test_pack])
    try:
        here = (51.06, -1.31)
        by_words = [(f.id, f.level) for f in store.search(text, limit=1000, here=here)]
        store.use_word_lists = False
        by_prefix = [(f.id, f.level) for f in store.search(text, limit=1000, here=here)]
    finally:
        store.close()
    left_out = [r for r in by_prefix if r not in by_words]
    assert all(level == search.CLOSE for _id, level in left_out), left_out
    assert by_words == [r for r in by_prefix if r not in left_out]


def test_paris_france_still_finds_paris_first(test_pack):
    store = Store([test_pack])
    try:
        assert store.search("paris france")[0].description == "Paris, France"
    finally:
        store.close()


# A common word is never read ----------------------------------------------------------------------------------

def made_up_pack(common: int):
    """A pack of `common` roads named "<n> Road" and one Spring Road, its search records in groups of 500."""
    records, rows = [], []
    for i in range(common + 1):
        name = "Spring Road" if i == common else f"Road {i}"
        fid = f"x:{i}"
        records.append({"id": fid, "source": "test", "layer": "streets", "type": "street", "names": {"en": name},
                        "rank": 8, "area_km2": 0.0, "bbox": [0, 0, 0, 0], "width_km": 0.1, "colour": None, "point": [0.0, 0.0],
                        "parents": []})
        rows.append([search.normalise(name), name, fid, "streets", 1, 0.0, 0.0, name, ""])
    rows.sort(key=lambda r: (r[search.KEY], r[search.ID]))
    n, by_prefix, words = search_index.filed(rows, bucket_rows=500)
    buf = io.BytesIO()
    w = PackWriter(buf)
    w.add_features(records)
    w.add_search(n, by_prefix, len(rows), words)
    w.finish({"name": "t", "version": "1", "coverage": {"kind": "world"}, "app_versions": {"from": "0.0.1"},
              "sources": [{"name": "s", "licence": "ODbL 1.0", "date": "2026-12-17"}], "drawing_levels": []},
             "credit", [{"id": "streets", "name": "Streets"}])
    return Pack(MemorySource(buf.getvalue()), check_app=False)


def test_spring_road_does_not_read_the_names_of_road():
    p = made_up_pack(20_000)
    store = Store([p])
    start = time.perf_counter()
    found = store.search("spring road")
    took = time.perf_counter() - start
    assert found[0].name == "Spring Road"
    read = [k for k in p._search if k.startswith("searchw/")]
    road = next(e for e in p.search_word_list(search.word_list_record("road", p.search_words["lists"]))
                if e[0] == "road")
    assert f"searchw/{road[2]}" not in read   # the 20,001 names with "road" were not read
    assert took < 0.5
    found = store.search("sping road")   # a misspelt word is matched with the words close to it
    assert found[0].name == "Spring Road"
    store.use_word_lists = False   # the prefix records still find it, for TobyMap 2026.1.0
    assert store.search("spring road")[0].name == "Spring Road"
