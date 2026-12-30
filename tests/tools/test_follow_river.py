"""tools/follow_river.py, the acceptance script for following a river to the sea (P5-T4c, NAV-5), on the made-up
network town: the Little River flows into the Wide River, which ends with no mouth, so the journey is blocked there.
The Thames itself is followed on the Thames trial pack and the England pack, outside the tests."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mapcore.session import MapSession

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import follow_river  # noqa: E402

from tests.mapcore.test_network_mode import TOWN, _link  # noqa: E402


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def test_the_little_river_is_followed_downstream_into_the_wide_river(town):
    k = _link(town, "Little River", "waterways")
    lat, lon = k.point_at(0)
    j = follow_river.follow(town, "Little River", lat, lon, moves=20)
    assert j.ended == "blocked"
    said = " ".join(s for _la, _lo, s in j.moves)
    assert "to confluence of Wide River and Little River" in said   # after the distance moved (P5-T13f)
    assert "Wide River" in j.last


def test_a_journey_is_checked_against_what_is_expected():
    j = follow_river.Journey(counties=[("Gloucestershire", False), ("Wiltshire", True)],
                             last="Mouth of the River Thames, North Sea.", ended="mouth")
    assert follow_river.check(j, {"counties": ["Gloucestershire", "Wiltshire"],
                                  "ends_with": "Mouth of the River Thames, North Sea"}) == []
    j.last = "Moved 1.2 kilometres to mouth of the River Thames, North Sea."   # led by the distance moved (P5-T13f)
    assert follow_river.check(j, {"counties": ["Gloucestershire", "Wiltshire"],
                                  "ends_with": "Mouth of the River Thames, North Sea"}) == []
    j.counties[1] = ("Wiltshire", False)
    assert follow_river.check(j, {"counties": ["Gloucestershire", "Wiltshire"]}) == ["Not said on arriving: Wiltshire."]
