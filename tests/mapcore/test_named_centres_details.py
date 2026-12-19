"""P6-T13c: Details says an area's named centre and admin centre, where the pack holds them (DP313; INF-1).

Each with the name OpenStreetMap gives it, or its coordinates where it has none, then its distance and direction from
where you are. After the area's size, width and height. On the test pack, from tests/samples/named-centres.json.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

HAMPSHIRE, KENT, ENGLAND = "osm:r172799", "osm:r172385", "osm:r58447"


@pytest.fixture
def s(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100})
    s.start()
    yield s
    s.store.close()


def _details(s, identifier):
    s.run("panel.select", item=identifier)
    return s.details().splitlines()


def test_both_with_their_names_distances_and_directions_after_the_size(s):
    lines = _details(s, HAMPSHIRE)
    i = next(k for k, t in enumerate(lines) if t.endswith("north to south."))
    assert lines[i + 1:i + 3] == ["Named centre: Hampshire, 4.4 kilometres east.",
                                  "Admin centre: Winchester, 400 metres north-west."]


def test_one_with_no_name_is_said_by_its_coordinates(s):
    lines = _details(s, KENT)
    assert "Admin centre: Maidstone, " in "\n".join(lines)
    named = next(t for t in lines if t.startswith("Named centre: "))
    assert named.startswith("Named centre: 51.2") and "north" in named


def test_an_area_with_neither_says_nothing_of_them(s):
    assert not any(t.startswith(("Named centre", "Admin centre")) for t in _details(s, ENGLAND))


def test_at_the_admin_centre_it_says_here(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.0629, "lon": -1.3134, "zoom_m": 1000, "step_m": 100})
    s.start()
    try:
        assert "Admin centre: Winchester, here." in _details(s, HAMPSHIRE)
    finally:
        s.store.close()
