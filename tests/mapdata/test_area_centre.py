"""P4-T17ad and P6-T13: an area's centre is the centroid of its largest part (13.2, the PO's decision of 30 November
2026); where that is outside the part, its named centre, else its admin centre, if inside the area; else the centroid
anyway (DP313, AD-21). The build stores it as the area's point, which Within, Enter, P and search all use."""
import shapely
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box

from mapdata.stages.pack_write import (CENTROID, FROM_ADMIN, FROM_NAMED, FROM_NEITHER, OUTSIDE_TOO, area_centre,
                                       centre_and_rule, feature_record)


def _crescent():
    ring = Point(0.0, 50.0).buffer(1.0).difference(Point(0.0, 50.0).buffer(0.8))
    return ring.difference(box(-2.0, 49.0, 2.0, 50.0)).difference(box(0.5, 50.0, 2.0, 52.0))


def record(**more):
    return {"id": "test:1", "name": "Test", "layer": "counties", **more}


def test_an_area_of_one_part_has_its_centroid():
    lon, lat = area_centre(box(-1.0, 50.0, 1.0, 50.2))
    assert abs(lon) < 1e-9 and abs(lat - 50.1) < 0.001


def test_an_area_of_several_parts_has_the_centroid_of_the_largest():
    great_britain = box(-5.0, 50.0, 1.0, 58.0)
    ireland = box(-10.0, 52.0, -6.0, 55.0)
    shetland = box(-1.5, 59.8, -0.8, 60.8)
    lon, lat = area_centre(MultiPolygon([ireland, great_britain, shetland]))
    assert great_britain.contains(Point(lon, lat))
    assert abs(lon - -2.0) < 1e-6


def test_the_centroid_is_found_by_area_on_the_ground_not_in_degrees():
    """A degree of latitude near 70 north holds less ground than one near 50, so the centre is south of the
    middle of the latitudes."""
    _, lat = area_centre(box(0.0, 50.0, 10.0, 70.0))
    assert 58.0 < lat < 59.9   # 58.5 on the equal-area map; 60 in degrees


def test_an_area_whose_centroid_is_inside_it_keeps_it_whatever_its_named_centre():
    square = box(-1.0, 50.0, 1.0, 51.0)
    (lon, lat), rule = centre_and_rule(square, named={"point": [0.9, 50.9], "name": "Corner"})
    assert rule == CENTROID and abs(lon) < 1e-9


def test_a_crescent_with_no_named_centre_keeps_its_centroid_outside_it():
    crescent = _crescent()
    assert not crescent.contains(crescent.centroid)
    (lon, lat), rule = centre_and_rule(crescent)
    assert rule == FROM_NEITHER and not crescent.contains(Point(lon, lat))
    assert Point(lon, lat).distance(crescent.centroid) < 0.1   # the centroid itself, not moved inside


def test_a_crescent_with_a_named_centre_inside_it_takes_the_named_centre():
    crescent = _crescent()
    named = {"point": [-0.9, 50.1], "name": "Middle"}
    assert crescent.contains(Point(-0.9, 50.1))
    assert centre_and_rule(crescent, named=named, admin={"point": [0.0, 50.9], "name": "Seat"}) == \
        ((-0.9, 50.1), FROM_NAMED)


def test_with_no_named_centre_the_admin_centre_is_taken():
    crescent = _crescent()
    assert centre_and_rule(crescent, admin={"point": [0.0, 50.9], "name": "Seat"}) == ((0.0, 50.9), FROM_ADMIN)


def test_a_named_centre_outside_the_area_is_not_taken():
    crescent = _crescent()
    (lon, lat), rule = centre_and_rule(crescent, named={"point": [0.0, 50.0], "name": "Hole"},
                                       admin={"point": [0.0, 50.0], "name": "Hole"})
    assert rule == OUTSIDE_TOO and not crescent.contains(Point(lon, lat))
    # an admin centre inside is still taken when the named centre is outside
    assert centre_and_rule(crescent, named={"point": [0.0, 50.0]}, admin={"point": [0.0, 50.9]})[1] == FROM_ADMIN


def test_a_strip_along_a_coast_keeps_its_centroid_on_the_land():
    """As the Territorial waters of France: a band round land, whose centroid is on the land. It has no named centre,
    so the centroid is kept, outside it, and the quality report lists it."""
    land = box(0.0, 45.0, 4.0, 49.0)
    waters = land.buffer(0.2, join_style="mitre").difference(land).difference(box(-1.0, 44.0, 5.0, 45.0))
    lon, lat = area_centre(waters)
    assert land.contains(Point(lon, lat))


def test_the_feature_record_says_which_rule_gave_a_centre_outside_and_keeps_the_named_centres():
    named = {"point": [-0.9, 50.1], "name": "Middle"}
    rec = feature_record(record(named_centre=named), _crescent())
    assert rec["point"] == [-0.9, 50.1] and rec["centre_from"] == FROM_NAMED and rec["named_centre"] == named
    assert feature_record(record(), _crescent())["centre_from"] == FROM_NEITHER
    assert "centre_from" not in feature_record(record(), box(0, 50, 1, 51))


def test_the_feature_record_stores_the_centre_as_its_point():
    shape = MultiPolygon([box(-5.0, 50.0, 1.0, 58.0), box(-10.0, 52.0, -6.0, 55.0)])
    lon, lat = feature_record(record(), shape)["point"]
    assert box(-5.0, 50.0, 1.0, 58.0).contains(Point(lon, lat))


def test_a_point_given_by_an_earlier_stage_is_kept():
    assert feature_record(record(point=[3.0, 4.0]), box(0, 0, 1, 1))["point"] == [3.0, 4.0]


def test_a_line_keeps_a_point_on_the_line():
    line = LineString([(0.0, 50.0), (1.0, 50.0), (1.0, 51.0)])
    lon, lat = feature_record(record(layer="rivers"), line)["point"]
    assert line.distance(Point(lon, lat)) < 1e-6
