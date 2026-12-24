"""The date of the map in a pack, for people: OpenStreetMap's, not that of the newest source.

A pack's data_date is the date of its newest source, which is often the Wikidata facts, fetched weeks after the map.
Each source is in the manifest with its own date, in formats 5 and 6 alike, so this needs nothing new in a pack. It is a
file of its own because build stages depend on pack.py, and a change there would run them again.
"""
from __future__ import annotations

OPENSTREETMAP = "OpenStreetMap"


def map_date(pack) -> str:
    """The newest date among the pack's sources named OpenStreetMap; the data date of a pack with none."""
    dates = [str(s["date"]) for s in pack.manifest.get("sources") or ()
             if str(s.get("name", "")).startswith(OPENSTREETMAP) and s.get("date")]
    return max(dates) if dates else pack.data_date
