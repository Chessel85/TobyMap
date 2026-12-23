"""DP191: a country's parts on another continent become areas of their own in the Countries layer.

The stage's rule is the continents stage's: the same groups, the same continents, the same settings. These
tests use made-up shapes on the real continents' areas: Spain's mainland is in Europe, the Canary Islands in
Africa.
"""
import shapely

from mapdata.stages import continents
from mapdata.stages import distant_parts as dp

SETTINGS = continents.load_settings()
MAINLAND = shapely.box(-6.0, 37.0, -1.0, 42.0)            # Europe
CANARIES = shapely.MultiPolygon([shapely.box(-16.7, 28.0, -16.2, 28.5), shapely.box(-15.7, 27.8, -15.3, 28.2)])
CORSICA = shapely.box(8.6, 41.5, 9.5, 43.0)               # Europe, like the mainland


def country(id_, name, *parts, **extra):
    return dict({"id": id_, "layer": "countries", "name": name, "type": "country", "colour": 1}, **extra), \
        shapely.MultiPolygon([p for g in parts for p in shapely.get_parts(g)])


def run(items, min_share=0.5):
    records = [r for r, _g in items]
    geoms = [g for _r, g in items]
    lines, logs = [], []
    new, changed, reparent = dp.split_countries(records, lambda idx: {i: geoms[i] for i in idx}, SETTINGS,
                                                min_share, lines.append, logs.append)
    return records, new, changed, reparent, lines, logs


def test_a_group_on_another_continent_becomes_an_area_named_after_its_region():
    spain = country("osm:r1", "Spain", MAINLAND, CANARIES, wikidata="Q29")
    region = ({"id": "osm:r2", "layer": "regions", "name": "Canary Islands", "parent": "osm:r1", "wikidata": "Q5813",
               "local_name": "Canarias"}, CANARIES)
    records, new, changed, reparent, lines, _ = run([spain, region])
    assert len(new) == 1
    rec, shape = new[0]
    assert rec["id"] == "part:osm:r2" and rec["name"] == "Canary Islands" and rec["layer"] == "countries"
    assert rec["sovereign"] == "Spain" and rec["sovereign_id"] == "osm:r1" and rec["named_from"] == "osm:r2"
    assert rec["wikidata"] == "Q5813" and rec["local_name"] == "Canarias" and rec["type"] == "distant part"
    assert "parent" not in rec   # Spain does not hold it
    assert shape.equals(CANARIES)
    assert changed[0].equals(MAINLAND)
    assert reparent == {1: "part:osm:r2"}
    assert lines == ["Distant part: Canary Islands, 4,480 km2, in Africa, is now an area of its own, with Spain as "
                     "its sovereign state."]


def test_a_distant_part_on_the_same_continent_stays_with_its_country():
    """Corsica, like Alaska, is on its country's continent, so it stays."""
    france = country("osm:r3", "France", shapely.box(-1.0, 43.5, 5.0, 49.0), CORSICA)
    _, new, changed, reparent, _, _ = run([france])
    assert new == [] and changed == {} and reparent == {}


def test_a_part_on_another_continent_is_distant_however_near():
    """P3-T19h: Ceuta, in Africa about 15 km across the strait from Spain's mainland, is a distant part, as the PO
    was told in DP191. Before, it was grouped with Spain, so Europe's area reached into Africa."""
    ceuta = shapely.box(-5.38, 35.87, -5.28, 35.91)
    spain = country("osm:r1", "Spain", shapely.box(-6.0, 36.05, -1.0, 42.0), ceuta, wikidata="Q29")
    region = ({"id": "osm:r5", "layer": "regions", "name": "Ceuta", "parent": "osm:r1"}, ceuta)
    _, new, _, _, lines, _ = run([spain, region])
    assert [r["name"] for r, _s in new] == ["Ceuta"]
    assert "in Africa" in lines[0]


def test_a_country_split_along_continent_lines_is_left_whole():
    russia = country("osm:r4", "Russia", shapely.box(37.0, 55.0, 39.0, 56.0), shapely.box(130.0, 43.0, 132.0, 44.0),
                     wikidata="Q159")
    _, new, changed, _, _, _ = run([russia])
    assert new == [] and changed == {}


def test_a_region_mostly_elsewhere_does_not_name_the_part_its_county_does():
    """Easter Island is in the region of Valparaiso, which is mostly on the mainland: its county names it."""
    island = shapely.box(-109.45, -27.2, -109.2, -27.05)
    mainland = shapely.box(-72.0, -34.0, -70.0, -32.0)
    chile = country("osm:r5", "Chile", mainland, island)
    valparaiso = ({"id": "osm:r6", "layer": "regions", "name": "Valparaiso", "parent": "osm:r5"},
                  shapely.union(mainland, island))
    province = ({"id": "osm:r7", "layer": "counties", "name": "Easter Island Province", "parent": "osm:r6"}, island)
    _, new, _, reparent, _, _ = run([chile, valparaiso, province])
    assert [r["name"] for r, _ in new] == ["Easter Island Province"]
    assert reparent == {}   # a county keeps its region as its parent


def test_a_region_its_country_keeps_half_of_names_only_the_group_holding_its_half():
    """P3-T28s: Venezuela's Federal Dependencies are islands, about half of their land in North America, off the
    coast (Los Roques), and a speck alone 530 km to the north, Isla Aves, a county of its own with Isla Aves's
    Wikidata link. The region names the islands off the coast, but not the speck, whose own county names it, so
    the territories list finds Isla Aves. Before, the region took the speck as well, and the world build stopped."""
    mainland = shapely.box(-70.0, 5.0, -62.0, 10.5)                 # South America
    kept = shapely.box(-66.0, 9.0, -65.9, 9.1)                      # the region's half its country keeps
    roques = shapely.box(-66.8, 11.8, -66.69, 11.91)                # North America, a little over the other half
    aves = shapely.box(-63.62, 15.67, -63.618, 15.672)              # North America, alone
    venezuela = country("osm:r1", "Venezuela", mainland, roques, aves, wikidata="Q717")
    region = ({"id": "osm:r2", "layer": "regions", "name": "Federal Dependencies", "parent": "osm:r1",
               "wikidata": "Q130343"}, shapely.union_all([kept, roques, aves]))
    bird = ({"id": "osm:r3", "layer": "counties", "name": "Bird Island", "parent": "osm:r2", "wikidata": "Q790669"},
            aves)
    _, new, _, _, _, _ = run([venezuela, region, bird])
    by_name = {r["name"]: (r, g) for r, g in new}
    assert sorted(by_name) == ["Bird Island", "Federal Dependencies"]
    assert by_name["Federal Dependencies"][1].equals(roques)
    assert by_name["Bird Island"][0]["wikidata"] == "Q790669" and by_name["Bird Island"][1].equals(aves)


def test_an_area_wholly_distant_stays_whole_across_its_groups():
    """Easter Island Province holds Isla Salas y Gomez too, 415 km away, so in another group: the province is
    wholly distant from Chile's mainland, so it takes both and stays one area, as French Polynesia does."""
    mainland = shapely.box(-72.0, -34.0, -70.0, -32.0)
    island = shapely.box(-109.45, -27.2, -109.2, -27.05)
    salas = shapely.box(-105.47, -26.475, -105.46, -26.465)
    chile = country("osm:r5", "Chile", mainland, island, salas)
    valparaiso = ({"id": "osm:r6", "layer": "regions", "name": "Valparaiso", "parent": "osm:r5"},
                  shapely.union_all([mainland, island, salas]))
    province = ({"id": "osm:r7", "layer": "counties", "name": "Easter Island Province", "parent": "osm:r6"},
                shapely.union(island, salas))
    _, new, _, _, _, _ = run([chile, valparaiso, province])
    assert [r["name"] for r, _ in new] == ["Easter Island Province"]
    assert new[0][1].equals(shapely.union(island, salas))


def test_a_region_with_the_countrys_own_name_is_passed_over():
    """The Netherlands' region named Netherlands holds only its Caribbean municipalities: they name the parts."""
    bonaire = shapely.box(-68.4, 12.0, -68.2, 12.3)
    saba = shapely.box(-63.25, 17.6, -63.2, 17.65)
    nl = country("osm:r8", "Netherlands", shapely.box(4.0, 51.5, 6.5, 53.0), bonaire, saba)
    region = ({"id": "osm:r9", "layer": "regions", "name": "Netherlands", "parent": "osm:r8"},
              shapely.union(bonaire, saba))
    counties = [({"id": f"osm:r{n}", "layer": "counties", "name": name, "parent": "osm:r9"}, g)
                for n, name, g in ((10, "Bonaire", bonaire), (11, "Saba", saba))]
    _, new, _, _, _, _ = run([nl, region, *counties])
    assert sorted(r["name"] for r, _ in new) == ["Bonaire", "Saba"]


def test_land_in_no_region_is_named_after_its_largest_island_or_its_continent():
    wake = shapely.box(166.6, 19.27, 166.66, 19.32)
    wilkes = shapely.box(166.56, 19.27, 166.59, 19.29)
    jarvis = shapely.box(-160.03, -0.38, -159.99, -0.36)
    usa = country("osm:r12", "United States", shapely.box(-100.0, 35.0, -90.0, 45.0), wake, wilkes, jarvis)
    islands = [({"id": "osm:w1", "layer": "islands", "name": "Wake Island", "type": "island"}, wake),
               ({"id": "osm:w2", "layer": "islands", "name": "Wilkes Island", "type": "island"}, wilkes)]
    _, new, _, _, _, logs = run([usa, *islands])
    by_name = {r["name"]: (r, g) for r, g in new}
    assert sorted(by_name) == ["United States in Oceania", "Wake Island"]
    rec, shape = by_name["Wake Island"]
    assert rec["id"] == "part:osm:w1" and shape.equals(shapely.union(wake, wilkes))   # one area for the atoll
    assert by_name["United States in Oceania"][0]["id"] == "part:osm:r12:continent:oceania"
    assert any("named after its largest named island, Wake Island" in s for s in logs)
    assert any("is named United States in Oceania" in s for s in logs)


def test_a_country_shared_out_whole_leaves_no_area_of_its_own():
    """DP192: what is left of OpenStreetMap's whole French state, in Oceania, is shared out by its regions, with
    metropolitan France as their sovereign state, so there is only one France."""
    caledonia = shapely.box(164.0, -22.5, 167.0, -20.0)
    polynesia = shapely.box(-149.7, -17.9, -149.1, -17.4)
    wallis = shapely.box(-176.25, -13.4, -176.1, -13.2)
    metro = country("osm:r20", "France", shapely.box(-1.0, 43.5, 5.0, 49.0), type="metropolitan France",
                    sovereign="France")
    whole = country("osm:r21", "France", caledonia, polynesia, wallis, wikidata="Q142")
    regions = [({"id": f"osm:r{n}", "layer": "regions", "name": name, "parent": "osm:r21"}, g)
               for n, name, g in ((22, "New Caledonia", caledonia), (23, "French Polynesia", polynesia),
                                  (24, "Wallis and Futuna", wallis))]
    county = ({"id": "osm:r25", "layer": "counties", "name": "Noumea", "parent": "osm:r22"},
              shapely.box(166.4, -22.3, 166.5, -22.2))
    records = [r for r, _ in (metro, whole, *regions, county)]
    geoms = [g for _, g in (metro, whole, *regions, county)]
    new, changed, reparent = dp.split_countries(records, lambda idx: {i: geoms[i] for i in idx}, SETTINGS, 0.5,
                                                lambda s: None, lambda s: None, whole={"osm:r21": "osm:r20"})
    assert sorted(r["name"] for r, _ in new) == ["French Polynesia", "New Caledonia", "Wallis and Futuna"]
    assert all(r["sovereign"] == "France" and r["sovereign_id"] == "osm:r20" for r, _ in new)
    assert changed == {1: None}   # no land left: the stage takes the area away
    assert reparent == {2: "part:osm:r22", 3: "part:osm:r23", 4: "part:osm:r24"}


def test_the_stage_takes_away_a_country_shared_out_whole():
    records = [{"id": "osm:r21", "layer": "countries"}, {"id": "osm:r22", "layer": "regions", "parent": "osm:r21"},
               {"id": "osm:r26", "layer": "regions", "parent": "osm:r21"}]
    offsets = [[0, 1], [1, 1], [2, 1]]
    kept_records, kept_offsets = dp.take_away(records, offsets, {0}, {"osm:r21": "osm:r20"})
    assert [r["id"] for r in kept_records] == ["osm:r22", "osm:r26"] and kept_offsets == [[1, 1], [2, 1]]
    assert kept_records[1]["parent"] == "osm:r20"   # a region left over goes to the sovereign country


def test_a_new_area_takes_a_colour_apart_from_its_neighbours():
    """French Guiana borders Brazil and Suriname, so it is coloured apart from them (AD-19)."""
    guiana = shapely.box(-54.0, 2.5, -51.6, 5.7)
    france = country("osm:r13", "France", shapely.box(-1.0, 43.5, 5.0, 49.0), guiana)
    brazil = country("osm:r14", "Brazil", shapely.box(-60.0, -30.0, -40.0, 2.5))
    brazil[0]["colour"] = 2
    suriname = country("osm:r15", "Suriname", shapely.box(-57.0, 2.5, -54.0, 6.0))
    suriname[0]["colour"] = 3
    region = ({"id": "osm:r16", "layer": "regions", "name": "French Guiana", "parent": "osm:r13"}, guiana)
    _, new, _, _, _, _ = run([france, brazil, suriname, region])
    assert new[0][0]["colour"] not in (2, 3)


def test_an_islet_just_off_its_own_coast_stays_with_its_country():
    """P4-T17k: five islets off Colombia, 0.011 km2 in all and at most 5 km out, lay just over the dividing line
    in North America's area, and became "Isla de Narza", an area of its own of 0 km2. An islet within near_km
    (10 km) of its country's main group is rocks off its own coast, so it stays; Ceuta, 15 km off, does not (above)."""
    coast = shapely.Polygon([(-76.0, 9.0), (-74.0, 9.0), (-74.0, 11.3), (-75.0, 10.95), (-75.4, 10.55), (-76.0, 9.95)])
    islet = shapely.box(-75.352, 10.700, -75.349, 10.703)   # 8 km off, north of the line
    colombia = country("osm:r120027", "Colombia", coast, islet, wikidata="Q739")
    _, new, changed, reparent, _, _ = run([colombia])
    assert new == [] and changed == {} and reparent == {}
    # Farther out, 19 km, it is a distant part, as before.
    far = shapely.box(-75.422, 10.770, -75.419, 10.773)
    _, new, _, _, _, _ = run([country("osm:r120027", "Colombia", coast, far, wikidata="Q739")])
    assert len(new) == 1


# DP335: the law decides which distant land is an area of its own ------------------------------------------------

def ruled(items, *entries):
    from mapdata.stages import territories

    records, geoms = [r for r, _ in items], [g for _, g in items]
    lines = []
    new, changed, reparent = dp.split_countries(
        records, lambda idx: {i: geoms[i] for i in idx}, SETTINGS, 0.5, lines.append, lambda s: None,
        own=lambda rec: territories.own_area(list(entries), rec))
    return new, changed, reparent, lines


def spain_and_canaries():
    return [country("osm:r1", "Spain", MAINLAND, CANARIES, wikidata="Q29"),
            ({"id": "osm:r2", "layer": "regions", "name": "Canary Islands", "parent": "osm:r1", "wikidata": "Q5813"},
             CANARIES)]


def test_an_integral_part_stays_inside_its_country():
    entry = {"place": "Canary Islands", "wikidata": "Q5813", "status": "integral part"}
    new, changed, reparent, lines = ruled(spain_and_canaries(), entry)
    assert (new, changed, reparent) == ([], {}, {})
    assert lines == ["Inside its country: Canary Islands, 4,479.7 km2, in Africa, stays in Spain (DP335)."]


def test_land_the_list_does_not_name_stays_inside_its_country():
    assert ruled(spain_and_canaries())[:3] == ([], {}, {})


def test_a_named_exception_and_a_dependent_territory_are_areas_of_their_own():
    for entry in ({"wikidata": "Q5813", "status": "integral part", "own_area": True},
                  {"wikidata": "Q5813", "status": "overseas territory"}, {"id": "part:osm:r2", "status": "disputed"}):
        new, changed, reparent, _ = ruled(spain_and_canaries(), entry)
        assert [r["name"] for r, _g in new] == ["Canary Islands"]
        assert changed[0].equals(MAINLAND) and reparent == {1: "part:osm:r2"}


def test_a_country_keeps_its_integral_part_and_loses_its_territory():
    hawaii, guam = shapely.box(-156, 19, -155, 20), shapely.box(144.6, 13.2, 144.9, 13.6)
    mainland = shapely.box(-100, 35, -90, 45)
    usa = country("osm:r1", "United States", mainland, hawaii, guam)
    regions = [({"id": f"osm:r{n}", "layer": "regions", "name": name, "parent": "osm:r1", "wikidata": q}, g)
               for n, name, q, g in ((2, "Hawaii", "Q782", hawaii), (3, "Guam", "Q16635", guam))]
    new, changed, reparent, _ = ruled([usa, *regions], {"wikidata": "Q782", "status": "integral part"},
                                      {"wikidata": "Q16635", "status": "overseas territory"})
    assert [r["name"] for r, _g in new] == ["Guam"]
    assert changed[0].equals(shapely.union(mainland, hawaii)) and reparent == {2: "part:osm:r3"}


def test_greeces_islands_near_turkey_are_in_europe_with_it():
    lesbos = shapely.box(26.0, 39.0, 26.5, 39.3)
    greece = country("osm:r1", "Greece", shapely.box(21, 38, 23, 41), lesbos, wikidata="Q41")
    assert run([greece])[1] == []
    made = continents.continent_shapes([greece[0]], [greece[1]], SETTINGS, lambda s: None, lambda s: None)
    assert [c["name"] for c, _g in made] == ["Europe"]


def test_the_main_land_leaves_out_far_and_small_groups_only():
    main = shapely.box(-120, 30, -80, 48)
    alaska, near = shapely.box(-160, 60, -150, 68), shapely.box(-79.5, 33, -79, 34)
    got = dp.main_land(shapely.MultiPolygon([main, near, alaska]), 300)
    assert got.equals(shapely.MultiPolygon([main, near]))
    halves = shapely.MultiPolygon([shapely.box(100, 2, 104, 6), shapely.box(110, 1, 115, 5)])   # as Malaysia
    assert dp.main_land(halves, 300) is None
