"""P6-T106: a continent's search result says no countries after its name (SRB-1).

The packs of format 6 store up to three countries partly in a continent after its name, as for a river:
"Europe, Russia, Spain, Kazakhstan". Search leaves them out, whatever the pack holds.
"""
import pytest

from mapcore import search
from mapcore.packs.pack import Pack
from mapcore.session import MapSession

EUROPE = "continent:europe"


@pytest.fixture
def s(continents_pack, monkeypatch):
    """The test pack, with the countries the world pack of format 6 stores after Europe."""
    read = Pack.search_group

    def with_countries(self, g):
        rows = [list(row) for row in read(self, g)]
        for row in rows:
            if row[search.ID] == EUROPE:
                row[search.DESCRIPTION] = "Europe, Russia, Spain, Kazakhstan"
        return rows

    monkeypatch.setattr(Pack, "search_group", with_countries)
    s = MapSession(packs=[continents_pack], saved_state={"lat": 46.95, "lon": 7.45, "zoom_m": 1000000, "step_m": 10000})
    s.start()
    yield s
    s.store.close()


def test_a_continent_is_said_by_its_name_and_kind_alone(s):
    first = s.search("Europe")[0]
    assert (first["id"], first["description"], first["label"]) == (EUROPE, "Europe", "Europe, continent")


def test_going_to_a_continent_says_no_countries(s):
    s.search("Europe")
    said = " ".join(a["text"] for a in s.search_go(EUROPE).announcements)
    assert said.startswith("Europe") and "Russia" not in said and "Kazakhstan" not in said


def test_a_continent_is_not_found_by_a_country_partly_in_it(s):
    assert EUROPE not in [r["id"] for r in s.search("Europe Kazakhstan")]


def test_a_country_still_says_its_continent(s):
    assert s.search("Switzerland")[0]["label"] == "Switzerland, Europe, country"
