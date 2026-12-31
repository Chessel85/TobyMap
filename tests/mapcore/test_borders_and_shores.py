"""Borders, shores and coast in the Information panel and Details (P3-T24e, P3-T24f; DP200, DP201, INF-2, INF-5).

The lengths are worked out by the build (relationships: next, coast, shores and outline_km).
"""
from mapcore.describe import words
from mapcore import panel as panel_table
from mapcore.session import MapSession

SWITZERLAND = {"lat": 46.8, "lon": 8.2, "zoom_m": 250000, "step_m": 25000}
FRANCE = {"lat": 46.5, "lon": 2.5, "zoom_m": 250000, "step_m": 25000}
LONGBRIDGE_LAKE = {"lat": 50.9566, "lon": -1.4882, "zoom_m": 1000, "step_m": 100}


def _session(test_pack, place):
    s = MapSession(packs=[test_pack], saved_state=dict(place))
    s.start()
    return s


def _group(session, gid):
    return next(g for g in session.panel(open=[gid]) if g["id"] == gid)


def test_each_neighbour_says_its_share_of_the_whole_border(test_pack):
    s = _session(test_pack, SWITZERLAND)
    items = _group(s, "bordering")["items"]
    italy = next(i for i in items if i["name"] == "Italy")
    assert italy["label"].startswith("Italy, ") and ", shared border " in italy["label"]
    assert italy["label"].endswith(" percent")
    shares = [int(i["label"].rsplit(", ", 1)[1].split()[0]) for i in items if i["label"].endswith(" percent")]
    assert 97 <= sum(shares) <= 103   # a landlocked country's borders are all of its outline
    s.store.close()


def _without_stretches(s, monkeypatch):
    """The session's pack as one written before the stretches of coast (P3-T30b): Coast lists the waters."""
    plain = s.store.relationships

    def without(identifier):
        rel = dict(plain(identifier))
        rel.pop("coast_stretches", None)
        return rel

    monkeypatch.setattr(s.store, "relationships", without)


def test_a_country_on_the_sea_lists_its_coast_under_a_heading_after_its_neighbours(test_pack, monkeypatch):
    s = _session(test_pack, FRANCE)
    _without_stretches(s, monkeypatch)
    items = _group(s, "bordering")["items"]
    coast = items[-1]
    assert panel_table.is_heading(coast["id"]) and coast["label"].startswith("Coast, ")
    names = [c["name"] for c in coast["children"]]
    assert "Bay of Biscay" in names
    assert "North Atlantic Ocean" not in names   # the wider water is left out (P3-T28b)
    assert coast["label"].startswith("Coast, ") and " kilometres" in coast["label"]
    assert coast["label"].endswith((" percent, by distance", " kilometres, by distance"))   # share of the border (P4-T17ae)
    biscay = next(c for c in coast["children"] if c["name"] == "Bay of Biscay")
    assert biscay["label"].endswith(" of coast") and biscay["level"] == 2
    assert not any(panel_table.is_heading(i["id"]) for i in items[:-1])
    s.store.close()


def test_ctrl_s_sorts_the_neighbours_and_keeps_the_coast_heading_last(test_pack):
    s = _session(test_pack, FRANCE)
    _group(s, "bordering")
    s.panel_at_group = "bordering"
    s.run("panel.sort_back")   # by distance -> by name
    items = _group(s, "bordering")["items"]
    plain = [i["name"] for i in items if not panel_table.is_heading(i["id"])]
    assert plain == sorted(plain, key=str.casefold)
    assert panel_table.is_heading(items[-1]["id"])
    s.store.close()


def test_a_lake_lists_the_land_round_it_as_shores_by_layer_and_not_in_overlapping(test_pack):
    s = _session(test_pack, LONGBRIDGE_LAKE)
    lake = next(a for a in s.areas if a.layer == "lakes")
    s.set_current_feature(lake.id)
    items = _group(s, "bordering")["items"]
    headings = [i["label"] for i in items if panel_table.is_heading(i["id"])]
    assert "Shores, Second-level divisions 1, by distance" in headings and "Shores, Countries 1, by distance" in headings
    counties = next(i for i in items if i["label"] == "Shores, Second-level divisions 1, by distance")
    assert counties["children"][0]["name"] == "Hampshire"
    assert counties["children"][0]["label"].endswith(" of shore")
    overlapping = _group(s, "overlapping")["items"]
    assert "Hampshire" not in [c["name"] for i in overlapping for c in panel_table.walk([i])]
    s.store.close()


def test_details_gives_the_whole_border_land_and_coast(test_pack):
    s = _session(test_pack, FRANCE)
    lines = s.details().split("\n")
    border = next(line for line in lines if line.startswith("Whole border: "))
    assert ", of which land is " in border and " and coastline is " in border
    s.store.close()


def test_the_border_line_counts_the_coast_as_the_coast_heading_does(test_pack):
    s = _session(test_pack, FRANCE)
    rel = s.store.relationships(s.areas[0].id)
    whole = s._coast_of(rel, visible_only=False)[2]
    if whole:
        assert f"coastline is {words.distance_text(whole * 1000.0, s.settings['units'])}" in s.details()
    s.store.close()


def test_overlapping_is_under_a_heading_for_each_kind(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 50.87, "lon": -1.6, "zoom_m": 25000, "step_m": 5000})
    s.start()
    park = next(a for a in s.store.at(50.87, -1.6) if a.layer == "national_parks")
    s.set_current_feature(park.id)
    items = _group(s, "overlapping")["items"]
    assert items and all(panel_table.is_heading(i["id"]) for i in items)
    assert any(i["label"].startswith("Second-level divisions ") for i in items)
    s.store.close()


SOUTHAMPTON = {"lat": 50.91, "lon": -1.40, "zoom_m": 25000, "step_m": 5000}


def _opened(session, gid, item_id):
    return next(i for i in next(g for g in session.panel(open=[gid, item_id]) if g["id"] == gid)["items"]
                if i["id"] == item_id)


def test_a_neighbour_opens_to_the_ends_of_the_shared_border_and_what_is_there(test_pack):
    """P3-T24f, DP201: Switzerland and Germany: an end where France meets them, one where Austria does, and
    Buesingen, a German exclave inside Switzerland, a stretch with no ends."""
    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    germany = next(i for i in _group(s, "bordering")["items"] if i["name"] == "Germany")
    assert germany["expandable"] and "children" not in germany   # worked out only when opened
    ends = [c["label"] for c in _opened(s, "bordering", germany["id"])["children"]]
    assert any(e.startswith("End of the border with Germany, where France meets it, ") for e in ends)
    assert any(e.startswith("End of the border with Germany, where Austria meets it, ") for e in ends)
    assert any(e.startswith("A stretch with no ends, ") and " round, nearest point " in e for e in ends)
    s.store.close()


def _ends(s, item_id):
    """A neighbour's children after its first, "Nearest point", the nearest point of its border (P5-T2d): the ends."""
    kids = _opened(s, "bordering", item_id)["children"]
    assert kids[0]["id"] == f"border:{item_id}" and kids[0]["label"].startswith("Nearest point, ")
    return kids[1:]


def _end_bearings(s, children):
    from mapcore.geo import geodesy

    out = []
    for c in children:
        spot = s._spots[("bordering", c["id"])]
        out.append(geodesy.inverse(s.world.lat, s.world.lon, spot[1], spot[2])[1] % 360.0)
    return out


def test_the_ends_are_in_order_clockwise_from_north_or_from_ahead(test_pack):
    """P3-T28i: by the bearing the words are made from."""
    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    germany = next(i for i in _group(s, "bordering")["items"] if i["name"] == "Germany")
    kids = _ends(s, germany["id"])
    assert len(kids) >= 3
    b = _end_bearings(s, kids)
    assert b == sorted(b)   # compass: north first, round to north-west
    s.world.orientation, s.world.heading = "free", 200.0
    s.run("settings.set", field="relative_directions", value=True)
    kids = _ends(s, germany["id"])
    rel = [(x - 200.0) % 360.0 for x in _end_bearings(s, kids)]
    assert rel == sorted(rel)   # clockwise from ahead
    s.store.close()


def test_enter_on_an_end_goes_to_that_point(test_pack):
    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    germany = next(i for i in _group(s, "bordering")["items"] if i["name"] == "Germany")
    end = next(c for c in _opened(s, "bordering", germany["id"])["children"] if "Austria" in c["label"])
    r = s.run("panel.go", item=end["id"], group="bordering")
    assert abs(s.world.lat - 47.54) < 0.05 and abs(s.world.lon - 9.56) < 0.05
    assert r.announcements
    s.store.close()


def _under_lines(session, label_start, *opened):
    """The items under an Overlapping heading for lines (P3-T29e), such as "Lines crossing its border 1"."""
    items = next(g for g in session.panel(open=["overlapping", *opened]) if g["id"] == "overlapping")["items"]
    return next(i for i in items if panel_table.is_heading(i["id"]) and i["label"].startswith(label_start))["children"]


def test_a_line_crossing_the_border_says_how_many_times_and_opens_to_each_crossing(test_pack):
    """P3-T24f, DP201: the River Itchen crosses Southampton's border twice, stored by the build; in Overlapping
    since P3-T29e."""
    s = _session(test_pack, SOUTHAMPTON)
    s.set_current_feature("osm:r127864")
    itchen = next(i for i in _under_lines(s, "Lines crossing its border ") if i["name"] == "River Itchen")
    assert itchen["label"].startswith("River Itchen, crosses twice, nearest ")
    points = next(i for i in _under_lines(s, "Lines crossing its border ", itchen["id"])
                  if i["id"] == itchen["id"])["children"]
    assert [p["label"].split(",")[0] for p in points] == ["Crossing 1 of River Itchen", "Crossing 2 of River Itchen"]
    assert all(p["level"] == 3 for p in points)   # under the line, under its heading
    s.store.close()


def test_a_line_along_the_border_is_said_as_along_not_crossing_it_hundreds_of_times(test_pack):
    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    rhine = [i["label"] for i in _under_lines(s, "Lines along its border ") if i["name"] == "Rhine"]
    assert rhine and not any("crosses " in label and " times" in label for label in rhine)
    s.store.close()


def _with_near(s, entries):
    """The current feature's stored relationships with these nearly touching areas in place of its own."""
    rel = dict(s.store.relationships(s.current_feature.id), near=entries)
    s.store.relationships = lambda identifier, _rel=rel, _own=s.store.relationships: \
        _rel if identifier == s.current_feature.id else _own(identifier)


def test_an_area_under_5_metres_away_touches_at_a_point_not_0_metres_across(test_pack):
    """P3-T32b, checklist step 15.5: the build keeps a gap to 10 metres, so 0 is a gap under 5 metres, or two
    areas that meet with under 10 metres of border, as Belgium and the Moselle condominium on the river Our."""
    s = _session(test_pack, FRANCE)
    austria, poland = (s.store.search(n, limit=1)[0] for n in ("Austria", "Poland"))
    _with_near(s, [[austria.id, 0.0], [poland.id, 1.3]])
    items = {i["name"]: i["label"] for i in _group(s, "bordering")["items"]}
    assert items["Austria"].endswith(", touches at a point") and "0 metres" not in items["Austria"]
    assert items["Poland"].endswith(", nearly touches, 1.3 kilometres across")
    s.store.close()


def test_hierarchy_across_says_touches_at_a_point_too(test_pack):
    s = _session(test_pack, FRANCE)
    austria = s.store.search("Austria", limit=1)[0]
    _with_near(s, [[austria.id, 0.0]])
    texts = [t for a, t in s._across_cycle()["items"] if a.id == austria.id]
    assert texts == [texts[0]] and texts[0].endswith(", touches at a point") and "0 metres" not in texts[0]
    s.store.close()


# P3-T32c: a shared border stored in parts whose ends meet is one border, and an end is said once. Hampshire and
# West Sussex on the world pack: a 40 km line ending 0.86 m from the start of a 219 m line at Chichester Harbour,
# so three of the four ends were said with the same words.
_HANTS_MAIN = [(-0.7535003, 51.086461), (-0.85, 50.95), (-0.9324943, 50.8460621)]
_HANTS_PIECE = [(-0.9324906, 50.8460547), (-0.9321, 50.8450), (-0.9318987, 50.8441315)]


def test_parts_of_a_shared_border_whose_ends_meet_are_joined_into_one():
    import shapely
    from mapcore.store.store import join_parts

    joined = join_parts([shapely.LineString(_HANTS_MAIN), shapely.LineString(_HANTS_PIECE)])
    assert len(joined) == 1
    coords = shapely.get_coordinates(joined[0])
    assert {tuple(coords[0]), tuple(coords[-1])} == {_HANTS_MAIN[0], _HANTS_PIECE[-1]}
    # the order of the parts and the way each runs make no difference
    again = join_parts([shapely.LineString(_HANTS_PIECE[::-1]), shapely.LineString(_HANTS_MAIN)])
    ends = shapely.get_coordinates(again[0])
    assert len(again) == 1 and {tuple(ends[0]), tuple(ends[-1])} == {_HANTS_MAIN[0], _HANTS_PIECE[-1]}


def test_parts_far_apart_stay_apart_and_a_line_whose_ends_meet_becomes_a_ring():
    import shapely
    from mapcore.store.store import join_parts

    far = join_parts([shapely.LineString(_HANTS_MAIN), shapely.LineString([(-0.90, 50.80), (-0.91, 50.79)])])
    assert len(far) == 2
    ring = join_parts([shapely.LineString([(8.0, 47.0), (8.1, 47.0), (8.1, 47.1), (8.0, 47.1), (8.0, 47.0000005)])])
    assert len(ring) == 1 and shapely.is_closed(ring[0])


def test_ends_where_two_parts_of_one_border_meet_are_not_listed(test_pack):
    """Germany's border with Switzerland, with one of its lines cut in two by a gap of about a metre: the same
    ends as before, none where the two parts meet."""
    import shapely

    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    germany = next(i for i in _group(s, "bordering")["items"] if i["name"] == "Germany")
    before = sorted(c["label"] for c in _opened(s, "bordering", germany["id"])["children"])
    real = s.store.shared_border
    lines = real(s.store.feature("osm:r51701"), s.store.feature(germany["id"]))
    longest = max(range(len(lines)), key=lambda k: len(shapely.get_coordinates(lines[k])))
    coords = shapely.get_coordinates(lines[longest])
    assert not shapely.is_closed(lines[longest]) and len(coords) > 4
    half = len(coords) // 2
    cut = [shapely.LineString(coords[:half + 1]), shapely.LineString(coords[half:])]
    # a gap of about a metre between the two parts, as in the pack
    second = shapely.get_coordinates(cut[1])
    second[0] = second[0] + (0.00001, 0.0)
    cut[1] = shapely.LineString(second)
    s.store.shared_border = lambda a, b: lines[:longest] + cut + lines[longest + 1:]
    s._panel_cache = None
    after = sorted(c["label"] for c in _opened(s, "bordering", germany["id"])["children"])
    assert after == before
    s.store.close()


def test_an_end_at_the_same_place_as_another_is_said_once(test_pack):
    """Three parts meeting at one point, as where a border forks: that point is one end, not two."""
    import shapely

    s = _session(test_pack, SWITZERLAND)
    s.set_current_feature("osm:r51701")
    germany = next(i for i in _group(s, "bordering")["items"] if i["name"] == "Germany")
    fork = (8.6, 47.65)
    s.store.shared_border = lambda a, b: [shapely.LineString([fork, (8.7, 47.68)]),
                                          shapely.LineString([fork, (8.5, 47.68)]),
                                          shapely.LineString([fork, (8.6, 47.60)])]
    s._panel_cache = None
    kids = _ends(s, germany["id"])
    spots = [s._spots[("bordering", c["id"])][1:3] for c in kids]
    assert len(kids) == 4 and sum(1 for p in spots if abs(p[0] - 47.65) < 1e-6 and abs(p[1] - 8.6) < 1e-6) == 1
    s.store.close()


# P3-T32m, the PO's decision of 20 November 2026: Bordering measures each neighbour, nearly touching area, shore and
# coast to its nearest point from where you stand, as Overlapping and Nearby do, not to its own point. From Winchester,
# West Sussex was said "61 kilometres east", to its own point near Horsham.
WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 5000}
IN_WEST_SUSSEX = {"lat": 50.95, "lon": -0.45, "zoom_m": 25000, "step_m": 5000}
HAMPSHIRE_ID, WEST_SUSSEX_ID = "osm:r172799", "osm:r113757"


def _measured(s, identifier):
    return s.store.measure(s.store.feature(identifier), s.world.lat, s.world.lon)


def test_a_neighbour_is_said_at_its_nearest_point_not_its_own_point(test_pack):
    s = _session(test_pack, WINCHESTER)
    items = {i["id"]: i for i in _group(s, "bordering")["items"]}
    sussex, near = items[WEST_SUSSEX_ID], _measured(s, WEST_SUSSEX_ID)
    assert near.distance_m < 45000   # its nearest edge, not its own point 61 kilometres away
    assert abs(sussex["distance_m"] - near.distance_m) < 1000
    distance = words.distance_text(sussex["distance_m"], s._units())
    assert sussex["label"].startswith(f"West Sussex, {distance} ") and ", shared border " in sussex["label"]
    spot = s._spots[("bordering", WEST_SUSSEX_ID)]   # Space hears it from there
    assert abs(spot[1] - near.lat) < 0.02 and abs(spot[2] - near.lon) < 0.02
    assert s.run("panel.hear", item=WEST_SUSSEX_ID, group="bordering").label == f"West Sussex, {distance}"
    s.store.close()


def test_every_bordering_item_is_measured_to_its_nearest_point_and_nearest_first(test_pack):
    s = _session(test_pack, WINCHESTER)
    items = _group(s, "bordering")["items"]
    plain = [i for i in items if not panel_table.is_heading(i["id"])]
    # The stretches of coast are not features; tests/mapcore/test_coast_stretches.py measures them (P3-T30b).
    for i in plain + [c for h in items if panel_table.is_heading(h["id"]) for c in h["children"]
                      if s.store.feature(c["id"]) is not None]:
        near = _measured(s, i["id"])
        assert abs(i["distance_m"] - near.distance_m) < max(1000.0, 0.02 * near.distance_m), i["label"]
    coast = items[-1]["children"]
    assert coast and all(c["distance_m"] < 50000 for c in coast)   # the sea off Hampshire, not 3,880 km away
    distances = [i["distance_m"] for i in plain]
    assert distances == sorted(distances)   # P6-T103
    s.store.close()


def test_enter_on_a_neighbour_goes_to_its_own_point(test_pack):
    """As Enter on an Overlapping item does: the nearest point is for the words and Space only."""
    s = _session(test_pack, WINCHESTER)
    _group(s, "bordering")
    lat, lon = s._point_of(s.store.feature(WEST_SUSSEX_ID))
    s.run("panel.go", item=WEST_SUSSEX_ID, group="bordering")
    assert abs(s.world.lat - lat) < 1e-6 and abs(s.world.lon - lon) < 1e-6
    assert s.current_feature.id == WEST_SUSSEX_ID
    s.store.close()


def test_a_neighbour_you_are_inside_says_so(test_pack):
    s = _session(test_pack, IN_WEST_SUSSEX)
    s.set_current_feature(HAMPSHIRE_ID)
    sussex = next(i for i in _group(s, "bordering")["items"] if i["id"] == WEST_SUSSEX_ID)
    assert sussex["label"].startswith("West Sussex, you are inside, shared border ")
    texts = [t for a, t in s._across_cycle()["items"] if a.id == WEST_SUSSEX_ID]
    assert texts and texts[0].startswith("West Sussex, you are inside, shared border ")
    s.store.close()


def test_hierarchy_across_says_the_direction_of_the_nearest_point_clockwise(test_pack):
    s = _session(test_pack, WINCHESTER)
    s.panel_sorts["bordering"] = "bearing"   # Left and Right go round clockwise, whatever the panel's order
    items = [i for i in _group(s, "bordering")["items"] if not panel_table.is_heading(i["id"])]
    cycle = s._across_cycle()["items"]
    assert [a.id for a, _t in cycle] == [i["id"] for i in items]
    near = _measured(s, WEST_SUSSEX_ID)
    text = next(t for a, t in cycle if a.id == WEST_SUSSEX_ID)
    assert text.startswith(f"West Sussex, {words.direction_text(near.bearing_deg, s.settings['bearing'], None)}, ")
    s.store.close()


# P4-T17h: England's border with Wales was about 30 crumbs, each a few hundred metres. England's shapes were the
# England pack's, at 10 metres, and Wales's the world pack's, at 100 metres, so the two outlines only touched where
# they kept the same points. The border is now read from one pack holding both, and its parts are joined across a
# break (the tidal Tweed at Berwick, the Dee's marshes, a cut in the shapes) when no third area is there.
WILTSHIRE_ID, PORTSMOUTH_ID = "osm:r57533", "osm:r127167"
MONT_BLANC_ID, FRANCE_ID = "disputed:r1403916-r365331", "osm:r1403916"


def _metres(lines) -> float:
    import shapely
    from mapcore.store.store import _ends_apart_m

    return sum(float(_ends_apart_m(c[:-1], c[1:]).sum()) for c in (shapely.get_coordinates(g) for g in lines))


def test_a_border_between_areas_of_two_packs_is_read_from_one_pack_holding_both(test_pack, test_region_pack):
    """Hampshire as the regional pack's record, as England is the England pack's, and Wiltshire the world
    pack's: the border is found whole, as from the world pack's Hampshire."""
    from mapcore.store.store import Area

    s = MapSession(packs=[test_pack, test_region_pack], saved_state=dict(WINCHESTER))
    s.start()
    st = s.store
    wiltshire, hampshire = st.feature(WILTSHIRE_ID), st.feature(HAMPSHIRE_ID)
    regional = next(p for p, _n in st._holding(HAMPSHIRE_ID, "counties") if p != hampshire.pack)
    number = st._indexes[regional].pack.feature_number(HAMPSHIRE_ID)
    record = st._indexes[regional].pack.feature(number)
    assert record.get("partial")
    from_region = Area(regional, number, record, st.naming)
    whole = _metres(st.shared_border(hampshire, wiltshire))
    assert whole > 90_000.0
    assert abs(_metres(st.shared_border(from_region, wiltshire)) - whole) < 1.0
    assert len(st.border_stretches(from_region, wiltshire)) == 1
    st.close()


def test_parts_of_a_border_with_a_break_and_nothing_else_between_are_one(test_pack):
    """Hampshire and Wiltshire's border came in two parts, 250 metres apart, and Portsmouth and Hampshire's in
    five, either side of the creek round Portsea Island: each is one border, with two ends."""
    from mapcore.store.store import join_parts

    s = _session(test_pack, WINCHESTER)
    st = s.store
    hampshire = st.feature(HAMPSHIRE_ID)
    for other, parts_before in ((WILTSHIRE_ID, 2), (PORTSMOUTH_ID, 5)):
        area = st.feature(other)
        assert len(join_parts(st.shared_border(hampshire, area))) == parts_before
        joined = st.border_stretches(hampshire, area)
        assert len(joined) == 1
    s.set_current_feature(HAMPSHIRE_ID)
    wiltshire = next(i for i in _group(s, "bordering")["items"] if i["id"] == WILTSHIRE_ID)
    ends = [c["label"] for c in _ends(s, wiltshire["id"])]
    assert len(ends) == 2
    assert any("where Dorset meets it" in e for e in ends) and any("where West Berkshire meets it" in e for e in ends)
    st.close()


def test_parts_with_a_third_area_round_their_ends_stay_apart(test_pack):
    """The land France and Italy both claim on Mont Blanc borders France in three parts, with Italy between."""
    s = _session(test_pack, FRANCE)
    st = s.store
    assert len(st.border_stretches(st.feature(MONT_BLANC_ID), st.feature(FRANCE_ID))) == 3
    st.close()


def test_joining_tries_the_next_pair_of_ends_when_one_is_refused():
    import shapely
    from mapcore.store.store import join_parts

    a = shapely.LineString([(0.0, 50.0), (0.01, 50.0)])
    b = shapely.LineString([(0.012, 50.0), (0.02, 50.0)])            # 140 metres on from a
    c = shapely.LineString([(0.0, 50.003), (-0.01, 50.003)])         # 330 metres from a's start
    not_at_a_end = lambda p, q: 0.01 not in (round(p[0], 3), round(q[0], 3))   # noqa: E731
    out = join_parts([a, b, c], 1_000.0, may_join=not_at_a_end)
    assert len(out) == 2
    ends = sorted(tuple(shapely.get_coordinates(g)[[0, -1]].round(3).ravel()) for g in out)
    assert (0.012, 50.0, 0.02, 50.0) in ends   # b alone: its join to a was refused, a joined to c instead


# P4-T17j: opening Croatia in Serbia's Bordering failed, as one of Serbia's pack tile shapes touches itself and GEOS
# could not join the shapes; and Sudan and South Sudan's border, in 494 parts, took minutes to join.
def test_a_shape_that_touches_itself_does_not_stop_the_border_being_found(test_pack, monkeypatch):
    import shapely

    s = _session(test_pack, WINCHESTER)
    st = s.store
    hampshire, wiltshire = st.feature(HAMPSHIRE_ID), st.feature(WILTSHIRE_ID)
    before = _metres(st.shared_border(hampshire, wiltshire))
    plain = st._pieces_with_tiles

    def with_a_bow_tie(area, boxes):
        got = plain(area, boxes)
        if area.id != HAMPSHIRE_ID or not got:
            return got
        shape, tbox = max(got, key=lambda g: shapely.area(g[0]))
        x, y = shapely.get_coordinates(shapely.point_on_surface(shape))[0]
        d = 0.001   # a bow tie, which crosses itself, over Hampshire's own land
        bow = shapely.Polygon([(x - d, y - d), (x + d, y + d), (x + d, y - d), (x - d, y + d)])
        return got + [(bow, tbox)]

    monkeypatch.setattr(st, "_pieces_with_tiles", with_a_bow_tie)
    assert abs(_metres(st.shared_border(hampshire, wiltshire)) - before) < 1.0
    st.close()


def test_a_border_in_a_thousand_parts_is_joined_at_once():
    import time

    import shapely
    from mapcore.store.store import join_parts

    step = 0.0002   # about 14 metres at 50 degrees north; each part ends 1.4 metres short of the next
    parts = [shapely.LineString([(k * step, 50.0), ((k + 0.9) * step, 50.0)]) for k in range(1000)]
    parts = parts[1::2] + parts[::2]   # in no order
    start = time.perf_counter()
    joined = join_parts(parts)
    assert time.perf_counter() - start < 5.0
    assert len(joined) == 1
    ends = shapely.get_coordinates(joined[0])[[0, -1]].round(6)
    assert sorted(ends[:, 0].tolist()) == [0.0, round(999.9 * step, 6)]


# P4-T17j: the build counts where two outlines of a layer run together as a shared border, so a mountain range and the
# range it is part of, such as the Northern Scandes in the Arctic Scandes, were said to share 19,096 km, most of it
# the coast both reach. An area inside the current one, holding it, the same land or overlapping it is no neighbour.
def test_an_area_inside_holding_or_overlapping_it_is_not_a_neighbour(test_pack, monkeypatch):
    s = _session(test_pack, SWITZERLAND)
    st = s.store
    switzerland = "osm:r51701"
    s.set_current_feature(switzerland)
    listed = {i["name"]: i["id"] for i in _group(s, "bordering")["items"]}
    austria, italy = listed["Austria"], listed["Italy"]
    plain = st.relationships

    def nested(identifier):
        rel = dict(plain(identifier))
        if identifier == austria:   # Austria as if it lay inside Switzerland, as a range inside a range
            rel["in"] = [*rel.get("in", ()), switzerland]
        if identifier == switzerland:   # and Italy as if it overlapped Switzerland
            rel["overlaps"] = [*rel.get("overlaps", ()), [italy, 0.1, 0.02]]
        return rel

    monkeypatch.setattr(st, "relationships", nested)
    s._panel_cache = None
    names = {i["name"] for i in _group(s, "bordering")["items"]}
    assert "Austria" not in names and "Italy" not in names
    assert "Germany" in names and "France" in names
    assert {a.id for a, _t in s._across_cycle()["items"]}.isdisjoint({austria, italy})
    st.close()


def test_the_coast_heading_gives_its_share_of_the_whole_border(test_pack, monkeypatch):
    """P4-T17ae: "Coast, 8,510 kilometres, 93 percent", as a neighbour says its share; without the border's length, as before."""
    s = _session(test_pack, FRANCE)
    _without_stretches(s, monkeypatch)
    plain = s.store.relationships

    def with_border(identifier):
        rel = dict(plain(identifier))
        rel["outline_km"] = 1000.0
        rel["coast"] = [(i, 400.0) for i, _km in rel.get("coast", [])[:1]]
        return rel

    monkeypatch.setattr(s.store, "relationships", with_border)
    coast = _group(s, "bordering")["items"][-1]
    assert coast["label"] == "Coast, 400 kilometres, 40 percent, by distance"
    s.store.close()
