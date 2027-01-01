"""A place that is a point in one pack and an area in another is listed once (P6-T123, SRB-1).

Louisville, Kentucky was listed twice with the World and Louisville packs open: a city's point and its area.
The rule is tried on made-up results, with the store's answer to what is at a point replaced.
"""
from types import SimpleNamespace

import pytest

from mapcore.parts.search import SearchCommands

GEOMETRY = {"towns": "point", "services": "point", "districts": "area", "counties": "area"}


class Finder(SearchCommands):
    """Only what the rule asks of the session: each layer's geometry, and the areas at a point."""

    def __init__(self, areas, holding):
        self.store = SimpleNamespace(at=lambda lat, lon, layers=None: [
            a for a in areas if a.id in holding and a.layer in layers])

    def _geometry(self, area):
        return GEOMETRY[area.layer]


def listed(*features, holding=("area",)):
    """The identifiers listed, from (id, name, layer, type, wikidata) in order; holding: the areas the point is in."""
    areas = [SimpleNamespace(id=i, layer=layer, record={"type": kind, "wikidata": q})
             for i, _n, layer, kind, q in features]
    kept = [SimpleNamespace(id=i, name=n, lat=38.25, lon=-85.76) for i, n, *_ in features]
    out, left = Finder(areas, holding)._one_place([{"id": f.id} for f in kept], kept, areas)
    assert [o["id"] for o in out] == [f.id for f in left]
    return [f.id for f in left]


TOWN = ("town", "Louisville", "towns", "city", "Q43668")
AREA = ("area", "Louisville", "districts", "city", "Q43668")
OHIO = ("ohio", "Louisville", "towns", "town", "Q1007057")


def test_the_point_and_the_area_of_one_place_are_listed_once_as_the_area_in_the_better_place():
    assert listed(TOWN, OHIO, AREA) == ["area", "ohio"]
    assert listed(AREA, OHIO, TOWN) == ["area", "ohio"]


def test_different_wikidata_numbers_are_two_places():
    york = ("area", "York", "counties", "county", "Q20986421")
    assert listed(("town", "York", "towns", "city", "Q42462"), york) == ["town", "area"]


@pytest.mark.parametrize("numbers", [(None, "Q43668"), ("Q43668", None), (None, None)])
def test_with_a_number_missing_they_must_be_of_one_type(numbers):
    assert listed((*TOWN[:4], numbers[0]), (*AREA[:4], numbers[1])) == ["area"]
    office = ("office", "Louisville", "services", "post office", numbers[0])
    assert listed((*AREA[:4], numbers[1]), office) == ["area", "office"]


def test_a_point_outside_the_area_or_of_another_name_is_its_own_place():
    assert listed(TOWN, AREA, holding=()) == ["town", "area"]
    assert listed(("town", "Old Louisville", *TOWN[2:]), AREA) == ["town", "area"]
