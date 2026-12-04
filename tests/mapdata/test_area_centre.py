"""P4-T17ad: an area's centre is the centroid of its largest part, kept inside the part (13.2, the PO's decision
of 30 November 2026). The build stores it as the area's point, which Within, Enter and search all use."""
import shapely
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box

from mapdata.stages.pack_write import area_centre, feature_record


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


def test_a_crescent_whose_centroid_is_outside_it_has_its_centre_inside():
    ring = Point(0.0, 50.0).buffer(1.0).difference(Point(0.0, 50.0).buffer(0.8))
    crescent = ring.difference(box(-2.0, 49.0, 2.0, 50.0)).difference(box(0.5, 50.0, 2.0, 52.0))
    assert not crescent.contains(crescent.centroid)
    lon, lat = area_centre(crescent)
    assert crescent.contains(Point(lon, lat))
    assert Point(lon, lat).distance(crescent.centroid) < 1.0   # near the centroid, not anywhere in it


def test_a_strip_along_a_coast_has_its_centre_in_the_middle_of_its_width():
    """As the Territorial waters of France: a band round land, whose centroid is on the land."""
    land = box(0.0, 45.0, 4.0, 49.0)
    waters = land.buffer(0.2, join_style="mitre").difference(land).difference(box(-1.0, 44.0, 5.0, 45.0))
    lon, lat = area_centre(waters)
    assert waters.contains(Point(lon, lat)) and not land.contains(Point(lon, lat))
    assert Point(lon, lat).distance(land) > 0.05 and Point(lon, lat).distance(land) < 0.15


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
