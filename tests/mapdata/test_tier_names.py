"""Names for each country's tiers, from Wikidata's kinds, kept in the tiers record (DP181, P3-T17).

Kansas is a "state of the United States", Ontario a "province of Canada" and Yukon a "territory
of Canada", not a "region". mapdata tier-names works the names out once and writes them into the
tiers record, which the writing stage then reads.
"""
import textwrap

import yaml

from mapdata.stages import tier_names
from mapdata.stages.write import give_tiers, load_tiers

US, CANADA, UK = "osm:r148838", "osm:r1428125", "osm:r62149"


def area(fid, layer, parent, kinds, name=None, type_=None):
    r = {"id": fid, "name": name or fid, "layer": layer, "parent": parent, "kinds": kinds}
    if type_:
        r["type"] = type_
    return r


RECORDS = [
    {"id": US, "name": "United States", "layer": "countries"},
    {"id": CANADA, "name": "Canada", "layer": "countries"},
    {"id": UK, "name": "United Kingdom", "layer": "countries"},
    area("us:ks", "regions", US, ["U.S. state"], "Kansas"),
    area("us:ny", "regions", US, ["U.S. state"], "New York"),
    area("us:dc", "regions", US, ["federal district", "capital city"], "District of Columbia"),
    area("us:erie", "counties", "us:ny", ["county of New York"], "Erie County"),
    area("ca:on", "regions", CANADA, ["province of Canada"], "Ontario"),
    area("ca:qc", "regions", CANADA, ["province of Canada"], "Quebec"),
    area("ca:yt", "regions", CANADA, ["territory of Canada"], "Yukon"),
    area("ca:nt", "regions", CANADA, ["territory of Canada"], "Northwest Territories"),
    area("ca:nu", "regions", CANADA, ["territory of Canada"], "Nunavut"),
    area("ca:bc", "regions", CANADA, ["province of Canada"], "British Columbia"),
    area("ca:ab", "regions", CANADA, ["province of Canada"], "Alberta"),
    area("uk:en", "regions", UK, ["constituent country of the United Kingdom"], "England"),
]


def test_a_kind_is_cut_to_the_tiers_word():
    assert tier_names.word_of("state of the United States") == "state"
    assert tier_names.word_of("U.S. state") == "state"
    assert tier_names.word_of("department of France") == "department"
    assert tier_names.word_of("borough in the United Kingdom") == "borough"
    assert tier_names.word_of("administrative territorial entity of France") is None


def test_the_most_shared_word_names_the_layer_and_an_area_without_it_keeps_its_own():
    names = tier_names.work_out(RECORDS, skip={UK})
    # The District of Columbia is alone of its kind, which counts for a region (P6-T79); Canada has three
    # territories, so each keeps its own.
    assert names[US] == {"name": "United States", "regions": "state", "counties": "county",
                         "areas": {"us:dc": "federal district"}}
    assert names[CANADA] == {"name": "Canada", "regions": "province",
                             "areas": {"ca:yt": "territory", "ca:nt": "territory", "ca:nu": "territory"}}
    assert UK not in names   # the tiers record gives the United Kingdom its own tiers


def record_text():
    return textwrap.dedent("""\
        # The tiers record.
        tiers: [country, constituent_country, region, county]
        layers: {countries: country, regions: region, counties: county}
        countries:
          osm:r62149: {name: United Kingdom, regions: constituent_country}
        areas: {}
        """)


def test_names_are_written_into_the_tiers_record_and_a_name_there_is_kept(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text() + "\nnames:\n  osm:r1428125: {name: Canada, regions: province}\n", encoding="utf-8")
    have, added = tier_names.write_names(path, tier_names.work_out(RECORDS, skip={UK}))
    assert added == [US]
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["names"][CANADA] == {"regions": "province"}   # kept as it was, without Yukon; the name is a comment
    assert data["names"][US]["regions"] == "state" and data["tiers"][0] == "country"
    text = path.read_text(encoding="utf-8")
    assert '"territory": [ca:nt, ca:nu, ca:yt]' not in text   # Canada was there already, so kept as it was
    assert path.read_text(encoding="utf-8").startswith("# The tiers record.")
    tier_names.write_names(path, {})                                                  # written again: the same
    assert yaml.safe_load(path.read_text(encoding="utf-8")) == data


def test_the_writing_stage_gives_each_area_its_tiers_name(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text(), encoding="utf-8")
    tier_names.write_names(path, tier_names.work_out(RECORDS, skip={UK}))
    records = [dict(r) for r in RECORDS]
    give_tiers(records, load_tiers(path))
    by = {r["id"]: r for r in records}
    assert by["us:ks"]["tier"] == "region" and by["us:ks"]["tier_name"] == "state"
    assert by["ca:yt"]["tier_name"] == "territory" and by["ca:on"]["tier_name"] == "province"
    assert by["us:erie"]["tier_name"] == "county"
    assert "tier_name" not in by["uk:en"] and by["uk:en"]["tier"] == "constituent_country"


def test_areas_named_on_their_own_are_grouped_by_name_a_name_to_a_line(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text(), encoding="utf-8")
    tier_names.write_names(path, tier_names.work_out(RECORDS, skip={UK}))
    text = path.read_text(encoding="utf-8")
    assert '      "territory": [ca:nt, ca:nu, ca:yt]' in text.splitlines()
    assert load_tiers(path)["names"][CANADA]["areas"] == {"ca:nt": "territory", "ca:nu": "territory",
                                                          "ca:yt": "territory"}


# Only levels of government, in the singular (P6-T79) --------------------------------------------------------

def test_a_plural_is_made_singular():
    assert tier_names.word_of("provinces of Vietnam") == "province"
    assert tier_names.word_of("districts of Hong Kong") == "district"
    assert tier_names.word_of("governorates of Oman") == "governorate"
    assert tier_names.word_of("special zones of Vietnam") == "special zone"


def test_a_kind_that_is_no_level_of_government_is_refused():
    for kind in ("WWF ecoregion", "border city", "port city", "archaeological site", "electoral unit", "reef island",
                 "Wikimedia duplicated page", "metropolitan region of Brazil", "tourist destination", "country",
                 "ceremonial county of England", "city", "town"):
        assert tier_names.word_of(kind) is None, kind


def test_a_city_or_town_of_a_country_is_a_level_there():
    assert tier_names.word_of("city of Japan") == "city"
    assert tier_names.word_of("town of Japan") == "town"


def test_words_for_one_thing_are_said_one_way():
    assert tier_names.word_of("federated state of Germany") == "state"
    assert tier_names.word_of("federative unit of Brazil") == "state"
    assert tier_names.word_of("charter county") == "county"
    assert tier_names.word_of("insular area of the United States") == "territory"
    assert tier_names.word_of("special administrative region of China") == "special administrative region"


def test_a_city_among_a_countrys_regions_is_a_city_unless_its_name_has_the_level():
    thai = [{"id": "th", "name": "Thailand", "layer": "countries"},
            area("chiang mai", "regions", "th", ["province of Thailand"]),
            area("phuket", "regions", "th", ["province of Thailand"]),
            area("bangkok", "regions", "th", ["big city", "megacity"], "Bangkok"),
            area("yala", "regions", "th", ["city"], "Yala Province")]
    assert tier_names.work_out(thai)["th"]["areas"] == {"bangkok": "city"}


def test_names_made_again_replace_those_there(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text() + "\nnames:\n  osm:r1428125: {regions: region}\n", encoding="utf-8")
    have, added = tier_names.write_names(path, tier_names.work_out(RECORDS, skip={UK}), again=True)
    assert have[CANADA]["regions"] == "province" and set(added) == {US, CANADA}


def test_a_correction_by_hand_wins_over_wikidatas_name(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text() + textwrap.dedent("""\
        corrected_names:
          osm:r1428125: {name: Canada, counties: municipality, areas_only: {}, why: a test}
        """), encoding="utf-8")
    tier_names.write_names(path, tier_names.work_out(RECORDS, skip={UK}))
    canada = load_tiers(path)["names"][CANADA]
    assert canada == {"regions": "province", "counties": "municipality"}   # areas_only: {} clears the areas' own names
    tier_names.write_names(path, {}, again=True)
    assert load_tiers(path)["names"][CANADA] == {"counties": "municipality"}   # the correction is never lost


def test_a_level_with_no_known_name_is_a_division_by_its_number(tmp_path):
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text() + "\nnames:\n  k: {regions: county}\n", encoding="utf-8")
    records = [{"id": "k", "layer": "countries"}, {"id": "x", "layer": "countries"},
               {"id": "nairobi", "layer": "regions", "parent": "k"},
               {"id": "westlands", "layer": "counties", "parent": "nairobi"},
               {"id": "somewhere", "layer": "regions", "parent": "x"},
               {"id": "somewhere#county", "layer": "counties", "type": "region used as county", "parent": "somewhere"},
               {"id": UK, "layer": "countries"}, {"id": "england", "layer": "regions", "parent": UK},
               {"id": "kent", "layer": "counties", "parent": "england"}]
    give_tiers(records, load_tiers(path))
    word = {r["id"]: r.get("tier_name") for r in records}
    assert word["nairobi"] == "county" and word["westlands"] == "second-level division"
    assert word["somewhere"] == word["somewhere#county"] == "first-level division"
    # A country with its own tiers in the record has the tiers' own words: constituent country, county.
    assert word["england"] is None and word["kent"] is None and word["k"] is None


def test_a_territory_does_not_take_its_countrys_names(tmp_path):
    """Guam is not a state of the United States, and its villages are not counties."""
    path = tmp_path / "tiers.yaml"
    path.write_text(record_text() + "\nnames:\n  osm:r148838: {regions: state, counties: county}\n"
                    "  part:guam: {counties: village}\n", encoding="utf-8")
    records = [{"id": US, "layer": "countries"},
               {"id": "part:guam", "layer": "countries", "type": "distant part", "sovereign_id": US,
                "status": "overseas territory", "named_from": "guam"},
               {"id": "guam", "layer": "regions", "parent": "part:guam"},
               {"id": "dededo", "layer": "counties", "parent": "guam"},
               {"id": "part:hawaii", "layer": "countries", "type": "distant part", "sovereign_id": US,
                "status": "integral part", "named_from": "hawaii"},
               {"id": "hawaii", "layer": "regions", "parent": "part:hawaii"}]
    give_tiers(records, load_tiers(path))
    word = {r["id"]: r.get("tier_name") for r in records}
    assert word["dededo"] == "village" and word["guam"] == "first-level division"
    assert word["hawaii"] == word["part:hawaii"] == "state"


def test_the_record_names_the_levels_of_countries_people_know():
    names = load_tiers()["names"]
    for country, regions, counties in ((US, "state", "county"), ("osm:r80500", "state", "local government area"),
                                       ("osm:r1403916", "region", "department"), ("osm:r51477", "state", None),
                                       ("osm:r59470", "state", "municipality"), ("osm:r304716", "state", None),
                                       (CANADA, "province", None), ("osm:r114686", "state", "municipality")):
        assert names[country].get("regions") == regions, country
        assert names[country].get("counties") == counties, country
    assert names["osm:r2067731"]["areas"] == {"osm:r92277": "city"}   # Bangkok; every other area has its level's name
    assert "territory" in names[CANADA]["areas"].values()
    assert "parish" in names[US]["areas"].values()   # Louisiana's
