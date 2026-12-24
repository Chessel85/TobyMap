"""The date a pack's map is said to be from is OpenStreetMap's, not that of the newest source (DAT-9)."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from mapcore.packs.map_date import map_date
from mapcore.packs.pack import Pack
from mapcore.session import MapSession

SAMPLES = Path(__file__).resolve().parents[1] / "samples" / "packs"


@pytest.mark.parametrize("number", [5, 6])
def test_the_map_date_is_openstreetmaps_not_wikidatas(number):
    with Pack(SAMPLES / f"format-{number}-network.pack", check_app=False) as p:
        assert p.data_date == "2026-12-07"
        assert map_date(p) == "2026-10-31"


def test_a_pack_with_no_openstreetmap_source_gives_its_data_date():
    pack = SimpleNamespace(manifest={"sources": [{"name": "Test source", "date": "2026-10-26"}]}, data_date="2026-11-01")
    assert map_date(pack) == "2026-11-01"


def test_about_the_data_says_the_map_date():
    session = MapSession(packs=[SAMPLES / "format-6-network.pack"])
    text = session._about_data().dialog["text"]
    assert "from map data dated up to 2026-10-31." in text
    assert "2026-12-07" not in text.splitlines()[0]
