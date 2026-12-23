"""A self-check of the pack format, run where the core runs (P1-T2).

It writes a small pack in memory, reads it back through a byte source, and
checks what the format promises: every kind of record comes back as written,
a damaged record is found while the rest can still be read, a pack for later
application versions is refused, and the same pack written twice is the same
bytes. From P5-T1i the pack holds a small road network too, read back record
by record. It needs only the standard library, NumPy and Shapely, so the
browser tests run it in Pyodide, where NumPy is 32-bit. Diagnostics can run
it too (P1-T15).

run() returns a list of problems, empty when all is well.
"""
from __future__ import annotations

import io

import numpy as np

from mapcore.packs import coords, network, pack, tiles
from mapcore.packs.source import MemorySource


def sample_features() -> list[dict]:
    def feature(i, layer, name, parents=()):
        return {"id": f"test:{layer}:{i}", "source": "test", "layer": layer, "type": "test area",
                "names": {"en": name}, "rank": 2 if layer == "countries" else 4, "area_km2": 1000.0 + i,
                "bbox": [-1.0 - i, 50.0, 1.0 + i, 51.5], "width_km": 140.5, "colour": i % 5,
                "point": [0.25, 50.5], "parents": list(parents)}
    out = [feature(i, "countries", f"Country {i}") for i in range(300)]
    out += [feature(i, "regions", f"Région {i}", [f"test:countries:{i % 300}"]) for i in range(300)]
    return out


def sample_shape() -> list[list[np.ndarray]]:
    """A square with a hole, and an island across the 180 degree line's east side."""
    outer = np.array([[-1.0, 50.0], [1.0, 50.0], [1.0, 51.5], [-1.0, 51.5], [-1.0, 50.0]])
    hole = np.array([[-0.2, 50.4], [0.2, 50.4], [0.2, 50.6], [-0.2, 50.6]])
    island = np.array([[179.9999999, -16.0], [179.5, -16.5], [179.9, -17.1]])
    return [[outer, hole], [island]]


# A made-up build record (Phase 6, Part 2, section 3), for the packs the self-checks and tests write.
BUILD = {"written": "2026-12-23T12:00:00Z", "commit": "0" * 40, "uncommitted": False, "tobymap_version": "2026.2.0",
         "settings": "0" * 64, "matched_with": None}
MANIFEST = {
    "name": "selfcheck",
    "title": "The self-check's pack",
    "description": "A small pack made to check the pack format.",
    "whats_new": "Nothing.",
    "build": BUILD,
    "version": "1",
    "coverage": {"kind": "world"},
    "app_versions": {"from": "0.0.1"},
    "sources": [{"name": "Test source", "licence": "ODbL 1.0", "date": "2026-10-26"},
                {"name": "Second source", "licence": "CC-BY 4.0", "date": "2026-11-01"}],
    "drawing_levels": [{"id": 0, "tile_level": 1, "zooms": [1, 3]}],
}
LAYERS = [{"id": "countries", "name": "Countries", "style": "country", "zooms": [1, 10]},
          {"id": "regions", "name": "Regions", "style": "region", "zooms": [4, 14]}]
ATTRIBUTION = "© OpenStreetMap contributors. Test source, Second source."


def sample_network() -> tuple[dict, list[str], list[str | None]]:
    """A small road network, as the network stage saves one (P5-T1i): Ash Road from junction 1 to junction 2 in
    the next pack tile, and the A1 from junction 2 east to junction 3, passing two pack tiles on the way, with a bus
    stop on it. Positions in ten-millionths of a degree. Its second feature is not in the pack, so is stored as
    none."""
    i4, u1 = np.int32, np.uint8
    return ({
        "junction_x": np.array([-600_000, -50_000, 1_000_000], i4),
        "junction_y": np.array([505_000_000, 505_000_000, 505_100_000], i4),
        "junction_kind": np.array([1, 0, 1], u1), "junction_count": np.array([1, 2, 1], i4),
        "junction_links": np.array([1, -1, 2, -2], i4),
        "junction_main": np.zeros(3, i4), "junction_water": np.full(3, -1, i4),
        "link_start": np.array([1, 2], i4), "link_end": np.array([2, 3], i4),
        "link_name": np.array([0, -1], i4), "link_ref": np.array([-1, 1], i4),
        "link_kind": np.array([0, 1], u1), "link_class": np.zeros(2, u1), "link_flags": np.array([0, 1], u1),
        "link_feature": np.array([0, 1], i4), "link_length_dm": np.array([39_000, 750_000], np.uint32),
        "link_leave": np.array([900, 850], np.uint16), "link_arrive": np.array([900, 800], np.uint16),
        "link_partner": np.zeros(2, i4), "shape_count": np.array([2, 3], i4),
        "shape_x": np.array([-600_000, -50_000, -50_000, 400_000, 1_000_000], i4),
        "shape_y": np.array([505_000_000, 505_000_000, 505_000_000, 505_050_000, 505_100_000], i4),
        "way_count": np.array([1, 1], i4), "way_ids": np.array([11, 12], np.int64),
        "stop_link": np.array([2], i4), "stop_along_dm": np.array([4000], np.uint32),
        "stop_category": np.array([0], u1), "stop_words": np.array([2], i4), "stop_feature": np.array([0], i4),
        "stop_length_dm": np.zeros(1, np.uint32),
        "link_left": np.full(2, -1, i4), "link_right": np.full(2, -1, i4),
    }, ["Ash Road", "A1", "Market Square (Stop A)"], ["test:countries:1", None])


NETWORK_HEAD = {"junctions": 3, "links": 2, "stop_points": 1, "kinds": ["residential", "primary"],
                "classes": ["road"], "junction_kinds": ["junction", "dead end"], "stop_categories": ["bus stop"],
                "flags": {"one way forwards": 1}}


def add_sample_network(writer: pack.PackWriter) -> None:
    columns, names, features = sample_network()
    made = [("roads", x, y, data) for x, y, data in network.split(columns, names, features)]
    writer.add_network(made, lambda: network.network_record(
        network.TILE_LEVEL, {"roads": network.about("roads", NETWORK_HEAD, len(made))}))


def build(manifest: dict | None = None) -> bytes:
    out = io.BytesIO()
    writer = pack.PackWriter(out)
    numbers = writer.add_features(sample_features())
    shape = coords.encode(sample_shape())
    writer.add_tile(3, 3, 5, [(numbers["test:regions:7"], tiles.COMPACT, shape),
                              (numbers["test:countries:7"], tiles.COVERED, b"")])
    writer.add_tile(4, 7, 11, [(numbers["test:countries:1"], tiles.COMPACT, shape)])
    writer.add_drawing_tile(0, 1, 1, [(numbers["test:countries:7"], tiles.COMPACT, shape)])
    add_sample_network(writer)
    writer.finish(manifest or MANIFEST, ATTRIBUTION, LAYERS)
    return out.getvalue()


def run(app_version: str = "0.1.0") -> list[str]:
    problems = []

    def expect(ok, text):
        if not ok:
            problems.append(text)

    data = build()
    expect(build() == data, "the same pack written twice is not the same bytes")
    source = MemorySource(data, "selfcheck.pack")
    p = pack.Pack(source, app_version=app_version)
    expect(p.data_date == "2026-11-01", "the data date is not the latest source date")
    expect(p.attribution == ATTRIBUTION, "the attribution did not come back")
    expect("Open Database License" in p.licence, "the licence notice is missing")
    expect(p.layers == LAYERS, "the layer definitions did not come back")
    features = sample_features()
    for f in features:
        expect(p.feature_by_id(f["id"]) == f, f"feature {f['id']} did not come back")
    numbers = {p.feature(n)["id"]: n for n in range(p.feature_count)}
    expect(len(numbers) == len(features), "feature numbers are not one to one")
    entries = p.tile(3, 3, 5)
    expect([(e.feature, e.kind) for e in entries] ==
           sorted([(numbers["test:regions:7"], tiles.COMPACT), (numbers["test:countries:7"], tiles.COVERED)]),
           "pack tile 3/3/5 did not come back")
    shape = next(e.data for e in entries if e.kind == tiles.COMPACT)
    pts, rings, polys = coords.decode(shape)
    want = np.concatenate([np.vstack([r, r[:1]]) if not np.array_equal(r[0], r[-1]) else r
                           for poly in sample_shape() for r in poly])
    expect(pts.shape == want.shape and bool(np.allclose(pts, want, atol=1e-7)),
           "compact coordinates did not come back to a centimetre")
    expect(rings.dtype == np.intp and polys.dtype == np.intp, "offsets are not NumPy's index type")
    expect(list(polys) == [0, 2, 3], "the polygons' rings did not come back")
    expect(p.tile(5, 0, 0) == [], "a missing pack tile is not empty")
    expect(len(p.drawing_tile(0, 1, 1)) == 1, "the drawing tile did not come back")
    expect(p.check() == [], "an undamaged pack reported damage")
    expect(p.reads > 0, "the reads were not counted")

    expect(p.missing_parts() == [], "the pack lacks " + "; ".join(p.missing_parts()))
    problems += check_network(p)

    # One damaged byte in one pack tile: that record is reported, the rest still read.
    offset = p.directory["tile/4/7/11"][0]
    damaged = bytearray(data)
    damaged[offset + 3] ^= 0xFF
    q = pack.Pack(MemorySource(bytes(damaged), "damaged.pack"), app_version=app_version)
    expect(q.check() == ["tile/4/7/11"], "the damaged pack tile was not the one reported")
    try:
        q.tile(4, 7, 11)
        problems.append("reading the damaged pack tile did not report it")
    except pack.DamagedRecord as exc:
        expect(exc.record == "tile/4/7/11", "the wrong record was reported damaged")
    expect(len(q.tile(3, 3, 5)) == 2, "an undamaged pack tile could not be read beside a damaged one")

    # A pack for later application versions is refused.
    later = build({**MANIFEST, "app_versions": {"from": "99.0"}})
    try:
        pack.Pack(MemorySource(later, "later.pack"), app_version=app_version)
        problems.append("a pack for a later application version was opened")
    except pack.AppTooOld:
        pass
    return problems


def check_network(p: pack.Pack) -> list[str]:
    """The sample network read back (P5-T1i): each junction in its pack tile, each link in the pack tiles of both its
    ends with its shape, a link passing a pack tile listed there, the stop point with its link, and the names and
    features back as words and identifiers."""
    problems = []

    def expect(ok, text):
        if not ok:
            problems.append(text)

    expect(p.has_network and p.manifest.get("network") == {"types": ["roads"]},
           "the manifest does not say the pack has a network")
    expect(p.network_types() == ["roads"], "the network record does not list the roads")
    columns, names, _features = sample_network()
    level = p.network()["tile_level"]
    places = [network.tile_of_units(x, y, level) for x, y in zip(columns["junction_x"].tolist(),
                                                                   columns["junction_y"].tolist())]
    found = p.network_tiles("roads")
    expect(len(found) == 5 and set(places) <= set(found), "the network records are not in the expected pack tiles")
    for j, (x, y) in enumerate(places, start=1):
        t = p.network_tile("roads", x, y)
        expect(t is not None and j in t["junction_number"].tolist(), f"junction {j} is not in its pack tile")
    first = p.network_tile("roads", *places[0])
    expect(first["link_number"].tolist() == [1], "the first pack tile does not hold Ash Road alone")
    expect(first.name(int(first["link_name"][0])) == "Ash Road", "Ash Road's name did not come back")
    expect(first.feature(int(first["link_feature"][0])) == "test:countries:1", "Ash Road's feature did not come back")
    pts, offsets = first.shape_points()
    expect(offsets.dtype == np.intp and bool(np.allclose(pts, [[-0.06, 50.5], [-0.005, 50.5]], atol=1e-9)),
           "Ash Road's shape did not come back")
    second = p.network_tile("roads", *places[1])
    expect(second["link_number"].tolist() == [1, 2], "the A1 is not stored with its start")
    expect(second.links_at(int(np.flatnonzero(second["junction_number"] == 2)[0])) == [-1, 2],
           "junction 2's links did not come back in order")
    a1 = int(np.flatnonzero(second["link_number"] == 2)[0])
    expect(second.name(int(second["link_ref"][a1])) == "A1" and second.feature(int(second["link_feature"][a1]))
           is None, "the A1's number or its feature, not in the pack, did not come back")
    expect(second["stop_link"].tolist() == [2] and second.name(int(second["stop_words"][0]))
           == "Market Square (Stop A)", "the bus stop did not come back with the A1")
    expect(len(second.lines) == 2 and abs(second.lines[1].length - 0.1055) < 0.001, "the A1's shape did not come back")
    for x, y in (t for t in found if t not in places):
        passing = p.network_tile("roads", x, y)
        expect(passing["passing_link"].tolist() == [2] and passing.links == 0
               and (int(passing["passing_x"][0]), int(passing["passing_y"][0])) == places[1],
               "the A1 is not listed where it passes a pack tile with neither of its ends")
    return problems
