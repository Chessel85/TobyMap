"""Make the outline of a trial pack along one river, as a .poly file (P5-T4c).

The outline is the grid cells (0.05 degrees a side at first) that lie within a
short reach (0.03 degrees at first) of the river's line, joined into one area.
It only chooses the pack tiles a trial pack covers; no shape of it goes into a
pack. The river is read from a build's kept stage folder, by its feature
identifier, such as osm:r2263653 for the River Thames.

Run: .venv\\Scripts\\python.exe tools\\make_river_outline.py <stage folder> osm:r2263653 tests\\samples\\outlines\\thames.poly
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def cells_along(line, cell: float, reach: float):
    """The grid cells of `cell` degrees within `reach` degrees of the line, joined into one area."""
    import shapely

    near = shapely.buffer(line, reach, quad_segs=4)
    w, s, e, n = near.bounds
    boxes = []
    for i in range(math.floor(w / cell), math.ceil(e / cell)):
        for j in range(math.floor(s / cell), math.ceil(n / cell)):
            box = shapely.box(round(i * cell, 6), round(j * cell, 6), round((i + 1) * cell, 6),
                              round((j + 1) * cell, 6))
            if shapely.intersects(box, near):
                boxes.append(box)
    return shapely.union_all(boxes)


def poly_text(name: str, area) -> str:
    """The area as a .poly file: each outer ring a section, each hole a section starting with "!"."""
    polygons = list(area.geoms) if area.geom_type == "MultiPolygon" else [area]
    lines, k = [name], 0
    for p in polygons:
        for ring, hole in [(p.exterior, False)] + [(r, True) for r in p.interiors]:
            k += 1
            lines.append(f"{'!' if hole else ''}{k}")
            lines.extend(f"   {x:.5f}   {y:.5f}" for x, y in ring.coords)
            lines.append("END")
    lines.append("END")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    from mapdata.pipeline import features

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", help="a kept stage folder holding the rivers layer")
    ap.add_argument("river", help="the river's feature identifier")
    ap.add_argument("out", help="the .poly file to write")
    ap.add_argument("--cell", type=float, default=0.05)
    ap.add_argument("--reach", type=float, default=0.03)
    args = ap.parse_args(argv)
    rec, geo = features.load_layers(Path(args.folder), {"rivers"})
    found = [g for r, g in zip(rec, geo) if r["id"] == args.river]
    if not found:
        print(f"No river {args.river} in {args.folder}.")
        return 2
    area = cells_along(found[0], args.cell, args.reach)
    Path(args.out).write_text(poly_text(Path(args.out).stem, area), encoding="utf-8", newline="\n")
    print(f"Wrote {args.out}: {area.area:.3f} square degrees, bounds {[round(v, 2) for v in area.bounds]}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
