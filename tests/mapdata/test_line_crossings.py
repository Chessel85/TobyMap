"""The line-crossings stage: where lines cross or join each other, with the kind OpenStreetMap gives each (P4-T17be,
DP232; DAT, INF-6). Made-up lines near Winchester test the rules; the stage itself was rehearsed on the Hampshire and
Isle of Wight pack's data on disk.
"""
import shapely

from mapdata.stages import line_crossings as lc
from mapdata.stages import osm_source

D = 1 / 111_320   # a metre northwards, in degrees
E = D / 0.63      # a metre eastwards at latitude 51, in degrees
X0, Y0 = -1.31, 51.06


def _line(*metres_xy):
    """A line through points given in metres east and north of (X0, Y0)."""
    return shapely.LineString([(X0 + x * E, Y0 + y * D) for x, y in metres_xy])


def _point(x, y):
    return shapely.Point(X0 + x * E, Y0 + y * D)


def _rec(fid, layer, **more):
    return {"id": fid, "layer": layer, "name": fid, **more}


def _find(lines, ways=None, tags=()):
    recs = [r for r, _g in lines]
    geoms = [g for _r, g in lines]
    return lc.find_crossings(recs, geoms, ways or {}, [t for t, _g in tags], [g for _t, g in tags])


def test_the_query_is_one_the_samples_understand():
    assert osm_source.parse_query(lc.QUERY)


def test_each_tag_gives_its_kind():
    assert lc.tag_of("way", {"highway": "residential", "bridge": "yes"}) == ("bridge", "highway")
    assert lc.tag_of("way", {"waterway": "canal", "bridge": "aqueduct"}) == ("bridge", "waterway")
    assert lc.tag_of("way", {"waterway": "stream", "tunnel": "culvert"}) == ("culvert", "waterway")
    assert lc.tag_of("way", {"railway": "rail", "tunnel": "yes"}) == ("tunnel", "railway")
    assert lc.tag_of("way", {"highway": "track", "ford": "yes"}) == ("ford", "highway")
    assert lc.tag_of("node", {"railway": "level_crossing"}) == ("level crossing", "")
    assert lc.tag_of("node", {"railway": "crossing"}) == ("level crossing", "")
    assert lc.tag_of("node", {"ford": "yes"}) == ("ford", "")
    assert lc.tag_of("way", {"building": "yes", "bridge": "yes"}) is None   # not a road, railway or waterway
    assert lc.tag_of("way", {"highway": "residential", "bridge": "no"}) is None


def test_a_street_over_a_river_on_a_bridge_section_of_its_own():
    street = (_rec("osm:w1", "streets"), _line((-100, 0), (100, 0)))
    river = (_rec("osm:w2", "rivers"), _line((0, 100), (0, -100)))
    bridge = ({"id": "osm:w10", "tag": "bridge", "net": "highway"}, _line((-15, 0), (15, 0)))
    found = _find([street, river], ways={"osm:w1": [1, 10]}, tags=[bridge])
    assert len(found) == 1
    c = found[0]
    assert (c["a"], c["b"], c["kind"], c["relation"], c["by"]) == ("osm:w1", "osm:w2", "bridge", "crosses", "osm:w1")
    assert abs(c["at"][0] - X0) < 2 * E and abs(c["at"][1] - Y0) < 2 * D


def test_a_bridge_of_another_feature_does_not_count():
    """A footbridge beside the street, a way of its own not in the street's ways, gives the street no bridge."""
    street = (_rec("osm:w1", "streets"), _line((-100, 0), (100, 0)))
    river = (_rec("osm:w2", "rivers"), _line((0, 100), (0, -100)))
    bridge = ({"id": "osm:w99", "tag": "bridge", "net": "highway"}, _line((-15, 2), (15, 2)))
    found = _find([street, river], ways={"osm:w1": [1]}, tags=[bridge])
    assert [(c["kind"], c["relation"]) for c in found] == [("", "crosses")]


def test_a_feature_with_no_way_list_takes_a_section_that_lies_along_it():
    """The world's roads keep no way list: a bridge section counts for one when both its ends lie on its line."""
    road = (_rec("osm:w1", "roads"), _line((-100, 0), (100, 0)))
    river = (_rec("osm:w2", "rivers"), _line((0, 100), (0, -100)))
    bridge = ({"id": "osm:w10", "tag": "bridge", "net": "highway"}, _line((-20, 1), (20, 1)))
    found = _find([road, river], tags=[bridge])
    assert [(c["kind"], c["by"]) for c in found] == [("bridge", "osm:w1")]


def test_a_stream_in_a_culvert_under_a_road():
    road = (_rec("osm:w1", "main-roads"), _line((-100, 0), (100, 0)))
    stream = (_rec("osm:w2", "streams"), _line((0, 100), (0, -100)))
    culvert = ({"id": "osm:w20", "tag": "culvert", "net": "waterway"}, _line((0, 10), (0, -10)))
    found = _find([road, stream], ways={"osm:w2": [2, 20]}, tags=[culvert])
    assert [(c["kind"], c["relation"], c["by"]) for c in found] == [("culvert", "crosses", "osm:w2")]


def test_a_level_crossing_and_a_ford_by_their_nodes():
    road = (_rec("osm:w1", "streets"), _line((-100, 0), (100, 0)))
    rail = (_rec("osm:w2", "railways"), _line((0, 100), (0, -100)))
    track = (_rec("osm:w3", "paths"), _line((-100, 500), (100, 500)))
    stream = (_rec("osm:w4", "streams"), _line((0, 600), (0, 400)))
    nodes = [({"id": "osm:n1", "tag": "level crossing", "net": ""}, _point(0, 0)),
             ({"id": "osm:n2", "tag": "ford", "net": ""}, _point(0, 500))]
    found = {(c["a"], c["b"]): c for c in _find([road, rail, track, stream], tags=nodes)}
    assert found[("osm:w1", "osm:w2")]["kind"] == "level crossing"
    assert found[("osm:w3", "osm:w4")]["kind"] == "ford"
    assert {c["relation"] for c in found.values()} == {"crosses"}


def test_streets_crossing_or_ending_on_each_other_join_at_a_junction():
    """A crossroads is one joining; a side street whose end stops 2 metres short of the road, as simplifying to 2
    metres may leave it, joins it too, once."""
    main = (_rec("osm:w1", "main-roads"), _line((-200, 0), (200, 0)))
    cross = (_rec("osm:w2", "streets"), _line((-50, 100), (-50, -100)))
    side = (_rec("osm:w3", "streets"), _line((80, 100), (80, 2)))
    found = {(c["a"], c["b"]): c for c in _find([main, cross, side])}
    assert set(found) == {("osm:w1", "osm:w2"), ("osm:w1", "osm:w3")}
    assert {(c["kind"], c["relation"]) for c in found.values()} == {("junction", "joins")}


def test_a_junction_at_the_end_of_a_bridge_is_a_junction():
    main = (_rec("osm:w1", "streets"), _line((-200, 0), (200, 0)))
    side = (_rec("osm:w2", "streets"), _line((30, 100), (30, 0)))
    bridge = ({"id": "osm:w10", "tag": "bridge", "net": "highway"}, _line((-30, 0), (30, 0)))
    found = _find([main, side], ways={"osm:w1": [1, 10]}, tags=[bridge])
    assert [(c["kind"], c["relation"]) for c in found] == [("junction", "joins")]


def test_a_stream_flows_into_a_river_where_it_ends():
    river = (_rec("osm:w1", "rivers"), _line((0, 300), (0, -300)))
    stream = (_rec("osm:w2", "streams"), _line((-200, 50), (0, 0)))
    found = _find([river, stream])
    assert [(c["kind"], c["relation"], c["by"]) for c in found] == [("flows into", "joins", "osm:w2")]


def test_a_path_ending_at_a_stream_joins_it_with_no_kind():
    stream = (_rec("osm:w1", "streams"), _line((0, 300), (0, -300)))
    path = (_rec("osm:w2", "paths"), _line((-200, 0), (-1, 0)))
    found = _find([stream, path])
    assert [(c["kind"], c["relation"]) for c in found] == [("", "joins")]


def test_parts_of_one_street_do_not_join_each_other():
    road = (_rec("osm:w1", "streets", part_of="osm:w1"), _line((-100, 0), (0, 0)))
    track = (_rec("osm:w2", "paths", part_of="osm:w1"), _line((0, 0), (100, 0)))
    assert _find([road, track]) == []


def test_a_path_along_a_road_is_one_point_along():
    road = (_rec("osm:w1", "streets"), _line((-200, 0), (200, 0)))
    path = (_rec("osm:w2", "paths"), _line((-300, 50), (-50, 0), (50, 0), (300, 50)))
    found = _find([road, path])
    assert [c["relation"] for c in found] == ["along"]


def test_points_of_one_pair_closer_than_five_metres_are_one():
    a = (_rec("osm:w1", "streets"), _line((-100, 0), (100, 0)))
    b = (_rec("osm:w2", "streets"), _line((-2, 100), (-2, -1), (2, -1), (2, 100)))
    assert len(_find([a, b])) == 1


def test_the_report_counts_and_the_bytes_in_the_pack():
    street = (_rec("osm:w1", "streets"), _line((-100, 0), (100, 0)))
    river = (_rec("osm:w2", "rivers"), _line((0, 100), (0, -100)))
    side = (_rec("osm:w3", "streets"), _line((50, 100), (50, 0)))
    found = _find([street, river, side])
    c = lc.counts(found, {"osm:w1": "streets", "osm:w2": "rivers", "osm:w3": "streets"}, {"bridge": 0})
    assert c["points"] == 2
    assert c["by_pair"]["rivers and streets"]["share_given"] == 0.0
    assert c["by_pair"]["streets and streets"]["by_kind"] == {"junction": 1}
    assert c["pack_bytes"]["plain"] == 2 * lc.POINT_BYTES


def test_a_dual_carriageways_two_sides_crossing_a_river_are_one_crossing():
    """The M3's two sides cross the Itchen 20 metres apart, each on its own bridge section: one crossing."""
    road = (_rec("osm:w1", "roads"), shapely.MultiLineString([_line((-200, -10), (200, -10)), _line((200, 10), (-200, 10))]))
    river = (_rec("osm:w2", "rivers"), _line((0, 300), (0, -300)))
    bridges = [({"id": "osm:w10", "tag": "bridge", "net": "highway"}, _line((-20, -10), (20, -10))),
               ({"id": "osm:w11", "tag": "bridge", "net": "highway"}, _line((20, 10), (-20, 10)))]
    found = _find([road, river], tags=bridges)
    assert [(c["kind"], c["by"]) for c in found] == [("bridge", "osm:w1")]


def test_a_stretch_along_broken_into_pieces_is_one():
    river = (_rec("osm:w1", "rivers"), _line((0, 0), (1000, 0)))
    stream = (_rec("osm:w2", "streams"), _line((-100, 30), (0, 0), (200, 0), (210, 1), (220, 0), (600, 0), (610, 1),
                                                (620, 0), (1000, 0)))
    found = _find([river, stream])
    assert [c["relation"] for c in found if c["relation"] == "along"] == ["along"]


def test_a_street_meeting_another_twice_joins_it_twice():
    main = (_rec("osm:w1", "streets"), _line((-200, 0), (200, 0)))
    loop = (_rec("osm:w2", "streets"), _line((-20, 0), (-20, 30), (20, 30), (20, 0)))
    assert len(_find([main, loop])) == 2


def test_a_river_crossing_at_the_very_end_of_a_short_bridge_is_a_bridge():
    """Winchester's City Bridge: the B3330's bridge section is 12 metres long, and the Itchen's line crosses it a
    metre from its end."""
    road = (_rec("osm:w1", "main-roads"), _line((-100, 0), (100, 0)))
    river = (_rec("osm:w2", "rivers"), _line((1, 100), (1, -100)))
    bridge = ({"id": "osm:w10", "tag": "bridge", "net": "highway"}, _line((0, 0), (12, 0)))
    found = _find([road, river], ways={"osm:w1": [1, 10]}, tags=[bridge])
    assert [(c["kind"], c["by"]) for c in found] == [("bridge", "osm:w1")]


def test_a_stream_leaving_a_culvert_where_it_ends_still_flows_into_the_river():
    river = (_rec("osm:w1", "rivers"), _line((0, 300), (0, -300)))
    stream = (_rec("osm:w2", "streams"), _line((-200, 0), (0, 0)))
    culvert = ({"id": "osm:w20", "tag": "culvert", "net": "waterway"}, _line((-30, 0), (0, 0)))
    found = _find([river, stream], ways={"osm:w2": [2, 20]}, tags=[culvert])
    assert [(c["kind"], c["by"]) for c in found] == [("flows into", "osm:w2")]


# Searching lines piece by piece (P4-T17at) -----------------------------------------------------------------

def test_a_long_line_is_cut_into_pieces_that_share_their_ends():
    flat = lc.metres([_line(*[(i * 10, (i % 3) * 5) for i in range(100)]), _line((0, 0), (5, 5))])
    pieces, owner = lc._pieces(flat)
    assert owner.tolist() == [0, 0, 0, 0, 1]   # 99 steps in pieces of 31, and the short line whole
    assert all(shapely.get_num_coordinates(p) <= lc.PIECE_POINTS for p in pieces)
    assert shapely.equals_exact(shapely.line_merge(shapely.union_all(pieces[:4])), flat[0], 1e-6) or \
        abs(sum(shapely.length(pieces[:4])) - shapely.length(flat[0])) < 1e-6


def test_pieces_find_what_the_whole_lines_find(monkeypatch):
    # A long winding road, crossed by side roads, with streets ending near it, running along a path for a stretch.
    road = (_rec("osm:w1", "main-roads"), _line(*[(i * 20, 10 * (i % 2)) for i in range(200)]))
    lines = [road]
    for k in range(1, 40):
        x = k * 97.0
        lines.append((_rec(f"osm:w{100 + k}", "streets"), _line((x, -50), (x, 60))))       # crosses it
        lines.append((_rec(f"osm:w{200 + k}", "paths"), _line((x + 30, -80), (x + 30, -2))))  # ends short of it
    lines.append((_rec("osm:w300", "paths"), _line((400, 0), (420, 10), (440, 0), (460, 10))))   # along it
    found = _find(lines)
    monkeypatch.setattr(lc, "PIECE_POINTS", 10 ** 6)   # each line one piece: the whole line, as before
    assert _find(lines) == found
    assert len(found) > 40
