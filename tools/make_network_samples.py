"""Make the network samples for the test packs: a made-up network town (P5-T1b, design docs/plan/p5-t1-design.md 9).

Nothing here comes from OpenStreetMap. The town is drawn below in metres, every awkward case of network mode at a
known place, and written in the raw samples' form (tests/samples/osm-raw, P4-T0e), so the stages read it as they read
the planet file: a way is a LineString, a tagged point a Point, each with osm, kind and tags; and two ways that meet
share exactly the same coordinates, to 7 decimals, as GeoDesk gives them. Untagged points of ways are not features,
as GeoDesk does not give them either.

Four files:

* tests/samples/network/network-west.geojson and network-east.geojson: every object of the town that meets each sample
  box. Long Road meets both, so it is in both, as the real raw samples hold a way that crosses two boxes.
* tests/samples/outlines/network-west.poly and network-east.poly: each box shrunk by 0.001 degrees, the outline of a
  small regional pack each (design 9.3).

The boxes are whole pack tiles at tile level 14 on the land of the New Forest, between Brockenhurst and Beaulieu,
away from the other samples: network-west is x 8122 to 8123, network-east x 8124 to 8125, both y 12815 to 12816.

    .venv\\Scripts\\python.exe tools\\make_network_samples.py

It needs nothing outside the repository. Running it again makes the same files byte for byte; the tests check so
(tests/mapdata/test_network_samples.py).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NETWORK = ROOT / "tests" / "samples" / "network"
OUTLINES = ROOT / "tests" / "samples" / "outlines"

LICENCE = ("Made up for TobyMap's tests by tools/make_network_samples.py. Not from OpenStreetMap. Part of the TobyMap "
           "repository, under its licence, GPL-3.0.")
ABOUT = ("A made-up network town for the tests of network mode (P5-T1b, docs/plan/p5-t1-design.md section 9), in the "
         "raw samples' form: every object of the town meeting the box. The names are made up. A Point is a tagged "
         "point, a LineString a way; ways that meet share exactly the same coordinates.")

TILE_W = 360 / 2 ** 14
TILE_H = 180 / 2 ** 14
SHRINK = 0.001


def tile_box(x0: int, x1: int, y0: int, y1: int) -> tuple:
    """West, south, east, north of pack tiles x0 to x1 and y0 to y1 at tile level 14, to 5 decimals as the other
    sample boxes are."""
    return (round(-180 + x0 * TILE_W, 5), round(-90 + y0 * TILE_H, 5),
            round(-180 + (x1 + 1) * TILE_W, 5), round(-90 + (y1 + 1) * TILE_H, 5))


BOXES = {"network-west": tile_box(8122, 8123, 12815, 12816), "network-east": tile_box(8124, 8125, 12815, 12816)}

# The town is drawn in metres east and north of the west box's south-west corner.
LON0 = -180 + 8122 * TILE_W
LAT0 = -90 + 12815 * TILE_H
M_PER_DEG_LAT = 111_230.0
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(LAT0))


def at(x: float, y: float) -> list[float]:
    """The coordinates, to 7 decimals, of the point x metres east and y metres north of the origin. The same x and y
    always give the same coordinates, so ways that meet share their point exactly."""
    return [round(LON0 + x / M_PER_DEG_LON, 7), round(LAT0 + y / M_PER_DEG_LAT, 7)]


def circle(cx: float, cy: float, r: float, start_deg: float, steps: int) -> list[tuple[float, float]]:
    """Points round a circle, clockwise on the map, from the bearing start_deg, closed: the last point is the first."""
    pts = []
    for k in range(steps):
        b = math.radians(start_deg + 360 * k / steps)
        pts.append((round(cx + r * math.sin(b), 3), round(cy + r * math.cos(b), 3)))
    return pts + [pts[0]]


# The town ------------------------------------------------------------------------------------------------------
# Each way: (its tags, its points in metres). Each tagged point: (its tags, x, y). The numbers are made up, from
# 9100000001 for ways and 9200000001 for points, so they are not mistaken for real OpenStreetMap ones.

def town() -> tuple[list, list]:
    ways: list[tuple[dict, list]] = []
    points: list[tuple[dict, float, float]] = []

    def way(tags: dict, *pts):
        ways.append((tags, [tuple(p) for p in pts]))

    def point(tags: dict, x: float, y: float):
        points.append((tags, x, y))

    # Long Road, along the top of the town, from a dead end in the west into network-east, where it ends at a T with
    # Far Lane. A zebra crossing at x 900, a bridge over the Little River at 1290 to 1310, an unnamed footpath at
    # 1700, a level crossing with the Heath Railway at 2200. A bus stop beside it, not on it, at x 600.
    long_road = {"highway": "tertiary", "name": "Long Road"}
    way(long_road, (150, 2150), (900, 2150), (1290, 2150))
    way({**long_road, "bridge": "yes", "layer": "1"}, (1290, 2150), (1310, 2150))
    way(long_road, (1310, 2150), (1700, 2150), (2200, 2150), (3600, 2150))
    way({"highway": "unclassified", "name": "Far Lane"}, (3600, 1900), (3600, 2150), (3600, 2400))
    point({"highway": "bus_stop", "name": "Heath Corner", "local_ref": "A", "public_transport": "platform",
           "bus": "yes"}, 600, 2162)
    point({"highway": "crossing", "crossing": "zebra"}, 900, 2150)
    way({"highway": "footway"}, (1700, 2150), (1700, 1850))

    # The Little River flows south under Long Road's bridge, sharing no point with it, and joins the Wide River, which
    # flows east: a confluence.
    way({"waterway": "river", "name": "Little River"}, (1300, 2400), (1300, 1500))
    way({"waterway": "river", "name": "Wide River"}, (950, 1500), (1300, 1500), (1650, 1500))

    # The Heath Railway crosses Long Road at a level crossing, the point they share, with Heathfield station beside it.
    way({"railway": "rail", "usage": "main", "name": "Heath Railway"}, (2200, 2400), (2200, 2150), (2200, 1450))
    point({"railway": "level_crossing"}, 2200, 2150)
    point({"railway": "station", "public_transport": "station", "name": "Heathfield"}, 2230, 1800)

    # A three-road junction (NAV-5's test): Ash Road, Beech Road and Cedar Road meet at (350, 1000), each with a dead
    # end at its other end.
    way({"highway": "residential", "name": "Ash Road"}, (100, 1000), (350, 1000))
    way({"highway": "residential", "name": "Beech Road"}, (350, 1000), (550, 1200))
    way({"highway": "residential", "name": "Cedar Road"}, (350, 1000), (550, 800))

    # A road that sets off east and bends north to a T-junction with Top Road: its last 15 metres run due north.
    way({"highway": "residential", "name": "Bend Lane"},
        (850, 900), (1000, 900), (1030, 905), (1045, 920), (1050, 950), (1050, 1200))
    way({"highway": "residential", "name": "Top Road"}, (850, 1200), (1050, 1200), (1250, 1200))

    # A road that turns sharply at a junction keeping its name: Turn Street comes north to (1750, 1000) and leaves it
    # to the south-east, a turn of about 143 degrees, while Straight Road goes on ahead to the north.
    way({"highway": "tertiary", "name": "Turn Street"}, (1750, 700), (1750, 1000), (1900, 800))
    way({"highway": "residential", "name": "Straight Road"}, (1750, 1000), (1750, 1250))

    # A staggered crossroads: North Lane and South Lane join Market Street 15 metres apart.
    way({"highway": "tertiary", "name": "Market Street"}, (2350, 1000), (2600, 1000), (2615, 1000), (2850, 1000))
    way({"highway": "residential", "name": "North Lane"}, (2600, 1250), (2600, 1000))
    way({"highway": "residential", "name": "South Lane"}, (2615, 1000), (2615, 750))

    # A dual carriageway crossed by a road: the Bypass is a single road at each end, splitting at (250, 350) into two
    # one-way carriageways 16 metres apart, eastbound to the south and westbound to the north (traffic keeps left), and
    # joining again at (850, 350). Cross Road crosses both carriageways at x 500, sharing a point with each.
    bypass = {"highway": "primary", "name": "Bypass"}
    way(bypass, (100, 350), (250, 350))
    way({**bypass, "oneway": "yes"}, (250, 350), (300, 342), (500, 342), (800, 342), (850, 350))
    way({**bypass, "oneway": "yes"}, (850, 350), (800, 358), (500, 358), (300, 358), (250, 350))
    way(bypass, (850, 350), (1000, 350))
    way({"highway": "residential", "name": "Cross Road"}, (500, 150), (500, 342), (500, 358), (500, 550))

    # A roundabout with four exits: a ring of radius 20 metres round (1350, 350), drawn clockwise from its north
    # point, as traffic goes in Great Britain and as OpenStreetMap draws a roundabout, in the direction of the
    # traffic. North, East, South and West Avenue leave it at its north, east, south and west points.
    ring = circle(1350, 350, 20, 0, 12)
    way({"highway": "tertiary", "junction": "roundabout"}, *ring)
    way({"highway": "tertiary", "name": "North Avenue"}, ring[0], (1350, 600))
    way({"highway": "tertiary", "name": "East Avenue"}, ring[3], (1600, 350))
    way({"highway": "tertiary", "name": "South Avenue"}, ring[6], (1350, 100))
    way({"highway": "tertiary", "name": "West Avenue"}, ring[9], (1100, 350))

    # A one-way street and a dead end on Church Road: Narrow Street, one way from (2000, 250) round to (2000, 450);
    # Quiet Close, a cul-de-sac with a turning circle at its end.
    way({"highway": "residential", "name": "Church Road"}, (2000, 50), (2000, 150), (2000, 250), (2000, 450),
        (2000, 650))
    way({"highway": "residential", "name": "Narrow Street", "oneway": "yes"},
        (2000, 250), (2100, 250), (2100, 450), (2000, 450))
    way({"highway": "residential", "name": "Quiet Close"}, (2000, 150), (1850, 150))
    point({"highway": "turning_circle"}, 1850, 150)

    # A loop: Loop Road leaves the end of Stem Road at (2700, 300), goes round a circle of radius 100, and comes back
    # to the same point.
    way({"highway": "residential", "name": "Stem Road"}, (2700, 100), (2700, 300))
    way({"highway": "residential", "name": "Loop Road"}, *circle(2700, 400, 100, 180, 16))

    # Street furniture beside Long Road (P5-T13t, stopping beside the road), last so the points before keep their
    # numbers: a post box 8 metres south of it at x 450, a bin 10 metres north at x 750, and a bench 30 metres north at
    # x 1150, too far to be beside the road.
    point({"amenity": "post_box", "ref": "SO99 1"}, 450, 2142)
    point({"amenity": "waste_basket"}, 750, 2160)
    point({"amenity": "bench"}, 1150, 2180)

    return ways, points


# Writing --------------------------------------------------------------------------------------------------------

def features() -> list[dict]:
    """Every object of the town as a raw sample feature, in id order (points first, as "n" sorts before "w")."""
    ways, points = town()
    out = []
    for n, (tags, x, y) in enumerate(points, 1):
        out.append({"type": "Feature", "properties": {"osm": f"n{9200000000 + n}", "kind": "node", "tags": tags},
                    "geometry": {"type": "Point", "coordinates": at(x, y)}})
    for n, (tags, pts) in enumerate(ways, 1):
        out.append({"type": "Feature", "properties": {"osm": f"w{9100000000 + n}", "kind": "way", "tags": tags},
                    "geometry": {"type": "LineString", "coordinates": [at(x, y) for x, y in pts]}})
    return out


def _meets(coords: list, box: tuple) -> bool:
    lons = [c[0] for c in coords]
    lats = [c[1] for c in coords]
    return not (max(lons) < box[0] or min(lons) > box[2] or max(lats) < box[1] or min(lats) > box[3])


def sample_text(name: str) -> str:
    """One sample file's text, one feature to a line, as the other raw samples are."""
    box = BOXES[name]
    chosen = []
    for f in features():
        g = f["geometry"]
        coords = [g["coordinates"]] if g["type"] == "Point" else g["coordinates"]
        if _meets(coords, box):
            chosen.append(f)
    head = json.dumps({"type": "FeatureCollection", "about": ABOUT, "licence": LICENCE, "box": list(box)},
                      ensure_ascii=False)
    text = head[:-1] + ', "features": [\n'
    text += ",\n".join(json.dumps(f, ensure_ascii=False, separators=(",", ":")) for f in chosen) + "\n]}\n"
    return text


def outline_text(name: str) -> str:
    w, s, e, n = BOXES[name]
    w, s, e, n = w + SHRINK, s + SHRINK, e - SHRINK, n - SHRINK
    lines = [name, "1"]
    for lon, lat in ((w, s), (e, s), (e, n), (w, n), (w, s)):
        lines.append(f"   {lon:.5f}   {lat:.5f}")
    lines += ["END", "END"]
    return "\n".join(lines) + "\n"


def files() -> dict[Path, str]:
    """Every file the tool writes, with its text."""
    out = {}
    for name in BOXES:
        out[NETWORK / f"{name}.geojson"] = sample_text(name)
        out[OUTLINES / f"{name}.poly"] = outline_text(name)
    return out


def main() -> int:
    for path, text in files().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {path.relative_to(ROOT).as_posix()}, {len(text.encode('utf-8')) / 1024:.0f} KB.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
