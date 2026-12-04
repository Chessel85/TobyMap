"""Estimate the Buildings layer's size, as places and with outlines (P4-T17aw, R7).

    .venv\\Scripts\\python.exe tools\\estimate_buildings.py <a GeoDesk library of the United Kingdom, such as uk.gol>
        [--pack <a built England pack, for the bytes a place and an outline point take>]

Reads every named building in the library, classifies it as the osm-pois stage does (the first category of
mapdata/config/poi_categories.yaml that matches wins, so a named church or pub stays in its own layer), and counts
those that go into the Buildings layer, with the points of their outlines: in the rehearsal's coverage (Geofabrik's
Hampshire and Isle of Wight outlines) and in England's (Geofabrik's England outline). No outline is kept by the build;
this only says how much larger the pack would be if one were.

With --pack, the bytes a place takes and the bytes an outline point takes are measured from that pack, from its
points of interest layers and its land use and parks layers, and the two sizes are given in megabytes. Plain lines for
a screen reader. Reading the library takes some minutes; run it with nothing else heavy running.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from mapdata.stages import osm_pois  # noqa: E402

PLACE_LAYERS = ("stops", "shops-food", "services", "street-furniture", "villages")
OUTLINE_LAYERS = ("land-use", "parks", "school-grounds")


def outline(names: list[str]):
    """Geofabrik's outlines of these names, joined into one shape."""
    import shapely

    from mapdata.paths import resolve_data_folder
    from mapdata.stages.coverage import read_poly

    folder = resolve_data_folder().downloads
    shapes = [read_poly((folder / "geofabrik-outlines" / f"{n}.poly").read_text(encoding="utf-8"))[1]
              for n in names]
    import shapely.prepared

    return shapely.prepared.prep(shapely.union_all(shapes))


def count(gol: Path) -> dict:
    import shapely

    from mapdata.stages.osm_source import Planet

    categories = osm_pois.load_record()["categories"]
    kinds = osm_pois.kind_words()
    areas = {"rehearsal": outline(["hampshire", "isle-of-wight"]), "England": outline(["england"])}
    out = {k: {"buildings": 0, "points": 0, "kinds": Counter()} for k in areas}
    source = Planet(gol)
    started = time.perf_counter()
    seen = 0
    for o in source.query("na[building][name]"):
        c = osm_pois.classify(o.tags, o.kind, categories)
        if c is None or c["layer"] != "buildings":
            continue
        seen += 1
        p = o.shape if o.shape.geom_type == "Point" else shapely.point_on_surface(o.shape)
        points = 0 if o.kind == "node" else int(shapely.get_num_coordinates(o.shape))
        for name, area in areas.items():
            if area.contains(p):
                out[name]["buildings"] += 1
                out[name]["points"] += points
                out[name]["kinds"][osm_pois.type_of(c, o.tags, kinds)] += 1
        if seen % 50_000 == 0:
            print(f"Read {seen:,} named buildings in {time.perf_counter() - started:.0f} seconds.", flush=True)
    print(f"Read {seen:,} named buildings in the library in {time.perf_counter() - started:.0f} seconds.")
    return out


def bytes_each(pack: Path) -> tuple[float, float]:
    """The bytes a place takes, and the bytes an outline point takes, in this pack."""
    from mapdata.pipeline.pack_size import measure

    m = measure(pack)

    def total(layers):
        return sum(sum(v["bytes"] for v in m["parts"].get(x, {}).values()) for x in layers)

    places = sum(m["features"].get(x, 0) for x in PLACE_LAYERS)
    points = sum(sum(v["points"] for v in m["parts"].get(x, {}).values()) for x in OUTLINE_LAYERS)
    features = sum(m["features"].get(x, 0) for x in OUTLINE_LAYERS)
    # An area's own record is about the size of a place's; the rest of its bytes are its outline.
    per_place = total(PLACE_LAYERS) / places
    per_point = (total(OUTLINE_LAYERS) - features * per_place) / points
    return per_place, per_point


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("gol", type=Path)
    ap.add_argument("--pack", type=Path)
    args = ap.parse_args(argv)
    out = count(args.gol)
    each = bytes_each(args.pack) if args.pack else None
    if each:
        print(f"In {args.pack.name}, a place takes about {each[0]:,.0f} bytes and an outline point about "
              f"{each[1]:,.1f} bytes.")
    for name, d in out.items():
        print("")
        print(f"{name}: {d['buildings']:,} named buildings in the Buildings layer, with {d['points']:,} outline "
              "points between them.")
        if each:
            as_places = d["buildings"] * each[0] / 1e6
            outlines = d["points"] * each[1] / 1e6
            print(f"As places: about {as_places:,.1f} MB. With outlines: about {as_places + outlines:,.1f} MB, "
                  f"{outlines:,.1f} MB more.")
        print("Most common kinds: " + ", ".join(f"{k} {n:,}" for k, n in d["kinds"].most_common(12)) + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
