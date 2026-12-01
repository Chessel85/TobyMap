"""Search for the capitals and largest towns of every country of Europe, and say which are found (P4-T17l).

    .venv\\Scripts\\python.exe tools\\check_search_places.py <pack> [<pack>...] [--top 5] [--places <yaml file>]

Each place in tools/data/europe_places.yaml is searched for by its name, and by its name and country ("Edinburgh,
Scotland"), as the application searches, with every pack given open together. A place is found when a town of its
name in its country, or an area that is the town, such as Vienna the region, is among the first results
(--top, 5). For each one missing, the line says what came first
instead. Plain lines, for a screen reader; the last line gives the counts.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PLACES = ROOT / "tools" / "data" / "europe_places.yaml"
# A town, or an area that is the town, such as Vienna the region, Luxembourg the country or Budapest the county.
PLACE_LAYERS = ("towns", "villages", "districts", "counties", "regions", "countries")


def found_rank(results, name: str, country: str) -> int | None:
    """The place among results, counting from 1, of the town named name in country, or of an area of that name in
    it (not "City of Edinburgh", found as Edinburgh), or None."""
    from mapcore import search

    key = search.normalise(name)
    for i, f in enumerate(results, 1):
        if (f.layer in PLACE_LAYERS and search.normalise(f.name) == key
                and search.normalise(country) in search.normalise(f.description)):
            return i
    return None


def main(argv=None) -> int:
    import yaml

    from mapcore.store.store import Store

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", help="the packs to search, open together")
    ap.add_argument("--top", type=int, default=5, help="how many first results count as found (5)")
    ap.add_argument("--places", default=str(PLACES), help="the list of places (tools/data/europe_places.yaml)")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    countries = yaml.safe_load(Path(args.places).read_text(encoding="utf-8"))
    store = Store([Path(p) for p in args.packs])
    checked = missing = 0
    try:
        for entry in countries:
            country = entry["country"]
            for name in entry["places"]:
                for text in (name, f"{name}, {country}"):
                    checked += 1
                    results = store.search(text, limit=args.top)
                    rank = found_rank(results, name, country)
                    if rank is not None:
                        print(f"Found: {text}, result {rank}.")
                        continue
                    missing += 1
                    first = (f"first was {results[0].description}, layer {results[0].layer}"
                             if results else "nothing was found")
                    print(f"Missing: {text}; {first}.")
    finally:
        store.close()
    print(f"{checked - missing} of {checked} searches found their town; {missing} missing.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
